"""Käännösten kattavuus: käyttäjälle näkyvät tekstit käännetään englanniksi ja ruotsiksi.

Tarkistaa lähdekoodista suoraan ne tekstit, jotka näkyvät käyttäjälle sellaisenaan:
  - käyttöliittymän ilmoitukset ja vahvistuskysymykset (toast, act, kysy, ilmoita) ja painikkeiden ja tilojen nimet
  - palvelimen virheilmoitukset, mittauksen tapahtumat, huomiot ja ilmoitukset
  - mittaustyyppien ja vaiheiden nimet, testirajoitusten syyt, valmistenumeron tiedot ja mallin tunnistuksen perusteet
  - aiemmin kääntymättä jääneet tekstit (regressio)

Ajo: python tests/test_kaannoskattavuus.py
"""
import re
import sys
from pathlib import Path

JUURI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(JUURI))
from akveri import kielet  # noqa: E402

SUOMI = re.compile(r"[äöÄÖ]|\b(ja|tai|ei|on|kun|jos|sekä|mittaus\w*|auto\w*|akun|kenno\w*|lataus\w*|tallenn\w*|valitse|"
                   r"poist\w*|lisätty|tunnist\w*|virhe\w*|rekister\w*|tulos\w*|valmis|kesken\w*|peru\w*|odota\w*|ohjelma\w*|"
                   r"tiedot|tiedosto\w*|uudelleen|varaus\w*|kunto|malli\w*|esimerk\w*|varmuuskopio\w*|loki|logo\w*)\b", re.I)


def _kaantyy(teksti):
    """Teksti kääntyy kumpaankin kieleen (vaihtuvat osat korvataan esimerkkiarvolla)."""
    esim = re.sub(r"\{[^{}]*\}", "X9", teksti)
    return [k for k in ("en", "sv") if kielet.t(esim, k) == esim]


def _tarkista(tekstit, mista):
    virheet = []
    for t in sorted(set(tekstit)):
        if not t.strip() or not SUOMI.search(re.sub(r"\{[^{}]*\}", "", t)):
            continue
        puuttuu = _kaantyy(t)
        if puuttuu:
            virheet.append(f"{mista}: {t!r} ({', '.join(puuttuu)})")
    assert not virheet, "Kääntämättömiä tekstejä:\n" + "\n".join(virheet)


def test_kayttoliittyman_ilmoitukset():
    js = (JUURI / "akveri/web/app.js").read_text(encoding="utf-8")
    lit = r'"((?:[^"\\\n]|\\.)*)"'
    tekstit = []
    for kuvio in (rf"toast\({lit}", rf"kysy\({lit}", rf"ilmoita\({lit}", rf"\),\s*{lit}\)", rf"\}}\),\s*{lit}\)",
                  rf"\bok:\s*{lit}", rf"\bperu:\s*{lit}", rf"\?\s*{lit}\s*:\s*{lit}"):
        for m in re.finditer(kuvio, js):
            for g in m.groups():
                if g and " " in g or (g and g[:1].isupper()):
                    tekstit.append(g.replace("\\n", "\n").replace('\\"', '"'))
    # Tilojen nimet ja ohjeet, jotka näytetään sellaisenaan
    for m in re.finditer(r'\[\s*"(?:good|bad|warn|info|)"\s*,\s*"([^"]+)"(?:\s*,\s*"([^"]+)")?\]', js):
        tekstit.extend(g for g in m.groups() if g)
    tekstit = [t for t in tekstit if not re.match(r"^[#/.\[]|^[a-z_-]+$|^\w+[-_]\w+$", t)]
    _tarkista(tekstit, "app.js")


def test_palvelimen_ja_mittauksen_viestit():
    tekstit = []
    for f in (JUURI / "akveri").glob("*.py"):
        src = f.read_text(encoding="utf-8")
        for kuvio in (r'ApiError\(\s*f?"([^"]+)"', r'add_event\([^,\n]+,[^,\n]+,\s*f?"([^"]+)"', r'_event\([^,\n]+,\s*f?"([^"]+)"',
                      r'raise (?:ValueError|RuntimeError|PalveluVirhe)\(\s*f?"([^"]+)"', r'notify\("[a-z]+",\s*f?"([^"]+)",\s*f?"([^"]+)"',
                      r'notes\.append\(f?"([^"]+)"\)'):
            for m in re.finditer(kuvio, src):
                for g in m.groups():
                    if g and not g.endswith((": ", ":", "(", " ")):
                        tekstit.append(g)
    _tarkista(tekstit, "python")


