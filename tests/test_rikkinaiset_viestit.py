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


def test_ajotesti_kayttaa_levossa_luettuja_kennoarvoja():
    """Mittaus aloitettiin heti pikalatauksen jälkeen (lepo 0 min): kennoryhmät luettiin virran muuttuessa eri
    hetkinä ja ero näytti 93 mV:lta. Ajon jälkeen levossa ero oli 13 mV. Arvio tehdään levossa luetuista arvoista."""
    from akveri.analysis import _analyze_cells_other
    sekava = [3.34 + (0.09 if k in (7, 8, 9, 34, 35, 36) else 0.0) for k in range(106)]
    levossa = [3.25 + (k % 3) * 0.006 for k in range(106)]
    snaps = [{"nimi": "ajo_alku", "data": {"kennot": sekava, "soc_avg": 62.1, "pack_i": 6.8}},
             {"nimi": "loppu", "data": {"kennot": levossa, "soc_avg": 27.7, "pack_i": 1.3}}]
    meta = {"merkinnat": {"ajo_alku": {"lepo_min": 0.0, "ohitettu": True}, "ajo_loppu": {"lepo_min": 1.3}}}
    res = {"huomiot": []}
    _analyze_cells_other(res, snaps, meta, "ajotesti")
    assert res["kennot"]["ero_mv"] < 15 and "ajon jälkeen" in res["kennot_otsikko"]
    assert not res["kennot"]["poikkeavat"]
    # Kun ennen ajoa levättiin riittävästi, käytetään ennen ajoa luettuja arvoja kuten ennenkin
    meta["merkinnat"]["ajo_alku"] = {"lepo_min": 15.0, "ohitettu": False}
    res = {"huomiot": []}
    _analyze_cells_other(res, snaps, meta, "ajotesti")
    assert "ennen ajoa" in res["kennot_otsikko"] and res.get("kennot_matala")


def test_vanhat_kennoarvot_eivat_paady_mittaukseen():
    """Ennen mittausta luetut kennoarvot (esim. edellisestä yhteydestä) jätetään pois, kun ne eivät ole päivittyneet."""
    d = TeslaDecoder()
    for _ in range(3):
        for mux in range(36):
            d.feed(0, ID_BRICKS, _bricks(mux, 3.01, 3.01, 3.01))
    for mux in range(30):
        d.feed(500 + mux, ID_BRICKS, _bricks(mux, 3.33, 3.33, 3.33))
    kaikki = d.bricks_list()
    tuoreet = d.bricks_list(max_ika=120.0)
    assert min(v for v in kaikki if v) < 3.1
    assert all(v is None or v > 3.3 for v in tuoreet) and sum(1 for v in tuoreet if v) == 90


def test_ajotesti_ilman_lepoa_ei_arvioi_kennoja():
    """Pika-ajotesti aloitettiin ja lopetettiin ilman lepoa: kennoryhmiä ei verrata (ennen 294 mV, Poikkeava)."""
    from akveri.analysis import _analyze_cells_other
    sekava = [3.27 - (0.26 if k in (84, 85) else 0.0) for k in range(106)]
    snaps = [{"nimi": "ajo_alku", "data": {"kennot": sekava, "soc_avg": 97.4, "pack_i": 3.3}},
             {"nimi": "loppu", "data": {"kennot": sekava, "soc_avg": 93.0, "pack_i": 6.6}}]
    meta = {"merkinnat": {"ajo_alku": {"lepo_min": 0.0, "ohitettu": True}, "ajo_loppu": {"lepo_min": 0.0}}}
    res = {"huomiot": []}
    _analyze_cells_other(res, snaps, meta, "pika_ajo")
    assert not res.get("kennot") and res["kennot_ei_arvioitu"] == "lepo" and not res.get("kennot_matala")


def _syota_kierros(d, t, arvo):
    for mux in range(36):
        d.feed(t + mux * 0.7, ID_BRICKS, _bricks(mux, arvo(3 * mux + 1), arvo(3 * mux + 2), arvo(3 * mux + 3)))
    return t + 36 * 0.7


