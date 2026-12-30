"""Hyundai, Kia ja Genesis, uudet mallit (EV3, EV4, EV5, EV9, Ioniq 9, Kona 2023–, Inster, PV5, Genesis).

Kennosivujen rakenne on tarkistettu oikeista autoista tallennetuista vastauksista (OBDb: Kia EV3 2024–2026,
Kia EV9 2024–2026, Hyundai Kona Electric 2024, Hyundai Ioniq 9 2026):
- EV3 81,4 kWh: 32 + 32 + 29 kennoa (93), sivut 4–6 nollia (yksittäisiä 0x01-tavuja).
- EV9 99,8 kWh: 4 × 32 + 24 kennoa (152); viimeisen kennon jälkeen muuta tietoa alueen ulkopuolella.
- Kona Electric 2024 65,4 kWh: 3 × 32 kennoa (96), sivut 4–6 nollia.
- Ioniq 9 110,3 kWh: 5 × 32 + 8 kennoa (168); kennon 168 jälkeen joskus 0x81 (2,58 V), joka ei ole kenno.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from akveri import hkmc, profiles, vin  # noqa: E402
from akveri.decoder import TeslaDecoder  # noqa: E402


def _dec(mid):
    d = TeslaDecoder()
    d.configure("hkmc", **hkmc.decoder_opts(profiles.get(mid)))
    return d


def _syota(d, kennot, loppu=b"", v=3.64, kierroksia=3):
    """Syöttää kuusi kennosivua kuten oikea auto: kennot, sitten sivun loppu (loppu-tavut) ja nollat."""
    data = bytes([round(v * 50)] * kennot) + loppu
    data = data + bytes(6 * 32 - len(data))
    t = 1.0
    for _ in range(kierroksia):
        for s, pid in enumerate(hkmc.P_CELLS):
            t += 0.2
            d.feed(t, pid, b"\x00" * 4 + data[s * 32:(s + 1) * 32] + b"\x00\x00")
    return d


def test_mallipohjat():
    for mid, n in (("kia-ev3-81", 93), ("kia-ev9-100", 152), ("hy-kona2-65", 96), ("hy-ioniq9-110", 168),
                   ("gen-gv60-77", 192), ("kia-pv5-71", None), ("hy-inster-49", None)):
        m = profiles.get(mid)
        assert m["alusta"] == "hkmc" and m["kyselyryhma"] == "egmp" and m["sarjakennot"] == n, mid
        assert m["tuki"] == "kokeellinen"
    assert vin.decode("KMTG34TA0PU012345")["merkki"] == "Genesis"


def test_oikeiden_autojen_kennosivut():
    assert _syota(_dec("kia-ev3-81"), 93, b"\x00\x00\x01\x00\x01").state.brick_count == 93
    assert _syota(_dec("kia-ev9-100"), 152, b"\x00\x01\x00\x01\x0b\x02").state.brick_count == 152
    assert _syota(_dec("hy-kona2-65"), 96).state.brick_count == 96
    d = _syota(_dec("hy-ioniq9-110"), 168, b"\x81\x00\x00\x00\x00\x00\x00\x03")
    assert d.state.brick_count == 168 and 169 not in d.state.bricks


def test_kennomaara_autosta_ilman_mallipohjan_maaraa():
    # Mallipohjassa ei kennomäärää (PV5, Inster): luetaan autosta, eikä viimeisen kennon jälkeistä tietoa
    # tulkita kennoksi (Ioniq 9:n 0x81 = 2,58 V)
    d = _syota(_dec("kia-pv5-71"), 110, b"\x81\x00\x03")
    assert d.state.brick_count == 110 and len(d.state.bricks) == 110
    # Oikea heikko kenno (0,3 V muita alempi) luetaan
    d = _dec("hy-inster-49")
    data = bytes([round(3.64 * 50)] * 84) + bytes([round(3.34 * 50)])
    data = data + bytes(6 * 32 - len(data))
    for kierros in range(3):
        for s, pid in enumerate(hkmc.P_CELLS):
            d.feed(1.0 + kierros + s * 0.1, pid, b"\x00" * 4 + data[s * 32:(s + 1) * 32])
    assert d.state.brick_count == 85 and abs(d.state.bricks[85] - 3.34) < 0.01
