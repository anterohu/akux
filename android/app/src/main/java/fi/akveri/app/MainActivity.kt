package fi.akveri.app

import android.Manifest
import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.PowerManager
import android.provider.MediaStore
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowCompat
import android.content.res.Configuration
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.ConsumeParams
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener
import com.android.billingclient.api.QueryProductDetailsParams
import com.android.billingclient.api.QueryPurchasesParams
import com.google.android.play.core.appupdate.AppUpdateManager
import com.google.android.play.core.appupdate.AppUpdateManagerFactory
import com.google.android.play.core.appupdate.AppUpdateOptions
import com.google.android.play.core.install.model.AppUpdateType
import com.google.android.play.core.install.model.UpdateAvailability
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

class MainActivity : ComponentActivity() {
    companion object {
        const val BASE = "http://127.0.0.1:8765"
    }

    private lateinit var web: WebView
    private lateinit var splash: LinearLayout
    private lateinit var splashText: TextView
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private var pageReady = false

    // Google Play -ostot. Sovellus ei itse lisää krediittejä: ostotunnus välitetään ohjelmalle, joka lähettää sen
    // akveri.fi-palvelimelle tarkistettavaksi. Vasta palvelimen hyväksymä osto kulutetaan (consume).
    private val purchasesListener = PurchasesUpdatedListener { result, purchases ->
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK -> purchases?.forEach { handlePurchase(it) }
            BillingClient.BillingResponseCode.USER_CANCELED -> {}
            BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED -> restorePurchases()
            else -> reportPurchaseError("Osto ei onnistunut (${result.debugMessage.ifBlank { result.responseCode.toString() }}).")
        }
    }
    private val billing: BillingClient by lazy {
        BillingClient.newBuilder(this)
            .setListener(purchasesListener)
            .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
            .build()
    }

    private fun withBilling(action: () -> Unit) {
        if (billing.isReady) { action(); return }
        billing.startConnection(object : BillingClientStateListener {
            override fun onBillingSetupFinished(r: BillingResult) {
                if (r.responseCode == BillingClient.BillingResponseCode.OK) action()
                else reportPurchaseError(Kieli.t(this@MainActivity, "Google Play ei ole käytettävissä (${r.responseCode}).", "Google Play is not available (${r.responseCode}).", "Google Play är inte tillgängligt (${r.responseCode})."))
            }
            override fun onBillingServiceDisconnected() {}
        })
    }

    private fun handlePurchase(p: Purchase) {
        when (p.purchaseState) {
            Purchase.PurchaseState.PURCHASED -> {
                val product = p.products.firstOrNull() ?: return
                js("window.akveriOsto && window.akveriOsto(${JSONObject.quote(product)}, ${JSONObject.quote(p.purchaseToken)})")
            }
            Purchase.PurchaseState.PENDING ->
                runOnUiThread { Toast.makeText(this, Kieli.t(this, "Maksu odottaa vahvistusta. Krediitit lisätään, kun maksu on vahvistettu.", "The payment is awaiting confirmation. The credits will be added once the payment is confirmed.", "Betalningen väntar på bekräftelse. Krediterna läggs till när betalningen har bekräftats."), Toast.LENGTH_LONG).show() }
            else -> {}
        }
    }

    /** Kesken jääneet ostot (esim. sovellus suljettiin ennen kirjausta) kirjataan uudelleen. Palvelin hyvittää oston vain kerran. */
    private fun restorePurchases() {
        if (!pageReady) return
        withBilling {
            billing.queryPurchasesAsync(QueryPurchasesParams.newBuilder().setProductType(BillingClient.ProductType.INAPP).build()) { r, list ->
                if (r.responseCode == BillingClient.BillingResponseCode.OK) list.forEach { handlePurchase(it) }
            }
        }
    }

    private fun reportPurchaseError(msg: String) = js("window.akveriOstoVirhe && window.akveriOstoVirhe(${JSONObject.quote(msg)})")

    private fun js(code: String) = runOnUiThread { if (pageReady) web.evaluateJavascript(code, null) }

    // Pakollinen päivitys (Google Playn In-App Updates, välitön päivitys). Toimii vain Google Playsta asennetussa
    // sovelluksessa; muuten avataan sovelluksen Play-sivu.
    private val appUpdateManager: AppUpdateManager by lazy { AppUpdateManagerFactory.create(this) }
    private val updateLauncher = registerForActivityResult(ActivityResultContracts.StartIntentSenderForResult()) { }

    private fun avaaPlaySivu() {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=$packageName")))
        } catch (_: Exception) {
            try {
                startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=$packageName")))
            } catch (_: Exception) {
            }
        }
    }

    private fun aloitaPaivitys() {
        appUpdateManager.appUpdateInfo
            .addOnSuccessListener { info ->
                val saatavilla = info.updateAvailability() == UpdateAvailability.UPDATE_AVAILABLE ||
                    info.updateAvailability() == UpdateAvailability.DEVELOPER_TRIGGERED_UPDATE_IN_PROGRESS
                if (saatavilla && info.isUpdateTypeAllowed(AppUpdateType.IMMEDIATE)) {
                    try {
                        appUpdateManager.startUpdateFlowForResult(info, updateLauncher,
                            AppUpdateOptions.newBuilder(AppUpdateType.IMMEDIATE).build())
                    } catch (_: Exception) {
                        avaaPlaySivu()
                    }
                } else {
                    avaaPlaySivu()
                }
            }
            .addOnFailureListener { avaaPlaySivu() }
    }

    private val pickFile = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        fileCallback?.onReceiveValue(if (uri != null) arrayOf(uri) else null)
        fileCallback = null
    }

    private val stoppedReceiver = object : BroadcastReceiver() {
        override fun onReceive(c: Context?, i: Intent?) {
            finishAndRemoveTask()
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Ilmoitukset (Android 13+) ja Bluetooth-yhteys OBDLink MX+ -sovittimeen (Android 12+)
        val needed = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) needed += Manifest.permission.POST_NOTIFICATIONS
        if (Build.VERSION.SDK_INT >= 31 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED
        ) needed += Manifest.permission.BLUETOOTH_CONNECT
        // Bluetooth Low Energy -lukulaitteiden haku (Veepeak BLE, OBDLink CX ym.)
        if (Build.VERSION.SDK_INT >= 31 &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_SCAN) != PackageManager.PERMISSION_GRANTED
        ) needed += Manifest.permission.BLUETOOTH_SCAN
        if (needed.isNotEmpty()) requestPermissions(needed.toTypedArray(), 1)
        // Mittausohjelma käynnistyy tavallisena palveluna. Etualalle se siirtyy vasta mittauksen ajaksi (AkveriService).
        startService(Intent(this, AkveriService::class.java))
        ContextCompat.registerReceiver(
            this, stoppedReceiver, IntentFilter(AkveriService.ACTION_STOPPED), ContextCompat.RECEIVER_NOT_EXPORTED
        )

        val root = FrameLayout(this)
        web = WebView(this)
        // Aloitusnäkymä: logo ja nimi, kunnes ohjelma on valmis
        val dp = resources.displayMetrics.density
        splashText = TextView(this).apply {
            text = "AKVERI"
            textSize = 24f
            letterSpacing = 0.14f
            setTextColor(ContextCompat.getColor(this@MainActivity, R.color.teksti))
            gravity = Gravity.CENTER
            setPadding(0, (14 * dp).toInt(), 0, 0)
        }
        splash = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setBackgroundColor(ContextCompat.getColor(this@MainActivity, R.color.tausta))
            addView(ImageView(this@MainActivity).apply { setImageResource(R.mipmap.ic_launcher) },
                LinearLayout.LayoutParams((96 * dp).toInt(), (96 * dp).toInt()))
            addView(splashText, LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        }
        root.addView(web, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        root.addView(splash, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        // Android 15+ piirtää sovelluksen tila- ja navigointipalkin alle (edge-to-edge). Sisältö siirretään palkkien,
        // kameran loven ja näppäimistön ulkopuolelle, jotta mitään ei jää piiloon.
        root.setBackgroundColor(ContextCompat.getColor(this, R.color.tausta))
        juuri = root
        ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
            val b = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout() or WindowInsetsCompat.Type.ime()
            )
            v.setPadding(b.left, b.top, b.right, b.bottom)
            WindowInsetsCompat.CONSUMED
        }
        setContentView(root)

        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.allowFileAccess = false
        web.settings.setSupportMultipleWindows(false)
        web.addJavascriptInterface(Bridge(), "AkveriAndroid")
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val url = request.url.toString()
                if (!url.startsWith(BASE)) {
                    startActivity(Intent(Intent.ACTION_VIEW, request.url))
                    return true
                }
                if (isDownload(request.url)) {
                    download(url)
                    return true
                }
                return false
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams
            ): Boolean {
                fileCallback?.onReceiveValue(null)
                fileCallback = callback
                val type = params.acceptTypes.firstOrNull { it.isNotBlank() } ?: "*/*"
                pickFile.launch(
                    when {
                        type.startsWith("image") -> "image/*"
                        type.contains("zip") -> "application/zip"
                        else -> "*/*"
                    }
                )
                return true
            }
        }
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (web.canGoBack()) web.goBack() else moveTaskToBack(true)
            }
        })
        waitForServer()
    }

    private fun waitForServer() {
        thread(name = "akveri-odotus") {
            val end = System.currentTimeMillis() + 120_000
            while (System.currentTimeMillis() < end) {
                try {
                    val c = URL("$BASE/api/tietoja").openConnection() as HttpURLConnection
                    c.connectTimeout = 1000
                    c.readTimeout = 2000
                    if (c.responseCode == 200 && UsbBridge.istunto.isNotEmpty()) {
                        runOnUiThread {
                            // Avain evästeeksi: ohjelma vastaa vain tämän sovelluksen omalle näkymälle
                            web.loadUrl("$BASE/?istunto=${Uri.encode(UsbBridge.istunto)}")
                            splash.visibility = View.GONE
                        }
                        runOnUiThread { pageReady = true }
                        return@thread
                    }
                } catch (_: Exception) {
                }
                Thread.sleep(400)
            }
            runOnUiThread {
                splashText.textSize = 16f
                splashText.letterSpacing = 0f
                splashText.text = Kieli.t(this, "AKVERI ei käynnistynyt. Sulje sovellus ja avaa se uudelleen.", "AKVERI did not start. Close the app and open it again.", "AKVERI startade inte. Stäng appen och öppna den igen.")
            }
        }
    }

    private fun isDownload(u: Uri): Boolean {
        val p = u.path ?: return false
        return p.endsWith(".pdf") || p.endsWith(".csv") || p.endsWith(".gz") || p.endsWith(".zip") || p.endsWith(".akveri") ||
            p == "/api/yllapito/varmuuskopio"
    }

    /** Lataa tiedoston ohjelmalta, tallentaa sen Lataukset/AKVERI-kansioon ja avaa tai jakaa sen. */
    private fun download(url: String) {
        Toast.makeText(this, Kieli.t(this, "Avataan…", "Opening…", "Öppnar…"), Toast.LENGTH_SHORT).show()
        thread(name = "akveri-lataus") {
            try {
                val c = URL(url).openConnection() as HttpURLConnection
                c.setRequestProperty(UsbBridge.ISTUNTO_OTSAKE, UsbBridge.istunto)
                c.readTimeout = 180_000
                if (c.responseCode != 200) throw Exception(Kieli.t(this, "Tiedostoa ei voitu muodostaa (${c.responseCode}).", "The file could not be created (${c.responseCode}).", "Filen kunde inte skapas (${c.responseCode})."))
                val disp = c.getHeaderField("Content-Disposition") ?: ""
                // Vain tiedostonimi (ei kansioita): tiedosto tallentuu aina sovelluksen vientikansioon
                val name = File(Regex("filename=\"?([^\";]+)").find(disp)?.groupValues?.get(1)
                    ?: Uri.parse(url).lastPathSegment ?: "akveri").name.ifBlank { "akveri" }
                val mime = (c.contentType ?: "application/octet-stream").substringBefore(";")
                val bytes = c.inputStream.use { it.readBytes() }

                val dir = File(cacheDir, "vienti").apply { mkdirs() }
                val f = File(dir, name)
                f.writeBytes(bytes)
                saveToDownloads(name, mime, bytes)
                val uri = FileProvider.getUriForFile(this, "$packageName.tiedostot", f)
                runOnUiThread {
                    Toast.makeText(this, Kieli.t(this, "Tallennettu: Lataukset/AKVERI/$name", "Saved: Downloads/AKVERI/$name", "Sparad: Hämtade filer/AKVERI/$name"), Toast.LENGTH_LONG).show()
                    val view = Intent(Intent.ACTION_VIEW).setDataAndType(uri, mime)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    val send = Intent(Intent.ACTION_SEND).setType(mime).putExtra(Intent.EXTRA_STREAM, uri)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    val target = if (mime == "application/pdf") view else send
                    try {
                        startActivity(Intent.createChooser(target, name))
                    } catch (_: Exception) {
                        startActivity(Intent.createChooser(send, name))
                    }
                }
            } catch (e: Exception) {
                runOnUiThread { Toast.makeText(this, e.message ?: Kieli.t(this, "Tiedoston avaaminen epäonnistui", "Opening the file failed", "Det gick inte att öppna filen"), Toast.LENGTH_LONG).show() }
            }
        }
    }

    private fun saveToDownloads(name: String, mime: String, bytes: ByteArray) {
        try {
            val values = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, name)
                put(MediaStore.Downloads.MIME_TYPE, mime)
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/AKVERI")
            }
            val uri = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: return
            contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
        } catch (_: Exception) {
        }
    }

    private var juuri: FrameLayout? = null

    /** Puhelimen tumma tila (järjestelmän asetus), riippumatta sovelluksen teemasta. */
    private fun jarjestelmaOnTumma(): Boolean =
        (resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES

    /** Tila- ja navigointipalkin sekä taustan värit sivun teeman mukaan (vaalea tai tumma). */
    private fun asetaPalkit(tumma: Boolean) {
        val tausta = Color.parseColor(if (tumma) "#12161C" else "#F3F4F6")
        juuri?.setBackgroundColor(tausta)
        if (::web.isInitialized) web.setBackgroundColor(Color.parseColor(if (tumma) "#12161C" else "#EEF3F9"))
        val c = WindowCompat.getInsetsController(window, window.decorView)
        c.isAppearanceLightStatusBars = !tumma
        c.isAppearanceLightNavigationBars = !tumma
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        // Puhelimen tumma tila vaihtui sovelluksen ollessa auki: sivu päivittää teemansa (Järjestelmän mukaan).
        if (::web.isInitialized) web.evaluateJavascript("window.akveriJarjestelmanTeemaMuuttui && window.akveriJarjestelmanTeemaMuuttui()", null)
    }

    inner class Bridge {
        /** Onko puhelimessa tumma tila päällä. */
        @JavascriptInterface
        fun jarjestelmaTumma(): Boolean = jarjestelmaOnTumma()

        /** Sivu kertoo käytössä olevan teeman: palkit ja tausta samaan sävyyn. */
        @JavascriptInterface
        fun asetaTeema(tumma: Boolean) {
            runOnUiThread { asetaPalkit(tumma) }
        }

        @JavascriptInterface
        fun close() {
            runOnUiThread { finishAndRemoveTask() }
        }

        @JavascriptInterface
        fun platform(): String = "android"

        @JavascriptInterface
        fun asetaKieli(kieli: String) = Kieli.aseta(this@MainActivity, kieli)

        /** Aloittaa Google Play -oston. tili sidotaan ostoon, jotta palvelin hyväksyy oston vain tälle tilille. */
        @JavascriptInterface
        fun osta(tuote: String, tili: String) {
            if (!Regex("^[a-z0-9][a-z0-9._]{0,98}$").matches(tuote) || !Regex("^T[0-9A-Z]{12}$").matches(tili)) return
            withBilling {
                val params = QueryProductDetailsParams.newBuilder().setProductList(listOf(
                    QueryProductDetailsParams.Product.newBuilder().setProductId(tuote).setProductType(BillingClient.ProductType.INAPP).build()
                )).build()
                billing.queryProductDetailsAsync(params) { r, tulos ->
                    val d = tulos.productDetailsList.firstOrNull()
                    if (r.responseCode != BillingClient.BillingResponseCode.OK || d == null) {
                        reportPurchaseError(Kieli.t(this@MainActivity, "Tuotetta ei löytynyt Google Playsta. Yritä myöhemmin uudelleen.", "The product was not found in Google Play. Please try again later.", "Produkten hittades inte i Google Play. Försök igen senare."))
                        return@queryProductDetailsAsync
                    }
                    val flow = BillingFlowParams.newBuilder()
                        .setProductDetailsParamsList(listOf(BillingFlowParams.ProductDetailsParams.newBuilder().setProductDetails(d).build()))
                        .setObfuscatedAccountId(tili)
                        .build()
                    runOnUiThread { billing.launchBillingFlow(this@MainActivity, flow) }
                }
            }
        }

        /** Kuluttaa oston, kun palvelin on kirjannut krediitit. Sama tuote voidaan sen jälkeen ostaa uudelleen. */
        @JavascriptInterface
        fun kuluta(token: String) {
            if (token.isBlank() || token.length > 4000) return
            withBilling {
                billing.consumeAsync(ConsumeParams.newBuilder().setPurchaseToken(token).build()) { _, _ -> }
            }
        }

        /** Avaa Google Playn päivitysikkunan (pakollinen päivitys) tai sovelluksen Play-sivun. */
        @JavascriptInterface
        fun paivita() {
            runOnUiThread { aloitaPaivitys() }
        }

        /** Tarkistaa Google Playsta, onko uudempi versio saatavilla. Tulos välitetään käyttöliittymälle
         *  (window.akveriPaivitysSaatavilla(versionCode)). Toimii vain Google Playsta asennetussa sovelluksessa. */
        @JavascriptInterface
        fun tarkistaPaivitys() {
            runOnUiThread {
                try {
                    appUpdateManager.appUpdateInfo.addOnSuccessListener { info ->
                        if (info.updateAvailability() == UpdateAvailability.UPDATE_AVAILABLE) {
                            js("window.akveriPaivitysSaatavilla && window.akveriPaivitysSaatavilla(${info.availableVersionCode()})")
                        }
                    }
                } catch (_: Exception) {
                }
            }
        }

        /** Onko AKVERI vapautettu virransäästöstä (pitkät mittaukset eivät katkea yön aikana). */
        @JavascriptInterface
        fun virransaastoPoissa(): Boolean {
            return try {
                (getSystemService(Context.POWER_SERVICE) as PowerManager).isIgnoringBatteryOptimizations(packageName)
            } catch (_: Exception) {
                true
            }
        }

        /** Avaa puhelimen virransäästöasetukset, joista AKVERI voidaan vapauttaa virransäästöstä. */
        @JavascriptInterface
        fun avaaVirransaasto() {
            runOnUiThread {
                try {
                    startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
                } catch (_: Exception) {
                    try {
                        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
                    } catch (_: Exception) {
                    }
                }
            }
        }

        /** Käyttöliittymä pyytää kirjaamaan kesken jääneet ostot (sivun latauduttua). */
        @JavascriptInterface
        fun palautaOstot() = restorePurchases()
    }

    override fun onResume() {
        super.onResume()
        restorePurchases()
    }

    override fun onDestroy() {
        if (billing.isReady) billing.endConnection()
        try {
            unregisterReceiver(stoppedReceiver)
        } catch (_: Exception) {
        }
        web.destroy()
        super.onDestroy()
    }
}