def test_lepo_paattyy_kun_kennoryhmien_erot_tasaantuvat():
    """Lepo päättyy tasaantumiseen, ei kiinteään aikaan: erot vaimenevat ajon jälkeen, kokonaisjännite saa
    jatkaa nousuaan (todettu oikeissa autoissa)."""
    import math
    from akveri.recorder import LEPO_MIN_S, Tasaantuminen
    d = TeslaDecoder()
    t = _syota_kierros(d, 0.0, lambda k: 3.30)
    t = _syota_kierros(d, t, lambda k: 3.30)
    tas = Tasaantuminen(None)
    alku = t
    tas.aloita(alku)
    valmis_t = None
    while t - alku < 600 and valmis_t is None:
        lepo_s = t - alku
        # ryhmä 40 palautuu muita hitaammin (30 mV → 0, aikavakio 40 s); kaikki nousevat yhdessä 2 mV/min
        t = _syota_kierros(d, t, lambda k: 3.30 + lepo_s / 30000 - (0.03 * math.exp(-lepo_s / 40) if k == 40 else 0))
        if tas.paivita(t, d):
            valmis_t = t - alku
    assert valmis_t is not None and LEPO_MIN_S <= valmis_t < 240, valmis_t
    assert tas.syy == "tasaantunut" and tas.muutos_mv < tas.raja_mv


def test_karkealla_tarkkuudella_lepo_on_vahimmaisaika():
    from akveri.recorder import LEPO_MIN_S, Tasaantuminen
    assert Tasaantuminen(20.0).raja_mv == 60.0 and Tasaantuminen(None).raja_mv == 4.0
    d = TeslaDecoder()
    t = _syota_kierros(d, 0.0, lambda k: 3.62)
    tas = Tasaantuminen(20.0)
    tas.aloita(t)
    alku = t
    while not tas.paivita(t, d):
        t = _syota_kierros(d, t, lambda k: 3.62)
        assert t - alku < 300
    assert LEPO_MIN_S <= t - alku < 150


def test_lepo_tasaantuu_vaikka_ryhmien_maara_tarkentuu_ja_osa_ei_paivity():
    """Oikea Model 3 -mittaus (LFP, 5 °C): ryhmien määrä (106) selvisi vasta levon aikana ja auto ei lähettänyt
    levossa kahta multipleksiä lainkaan. Tunnistus ei saa kaatua: lukematta jääneitä ryhmiä odotetaan enintään
    TAYDENNYS_S, jonka jälkeen lepo päättyy niillä ryhmillä, jotka saatiin."""
    from akveri.recorder import LEPO_MAX_S, LEPO_MIN_S, Tasaantuminen
    d = TeslaDecoder()
    tas = Tasaantuminen(None)
    tas.aloita(0.0)
    t, valmis_t, kierros = 0.0, None, 0
    while t < LEPO_MAX_S and valmis_t is None:
        for mux in range(34):
            if mux == 1:
                continue
            d.feed(t, ID_BRICKS, _bricks(mux, 3.3081, 3.3082, 3.3083))
            if tas.paivita(t, d):
                valmis_t = t
                break
            t += 0.7
        if kierros == 1:
            d.feed(t, ID_BRICKS, bytes([35, 0x02, 0x29, 0x81, 0, 0, 0, 0]))   # kertoo ryhmiä olevan 106
            assert d.state.brick_count == 106
        kierros += 1
    from akveri.recorder import TAYDENNYS_S
    assert valmis_t is not None and LEPO_MIN_S + TAYDENNYS_S <= valmis_t < 150 + TAYDENNYS_S, valmis_t
    assert tas.syy == "tasaantunut_osittain"
    # multipleksiä 1 (ryhmät 4–6) ja 34 (ryhmät 103–105) ei lähetetty
    assert tas.puuttuvat == [4, 5, 6, 103, 104, 105] and tas.tila(valmis_t)["puuttuu"] == 6


def test_lepo_odottaa_lukematta_jaanytta_kennoryhmaa():
    """Oikea Model 3 -mittaus (00011): ajon jälkeisessä levossa sovitin pudotti ryhmien 91–93 viestin koko levon
    ajan. Kun erot ovat tasaantuneet, puuttuvaa ryhmää odotetaan, ja lepo päättyy heti, kun se saadaan."""
    from akveri.recorder import LEPO_MIN_S, TAYDENNYS_S, Tasaantuminen
    d = TeslaDecoder()
    tas = Tasaantuminen(None)
    tas.aloita(0.0)
    t, valmis_t, odotus_nahty = 0.0, None, False
    while t < 400 and valmis_t is None:
        for mux in range(36):
            # ryhmien 91–93 viesti (multipleksi 30) tulee perille vasta 100 s levon alusta
            if mux == 30 and t < 100:
                continue
            d.feed(t, ID_BRICKS, bytes([35, 0x02, 0x29, 0x81, 0, 0, 0, 0]) if mux == 35 else
                   _bricks(mux, 3.3081, 3.3082, 3.3083))
            if tas.paivita(t, d):
                valmis_t = t
                break
            z = tas.tila(t)
            if z["tasaantunut"] and not tas.valmis:
                odotus_nahty = True
                assert z["puuttuu"] == 3 and tas.puuttuvat == [91, 92, 93]
            t += 0.7
    assert d.state.brick_count == 106
    assert odotus_nahty, "tasaantumisen jälkeen odotettiin puuttuvia ryhmiä"
    assert tas.syy == "tasaantunut" and 100 <= valmis_t < 100 + 30 and valmis_t < LEPO_MIN_S + TAYDENNYS_S + 30, valmis_t
    assert tas.tila(valmis_t)["puuttuu"] == 0


