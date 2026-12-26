package fi.akveri.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.ServiceInfo
import android.content.Context
import android.media.RingtoneManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.util.Log
import androidx.core.content.ContextCompat
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

/**
 * AKVERIn mittausohjelma (Python) toimii tässä palvelussa. Palvelu on tavallinen taustapalvelu, kun sovellusta
 * käytetään. Kun mittaus alkaa, palvelu siirtyy etualalle (ilmoitus näkyy ja puhelin pysyy hereillä), jotta mittaus
 * jatkuu, vaikka näyttö sammuu tai sovellus on taustalla. Pitkä kapasiteettimittaus kestää kymmenkunta tuntia.
 * Kun mittaus päättyy, ilmoitus poistuu ja herätyslukko vapautetaan.
 */
class AkveriService : Service() {
    private var wakeLock: PowerManager.WakeLock? = null

    companion object {
        const val CHANNEL = "akveri_mittaus"
        const val HALYTYS_CHANNEL = "akveri_halytys"
        private const val HALYTYS_ID = 2
        private const val VANHA_CHANNEL = "akveri_kaynnissa"   // versioihin 2.0.x asti; poistetaan
        const val ACTION_STOPPED = "fi.akveri.app.PYSAYTETTY"
        const val ACTION_MITTAUS_ALKAA = "fi.akveri.app.MITTAUS_ALKAA"
        private const val TAG = "AKVERI"

        @Volatile
        var started = false

        /** Onko palvelu etualalla (mittaus käynnissä). Testit lukevat tämän. */
        @Volatile
        var etualalla = false
            private set

        @Volatile
        private var instance: AkveriService? = null

        /**
         * Hälytys äänellä ja ilmoituksena, esimerkiksi kun yhteys autoon katkeaa ajotestin aikana. Kanava on korkean
         * tärkeyden kanava, jotta ääni kuuluu ja ilmoitus näkyy myös, kun puhelin on telineessä ja näyttö on sammunut.
         * Jos ilmoitukset on estetty, soitetaan pelkkä ilmoitusääni.
         */
        fun halyta(context: Context, otsikko: String, teksti: String) {
            try {
                val nm = context.getSystemService(NotificationManager::class.java)
                nm.createNotificationChannel(
                    NotificationChannel(HALYTYS_CHANNEL, Kieli.t(context, "Mittauksen hälytykset", "Test alerts", "Testlarm"),
                        NotificationManager.IMPORTANCE_HIGH).apply {
                        description = Kieli.t(context, "Esimerkiksi yhteys autoon katkesi ajotestin aikana",
                            "For example, the connection to the car was lost during a drive test",
                            "Till exempel att anslutningen till bilen bröts under ett körtest")
                        enableVibration(true)
                    }
                )
                if (nm.areNotificationsEnabled()) {
                    val open = PendingIntent.getActivity(
                        context, 1, Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
                        PendingIntent.FLAG_IMMUTABLE
                    )
                    val n = Notification.Builder(context, HALYTYS_CHANNEL)
                        .setContentTitle(otsikko)
                        .setContentText(teksti)
                        .setStyle(Notification.BigTextStyle().bigText(teksti))
                        .setSmallIcon(R.drawable.ic_stat_akveri)
                        .setContentIntent(open)
                        .setCategory(Notification.CATEGORY_ALARM)
                        .setVisibility(Notification.VISIBILITY_PUBLIC)
                        .setAutoCancel(true)
                        .build()
                    nm.notify(HALYTYS_ID, n)
                } else {
                    RingtoneManager.getRingtone(context, RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION))?.play()
                }
            } catch (e: Exception) {
                Log.w(TAG, "Hälytys ei onnistunut: $e")
            }
        }

