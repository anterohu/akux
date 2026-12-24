"""Pikatarkastus, kun auto lähettää osan kennoryhmistä harvoin (oikea Model 3 -mittaus 00014, versio 1.0.0).

Mittauksessa 00014 ryhmät 16–18 tulivat ensimmäisen kerran vasta 2,5 minuutin kohdalla ja harvoin sen jälkeen.
Tarkastus odotti 5 minuutin enimmäisaikaan asti, eikä ruutu kertonut miksi. Nyt tasaantumisen jälkeen harvoin
tulevia ryhmiä odotetaan minuutti ja kokonaan puuttuvia enintään kolme minuuttia, ja ruutu kertoo, mitä luetaan ja
kauanko odotus enintään kestää. Lisäksi mittarilukeman voi kirjoittaa jo mittauksen aikana.

Ajo: python tests/test_pika_harvat.py [auto ...]
"""
import os
import sys
import tempfile as _tf
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

from akveri.simulator import ESITTELYAUTOT  # noqa: E402
from akveri import recorder as rec  # noqa: E402
_ALKUP = (rec.TAYDENNYS_S, rec.PIKA_TAYDENNYS_S, rec.PIKA_TAYDENNYS_MAX_S)
from test_autot_ja_kemiat import _n_arvot, _sim, _start  # noqa: E402
from test_testityypit import _app, wait_until  # noqa: E402

# Pikatarkastus tehdään kaikille merkeille paitsi Hyundaille ja Kialle (hkmc.EI_TESTIT)
EDUSTAJAT = ["m3-lfp", "ms-85", "leaf-40", "id3-58", "mg4-64"]
ACCEL = 20


