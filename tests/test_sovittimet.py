"""Lukulaitteet ristiin: tunnistus vastauksista, Bluetooth-nimien esivalinta ja tiedonsiirron laatuseula kaikilla
alustoilla (Tesla m3/sx, Hyundai ja Kia, Nissan Leaf, Volkswagen-konserni, MG) ja eri lukulaitteiden profiileilla.

Laatuseulan rajat on tarkistettu oikeilla OBDLink EX -mittauksilla (Tesla ja Ioniq): niissä seula ei estä eikä
keskeytä. Profiilit kuvaavat sitä, mitä halvat tai viallisetkin lukulaitteet tekevät: puskuri täyttyy, rivit
sotkeutuvat, virtaviestit harvenevat tai katkeilevat, kyselyihin vastataan vain osittain.
"""
import os
import sys
import tempfile as _tf
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

import pytest  # noqa: E402

from akveri import laatu, polled, sovittimet  # noqa: E402
from akveri.decoder import PAKOLLISET, SX_PAKOLLISET  # noqa: E402

# ---------------------------------------------------------------- tunnistus
TUNNISTUS = [
    # (vastaukset, laitenimi, st_suodatus, odotettu avain, perhe, tuki)
    ({"ATI": "ELM327 v1.4b", "STI": "STN2232 v5.10.3", "STDI": "OBDLink EX r1.0"}, "OBDLink EX 0403:6015", None,
     "obdlink-ex", "stn", "varmistettu"),
    ({"ATI": "ELM327 v1.4b", "STI": "STN2232 v5.10.3", "STDI": "?"}, None, None, "obdlink-ex", "stn", "varmistettu"),
    ({"ATI": "ELM327 v1.4b", "STI": "STN2255 v5.10.3", "STDI": "OBDLink MX+ r3.2.1"}, "OBDLink MX+ 12345", None,
     "obdlink-mxplus", "stn", "kokeellinen"),
    ({"ATI": "ELM327 v1.4b", "STI": "STN1155 v4.3.0", "STDI": "OBDLink LX r2.1"}, None, None, "obdlink-lx", "stn",
     "kokeellinen"),
    ({"ATI": "ELM327 v1.3a", "STI": "STN1130 v4.2.1", "STDI": "?"}, None, None, "obdlink-sx", "stn", "kokeellinen"),
    ({"ATI": "ELM327 v1.4b", "STI": "STN1151 v4.0.0", "STDI": "?"}, None, None, "obdlink-mx", "stn", "kokeellinen"),
    ({"ATI": "ELM327 v2.2", "STI": "STN2120 v5.6.19", "STDI": "?"}, "vLinker FS 23199", None, "vlinker-fs", "stn",
     "kokeellinen"),
    ({"ATI": "ELM327 v2.3", "AT@1": "vLinker MC+", "STI": "?"}, "vLinker MC 0042", True, "vlinker-mc", "stn",
     "kokeellinen"),
    ({"ATI": "ELM327 v2.2", "STI": "?", "STDI": "?"}, "vLinker MS 00003", True, "vlinker-ms", "stn", "kokeellinen"),
    ({"ATI": "ELS27 v3.1", "STI": "?"}, "ELS27", None, "els27", "elm", "kokeellinen"),
    ({"ATI": "ELM327 v1.5", "STI": "?", "STDI": "?"}, "OBDII", None, "elm327", "elm", "kokeellinen"),
    ({"ATI": "ELM327 v2.1", "STI": "?"}, "Konnwei KW902", None, "elm327", "elm", "kokeellinen"),
    # Väärennös: nimi lupaa OBDLinkin, vastaukset ovat ELM327-kopion
    ({"ATI": "ELM327 v1.5", "STI": "?", "STDI": "?"}, "OBDLink MX+ 99999", None, "elm327", "elm", "kokeellinen"),
    ({"ATI": "ELM327 v1.4b", "STI": "STN2120 v5.6.19", "STDI": "?"}, None, None, "stn", "stn", "kokeellinen"),
]


