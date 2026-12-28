"""Kilometrit ja mailit, ulkomaiset käyttäjät ja ongelmailmoituksen kieli.

Tiedot lasketaan ja tallennetaan aina kilometreinä. Mailit ovat vain näyttöä: sama muunnos raportissa (kielet.py) ja
käyttöliittymässä (web/kaannos.js). Testi ajaa molemmat samoilla teksteillä.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

JUURI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(JUURI))
from akveri import kielet, mittaustiedosto, report, storage  # noqa: E402
from akveri.storage import Storage  # noqa: E402

TAPAUKSET = [
    ("235 000 km", "146 022 mi"),
    ("Mittarilukema (km)", "Mittarilukema (mi)"),
    ("noin 320 000 km:n jälkeen", "noin 199 000 mailin jälkeen"),
    ("Päättyy 45 000 km:n kohdalla (jäljellä 12 345,5 km).", "Päättyy 27 962 mailin kohdalla (jäljellä 7 671,1 mi)."),
    ("esimerkiksi 30–80 km/h, ja", "esimerkiksi 19–50 mph, ja"),
    ("Keskikulutus 160 Wh/km", "Keskikulutus 257 Wh/mi"),
    ("Akku 38,3 kWh, 91,4 %, 12 kg, 5 km²", "Akku 38,3 kWh, 91,4 %, 12 kg, 5 km²"),
    ("Ajettu 0 km", "Ajettu 0 mi"),
]


@pytest.fixture(autouse=True)
def _palauta():
    yield
    kielet.aseta_yksikko("km")
    kielet.aseta("fi")


def test_mailit_teksteissa():
    for alku, _ in TAPAUKSET:
        assert kielet.matkat(alku) == alku, "kilometrit ovat oletus eikä teksti muutu"
    kielet.aseta_yksikko("mi")
    for alku, odotettu in TAPAUKSET:
        assert kielet.matkat(alku) == odotettu
        assert kielet.matkat(odotettu) == odotettu, "muunnos ei kertaannu"
    assert kielet.t("Keskikulutus 160 Wh/km", "en") == "Average consumption 257 Wh/mi"
    assert kielet.t("Takuu on 8 vuotta tai 160 000 km, kumpi täyttyy ensin.", "sv").count("99 419 mi") == 1
    kielet.aseta_yksikko("tuntematon")
    assert kielet.yksikko() == "km"


@pytest.mark.skipif(not shutil.which("node"), reason="node puuttuu")
def test_kayttoliittyma_muuntaa_samoin():
    lahde = (JUURI / "akveri/web/kaannos.js").read_text(encoding="utf-8")
    ohjelma = """const M = new Map([["akveri-yksikko", process.argv[1]], ["akveri-kieli", process.argv[2]]]);
globalThis.localStorage = { getItem: k => M.get(k) ?? null, setItem() {} };
globalThis.window = { matchMedia: null }; globalThis.document = { documentElement: { dataset: {} } };
""" + lahde + "\nconst T = JSON.parse(process.argv[3]); console.log(JSON.stringify({ t: T.map(tr), takaisin: kilometreiksi(1000), nayta: matkaksi(1609.344) }));"
    def aja(yks, kieli):
        r = subprocess.run(["node", "-e", ohjelma, yks, kieli, json.dumps([a for a, _ in TAPAUKSET])], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)
    d = aja("mi", "fi")
    assert d["t"] == [b for _, b in TAPAUKSET]
    assert d["takaisin"] == 1609 and round(d["nayta"]) == 1000
    d = aja("km", "fi")
    assert d["t"] == [a for a, _ in TAPAUKSET] and d["takaisin"] == 1000


def test_raportti_maileina_kaikilla_merkeilla():
    """Jokaisen merkin raportti: mailit näkyvät eikä kilometrejä jää, ja tallennettu mittarilukema säilyy kilometreinä."""
    from pypdf import PdfReader  # noqa: PLC0415
    tiedostot = {}
    for f in sorted((JUURI / "akveri/data/esimerkit").glob("*.akveri")):
        tiedostot.setdefault(f.name.split("_")[0], f)
    assert len(tiedostot) >= 10
    merkit = set()
    with tempfile.TemporaryDirectory() as d:
        st = Storage(Path(d))
        for nro, f in enumerate(tiedostot.values()):
            r = mittaustiedosto.import_file(st, f.read_bytes(), merkitse=False)
            st.update_test(r["id"], demo=1, lupa=None, lupa_tila=None, lupa_testi=None)
            t = st.test(r["id"])
            merkit.add(((t.get("tulos") or {}).get("ajoneuvo") or {}).get("merkki") or (st.vehicle(t["vehicle_id"]) or {}).get("merkki"))
            kieli = ("en", "sv", "fi")[nro % 3]
            for yks in ("km", "mi"):
                kielet.aseta_yksikko(yks)
                p = report.build(st, r["id"], Path(d) / f"r-{yks}.pdf", kieli=kieli)
                teksti = " ".join(" ".join(s.extract_text() or "" for s in PdfReader(str(p)).pages).split())
                if yks == "mi":
                    assert not re.search(r"\d km\b(?!/)|\(km\)|Wh/km", teksti), (f.name, re.findall(r".{20}\d km\b.{10}", teksti)[:3])
                    if t.get("mittarilukema"):
                        assert kielet._muunna(str(int(t["mittarilukema"])), 1 / kielet.KM_MAILI) + " mi" in teksti, f.name
                else:
                    assert " mi " not in teksti
            assert st.test(r["id"])["mittarilukema"] == t["mittarilukema"]
    assert {"Tesla", "Hyundai", "Kia", "Nissan", "Volkswagen", "MG"} <= merkit, merkit


def test_asetus_ja_lomakkeet():
    from akveri.server import ASIAKKAAN_ASETUKSET  # noqa: PLC0415
    assert "matkayksikko" in ASIAKKAAN_ASETUKSET and storage.OLETUSASETUKSET["matkayksikko"] == "km"
    app = (JUURI / "akveri/web/app.js").read_text(encoding="utf-8")
    # Käsin syötetty mittarilukema muunnetaan kilometreiksi molemmissa paikoissa
    assert 'mittaristosta($("#mOdo").value)' in app and "laheta(kilometreiksi(Number(km)))" in app
    # Rekisterinumeron, yritystunnuksen ja puhelinnumeron muotoa ei rajata suomalaiseksi
    for nimi in ("rekisteri", "yritys_ytunnus", "yritys_puhelin"):
        kentta = re.search(rf'<input name="{nimi}"[^>]*>', app).group(0)
        assert "pattern=" not in kentta
    assert "Y-tunnus tai muu yritystunnus" in app
    # Kieltä, jota ohjelmassa ei ole, käyttävä laite saa ensimmäiseksi englannin
    assert re.search(r'startsWith\("sv"\) \? "sv" : "en"', app)
    # Tuhaterotin englanniksi: pilkku muuttuisi desimaalipisteeksi (235,000 → 235.000)
    assert 'KIELI === "en" ? t.replace(/,/g' in app


def test_ongelmailmoitus_kertoo_kielen_ja_otg_teksti():
    srv = (JUURI / "akveri/server.py").read_text(encoding="utf-8")
    assert '"kieli": kielet.nykyinen()' in srv
    for f in ("akveri/web/app.js", "akveri/docs.py", "android/app/src/main/java/fi/akveri/app/UsbBridge.kt"):
        assert "USB-C-sovittimella" not in (JUURI / f).read_text(encoding="utf-8"), f
