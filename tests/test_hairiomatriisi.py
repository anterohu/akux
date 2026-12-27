"""Häiriötilanteet jokaisella simuloidulla mallilla (merkit, mallit ja akkukemiat).

Jokainen testityyppi ajetaan häiriöiden kanssa, joita oikeissa mittauksissa on tullut tai voi tulla vastaan: ajo
lepojakson aikana, latauksen keskeytyminen, sovelluksen sulkeminen ja lataus tauon aikana, yhteyskatkot, kylmä akku,
liian pieni lähtövaraus, liian lyhyt ajo ja toinen auto jatkettaessa. Jokaisesta mittauksesta tarkistetaan:

* mittaus päättyy hallitusti: joko oikea tulos tarkkuutensa rajoissa tai hylkäys, jossa krediitit palautuvat,
* raportti on siisti (ei puuttuvia arvoja, ei toisen merkin nimeä) ja kertoo kunnon lähteen: mitattu tai
  akunhallinnan arvio – akunhallinnan arviota ei voi esittää mitattuna kuntona.

Ajo: python tests/test_hairiomatriisi.py [auto ...]     (oletuksena kaikki simuloidut mallit)
"""
import os
import sys
import tempfile as _tf
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

from akveri import analysis, polled  # noqa: E402
from akveri.simulator import ESITTELYAUTOT  # noqa: E402
from test_ajojaksot import _alku_soc, _katko, _offline, kaikki_tilanteet  # noqa: E402
from test_autot_ja_kemiat import _hk, _pdf_check, _sim, _start, _within  # noqa: E402
from test_testityypit import _app, _phase, wait_until  # noqa: E402

TULOKSET: list[str] = []


def _pm(car):
    return polled.for_model(_hk(car)) if _hk(car) else None


def _laskurit(car):
    pm = _pm(car)
    return not pm or pm.ELINKAARILASKURIT


def _sallittu(car, tyyppi):
    pm = _pm(car)
    return not pm or tyyppi not in (getattr(pm, "EI_TESTIT", {}) or {})


def _accel(car, nopea=400):
    return nopea if _laskurit(car) else 60


def _soc(app):
    st = app.decoder.state
    return st.soc_ui if st.soc_ui is not None else st.soc_avg


def _valmis(app, tid, timeout=600):
    assert wait_until(lambda: not app.recorder.active and app.recorder.vaihe != "mittarilukema", timeout), \
        app.recorder.vaihe
    t = app.storage.test(tid)
    assert "virhe" not in (t.get("tulos") or {}), (t.get("tulos") or {}).get("virhe")
    return t


def _raportti(app, tid, must=()):
    """Raportti on siisti ja kertoo kunnon lähteen."""
    p, txt = _pdf_check(app, tid, list(must))
    y = (app.storage.test(tid)["tulos"] or {}).get("yhteenveto") or {}
    if y.get("kunto_pct") is not None:
        if y.get("kunto_lahde") == "Akunhallinnan arvio":
            assert "ei mitattu" in txt, "akunhallinnan arvio esitetään raportissa kuin mitattuna"
        else:
            assert "Mitattu:" in txt, "mitatun kunnon lähde puuttuu raportista"
    else:
        assert "Tarkin kunto saadaan" in txt or "Tämä testi ei mittaa akun kuntoa" in txt, \
            "raportti ei kerro, miksi kuntoa ei saatu"
    return txt


def _kirjaa(car, nimi, teksti):
    rivi = f"{car:9s} {nimi:34s} {teksti}"
    TULOKSET.append(rivi)
    print("   " + rivi, flush=True)