def test_katkennut_tiedonsiirto_ei_nayta_tasaantumiselta():
    from akveri.recorder import LEPO_MAX_S, Tasaantuminen
    d = TeslaDecoder()
    t = _syota_kierros(d, 0.0, lambda k: 3.30)
    tas = Tasaantuminen(None)
    tas.aloita(t)
    alku = t
    t = _syota_kierros(d, t, lambda k: 3.30)
    # Kennoviestejä ei enää tule: lepo päättyy vasta enimmäisaikaan
    while not tas.paivita(t, d):
        t += 2.0
    assert tas.syy == "enimmaisaika" and t - alku >= LEPO_MAX_S


def test_vanha_tieto_ei_nay_yhdistettyna():
    """Irrotettu sovitin tai nukahtanut auto: viestit eivät enää näy, vaikka ne olisi nähty aiemmin."""
    from akveri.decoder import TUORE_S
    d = TeslaDecoder()
    for k in range(20):
        d.feed(100.0 + k * 0.1, ID_HV, _hv(350.0, -2.0))
    hv = lambda r: next(x for x in r if x["tunniste"] == f"0x{ID_HV:03X}")
    assert hv(d.bus_report(102.0))["nakyy"] and hv(d.bus_report())["nakyy"]
    assert not hv(d.bus_report(102.0 + TUORE_S + 1))["nakyy"]
    assert abs(d.tiedon_ika(102.0 + TUORE_S + 1) - (TUORE_S + 1.1)) < 0.01 and TeslaDecoder().tiedon_ika(5.0) is None


def test_tasaantumista_ei_todeta_ennen_kuin_ryhmien_maara_tiedossa():
    """Suurin luettu ryhmänumero ei ole ryhmien määrä: ilman auton ilmoittamaa määrää lepo kestää enimmäisajan."""
    from akveri.recorder import LEPO_MAX_S, Tasaantuminen
    d = TeslaDecoder()
    tas = Tasaantuminen(None)
    tas.aloita(0.0)
    t = 0.0
    while not tas.paivita(t, d):
        for mux in range(34):
            if mux != 1:
                d.feed(t, ID_BRICKS, _bricks(mux, 3.3081, 3.3082, 3.3083))
        t += 2.0
    assert d.state.brick_count is None and tas.syy == "enimmaisaika" and t >= LEPO_MAX_S


def test_harvoin_kysytty_tieto_ei_katkaise_yhteytta():
    """Minuutin välein kysytty tieto (esim. MG:n kuntoarvio) näkyy, kun muuta tietoa tulee jatkuvasti."""
    d = TeslaDecoder()
    t = 0.0
    while t < 200:
        d.feed(t, ID_HV, _hv(350.0, -2.0))
        if t % 60 == 0:
            d.feed(t, ID_BRICKS, _bricks(0, 3.3, 3.3, 3.3))
        t += 1.0
    r = {x["tunniste"]: x for x in d.bus_report(t + 5)}
    assert r[f"0x{ID_BRICKS:03X}"]["nakyy"] and r[f"0x{ID_HV:03X}"]["nakyy"]
    r = {x["tunniste"]: x for x in d.bus_report(t + 200)}
    assert not r[f"0x{ID_BRICKS:03X}"]["nakyy"] and not r[f"0x{ID_HV:03X}"]["nakyy"]


