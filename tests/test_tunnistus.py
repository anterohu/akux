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
    vaihtoehdot = app.malli_epaselva["vaihtoehdot"]
    assert esto and "Hyundai Kona Electric 64 kWh" in vaihtoehdot and not any("Ioniq" in n for n in vaihtoehdot)
    assert "Kona" not in esto, "mallien nimet näytetään erikseen, ei käännettävässä lauseessa"
    assert app.malli_vahvistettava() is None, "epäselvää mallia ei tarjota vahvistettavaksi"
    app.disconnect()


def test_tukematon_alusta_ja_vahvistus(tmp_path):
    # Stellantis e-CMP vastaa kyselyyn: alusta ja merkki tunnistetaan, vuosimalli rajaa akun (2020: 50 kWh)
    k = tu.paattele({tu.K_ECMP}, "VR3UKZKXZLJ012345")
    assert k["alusta"] == "ecmp" and k["merkki"] == "Peugeot" and k["tukematon"] is None
    assert k["ehdokkaat"] == ["peu-ecmp-50"], k["ehdokkaat"]
    assert ("6B4", "22D815", tu.K_ECMP) in tu.KOKEILUT and tu.RX["6B4"] == "694"
    # Opel Corsa-e 2023: molemmat akut mahdollisia (vaihtovuosi), akun koko selvitetään autosta
    k = tu.paattele({tu.K_ECMP}, "VXKUKZKXZPW012345")
    assert k["merkki"] == "Opel" and sorted(k["ehdokkaat"]) == ["opel-ecmp-50", "opel-ecmp-54"], k
    # Tuettu alusta vastaa ensin: e-CMP:n vastausta ei käytetä
    assert tu.paattele({tu.K_MEB, tu.K_ECMP}, None)["alusta"] == "meb"
    # Tukematon alusta (kartoituslista on nyt tyhjä): ei ehdokkaita, ei tulkintaa
    assert tu.paattele(set(), None)["alusta"] is None


def test_automaattisesti_tunnistettu_vahvistetaan(tmp_path):
    """Yksiselitteisesti tunnistettu malli on vahvistettava ennen mittausta (saman merkin tukematon uusi malli voi
    vastata samoihin kyselyihin)."""
    import os
    from test_testityypit import wait_until
    os.environ.setdefault("AKVERI_MITTAUSKANSIO", str(tmp_path))
    from akveri.app import App
    from akveri.simulator import ESITTELYAUTOT, MebSimulator
    app = App(str(tmp_path))
    o = {k: v for k, v in ESITTELYAUTOT["id7-86"]["opts"].items() if k != "chem"}
    src = MebSimulator(soc=0.6, accel=1, **o)
    src.set_mode("park")
    src.malli_id = "vw-meb-86"
    app.connect("demo", sim=src)
    src.auto_ehdokkaat = ["vw-meb-86"]
    assert wait_until(lambda: app.decoder.hk.get("cells") == 104, 30)
    assert app.malli_vahvistettava()["malli_id"] == "vw-meb-86"
    assert app.mallitarkistus_esto() == "Vahvista automaattisesti tunnistettu malli ennen mittausta."
    assert app.vahvista_malli(True) == "Volkswagen ID.7 / ID. Buzz 86 kWh"
    assert app.mallitarkistus_esto() is None
    app.disconnect()
    # Hylkäys katkaisee yhteyden
    app.connect("demo", sim=src)
    src.auto_ehdokkaat = ["vw-meb-86"]
    import pytest
    with pytest.raises(ValueError):
        app.vahvista_malli(False)
    assert app.source is None


def test_tukematon_malli_tutulla_alustalla(tmp_path):
    """Esimerkiksi Kia PV5: akunhallinta vastaa E-GMP-kyselyyn, mutta kennomäärä ei sovi yhteenkään malliin."""
    import os
    from test_testityypit import wait_until
    os.environ.setdefault("AKVERI_MITTAUSKANSIO", str(tmp_path))
    from akveri.app import App
    from akveri.simulator import ESITTELYAUTOT, MebSimulator
    app = App(str(tmp_path))
    o = {k: v for k, v in ESITTELYAUTOT["id7-86"]["opts"].items() if k != "chem"}
    o["cells"] = 100                                     # kennomäärä, jota yhdessäkään VW-mallissa ei ole
    src = MebSimulator(soc=0.6, accel=1, **o)
    src.set_mode("park")
    src.malli_id = "vw-meb-86"
    app.connect("demo", sim=src)
    src.auto_ehdokkaat = [m["id"] for m in profiles.models() if m.get("alusta") == "meb"
                          and m.get("merkki") == "Volkswagen"]
    assert wait_until(lambda: app.decoder.hk.get("cells") == 100, 30)
    app.mallitarkistus()
    esto = app.mallitarkistus_esto()
    assert esto and "ei vielä tueta" in esto, esto
    assert app.malli_vahvistettava() is None
    app.disconnect()