@pytest.mark.parametrize("vast,nimi,st,avain,perhe,tuki", TUNNISTUS)
def test_tunnistus(vast, nimi, st, avain, perhe, tuki):
    t = sovittimet.tunnista(vast, nimi, st)
    assert (t["avain"], t["perhe"], t["tuki"]) == (avain, perhe, tuki), t
    assert t["kokeellinen"] == (tuki == "kokeellinen")
    assert t["naytto"]
    if avain == "elm327":
        assert t["varoitukset"], "halvasta kopiosta varoitetaan"
    if nimi and "OBDLink" in nimi and perhe == "elm":
        assert any("väärennös" in v for v in t["varoitukset"]), t


def test_palvelin_voi_varmistaa_lukulaitteen():
    vast = {"ATI": "ELM327 v1.4b", "STI": "STN2255 v5.10.3", "STDI": "OBDLink MX+ r3.2.1"}
    assert sovittimet.tunnista(vast)["tuki"] == "kokeellinen"
    t = sovittimet.tunnista(vast, varmistetut=["obdlink-mxplus"])
    assert t["tuki"] == "varmistettu" and not t["kokeellinen"]
    # OBDLink EX on aina varmistettu, vaikka palvelimen lista olisi tyhjä
    assert sovittimet.tuki("obdlink-ex", []) == "varmistettu"


def test_bluetooth_nimet():
    sallitut = ["OBDLink MX+ 54321", "OBDLink LX 1234", "vLinker FS 23199", "vLinker MC 0042", "V-LINK", "Vgate iCar Pro",
                "OBDII", "OBD2", "OBD-II", "ELM327", "Veepeak", "Konnwei KW902", "KW902", "ELS27", "Viecar 4.0"]
    kielletyt = ["Galaxy Buds", "Tesla Model 3", "Pixel Watch", "JBL Flip 5", "Car Multimedia"]
    for n in sallitut:
        assert sovittimet.bt_sallittu(n), n
    for n in kielletyt:
        assert not sovittimet.bt_sallittu(n), n
    assert sovittimet.merkinta(sovittimet.nimesta("OBDLink EX")) == "suositus"
    assert "kokeellinen" in sovittimet.merkinta(sovittimet.nimesta("OBDII"))
    assert sovittimet.nimesta("vLinker FS 23199") == "vlinker-fs"


def test_android_lista_suodattaa_bluetooth_nimet():
    from akveri import android
    vanha = android._bridge
    android._bridge = types.SimpleNamespace(listDevices=lambda: [
        "FT231X USB UART 0403:6015", "Bluetooth: vLinker FS 23199 00:1D:A5:00:12:34",
        "Bluetooth: OBDII 11:22:33:44:55:66", "Bluetooth: Galaxy Buds 22:33:44:55:66:77"])
    try:
        lista = {p["laite"]: p for p in android.list_ports()}
    finally:
        android._bridge = vanha
    assert "Bluetooth: Galaxy Buds 22:33:44:55:66:77" not in lista
    assert lista["Bluetooth: vLinker FS 23199 00:1D:A5:00:12:34"]["merkinta"] == "kokeellinen"
    assert lista["Bluetooth: OBDII 11:22:33:44:55:66"]["nimi"] == "OBDII"


def test_android_lista_bluetooth_le():
    """Bluetooth Low Energy -lukulaitteet (Veepeak BLE/BLE+, OBDLink CX, Lelink²) näkyvät ilman paritusta. Haussa
    näkyvät muut lähellä olevat laitteet ja nimettömät laitteet jätetään pois."""
    from akveri import android
    vanha = android._bridge
    android._bridge = types.SimpleNamespace(listDevices=lambda: [
        "BLE: VEEPEAK AA:BB:CC:00:11:22", "BLE: OBDLink CX 00:04:3E:AA:BB:CC", "BLE: Lelink^2-BLE 11:22:33:44:55:01",
        "BLE: IOS-Vlink 11:22:33:44:55:02", "BLE: Galaxy Watch6 11:22:33:44:55:03", "BLE:  11:22:33:44:55:04"])
    try:
        lista = {p["laite"]: p for p in android.list_ports()}
    finally:
        android._bridge = vanha
    assert set(lista) == {"BLE: VEEPEAK AA:BB:CC:00:11:22", "BLE: OBDLink CX 00:04:3E:AA:BB:CC",
                          "BLE: Lelink^2-BLE 11:22:33:44:55:01", "BLE: IOS-Vlink 11:22:33:44:55:02"}
    assert all(p["kuvaus"] == "Bluetooth LE" for p in lista.values())
    assert sovittimet.nimesta("OBDLink CX") == "obdlink-cx"
    assert sovittimet.MALLIT["obdlink-cx"][1] == "stn"