        /** Mittauksen alku (true) tai loppu (false). Kutsutaan Pythonista (UsbBridge.setMeasuring). */
        fun asetaMittaus(context: Context, on: Boolean): Boolean {
            if (!on) {
                val s = instance ?: run { etualalla = false; return true }
                Handler(Looper.getMainLooper()).post { s.lopetaEtuala() }
                return true
            }
            if (etualalla) return true
            // Palvelu on jo käynnissä: siirrytään etualalle suoraan pääsäikeessä ja odotetaan tulos.
            instance?.let { s ->
                val ok = AtomicBoolean(false)
                val valmis = CountDownLatch(1)
                Handler(Looper.getMainLooper()).post { ok.set(s.aloitaEtuala()); valmis.countDown() }
                return valmis.await(5, TimeUnit.SECONDS) && ok.get()
            }
            // Järjestelmä on pysäyttänyt palvelun (sovellus oli taustalla): käynnistetään se etualapalveluna.
            return try {
                ContextCompat.startForegroundService(context, Intent(context, AkveriService::class.java).setAction(ACTION_MITTAUS_ALKAA))
                true
            } catch (e: Exception) {
                // Android ei salli etualalle siirtymistä taustalta (esim. ForegroundServiceStartNotAllowedException).
                Log.w(TAG, "Etualalle siirtyminen ei onnistunut: $e")
                false
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        instance = this
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_MITTAUS_ALKAA && !aloitaEtuala()) {
            // Etualapalvelua pyydettiin, mutta sitä ei voitu aloittaa: palvelu lopetetaan, jotta Android ei kaada sovellusta.
            // Mittausohjelma jatkaa toimintaansa, ja etualaa yritetään uudelleen seuraavalla tarkistuskierroksella.
            stopSelf()
            if (started) return START_NOT_STICKY
        }
        if (!started) {
            started = true
            if (!Python.isStarted()) Python.start(AndroidPlatform(this))
            val bridge = UsbBridge(applicationContext)
            bridge.stoppedListener = {
                started = false
                sendBroadcast(Intent(ACTION_STOPPED).setPackage(packageName))
                stopSelf()
            }
            // Testiversiossa (debug) esittelytila on aina käytössä emulaattoritestejä varten. Play-versiossa se on vain
            // akveri.fi:n testitileillä.
            if ((applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
                Python.getInstance().getModule("os")["environ"]?.callAttr("__setitem__", "AKVERI_ESITTELY", "1")
            }
            Python.getInstance().getModule("akveri.android").callAttr("start", filesDir.absolutePath, bridge)
        }
        // Palvelua ei käynnistetä uudelleen taustalla: sovellus käynnistää sen, kun se avataan.
        return START_NOT_STICKY
    }

    private fun aloitaEtuala(): Boolean {
        val nm = getSystemService(NotificationManager::class.java)
        // Tavallinen tärkeys ilman ääntä ja värinää: osa valmistajista (esim. Samsung) näyttää hiljaisen kanavan
        // ilmoituksen pelkkänä sovelluksen nimenä, jolloin käyttäjä ei näe, että mittaus on käynnissä.
        nm.deleteNotificationChannel(VANHA_CHANNEL)
        nm.createNotificationChannel(
            NotificationChannel(CHANNEL, Kieli.t(this, "Mittaus käynnissä", "Test in progress", "Test pågår"), NotificationManager.IMPORTANCE_DEFAULT).apply {
                description = Kieli.t(this@AkveriService, "Näkyy mittauksen aikana", "Shown while a test is in progress", "Visas medan ett test pågår")
                setSound(null, null)
                enableVibration(false)
                setShowBadge(false)
            }
        )
        val open = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE
        )
        val teksti = Kieli.t(this, "Mittaus jatkuu, vaikka näyttö sammuu.", "The test continues even when the screen turns off.", "Testet fortsätter även när skärmen släcks.")
        val b = Notification.Builder(this, CHANNEL)
            .setContentTitle(Kieli.t(this, "AKVERI mittaa", "AKVERI is testing", "AKVERI testar"))
            .setContentText(teksti)
            .setStyle(Notification.BigTextStyle().bigText(teksti))
            .setSmallIcon(R.drawable.ic_stat_akveri)
            .setContentIntent(open)
            .setCategory(Notification.CATEGORY_SERVICE)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .setOnlyAlertOnce(true)
            .setOngoing(true)
        // Ilmoitus näytetään heti eikä Androidin tavallisella enintään 10 sekunnin viiveellä.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE)
        val n: Notification = b.build()
        try {
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        } catch (e: Exception) {
            Log.w(TAG, "Etualapalvelu ei käynnistynyt: $e")
            return false
        }
        etualalla = true
        if (wakeLock == null) {
            val pm = getSystemService(PowerManager::class.java)
            wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "AKVERI::mittaus").apply {
                setReferenceCounted(false)
                acquire()
            }
        }
        return true
    }

    private fun lopetaEtuala() {
        wakeLock?.let { if (it.isHeld) it.release() }
        wakeLock = null
        if (etualalla) stopForeground(STOP_FOREGROUND_REMOVE)
        etualalla = false
    }

    override fun onDestroy() {
        lopetaEtuala()
        instance = null
        super.onDestroy()
    }
}
