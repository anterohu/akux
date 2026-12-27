"""Yksittäinen vioittunut virtalukema ei saa ohjata mittausta (versio 2.0.30).

Oikea Model 3 -ajotesti (00012): 4,9 s mittauksen alusta sovittimelta tuli yksi vioittunut 0x132-viesti
(328C8C0C5300 → 358,9 V, −321 A) seisovasta autosta. Ohjelma päätti auton lähteneen liikkeelle, lepo päättyi 5 sekunnissa
ja näytölle tuli "Lepo valmis". Nyt vaihepäätökset tehdään viiden viimeisimmän lukeman mediaanista. Sama tarkistetaan
kaikilla merkeillä: kyselyihin perustuvissa autoissa vioittunut vastaus voi antaa yhtä lailla mahdottoman virran.

Ajo: python tests/test_virhepiikki.py [auto ...]
"""
import os
import sys
import tempfile as _tf
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

from akveri.decoder import ID_HV  # noqa: E402
from akveri.simulator import ESITTELYAUTOT  # noqa: E402
from test_autot_ja_kemiat import _sim, _start  # noqa: E402
from test_testityypit import _app, _phase, wait_until  # noqa: E402

VIALLINEN_0x132 = bytes.fromhex("328C8C0C5300")      # oikeasta mittauksesta 00012
EDUSTAJAT = ["m3-lfp", "ms-85", "kona-64", "ioniq-28", "ev6-77", "leaf-40", "id3-58", "mg4-64"]


def _aja(car, tmp):
    app = _app(tmp)
    src = _sim(car, soc=0.95, accel=20)
    tid = _start(app, src, "ajotesti")
    _phase(app, "lepo_ajo_alku", 60)
    r = app.recorder
    assert wait_until(lambda: r.rest_since is not None, 30)
    time.sleep(0.5)
    st = app.decoder.state
    t = app.source.now() if hasattr(app.source, "now") else time.time()
    if car.startswith(("m3", "my")):
        app.decoder.feed(t, ID_HV, VIALLINEN_0x132)       # sama viesti kuin oikeassa mittauksessa
    # Vioittunut lukema sellaisena kuin se oikeassa mittauksessa meni läpi: akunhallinnan tila ja kuuntelija saavat
    # saman mahdottoman virran seisovasta autosta (kaikilla merkeillä), seuraava viesti on taas normaali.
    with r.lock:
        v0, i0 = st.pack_v, st.pack_i
        st.pack_v, st.pack_i = (v0 or 350.0) + 11.8, -321.2
        r._on_hv(t + 0.02, st.pack_v, st.pack_i)
        st.pack_v, st.pack_i = v0, i0
    time.sleep(0.3)
    assert r.vaihe == "lepo_ajo_alku", f"{car}: yksittäinen virtapiikki aloitti ajon"
    assert wait_until(lambda: r.vaihe == "ajo", 240, 0.05), f"{car}: lepo ei päättynyt ({r.vaihe})"
    ajo = r.marks["ajo_alku"]
    assert not ajo["ohitettu"] and ajo["tasaantunut"], ajo
    assert r.progress()["lepo_tila"] == "valmis"
    tap = " ".join(e["teksti"] for e in app.storage.events(tid))
    assert "lähti liikkeelle ennen" not in tap, tap
    r.cancel()
    app.disconnect()


def _aja_oikea_lahto(tmp):
    """Oikea lähtö (virta pysyy suurena) aloittaa ajon edelleen heti."""
    app = _app(tmp)
    src = _sim("m3-lfp", soc=0.95, accel=20)
    _start(app, src, "ajotesti")
    _phase(app, "lepo_ajo_alku", 60)
    r = app.recorder
    t0 = time.time()
    for k in range(6):
        r._on_hv(t0 + k * 0.3, 340.0, 120.0)
    assert r.vaihe == "ajo" and r.marks["ajo_alku"]["ohitettu"] and r.progress()["lepo_tila"] == "auto_liikkui"
    r.cancel()
    app.disconnect()


def test_virhepiikki_ei_ohjaa_mittausta(tmp_path):
    for car in EDUSTAJAT:
        with _tf.TemporaryDirectory(dir=str(tmp_path), ignore_cleanup_errors=True) as tmp:
            _aja(car, tmp)
    with _tf.TemporaryDirectory(dir=str(tmp_path), ignore_cleanup_errors=True) as tmp:
        _aja_oikea_lahto(tmp)


if __name__ == "__main__":
    with _tf.TemporaryDirectory() as juuri:
        for c in sys.argv[1:] or EDUSTAJAT:
            with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
                _aja(c, tmp)
                print("   OK", ESITTELYAUTOT[c]["nimi"])
        with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
            _aja_oikea_lahto(tmp)
            print("   OK oikea lähtö aloittaa ajon")
    print("OK")
