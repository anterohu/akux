"""Auton automaattinen tunnistus: alusta kokeilukyselyistä, merkki valmistenumerosta, akun koko autosta."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from akveri import profiles, tunnistus as tu  # noqa: E402


def test_paattely_alustoittain():
    k = tu.paattele({tu.K_MEB}, "WVWZZZEDZTP012345")
    assert k["alusta"] == "meb" and k["merkki"] == "Volkswagen"
    assert "vw-meb-86" in k["ehdokkaat"] and "vw-meb-45" not in k["ehdokkaat"]    # 45 kWh ei vuosimallissa 2026
    assert all(profiles.get(i)["merkki"] == "Volkswagen" for i in k["ehdokkaat"])
    k = tu.paattele({tu.K_ARIYA}, "JN1FAAFE0U0012345")
    assert k["alusta"] == "ariya" and set(k["ehdokkaat"]) == {"nis-ariya-63", "nis-ariya-87"}
    k = tu.paattele({tu.K_HK22, tu.K_EGMP}, "KMHK581GFNU123456")
    assert k["alusta"] == "hkmc" and all(profiles.get(i)["kyselyryhma"] == "egmp" for i in k["ehdokkaat"])
    k = tu.paattele({tu.K_HK21}, None)
    assert {profiles.get(i)["kyselyryhma"] for i in k["ehdokkaat"]} == {"ioniq28"}
    k = tu.paattele(set(), "LSJWH4092PN012345")
    assert k["alusta"] == "mg" and all(profiles.get(i)["kyselyryhma"] == "mg4" for i in k["ehdokkaat"])
    k = tu.paattele({tu.K_LEAF}, "SJNFAAZE1U6012345")
    assert k["alusta"] == "leaf"


def test_ei_vastausta_ei_ehdokkaita():
    k = tu.paattele(set(), None)
    assert k["alusta"] is None and k["ehdokkaat"] == []
    # Tesla ei vastaa kyselyihin: ei kyselymerkkien ehdokkaita
    k = tu.paattele(set(), "LRW3E7FA0LC123456")
    assert k["ehdokkaat"] == []


def test_kokeilu_oikealla_lukijalla():
    """Kona (FakeHk vastaa 7E4 22 0101 ja valmistenumeroon): tunnistus löytää Hyundain kona-ryhmän."""
    import test_kyselylukija as kl
    fake = types.ModuleType("serial")
    fake.Serial = kl.FakeHk
    sys.modules["serial"] = fake
    k = tu.kokeile("COM5", kesto_s=20)
    assert k["alusta"] == "hkmc" and k["merkki"] == "Hyundai", k
    assert k["ehdokkaat"] and all(profiles.get(i)["kyselyryhma"] in ("kona", "ioniq38") for i in k["ehdokkaat"])


def test_automaattinen_yhdistaminen(tmp_path):
    """Tunnista automaattisesti: Kona 64 kWh (98 kennoa). Kona 39 kWh:n kennomäärää ei tiedetä, joten jos sitä ei voi
    sulkea pois, mittausta ei aloiteta ennen kuin käyttäjä valitsee (ei arvata)."""
    import os
    import test_kyselylukija as kl
    from test_testityypit import wait_until
    os.environ.setdefault("AKVERI_MITTAUSKANSIO", str(tmp_path))
    fake = types.ModuleType("serial")
    fake.Serial = kl.FakeHk
    sys.modules["serial"] = fake
    from akveri.app import App
    app = App(str(tmp_path))
    app.connect("obdlink", port="COM5", malli_id="auto")
    src = app.source
    assert src.malli_id == "hy-kona-64" and set(src.auto_ehdokkaat) >= {"hy-kona-64"}
    assert wait_until(lambda: app.decoder.state.brick_count == 98 and len(app.decoder.state.bricks) >= 96, 30)
    assert wait_until(lambda: (app.mallitarkistus() or True) and app.malli_epaselva and
                      not app.malli_epaselva.get("odottaa"), 30)
    esto = app.mallitarkistus_esto()
    assert esto and "Kona Electric 64 kWh" in esto and "Ioniq Electric 38" not in esto, esto
    app.disconnect()