# ----------------------------------------------------------------------
# Kapasiteettimittaus
# ----------------------------------------------------------------------
def kapasiteetti_hairioilla(car, tmp):
    """Ajo ja jarrutukset lepojakson aikana, latauksen keskeytyminen ja tauko latauksen aikana (sovellus suljetaan,
    auto latautuu ilman mittausta). Tulos on silti oikea, kunnon lähde on mitattu."""
    if not _sallittu(car, "kapasiteetti"):
        return _kirjaa(car, "kapasiteetti häiriöillä", "ei käytössä tällä mallilla")
    app = _app(tmp)
    src = _sim(car, soc=0.15, accel=20, weak_cell=None)
    tid = _start(app, src, "kapasiteetti")
    src.set_mode("drive", 40.0)                          # mittaus aloitettiin ajossa
    time.sleep(2.5)
    for _ in range(2):
        src.set_mode("charge", 40.0)                     # jarrutus
        time.sleep(1.5)
        src.set_mode("drive", 40.0)
        time.sleep(2.5)
    assert app.recorder.vaihe in ("lepo_alku", "odota_lataus"), app.recorder.vaihe
    src.set_mode("park")
    app.recorder.skip_phase()                            # käyttäjä ohittaa levon
    time.sleep(4)
    src.set_accel(_accel(car))
    src.set_mode("charge", 11.0)
    _phase(app, "lataus", 120)
    assert wait_until(lambda: (_soc(app) or 0) >= 45, 300)
    src.set_mode("park")                                 # latauskaapeli irtosi
    assert wait_until(lambda: "tauko" in app.recorder.marks, 300), "latauksen keskeytymistä ei huomattu"
    src.set_mode("charge", 11.0)                         # lataus jatkuu
    assert wait_until(lambda: (_soc(app) or 0) >= 65, 300)
    # Käyttöliittymä varoittaa etukäteen, jos auto ei ilmoita energialaskureita (tauon latausta ei voi mitata)
    _laskurit = app.decoder.state.total_charge_kwh is not None and app.decoder.state.total_discharge_kwh is not None
    assert app.recorder.progress()["tauko_hylkaa"] is (not _laskurit), car
    app.recorder.pause()                                 # sovellus suljetaan, lataus jatkuu
    app.disconnect()
    _offline(src, 40)
    app = _app(tmp)
    app.connect("demo", sim=src)
    assert wait_until(lambda: app.decoder.state.vin and app.decoder.state.soc_avg is not None, 30)
    app.resume_test(tid)
    _phase(app, "lepo_loppu", 900)
    src.set_mode("park")
    t = _valmis(app, tid, 600)
    r = t["tulos"]
    tap = [e["teksti"] for e in app.storage.events(tid)]
    assert any(x.startswith("Lataus on keskeytynyt") for x in tap), tap
    pt = r.get("paatulos") or {}
    if pt.get("valmis"):
        _within(f"{car} kapasiteetti häiriöillä", pt["taysi_kwh"], pt["epavarmuus_kwh"], src.nfp, 0.03 * src.nfp)
        assert not analysis.uskottavuus(r), analysis.uskottavuus(r)
        _raportti(app, tid, ["Kapasiteettimittaus"])
        _kirjaa(car, "kapasiteetti häiriöillä", f"{pt['taysi_kwh']:.1f} kWh (todellinen {src.nfp:.1f}) "
                                                 f"±{pt['epavarmuus_kwh']:.1f}")
    else:
        # Tarkkuusvaatimus ei täyttynyt: raporttia ei rekisteröidä, syy näkyy etusivulla
        assert analysis.uskottavuus(r), "kunnoton kapasiteettimittaus rekisteröitäisiin"
        _raportti(app, tid)
        print("      kapasiteetti:", {k: (r.get("kapasiteetti") or {}).get(k) for k in ("valmis", "syy", "taysi_kwh", "soh_epavarmuus_pct", "laatu_luokka")})
        print("      huomiot:", r.get("huomiot"))
        _kirjaa(car, "kapasiteetti häiriöillä", "hylätty: " + r["yhteenveto"].get("kunto_puuttuu", "")[:80])
    app.disconnect()


