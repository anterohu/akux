"""ID.7:n 86 kWh:n akku (104 kennoa), MEB-kennomäärän ristiriita ja varaustilan uskottavuusvahti."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from akveri import meb, profiles, varaustila  # noqa: E402
from akveri.decoder import TeslaDecoder  # noqa: E402


def _dec(malli_id):
    m = profiles.get(malli_id)
    d = TeslaDecoder()
    d.configure("meb", **meb.decoder_opts(m))
    return d


def _kennot(d, maara, v=3.85, t=1.0):
    """Syöttää yhden kennokierroksen: kaikki 108 kennopaikkaa, joista maara on autossa."""
    for k in range(meb.MAX_CELLS):
        d.feed(t, meb.M_CELL0 + k, meb.encode(meb.M_CELL0 + k, v=v if k < maara else None))


def test_86_kwh_profiili():
    m = profiles.get("vw-meb-86")
    assert m and m["sarjakennot"] == 104 and m["viite_kwh"] == 91.0 and m["netto_kwh"] == 86
    assert m["alusta"] == "meb" and m["kemia"] == "NMC" and m["tuki"] == "kokeellinen"
    assert "ID.7" in m["nimi"] and "ID.7" in profiles.get("vw-meb-77")["nimi"]


def test_meb_vuosimallit_kattavat_uudet_autot():
    # Valmistuksesta poistuneet akut (45 ja 58 kWh) päättyvät; nykyiset ulottuvat vuosimalliin 2027
    loppuneet = {45, 58}
    for m in profiles.models():
        if m.get("alusta") == "meb" and m["netto_kwh"] not in loppuneet:
            assert 2026 in m["vuodet"] and 2027 in m["vuodet"], m["id"]
    for kwh in (52, 59, 77, 79, 86):
        assert any(m.get("alusta") == "meb" and m["netto_kwh"] == kwh for m in profiles.models()), kwh


def test_kaikki_kennopaikat_kysytaan_mallista_riippumatta():
    for mid in ("vw-meb-45", "vw-meb-77", "vw-meb-86", "vw-meb-58"):
        loop, rare = meb.requests_for(profiles.get(mid))
        kennot = {c for _, _, c in loop if meb.M_CELL0 <= c < meb.M_CELL0 + meb.MAX_CELLS}
        assert len(kennot) == 108, mid
        assert meb.M_K_TEMP1 in {c for _, _, c in rare} and meb.M_K_ENERGY2 in {c for _, _, c in rare}


def test_oikea_malli_ei_ristiriitaa():
    for mid, n in (("vw-meb-45", 84), ("vw-meb-77", 96), ("vw-meb-86", 104), ("vw-meb-58", 108)):
        d = _dec(mid)
        _kennot(d, n)
        assert d.hk["cells"] == n and d.state.brick_count == n, mid
        assert not d.hk.get("kennomaara_valittu"), mid
        assert len(d.bricks_list()) == n


def test_id7_86_valittuna_77_havaitaan():
    """86 kWh:n ID.7, jolle on valittu 77 kWh:n akku: kennomäärä korjataan autosta ja ristiriita kirjataan."""
    d = _dec("vw-meb-77")
    _kennot(d, 104)
    assert d.hk["cells"] == 104 and d.state.brick_count == 104
    assert d.hk["kennomaara_valittu"] == 96
    assert all(v is not None for v in d.bricks_list())


def test_liian_suuri_malli_valittuna_havaitaan():
    d = _dec("vw-meb-86")
    _kennot(d, 96)
    assert d.hk["cells"] == 96 and d.hk["kennomaara_valittu"] == 104
    assert len(d.bricks_list()) == 96 and all(v is not None for v in d.bricks_list())


def test_108_kennoa_valittuna_96():
    d = _dec("vw-meb-77")
    _kennot(d, 108)
    assert d.hk["cells"] == 108 and d.hk["kennomaara_valittu"] == 96


def _syota(v, alku, loppu, virta, soc, kennot, kemia="NMC", vali=5.0):
    t, p = alku, None
    while t <= loppu:
        p = v.syota(t, virta, soc, kennot, kemia)
        t += vali
    return p


def test_varaustila_uskottava_ei_halyta():
    v = varaustila.Varaustilavahti()
    ka = profiles.mean_ocv("NMC", 60, 60)
    assert _syota(v, 0, 3600, -0.5, 61.0, [ka] * 104) is None
    assert v.havainto and abs(v.havainto["ero"]) < 3


def test_varaustila_30_pros_vaarin_havaitaan_vasta_levossa():
    v = varaustila.Varaustilavahti()
    ka = profiles.mean_ocv("NMC", 60, 60)
    # Kuormassa (ajo) vertailua ei tehdä
    assert _syota(v, 0, 3000, -40.0, 90.0, [ka] * 104) is None
    # Lepoa alle 10 min: ei vielä
    assert _syota(v, 3005, 3005 + varaustila.LEPO_S - 10, -1.0, 90.0, [ka] * 104) is None
    # Toistuva ero levossa vahvistetaan
    p = _syota(v, 3005 + varaustila.LEPO_S, 3005 + varaustila.LEPO_S + 200, -1.0, 90.0, [ka] * 104)
    assert p and p["ero"] > 25


def test_varaustila_kuorma_nollaa_toistot():
    v = varaustila.Varaustilavahti()
    ka = profiles.mean_ocv("NMC", 50, 50)
    _syota(v, 0, varaustila.LEPO_S + 70, -1.0, 85.0, [ka] * 96)
    assert v.osumat >= 1 and v.poikkeama is None
    v.syota(varaustila.LEPO_S + 80, -20.0, 85.0, [ka] * 96, "NMC")
    assert v.osumat == 0


def test_varaustila_ei_koske_lfp_eika_teslaa():
    assert not varaustila.kaytossa("meb", "LFP")
    assert not varaustila.kaytossa("m3", "NMC")
    assert not varaustila.kaytossa(None, "NMC")
    for plat in ("meb", "hkmc", "leaf", "mg"):
        assert varaustila.kaytossa(plat, "NMC"), plat


def test_varaustila_vajaat_kennot_ei_vertailua():
    v = varaustila.Varaustilavahti()
    ka = profiles.mean_ocv("NMC", 60, 60)
    kennot = [ka] * 50 + [None] * 54
    assert _syota(v, 0, 3600, -0.5, 95.0, kennot) is None
    assert v.havainto is None


def test_uskottavuus_hylkaa_varaustilakeskeytyksen():
    from akveri.analysis import uskottavuus
    r = {"meta": {"merkinnat": {"keskeytetty_varaustila": {"ero": 30}}}, "yhteenveto": {"kunto_pct": 95}}
    assert uskottavuus(r) == [varaustila.SYY]


# ---- Akun koon tunnistus autosta (app.mallitarkistus) -------------------------------------------------------------
import os  # noqa: E402
import tempfile  # noqa: E402

os.environ.setdefault("AKVERI_MITTAUSKANSIO", tempfile.mkdtemp(prefix="akveri-testi-"))


def _yhdista(tmp, valittu, **opts):
    from akveri.app import App
    from akveri.simulator import ESITTELYAUTOT, MebSimulator
    from test_testityypit import wait_until
    app = App(tmp)
    o = {**ESITTELYAUTOT["id7-86"]["opts"], **opts}
    o.pop("chem", None)
    src = MebSimulator(**{k: v for k, v in o.items() if k in ("cells", "nfp_kwh", "bol_kwh", "weak_cell", "vin")},
                       soc=0.6, accel=1)
    src.set_mode("park")
    src.malli_id = valittu
    app.connect("demo", sim=src)
    n = o["cells"]
    assert wait_until(lambda: app.decoder.hk.get("cells") == n and app.decoder.hk.get("energia_kwh")
                      and app.decoder.state.bms_soh_pct, 30)
    return app, src


def test_id7_tunnistetaan_vaikka_valittu_77(tmp_path):
    app, src = _yhdista(str(tmp_path), "vw-meb-77")
    vid = app.storage.add_vehicle({"vin": app.decoder.state.vin, "nimi": "ID.7", "malli_id": "vw-meb-77"})
    assert app.mallitarkistus() == "vw-meb-86"
    assert src.malli_id == "vw-meb-86" and app.decoder.hk["ref_kwh"] == 91.0
    assert app.storage.vehicle(vid)["malli_id"] == "vw-meb-86"
    assert app.mallitarkistus_esto() is None
    app.disconnect()


def test_oikea_valinta_ei_muutu(tmp_path):
    app, src = _yhdista(str(tmp_path), "vw-meb-86")
    assert app.mallitarkistus() is None and src.malli_id == "vw-meb-86" and app.mallitarkistus_esto() is None
    app.disconnect()


def test_96_kennoa_erotetaan_energiasta(tmp_path):
    """77 kWh:n akku (96 kennoa), jolle on valittu 86 kWh: 52 ja 77 kWh:n akusta valitaan energiasisällön mukaan."""
    app, src = _yhdista(str(tmp_path), "vw-meb-86", cells=96, nfp_kwh=74.0, bol_kwh=82.0)
    # 77 ja 79 kWh (82 ja 84 kWh brutto) eroavat vain 2,4 %: energiasisältö ei erota niitä luotettavasti, joten
    # käyttäjä valitsee (52 kWh rajautuu pois energiasisällön perusteella).
    assert app.mallitarkistus() is None and src.malli_id == "vw-meb-86"
    vaihtoehdot = app.malli_epaselva["vaihtoehdot"]
    assert any("77" in v for v in vaihtoehdot) and any("79" in v for v in vaihtoehdot)
    assert not any("52" in v for v in vaihtoehdot) and app.mallitarkistus_esto()
    app.disconnect()
    app, src = _yhdista(str(tmp_path), "vw-meb-77", cells=96, nfp_kwh=50.0, bol_kwh=55.0)
    assert app.mallitarkistus() == "vw-meb-52", "52 kWh:n akku valittuna 77: energiasisältö ja kunto eivät sovi"
    app.disconnect()


def test_77_heikentynyt_ei_vaihdu_pienempaan(tmp_path):
    """Heikentynyt 77 kWh:n akku (kunto 72 %) ei saa vaihtua 52 kWh:n akuksi: kuntoprosentti ratkaisee."""
    app, src = _yhdista(str(tmp_path), "vw-meb-77", cells=96, nfp_kwh=59.0, bol_kwh=82.0)
    assert app.mallitarkistus() is None and src.malli_id == "vw-meb-77"
    app.disconnect()


# ---- E-GMP: todellinen kennomäärä selviää kaikista kuudesta kennosivusta ---------------------------------------
def _egmp(malli_id, todellinen, kierroksia=4):
    from akveri import hkmc
    m = profiles.get(malli_id)
    d = TeslaDecoder()
    d.configure("hkmc", **hkmc.decoder_opts(m))
    loop, _ = hkmc.requests_for(m)
    assert len([c for _, _, c in loop if c in hkmc.P_CELLS]) == 6, "kaikki kuusi kennosivua kysytään"
    t = 1.0
    for _ in range(kierroksia):
        for s, pid in enumerate(hkmc.P_CELLS):
            v = [3.80 if s * 32 + j < todellinen else None for j in range(32)]
            d.feed(t, pid, hkmc.encode_cells(v))
            t += 0.1
    return d


def test_egmp_oikea_valinta():
    for mid, n in (("hy-ioniq5-58", 144), ("hy-ioniq5-72", 180), ("kia-ev6-84", 192), ("hy-ioniq6-53", 132)):
        d = _egmp(mid, n)
        assert d.hk["cells"] == n and not d.hk.get("kennomaara_valittu"), mid


def test_egmp_192_valittuna_144_havaitaan():
    d = _egmp("hy-ioniq5-63", 192)
    assert d.hk["cells"] == 192 and d.hk["kennomaara_valittu"] == 144


def test_egmp_144_valittuna_192_havaitaan():
    d = _egmp("kia-ev6-84", 144)
    assert d.hk["cells"] == 144 and d.hk["kennomaara_valittu"] == 192


def test_kayttaja_valitsee_koon_vaihtoehdoista(tmp_path):
    """Epäselvä akun koko (77 tai 79 kWh): käyttäjä valitsee vaihtoehdoista, ja valinta pysyy. Muuta kuin tarjottua
    vaihtoehtoa ei voi valita."""
    import pytest
    app, src = _yhdista(str(tmp_path), "vw-meb-86", cells=96, nfp_kwh=74.0, bol_kwh=82.0)
    vid = app.storage.add_vehicle({"vin": app.decoder.state.vin, "nimi": "ID", "malli_id": "vw-meb-86"})
    app.mallitarkistus()
    assert app.mallitarkistus_esto() and "vw-meb-79" in app.malli_epaselva["idt"]
    with pytest.raises(ValueError):
        app.valitse_malli("vw-meb-52")
    with pytest.raises(ValueError):
        app.valitse_malli("m3-lr-2019-2020-nca")
    assert app.valitse_malli("vw-meb-79")
    assert src.malli_id == "vw-meb-79" and app.mallitarkistus_esto() is None
    for _ in range(3):
        assert app.mallitarkistus() is None and src.malli_id == "vw-meb-79" and app.mallitarkistus_esto() is None
    assert app.storage.vehicle(vid)["malli_id"] == "vw-meb-79"
    app.disconnect()
