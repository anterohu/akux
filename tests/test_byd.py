"""BYD e-Platform 3.0: kyselyt, skaalaukset oikeista autoista tallennettuja vastauksia vastaan (OBDb, BYD Atto 3
2022–2025), pieni tavujärjestys, virran suunta, lohkoittaiset kennojännitteet, estetyt testit ja tunnistus."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", tempfile.mkdtemp(prefix="akveri-testi-"))

from akveri import byd, polled, profiles, tunnistus, vin  # noqa: E402
from akveri.decoder import TeslaDecoder  # noqa: E402


def _dec(malli_id="byd-atto3-60"):
    d = TeslaDecoder()
    d.configure("byd", **byd.decoder_opts(profiles.get(malli_id)))
    return d


def _vastaus(hexstr):
    """OBDb:n tallennettu vastaus "7EF 05 62 0009 8E13" → tavut kyselyn tunnisteen jälkeen."""
    return bytes.fromhex(hexstr[3 + 2 + 2 + 4:])


def test_alusta_profiilit_ja_valmistenumerot():
    assert polled.module("byd") is byd and "byd" in polled.platforms() and polled.lohkoittain("byd")
    mm = [m for m in profiles.models() if m["alusta"] == "byd"]
    assert len(mm) >= 13 and all(m["kemia"] == "LFP" and m["tuki"] == "kokeellinen" and m["merkki"] == "BYD" for m in mm)
    # Kennomäärät valmistajan nimellisjännitteistä (3,2 V / Blade-kenno)
    odotus = {"byd-atto3-60": 126, "byd-atto3evo-75": 156, "byd-dolphin-45": 104, "byd-atto2-65": 112,
              "byd-seal-82": 172, "byd-sealu-72": 132, "byd-sealion7-82": 172}
    for mid, n in odotus.items():
        assert profiles.get(mid)["sarjakennot"] == n, mid
    assert vin.decode("LGXCE4CB0P0012345")["merkki"] == "BYD"


def test_kyselyt_ja_osoitteet():
    loop, rare = byd.requests_for(profiles.get("byd-atto3-60"))
    cmds = {c for _, c, _ in loop + rare}
    assert {"220008", "220009", "220005", "221FFC", "221FFE", "22016D", "22016F", "2201CD", "2201CF", "0902"} <= cmds
    assert {h for h, _, _ in loop} == {byd.BMS} and byd.RX[byd.BMS] == "7EF" and byd.PROTOKOLLA == "6"


def test_skaalaukset_tallennettuja_vastauksia_vastaan():
    d = _dec()
    t = 1.0
    d.feed(t, byd.B_V, _vastaus("7EF05620008A301"))                  # 419 V
    d.feed(t, byd.B_CAP, _vastaus("7EF07621FFC0424CA38"))            # 92,2 %, 145,38 Ah
    d.feed(t, byd.B_CAP0, _vastaus("7EF07621FFEC819603B"))           # 66 %, 152 Ah
    d.feed(t, byd.B_SOC, _vastaus("7EF046200055C"))                  # 92 % (tarkempi 1FFC jo saatu)
    d.feed(t, byd.B_AH_CHG, _vastaus("7EF0662000F536100"))           # 24 915 Ah
    d.feed(t, byd.B_KWH_DCH, _vastaus("7EF056200121A28"))            # 10 266 kWh
    d.feed(t, byd.B_OSA0, _vastaus("7EF0562016D000C"))               # lohko 1 matalin 3,072 V
    d.feed(t, byd.B_OSA0 + 1, _vastaus("7EF0562016F030D"))           # lohko 1 korkein 3,331 V
    st = d.state
    assert st.pack_v == 419.0 and abs(st.soc_avg - 92.2) < 0.001
    assert d.hk["kapasiteetti_ah"] == 145.38 and d.hk["kapasiteetti0_ah"] == 152.0
    assert abs(st.bms_soh_pct - 100 * 145.38 / 152) < 0.01
    assert d.hk["ah_ladattu"] == 24915 and d.hk["kwh_purettu"] == 10266
    assert st.bricks[1] == 3.072 and st.bricks[2] == 3.331 and st.brick_count == 2
    # Virta: 0,6 A, −13,6 A ja −178 A (pikalataus) tallennetuista vastauksista
    for hx, a in (("7EF056200098E13", 0.6), ("7EF056200090013", -13.6), ("7EF05620009940C", -178.0)):
        d.feed(t, byd.B_I, _vastaus(hx))
        assert abs(st.pack_i - a) < 0.01, hx
    assert st.power_state == "lataus"


def test_virran_suunta_varmistetaan():
    for raw_sign in (1, -1):
        d = _dec()
        t, soc = 0.0, 60.0
        for _ in range(600):
            t += 1.0
            soc -= 80 / 3600 / 150 * 100
            d.feed(t, byd.B_CAP, byd.encode(byd.B_CAP, soc=soc, ah=140.0))
            d.feed(t, byd.B_I, byd.encode(byd.B_I, i=80.0, sign=raw_sign))
        assert d.hk.get("sign_locked") and d.hk["sign"] == raw_sign
        assert d.state.pack_i > 79


def test_lohkot_luetaan_autosta_ja_testit_estetty():
    d = _dec()
    for k in range(6):                                      # vain 6 lohkoa vastaa
        d.feed(1.0, byd.B_OSA0 + 2 * k, byd.encode(byd.B_OSA0, v=3.30))
        d.feed(1.0, byd.B_OSA0 + 2 * k + 1, byd.encode(byd.B_OSA0, v=3.31))
    assert d.state.brick_count == 12 and len(d.state.bricks) == 12
    assert {"pikatarkastus", "pika_ajo", "itsepurkaus"} <= set(byd.EI_TESTIT)
    assert not byd.ITSEPURKAUS_OK and not byd.ELINKAARILASKURIT


def test_rikkinaiset_vastaukset_eivat_kaada():
    d = _dec()
    for cid in byd.HANDLERS:
        for data in (b"", b"\x00", b"\xff" * 3, bytes(range(40))):
            d.feed(1.0, cid, data)
    st = d.state
    assert st.pack_v is None or 150 < st.pack_v < 900
    assert st.soc_avg is None or 0 <= st.soc_avg <= 100
    assert all(2.0 <= v <= 4.0 for v in st.bricks.values())


def test_automaattinen_tunnistus():
    k = tunnistus.paattele({tunnistus.K_BYD}, "LGXCE4CB0P0012345")          # BYD 2023
    assert k["alusta"] == "byd" and k["merkki"] == "BYD" and "byd-atto3-60" in k["ehdokkaat"]
    # 7E7 vastaa myös muissa merkeissä: muun merkin valmistenumerolla ei tulkita BYD:ksi
    k = tunnistus.paattele({tunnistus.K_BYD}, "JN1FAAZE0U0123456")
    assert k["alusta"] is None
    # Toisen alustan vastaus ratkaisee ennen BYD:tä
    k = tunnistus.paattele({tunnistus.K_BYD, tunnistus.K_MEB}, None)
    assert k["alusta"] == "meb"