# ----------------------------------------------------------------------
# Pikatarkastus ja pika-ajotesti
# ----------------------------------------------------------------------
def pikatarkastus_kylma(car, tmp):
    """Kylmä akku (2 °C): pikatarkastus valmistuu, raportti kertoo lämpötilasta ja kunnon lähteestä."""
    if not _sallittu(car, "pikatarkastus"):
        app = _app(tmp)
        src = _sim(car, soc=0.6, accel=20)
        try:
            _start(app, src, "pikatarkastus")
            raise AssertionError("pikatarkastus pitäisi olla estetty")
        except RuntimeError as e:
            _kirjaa(car, "pikatarkastus", "estetty: " + str(e)[:70])
        app.disconnect()
        return
    app = _app(tmp)
    src = _sim(car, soc=0.6, accel=20)
    src.temp = src.ambient = 2.0
    tid = _start(app, src, "pikatarkastus")
    t = _valmis(app, tid, 240)
    r = t["tulos"]
    txt = _raportti(app, tid, ["Pikatarkastus"])
    assert "ulkopuolella" in txt, "kylmästä akusta ei kerrota"
    syyt = analysis.uskottavuus(r)
    y = r["yhteenveto"]
    if y.get("kunto_pct") is not None:
        assert y["kunto_lahde"] == "Akunhallinnan arvio" and not syyt
        _kirjaa(car, "pikatarkastus 2 °C", f"kunto {y['kunto_pct']:.1f} % (akunhallinnan arvio, ei mitattu)")
    else:
        assert syyt, "kunnoton pikatarkastus rekisteröitäisiin"
        _kirjaa(car, "pikatarkastus 2 °C", "hylätty: kuntoa ei saatu")
    app.disconnect()


def pika_ajo_liian_lyhyt(car, tmp):
    """Pika-ajotesti lopetetaan kesken: vahvistusta ei saatu, joten raporttia ei rekisteröidä."""
    if not _sallittu(car, "pika_ajo"):
        return _kirjaa(car, "pika-ajotesti liian lyhyt", "ei käytössä tällä mallilla")
    app = _app(tmp)
    src = _sim(car, soc=0.8, accel=_accel(car, 200), weak_cell=None)
    tid = _start(app, src, "pika_ajo")
    _phase(app, "ajo", 120)
    src.set_mode("drive", 20.0)
    s0 = _soc(app)
    assert wait_until(lambda: (_soc(app) or 100) <= s0 - 3, 200)
    src.set_mode("park")
    app.recorder.skip_phase()                            # käyttäjä lopettaa ajon
    if app.recorder.active and app.recorder.vaihe == "lepo_ajo_loppu":
        app.recorder.skip_phase()
    t = _valmis(app, tid, 300)
    r = t["tulos"]
    assert analysis.uskottavuus(r), "liian lyhyt pika-ajotesti rekisteröitäisiin"
    _raportti(app, tid)
    _kirjaa(car, "pika-ajotesti liian lyhyt", "hylätty, krediitit palautuvat")
    app.disconnect()


# ----------------------------------------------------------------------
# Ajotesti ja täysi akkutesti
# ----------------------------------------------------------------------
def ajotesti_lahtovaraus(car, tmp):
    app = _app(tmp)
    src = _sim(car, soc=0.42, accel=20)
    try:
        _start(app, src, "ajotesti")
        raise AssertionError("ajotesti alkoi 42 %:n varauksesta")
    except RuntimeError as e:
        assert "lähtövaraus" in str(e), str(e)
        _kirjaa(car, "ajotesti 42 %:sta", "ei aloitettu: " + str(e).split(". ")[1][:60])
    app.disconnect()


def ajotesti_lataus_ja_katkot(car, tmp):
    kaikki_tilanteet(car, tmp)
    _kirjaa(car, "ajotesti: lataus, tauko, katkot", "tulos oikein (ks. yllä)")


