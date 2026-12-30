"""MG Marvel R: kyselyt ja skaalaukset beta-testaajan oikeasta kartoituksesta (30.12.2026, MG Marvel R 2022
Performance AWD 70 kWh, Vgate vLinker FS Bluetoothilla, näytön varaustila 67 %). Vastaukset ovat kartoituksen
näytevastauksia sellaisenaan (tavut kyselyn tunnisteen jälkeen)."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", tempfile.mkdtemp(prefix="akveri-testi-"))

from akveri import mg, polled, profiles, tunnistus  # noqa: E402
from akveri.decoder import TeslaDecoder  # noqa: E402

MALLI = "mg-marvel-r-70"
# Kartoituksen näytevastaukset (akunhallinta 7E5)
NAYTTEET = {
    0xB042: "05B3", 0xB043: "9CAB", 0xB046: "0267", 0xB056: "590A", 0xB058: "0EE509", 0xB059: "0ECF4E",
    0xB061: "2486",
    # 12 lohkoa: matalin ja korkein kenno u16 / 2000 + 1 V, matalin ja korkein lämpötila tavu · 0,5 − 40 °C
    0xB001: "15F015F757575D", 0xB009: "15DE15FB57575B", 0xB011: "15D915DD58585B", 0xB019: "15D615DF57575F",
    0xB021: "15D515E357575D", 0xB029: "15DA15E657575E", 0xB0A3: "15D815E458585E", 0xB0AB: "15DB15E657575B",
    0xB0B3: "15D815E358585B", 0xB0BB: "15D015E958585C", 0xB0C3: "15EB15F559595A", 0xB0CB: "15EF15F857575A",
}


def _dec():
    d = TeslaDecoder()
    d.configure("mg", **mg.decoder_opts(profiles.get(MALLI)))
    return d


def _syota(d, t=1.0):
    vt = {0xB042: mg.M_V, 0xB043: mg.M_I, 0xB046: mg.M_SOC_RAW, 0xB056: mg.M_TEMP, 0xB058: mg.M_CMAX,
          0xB059: mg.M_CMIN, 0xB061: mg.M_SOH}
    for k, pid in enumerate(mg.LOHKO_PID[:12]):
        vt[pid] = mg.M_BLK0 + k
    for pid, hx in NAYTTEET.items():
        d.feed(t, vt[pid], bytes.fromhex(hx))


def test_profiili_ja_kyselyryhma():
    m = profiles.get(MALLI)
    assert m["merkki"] == "MG" and m["alusta"] == "mg" and m["kyselyryhma"] == "mg-marvel"
    assert m["kemia"] == "NMC" and m["viite_kwh"] == 70.0 and m["tuki"] == "kokeellinen"
    assert m["vuodet"] == [2021, 2022, 2023, 2024, 2025]
    g = mg.ryhma(m)
    assert g["bms"] == "7E5" and g["lohkot"] == 12 and g["soc"] == "raw" and mg.RX["7E5"] == "7ED"
    assert polled.lohkoittain("mg")


def test_kyselyt_vastaavat_kartoituksessa_vastanneita():
    loop, rare = mg.requests_for(profiles.get(MALLI))
    kaikki = loop + rare
    bms = {c for h, c, _ in kaikki if h == "7E5"}
    # Jokaiseen kyselyyn akunhallinta vastasi kartoituksessa
    assert bms == {"22B042", "22B043", "22B046", "22B056", "22B058", "22B059", "22B061"} | {
        f"22{p:04X}" for p in mg.LOHKO_PID[:12]}
    # 12 lohkoa, ei lohkoja 13–24 (B0DB–B0DE toistivat kartoituksessa samaa arvoa, B10E– eivät kuulu Marvel R:ään)
    assert not any(c in bms for c in ("22B0DB", "22B0DC", "22B10E"))
    assert ("7E3", "22F190", mg.M_VIN) in rare


def test_skaalaukset_oikeasta_autosta():
    d = _dec()
    _syota(d)
    st = d.state
    assert st.pack_v == 364.75
    assert abs(st.pack_i - 2.675) < 1e-9                               # pieni purku, auto päällä
    assert st.soc_avg == 61.5                                          # akunhallinta, koko akun alue
    assert 60 < st.soc_ui < 70                                         # näyttö 67 %
    assert st.bms_soh_pct == 93.5
    assert d.hk["cell_v_max_bms"] == 3.813 and d.hk["cell_v_min_bms"] == 3.791
    # Lohkot: 24 ääriarvoa (12 lohkoa × matalin ja korkein), koko akun ääriarvot vastaavat akunhallinnan omia
    assert st.brick_count == 24 and len(st.bricks) == 24
    assert st.cell_v_max == 0x15FB / 2000 + 1 and st.cell_v_min == 0x15D0 / 2000 + 1      # 3,8135 V ja 3,792 V
    assert abs(st.cell_v_max - d.hk["cell_v_max_bms"]) <= 0.002 and abs(st.cell_v_min - d.hk["cell_v_min_bms"]) <= 0.002
    assert 3.0 <= st.temp_min <= st.temp_max <= 7.0
    # Sarjakennomäärä akun jännitteestä: noin 96
    keski = sum(st.bricks.values()) / len(st.bricks)
    assert 95 <= st.pack_v / keski <= 97


def test_tunnistus_tarjoaa_marvel_r_ehdokkaaksi():
    r = tunnistus.paattele({tunnistus.K_MG_7E5}, None)
    assert r["alusta"] == "mg" and MALLI in r["ehdokkaat"]
    # Vuosimalli 2022 (kartoituksen auto) rajaa ehdokkaita, mutta Marvel R pysyy mukana
    vm = [mid for mid in r["ehdokkaat"] if 2022 in profiles.get(mid)["vuodet"]]
    assert MALLI in vm


if __name__ == "__main__":
    for nimi, f in list(globals().items()):
        if nimi.startswith("test_") and callable(f):
            f()
    print("OK")
