package fi.akveri.app

import android.annotation.SuppressLint
import android.app.PendingIntent
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothSocket
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.os.Build
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.hardware.usb.UsbManager
import android.os.Environment
import android.provider.MediaStore
import com.hoho.android.usbserial.driver.UsbSerialPort
import com.hoho.android.usbserial.driver.UsbSerialProber
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.util.UUID

/**
 * Sarjayhteys lukulaitteeseen Android-laitteessa: USB (OBDLink EX, SX, vLinker FS USB, ELM327-yhteensopivat)
 * tai Bluetooth (OBDLink MX+, LX, vLinker ja muut klassista Bluetoothia käyttävät) tai Bluetooth Low Energy
 * (Veepeak OBDCheck BLE/BLE+, OBDLink CX, Lelink², Vgate iCar Pro BLE ym.). Pythonin mittauskoodi kutsuu näitä metodeja samaan
 * tapaan kuin pyserial-kirjastoa.
 */
class UsbBridge(private val context: Context) {
    private val usb = context.getSystemService(Context.USB_SERVICE) as UsbManager
    private var port: UsbSerialPort? = null
    private val lock = Any()

    @Volatile
    var stoppedListener: (() -> Unit)? = null

    // Bluetooth (sarjaportti-profiili, SPP)
    private var bt: BluetoothSocket? = null
    private var btReader: Thread? = null
    private val btBuf = ByteArrayOutputStream()
    private val btLock = Object()

    // Bluetooth Low Energy (Veepeak OBDCheck BLE/BLE+, OBDLink CX, Lelink², vLinker ja Vgate iCar Pro BLE-tilassa)
    @Volatile private var gatt: BluetoothGatt? = null
    @Volatile private var bleWrite: BluetoothGattCharacteristic? = null
    @Volatile private var bleConnected = false
    @Volatile private var bleMtu = 23
    private val bleWriteDone = java.util.concurrent.Semaphore(0)
    private val bleFound = java.util.concurrent.ConcurrentHashMap<String, String>()
    @Volatile private var bleHaettu = 0L

    private fun drivers() = UsbSerialProber.getDefaultProber().findAllDrivers(usb)

    @SuppressLint("MissingPermission")
    private fun bondedObd(): List<Pair<String, String>> = try {
        val mgr = context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
        val adapter = mgr.adapter
        if (adapter == null || !adapter.isEnabled) emptyList()
        else adapter.bondedDevices.map { (it.name ?: "Bluetooth-laite") to it.address }
    } catch (_: SecurityException) {
        emptyList()
    }

    /** Kytketyt sovittimet: "OBDLink (FTDI) 0403:6015" tai "Bluetooth: OBDLink MX+ 00:04:3E:..". */
    fun listDevices(): Array<String> {
        val usbDevs = drivers().map { d ->
            val dev = d.device
            val name = dev.productName ?: "USB-sovitin"
            "%s %04X:%04X".format(name, dev.vendorId, dev.productId)
        }
        val bonded = bondedObd()
        val btDevs = bonded.map { (n, a) -> "Bluetooth: $n $a" }
        val paritetut = bonded.map { it.second }.toSet()
        val bleDevs = scanBle().filter { it.second !in paritetut }.map { (n, a) -> "BLE: $n $a" }
        return (usbDevs + btDevs + bleDevs).toTypedArray()
    }