# ---------------------------------------------------------------- laatuseula ristiin
ALUSTAT = {
    # alusta: (pakolliset, virtaviestit, virtaviestien taajuus oikealla lukulaitteella, muiden taajuus)
    "m3": (PAKOLLISET, (0x132,), 4.7, 1.5),
    "sx": (SX_PAKOLLISET, (0x102,), 4.7, 1.5),
    "hkmc": (polled.module("hkmc").PAKOLLISET, (0x220101,), 1.0, 0.5),
    "leaf": (polled.module("leaf").PAKOLLISET, (0x7B2101,), 1.0, 0.5),
    "meb": (polled.module("meb").PAKOLLISET, (0x7B1E3B, 0x7B1E3D), 0.8, 0.4),
    "mg": (polled.module("mg").PAKOLLISET, (0x4DB042, 0x4DB043), 0.8, 0.4),
    "ecmp": (polled.module("ecmp").PAKOLLISET, (0xECD815, 0xECD816), 0.8, 0.4),
    "byd": (polled.module("byd").PAKOLLISET, (0xBD0008, 0xBD0009), 0.8, 0.4),
}
KYSELYT = {"hkmc", "leaf", "meb", "mg", "ecmp", "byd"}

# profiili: virtaviestien taajuuden kerroin, aukko (s) joka 15. s, ylivuotoja / 10 s, rikkinäisiä rivejä %,
# kyselyiden onnistumisosuus
PROFIILIT = {
    "varmistettu": dict(kerroin=1.0),
    "hyva_kopio": dict(kerroin=0.8),
    "harva": dict(kerroin=0.12),
    "ylivuoto": dict(kerroin=0.9, ylivuodot=2),
    "roska": dict(kerroin=1.0, roska=0.12),
    "katkeileva": dict(kerroin=1.0, aukko=9.5),
    "puolittainen": dict(kerroin=1.0, ok=0.4),
}


class Laskurit:
    def __init__(self):
        self.laatutilasto = {"rivit": 0, "roska": 0, "ylivuodot": 0}
        self.kyselytilasto = {}


def _aja(alusta, profiili, kesto=150.0):
    """Syöttää vahtiin profiilin mukaisen virran ja palauttaa arvion joka 3. sekunti."""
    pak, hv, hv_hz, muu_hz = ALUSTAT[alusta]
    p = PROFIILIT[profiili]
    v, src = laatu.Laatuvahti(), Laskurit()
    t0, t, dt = 1000.0, 1000.0, 0.01
    seur = {c: t0 for c in pak}
    arviot = []
    seuraava_arvio = t0 + 3
    seuraava_yli = t0 + 10
    while t < t0 + kesto:
        aukossa = p.get("aukko") and ((t - t0) % 15) >= 15 - p["aukko"]
        for c in pak:
            hz = (hv_hz if c in hv else muu_hz) * p["kerroin"]
            if t >= seur[c]:
                seur[c] = t + 1.0 / max(hz, 1e-6)
                kysely = alusta in KYSELYT
                ok = not aukossa
                if kysely and p.get("ok") is not None:
                    n = sum(src.kyselytilasto.get(c, [0, 0])[:2])
                    ok = ok and (n % 10) < round(10 * p["ok"])
                if kysely:
                    ks = src.kyselytilasto.setdefault(c, [0, 0, 0, None])
                    ks[0 if ok else 1] += 1
                if ok:
                    v.syota(t, c)
                    src.laatutilasto["rivit"] += 1
                    if p.get("roska") and src.laatutilasto["rivit"] % round(1 / p["roska"]) == 0:
                        src.laatutilasto["roska"] += 1
                        src.laatutilasto["rivit"] += 1
        if p.get("ylivuodot") and t >= seuraava_yli:
            src.laatutilasto["ylivuodot"] += p["ylivuodot"]
            seuraava_yli += 10
        if t >= seuraava_arvio:
            arviot.append(v.arvioi(alusta, pak, src, t))
            seuraava_arvio += 3
        t += dt
    return v, arviot


