"""Versio 1.0.8: ajotesti, jossa akkua ladataan ajojen välissä ja yhteys autoon katkeaa ajon aikana.

Lähtökohta on oikea mittaus (Hyundai Ioniq 38 kWh, versio 2.0.30): ajo jaettiin viiteen osaan, akkua ladattiin
taukojen aikana 61,9 + 9,4 kWh ja puhelimen johto irtosi ajon aikana. Vanha laskenta antoi mahdottoman kapasiteetin
51 kWh (akku uutena 38,3 kWh). Nyt ajo koostuu ajojaksoista: lataus ja mittaamaton ajo jäävät jaksojen väliin,
katkon jälkeen varaustila ja laskurit luetaan uudelleen, ja mahdotonta tulosta ei näytetä. Sama tarkistetaan
jokaisella merkillä niiden omilla ominaisuuksilla (energialaskurit tai pelkkä jännite ja virta, lukutarkkuus).

Ajo: python tests/test_ajojaksot.py [auto ...]
"""
import json
import os
import sys
import tempfile as _tf
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

from akveri import analysis, analysis_ext as ext, polled  # noqa: E402
from akveri.simulator import ESITTELYAUTOT  # noqa: E402
from test_autot_ja_kemiat import _hk, _pdf_check, _sim, _start, _within  # noqa: E402
from test_testityypit import _app, _phase, wait_until  # noqa: E402

AINEISTO = Path(__file__).with_name("ajotesti_ioniq38_veli.json")
# Yksi auto jokaisesta viestiarkkitehtuurista
MERKIT = ["m3-lfp", "ms-85", "kona-64", "id3-58", "leaf-40", "mg4-64"]


# ----------------------------------------------------------------------
# Oikean mittauksen aineisto
# ----------------------------------------------------------------------
def test_vanha_mittaus_ei_nayta_mahdotonta_tulosta():
    a = json.loads(AINEISTO.read_text(encoding="utf-8"))
    meta = {"merkinnat": a["merkinnat"], "osat": a["osat"], "kuorma": a["kuorma"]}
    pu = ext.analyze_discharge({}, meta, "NMC", 88, 38.3, 38.3, "ajotesti", None)
    assert a["vanha_tulos"]["taysi_kwh"] > 50                      # vanha laskenta: mahdoton tulos
    assert not pu["valmis"] and pu.get("mahdoton"), pu
    assert "mahdoton" in pu["syy"]
    # Ilman päätulosta ajotestin raporttia ei rekisteröidä, ja krediitit palautetaan
    syyt = analysis.uskottavuus({"tyyppi": "ajotesti", "yhteenveto": {}, "viite": {"kwh": 38.3}})
    assert syyt and "tarkkuusvaatimusta" in syyt[0]
    # Vanhan mittauksen lataus kasvattaa epävarmuutta, vaikka tulos olisi mahdollinen
    m2 = json.loads(json.dumps(meta))
    m2["merkinnat"]["ajo_loppu"]["laskurit"][1] = m2["merkinnat"]["ajo_alku"]["laskurit"][1] + 75.4
    pu2 = ext.analyze_discharge({}, m2, "NMC", 88, 38.3, 38.3, "ajotesti", None)
    assert pu2["valmis"] and pu2["epavarmuus_osat"]["laskurit"] > 2.0, pu2


def test_lahtovaraus_ei_riita():
    """Oikea mittaus alkoi 40 %:n varauksesta: tulos ei olisi voinut täyttää tarkkuusvaatimusta. Nyt ajotestiä ei
    aloiteta, ja käyttäjälle kerrotaan tarvittava lähtövaraus. Kaikilla merkeillä."""
    with _tf.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        app = _app(tmp)
        for car in MERKIT:
            src = _sim(car, soc=0.42, accel=20)
            try:
                _start(app, src, "ajotesti")
                raise AssertionError(f"{car}: ajotesti alkoi 42 %:n varauksesta")
            except RuntimeError as e:
                assert "lähtövaraus" in str(e), str(e)
                print(f"   {ESITTELYAUTOT[car]['nimi']}: {e}")
            assert not app.recorder.active
            app.disconnect()