def taysi_tauolla(car, tmp):
    """Täysi akkutesti: ajo keskeytetään, autoa ladataan tauolla, ajo jatkuu ja lopuksi lataus täyteen."""
    app = _app(tmp)
    src = _sim(car, soc=_alku_soc(car), accel=_accel(car, 500), weak_cell=None)
    tid = _start(app, src, "taysi")
    _phase(app, "ajo", 120)
    src.set_mode("drive", 25.0)
    assert wait_until(lambda: (_soc(app) or 100) <= 60, 300)
    app.recorder.pause()
    app.disconnect()
    src.set_mode("charge", 11.0)
    _offline(src, 45)
    src.set_mode("park")
    app = _app(tmp)
    app.connect("demo", sim=src)
    assert wait_until(lambda: app.decoder.state.vin and app.decoder.state.soc_avg is not None, 30)
    app.resume_test(tid)
    src.set_mode("drive", 25.0)
    assert wait_until(lambda: (app.recorder.progress() or {}).get("tavoite_saavutettu") or
                      app.recorder.vaihe not in ("ajo", "lepo_ajo_alku"), 400)
    src.set_mode("park")
    _phase(app, "odota_lataus", 200)
    src.set_mode("charge", 11.0)
    _phase(app, "lepo_loppu", 900)
    src.set_mode("park")
    t = _valmis(app, tid, 600)
    r = t["tulos"]
    pt = r.get("paatulos") or {}
    for k_ in ("kapasiteetti", "purku", "yhdistetty"):
        x = r.get(k_) or {}
        print(f"      {k_}:", {k: x.get(k) for k in ("valmis", "taysi_kwh", "epavarmuus_kwh", "soc_alku", "soc_loppu",
                                                     "dsoc", "soc_muutos", "jaksot", "laatu_luokka", "katkot_kwh")})
    assert pt.get("valmis"), r["huomiot"]
    _within(f"{car} täysi akkutesti tauolla", pt["taysi_kwh"], pt["epavarmuus_kwh"], src.nfp, 0.03 * src.nfp)
    assert not analysis.uskottavuus(r)
    _raportti(app, tid, ["Täysi akkutesti"])
    _kirjaa(car, "täysi akkutesti, lataus tauolla", f"{pt['taysi_kwh']:.1f} kWh (todellinen {src.nfp:.1f}), "
                                                    f"lähde {pt['lahde']}")
    app.disconnect()


def toinen_auto_jatkettaessa(car, tmp):
    """Mittausta ei voi jatkaa toisella autolla (eri valmistenumero)."""
    app = _app(tmp)
    src = _sim(car, soc=_alku_soc(car), accel=20)
    tid = _start(app, src, "ajotesti")
    _phase(app, "ajo", 120)
    app.recorder.pause()
    app.disconnect()
    muu = next(c for c in ESITTELYAUTOT if c != car and _hk(c) is None) if _hk(car) else "kona-64"
    src2 = _sim(muu, soc=0.9, accel=20)
    app = _app(tmp)
    app.connect("demo", sim=src2)
    assert wait_until(lambda: app.decoder.state.vin and app.decoder.state.soc_avg is not None, 30)
    try:
        app.resume_test(tid)
        assert wait_until(lambda: not app.recorder.active, 60), "mittaus jatkui toisella autolla"
    except (RuntimeError, ValueError) as e:
        _kirjaa(car, "jatko toisella autolla", "estetty: " + str(e)[:60])
    else:
        _kirjaa(car, "jatko toisella autolla", "keskeytetty")
    assert app.storage.test(tid)["tila"] != "valmis" or analysis.uskottavuus(app.storage.test(tid)["tulos"])
    app.disconnect()


# ----------------------------------------------------------------------
# Kuormitus, pikalataus ja itsepurkaus
# ----------------------------------------------------------------------
def kuormitus_katkolla(car, tmp):
    if not _sallittu(car, "kuormitus"):
        return _kirjaa(car, "kuormitus katkolla", "ei käytössä tällä mallilla")
    app = _app(tmp)
    src = _sim(car, soc=0.7, accel=4, weak_cell=None)
    tid = _start(app, src, "kuormitus")
    _phase(app, "kuormitus", 60)
    src.set_mode("kiihdytys")
    assert wait_until(lambda: app.recorder.load_events >= 3, 120)
    _katko(app, src, 30)
    assert wait_until(lambda: app.recorder.load_events >= 6, 180)
    src.set_mode("park")
    t = _valmis(app, tid, 120)
    k = t["tulos"].get("kuorma") or {}
    assert k.get("r_akku_mohm"), t["tulos"]["huomiot"]
    true_r = sum(src.r_cell) * 1000
    assert abs(k["r_akku_mohm"] - true_r) / true_r < 0.15, (k["r_akku_mohm"], true_r)
    _raportti(app, tid, ["Kuormitustesti"])
    _kirjaa(car, "kuormitus katkolla", f"resistanssi {k['r_akku_mohm']:.0f} mΩ (todellinen {true_r:.0f})")
    app.disconnect()