ODOTUS = {
    # profiili: (Tesla: aloitus sallittu, keskeytys), (kyselymerkit: aloitus sallittu, keskeytys)
    "varmistettu": ((True, False), (True, False)),
    "hyva_kopio": ((True, False), (True, False)),
    "harva": ((False, True), (False, False)),       # kyselymerkillä harva voi johtua autosta: estetään, ei keskeytetä
    "ylivuoto": ((False, True), (False, True)),
    "roska": ((False, True), (False, True)),
    "katkeileva": ((False, True), (False, False)),
    "puolittainen": ((True, False), (False, False)),  # Teslalla ei kyselyitä
}


@pytest.mark.parametrize("alusta", sorted(ALUSTAT))
@pytest.mark.parametrize("profiili", sorted(PROFIILIT))
def test_laatuseula_ristiin(alusta, profiili):
    vahti, arviot = _aja(alusta, profiili)
    loppu = arviot[-12:]                     # viimeiset 36 s
    sallittu = all(a["tila"] == "ok" for a in loppu)
    estetty = all(laatu.aloitusesto(a) for a in loppu)
    (t_ok, t_kesk), (k_ok, k_kesk) = ODOTUS[profiili]
    odotettu_ok, odotettu_kesk = (k_ok, k_kesk) if alusta in KYSELYT else (t_ok, t_kesk)
    if odotettu_ok:
        assert sallittu, (alusta, profiili, [a["syy"] for a in loppu if a["tila"] != "ok"][:3])
    else:
        assert estetty, (alusta, profiili, loppu[-1])
    # Sovellus tarkistaa keskeytyksen muutaman sekunnin välein: riittää, että ehto täyttyy jossakin arviossa
    keskeytys = any(a["tila"] == "heikko" and a["sovitin"] and a["heikko_s"] >= laatu.KATKAISU_S for a in arviot)
    assert keskeytys == odotettu_kesk, (alusta, profiili, loppu[-1])
    # Ensimmäiset sekunnit: arvio ei ole vielä mahdollinen, mittausta ei voi aloittaa
    assert arviot[0]["tila"] == "odottaa" and laatu.aloitusesto(arviot[0])


@pytest.mark.parametrize("alusta", sorted(ALUSTAT))
def test_auto_nukkuu_ei_keskeyta(alusta):
    """Kun autosta ei tule mitään (auto nukkuu tai lepää), seula ei keskeytä: katkot hoitaa mittauksen oma logiikka."""
    pak = ALUSTAT[alusta][0]
    v, src = laatu.Laatuvahti(), Laskurit()
    src.laatutilasto["ylivuodot"] = 0
    for k in range(400):
        v.syota(1000 + k * 0.2, pak[k % len(pak)])
    src.laatutilasto["ylivuodot"] = 5           # ylivuotoja ennen hiljaisuutta
    for k in range(60):
        a = v.arvioi(alusta, pak, src, 1100 + k * 3)
    assert a["tila"] == "ei_dataa" and not v.keskeytettava()
    assert "Autosta ei tule tietoja" in laatu.aloitusesto(a)


def test_kartoitus_ei_ole_ylivuoto():
    """Väylän kartoituksessa kuunnellaan kaikkea, jolloin puskuri voi täyttyä: se ei ole laatuongelma."""
    pak, hv = PAKOLLISET, 0x132
    v, src = laatu.Laatuvahti(), Laskurit()
    t = 1000.0
    while t < 1030:
        v.syota(t, hv)
        for c in pak[1:]:
            v.syota(t, c)
        t += 0.2
    src.laatutilasto["ylivuodot"] = 0
    v.arvioi("m3", pak, src, 1010)
    src.laatutilasto["ylivuodot"] = 10
    assert v.arvioi("m3", pak, src, 1029, skannaus=True)["tila"] == "ok"