def test_ennuste_vastaa_laskentaa():
    """Ajon aikainen tarkkuusennuste vastaa raportin laskentaa (yksi ja useampi jakso, NMC ja LFP)."""
    def merk(soc, cnt, e):
        return {"t": e * 100, "soc_avg": soc, "soc_ui": soc, "laskurit": [cnt, 1000.0], "e_out": e, "e_in": 0.0,
                "i2_out": e * 1e5, "aukot_s": 0.0}
    for chem, nfp in (("NMC", 60.0), ("LFP", 55.0)):
        for jaksot in ([(95, 15)], [(95, 60), (80, 30)], [(92, 70), (90, 50), (75, 10)], [(70, 40)]):
            e, cnt = 0.0, 5000.0
            mk = {"ajojaksot": []}
            for i, (a, b) in enumerate(jaksot):
                A = merk(a, cnt, e)
                d = (a - b) / 100 * nfp
                e, cnt = e + d, cnt + d
                L = merk(b, cnt, e)
                if i == 0:
                    mk["ajo_alku"] = A
                if i < len(jaksot) - 1:
                    mk["ajojaksot"].append({"alku": A, "loppu": L, "syy": "lataus"})
                else:
                    mk["jakso_alku" if i else "ajo_alku"] = A
                    mk["ajo_loppu"] = L
            if not mk["ajojaksot"]:
                del mk["ajojaksot"]
            pu = ext.analyze_discharge({}, {"merkinnat": mk}, chem, 96, nfp, nfp, "ajotesti", None)
            assert pu["valmis"], pu
            if len(jaksot) > 1:
                assert pu["jaksot"] == len(jaksot)
            assert abs(pu["taysi_kwh"] - nfp) / nfp < 0.03, (pu["taysi_kwh"], nfp)
            ennuste = ext.ennusta_epavarmuus_pct(jaksot, chem, 1.0)
            print(f"   {chem} {jaksot}: laskenta ±{pu['soh_epavarmuus_pct']:.2f}, ennuste ±{ennuste:.2f} %-yks.")
            assert abs(ennuste - pu["soh_epavarmuus_pct"]) < 0.35, (ennuste, pu["soh_epavarmuus_pct"])


# ----------------------------------------------------------------------
# Simuloitu auto: lataus ajojen välissä, tauko ja yhteyskatko
# ----------------------------------------------------------------------
def _offline(src, minutes, step=10.0):
    for _ in range(int(minutes * 60 / step)):
        src._step(step)
        src.sim_t += step


def _soc(app):
    st = app.decoder.state
    return st.soc_ui if st.soc_ui is not None else st.soc_avg


def _aja_kunnes(app, src, soc, timeout=400):
    src.set_mode("drive", 30.0)
    assert wait_until(lambda: (_soc(app) or 100) <= soc or not app.recorder.active, timeout), (_soc(app), soc)


def _katko(app, src, sim_s):
    """Johto irti ajon aikana: auto ajaa, mutta tietoja ei tule (sovitin yhdistyy uudelleen samaan istuntoon)."""
    cb = src._cb
    src._cb = None
    loppu = src.sim_t + sim_s
    while src.sim_t < loppu:
        time.sleep(0.02)
    src._cb = cb


def _alku_soc(car):
    """Täysi akku. MG:n akunhallinta ilmoittaa varauksen käyttöalueen sisällä (esim. 2,5–93 %): simuloitua akkua ei
    ladata käyttöalueen yläpuolelle, koska oikea auto ei koskaan lataa sen yli."""
    ik = (_hk(car) or {}).get("soc_ikkuna")
    return min(0.97, ik[1] / 1000 - 0.01) if ik else 0.97


