"""Kyselyihin perustuvat alustat (Hyundai, Kia ja Genesis, Nissan Leaf ja Ariya, Volkswagen-konsernin MEB, MG,
Stellantis e-CMP).

Teslan akunhallinta lähettää tietonsa väylälle jatkuvasti, ja AKVERI vain kuuntelee. Muiden merkkien
akunhallinta vastaa vain kyselyihin, joten sovitin kysyy tiedot vuorotellen. Jokainen alusta on oma
moduulinsa, jolla on sama rajapinta:

    PLATFORM, NIMI, MERKIT, KUVAUS, TUNNISTEET, PAKOLLISET, HANDLERS,
    RESOLUUTIO_MV, ITSEPURKAUS_OK, LAHDE, OHJE, RX,
    requests_for(model) -> (toistuvat, harvat), decoder_opts(model) -> dict,
    simulator(model, **opts) -> esittelytilan simuloitu auto.
"""
from __future__ import annotations

_MODULES = ("hkmc", "leaf", "meb", "mg", "ariya", "ecmp", "byd")


def module(platform: str | None):
    # Moduulit tuodaan suoraan nimeltä, jotta Windows- ja Android-paketointi löytää ne
    if platform == "hkmc":
        from . import hkmc
        return hkmc
    if platform == "leaf":
        from . import leaf
        return leaf
    if platform == "meb":
        from . import meb
        return meb
    if platform == "mg":
        from . import mg
        return mg
    if platform == "ariya":
        from . import ariya
        return ariya
    if platform == "ecmp":
        from . import ecmp
        return ecmp
    if platform == "byd":
        from . import byd
        return byd
    return None


def is_polled(platform: str | None) -> bool:
    return module(platform) is not None


def platforms() -> list[str]:
    return [p for p in _MODULES if module(p)]


def itsepurkaus_min_h(pm) -> float:
    """Itsepurkaustestin seisonnan vähimmäiskesto. Kaikilla merkeillä sama sääntö: jos kennojännite ilmoitetaan
    1 mV:n tai karkeammin portain, seisonta kestää vähintään 12 tuntia, jotta yksi porras jää alle vuodon rajan.
    Teslan kennojännitteet ilmoitetaan 0,1–0,3 mV:n tarkkuudella, joten Teslalla vähimmäiskestoa ei tarvita."""
    if not pm:
        return 0.0
    oma = getattr(pm, "ITSEPURKAUS_MIN_H", None)
    if oma is not None:
        return float(oma)
    return 12.0 if getattr(pm, "ITSEPURKAUS_OK", False) and (getattr(pm, "RESOLUUTIO_MV", 0) or 0) >= 1.0 else 0.0


def lohkoittain(platform: str | None) -> bool:
    """Akunhallinta ilmoittaa kennojännitteet lohkoittain (lohkon matalin ja korkein kenno): MG ja BYD."""
    pm = module(platform) if platform else None
    return bool(pm and getattr(pm, "LOHKOITTAIN", False))


def for_model(model: dict | None):
    return module((model or {}).get("alusta")) if model else None


def for_brand(brand: str | None):
    for p in platforms():
        if brand in module(p).MERKIT:
            return module(p)
    return None
