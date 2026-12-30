"""Stellantis e-CMP: kyselyt, skaalaukset oikeista autoista tallennettuja arvoja vastaan, virran suunnan päättely,
kennomäärän tunnistus (50 / 54 kWh), kuntoarvio yli 100 % ja automaattinen tunnistus."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", tempfile.mkdtemp(prefix="akveri-testi-"))

from akveri import ecmp, polled, profiles, tunnistus, vin  # noqa: E402
from akveri.decoder import TeslaDecoder  # noqa: E402


def _dec(malli_id="peu-ecmp-50"):
    d = TeslaDecoder()
    d.configure("ecmp", **ecmp.decoder_opts(profiles.get(malli_id)))
    return d


def test_alusta_profiilit_ja_valmistenumerot():
    assert polled.module("ecmp") is ecmp and "ecmp" in polled.platforms()
    for merkki, wmi in (("Peugeot", "VR3"), ("Opel", "VXK"), ("Citroën", "VR7"), ("DS", "VR1")):
        mm = [m for m in profiles.models() if m["alusta"] == "ecmp" and m["merkki"] == merkki]
        assert sorted(m["viite_kwh"] for m in mm) == [50.0, 54.0], merkki
        assert all(m["tuki"] == "kokeellinen" and m["kyselyryhma"] == "ecmp" for m in mm)
        assert vin.decode(f"{wmi}UKZKXZLJ012345")["merkki"] == merkki
    assert profiles.get("peu-ecmp-50")["sarjakennot"] == 108 and profiles.get("peu-ecmp-54")["sarjakennot"] is None


def test_kyselyt_ja_osoitteet():
    loop, rare = ecmp.requests_for(profiles.get("opel-ecmp-50"))
    cmds = {c for _, c, _ in loop + rare}
    assert {"22D815", "22D816", "22D410", "22D440", "22D860", "22D865", "22D49C", "0902"} <= cmds
    assert {h for h, _, _ in loop} == {ecmp.BMS} and ecmp.RX[ecmp.BMS] == "694" and ecmp.PROTOKOLLA == "6"
    # Vuonohjaus menee akunhallinnalle (6B4): PolledSource asettaa ATFCSH kyselyosoitteen mukaan
    assert ecmp.OBD == "7DF" and ecmp.RX[ecmp.OBD] is None


def test_skaalaukset_tallennettuja_arvoja_vastaan():
    """Raa'at vastaukset muodostettu OBDb:n tallennetuista Peugeot e-208 -arvoista (2020 ja 2022)."""
    d = _dec()
    t = 1.0
    d.feed(t, ecmp.E_SOC, (round(56.64648 * 512)).to_bytes(2, "big"))         # D410
    d.feed(t, ecmp.E_V, (round(401.875 * 16)).to_bytes(2, "big"))             # D815
    d.feed(t, ecmp.E_SOH, b"\x00" + round(93.375 * 16).to_bytes(2, "big"))     # D860 (tavut 1–2)
    d.feed(t, ecmp.E_ENERGY, round(21.640625 * 64).to_bytes(2, "big"))        # D865
    d.feed(t, ecmp.E_ODO, (86637 * 1024).to_bytes(4, "big"))                  # D49C
    volts = [3.7 + (k % 5) * 0.001 for k in range(108)]
    d.feed(t, ecmp.E_CELLS, ecmp.encode(ecmp.E_CELLS, volts=volts))
    st = d.state
    assert abs(st.soc_avg - 56.646) < 0.01 and abs(st.pack_v - 401.875) < 0.01
    assert abs(st.bms_soh_pct - 93.375) < 0.01 and abs(st.nfp_kwh - 50.0 * 0.93375) < 0.01
    assert st.odometer_km == 86637 and st.brick_count == 108 and abs(st.cell_v_max - 3.704) < 0.0005
    # Jäljellä oleva energia / varaustila → akun koko (50 kWh:n akku: 38,2 kWh)
    assert abs(d.hk["energia_taysi_kwh"] - 21.640625 / 0.5664648) < 0.01
    assert "energia_kwh" not in d.hk   # ei käytetä akun koon tunnistukseen
    # Kunto yli 100 %: akunhallinnan arvo säilyy, täyden akun energia enintään viitearvo
    d.feed(t, ecmp.E_SOH, b"\x00" + round(103.0 * 16).to_bytes(2, "big"))
    assert d.state.bms_soh_pct == 103.0 and abs(d.state.nfp_kwh - 50.0) < 0.01


def test_virran_suunta_paatellaan_kumpaankin_suuntaan():
    for raw_sign in (-1, 1):
        d = _dec()
        t, soc = 0.0, 60.0
        for _ in range(400):                      # purku 60 A: varaustila laskee
            t += 1.0
            soc -= 60 / 3600 / 136 * 100
            d.feed(t, ecmp.E_SOC, round(soc * 512).to_bytes(2, "big"))
            d.feed(t, ecmp.E_I, ecmp.encode(ecmp.E_I, i=60.0, sign=raw_sign))
        assert d.hk.get("sign_locked") and d.hk["sign"] == raw_sign, raw_sign
        assert d.state.pack_i > 59 and d.state.power_state is None
        d.feed(t + 1, ecmp.E_I, ecmp.encode(ecmp.E_I, i=-25.0, sign=raw_sign))
        assert d.state.pack_i < -24 and d.state.power_state == "lataus"


def test_kennomaara_luetaan_autosta():
    # 54 kWh (102 kennoa) valittuna 50 kWh (108): kennomäärä korjataan autosta
    d = _dec("peu-ecmp-50")
    d.feed(1.0, ecmp.E_CELLS, ecmp.encode(ecmp.E_CELLS, volts=[3.8] * 102))
    assert d.state.brick_count == 102 and d.hk["kennomaara_valittu"] == 108 and d.hk["cells"] == 102
    # Mallipohjassa ei kennomäärää: luetaan autosta; puuttuvat paikat (nollat) eivät ole kennoja
    d = _dec("peu-ecmp-54")
    d.feed(1.0, ecmp.E_CELLS, ecmp.encode(ecmp.E_CELLS, volts=[3.8] * 102))
    assert d.state.brick_count == 102 and len(d.state.bricks) == 102


def test_rikkinaiset_vastaukset_eivat_kaada():
    d = _dec()
    for cid in (ecmp.E_V, ecmp.E_I, ecmp.E_SOC, ecmp.E_SOH, ecmp.E_ENERGY, ecmp.E_CELLS, ecmp.E_ODO, ecmp.E_TMAX):
        for data in (b"", b"\x00", b"\xff" * 3, bytes(range(40))):
            d.feed(1.0, cid, data)
    st = d.state
    assert st.pack_v is None or 150 < st.pack_v < 500
    assert st.soc_avg is None or 0 <= st.soc_avg <= 100


def test_automaattinen_tunnistus():
    k = tunnistus.paattele({tunnistus.K_ECMP}, "VR7AAZKXZNT012345")       # Citroën 2022
    assert k["alusta"] == "ecmp" and k["merkki"] == "Citroën" and k["ehdokkaat"] == ["cit-ecmp-50"]