    /**
     * Hakee lähellä olevat Bluetooth Low Energy -laitteet noin neljän sekunnin ajan (Android 12+, lupa
     * BLUETOOTH_SCAN ilman sijaintia). Python suodattaa listalta muut kuin lukulaitteet nimen perusteella.
     */
    @SuppressLint("MissingPermission")
    private fun scanBle(): List<Pair<String, String>> {
        if (Build.VERSION.SDK_INT < 31) return emptyList()
        // Haku vie neljä sekuntia: tuoreet tulokset käytetään uudelleen, eikä hakua tehdä yhteyden aikana
        val nyt = System.currentTimeMillis()
        if (gatt != null || nyt - bleHaettu < 15000) return bleFound.entries.map { it.value to it.key }
        if (androidx.core.content.ContextCompat.checkSelfPermission(context, android.Manifest.permission.BLUETOOTH_SCAN)
            != android.content.pm.PackageManager.PERMISSION_GRANTED) return emptyList()
        return try {
            val mgr = context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
            val adapter = mgr.adapter
            val scanner = adapter?.bluetoothLeScanner
            if (adapter == null || !adapter.isEnabled || scanner == null) return emptyList()
            val cb = object : ScanCallback() {
                override fun onScanResult(callbackType: Int, result: ScanResult) {
                    val nimi = result.scanRecord?.deviceName ?: result.device.name ?: return
                    bleFound[result.device.address] = nimi
                }
                override fun onBatchScanResults(results: MutableList<ScanResult>) {
                    results.forEach { onScanResult(0, it) }
                }
            }
            val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
            bleFound.clear()
            scanner.startScan(null, settings, cb)
            Thread.sleep(4000)
            try { scanner.stopScan(cb) } catch (_: Exception) {}
            bleHaettu = System.currentTimeMillis()
            bleFound.entries.map { it.value to it.key }
        } catch (_: SecurityException) {
            emptyList()
        } catch (_: Exception) {
            emptyList()
        }
    }

    private val CCCD: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
    // Tunnettujen lukulaiteperheiden sarjapalvelut: (palvelu, luku, kirjoitus). Muilla etsitään ominaisuuksista.
    private val tunnetut = listOf(
        Triple("0000fff0", "0000fff1", "0000fff2"),   // Veepeak, Lelink, useimmat ELM327 BLE
        Triple("0000ffe0", "0000ffe1", "0000ffe1"),   // HM-10-tyyppiset (Vgate iCar Pro BLE ym.)
        Triple("000018f0", "00002af0", "00002af1"),   // vLinker, Konnwei
        Triple("e7810a71", "bef8d6c9", "bef8d6c9"),   // vLinker / OBDLink CX (yksi ominaisuus luku ja kirjoitus)
    )
    private val ohitettavat = setOf("00001800", "00001801", "0000180a", "0000180f")

    private fun lyhyt(u: UUID) = u.toString().substring(0, 8).lowercase()

    /** Valitsee sarjayhteyden luku- ja kirjoitusominaisuuden: ensin tunnetut, sitten ensimmäinen sopiva pari. */
    private fun valitse(g: BluetoothGatt): Pair<BluetoothGattCharacteristic, BluetoothGattCharacteristic>? {
        for ((palvelu, luku, kirj) in tunnetut) {
            val svc = g.services.firstOrNull { lyhyt(it.uuid) == palvelu } ?: continue
            val r = svc.characteristics.firstOrNull { lyhyt(it.uuid) == luku }
            val w = svc.characteristics.firstOrNull { lyhyt(it.uuid) == kirj }
            if (r != null && w != null) return r to w
        }
        for (svc in g.services) {
            if (lyhyt(svc.uuid) in ohitettavat) continue
            val ilm = BluetoothGattCharacteristic.PROPERTY_NOTIFY or BluetoothGattCharacteristic.PROPERTY_INDICATE
            val kir = BluetoothGattCharacteristic.PROPERTY_WRITE or BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE
            val r = svc.characteristics.firstOrNull { it.properties and ilm != 0 }
            val w = svc.characteristics.firstOrNull { it.properties and kir != 0 }
            if (r != null && w != null) return r to w
        }
        return null
    }

    private fun bleData(value: ByteArray?) {
        if (value == null || value.isEmpty()) return
        synchronized(btLock) {
            btBuf.write(value, 0, value.size)
            btLock.notifyAll()
        }
    }