def _aja(car, tmp, harva):
    """harva: 'harvoin' = kolme ryhmää tulee vasta 150 s kohdalla ja sen jälkeen joka kymmenes viesti;
    'ei_koskaan' = ryhmiä ei tule lainkaan. Palauttaa (kesto_s, huomiot, nähdyt odotustiedot, luettu, n)."""
    # Nopeutetussa simulaatiossa lukukierroksiin liittyvät odotukset venyvät nopeutuksen verran (recorder._ika_kerroin).
    # Lyhennetään ne niin, että ne vastaavat oikean auton aikoja (60 s ja 180 s mittausaikaa).
    rec.TAYDENNYS_S, rec.PIKA_TAYDENNYS_S, rec.PIKA_TAYDENNYS_MAX_S = 60 / ACCEL, 60 / ACCEL, 180 / ACCEL
    app = _app(tmp)
    src = _sim(car, soc=0.6, accel=ACCEL)
    n = _n_arvot(src)
    pois = {n // 2, n // 2 + 1, n // 2 + 2}
    dec = app.decoder
    alkuperainen = dec._brick_value
    laskuri = {"i": 0}

    def suodata(t, k, v):
        r = app.recorder
        if harva == "hidas":
            # Auto lähettää kaikkia kennotietoja hitaasti (mittaus 00015): vain joka viides viesti tulee perille
            laskuri["i"] += 1
            if laskuri["i"] % 5:
                return
            alkuperainen(t, k, v)
            return
        if k in pois and r.active and r.t_start is not None:
            if harva == "ei_koskaan" or t - r.t_start < 150:
                return
            laskuri["i"] += 1
            if laskuri["i"] % 10:
                return
        alkuperainen(t, k, v)
    dec._brick_value = suodata
    tid = _start(app, src, "pikatarkastus")
    t0 = app.recorder.t_start
    odotus = []

    def seuraa():
        m = app.recorder.progress() or {}
        if m.get("pika_taydennys"):
            odotus.append(m["pika_taydennys"])
        return not app.recorder.active
    assert wait_until(seuraa, 400 / ACCEL * 3, 0.05), f"{car}: tarkastus ei päättynyt ({app.recorder.vaihe})"
    t = app.storage.test(tid)
    assert t["tila"] == "valmis", t["tila"]
    snap = next(x for x in app.storage.snapshots(tid) if x["nimi"] == "pikatarkastus_ka")["data"]
    luettu = sum(1 for x in snap["kennot"][:n] if x)
    kesto = (t["paattynyt"] or 0) - t0 if t.get("paattynyt") else None
    huomiot = " ".join(app.recorder.notes)
    app.disconnect()
    rec.TAYDENNYS_S, rec.PIKA_TAYDENNYS_S, rec.PIKA_TAYDENNYS_MAX_S = _ALKUP
    return kesto, huomiot, odotus, luettu, n


def tarkista(car, juuri):
    nimi = ESITTELYAUTOT[car]["nimi"]
    with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
        kesto, huomiot, odotus, luettu, n = _aja(car, tmp, "harvoin")
    assert luettu == n, f"{nimi}: harvoin tulevat ryhmät puuttuvat raportista ({luettu}/{n})"
    assert kesto is not None and kesto < 290, f"{nimi}: tarkastus odotti enimmäisaikaan asti ({kesto} s)"
    assert "Kaikkien kennoryhmien jännitteitä ei saatu" not in huomiot, f"{nimi}: turha huomio ({huomiot})"
    assert odotus and any(o.get("puuttuu") or o.get("varmistus") for o in odotus), f"{nimi}: odotus ei näkynyt käyttäjälle"
    # Kerran luettua ryhmää ei näytetä lukemattomana (mittaus 00015: ruutu väitti 88 ryhmää lukemattomaksi)
    assert all((o.get("puuttuu") or 0) <= 3 for o in odotus), f"{nimi}: lukemattomia liikaa ({odotus[:3]})"
    assert all(o["jaljella_s"] <= 180 / ACCEL + 1 for o in odotus), f"{nimi}: odotusaika väärin ({odotus[:3]})"
    with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
        kesto2, huomiot2, odotus2, luettu2, n2 = _aja(car, tmp, "ei_koskaan")
    assert luettu2 == n2 - 3, f"{nimi}: ({luettu2}/{n2})"
    assert "Kaikkien kennoryhmien jännitteitä ei saatu" in huomiot2, f"{nimi}: huomio puuttuu"
    with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
        kesto3, huomiot3, odotus3, luettu3, n3 = _aja(car, tmp, "hidas")
    assert luettu3 == n3 and "Kaikkien kennoryhmien jännitteitä ei saatu" not in huomiot3, f"{nimi}: hidas ({luettu3}/{n3})"
    assert not any(o.get("puuttuu") for o in odotus3), f"{nimi}: luetut ryhmät näytettiin lukemattomina ({odotus3[:3]})"
    print(f"   {nimi}: harvoin tulevat ryhmät luettu {luettu}/{n}; ilman niitä valmis, huomio raportissa; hidas lähetys "
          f"{luettu3}/{n3} ilman lukemattomia")


def test_pika_harvoin_tulevat_ryhmat_kaikilla_merkeilla(tmp_path):
    for car in EDUSTAJAT:
        tarkista(car, str(tmp_path))


def test_mittarilukema_kysytaan_lopussa(tmp_path):
    """Kun auto ei ilmoita mittarilukemaa, sitä ei odoteta: se kysytään vasta, kun tarkastus on muuten valmis."""
    app = _app(str(tmp_path))
    src = _sim("m3-lfp", soc=0.6, accel=ACCEL)
    app.decoder._aseta_mittarilukema = lambda km: None       # auto ei lähetä mittarilukemaa
    tid = _start(app, src, "pikatarkastus")
    src.simulated = False                                    # kuten oikea auto: lukema kysytään
    assert wait_until(lambda: app.recorder.vaihe == "mittarilukema", 120, 0.05), app.recorder.vaihe
    assert not (app.recorder.progress() or {}).get("kysy_mittarilukema")
    app.recorder.anna_mittarilukema(123456)
    assert wait_until(lambda: not app.recorder.active, 30)
    t = app.storage.test(tid)
    assert t["tila"] == "valmis" and float(t["mittarilukema"]) == 123456
    app.disconnect()

if __name__ == "__main__":
    autot = sys.argv[1:] or EDUSTAJAT
    with _tf.TemporaryDirectory() as juuri:
        for c in autot:
            tarkista(c, juuri)
        test_mittarilukema_kysytaan_lopussa(Path(juuri))
    print("OK")