def _lepo_tallentaja(n=6):
    """Kevyt Recorder ilman sovellusta: vain kennoryhmien levon arvojen käsittely."""
    import types
    from akveri.recorder import Recorder
    r = Recorder.__new__(Recorder)
    r.test_id, r.finishing, r.collect_bricks, r.vaihe = 1, False, False, "lepo_ajo_alku"
    r._lepo_kennot, r._brick_win, r.brick_acc, r.rest_since = {}, {}, {}, None
    st = types.SimpleNamespace(brick_count=n, bricks={})
    r.app = types.SimpleNamespace(decoder=types.SimpleNamespace(state=st))
    return r


def test_levon_kennokuvaan_ei_oteta_ennen_lepoa_luettuja():
    """Oikea Model 3 -mittaus (2.0.26): ryhmät 82–84 luettiin ennen lepoa eikä auto lähettänyt niitä levossa
    uudelleen, jolloin raportti näytti ne 36 mV muita alempana. Levon kennokuvaan otetaan vain levossa luetut."""
    r = _lepo_tallentaja(6)
    for k in range(1, 7):                     # ennen lepoa, kuormassa
        r._on_brick(0.0, k, 3.27, -60.0)
    r.rest_since = 10.0
    for t in (20.0, 60.0, 100.0):             # levossa ryhmät 1–5; ryhmää 6 ei lähetetä
        for k in range(1, 6):
            r._on_brick(t, k, 3.30 + (0.001 if t > 50 else -0.004), -1.3)
    r._on_brick(105.0, 4, 3.31, -40.0)        # ajoon lähdön hetki: suuri virta ei kelpaa
    arvot, kpl = r._lepo_kennoarvot(110.0)
    assert arvot[5] is None and kpl == 0
    # Levon jälkimmäisen puoliskon (t ≥ 60) keskiarvo: alun tasaantumaton lukema ei vaikuta
    assert all(abs(v - 3.301) < 1e-9 for v in arvot[:5]), arvot


def test_ajotestissa_kaytetaan_kattavampaa_lepoa():
    from akveri.analysis import _analyze_cells_other
    kaikki = [3.30 + 0.001 * (k % 3) for k in range(106)]
    vajaa = list(kaikki)
    vajaa[81:84] = [None, None, None]
    snaps = [{"nimi": "ajo_alku", "t": 1, "data": {"kennot": vajaa, "soc_avg": 80, "pack_i": 1.3}},
             {"nimi": "loppu", "t": 9, "data": {"kennot": kaikki, "soc_avg": 79, "pack_i": 1.3}}]
    meta = {"merkinnat": {"ajo_alku": {"tasaantunut": True, "lepo_min": 1.4},
                          "ajo_loppu": {"tasaantunut": True, "lepo_min": 2.5}}}
    res = {"huomiot": []}
    _analyze_cells_other(res, snaps, meta, "ajotesti")
    assert res["kennot_otsikko"].endswith("ajon jälkeen") and res["kennot"]["lkm"] == res["kennot"]["yht"] == 106
    # Jos ennen ajoa on luettu kaikki, se on ensisijainen (korkeampi varaus)
    snaps[0]["data"]["kennot"] = kaikki
    res = {"huomiot": []}
    _analyze_cells_other(res, snaps, meta, "ajotesti")
    assert res["kennot_otsikko"].endswith("ennen ajoa")


def test_uudelleenlaskenta_rajaa_levon_arvot_raakadatasta(tmp_path):
    import gzip
    from akveri.analysis import _lepokennot_raakadatasta
    rivit = ["# aika;tunniste;data"]
    hv = lambda t, i: f"{t:.3f};132;{_hv(350.0, i).hex().upper()}"
    br = lambda t, mux, v: f"{t:.3f};401;{_bricks(mux, v, v, v).hex().upper()}"
    rivit += [hv(0.0, -60.0)] + [br(0.1 + m * 0.01, m, 3.27) for m in range(36)]   # ennen lepoa
    for t in range(10, 100, 10):                                                     # levossa, mux 27 puuttuu
        rivit.append(hv(float(t), -1.3))
        rivit += [br(t + 0.1 + m * 0.01, m, 3.30) for m in range(36) if m != 27]
    p = tmp_path / "raaka.csv.gz"
    with gzip.open(p, "wt") as f:
        f.write("\n".join(rivit) + "\n")
    out = _lepokennot_raakadatasta(str(p), {"ajo_alku": (5.0, 100.0)})["ajo_alku"]
    assert len(out) == 108 and out[81:84] == [None, None, None]
    assert all(abs(v - 3.30) < 1e-9 for i, v in enumerate(out) if not 81 <= i <= 83)