def test_akveri_palvelun_viestit():
    """akveri.fi-palvelun virheilmoitukset näkyvät sovelluksessa sellaisenaan, joten ne käännetään sovelluksessa."""
    tekstit = []
    for nimi in ("lib/sovellus.js", "lib/apu.js", "server.js"):
        lahde = (JUURI / "palvelin" / nimi).read_text(encoding="utf-8")
        loydot = [m.group(2) for m in re.finditer(r"(?:new Virhe|VT)\((['`])((?:(?!\1).)*)\1", lahde)]
        loydot += re.findall(r"virhe: '([^']*)'", lahde)
        for t in loydot:
            # ${ehto ? 'a' : 'b'} → kumpikin muoto, muut ${...} → {}
            m = re.search(r"\$\{[^{}]*\?\s*'([^']*)'\s*:\s*'([^']*)'\}", t)
            muodot = [t[:m.start()] + v + t[m.end():] for v in m.groups()] if m else [t]
            tekstit += [re.sub(r"\$\{(?:[^{}]|\([^()]*\))*\}", "{}", x) for x in muodot]
    assert len(tekstit) > 40
    _tarkista(tekstit, "akveri.fi-palvelu")


def test_nimet_ja_syyt():
    from akveri import hkmc, mg, vin, profiles
    from akveri.recorder import TYYPIT, VAIHEET
    from akveri.simulator import ESITTELYAUTOT
    tekstit = list(TYYPIT.values()) + [n for v in VAIHEET.values() for _, n in v]
    tekstit += list(hkmc.EI_TESTIT.values()) + list(mg.EI_TESTIT.values())
    tekstit += [a["nimi"] for a in ESITTELYAUTOT.values()]
    for nimi in dir(vin):
        d = getattr(vin, nimi)
        if isinstance(d, dict):
            for x in d.values():
                for y in (x if isinstance(x, tuple) else (x,)):
                    if isinstance(y, str):
                        tekstit.append(y)
    tekstit += [f"{x} {{}}" for x in ("valmistaja", "vuosimalli", "valmistustehdas", "voimalinja")]
    tekstit += ["{} sarjaan kytkettyä kennoryhmää", "{} kennoryhmää viittaa LFP-akkuun",
                "kennojännite täydessä akussa viittaa LFP-akkuun", "akunhallinnan alkuperäinen energia {} kWh",
                "akunhallinnan täyden akun energia {} kWh", "malli ja akun koko valitaan luettelosta", "merkkiä {} ei tueta",
                "VIN:n akkutunnus F (LFP)"]
    _tarkista(tekstit, "nimet")
    # Mallien nimet: mallitaulukon suomenkieliset lisämääreet
    _tarkista([m["nimi"] for m in profiles.models()], "mallit")


def test_aiemmin_kaantymatta_jaaneet():
    """Kuvakaappauksissa ja läpikäynnissä suomeksi jääneet tekstit."""
    _tarkista([
        "Näytä mittaus", "Rekisteröity", "Yhdistetään…",
        "Raportti on rekisteröity. Vastaanottaja voi tarkistaa sen QR-koodilla tai osoitteessa akveri.fi/v/",
        "Asetukset tallennettu", "Auto poistettu", "Mittaus poistettu", "Muokkaa autoa", "Tunnista automaattisesti",
        "Akkuun ladattu", "Alustava kapasiteetti", "Seisonta", "Loppuarvot", "Kesken olevat mittaukset",
        "Tavoite saavutettu. Pysäköi auto, niin mittaus jatkuu lepojaksolla.", "Simuloitu {}",
        "Kuormitustestiä ei voi aloittaa.", "Varaus on {} %, vaaditaan {}–{} %.", "Mittaus käynnissä",
        "Auto tarkistetaan valmistenumerosta, kun auto lähettää sen.", "Valmistaja", "Peruste:",
        "alkuperäinen kapasiteetti {} kWh", "edellinen kunto {} %", "ei aiempia mittauksia",
        "Ohjelma ei vastaa. Yritä hetken kuluttua uudelleen.", "Ohjelma ei vastannut ajoissa. Yritä uudelleen.",
        "Näkymää ei voitu näyttää.", "Yritä uudelleen", "pika-ajotesti", "Mittaus aloitettu (pika-ajotesti)",
    ], "regressio")
    # Merkkien luettelo ei saa sotkeutua genetiivimuotojen käsittelyyn
    t = kielet.t("Valmistajatunnusta XYZ ei tunneta. AKVERI tukee näiden merkkien sähköautoja: Tesla, Hyundai, Kia, "
                 "Nissan, Volkswagen-konsernin MEB-alusta ja MG.", "en")
    assert "Tesla, Hyundai, Kia, Nissan" in t and "MG." in t and "tukee" not in t, t


if __name__ == "__main__":
    for nimi, f in list(globals().items()):
        if nimi.startswith("test_") and callable(f):
            f()
            print("OK", nimi)