def kaikki_tilanteet(car, tmp):
    nimi = ESITTELYAUTOT[car]["nimi"]
    pm = polled.for_model(_hk(car))
    laskurit = not pm or pm.ELINKAARILASKURIT
    accel = 200 if laskurit else 60
    print(f"== {nimi} ({'energialaskurit' if laskurit else 'jännite ja virta'})")
    app = _app(tmp)
    src = _sim(car, soc=_alku_soc(car), accel=accel, weak_cell=None)
    tid = _start(app, src, "ajotesti")
    _phase(app, "ajo", 300)
    # 1. Ajo ja yhteyskatko kesken ajon (sim. 120 s): laskureilla siltautetaan, ilman niitä jakso päättyy
    _aja_kunnes(app, src, 80)
    _katko(app, src, 120)
    _aja_kunnes(app, src, 55)
    # 2. Tauko: sovellus suljetaan, autoa ladataan ja ajetaan ilman mittausta
    app.recorder.pause()
    app.disconnect()
    src.set_mode("charge", 11.0)
    _offline(src, 90)
    src.set_mode("drive", 30.0)
    _offline(src, 6)
    src.set_mode("park")
    app = _app(tmp)
    app.connect("demo", sim=src)
    assert wait_until(lambda: app.decoder.state.vin and app.decoder.state.soc_avg is not None, 30)
    app.resume_test(tid)
    # 3. Ajo ja lataus kesken ajon, kun yhteys on päällä (latauskaapeli kytketty)
    _aja_kunnes(app, src, 60)
    src.set_mode("charge", 11.0)
    assert wait_until(lambda: (app.recorder.progress() or {}).get("jakso_odottaa") == "lataus", 200), \
        app.recorder.progress()
    assert wait_until(lambda: (_soc(app) or 0) >= 75, 300)
    # 4. Ajo tavoitteeseen ja lepo
    src.set_mode("drive", 30.0)
    assert wait_until(lambda: (app.recorder.progress() or {}).get("tavoite_saavutettu"), 500)
    src.set_mode("park")
    assert wait_until(lambda: not app.recorder.active, 400), app.recorder.vaihe
    t = app.storage.test(tid)
    assert t["tila"] == "valmis", t["tila"]
    r = t["tulos"]
    pu = r["purku"]
    tap = [e["teksti"] for e in app.storage.events(tid)]
    assert pu["valmis"], (pu, r["huomiot"])
    odotetut = 3 if laskurit else 4                  # ilman laskureita myös katko päättää jakson
    assert pu["jaksot"] == odotetut, (pu["jaksot"], tap)
    assert any(x.startswith("Akkua ladattiin mittauksen tauon aikana") and x.endswith("Lataus jätetään laskennan "
                                                                             "ulkopuolelle.") for x in tap), tap
    assert any(x.startswith("Akkua ladataan.") for x in tap), tap
    assert any(x.startswith("Yhteys autoon oli poikki") for x in tap), tap
    if not laskurit:
        assert any(x.startswith("Katkon ajalta ei saatu energiatietoja") for x in tap), tap
    # Jaksojen ulkopuolinen lataus ei näy jarrutusten palautuksena
    if pu.get("palautus_kwh") is not None:
        assert pu["palautus_kwh"] < 0.35 * pu["purku_kwh"], pu
    _within("ajotesti jaksoista", pu["taysi_kwh"], pu["epavarmuus_kwh"], src.nfp, 0.03 * src.nfp)
    assert r["paatulos"]["lahde"] == "Ajotesti", r["huomiot"]
    assert not analysis.uskottavuus(r), analysis.uskottavuus(r)
    _pdf_check(app, tid, ["Purkumittaus ajossa", "ajojaksoa"])
    print(f"   {pu['jaksot']} jaksoa, varaus laski yhteensä {pu['soc_muutos']:.0f} %-yks., "
          f"kunto ±{pu['soh_epavarmuus_pct']:.1f} %-yks.")
    app.disconnect()


def test_lataus_ja_katkot_kaikilla_merkeilla(tmp_path):
    for car in MERKIT:
        with _tf.TemporaryDirectory(dir=str(tmp_path), ignore_cleanup_errors=True) as tmp:
            kaikki_tilanteet(car, tmp)


def test_tarkkuus_ei_riita_paatetaan_heti(tmp_path):
    """Ajo katkeaa latauksiin niin monta kertaa, ettei tarkkuusvaatimusta voi enää saavuttaa: ajotesti päätetään heti,
    syy kerrotaan, eikä raporttia rekisteröidä (krediitit palautetaan)."""
    app = _app(str(tmp_path))
    src = _sim("kona-64", soc=0.80, accel=200, weak_cell=None)
    tid = _start(app, src, "ajotesti")
    _phase(app, "ajo", 300)
    for _ in range(6):
        if not app.recorder.active:
            break
        _aja_kunnes(app, src, (_soc(app) or 80) - 6, 200)
        if not app.recorder.active:
            break
        src.set_mode("charge", 11.0)
        wait_until(lambda: (app.recorder.progress() or {}).get("jakso_odottaa") == "lataus" or not app.recorder.active, 200)
        wait_until(lambda: (_soc(app) or 0) >= 80 or not app.recorder.active, 300)
    src.set_mode("park")
    assert wait_until(lambda: not app.recorder.active, 200), app.recorder.vaihe
    t = app.storage.test(tid)
    tap = [e["teksti"] for e in app.storage.events(tid)]
    assert any(x.startswith("Ajotesti päätettiin") for x in tap), tap
    m = t["tulos"]["meta"]["merkinnat"]
    assert m.get("keskeytetty_tarkkuus"), m.keys()
    assert analysis.uskottavuus(t["tulos"]), "raportti rekisteröitäisiin"
    print("   " + next(x for x in tap if x.startswith("Ajotesti päätettiin")))
    app.disconnect()


