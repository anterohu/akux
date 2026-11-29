"""Sovitin voi kuormitetulla väylällä katkaista tai sekoittaa viestejä (todettu Model 3:n pikalatauksessa:
noin tuhat rikkinäistä viestiä 138 000:sta). Rikkinäinen viesti ei saa päätyä mittarilukemaksi, kennoarvoksi
eikä virraksi."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from akveri.bits import put_bits  # noqa: E402
from akveri.decoder import ID_BRICKS, ID_HV, ID_LIFETIME, ID_ODO, TeslaDecoder, mittarilukema_uskottava  # noqa: E402


def _hv(v, i):
    b = bytearray(6)
    put_bits(b, 0, 16, round(v / 0.01))
    put_bits(b, 16, 16, round(i / -0.1) & 0xFFFF)
    return bytes(b)


def _odo(km):
    return int(km * 1000).to_bytes(4, "little") + b"\x00" * 4


def _lifetime(dis, chg):
    return int(dis * 1000).to_bytes(4, "little") + int(chg * 1000).to_bytes(4, "little")


def _bricks(mux, a, b, c):
    return bytes([mux, 0x2A]) + b"".join(round(v / 0.0001).to_bytes(2, "little") for v in (a, b, c))


def test_vaaranpituinen_viesti_hylataan():
    d = TeslaDecoder()
    for k in range(20):
        d.feed(k * 0.01, ID_HV, _hv(363.0, -140.0))
    d.feed(0.5, ID_HV, bytes.fromhex("CB8DFF3F"))            # katkennut (todellinen viesti pikalatauksesta)
    assert abs(d.state.pack_i - -140.0) < 0.1


def test_yksittainen_virtapiikki_ei_kelpaa_mutta_todellinen_muutos_kelpaa():
    d = TeslaDecoder()
    for k in range(20):
        d.feed(k * 0.01, ID_HV, _hv(363.0, -146.0))
    d.feed(0.3, ID_HV, bytes.fromhex("BD8D0E150500"))        # oikean pituinen, mutta sekoittunut: -539 A
    assert abs(d.state.pack_i - -146.0) < 0.1
    d.feed(0.31, ID_HV, _hv(363.0, -146.0))
    assert abs(d.state.pack_i - -146.0) < 0.1
    # Todellinen kiihdytys: virta nousee ja pysyy, hyväksytään toisesta viestistä alkaen
    d.feed(0.32, ID_HV, _hv(350.0, 300.0))
    d.feed(0.33, ID_HV, _hv(349.5, 305.0))
    assert abs(d.state.pack_i - 305.0) < 0.1


def test_katkennut_kennoviesti_ei_muuta_kennoarvoja():
    d = TeslaDecoder()
    for _ in range(3):
        for mux in range(36):
            d.feed(0, ID_BRICKS, _bricks(mux, 3.42, 3.42, 3.42))
    d.feed(1, ID_BRICKS, bytes.fromhex("202AB980"))          # todellinen katkennut viesti: olisi tuottanut 3,29 V
    br = [v for v in d.state.bricks.values() if v]
    assert (max(br) - min(br)) * 1000 < 1


def test_mittarilukema_vaatii_kaksi_samaa_lukemaa_ja_sopii_energiaan():
    d = TeslaDecoder()
    for _ in range(3):
        d.feed(0, ID_LIFETIME, _lifetime(25477.1, 26981.4))
    d.feed(1, ID_ODO, _odo(476340.991))                     # yksittäinen väärä lukema
    d.feed(2, ID_ODO, _odo(476340.991))                     # pituus ok, mutta 53 Wh/km on mahdoton
    assert d.state.odometer_km is None
    d2 = TeslaDecoder()
    for _ in range(3):
        d2.feed(0, ID_LIFETIME, _lifetime(25477.1, 26981.4))
    d2.feed(1, ID_ODO, _odo(151234.4))                      # ensimmäinen viesti vakiinnuttaa pituuden
    d2.feed(2, ID_ODO, _odo(151234.5))
    assert d2.state.odometer_km is None                      # yksi hyväksytty lukema ei riitä
    d2.feed(3, ID_ODO, _odo(151234.6))
    assert abs(d2.state.odometer_km - 151234.6) < 0.01


def test_mittarilukeman_uskottavuus():
    assert mittarilukema_uskottava(150000, 25000)            # 167 Wh/km
    assert not mittarilukema_uskottava(476341, 25477)        # 53 Wh/km
    assert not mittarilukema_uskottava(20000, 25000)         # 1 250 Wh/km
    assert mittarilukema_uskottava(800, 150)                 # uusi auto: ei vielä vertailukelpoinen
    assert mittarilukema_uskottava(150000, None)
    assert not mittarilukema_uskottava(None, 25000)
    assert not mittarilukema_uskottava(4294967.295, None)    # puuttuva arvo (FFFFFFFF)
