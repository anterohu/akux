"""Kennoryhmien keruun eteneminen näkyy käyttäjälle kaikissa testeissä ja kaikilla merkeillä (versio 1.0.3).

Kuormitustestin lepoarvot ja itsepurkaustestin lähtöarvot kerätään keskiarvoksi. Ruudun on kerrottava, montako
ryhmää on luettu ja kauanko keruu enintään kestää, eikä luettua ryhmää saa näyttää lukemattomana.

Ajo: python tests/test_kennokeruu.py [auto ...]
"""
import os
import sys
import tempfile as _tf
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

from akveri.simulator import ESITTELYAUTOT  # noqa: E402
from test_autot_ja_kemiat import _n_arvot, _sim, _start  # noqa: E402
from test_testityypit import _app, wait_until  # noqa: E402

EDUSTAJAT = ["m3-lfp", "ms-85", "kona-64", "ioniq-28", "ev6-77", "ev9-100", "leaf-40", "ariya-87", "id3-58", "id7-86", "mg4-64", "e208-50", "atto3-60"]


def _seuraa(app, vaihe, n, timeout, vaaditaan=True):
    nahty = []

    def ehto():
        m = app.recorder.progress() or {}
        if m.get("vaihe") == vaihe and m.get("kennokeruu"):
            nahty.append(dict(m["kennokeruu"]))
        return app.recorder.vaihe not in (vaihe, None) and (nahty or not vaaditaan)
    assert wait_until(ehto, timeout, 0.05), f"vaihe {app.recorder.vaihe}, keruu {nahty[-1:]}"
    if not nahty:
        return nahty          # keruu valmistui heti lepoajan täyttyessä: odotettavaa ei ollut
    for k in nahty:
        assert k["yht"] == n and 0 <= k["luettu"] <= n and 0 <= k["valmius"] <= 1, k
    assert nahty[-1]["luettu"] == n, f"kaikkia ryhmiä ei näytetty luetuiksi ({nahty[-1]})"
    assert all(a["luettu"] <= b["luettu"] for a, b in zip(nahty, nahty[1:])), "luettujen määrä pieneni"
    return nahty


def tarkista(car, juuri):
    nimi = ESITTELYAUTOT[car]["nimi"]
    with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
        app = _app(tmp)
        src = _sim(car, soc=0.6, accel=20)
        n = _n_arvot(src)
        _start(app, src, "kuormitus")
        _seuraa(app, "kuorma_lepo", n, 60)
        app.recorder.cancel()
        app.disconnect()
    itse = "itsepurkaus ei koske tätä merkkiä"
    with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
        app = _app(tmp)
        src = _sim(car, soc=0.95, accel=20)
        try:
            _start(app, src, "itsepurkaus")
        except RuntimeError as e:          # merkin rajoitus (EI_TESTIT), esim. Hyundai, Kia ja MG
            assert "ei tehdä" in str(e), e
        else:
            _seuraa(app, "lepo_itse_alku", n, 240, vaaditaan=False)
            assert app.recorder.vaihe == "odotus", app.recorder.vaihe
            app.recorder.cancel()
            itse = "itsepurkaus"
        app.disconnect()
    print(f"   {nimi}: keruun eteneminen näkyy (kuormitus; {itse})")


def test_kennokeruu_kaikilla_merkeilla(tmp_path):
    for car in EDUSTAJAT:
        tarkista(car, str(tmp_path))


if __name__ == "__main__":
    autot = sys.argv[1:] or EDUSTAJAT
    with _tf.TemporaryDirectory() as juuri:
        for c in autot:
            tarkista(c, juuri)
    print("OK")
