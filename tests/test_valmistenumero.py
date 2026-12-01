"""Valmistenumeron tarkistus mittauksen aikana (versio 2.0.29).

Mittauksen voi aloittaa ennen kuin auto on lähettänyt valmistenumeronsa. Kun numero saadaan, se verrataan valittuun
autoon: väärästä autosta ei tehdä raporttia. Vanhan auton numeroa ei saa käyttää, jos sovitin on välillä ollut irti.
"""
import os
import sys
import tempfile as _tf
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

from akveri.decoder import ID_VIN, TUORE_S, TeslaDecoder  # noqa: E402
from akveri.simulator import BatterySimulator  # noqa: E402
from test_testityypit import _app, wait_until  # noqa: E402


def _vin_viestit(vin):
    """Auto lähettää numeron toistuvasti; kukin viesti kahdesti, koska viestin pituus hyväksytään vasta toistosta."""
    raw = vin.encode("ascii")
    osat = [bytes([0x10]) + raw[0:7], bytes([0x11]) + raw[7:14], bytes([0x12]) + raw[14:17] + b"\x00" * 4]
    return osat + osat


def test_vaarasta_autosta_ei_tehda_raporttia(tmp_path):
    app = _app(str(tmp_path))
    src = BatterySimulator(soc=0.9, accel=20, weak_cell=None)
    app.connect("demo", sim=src)
    assert wait_until(lambda: app.decoder.state.vin and app.decoder.state.brick_count, 30)
    oikea = app.decoder.state.vin
    vaara = "5YJ3E7EB0LF000001"
    assert vaara != oikea
    vid = app.storage.add_vehicle({"vin": vaara, "nimi": "Toinen auto"})
    tid = app.start_test(vehicle_id=vid, tyyppi="ajotesti", mittarilukema=None, mittaaja="Testi")
    assert wait_until(lambda: not app.recorder.active, 60), "mittaus jatkui väärällä autolla"
    t = app.storage.test(tid)
    assert t["tila"] == "keskeytetty" and "yhteenveto" not in (t["tulos"] or {}), t["tila"]
    tap = " ".join(e["teksti"] for e in app.storage.events(tid))
    assert oikea in tap and vaara in tap and "Väärästä autosta ei tehdä raporttia" in tap, tap
    app.disconnect()


def test_oikealla_autolla_mittaus_jatkuu(tmp_path):
    app = _app(str(tmp_path))
    src = BatterySimulator(soc=0.9, accel=20, weak_cell=None)
    app.connect("demo", sim=src)
    assert wait_until(lambda: app.decoder.state.vin and app.decoder.state.brick_count, 30)
    vid = app.storage.add_vehicle({"vin": app.decoder.state.vin.lower(), "nimi": "Oma auto"})
    tid = app.start_test(vehicle_id=vid, tyyppi="ajotesti", mittarilukema=None, mittaaja="Testi")
    assert wait_until(lambda: app.recorder.vaihe == "ajo", 120), app.recorder.vaihe
    assert app.recorder.active and app.recorder.test_id == tid
    app.recorder.cancel()
    app.disconnect()


def test_katkon_jalkeen_valmistenumero_luetaan_uudelleen():
    """Sovitin siirrettiin toiseen autoon kesken yhteyden: edellisen auton numero ei jää voimaan."""
    d = TeslaDecoder()
    for m in _vin_viestit("5YJ3E7EB0LF654321"):
        d.feed(10.0, ID_VIN, m)
    assert d.state.vin == "5YJ3E7EB0LF654321"
    d.feed(10.0 + TUORE_S / 2, ID_VIN, _vin_viestit("5YJ3E7EB0LF654321")[0])
    assert d.state.vin == "5YJ3E7EB0LF654321", "lyhyt tauko ei nollaa numeroa"
    d.feed(10.0 + TUORE_S * 3, 0x132, bytes(8))
    assert d.state.vin is None, "katkon jälkeen numero luetaan uudelleen"
    for m in _vin_viestit("LRW3E7FA4LC110444"):
        d.feed(10.0 + TUORE_S * 3 + 1, ID_VIN, m)
    assert d.state.vin == "LRW3E7FA4LC110444"