def test_lataus_ajon_jalkeen_ennen_levon_loppua(tmp_path):
    """Latauskaapeli kytketään heti ajon jälkeen, ennen kuin lepo on päättynyt: lataus ei saa päätyä tulokseen."""
    app = _app(str(tmp_path))
    src = _sim("kona-64", soc=0.97, accel=200, weak_cell=None)
    tid = _start(app, src, "ajotesti")
    _phase(app, "ajo", 300)
    src.set_mode("drive", 30.0)
    assert wait_until(lambda: (app.recorder.progress() or {}).get("tavoite_saavutettu"), 500)
    src.set_mode("park")
    _phase(app, "lepo_ajo_loppu", 200)
    src.set_mode("charge", 11.0)
    assert wait_until(lambda: "jakso_odottaa" in app.recorder.marks, 200), app.recorder.marks.keys()
    wait_until(lambda: (_soc(app) or 0) >= 40, 300)
    src.set_mode("park")
    assert wait_until(lambda: not app.recorder.active, 400), app.recorder.vaihe
    t = app.storage.test(tid)
    pu = t["tulos"]["purku"]
    tap = [e["teksti"] for e in app.storage.events(tid)]
    assert any(x.startswith("Akkua ladataan ajon jälkeen") for x in tap), tap
    assert pu["valmis"] and not pu.get("jaksot"), pu
    assert pu["soc_loppu"] < 15, pu
    _within("ajotesti, lataus ajon jälkeen", pu["taysi_kwh"], pu["epavarmuus_kwh"], src.nfp, 0.03 * src.nfp)
    app.disconnect()


def test_jarrutus_ei_aloita_latausta(tmp_path):
    """Oikea kapasiteettimittaus (Ioniq, versio 1.0.6): autolla ajettiin lepojakson aikana, ja jarrutuksen lataus
    tunnistettiin latauksen aluksi. Nyt lataus tunnistetaan vasta, kun akusta ei ole otettu ajovirtaa minuuttiin, ja
    jos ajo jatkuu heti tunnistuksen jälkeen, mittaus palaa odottamaan latauksen alkua. Kaikilla viestiarkkitehtuureilla."""
    for car in MERKIT:
        with _tf.TemporaryDirectory(dir=str(tmp_path), ignore_cleanup_errors=True) as tmp:
            app = _app(tmp)
            src = _sim(car, soc=0.5, accel=20, weak_cell=None)
            tid = _start(app, src, "kapasiteetti")
            src.set_mode("drive", 40.0)           # mittaus aloitettiin auton ollessa ajossa
            time.sleep(2.5)
            for _ in range(4):                    # ajo: pitkiä jarrutuksia ja kiihdytyksiä vuorotellen
                src.set_mode("charge", 40.0)      # jarrutus (virta akkuun)
                time.sleep(1.5)
                src.set_mode("drive", 40.0)
                time.sleep(2.5)
            assert app.recorder.vaihe in ("lepo_alku", "odota_lataus"), (car, app.recorder.vaihe)
            src.set_mode("park")
            time.sleep(1.0)
            src.set_mode("charge", 7.0)           # latauskaapeli
            assert wait_until(lambda: app.recorder.vaihe == "lataus", 120), (car, app.recorder.vaihe)
            print(f"   {ESITTELYAUTOT[car]['nimi']}: jarrutukset eivät aloittaneet latausta, latauskaapeli aloitti")
            app.recorder.cancel()
            app.disconnect()
            assert app.storage.test(tid)["tila"] in ("keskeytetty", "peruttu"), app.storage.test(tid)["tila"]


