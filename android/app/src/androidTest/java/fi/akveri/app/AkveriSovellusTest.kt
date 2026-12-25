package fi.akveri.app

import androidx.test.ext.junit.rules.ActivityScenarioRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.rule.GrantPermissionRule
import android.app.NotificationManager
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.net.HttpURLConnection
import java.net.URL

/**
 * Sovelluksen kokonaistesti Android-laitteella: Python-ympäristö käynnistyy,
 * käyttöliittymän palvelin vastaa, esittelytilan auto yhdistyy, pikatarkastus
 * valmistuu, raportti muodostuu PDF:ksi ja laaduntarkistus menee läpi.
 */
@RunWith(AndroidJUnit4::class)
class AkveriSovellusTest {
    @get:Rule
    val permissions: GrantPermissionRule = GrantPermissionRule.grant(android.Manifest.permission.POST_NOTIFICATIONS)

    @get:Rule
    val activity = ActivityScenarioRule(MainActivity::class.java)

    private val base = "http://127.0.0.1:8765"

    private fun request(path: String, body: String? = null, timeout: Int = 30_000): Pair<Int, ByteArray> {
        val c = URL(base + path).openConnection() as HttpURLConnection
        c.setRequestProperty(UsbBridge.ISTUNTO_OTSAKE, UsbBridge.istunto)
        c.connectTimeout = 3000
        c.readTimeout = timeout
        if (body != null) {
            c.requestMethod = "POST"
            c.doOutput = true
            c.setRequestProperty("Content-Type", "application/json")
            c.outputStream.use { it.write(body.toByteArray()) }
        }
        val code = c.responseCode
        val bytes = (if (code < 400) c.inputStream else c.errorStream).use { it.readBytes() }
        return code to bytes
    }

    private fun json(path: String, body: String? = null, timeout: Int = 30_000): JSONObject {
        val (code, b) = request(path, body, timeout)
        assertTrue("$path vastasi $code: ${String(b)}", code == 200)
        return JSONObject(String(b))
    }

    private fun waitFor(seconds: Int, cond: () -> Boolean): Boolean {
        val end = System.currentTimeMillis() + seconds * 1000L
        while (System.currentTimeMillis() < end) {
            try {
                if (cond()) return true
            } catch (_: Exception) {
            }
            Thread.sleep(500)
        }
        return false
    }

    private fun ilmoitusNakyy(): Boolean {
        val nm = InstrumentationRegistry.getInstrumentation().targetContext.getSystemService(NotificationManager::class.java)
        // Ilmoituksessa on otsikko ja selittävä teksti, ei pelkkää sovelluksen nimeä
        return nm.activeNotifications.any {
            it.id == 1 && !it.notification.extras.getCharSequence(android.app.Notification.EXTRA_TITLE).isNullOrBlank() &&
                !it.notification.extras.getCharSequence(android.app.Notification.EXTRA_TEXT).isNullOrBlank()
        }
    }

    @Test
    fun kokoMittausketju() {
        assertTrue("Palvelin ei käynnistynyt", waitFor(240) { UsbBridge.istunto.isNotEmpty() && request("/api/tietoja").first == 200 })
        // Muut sovellukset eivät pääse ohjelmaan ilman istuntoavainta
        val ilman = URL("$base/api/tila").openConnection() as HttpURLConnection
        assertEquals("Ohjelma vastasi ilman istuntoavainta", 401, ilman.responseCode)
        val info = json("/api/tietoja")
        assertEquals("android", info.getString("alusta"))

        json("/api/yhdista", """{"tyyppi":"demo","soc":60,"nopeutus":60}""")
        assertTrue("Esittelytilan tiedot eivät tulleet", waitFor(60) {
            val t = json("/api/tila")
            !t.isNull("vaylatesti") && t.getJSONObject("vaylatesti").getBoolean("kunnossa") &&
                !t.getJSONObject("live").isNull("vin")
        })
        // Ennen mittausta AKVERI ei ole etualapalveluna eikä ilmoitusta näy
        assertTrue("Etualapalvelu oli käynnissä ennen mittausta", !AkveriService.etualalla && !ilmoitusNakyy())
        val vin = json("/api/tila").getJSONObject("live").getString("vin")
        // Esittelytila tallentaa simuloidun auton itse, jotta mittauksen voi aloittaa heti
        var vid = -1
        assertTrue("Esittelyauto ei tallentunut", waitFor(30) {
            val autot = json("/api/ajoneuvot").getJSONArray("ajoneuvot")
            (0 until autot.length()).map { autot.getJSONObject(it) }.firstOrNull { it.optString("vin") == vin }
                ?.let { vid = it.getInt("id"); true } ?: false
        })
        val tid = json("/api/mittaukset", """{"ajoneuvo_id":$vid,"tyyppi":"pikatarkastus"}""").getInt("id")
        // Mittauksen ajaksi palvelu siirtyy etualalle ja ilmoitus tulee näkyviin
        assertTrue("Etualapalvelu ei käynnistynyt mittauksen alkaessa", waitFor(30) { AkveriService.etualalla && ilmoitusNakyy() })
        val nm = InstrumentationRegistry.getInstrumentation().targetContext.getSystemService(NotificationManager::class.java)
        assertTrue("Mittauksen ilmoituskanava on hiljainen", nm.getNotificationChannel(AkveriService.CHANNEL)?.importance == NotificationManager.IMPORTANCE_DEFAULT)
        assertTrue("Pikatarkastus ei valmistunut", waitFor(180) { json("/api/tila").isNull("mittaus") })
        // Mittauksen päätyttyä ilmoitus poistuu (ohjelma tarkistaa tilan 15 sekunnin välein)
        assertTrue("Etualapalvelu jäi päälle mittauksen jälkeen", waitFor(45) { !AkveriService.etualalla && !ilmoitusNakyy() })
        val test = json("/api/mittaukset/$tid")
        assertEquals("valmis", test.getString("tila"))
        val kunto = test.getJSONObject("tulos").getJSONObject("yhteenveto").getDouble("kunto_pct")
        assertTrue("Kunto $kunto", kunto > 90 && kunto < 96)

        val (code, pdf) = request("/api/mittaukset/$tid/raportti.pdf", timeout = 180_000)
        assertEquals(200, code)
        assertTrue("Raportti ei ole PDF", String(pdf, 0, 4) == "%PDF")
        assertTrue("Raportti liian pieni: ${pdf.size}", pdf.size > 50_000)

        val (gc, guide) = request("/api/ohjeet.pdf", timeout = 120_000)
        assertEquals(200, gc)
        assertTrue(String(guide, 0, 4) == "%PDF")

        val q = json("/api/yllapito/tarkistus", timeout = 240_000)
        val checks = q.getJSONArray("tarkistukset")
        for (i in 0 until checks.length()) {
            val c = checks.getJSONObject(i)
            assertTrue("${c.getString("nimi")}: ${c.getString("tieto")}", c.getString("tila") != "virhe")
        }
        json("/api/katkaise", "{}")
    }
}