    @SuppressLint("MissingPermission")
    private fun openBle(name: String) {
        val mgr = context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
        val adapter = mgr.adapter ?: throw IOException("Puhelimessa ei ole Bluetoothia.")
        if (!adapter.isEnabled) throw IOException("Kytke Bluetooth päälle puhelimen asetuksista.")
        val address = name.substringAfterLast(' ')
        val dev: BluetoothDevice = try {
            adapter.getRemoteDevice(address)
        } catch (_: IllegalArgumentException) {
            throw IOException("Lukulaitetta ei löydy. Kytke lukulaite autoon ja päivitä lista.")
        }
        val valmis = java.util.concurrent.CountDownLatch(1)
        var virhe: String? = null
        val cb = object : BluetoothGattCallback() {
            override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
                if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                    bleConnected = true
                    // Isompi paketti nopeuttaa pitkiä vastauksia (kennojännitteet). Palvelut haetaan MTU:n jälkeen.
                    if (!g.requestMtu(247)) g.discoverServices()
                } else {
                    bleConnected = false
                    if (valmis.count > 0L) { virhe = "yhteys"; valmis.countDown() }
                    synchronized(btLock) { btLock.notifyAll() }
                    bleWriteDone.release()
                }
            }
            override fun onMtuChanged(g: BluetoothGatt, mtu: Int, status: Int) {
                if (status == BluetoothGatt.GATT_SUCCESS) bleMtu = mtu
                g.discoverServices()
            }
            override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
                val pari = if (status == BluetoothGatt.GATT_SUCCESS) valitse(g) else null
                if (pari == null) { virhe = "palvelu"; valmis.countDown(); return }
                val (r, w) = pari
                bleWrite = w
                g.setCharacteristicNotification(r, true)
                val d = r.getDescriptor(CCCD)
                if (d == null) { valmis.countDown(); return }
                val arvo = if (r.properties and BluetoothGattCharacteristic.PROPERTY_NOTIFY != 0)
                    BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE else BluetoothGattDescriptor.ENABLE_INDICATION_VALUE
                val ok = if (Build.VERSION.SDK_INT >= 33) g.writeDescriptor(d, arvo) == BluetoothGatt.GATT_SUCCESS
                else @Suppress("DEPRECATION") run { d.value = arvo; g.writeDescriptor(d) }
                if (!ok) valmis.countDown()
            }
            override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, status: Int) {
                valmis.countDown()
            }
            override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray) {
                bleData(value)
            }
            @Deprecated("Android 12 ja vanhemmat")
            override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) {
                if (Build.VERSION.SDK_INT < 33) @Suppress("DEPRECATION") bleData(c.value)
            }
            override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) {
                bleWriteDone.release()
            }
        }
        val g = try {
            dev.connectGatt(context, false, cb, BluetoothDevice.TRANSPORT_LE)
        } catch (_: SecurityException) {
            throw IOException("Salli AKVERIlle lähellä olevien laitteiden käyttö puhelimen asetuksista (Sovellukset > AKVERI > Luvat).")
        } ?: throw IOException("Bluetooth-yhteys sovittimeen ei onnistunut. Tarkista, että sovitin on kytketty autoon ja lähellä.")
        gatt = g
        synchronized(btLock) { btBuf.reset() }
        if (!valmis.await(15, java.util.concurrent.TimeUnit.SECONDS) || virhe != null || bleWrite == null) {
            val palvelu = virhe == "palvelu"
            closeLocked()
            throw IOException(
                if (palvelu) "Lukulaitteesta ei löytynyt sarjayhteyttä. Lukulaite ei ehkä ole OBD-lukulaite."
                else "Bluetooth-yhteys sovittimeen ei onnistunut. Tarkista, että sovitin on kytketty autoon ja lähellä."
            )
        }
    }

    @SuppressLint("MissingPermission")
    private fun writeBle(data: ByteArray) {
        val g = gatt ?: throw IOException("Sovitin ei ole yhteydessä.")
        val w = bleWrite ?: throw IOException("Sovitin ei ole yhteydessä.")
        if (!bleConnected) throw IOException("Bluetooth-yhteys katkesi.")
        val ilmanKuittausta = w.properties and BluetoothGattCharacteristic.PROPERTY_WRITE == 0
        val tyyppi = if (ilmanKuittausta) BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
        else BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
        val koko = maxOf(20, bleMtu - 3)
        var i = 0
        while (i < data.size) {
            val pala = data.copyOfRange(i, minOf(data.size, i + koko))
            bleWriteDone.drainPermits()
            var yritys = 0
            while (true) {
                val ok = if (Build.VERSION.SDK_INT >= 33) g.writeCharacteristic(w, pala, tyyppi) == BluetoothGatt.GATT_SUCCESS
                else @Suppress("DEPRECATION") run { w.writeType = tyyppi; w.value = pala; g.writeCharacteristic(w) }
                if (ok) break
                // Edellinen kirjoitus on vielä kesken: odotetaan hetki
                if (++yritys > 50) throw IOException("Bluetooth-yhteys sovittimeen ei vastaa.")
                Thread.sleep(10)
            }
            bleWriteDone.tryAcquire(2, java.util.concurrent.TimeUnit.SECONDS)
            i += pala.size
        }
    }

    @SuppressLint("MissingPermission")
    private fun openBluetooth(name: String) {
        val mgr = context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
        val adapter = mgr.adapter ?: throw IOException("Puhelimessa ei ole Bluetoothia.")
        if (!adapter.isEnabled) throw IOException("Kytke Bluetooth päälle puhelimen asetuksista.")
        val address = name.substringAfterLast(' ')
        val dev = try {
            adapter.bondedDevices.firstOrNull { it.address == address }
        } catch (_: SecurityException) {
            throw IOException("Salli AKVERIlle lähellä olevien laitteiden käyttö puhelimen asetuksista (Sovellukset > AKVERI > Luvat).")
        } ?: throw IOException("Lukulaitetta ei löydy. Muodosta pari lukulaitteen kanssa puhelimen Bluetooth-asetuksista.")
        val spp = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB")
        val sock = try {
            adapter.cancelDiscovery()
            dev.createRfcommSocketToServiceRecord(spp).also { it.connect() }
        } catch (e: SecurityException) {
            throw IOException("Salli AKVERIlle lähellä olevien laitteiden käyttö puhelimen asetuksista (Sovellukset > AKVERI > Luvat).")
        } catch (e: IOException) {
            throw IOException("Bluetooth-yhteys sovittimeen ei onnistunut. Tarkista, että sovitin on kytketty autoon ja lähellä.")
        }
        bt = sock
        synchronized(btLock) { btBuf.reset() }
        val input = sock.inputStream
        btReader = Thread({
            val tmp = ByteArray(4096)
            try {
                while (true) {
                    val n = input.read(tmp)
                    if (n < 0) break
                    synchronized(btLock) {
                        btBuf.write(tmp, 0, n)
                        btLock.notifyAll()
                    }
                }
            } catch (_: IOException) {
            }
            synchronized(btLock) { btLock.notifyAll() }
        }, "akveri-bluetooth").apply { isDaemon = true; start() }
    }

    fun open(name: String, baud: Int) {
        synchronized(lock) {
            closeLocked()
            if (name.startsWith("Bluetooth: ")) {
                openBluetooth(name)
                return
            }
            if (name.startsWith("BLE: ")) {
                openBle(name)
                return
            }
            val all = drivers()
            if (all.isEmpty()) throw IOException("Lukulaitetta ei löydy. Kytke lukulaite puhelimeen OTG-sovittimella.")
            val driver = all.firstOrNull { name.endsWith("%04X:%04X".format(it.device.vendorId, it.device.productId)) }
                ?: all.first()
            if (!usb.hasPermission(driver.device)) {
                val intent = Intent("fi.akveri.app.USB_LUPA").setPackage(context.packageName)
                val pi = PendingIntent.getBroadcast(context, 0, intent, PendingIntent.FLAG_MUTABLE)
                usb.requestPermission(driver.device, pi)
                throw IOException("Salli AKVERIlle pääsy sovittimeen puhelimen kysymässä ikkunassa.")
            }
            val conn = usb.openDevice(driver.device)
                ?: throw IOException("Sovittimen avaaminen epäonnistui.")
            val p = driver.ports[0]
            p.open(conn)
            p.setParameters(baud, 8, UsbSerialPort.STOPBITS_1, UsbSerialPort.PARITY_NONE)
            try {
                p.dtr = true
                p.rts = true
            } catch (_: Exception) {
            }
            port = p
        }
    }

    fun write(data: ByteArray) {
        if (gatt != null) {
            writeBle(data)
            return
        }
        bt?.let {
            it.outputStream.write(data)
            it.outputStream.flush()
            return
        }
        val p = port ?: throw IOException("Sovitin ei ole yhteydessä.")
        p.write(data, 2000)
    }

    /** Lukee enintään maxLen tavua. Palauttaa tyhjän taulukon, jos dataa ei tullut aikarajan sisällä. */
    fun read(maxLen: Int, timeoutMs: Int): ByteArray {
        val sock = bt
        if (sock != null || gatt != null) {
            synchronized(btLock) {
                if (btBuf.size() == 0) {
                    val elossa = if (gatt != null) bleConnected else btReader?.isAlive == true
                    if (!elossa) throw IOException("Bluetooth-yhteys katkesi.")
                    btLock.wait(maxOf(1, timeoutMs).toLong())
                }
                val all = btBuf.toByteArray()
                if (all.isEmpty()) return ByteArray(0)
                val n = minOf(all.size, maxOf(64, maxLen))
                btBuf.reset()
                if (n < all.size) btBuf.write(all, n, all.size - n)
                return all.copyOf(n)
            }
        }
        val p = port ?: throw IOException("Sovitin ei ole yhteydessä.")
        val buf = ByteArray(maxOf(64, maxLen))
        val n = p.read(buf, maxOf(1, timeoutMs))
        return if (n <= 0) ByteArray(0) else buf.copyOf(n)
    }

    fun close() {
        synchronized(lock) { closeLocked() }
    }

    @SuppressLint("MissingPermission")
    private fun closeLocked() {
        try {
            port?.close()
        } catch (_: Exception) {
        }
        port = null
        try {
            bt?.close()
        } catch (_: Exception) {
        }
        bt = null
        btReader = null
        try {
            gatt?.let { it.disconnect(); it.close() }
        } catch (_: Exception) {
        }
        gatt = null
        bleWrite = null
        bleConnected = false
    }

    /**
     * Tallentaa tiedoston puhelimen Lataukset/AKVERI-kansioon. Python tallentaa tällä
     * jokaisen valmiin mittauksen mittaustiedostona ja PDF-raporttina.
     */
    fun saveToDownloads(name: String, mime: String, data: ByteArray): String {
        val resolver = context.contentResolver
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, name)
            put(MediaStore.Downloads.MIME_TYPE, mime)
            put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/AKVERI")
        }
        val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
            ?: throw IOException("Tiedoston tallennus Lataukset-kansioon epäonnistui.")
        resolver.openOutputStream(uri)?.use { it.write(data) }
            ?: throw IOException("Tiedoston tallennus Lataukset-kansioon epäonnistui.")
        return "Lataukset/AKVERI/$name"
    }

    /** Python kutsuu tätä, kun ohjelma suljetaan käyttöliittymästä. */
    fun onStopped() {
        stoppedListener?.invoke()
    }

    /**
     * Python kutsuu tätä, kun mittaus alkaa tai päättyy. Mittauksen ajaksi AKVERI siirtyy etualapalveluksi
     * (ilmoitus näkyy ja puhelin pysyy hereillä), jotta mittaus jatkuu näytön sammuessa. Palauttaa false, jos
     * etualalle siirtyminen ei onnistunut (esim. sovellus oli taustalla); Python yrittää silloin myöhemmin uudelleen.
     */
    fun setMeasuring(on: Boolean): Boolean = AkveriService.asetaMittaus(context, on)

    /** Puhelimen akun varaus ja lataustila muodossa "prosentti,lataa" (lataa 1/0). Mittauksen aikainen akkuvahti. */
    fun akkuTila(): String = try {
        val bm = context.getSystemService(Context.BATTERY_SERVICE) as android.os.BatteryManager
        val pct = bm.getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY)
        val lataa = bm.isCharging
        "${if (pct in 0..100) pct else -1},${if (lataa) 1 else 0}"
    } catch (e: Exception) {
        "-1,0"
    }

    /** Hälytys äänellä (esim. yhteys autoon katkesi ajotestin aikana). Teksti on jo käännetty ohjelman kielelle. */
    fun halyta(otsikko: String, teksti: String) = AkveriService.halyta(context, otsikko, teksti)

    /** Ohjelman istuntoavain: vain sovelluksen oma näkymä ja tiedostojen lataus saavat käyttää ohjelmaa. */
    fun asetaIstunto(avain: String) { istunto = avain }

    companion object {
        @Volatile @JvmStatic var istunto: String = ""
        const val ISTUNTO_OTSAKE = "X-AKVERI-Istunto"
    }
}
