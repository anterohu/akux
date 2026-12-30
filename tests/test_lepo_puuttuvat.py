"""Levossa lukematta jääneet kennoryhmät kaikilla esittelyautoilla (versio 2.0.29).

Oikeassa Model 3 -mittauksessa (00011) sovitin pudotti yhden kennoryhmäviestin koko ajon jälkeisen levon ajan, ja lepo
päättyi ilman sitä. Nyt tasaantumisen jälkeen odotetaan puuttuvia ryhmiä enintään TAYDENNYS_S. Sama tarkistetaan
jokaisella merkillä: kyselyihin perustuvissa autoissa kyselyn vastaus voi jäädä saamatta samalla tavalla.

Ajo: python tests/test_lepo_puuttuvat.py [auto ...]
"""
import os
import sys
import tempfile as _tf
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

from akveri.simulator import ESITTELYAUTOT  # noqa: E402
from test_autot_ja_kemiat import _n_arvot, _sim, _start  # noqa: E402
from test_testityypit import _app, _phase, wait_until  # noqa: E402

# Yksi auto kustakin alustasta: kaikki merkit, ilman että testi kestää kohtuuttomasti
# BYD ei ole mukana tässä testissä: se ilmoittaa kennot karkeasti lohkoittain (Atto 3: 10 lohkoa = 20 arvoa), jolloin
# kolmen arvon pudotus ylittää tasaantumisen 90 %:n datakynnyksen. Lohkomuotoinen lukutapa katetaan MG4:llä (24 lohkoa).
EDUSTAJAT = ["m3-lfp", "ms-85", "kona-64", "ioniq-28", "ev6-77", "ev9-100", "leaf-40", "ariya-87", "id3-58", "id7-86", "mg4-64", "e208-50"]


def _aja(car, tmp, saapuu_s):
    """Ajotestin lepo ennen ajoa niin, että kolme kennoryhmää ei tule perille levon alussa (saapuu_s sekuntia levon
    alusta; None = ei koskaan). Palauttaa (levossa luettujen määrä, kaikkien määrä, nähtiinkö odotus)."""
    app = _app(tmp)
    # Lähtövaraus riittää ajotestiin kaikilla kemioilla (versio 1.0.8: ajotestiä ei aloiteta liian pienestä varauksesta)
    src = _sim(car, soc=0.97, accel=20)
    n = _n_arvot(src)
    pois = {n // 2, n // 2 + 1, n // 2 + 2}
    dec = app.decoder
    alkuperainen = dec._brick_value

    def suodata(t, k, v):
        r = app.recorder
        lepo = r.vaihe == "lepo_ajo_alku" and r.rest_since is not None
        # Puuttuvat ryhmät saapuvat 40 s levon vähimmäisajan jälkeen (vähimmäisaika riippuu lukutarkkuudesta, versio 1.0.8)
        raja = None if saapuu_s is None else saapuu_s - 60 + (r.tas.min_s if r.tas else 60)
        if k in pois and lepo and (raja is None or t - r.rest_since < raja):
            return          # sovitin pudotti viestin (tai kyselyn vastaus ei tullut perille)
        alkuperainen(t, k, v)
    dec._brick_value = suodata
    tid = _start(app, src, "ajotesti")
    _phase(app, "lepo_ajo_alku", 60)
    odotus = []

    def seuraa():
        z = (app.recorder.progress() or {}).get("tasaantuminen") or {}
        if z.get("tasaantunut") and z.get("puuttuu"):
            odotus.append(z["puuttuu"])
        return app.recorder.vaihe == "ajo"
    assert wait_until(seuraa, 240, 0.05), f"{car}: lepo ei päättynyt ({app.recorder.vaihe})"
    snap = next(x for x in app.storage.snapshots(tid) if x["nimi"] == "ajo_alku")["data"]
    assert snap.get("kennot_levosta"), "levon kennokuva"
    luettu = sum(1 for x in snap["kennot"][:n] if x)
    app.recorder.cancel()
    app.disconnect()
    assert tid
    return luettu, n, bool(odotus), max(odotus) if odotus else 0


def tarkista(car, tmp_juuri):
    nimi = ESITTELYAUTOT[car]["nimi"]
    with _tf.TemporaryDirectory(dir=tmp_juuri, ignore_cleanup_errors=True) as tmp:
        luettu, n, odotettiin, puuttui = _aja(car, tmp, saapuu_s=100)
    assert luettu == n, f"{nimi}: puuttuvat ryhmät saatiin levon aikana, mutta luettu {luettu}/{n}"
    assert odotettiin and puuttui == 3, f"{nimi}: tasaantumisen jälkeen ei odotettu puuttuvia ({puuttui})"
    with _tf.TemporaryDirectory(dir=tmp_juuri, ignore_cleanup_errors=True) as tmp:
        luettu2, n2, odotettiin2, _ = _aja(car, tmp, saapuu_s=None)
    assert luettu2 == n2 - 3, f"{nimi}: ryhmiä ei koskaan tullut, lepo päättyi silti ({luettu2}/{n2})"
    print(f"   {nimi}: odotettiin 3 puuttuvaa, saatiin {luettu}/{n}; ilman niitä lepo päättyi {luettu2}/{n2}")


def test_lepo_odottaa_puuttuvia_kaikilla_merkeilla(tmp_path):
    for car in EDUSTAJAT:
        tarkista(car, str(tmp_path))


if __name__ == "__main__":
    autot = sys.argv[1:] or EDUSTAJAT
    with _tf.TemporaryDirectory() as juuri:
        for c in autot:
            tarkista(c, juuri)
    print("OK")
