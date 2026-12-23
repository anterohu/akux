"""Androidin etualapalvelu vain mittauksen ajaksi: ohjelma pyytää etualaa mittauksen alkaessa, vapauttaa sen
mittauksen päätyttyä ja yrittää uudelleen, jos Android ei sallinut etualaa (sovellus oli taustalla)."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from akveri import app as app_module  # noqa: E402


def _kutsut(vastaukset):
    kutsut = []

    def hook(on):
        kutsut.append(on)
        return vastaukset.pop(0) if vastaukset else True
    return kutsut, hook


def test_etuala_pyydetään_kerran_ja_vapautetaan(monkeypatch):
    kutsut, hook = _kutsut([])
    monkeypatch.setattr(app_module, "KEEP_AWAKE_HOOK", hook)
    monkeypatch.setattr(app_module, "_hereilla", None)
    for on in (True, True, True, False, False, True, False):
        app_module._keep_awake(on)
    assert kutsut == [True, False, True, False]


def test_epäonnistunut_etuala_yritetään_uudelleen(monkeypatch):
    kutsut, hook = _kutsut([False, False, True])
    monkeypatch.setattr(app_module, "KEEP_AWAKE_HOOK", hook)
    monkeypatch.setattr(app_module, "_hereilla", None)
    for _ in range(5):
        app_module._keep_awake(True)
    assert kutsut == [True, True, True]


def test_poikkeus_kutsussa_ei_kaada_ohjelmaa(monkeypatch):
    def hook(on):
        raise RuntimeError("silta ei vastaa")
    monkeypatch.setattr(app_module, "KEEP_AWAKE_HOOK", hook)
    monkeypatch.setattr(app_module, "_hereilla", None)
    app_module._keep_awake(True)
    assert app_module._hereilla is None


def test_tick_pitää_etualan_mittauksen_ajan(monkeypatch, tmp_path):
    kutsut, hook = _kutsut([])
    monkeypatch.setattr(app_module, "KEEP_AWAKE_HOOK", hook)
    monkeypatch.setattr(app_module, "_hereilla", None)
    a = app_module.App(tmp_path)
    a._seuraava_rekisterointi = float("inf")
    a.recorder = SimpleNamespace(active=True, flush=lambda: None)
    a.tick()
    a.tick()
    a.recorder.active = False
    a.tick()
    assert kutsut == [True, False]


def test_windowsissa_ja_muualla_ei_kutsua(monkeypatch):
    monkeypatch.setattr(app_module, "KEEP_AWAKE_HOOK", None)
    app_module._keep_awake(True)
    app_module._keep_awake(False)
