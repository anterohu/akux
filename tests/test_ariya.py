"""Nissan Ariya: kyselyt, skaalaukset, herätyksen jälkeisten vastausten hylkäys ja akun koon tunnistus."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from akveri import ariya, polled, profiles, vin  # noqa: E402
from akveri.decoder import TeslaDecoder  # noqa: E402


def _dec(malli_id="nis-ariya-87"):
    d = TeslaDecoder()
    d.configure("ariya", **ariya.decoder_opts(profiles.get(malli_id)))
    return d


def test_alusta_ja_profiilit():
    assert polled.module("ariya") is ariya
    for mid, brutto, netto in (("nis-ariya-63", 66.0, 63), ("nis-ariya-87", 91.0, 87)):
        m = profiles.get(mid)
        assert m["alusta"] == "ariya" and m["sarjakennot"] == 96 and m["viite_kwh"] == brutto and m["netto_kwh"] == netto
        assert m["tuki"] == "kokeellinen" and m["merkki"] == "Nissan"
    assert vin.decode("JN1FAAFE0U0012345")["merkki"] == "Nissan"


def test_kyselyt():
    loop, rare = ariya.requests_for(profiles.get("nis-ariya-87"))
    cmds = [c for _, c, _ in loop]
    assert len({c for c in cmds if c.startswith("229") and int(c[2:], 16) in ariya.CELL_DID}) == 96
    for kielletty in ("229040", "229060", "229080"):
        assert kielletty not in cmds
    assert {h for h, _, _ in loop} == {ariya.BMS}
    assert ariya.RX[ariya.BMS] == "18DAF1DB" and ariya.PROTOKOLLA == "7"
    assert (ariya.OBD, "0902", ariya.A_VIN) in rare


def test_skaalaukset():
    d = _dec()
    t = 1.0
    d.feed(t, ariya.A_V, ariya.encode(ariya.A_V, v=371.25))
    d.feed(t, ariya.A_I, ariya.encode(ariya.A_I, i=42.5))
    d.feed(t, ariya.A_SOC, ariya.encode(ariya.A_SOC, soc=63.47))
    d.feed(t, ariya.A_TMIN, ariya.encode(ariya.A_TMIN, c=12.5))
    d.feed(t, ariya.A_SOH, ariya.encode(ariya.A_SOH, soh=94.2))
    d.feed(t, ariya.A_ODO, ariya.encode(ariya.A_ODO, km=48123.4))
    for k in range(96):
        d.feed(t, ariya.A_CELL0 + k, ariya.encode(ariya.A_CELL0 + k, v=3.875 + k * 0.001))
    st = d.state
    assert abs(st.pack_v - 371.25) < 0.01 and abs(st.pack_i - 42.5) < 0.01 and abs(st.soc_avg - 63.47) < 0.01
    assert abs(st.temp_min - 12.5) < 0.1 and abs(st.bms_soh_pct - 94.2) < 0.01 and abs(st.odometer_km - 48123.4) < 0.1
    assert st.brick_count == 96 and abs(st.cell_v_max - (3.875 + 0.095)) < 0.002 and st.cell_v_max_num == 96
    assert abs(st.nfp_kwh - 91.0 * 0.942) < 0.05


def test_virran_suunta():
    d = _dec()
    d.feed(1.0, ariya.A_I, ariya.encode(ariya.A_I, i=-30.0))     # lataus
    assert d.state.pack_i < 0 and d.state.power_state == "lataus"


def test_herätyksen_jalkeiset_vastaukset_hylataan():
    d = _dec()
    d.feed(1.0, ariya.A_SOC, ariya.encode(ariya.A_SOC, soc=80.0))
    assert d.state.soc_avg == 80.0
    # Auto nukkui; ensimmäinen vastaus herätyksen jälkeen on virheellinen (esim. 47 %)
    d.feed(500.0, ariya.A_SOC, ariya.encode(ariya.A_SOC, soc=47.0))
    d.feed(501.0, ariya.A_SOC, ariya.encode(ariya.A_SOC, soc=47.0))
    assert d.state.soc_avg == 80.0
    d.feed(505.0, ariya.A_SOC, ariya.encode(ariya.A_SOC, soc=79.8))
    assert d.state.soc_avg == 79.8


def test_akun_koko_energiasta():
    d = _dec("nis-ariya-63")
    d.feed(1.0, ariya.A_SOC, ariya.encode(ariya.A_SOC, soc=60.0))
    d.feed(1.1, ariya.A_ENERGY, ariya.encode(ariya.A_ENERGY, kwh=50.4))
    assert abs(d.hk["energia_kwh"] - 84.0) < 0.1     # 87 kWh:n akku, ei 63 kWh


def test_kuntoarvio_jumissa_estaa_pikatarkastuksen():
    from akveri.analysis import _soh_jumissa_alusta
    assert _soh_jumissa_alusta("ariya", 99.99) and not _soh_jumissa_alusta("ariya", 95.0)


def test_valittu_63_tunnistetaan_87(tmp_path):
    import os
    os.environ.setdefault("AKVERI_MITTAUSKANSIO", str(tmp_path))
    from akveri.app import App
    from akveri.simulator import ESITTELYAUTOT, AriyaSimulator
    from test_testityypit import wait_until
    app = App(str(tmp_path))
    o = {k: v for k, v in ESITTELYAUTOT["ariya-87"]["opts"].items() if k != "chem"}
    src = AriyaSimulator(model=profiles.get("nis-ariya-87"), soc=0.6, accel=1, **o)
    src.set_mode("park")
    src.malli_id = "nis-ariya-63"
    app.connect("demo", sim=src)
    assert wait_until(lambda: app.decoder.hk.get("energia_kwh") and app.decoder.state.bms_soh_pct, 30)
    assert app.mallitarkistus() == "nis-ariya-87"
    assert src.malli_id == "nis-ariya-87" and app.mallitarkistus_esto() is None
    app.disconnect()
