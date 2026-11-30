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
