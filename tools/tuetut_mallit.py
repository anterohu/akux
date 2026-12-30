"""Tuetut mallit -raportti: mallit, vuosimallit, akut, testit ja rajoitukset suoraan ohjelman tiedoista.

Raportti kootaan mallipohjista (akveri/data/profiles.json) ja alustamoduulien omista tiedoista (lukutapa, tarkkuus,
estetyt testit syineen, energialaskurit, akunhallinnan kuntoarvion luotettavuus), joten se on aina sama kuin
ohjelman todellinen tuki. Raportti ja tarkastusraportti kopioidaan palvelinpakettiin (palvelin/raportit), josta ne
näkyvät akveri.fi:n hallinnan Omissa latauksissa. Raporttia ei julkaista sivustolla.

    python tools/tuetut_mallit.py          # kirjoittaa palvelin/raportit/
    python tools/tuetut_mallit.py --tarkista   # palauttaa 1, jos raportit eivät ole ajan tasalla (testit)
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

JUURI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(JUURI))

from akveri import VERSIO, polled, profiles  # noqa: E402
from akveri.recorder import TYYPIT  # noqa: E402

KOHDE = JUURI / "palvelin" / "raportit"
JARJESTYS = ["Tesla", "Hyundai", "Kia", "Genesis", "Nissan", "Volkswagen", "Škoda", "Audi", "Cupra", "MG",
             "Peugeot", "Opel", "Citroën", "DS"]
TESTIT = ["pikatarkastus", "pika_ajo", "ajotesti", "kuormitus", "kapasiteetti", "taysi", "pikalataus", "itsepurkaus"]
KEMIA = {"NMC": "NMC", "NCA": "NCA", "LFP": "LFP", "LMO": "LMO"}


def _vuodet(m):
    v = m.get("vuodet") or []
    if not v:
        return "–"
    return f"{v[0]}–{v[-1]}" if len(v) > 1 else str(v[0])


def _kennot(m):
    n = m.get("sarjakennot")
    if isinstance(n, list):
        return " / ".join(str(x) for x in n)
    return str(n) if n else "autosta"


def _tesla_alusta(m):
    return m.get("alusta") in ("m3", "sx")


def _alusta(m):
    return "tesla" if _tesla_alusta(m) else m.get("alusta")


def _testit(pm):
    """(sallitut, estetyt {tyyppi: syy}) alustamoduulin tietojen mukaan."""
    estetyt = dict(getattr(pm, "EI_TESTIT", {}) or {}) if pm else {}
    if pm and not getattr(pm, "ITSEPURKAUS_OK", True) and "itsepurkaus" not in estetyt:
        estetyt["itsepurkaus"] = "Kennojännitteiden tarkkuus ei riitä itsepurkauksen havaitsemiseen."
    sallitut = [t for t in TESTIT if t not in estetyt]
    return sallitut, estetyt


def kokoa() -> str:
    mallit = profiles.models()
    r = []
    r.append("# AKVERI – tuetut mallit ja rajoitukset")
    r.append("")
    r.append(f"Versio {VERSIO}. Raportti on koottu suoraan ohjelman mallipohjista ja alustojen tiedoista, joten se "
             "vastaa ohjelman todellista tukea. Tämä on sisäinen raportti, jota ei julkaista sivustolla.")
    r.append("")
    r.append("**Tuki:** *varmistettu* = toiminta todennettu oikeilla autoilla. *Kokeellinen* = tuki perustuu "
             "lähteisiin ja simulointiin; mittaukset merkitään raporttiin ja tarkistussivulle kokeelliseksi, kunnes "
             "oikeita mittauksia on riittävästi. **Kennot:** *autosta* = kennomäärä luetaan autosta, koska "
             "luotettavaa lähdettä ei ole; määrä tarkistetaan myös akun jännitteestä.")
    r.append("")
    yht = {"varmistettu": 0, "kokeellinen": 0}
    for m in mallit:
        yht[profiles.tuki(m)] = yht.get(profiles.tuki(m), 0) + 1
    r.append(f"Mallipohjia yhteensä {len(mallit)}: varmistettuja {yht['varmistettu']}, kokeellisia "
             f"{yht['kokeellinen']}.")
    r.append("")
    r.append("## 1. Mallit merkeittäin")
    r.append("")
    merkit = sorted({m["merkki"] for m in mallit}, key=lambda b: (JARJESTYS.index(b) if b in JARJESTYS else 99, b))
    for b in merkit:
        r.append(f"### {b}")
        r.append("")
        r.append("| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |")
        r.append("|---|---|---|---|---|---|")
        for m in sorted((x for x in mallit if x["merkki"] == b), key=lambda x: (x["nimi"], x["vuodet"][:1])):
            akku = m.get("akku_lyhyt") or f"{m['viite_kwh']} kWh"
            r.append(f"| {m['nimi']} | {_vuodet(m)} | {akku} | {KEMIA.get(m['kemia'], m['kemia'])} | "
                     f"{_kennot(m)} | {profiles.tuki(m)} |")
        r.append("")
    r.append("## 2. Alustat: lukutapa, testit ja rajoitukset")
    r.append("")
    r.append("### Tesla (kaikki mallit)")
    r.append("")
    r.append("- **Lukutapa:** akunhallinta lähettää tietonsa väylälle itse; AKVERI vain kuuntelee. Model 3 ja Y "
             "luetaan omalla välikaapelilla (20- tai 26-pinninen liitäntä), ei jalkatilan OBD-liitännästä.")
    r.append("- **Kennojännitteiden tarkkuus:** 0,1–0,3 mV. Kaikki testit ovat mahdollisia.")
    r.append("- **Erityistä:** Model S 2012–2021 ja Model X 2015–2021 eivät ilmoita alkuperäistä kapasiteettia "
             "(syötetään käsin). LFP-akun lepojännite on tasainen: varaustilaa ei päätellä jännitteestä, ja "
             "kennoerot täyden ja tyhjän akun lähellä ovat ominaisuus, eivät vika.")
    r.append("")
    for p in polled.platforms():
        pm = polled.module(p)
        mm = [m for m in mallit if m.get("alusta") == p]
        if not mm:
            continue
        sallitut, estetyt = _testit(pm)
        r.append(f"### {pm.NIMI}")
        r.append("")
        r.append(f"- **Merkit:** {', '.join(sorted({m['merkki'] for m in mm}))}; mallipohjia {len(mm)}.")
        lukutapa = getattr(pm, "KENNOLUKUTAPA", "")
        vastaa = ("akunhallinta vastaa myös auton ollessa sammutettuna" if p == "ariya"
                  else "auto vastaa vain käynnistettynä tai latauksessa")
        r.append(f"- **Lukutapa:** kyselyt akunhallinnalle ({vastaa}). {lukutapa}".rstrip())
        r.append(f"- **Kennojännitteiden tarkkuus:** {pm.RESOLUUTIO_MV:g} mV.".replace(".", ",", 1)
                 if pm.RESOLUUTIO_MV % 1 else f"- **Kennojännitteiden tarkkuus:** {pm.RESOLUUTIO_MV:.0f} mV.")
        r.append(f"- **Mahdolliset testit:** {', '.join(TYYPIT.get(t, t) for t in sallitut)}.")
        for t, syy in estetyt.items():
            r.append(f"- **Ei tehdä – {TYYPIT.get(t, t)}:** {syy}")
        if pm.ITSEPURKAUS_OK and "itsepurkaus" not in estetyt:
            h = polled.itsepurkaus_min_h(pm)
            if h:
                r.append(f"- **Itsepurkaustesti:** seisonta vähintään {h:.0f} tuntia (1 mV:n portaat).")
        if not getattr(pm, "ELINKAARILASKURIT", True):
            r.append("- **Ei elinkaaren energialaskureita:** kapasiteettimittausta ei voi tallentaa tauolle latauksen "
                     "aikana; tauko hylkää tuloksen.")
        if getattr(pm, "SOH_JUMISSA_YLI", None):
            r.append(f"- **Akunhallinnan kuntoarvio:** yli {str(pm.SOH_JUMISSA_YLI).replace('.', ',')} %:n lukemaa "
                     "ei käytetä kuntona (arvio voi pysyä 100 %:ssa vuosia); kunto mitataan.")
        if p == "ecmp":
            r.append("- **Erityistä:** virran suunta päätellään varaustilan muutoksesta; kuntoarvio voi olla yli "
                     "100 % (raportissa enintään 100 %); kaikki kennot tulevat yhdellä pitkällä vastauksella, joten "
                     "lukulaitteen on tuettava pitkiä vastauksia.")
        if p == "byd":
            r.append("- **Erityistä:** arvot pienessä tavujärjestyksessä; jännite 1 V:n ja varaustila 0,01 %:n "
                     "tarkkuudella; kennot lohkoittain (lohkojen määrä luetaan autosta); akunhallinnan "
                     "kapasiteettiarvio (Ah) tallennetaan kehitysaineistoon, mutta sitä ei käytetä kuntona; "
                     "virran suunta varmistetaan varaustilan muutoksesta. Muiden mallien kuin Atto 3:n kyselyt "
                     "varmistetaan ensimmäisistä mittauksista. Akun koko valitaan käsin (ei tunnistusta autosta).")
        if p == "hkmc":
            r.append("- **Erityistä:** Kona-, e-Niro- ja e-Soul 64 kWh: kennot 97–98 tilakyselyssä. E-GMP:ssä ja "
                     "uudemmissa malleissa kaikki kuusi kennosivua kysytään, ja kennomäärä luetaan autosta; "
                     "viimeisen kennon jälkeen sivulla voi olla muuta tietoa, jota ei tulkita kennoksi.")
        if p == "leaf":
            r.append("- **Erityistä:** virran suunta päätellään varaustilan muutoksesta; eurooppalaisessa "
                     "valmistenumerossa ei ole vuosimerkkiä.")
        if p == "ariya":
            r.append("- **Erityistä:** herätyksen jälkeiset ensimmäiset vastaukset hylätään; akun koko erotetaan "
                     "energiasisällöstä (molemmissa 96 kennoa).")
        if p == "meb":
            r.append("- **Erityistä:** 29-bittinen väylä, yhdyskäytävä 11-bittinen; kaikki 108 kennopaikkaa "
                     "kysytään; akun koko korjataan kennomäärästä ja energiasisällöstä. Uudempien ohjelmistojen "
                     "varaustilan poikkeama pysäyttää mittauksen.")
        if p == "mg":
            r.append("- **Erityistä:** kennot lohkoittain (matalin ja korkein); murtohälytin voi laueta "
                     "lukulaitteen kanssa lukittuna.")
        r.append("")
    r.append("## 3. Kaikkia merkkejä koskevat rajoitukset ja suojaukset")
    r.append("")
    for rivi in (
        "Väärin valittu akun koko korjataan autosta (kennomäärä, akun jännite, energiasisältö, akkukemia), tai "
        "mittausta ei aloiteta ennen kuin käyttäjä on valinnut autonsa akun vaihtoehdoista.",
        "Jos auton ilmoittama varaustila ei vastaa kennojännitteitä levossa, mittausta ei tehdä (ohjelmistoversio "
        "voi ilmoittaa varaustilan eri tavalla).",
        "Kun auto ei vastaa, sitä kysytään vain kerran minuutissa (12 V:n akun säästö).",
        "Lukulaitteen tiedonsiirto tarkistetaan ennen mittausta ja sen aikana; epävakaa yhteys keskeyttää mittauksen.",
        "PDF-raportin voi muokata; luotettava tieto on akveri.fi:n tarkistussivulla.",
        "Kokeellisten mallien mittaukset merkitään kokeellisiksi raporttiin ja tarkistussivulle.",
    ):
        r.append(f"- {rivi}")
    r.append("")
    return "\n".join(r) + "\n"


def kirjoita(kohde: Path = KOHDE) -> list[Path]:
    kohde.mkdir(parents=True, exist_ok=True)
    (kohde / "TUETUT_MALLIT.md").write_text(kokoa(), encoding="utf-8")
    shutil.copyfile(JUURI / "TARKASTUSRAPORTTI.md", kohde / "TARKASTUSRAPORTTI.md")
    return [kohde / "TUETUT_MALLIT.md", kohde / "TARKASTUSRAPORTTI.md"]


def ajan_tasalla(kohde: Path = KOHDE) -> bool:
    try:
        return ((kohde / "TUETUT_MALLIT.md").read_text(encoding="utf-8") == kokoa()
                and (kohde / "TARKASTUSRAPORTTI.md").read_bytes() == (JUURI / "TARKASTUSRAPORTTI.md").read_bytes())
    except OSError:
        return False


if __name__ == "__main__":
    if "--tarkista" in sys.argv:
        sys.exit(0 if ajan_tasalla() else 1)
    for p in kirjoita():
        print(p.relative_to(JUURI))
