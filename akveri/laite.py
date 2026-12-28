"""Mittaavan laitteen tila: puhelimen tai kannettavan akku ja lataus sekä kannettavan kannen sulkemisen asetus.

Pitkä mittaus pysähtyy, jos puhelimen akku loppuu (USB-lukulaite varaa latausportin, jos sovittimessa ei ole
latausporttia) tai jos kannettava menee lepotilaan, kun kansi suljetaan. Tila näytetään ennen mittausta, ja mittauksen
aikana hälytetään, jos laitteen akku on vähissä eikä laite lataudu.
"""
from __future__ import annotations

import re
import subprocess
import sys
import time

AKKU_HOOK = None          # Android: palauttaa "prosentti,lataa" (android.py)
HALYTYS_PCT = 20          # tällä tasolla hälytetään, jos laite ei lataudu
_valimuisti: dict = {"t": 0.0, "arvo": None}
_kansi: dict = {"t": 0.0, "arvo": None}


def _windows_akku():
    try:
        import ctypes  # noqa: PLC0415

        class SPS(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte),
                        ("BatteryLifePercent", ctypes.c_byte), ("SystemStatusFlag", ctypes.c_byte),
                        ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]
        s = SPS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
            return None
        flag = s.BatteryFlag & 0xFF
        if flag == 128 or flag == 255:          # ei akkua (pöytäkone) tai tuntematon
            return {"akku_pct": None, "lataa": True, "akku": False}
        pct = s.BatteryLifePercent & 0xFF
        return {"akku_pct": None if pct == 255 else pct, "lataa": s.ACLineStatus == 1, "akku": True}
    except Exception:  # noqa: BLE001
        return None


def kansi_lepo_arvot(tuloste: str):
    """powercfg /q -tulosteesta kannen sulkemisen toiminto verkkovirralla ja akulla (0 = ei mitään, 1 = lepotila,
    2 = horrostila, 3 = sammutus). Tuloste on Windowsin kielellä, joten luetaan vain heksaluvut rivien lopusta."""
    arvot = re.findall(r":\s*0x([0-9a-fA-F]{8})\s*$", tuloste or "", re.M)
    if len(arvot) < 2:
        return None
    ac, dc = int(arvot[-2], 16), int(arvot[-1], 16)
    return ac, dc


def _windows_kansi():
    if time.time() - _kansi["t"] < 300:
        return _kansi["arvo"]
    arvo = None
    try:
        p = subprocess.run(["powercfg", "/q", "SCHEME_CURRENT", "SUB_BUTTONS", "LIDACTION"], capture_output=True,
                           text=True, timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        v = kansi_lepo_arvot(p.stdout)
        if v is not None:
            arvo = v[0] != 0 or v[1] != 0
    except Exception:  # noqa: BLE001
        arvo = None
    _kansi.update(t=time.time(), arvo=arvo)
    return arvo


def tila() -> dict:
    """{'akku_pct': int|None, 'lataa': bool|None, 'kansi_lepo': bool|None, 'alusta': 'android'|'windows'|'muu'}"""
    if time.time() - _valimuisti["t"] < 20 and _valimuisti["arvo"] is not None:
        return _valimuisti["arvo"]
    out = {"akku_pct": None, "lataa": None, "kansi_lepo": None, "alusta": "muu"}
    if AKKU_HOOK is not None:
        out["alusta"] = "android"
        try:
            pct, lataa = str(AKKU_HOOK() or "").split(",")
            out["akku_pct"] = int(pct) if int(pct) >= 0 else None
            out["lataa"] = lataa.strip() == "1"
        except Exception:  # noqa: BLE001
            pass
    elif sys.platform == "win32":
        out["alusta"] = "windows"
        a = _windows_akku()
        if a:
            out["akku_pct"], out["lataa"] = a["akku_pct"], a["lataa"]
            if a["akku"]:
                out["kansi_lepo"] = _windows_kansi()
    _valimuisti.update(t=time.time(), arvo=out)
    return out


def hairio(t: dict) -> str | None:
    """Hälytettävä tilanne mittauksen aikana: laitteen akku on vähissä eikä laite lataudu."""
    if t.get("lataa") is False and t.get("akku_pct") is not None and t["akku_pct"] <= HALYTYS_PCT:
        return "akku"
    return None
