"""Mittaavan laitteen tila (akku, lataus, kannettavan kansi) ja ilmoitus mittauksesta, joka pysähtyi sovelluksen
sulkeutuessa. Ajo: python -m pytest tests/test_laite.py"""
import tempfile
import time
from pathlib import Path

from akveri import laite, server
from akveri.app import App


def _nollaa():
    laite._valimuisti.update(t=0.0, arvo=None)


def test_android_akkutila_ja_hairio():
    vanha = laite.AKKU_HOOK
    try:
        for arvo, odotus, hairio in (("15,0", (15, False), "akku"), ("15,1", (15, True), None),
                                     ("80,0", (80, False), None), ("-1,0", (None, False), None), ("roskaa", (None, None), None)):
            _nollaa()
            laite.AKKU_HOOK = lambda a=arvo: a
            t = laite.tila()
            assert t["alusta"] == "android"
            assert (t["akku_pct"], t["lataa"]) == odotus, arvo
            assert laite.hairio(t) == hairio, arvo
    finally:
        laite.AKKU_HOOK = vanha
        _nollaa()


def test_kannen_asetus_luetaan_kielesta_riippumatta():
    fi = ("Virtalähteen asetuksen GUID: 5ca83367-6e45-459f-a27b-476b1d01c936  (Kannen sulkemisen toiminto)\n"
          "    Nykyisen vaihtovirtavirtalähteen asetuksen indeksi: 0x00000001\n"
          "    Nykyisen tasavirtavirtalähteen asetuksen indeksi: 0x00000001\n")
    en = ("    Current AC Power Setting Index: 0x00000000\n    Current DC Power Setting Index: 0x00000000\n")
    assert laite.kansi_lepo_arvot(fi) == (1, 1)
    assert laite.kansi_lepo_arvot(en) == (0, 0)
    assert laite.kansi_lepo_arvot("") is None


def test_laitevahti_halyttaa_kerran_mittauksen_aikana():
    vanha = laite.AKKU_HOOK
    with tempfile.TemporaryDirectory() as d:
        a = App(Path(d))
        try:
            a.connect("demo", soc=0.6, accel=30)
            tila = {"v": "12,0"}
            laite.AKKU_HOOK = lambda: tila["v"]
            _nollaa()
            a.laitevahti()
            assert a.halytys is None, "ei hälytystä ilman mittausta"
            vid = a.storage.add_vehicle({"merkki": "Tesla", "malli": "Model 3", "nimi": "Testi"})
            a.recorder.test_id = a.storage.add_test(vid, "kapasiteetti")
            a.laitevahti()
            assert a.halytys and a.halytys["otsikko"] == "Laitteen akku on vähissä"
            a.halytys = None
            a.laitevahti()
            assert a.halytys is None, "sama tilanne hälytetään vain kerran"
            tila["v"] = "13,1"; _nollaa(); a.laitevahti()
            tila["v"] = "11,0"; _nollaa(); a.laitevahti()
            assert a.halytys, "uusi hälytys, kun laturi irrotetaan uudelleen"
        finally:
            a.recorder.test_id = None
            laite.AKKU_HOOK = vanha
            _nollaa()
            a.disconnect()


def test_keskeytynyt_mittaus_ilmoitetaan_ja_kuitataan():
    with tempfile.TemporaryDirectory() as d:
        a = App(Path(d))
        vid = a.storage.add_vehicle({"merkki": "Tesla", "malli": "Model 3", "nimi": "Testi"})
        t1 = a.storage.add_test(vid, "kapasiteetti")
        a.storage.update_test(t1, tila="käynnissä", tulos={"keskeneräinen": {"vaihe": "lataus"}})
        t2 = a.storage.add_test(vid, "pikatarkastus")
        a.storage.update_test(t2, tila="käynnissä")
        a.disconnect()
        b = App(Path(d))
        k = {x["id"]: x["jatkettava"] for x in b.keskeytyneet}
        assert t2 in k and k[t2] is False
        api = server.Api(b)
        assert api.tila({}, {})["keskeytyneet"] == b.keskeytyneet
        assert "laite" in api.tila({}, {})
        api.kuittaa_keskeytyneet({}, {})
        assert api.tila({}, {})["keskeytyneet"] == []
        c = App(Path(d))
        assert c.keskeytyneet == [], "kuitattu ilmoitus ei palaa, koska mittaukset eivät ole enää käynnissä"
        time.sleep(0)


