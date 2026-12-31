"""Kaikki data kehitykseen (1.0.20): jokaisessa kokemuksessa aika ja auton pseudonyymi tunniste, tunnistuksen
lukulaitevirheen oikea syy, yhteystapa ja lukulaitteen nimi myös silloin, kun lukulaite ei avannut yhteyttä,
kartoituksen koko vastaukset ja väylän kartoituksen tallennus."""
import json
import os
import time
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", tempfile.mkdtemp(prefix="akveri-testi-"))

from akveri import kartoitus, kokemukset, sources, tunnistus  # noqa: E402

VIN = "LSJE24096NZ123456"


def _app():
    return SimpleNamespace(storage=SimpleNamespace(dir=tempfile.mkdtemp(prefix="akveri-kok-")))


def _jono(app):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(kokemukset._kansio(app.storage).glob("*.json"))]


def test_auton_tunniste_on_vakaa_eika_paljasta_valmistenumeroa():
    a = kokemukset.auto_tunniste(VIN)
    assert a == kokemukset.auto_tunniste(VIN.lower()) and len(a) == 16 and all(c in "0123456789abcdef" for c in a)
    assert VIN[:8].lower() not in a and kokemukset.auto_tunniste("LSJE2409") is None and kokemukset.auto_tunniste("") is None
    assert kokemukset.auto_tunniste("LSJE24096NZ123457") != a


def test_lukulaitteen_nimesta_poistetaan_laiteosoite():
    assert kokemukset.laitenimi("Veepeak OBDCheck BLE (AA:BB:CC:DD:EE:FF)") == "Veepeak OBDCheck BLE"
    assert kokemukset.laitenimi("BLE: IOS-Vlink 00:1A:7D:DA:71:13") == "BLE: IOS-Vlink"
    assert sources.yhteystapa("BLE: Veepeak") == "ble" and sources.yhteystapa("Bluetooth: OBDII") == "bluetooth"
    assert sources.yhteystapa("/dev/ttyUSB0") == "usb" and sources.yhteystapa("") == ""


def test_tunnistus_kun_lukulaite_ei_avannut_yhteytta():
    """1.0.18-testaajien rivit olivat tyhjiä: syy oli "Autoa ei tunnistettu", vaikka lukulaite ei avannut yhteyttä."""
    app = _app()
    tulos = {"alusta": None, "merkki": None, "vin": None, "ehdokkaat": [], "tukematon": None, "kyselyt": {},
             "naytteet": {}, "sovitin": {}, "virhe": "Bluetooth-yhteys lukulaitteeseen ei auennut.",
             "portti": "BLE: Veepeak OBDCheck BLE+ (AA:BB:CC:DD:EE:FF)", "laitenimi": "Veepeak OBDCheck BLE+ (AA:BB:CC:DD:EE:FF)"}
    assert not kokemukset.ehti_autoon(tulos)
    kokemukset.tallenna_tunnistus(app, tulos)
    k = _jono(app)[0]
    assert k["tila"] == "estetty" and k["mittaustyyppi"] == "tunnistus"
    assert k["syy"].startswith("Lukulaitteeseen ei saatu yhteyttä.") and "ei auennut" in k["syy"]
    assert k["yhteystapa"] == "ble" and k["sovitin"] == "Veepeak OBDCheck BLE+" and ":" not in k["sovitin"]
    assert k["aika"].endswith("Z") and len(k["aika"]) == 17 and k["auto"] is None


def test_tunnistus_kun_auto_vastasi_mutta_ei_tunnistunut():
    app = _app()
    tulos = {"alusta": None, "merkki": "MG", "vin": VIN, "ehdokkaat": [], "tukematon": None,
             "kyselyt": {hex(tunnistus.K_MG_7E5): [0, 2, 0, None]}, "naytteet": {},
             "sovitin": {"sovitin": "Vgate vLinker FS (STN2120 v5.8.1)", "malli": "vlinker-fs", "yhteystapa": "bluetooth"},
             "virhe": "", "portti": "Bluetooth: vLinker FS", "laitenimi": "vLinker FS"}
    assert kokemukset.ehti_autoon(tulos)
    kokemukset.tallenna_tunnistus(app, tulos)
    k = _jono(app)[0]
    assert k["syy"] == "Autoa ei tunnistettu automaattisesti." and k["yhteystapa"] == "bluetooth"
    assert k["auto"] == kokemukset.auto_tunniste(VIN) and k["vin_alku"] == VIN[:8] and VIN not in json.dumps(k)


