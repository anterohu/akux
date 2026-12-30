"""Jokainen kyselyllä luettava mallipohja (kaikki merkit, vuosimallit ja akkukoot) simuloidulla autolla.

Jokaiselle profiles.json-mallille:
1. Valmistenumero: merkki ja vuosimalli tunnistetaan, ja malli on valmistenumeron mukaisten ehdokkaiden joukossa.
2. Oikein valittu malli: arvot luetaan, kennoryhmien määrä täsmää, malli ei vaihdu eikä mittausta estetä, ja
   varaustilan tarkistus ei hälytä.
3. Väärin valittu saman merkin ja alustan malli: akun koon tunnistus ei koskaan vaihda mallia väärään. Malli
   joko vaihtuu oikeaksi tai mittaus estetään, kunnes oikea koko on valittu (vaihtoehdoissa oikea malli).
4. Itsepurkaustestin vähimmäiskesto ja mittaustarkkuus ovat alustan mukaiset.
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", tempfile.mkdtemp(prefix="akveri-testi-"))

from akveri import polled, profiles, vin as vinmod  # noqa: E402
from akveri.simulator import _vin_with_check  # noqa: E402
from test_testityypit import wait_until  # noqa: E402

VUOSIMERKIT = {2011: "B", 2012: "C", 2013: "D", 2014: "E", 2015: "F", 2016: "G", 2017: "H", 2018: "J",
               2019: "K", 2020: "L", 2021: "M", 2022: "N", 2023: "P", 2024: "R", 2025: "S", 2026: "T",
               2027: "V"}
WMI = {"Hyundai": "KMH", "Kia": "KNA", "Nissan": "JN1", "Volkswagen": "WVW", "Škoda": "TMB", "Audi": "WAU",
       "Cupra": "VSS", "MG": "LSJ", "Genesis": "KMT", "Peugeot": "VR3", "Opel": "VXK", "Citroën": "VR7", "DS": "VR1", "BYD": "LGX"}
# Kennoryhmien määrä simuloidussa autossa, kun mallipohja ei kerro sitä (luetaan autosta). Kona ja e-Niro 39 kWh:
# nimellisjännite 327 V eli 90 sarjakennoa (90s2p).
OLETUSKENNOT = {"hy-kona-39": 90, "kia-eniro-39": 90, "skoda-meb-58-lfp": 102,
                # Uudet mallit, joiden kennomäärä luetaan autosta: simuloinnissa nimellisjännitteestä arvioitu määrä
                # (Kian ja Hyundain ilmoittamat nimellisjännitteet / 3,65 V)
                "kia-ev3-58": 101, "kia-ev4-81": 93, "kia-ev4-58": 101, "kia-ev5-81": 110, "kia-ev9-76": 174,
                "kia-pv5-71": 110, "kia-pv5-51": 80, "hy-kona2-48": 88, "hy-inster-49": 85, "hy-inster-42": 73,
                "gen-g80e-87": 192, "peu-ecmp-54": 102, "opel-ecmp-54": 102, "cit-ecmp-54": 102, "ds-ecmp-54": 102,
                # BYD Blade (3,2 V / kenno): kapasiteetti / (3,2 V × kennon ampeerituntimäärä)
                "byd-atto3-50": 104, "byd-dolphin-60": 126, "byd-dolphinsurf-30": 96, "byd-dolphinsurf-43": 100,
                "byd-atto2-45": 104, "byd-sealu-87": 160}

KYSELYMALLIT = [m for m in profiles.models() if polled.for_model(m)]


def _vin(m, vuosi):
    return _vin_with_check(f"{WMI[m['merkki']]}ZZZ0Z0{VUOSIMERKIT[vuosi]}A123456")


def _kennot(m):
    n = m.get("sarjakennot")
    if isinstance(n, list):
        n = n[0]
    return n or OLETUSKENNOT.get(m["id"]) or 96


def _sim(m, **kw):
    n = _kennot(m)
    bol = float(m.get("netto_kwh") or m["viite_kwh"])
    o = {"chem": m["kemia"], "cells": n, "nfp_kwh": round(bol * 0.93, 2), "bol_kwh": bol, "weak_cell": 3,
         "vin": _vin(m, m["vuodet"][-1]), "soc": 0.6, "accel": 1}
    o.update(kw)
    src = polled.for_model(m).simulator(m, **o)
    src.set_mode("park")
    return src


def _yhdista(tmp, m, valittu):
    from akveri.app import App
    app = App(tmp)
    src = _sim(m)
    src.malli_id = valittu
    app.connect("demo", sim=src)
    mg = src.platform in ("mg", "byd")
    n = 2 * (src.g["lohkot"] if src.platform == "mg" else src.LOHKOT) if mg else src.n
    ok = wait_until(lambda: app.decoder.state.brick_count == n and len(app.decoder.state.bricks) == n
                    and app.decoder.state.soc_avg is not None and app.decoder.state.vin
                    and (mg or app.decoder.hk.get("cells") in (src.n, None))
                    and (src.platform != "meb" or app.decoder.hk.get("energia_kwh"))
                    and (src.platform not in ("meb", "ariya") or app.decoder.state.bms_soh_pct), 40)
    assert ok, f"{m['id']}: arvoja ei saatu luettua (kennoryhmiä {app.decoder.state.brick_count}/{n})"
    return app, src


@pytest.mark.parametrize("m", KYSELYMALLIT, ids=lambda m: m["id"])
def test_valmistenumero_jokainen_vuosi(m):
    for vuosi in m["vuodet"]:
        v = vinmod.decode(_vin(m, vuosi))
        assert v["kelvollinen"] and v["merkki"] == m["merkki"], (m["id"], vuosi, v)
        if WMI[m["merkki"]] not in vinmod.VUOSI_EI_VIN:
            assert v["vuosimalli"] == vuosi, (m["id"], vuosi, v.get("vuosimalli"))
        ehd = [x["id"] for x in profiles.models()
               if x.get("alusta") == m["alusta"] and x["merkki"] == v["merkki"]
               and (not v.get("vuosimalli") or v["vuosimalli"] in x["vuodet"])]
        assert m["id"] in ehd, (m["id"], vuosi)


@pytest.mark.parametrize("m", KYSELYMALLIT, ids=lambda m: m["id"])
def test_oikein_valittu_malli(m, tmp_path):
    app, src = _yhdista(str(tmp_path), m, m["id"])
    try:
        assert app.mallitarkistus() is None, f"{m['id']}: oikein valittu malli vaihtui"
        assert src.malli_id == m["id"]
        assert app.mallitarkistus_esto() is None, (m["id"], app.mallitarkistus_esto())
        st = app.decoder.state
        assert abs(st.soc_avg - 60) < 3, (m["id"], st.soc_avg)
        vahti = getattr(app, "varaustilavahti", None)
        if vahti is not None:
            assert not getattr(app, "varaustilaesto", lambda: None)(), m["id"]
        assert vinmod.decode(st.vin)["merkki"] == m["merkki"]
    finally:
        app.disconnect()


def _vaarat(m):
    """Saman merkin ja kyselyryhmän muut mallit (auto vastaa samoihin kyselyihin), yksi jokaista erilaista akkua
    (kennot, koko, kemia) kohden. Eri kyselyryhmän mallissa auto ei vastaa kyselyihin, jolloin yhteys ei muodostu.
    Kona- ja Ioniq-ryhmät (sama kyselytapa, eri kennomäärä) testataan erikseen."""
    out, nahty = [], set()
    for x in KYSELYMALLIT:
        if x["alusta"] != m["alusta"] or x["merkki"] != m["merkki"] or x["id"] == m["id"]:
            continue
        if x.get("kyselyryhma") != m.get("kyselyryhma") and not (
                {x.get("kyselyryhma"), m.get("kyselyryhma")} <= {"kona", "ioniq38", "ioniq28"}):
            continue
        k = (x.get("kyselyryhma"), str(x.get("sarjakennot")), x["viite_kwh"], x["kemia"])
        if k not in nahty:
            nahty.add(k)
            out.append(x)
    return out


def _sama_akku(a, b):
    return a["kemia"] == b["kemia"] and abs(a["viite_kwh"] - b["viite_kwh"]) < 0.5


# Mallit, joita ei voi erottaa autosta luetuista tiedoista (sama kennomäärä, akunhallinta ei ilmoita energiaa):
# käyttäjän valinta jää voimaan. Kirjataan TARKISTUSLISTA.md:hen.
EROTTAMATTOMAT = []


@pytest.mark.parametrize("m", [m for m in KYSELYMALLIT if _vaarat(m)], ids=lambda m: m["id"])
def test_vaarin_valittu_ei_vaihdu_vaaraan(m, tmp_path):
    """Jokainen väärä saman merkin malli valittuna: malli vaihtuu oikeaksi (tai samaksi akuksi), mittaus estetään
    oikean koon valintaan asti, tai mallit ovat autosta luetuilla tiedoilla erottamattomat."""
    for x in _vaarat(m):
        from akveri.app import App
        app = App(str(tmp_path))
        src = _sim(m)
        src.malli_id = x["id"]
        app.connect("demo", sim=src)
        try:
            # Kuten yhteysvahti: akun koko tarkistetaan toistuvasti, kunnes tulos on vakaa
            import time
            loppu, vakaa, edellinen = time.time() + 60, 0, None
            while time.time() < loppu and vakaa < 3:
                time.sleep(1.0)
                st = app.decoder.state
                if not (st.vin and st.soc_avg is not None and st.bricks):
                    continue
                app.mallitarkistus()
                tila = (src.malli_id, st.brick_count, len(st.bricks), bool(app.mallitarkistus_esto()))
                vakaa = vakaa + 1 if tila == edellinen and tila[1] == tila[2] else 0
                edellinen = tila
            tulos = profiles.get(src.malli_id)
            esto = app.mallitarkistus_esto()
            e = getattr(app, "malli_epaselva", None) or {}
            if esto:
                vaihtoehdot = e.get("vaihtoehdot") or []
                assert not vaihtoehdot or any(_sama_akku(profiles.get(i) or {"kemia": None, "viite_kwh": 0}, m)
                                              for i in [y["id"] for y in KYSELYMALLIT if y["nimi"] in vaihtoehdot]), \
                    f"{m['id']}: valittuna {x['id']}, vaihtoehdoissa ei oikeaa akkua: {vaihtoehdot}"
                continue
            if _sama_akku(tulos, m):
                continue
            assert src.malli_id == x["id"], f"{m['id']}: valittuna {x['id']}, vaihtui väärään {src.malli_id}"
            # Jäi käyttäjän valintaan: sallittu vain, jos mallit ovat autosta luetuilla tiedoilla erottamattomat
            assert x.get("sarjakennot") in (None, _kennot(m)) or m.get("sarjakennot") is None, \
                f"{m['id']}: valittuna {x['id']} ({x.get('sarjakennot')} kennoa), autossa {_kennot(m)}: ei korjattu"
            e_kwh = app.decoder.hk.get("energia_kwh")
            soh = app.decoder.state.bms_soh_pct
            if e_kwh and soh:
                # Energiasisältö ja kunto erottavat koot vain sovelluksen toleranssin (8 %-yks.) ulkopuolella
                assert abs(100 * e_kwh / x["viite_kwh"] - min(soh, 100)) <= 8.0 and e_kwh <= 1.08 * x["viite_kwh"], \
                    f"{m['id']}: valittuna {x['id']}, energiasisältö kertoo eron mutta mallia ei korjattu"
            EROTTAMATTOMAT.append((m["id"], x["id"]))
        finally:
            app.disconnect()


def test_zz_erottamattomat_raportti():
    print("\nEROTTAMATTOMAT:", sorted(set(tuple(sorted(p)) for p in EROTTAMATTOMAT)))


@pytest.mark.parametrize("m", KYSELYMALLIT, ids=lambda m: m["id"])
def test_itsepurkaus_alustan_mukaan(m):
    """1 mV:n portain ilmoittavilla merkeillä, joilla itsepurkaustesti on sallittu, seisonta on vähintään 12 h."""
    pm = polled.for_model(m)
    if pm.ITSEPURKAUS_OK and (pm.RESOLUUTIO_MV or 0) >= 1.0:
        assert polled.itsepurkaus_min_h(pm) >= 12, m["id"]
    else:
        assert polled.itsepurkaus_min_h(pm) == 0 or pm.ITSEPURKAUS_OK, m["id"]


TESLAMALLIT = [m for m in profiles.models() if m.get("alusta") in ("m3", "sx")]
# Tesla-mallit, joiden kennomäärä luetaan autosta (mallipohja ei kerro sitä)
TESLA_OLETUS = {"my-4680": 96, "ct-awd": 96, "my-rwd-lfp-byd": 120}


@pytest.mark.parametrize("m", TESLAMALLIT, ids=lambda m: m["id"])
def test_tesla_jokainen_malli_luetaan(m, tmp_path):
    """Jokainen Tesla-mallipohja: kennoryhmät, varaustila ja energia luetaan oikean alustan viesteistä."""
    from akveri.app import App
    from akveri.simulator import BatterySimulator
    n = m.get("sarjakennot")
    n = (n[-1] if isinstance(n, list) else n) or TESLA_OLETUS[m["id"]]
    bol = float(m["viite_kwh"])
    kw = {"platform": m["alusta"], "cells": n, "chem": m["kemia"], "bol_kwh": bol, "nfp_kwh": round(bol * 0.92, 2),
          "soc": 0.6, "accel": 1}
    if m["alusta"] == "sx":
        kw.update(energy_format="sx10", vin="5YJSA1E20FF123456")
    src = BatterySimulator(**kw)
    src.set_mode("park")
    app = App(str(tmp_path))
    app.connect("demo", sim=src)
    try:
        st = app.decoder.state
        ok = wait_until(lambda: st.brick_count == n and len(st.bricks) == n and st.soc_avg is not None, 40)
        assert ok, f"{m['id']}: kennoryhmiä {st.brick_count}/{len(st.bricks)}, odotettu {n}"
        assert abs(st.soc_avg - 60) < 3, (m["id"], st.soc_avg)
        with app.decoder.lock:
            vals = [v for v in st.bricks.values() if v]
        assert all(1.5 < v < 4.6 for v in vals), m["id"]
    finally:
        app.disconnect()


def test_epavarma_havainto_ei_esta_mittausta(tmp_path):
    """Jännitteestä laskettu kennomäärä, jota yhdelläkään saman merkin mallilla ei ole, tai akkukemian ristiriita
    ilman toisen kemian vaihtoehtoa ei estä mittausta eikä vaihda mallia."""
    m = profiles.get("hy-kona-64")
    app, src = _yhdista(str(tmp_path), m, m["id"])
    try:
        app._kennot_jannitteesta = lambda pm, kennot: 120
        assert app.mallitarkistus() is None and src.malli_id == m["id"] and app.mallitarkistus_esto() is None
        app._kemia_ristiriita = lambda malli: True
        assert app.mallitarkistus() is None and src.malli_id == m["id"] and app.mallitarkistus_esto() is None
    finally:
        app.disconnect()


def _pikatarkastus(app, src, m, tmp):
    """Pikatarkastus valitulla mallilla: kunto, kennoryhmät, raportti (PDF) ja merkin oma nimi raportissa."""
    from test_autot_ja_kemiat import _n_arvot, _pdf_check
    from test_testityypit import _done
    st = app.decoder.state
    vid = app.storage.add_vehicle({"vin": st.vin, "nimi": "Testiauto", "rekisteri": "ABC-123", "malli_id": m["id"]})
    pm = polled.for_model(m)
    if pm and "pikatarkastus" in (getattr(pm, "EI_TESTIT", {}) or {}):
        with pytest.raises(RuntimeError):
            app.start_test(vehicle_id=vid, tyyppi="pikatarkastus", mittarilukema=None, mittaaja="Testi")
        return
    tid = app.start_test(vehicle_id=vid, tyyppi="pikatarkastus", mittarilukema=None, mittaaja="Testi")
    t = _done(app, tid, 180)
    r = t["tulos"]
    tosi = (getattr(src, "bms_soh", None) or src.nfp / src.bol * 100)
    assert abs(r["yhteenveto"]["kunto_pct"] - tosi) < 0.6, (m["id"], r["yhteenveto"]["kunto_pct"], tosi)
    assert r["kennot"]["lkm"] == _n_arvot(src), (m["id"], r["kennot"]["lkm"], _n_arvot(src))
    assert r["ajoneuvo"]["malli_id"] == m["id"], (m["id"], r["ajoneuvo"]["malli_id"])
    _pdf_check(app, tid, ["Pikatarkastus", "ABC-123"])


@pytest.mark.parametrize("m", KYSELYMALLIT, ids=lambda m: m["id"])
def test_pikatarkastus_jokainen_malli(m, tmp_path):
    app, src = _yhdista(str(tmp_path), m, m["id"])
    try:
        assert wait_until(lambda: app.decoder.state.nfp_kwh, 40), f"{m['id']}: kuntoa ei saatu"
        _pikatarkastus(app, src, m, tmp_path)
    finally:
        app.disconnect()


@pytest.mark.parametrize("m", TESLAMALLIT, ids=lambda m: m["id"])
def test_pikatarkastus_jokainen_tesla(m, tmp_path):
    from akveri.app import App
    from akveri.simulator import BatterySimulator
    n = m.get("sarjakennot")
    n = (n[-1] if isinstance(n, list) else n) or TESLA_OLETUS[m["id"]]
    bol = float(m["viite_kwh"])
    kw = {"platform": m["alusta"], "cells": n, "chem": m["kemia"], "bol_kwh": bol, "nfp_kwh": round(bol * 0.92, 2),
          "soc": 0.6, "accel": 20}
    if m["alusta"] == "sx":
        kw.update(energy_format="sx10", vin="5YJSA1E20FF123456")
    src = BatterySimulator(**kw)
    src.set_mode("park")
    app = App(str(tmp_path))
    app.connect("demo", sim=src)
    try:
        st = app.decoder.state
        assert wait_until(lambda: st.vin and st.brick_count == n and st.soc_avg is not None and st.nfp_kwh, 40), m["id"]
        _pikatarkastus(app, src, m, tmp_path)
    finally:
        app.disconnect()