def pikalataus_keskeytyy(car, tmp):
    if not _sallittu(car, "pikalataus"):
        return _kirjaa(car, "pikalataus keskeytyy", "ei käytössä tällä mallilla")
    app = _app(tmp)
    src = _sim(car, soc=0.15, accel=60, dc_kw=100.0)
    tid = _start(app, src, "pikalataus")
    _phase(app, "odota_pikalataus", 30)
    src.set_mode("pikalataus")
    _phase(app, "pikalataus", 30)
    assert wait_until(lambda: (app.decoder.state.soc_avg or 0) > 45, 300)
    src.set_mode("park")                                 # laturi katkaisi latauksen
    t = _valmis(app, tid, 300)
    dc = t["tulos"].get("pikalataus") or {}
    assert dc.get("huipputeho_kw"), t["tulos"]["huomiot"]
    _raportti(app, tid, ["Pikalataustesti"])
    _kirjaa(car, "pikalataus keskeytyy 45 %:ssa", f"huippu {dc['huipputeho_kw']:.0f} kW, "
                                                   f"{dc.get('energia_kwh', 0):.1f} kWh")
    app.disconnect()


def itsepurkaus_latauksella(car, tmp):
    """Autoa ladataan itsepurkaustestin seisonnan aikana: tulosta ei esitetä luotettavana itsepurkautumisena."""
    if not _sallittu(car, "itsepurkaus") or (_pm(car) and not _pm(car).ITSEPURKAUS_OK):
        return _kirjaa(car, "itsepurkaus, lataus seisonnassa", "ei käytössä tällä mallilla")
    app = _app(tmp)
    lfp = ESITTELYAUTOT[car]["opts"].get("chem") == "LFP"
    src = _sim(car, soc=0.95 if lfp else 0.6, accel=20, weak_cell=None)
    tid = _start(app, src, "itsepurkaus")
    _phase(app, "odotus", 150)
    src.set_mode("charge", 7.0)
    time.sleep(5)
    src.set_mode("park")
    src.set_accel(600)
    assert wait_until(lambda: not app.recorder.active or app.recorder.vaihe == "itse_loppu", 200)
    src.set_accel(20)
    t = _valmis(app, tid, 300)
    r = t["tulos"]
    tap = [e["teksti"] for e in app.storage.events(tid)]
    sd = r.get("itsepurkaus") or {}
    assert any(x.startswith("Akkua ladattiin seisonnan aikana") for x in tap), tap
    assert sd.get("ladattu") and sd.get("luokka") is None, sd.get("luokka")
    assert analysis.uskottavuus(r), "itsepurkaustesti, jonka aikana akkua ladattiin, rekisteröitäisiin"
    _raportti(app, tid)
    _kirjaa(car, "itsepurkaus, lataus seisonnassa", "lataus huomattu, hylätty, krediitit palautuvat")
    app.disconnect()


SKENAARIOT = [ajotesti_lahtovaraus, pikatarkastus_kylma, pika_ajo_liian_lyhyt, kuormitus_katkolla,
              pikalataus_keskeytyy, itsepurkaus_latauksella, toinen_auto_jatkettaessa, kapasiteetti_hairioilla,
              taysi_tauolla, ajotesti_lataus_ja_katkot]


def aja(car, valinta=None):
    print(f"== {ESITTELYAUTOT[car]['nimi']}", flush=True)
    virheet = []
    for f in SKENAARIOT:
        if valinta and f.__name__ not in valinta:
            continue
        with _tf.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            try:
                f(car, tmp)
            except Exception as e:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                virheet.append(f"{car} {f.__name__}: {e!r}"[:300])
                _kirjaa(car, f.__name__, "VIRHE")
    return virheet


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    valinta = [a[2:] for a in sys.argv[1:] if a.startswith("--")]
    autot = args or list(ESITTELYAUTOT)
    kaikki_virheet = []
    for c in autot:
        kaikki_virheet += aja(c, valinta)
    print("\nYhteenveto:")
    print("\n".join(TULOKSET))
    if kaikki_virheet:
        print("\nVIRHEET:\n" + "\n".join(kaikki_virheet))
        sys.exit(1)
    print("OK")