def test_kartoitus_tallentaa_pitkat_vastaukset_kokonaan():
    assert kartoitus.NAYTE_MAX >= 400 and tunnistus.NAYTE_MAX >= 400
    k = kartoitus.Kartoitus("COM9", lahde=SimpleNamespace(), kesto_s=1)
    k.vin = VIN
    k.info = {"sovitin": "Vgate vLinker FS", "yhteystapa": "bluetooth"}
    cid = kartoitus._K + 1
    k.kyselyt = {cid: ("7E5", "22B0ED")}
    k.tilasto = {cid: [2, 0, 400, None]}
    data = bytes(range(256)) + bytes(144)
    k.naytteet[cid] = data[:kartoitus.NAYTE_MAX].hex().upper()
    r = k.kokemus({"merkki": "MG", "malli": "Marvel R"})
    assert len(bytes.fromhex(r["kyselyt"]["7E5 22B0ED"]["nayte"])) == 400
    assert r["auto"] == kokemukset.auto_tunniste(VIN) and VIN not in json.dumps(r)


def test_vaylan_kartoitus_tallentuu():
    app = _app()
    src = SimpleNamespace(simulated=False, info={"sovitin": "OBDLink EX", "yhteystapa": "usb"}, port="/dev/ttyUSB0",
                          laitenimi="OBDLink EX", kyselytilasto=None)
    dec = SimpleNamespace(state=SimpleNamespace(platform="m3", vin=VIN, nfp_kwh=None, odometer_km=None, brick_count=0, bricks={}),
                          counts=lambda: {}, total_frames=1234, hylatyt={})
    app.source, app.decoder = src, dec
    app.storage.vehicle = lambda _i: None
    app.laatu = None
    app.recorder = SimpleNamespace(marks={})
    rivit = [{"tunniste": "0x352", "kpl": 26, "taajuus_hz": 2.6, "akku": True, "kuvaus": "x"},
             {"tunniste": "0x105", "kpl": 0, "taajuus_hz": 0.0, "vastaamatta": True}]
    kokemukset.tallenna_vayla(app, rivit, "ok", "Liitäntä välittää akun tiedot.")
    k = _jono(app)[0]
    assert k["tila"] == "vaylakartoitus" and k["vayla_tulos"] == "ok" and k["syy"] == "Liitäntä välittää akun tiedot."
    assert k["vayla"][0] == {"tunniste": "0x352", "kpl": 26, "taajuus_hz": 2.6, "akku": True, "vastaamatta": False}
    assert k["vayla"][1]["vastaamatta"] is True and k["auto"] == kokemukset.auto_tunniste(VIN) and k["aika"]


def test_sovellus_suljettiin_kesken_mittauksen_lupa_perutaan_ja_data_lahtee():
    """Avoimet testiluvat jäivät palvelimelle, kun sovellus suljettiin kesken mittauksen: lupaa ei peruttu, eikä
    keskeytyksestä lähtenyt kehitysdataa. Nyt jatkamaton mittaus suljetaan käynnistyksessä hallitusti."""
    from akveri.app import App
    from akveri import kehitysdata
    vanha = os.environ.get("AKVERI_DATA")
    os.environ["AKVERI_DATA"] = tempfile.mkdtemp(prefix="akveri-kesk-")
    try:
        _suljettiin(App, kehitysdata)
    finally:
        if vanha is None:
            os.environ.pop("AKVERI_DATA", None)
        else:
            os.environ["AKVERI_DATA"] = vanha


def _suljettiin(App, kehitysdata):
    a = App()
    vid = a.storage.add_vehicle({"nimi": "Marvel", "merkki": "MG", "malli": "Marvel R", "malli_id": "mg-marvel-r-70",
                                 "vin": VIN, "vuosimalli": 2022})
    tid = a.storage.add_test(vid, "pikatarkastus")              # tila "käynnissä"
    a.storage.update_test(tid, lupa="AKTESTI0001", lupa_tila="varattu", lupa_maksuton=1, lupa_beta=1,
                          lupa_peruttavissa=time.time() - 3600)  # perumisaika kulunut: maksuton perutaan silti
    maksullinen = a.storage.add_test(vid, "pikatarkastus")
    a.storage.update_test(maksullinen, lupa="AKTESTI0002", lupa_tila="varattu", lupa_peruttavissa=time.time() - 3600)
    b = App()                                                   # sovellus käynnistetään uudelleen
    t = b.storage.test(tid)
    assert t["tila"] == "keskeytynyt" and t["lupa_tila"] == "peru_odottaa"
    assert b.storage.test(maksullinen)["lupa_tila"] == "peru_odottaa", "maksullinen: peruminen tai hyvityspyyntö yhteyden palattua"
    assert (kehitysdata._kansio(b.storage) / f"{tid}.odottaa").exists(), "beta-mittaustiedosto lähtee"
    rivit = [r for r in _jono(b) if r["tila"] == "keskeytetty"]
    assert len(rivit) == 2 and all(r["syy"] == "Ohjelma suljettiin kesken mittauksen." for r in rivit)
    r = rivit[0]
    assert r["merkki"] == "MG" and r["malli_id"] == "mg-marvel-r-70" and r["auto"] == kokemukset.auto_tunniste(VIN)
    assert r["mittaustyyppi"] == "pikatarkastus" and r["aika"] and VIN not in json.dumps(r)