def test_esto_viestit():
    a = {"tila": "heikko", "syy": laatu.SYY_YLIVUOTO, "sovitin": True}
    assert "ei aloitettu" in laatu.aloitusesto(a)
    assert "OBDLink EX" in laatu.aloitusesto(a, {"perhe": "elm"})
    assert "OBDLink EX" not in laatu.aloitusesto(a, {"perhe": "stn"})
    assert "ei voi jatkaa" in laatu.aloitusesto(a, jatko=True)
    assert laatu.aloitusesto({"tila": "ok"}) is None


# ---------------------------------------------------------------- sovellus: aloitus estetään, mittaus keskeytetään
class SeulottuLahde:
    """Oikean lukulaitteen kaltainen lähde (ei simuloitu): aika ja viestit syötetään testistä."""
    simulated = False
    running = True
    scanning = False
    name = "OBDLink"
    max_gap = 5.0

    def __init__(self):
        self.t = 1000.0
        self.info = {"sovitin": "ELM327-yhteensopiva sovitin (ELM327 v1.5)", "malli": "elm327", "tuki": "kokeellinen",
                     "perhe": "elm"}
        self.laatutilasto = {"rivit": 0, "roska": 0, "ylivuodot": 0}
        self.status = "Kuunnellaan väylää"
        self.error = None

    def now(self):
        return self.t

    def stop(self):
        self.running = False


def test_heikko_lukulaite_ei_paase_mittaamaan(tmp_path, monkeypatch):
    from akveri.app import App
    app = App(tmp_path)
    vid = app.storage.add_vehicle({"nimi": "Testi", "merkki": "Tesla", "malli": "Model 3"}) \
        if hasattr(app.storage, "add_vehicle") else None
    src = SeulottuLahde()
    app.source = src
    app.decoder.state.platform = "m3"
    varattu = []
    monkeypatch.setattr(app.krediitit, "varaa", lambda *a, **k: varattu.append(a) or (_ for _ in ()).throw(
        AssertionError("krediittejä ei saa varata")))
    # Puskuri täyttyy jatkuvasti: virtaviestejä tulee harvoin
    for k in range(300):
        src.t = 1000 + k * 0.1
        if k % 10 == 0:
            app.laatu.syota(src.t, 0x132)
        for c in PAKOLLISET[1:]:
            if k % 20 == 0:
                app.laatu.syota(src.t, c)
        if k % 30 == 0:
            src.laatutilasto["ylivuodot"] += 1
            app.laatu_arvio()
    with pytest.raises(RuntimeError) as e:
        app.start_test(vehicle_id=vid or 1, tyyppi="kapasiteetti")
    assert "Mittausta ei voi aloittaa" in str(e.value) and "OBDLink EX" in str(e.value), e.value
    assert not varattu and not app.recorder.active
    # Väylätesti kertoo saman: aloitus estetty käyttöliittymässäkin
    assert app.laatu_arvio()["tila"] == "heikko"