def test_ajo_heti_latauksen_tunnistuksen_jalkeen(tmp_path):
    """Pitkä jarrutus (esim. alamäki) pysähdyksen jälkeen tunnistetaan lataukseksi, mutta ajo jatkuu heti: mittaus palaa
    odottamaan latauksen alkua eikä siirry lepoon latauksen jälkeen."""
    app = _app(str(tmp_path))
    src = _sim("kona-64", soc=0.5, accel=20, weak_cell=None)
    _start(app, src, "kapasiteetti")
    app.recorder.skip_phase()                       # lepo ohitetaan: odotetaan latauksen alkua
    src.set_mode("park")
    time.sleep(4)                                   # yli minuutti ilman ajovirtaa
    src.set_mode("charge", 30.0)
    assert wait_until(lambda: app.recorder.vaihe == "lataus", 60), app.recorder.vaihe
    src.set_mode("drive", 40.0)
    assert wait_until(lambda: app.recorder.vaihe == "odota_lataus", 60), app.recorder.vaihe
    tap = [e["teksti"] for e in app.storage.events(app.recorder.test_id)]
    assert any(x.startswith("Akusta otetaan virtaa, joten lataus ei ollut alkanut") for x in tap), tap
    src.set_mode("park")
    time.sleep(4)
    src.set_mode("charge", 7.0)
    assert wait_until(lambda: app.recorder.vaihe == "lataus", 60), app.recorder.vaihe
    app.recorder.cancel()
    app.disconnect()


def test_raportti_kertoo_miksi_kuntoa_ei_saatu():
    """Kun kuntoa ei saada, syy ja ohje ovat raportin etusivulla; kuntoa mittaamattomista testeistä kerrotaan se.
    Vanhan version merkintä "tulos on tavallista epävarmempi" ei jää ristiriitaan hylätyn tuloksen kanssa."""
    from akveri.analysis import _kunto_puuttuu
    r = {"yhteenveto": {"kunto_pct": None}, "purku": {"valmis": False, "syy": "Varaustila laski vain 4 %-yksikköä."}}
    _kunto_puuttuu(r, "ajotesti", [])
    assert r["yhteenveto"]["kunto_puuttuu"].startswith("Varaustila laski vain 4")
    assert "kapasiteettimittauksella tai täydellä akkutestillä" in r["yhteenveto"]["kunto_puuttuu"]
    r = {"yhteenveto": {"kunto_pct": None}}
    _kunto_puuttuu(r, "kuormitus", [])
    assert r["yhteenveto"]["kunto_puuttuu"].startswith("Tämä testi ei mittaa akun kuntoa.")
    r = {"yhteenveto": {"kunto_pct": 91.0}}
    _kunto_puuttuu(r, "pikatarkastus", [])
    assert "kunto_puuttuu" not in r["yhteenveto"]
    # Tarkistuspalveluun kerrotaan, onko kunto mitattu vai akunhallinnan arvio (myyjä ei voi esittää arviota mittauksena)
    import types
    from akveri.krediitit import Krediitit
    kr = types.SimpleNamespace(storage=types.SimpleNamespace(vehicle=lambda _v: {}))
    for lahde, odotettu in (("Akunhallinnan arvio", "akunhallinta"), ("Kapasiteettimittaus", "mitattu"),
                            ("Ajotesti", "mitattu")):
        t = {"id": 1, "tyyppi": "pikatarkastus", "tulos": {"yhteenveto": {"kunto_pct": 92.0, "kunto_lahde": lahde}}}
        assert Krediitit.yhteenveto(kr, t)["kunto_lahde"] == odotettu
    t = {"id": 1, "tyyppi": "kuormitus", "tulos": {"yhteenveto": {"kunto_pct": None}}}
    assert Krediitit.yhteenveto(kr, t)["kunto_lahde"] is None
    # Liian lyhyt pika-ajotesti ei vahvista akunhallinnan arviota: raporttia ei rekisteröidä
    assert analysis.uskottavuus({"tyyppi": "pika_ajo", "yhteenveto": {"kunto_pct": 92.7}, "purku": {"valmis": False}})
    assert not analysis.uskottavuus({"tyyppi": "pika_ajo", "yhteenveto": {"kunto_pct": 92.7},
                                     "purku": {"valmis": True, "vahvistaa_bms": True}})


if __name__ == "__main__":
    test_vanha_mittaus_ei_nayta_mahdotonta_tulosta()
    test_ennuste_vastaa_laskentaa()
    test_lahtovaraus_ei_riita()
    test_raportti_kertoo_miksi_kuntoa_ei_saatu()
    with _tf.TemporaryDirectory() as j0:
        test_jarrutus_ei_aloita_latausta(Path(j0))
    with _tf.TemporaryDirectory() as j0:
        test_ajo_heti_latauksen_tunnistuksen_jalkeen(Path(j0))
    with _tf.TemporaryDirectory() as juuri:
        for c in sys.argv[1:] or MERKIT:
            with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
                kaikki_tilanteet(c, tmp)
        test_tarkkuus_ei_riita_paatetaan_heti(Path(juuri))
        with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
            test_lataus_ajon_jalkeen_ennen_levon_loppua(Path(tmp))
    print("OK")