def test_beta_mittaustiedosto_lahtee_vaikka_lupaa_ei_voi_perua():
    from akveri import kehitysdata, krediitit
    st = SimpleNamespace(dir=tempfile.mkdtemp(prefix="akveri-kr-"))
    testit = {7: {"id": 7, "tila": "keskeytetty", "lupa": "AKX", "lupa_tila": "varattu", "lupa_beta": 1,
                  "lupa_peruttavissa": time.time() - 10}}
    st.test = lambda tid: testit.get(tid)
    st.settings = lambda: {}
    st.update_test = lambda tid, **f: testit[tid].update(f)
    k = krediitit.Krediitit.__new__(krediitit.Krediitit)
    k.storage = st
    assert k.peru_mittauksen_lupa(7, "Mittaus keskeytettiin") == "hyvitettavissa"
    assert (kehitysdata._kansio(st) / "7.odottaa").exists()


def test_jonossa_oleva_peruminen_perumisajan_jalkeen_lahettaa_hyvityspyynnon():
    from akveri import krediitit
    testit = {3: {"id": 3, "tila": "keskeytynyt", "tyyppi": "kapasiteetti", "lupa": "AKX", "lupa_tila": "peru_odottaa"}}
    tapahtumat, pyynnot = [], []
    st = SimpleNamespace(test=lambda tid: testit.get(tid), update_test=lambda tid, **f: testit[tid].update(f),
                         add_event=lambda tid, aika, teksti: tapahtumat.append(teksti))

    def peru(tunnus, syy):
        raise krediitit.PalveluVirhe("Perumisaika kului", 409)
    k = SimpleNamespace(storage=st, odottavat=lambda: [dict(testit[3])], peru=peru,
                        hyvityspyynto=lambda tunnus, syy, tiedot: pyynnot.append((tunnus, syy, tiedot)),
                        yhteenveto=lambda t: {"merkki": "MG", "malli": "Marvel R", "tyyppi": "kapasiteetti"})
    krediitit.kasittele_odottavat(k, "1.0.20")
    assert testit[3]["lupa_tila"] == "tarkistettava" and pyynnot and pyynnot[0][0] == "AKX"
    assert "Marvel R" in pyynnot[0][2] and tapahtumat


def test_auto_ei_vastannut_kyselyalustalla_ei_kirjaa_teslan_viesteja_eika_mallin_kennoja():
    """1.0.19-testaajan rivi: Ioniq 5 (192 kennoa) valittuna, auto ei vastannut. Rivillä näkyivät Teslan viestit ja
    192 kennoryhmää "autosta", koska tyhjä kyselytilasto tulkittiin Teslaksi ja kennomäärä tuli valitusta mallista."""
    from akveri import polled, profiles
    from akveri.decoder import TeslaDecoder
    model = profiles.get("hy-ioniq5-77")
    pm = polled.for_model(model)
    loop, rare = pm.requests_for(model)
    dec = TeslaDecoder()
    pm.configure(dec, model) if hasattr(pm, "configure") else dec.configure("hkmc", cells=192)
    if not dec.state.brick_count:
        dec.configure("hkmc", cells=192)
    src = SimpleNamespace(simulated=False, kyselytilasto={}, loop=loop, rare=rare, malli_id="hy-ioniq5-77",
                          info={}, port="BLE: OBDII", laitenimi="BLE: OBDII", error="")
    app = _app()
    app.source, app.decoder = src, dec
    app.storage.vehicle = lambda vid: None
    r = kokemukset.kokoa(app, "yhteys", syy="Auto ei vastannut.")
    assert r["alusta"] == "hkmc" and r["malli_id"] == "hy-ioniq5-77" and r["merkki"] == model.get("merkki")
    assert r["kennoryhmat_autosta"] == 0 and r["kennoryhmat_mallissa"] == 192
    assert r["kyselyt"] and not any(k.startswith("0x132") or k.startswith("0x292") for k in r["kyselyt"]), r["kyselyt"]
    assert all(y["vastauksia"] == 0 for y in r["kyselyt"].values())
    # Kun auto vastaa, kennot tulevat autosta
    for i in range(1, 193):
        dec.state.bricks[i] = 3.7
    assert kokemukset.kokoa(app, "yhteys")["kennoryhmat_autosta"] == 192


if __name__ == "__main__":
    for nimi, f in list(globals().items()):
        if nimi.startswith("test_") and callable(f):
            f()
    print("OK")
