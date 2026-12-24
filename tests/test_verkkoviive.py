"""Hidas tai puuttuva verkkoyhteys akveri.fi-palveluun ei saa jumittaa sovellusta.

  - tilan haku (/api/tila) ja kielen vaihto vastaavat heti, vaikka akveri.fi-kutsu on kesken
  - tili-näkymän haut tehdään rinnakkain (ei kolmen aikarajan summaa)
  - samaa taustatyötä (rekisteröinti, kehitystiedostot, kokemukset) ei käynnistetä rinnalle, jos edellinen on kesken
  - kehitystiedostojen lähetys lopettaa kierroksen, kun palveluun ei saada yhteyttä
  - kuormitustestin estoilmoitus kääntyy, vaikka syitä on useita

Ajo: python tests/test_verkkoviive.py
"""
import json
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from akveri import kielet, krediitit as K  # noqa: E402
from akveri.app import App  # noqa: E402
from akveri.server import Api, make_handler  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402


class HidasVerkko:
    """akveri.fi-kutsut kestävät viive_s sekuntia. Laskee samanaikaiset kutsut."""
    def __init__(self, viive_s=2.0, virhe=False):
        self.viive_s, self.virhe = viive_s, virhe
        self.kesken = 0
        self.enintaan = 0
        self.kutsut = []
        self.lukko = threading.Lock()

    def __call__(self, method, url, headers, data, aikaraja):
        with self.lukko:
            self.kesken += 1
            self.enintaan = max(self.enintaan, self.kesken)
            self.kutsut.append(url)
        try:
            time.sleep(self.viive_s)
            if self.virhe:
                raise OSError("ei yhteyttä")
            if url.endswith("/api/v1/tili"):
                return 200, {"tili": "T0ABCDEFGHJKM", "avain": "x" * 40}
            if url.endswith("/api/v1/tuotteet"):
                return 200, {"tuotteet": []}
            if url.endswith("/api/v1/tila"):
                return 200, {"vahimmaisversio": "1.0.0", "uusinVersio": "1.0.0", "maksuton": True}
            return 200, {"saldo": 0, "testitili": False}
        finally:
            with self.lukko:
                self.kesken -= 1


def _app(tmp, verkko):
    app = App(data_dir=tmp)
    app.krediitit.http = verkko
    return app


def _palvelin(app):
    api = Api(app)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(api))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def _get(url, timeout=10):
    t = time.time()
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read()), time.time() - t


def test_tila_vastaa_vaikka_palvelukutsu_on_kesken():
    with tempfile.TemporaryDirectory() as tmp:
        verkko = HidasVerkko(viive_s=4.0)
        app = _app(tmp, verkko)
        srv, base = _palvelin(app)
        try:
            app.storage.save_settings({"tili": "T0ABCDEFGHJKM", "tili_avain": "x" * 40})
            # Tili-näkymän haku on kesken (hidas verkko) …
            th = threading.Thread(target=lambda: _get(base + "/api/krediitit", timeout=30), daemon=True)
            th.start()
            time.sleep(0.3)
            # … mutta tila ja kieli vastaavat heti.
            for polku in ("/api/tila", "/api/kieli", "/api/suostumus", "/api/asetukset"):
                _, kesto = _get(base + polku)
                assert kesto < 1.0, (polku, kesto)
            th.join(30)
            # Kolme hakua rinnakkain: yhteensä noin yhden viiveen verran, ei kolmen.
            t0 = time.time()
            d, _ = _get(base + "/api/krediitit", timeout=30)
            kesto = time.time() - t0
            assert kesto < 4.0 * 2, kesto
            assert verkko.enintaan >= 2, verkko.enintaan
            assert "tuotteet" in d and "versiot" in d, d
        finally:
            srv.shutdown()
            app.disconnect()


def test_taustatyo_ei_kaynnisty_rinnalle():
    with tempfile.TemporaryDirectory() as tmp:
        app = _app(tmp, HidasVerkko())
        valmis = threading.Event()
        kerrat = []

        def tyo():
            kerrat.append(1)
            valmis.wait(5)

        assert app._taustalla("akveri-koe", tyo) is True
        time.sleep(0.1)
        assert app._taustalla("akveri-koe", tyo) is False, "sama työ käynnistyi rinnalle"
        valmis.set()
        time.sleep(0.3)
        assert app._taustalla("akveri-koe", tyo) is True, "uusi kierros ei käynnistynyt edellisen jälkeen"
        valmis.set()
        time.sleep(0.2)
        assert len(kerrat) == 2


def test_kehitystiedostot_odottavat_yhteyttä():
    from akveri import kehitysdata
    with tempfile.TemporaryDirectory() as tmp:
        verkko = HidasVerkko(viive_s=0.05, virhe=True)
        app = _app(tmp, verkko)
        app.storage.save_settings({"tili": "T0ABCDEFGHJKM", "tili_avain": "x" * 40, "kehitysdata": True,
                                   "ehdot_hyvaksytty": kehitysdata.EHDOT_VERSIO})
        vid = app.storage.add_vehicle({"vin": "LRW3E7FA0LC000001"})
        kansio = kehitysdata._kansio(app.storage)
        kansio.mkdir(parents=True, exist_ok=True)
        tidit = []
        for _ in range(4):
            tid = app.storage.add_test(vid, "pikatarkastus")
            app.storage.update_test(tid, tila="valmis", lupa="AK-TEST", lupa_tila="rekisteroity")
            (kansio / f"{tid}.odottaa").write_text("")
            tidit.append(tid)
        from akveri import mittaustiedosto
        mittaustiedosto_kv = mittaustiedosto.kehitysversio
        mittaustiedosto.kehitysversio = lambda st, tid: b"x"
        try:
            kehitysdata.laheta(app.krediitit, app.storage)
        finally:
            mittaustiedosto.kehitysversio = mittaustiedosto_kv
        lahetykset = [u for u in verkko.kutsut if u.endswith("/kehitystiedosto")]
        assert len(lahetykset) == 1, ("yhteyden puuttuessa yritettiin silti kaikkia", lahetykset)
        assert len(list(kansio.glob("*.odottaa"))) == 4, "odottavat tiedostot katosivat"


def test_kuormitustestin_esto_kaantyy():
    viesti = "Kuormitustestiä ei voi aloittaa. Varaus on 92,0 %, vaaditaan 40–80 %. Akun lämpötila on 4,0–5,0 °C, vaaditaan 10–30 °C."
    for kieli in ("en", "sv"):
        t = kielet.t(viesti, kieli)
        assert "vaaditaan" not in t and "Kuormitustestiä" not in t and "lämpötila" not in t, t


if __name__ == "__main__":
    for nimi, f in list(globals().items()):
        if nimi.startswith("test_") and callable(f):
            f()
            print("OK", nimi)