def test_mittaus_keskeytetaan_kun_tiedonsiirto_heikkenee(tmp_path, monkeypatch):
    """Esittelytilan mittaus laatuseulalla: kun lukulaitteen puskuri alkaa täyttyä, mittaus keskeytetään, tulosta ei
    hyväksytä (uskottavuus) eikä mittarilukemaa jäädä odottamaan."""
    from akveri.app import App
    from akveri.analysis import uskottavuus
    app = App(tmp_path)
    src = app.connect("demo", soc=0.5, accel=4)
    src.laatuseula = True
    src.laatutilasto = {"rivit": 0, "roska": 0, "ylivuodot": 0}
    end = time.time() + 20
    while time.time() < end and not app.decoder.state.vin:
        time.sleep(0.1)
    from akveri.storage import Storage  # noqa: F401
    vid = app.storage.add_vehicle({"nimi": "Demo", "vin": app.decoder.state.vin, "merkki": "Tesla", "malli": "Model 3",
                                   "malli_id": "m3-lr-2019-2020-nca"})
    end = time.time() + 20
    while time.time() < end and app.laatu_arvio()["tila"] != "ok":
        time.sleep(0.2)
    assert app.laatu_arvio()["tila"] == "ok", app.laatu_arvio()
    tid = app.start_test(vehicle_id=vid, tyyppi="pikatarkastus")
    monkeypatch.setattr(laatu, "KATKAISU_S", 0.0)
    end = time.time() + 20
    while time.time() < end and app.recorder.active:
        src.laatutilasto["ylivuodot"] += 3
        app.laatuvahti()
        time.sleep(0.3)
    assert not app.recorder.active, "mittaus keskeytettiin"
    t = app.storage.test(tid)
    m = (t["tulos"].get("meta") or {}).get("merkinnat") or {}
    assert m.get("keskeytetty_sovitin", {}).get("syy", "").startswith("Sovitin ei pysy"), m.get("keskeytetty_sovitin")
    assert uskottavuus(t["tulos"]) == [laatu.KESKEYTYS_SYY]
    assert (t["tulos"]["meta"]["sovitin"] or {}).get("laatutilasto", {}).get("ylivuodot", 0) > 0
    app.disconnect()


def test_raportissa_lukulaite_kaikilla_kielilla(tmp_path):
    """Laatuseulalla tehdyn mittauksen raportissa kerrotaan lukulaite ja tiedonsiirron tarkistus kolmella kielellä.
    Vanhan mittauksen (ei laatutietoja) raportti pysyy ennallaan."""
    import subprocess
    from akveri import analysis, mittaustiedosto, report
    from akveri.storage import Storage
    esim = Path(__file__).resolve().parents[1] / "akveri" / "data" / "esimerkit"
    tiedosto = sorted(esim.glob("*.akveri"))[0]
    st = Storage(tmp_path)
    tid = mittaustiedosto.import_file(st, tiedosto.read_bytes())["id"]
    analysis.reanalyze(st, tid)
    st.save_settings({"vesileima": "ei"})

    def teksti(nimi, kieli):
        pdf = report.build(st, tid, tmp_path / nimi, kieli=kieli)
        return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout

    assert "Lukulaite" not in teksti("vanha.pdf", "fi")
    t = st.test(tid)
    tulos = t["tulos"]
    tulos["meta"]["sovitin"] = {"sovitin": "Vgate vLinker FS (STN2120 v5.6.19)", "tuki": "kokeellinen",
                                "laatu": {"tila": "ok", "mittarit": {}}}
    st.update_test(tid, tulos=tulos)
    odotus = {"fi": ("Lukulaite", "Kokeellinen lukulaite"), "en": ("OBD reader", "Experimental reader"),
              "sv": ("OBD-läsare", "Experimentell läsare")}
    for kieli, (otsikko, huomio) in odotus.items():
        x = " ".join(teksti(f"r_{kieli}.pdf", kieli).split())
        assert otsikko in x and huomio in x and "vLinker FS" in x, (kieli, x[:300])


def test_yhteystapa_kehitysaineistoon_ja_laiteosoite_poistetaan():
    """Kokemukseen ja mittaustiedostoon tallentuu yhteystapa (USB, Bluetooth, Bluetooth LE); kehitystiedostosta
    poistetaan lukulaitteen laiteosoite."""
    from akveri import mittaustiedosto, sources
    for portti, tapa in (("BLE: VEEPEAK AA:BB:CC:00:11:22", "ble"), ("Bluetooth: OBDLink MX+ 00:04:3E:11:22:33", "bluetooth"),
                         ("COM3", "usb"), ("OBDLink EX 0403:6015", "usb")):
        s = object.__new__(sources.ObdLinkSource)
        s.tunnistus, s.port, s.baud = {}, portti, 115200
        assert s._info()["yhteystapa"] == tapa, portti
    assert mittaustiedosto._puhdista({"portti": "BLE: VEEPEAK AA:BB:CC:00:11:22"}, 0, []) == {"portti": "BLE: VEEPEAK [laite]"}