def test_beta_raportti_merkitaan_kaikilla_kielilla(tmp_path, monkeypatch):
    """Maksuton beta-vaiheen mittaus: raporttiin BETA-leima ja huomio, ettei raportti kelpaa todistukseksi.
    Maksettu mittaus pysyy ilman merkintää."""
    import subprocess
    from akveri import analysis, mittaustiedosto, report
    from akveri.storage import Storage
    esim = Path(__file__).resolve().parents[1] / "akveri" / "data" / "esimerkit"
    st = Storage(tmp_path)
    tid = mittaustiedosto.import_file(st, sorted(esim.glob("*.akveri"))[0].read_bytes())["id"]
    analysis.reanalyze(st, tid)
    st.save_settings({"vesileima": "ei"})
    leimat = []
    alkup = report.draw_stamp
    monkeypatch.setattr(report, "draw_stamp", lambda c, t: (leimat.append(t), alkup(c, t)))

    def teksti(nimi, kieli):
        leimat.clear()
        pdf = report.build(st, tid, tmp_path / nimi, kieli=kieli)
        return " ".join(subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True).stdout.split())

    st.update_test(tid, lupa="ABCDEFGHJKMNPQRS", lupa_tila="rekisteroity", lupa_beta=0, lupa_testi=0, demo=0)
    maksettu = teksti("maksettu.pdf", "fi")
    assert "Beta-vaiheen" not in maksettu and "BETA" not in leimat
    st.update_test(tid, lupa_beta=1)
    odotus = {"fi": "Beta-vaiheen mittaus mittaajan omaan käyttöön", "en": "Beta-stage measurement for the tester's own use",
              "sv": "Mätning under betafasen för mätarens eget bruk"}
    for kieli, huomio in odotus.items():
        x = teksti(f"beta_{kieli}.pdf", kieli)
        assert huomio in x, (kieli, x[:400])
        assert leimat and set(leimat) == {"BETA"}, leimat


def test_beta_kehitystiedostot_jonossa(tmp_path):
    """Beta-vaiheen mittauksesta kehitystiedosto jonoon myös keskeytyneenä, eikä suostumuksen peruminen poista sitä
    jonosta. Ilman betaa ja suostumusta keskeytynyttä ei lähetetä."""
    from akveri import kehitysdata
    from akveri.storage import Storage
    st = Storage(tmp_path)
    vid = st.add_vehicle({"merkki": "Tesla", "malli": "Model S", "nimi": "Testi"})
    beta = st.add_test(vid, "kapasiteetti")
    st.update_test(beta, lupa="ABCDEFGHJKMNPQRS", lupa_tila="peruttu", lupa_beta=1, tila="keskeytynyt")
    tavallinen = st.add_test(vid, "kapasiteetti")
    st.update_test(tavallinen, lupa="BBCDEFGHJKMNPQRS", lupa_tila="peruttu", tila="keskeytynyt")
    assert kehitysdata.sallittu(st, st.test(beta)) and not kehitysdata.sallittu(st, st.test(tavallinen))
    kehitysdata.beta_keskeytynyt(st, beta)
    kehitysdata.beta_keskeytynyt(st, tavallinen)
    jono = lambda: sorted(int(p.stem) for p in (tmp_path / "kehitysdata").glob("*.odottaa"))
    assert jono() == [beta]
    st.save_settings({"kehitysdata": True})
    kehitysdata.jonoon(st, tavallinen)
    assert jono() == sorted([beta, tavallinen])
    kehitysdata.tyhjenna_jono(st)
    assert jono() == [beta], "suostumuksen peruminen ei poista beta-vaiheen tiedostoa"
