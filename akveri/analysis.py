"""Mittausten analyysi. Kaikki laskentakaavat on kuvattu raportin menetelmäsivulla."""
from __future__ import annotations

import math
import statistics
import time

from . import VERSIO, profiles
from . import vin as vinmod

TARKKUUSRAJA_PCT = 3.0   # päätuloksen suurin sallittu epävarmuus (kunto, %-yksikköä)
# Akun kunnon luokat alalla vakiintuneen luokituksen mukaan: vähintään 90 % erinomainen (vihreä), 80–90 % hyvä,
# alle 80 % heikentynyt (punainen merkintä). Alle 70 % alittaa Teslan akkutakuun rajan.
SOH_LUOKAT = [(90, "Erinomainen"), (80, "Hyvä"), (70, "Heikentynyt"), (0, "Takuurajan alittava")]



def _polled_lohko(alusta) -> bool:
    from . import polled  # noqa: PLC0415
    return polled.lohkoittain(alusta)

def soh_class(pct):
    for lim, name in SOH_LUOKAT:
        if pct >= lim:
            return name
    return SOH_LUOKAT[-1][1]


# Kennoryhmien jännite-eron luokat (mV, levossa). Lähteet: julkaistu noin 10 000 käytetyn
# sähköauton akkutestin aineisto (tyypillinen ero noin 8 mV, yli 50 mV vaatii selvittelyä, yli 100 mV
# viittaa vikaan) sekä akkujärjestelmien täyden latauksen ohjearvot (enintään 30 mV hyväksyttävä,
# vähintään 50 mV vaatii tasauslatauksen).
ERO_RAJAT_NORMAALI = (15, 30, 50)        # erinomainen, hyvä, tyydyttävä
# Jännitekäyrän jyrkällä alueella (alle 20 %:n varaus, LFP-akulla myös vähintään 95 %) kennoryhmien ero
# on luonnostaan suurempi. Siellä käytetään selvittely- ja vikarajoja (50 ja 100 mV), eikä luokkaa
# erinomainen anneta.
ERO_RAJAT_JYRKKA = (None, 50, 100)


LFP_LAHES_TAYSI = 90.0     # tästä ylöspäin LFP-akun keskivarauksen selitettä ei näytetä


def ero_alue(soc=None, chem=None) -> str:
    """Jännitekäyrän alue akkukemian ja varaustilan mukaan.

    NCA- ja NMC-kennojen jännitekäyrä on keskivarauksella ja täydessä akussa loiva; alle 20 %:n
    varauksessa se jyrkkenee. LFP-kennojen käyrä on keskivarauksella lähes tasainen, mutta nousee täyden
    varauksen lähellä ja laskee tyhjän lähellä hyvin jyrkästi. Siksi LFP-akun kennoryhmien jännite-ero on
    täyteen ladattuna ja tyhjän lähellä luonnostaan suurempi kuin keskivarauksella. Se on akkukemian
    ominaisuus eikä vika."""
    if chem == "LFP" and soc is not None:
        if soc >= 95:
            return "lfp_taysi"
        if soc <= 20:
            return "lfp_matala"
        return "lfp_tasainen"
    if soc is not None and soc < 20:
        return "matala"
    return "normaali"


def ero_rajat(soc=None, chem=None) -> tuple:
    alue = ero_alue(soc, chem)
    return ERO_RAJAT_JYRKKA if alue in ("lfp_taysi", "lfp_matala", "matala") else ERO_RAJAT_NORMAALI


def delta_class(mv, soc=None, chem=None):
    alue = ero_alue(soc, chem)
    erin, hyva, tyyd = ero_rajat(soc, chem)
    if erin is not None and mv <= erin and alue != "lfp_tasainen":
        return "Erinomainen"
    if mv <= hyva:
        return "Hyvä"
    if mv <= tyyd:
        return "Tyydyttävä"
    return "Poikkeava"


ALUE_SELITE = {
    "lfp_taysi": "LFP-akun kennoryhmien jännitteet eroavat täyteen ladattuna luonnostaan enemmän kuin "
                 "keskivarauksella, koska jännite nousee varauksen loppupäässä jyrkästi. Se on akkukemian "
                 "ominaisuus eikä vika. Arviossa on siksi käytetty jyrkän alueen raja-arvoja: alle 50 mV hyvä, "
                 "alle 100 mV tyydyttävä.",
    "lfp_matala": "LFP-akun kennoryhmien jännitteet eroavat tyhjän lähellä luonnostaan selvästi enemmän kuin "
                  "keskivarauksella, koska jännite laskee varauksen alapäässä jyrkästi. Se on akkukemian ominaisuus "
                  "eikä vika. Arviossa on siksi käytetty jyrkän alueen raja-arvoja: alle 50 mV hyvä, alle 100 mV "
                  "tyydyttävä.",
    "matala": "Alle 20 %:n varauksessa kennojännite muuttuu jyrkästi, joten kennoryhmien ero on luonnostaan "
              "suurempi. Arviossa on käytetty jyrkän alueen raja-arvoja: alle 50 mV hyvä, alle 100 mV tyydyttävä.",
    "lfp_tasainen": "LFP-akun jännite pysyy keskivarauksella lähes muuttumattomana, joten kennoryhmien jännitteet "
                    "ovat lähellä toisiaan, vaikka niiden varaustiloissa olisi eroa. Pieni jännite-ero ei siksi yksin "
                    "todista kennojen tasapainoa. Luotettavin arvio saadaan täyden latauksen ja levon jälkeen.",
}


def spread_by_soc(samples: list[dict], chem: str | None) -> dict | None:
    """Kennoryhmien suurimman ja pienimmän jännitteen ero varaustilan mukaan, erikseen latauksessa ja purussa.

    Arvot ovat kahden prosenttiyksikön varausvälien mediaaneja, joten hetkelliset kiihdytykset eivät vääristä
    kuvaa. Tulos näyttää, miten ero muuttuu jännitekäyrän jyrkillä alueilla (tyhjän ja LFP-akulla myös täyden
    lähellä). Luokitus tehdään edelleen levossa mitatuista arvoista."""
    bins: dict = {"lataus": {}, "purku": {}}
    for x in samples:
        if not (x.get("c_min") and x.get("c_max") and x.get("soc_avg") is not None and x.get("i") is not None):
            continue
        if abs(x["i"]) < 3:
            continue
        # Kiihdytykset kasvattavat eroa kennoryhmien resistanssien vuoksi: ajosta otetaan vain tasainen
        # ajo (enintään 80 A, noin 25–30 kW), jotta ajotyyli ei vaikuta kuvaan
        if x["i"] > 80:
            continue
        suunta = "lataus" if x["i"] < 0 else "purku"
        bins[suunta].setdefault(int(x["soc_avg"] // 2), []).append((x["c_max"] - x["c_min"]) * 1000)
    out = {}
    for suunta, b in bins.items():
        pts = sorted((k * 2 + 1.0, statistics.median(v)) for k, v in b.items() if len(v) >= 3)
        if len(pts) >= 10:
            out[suunta] = pts
    if not out:
        return None
    jyrkka = [(0, 20)] + ([(95, 100)] if chem == "LFP" else [])
    alueet = []
    for nimi, lo, hi in (("Alle 20 %", 0, 20), *((("20–95 %", 20, 95), ("Vähintään 95 %", 95, 101)) if chem == "LFP"
                                                  else (("Vähintään 20 %", 20, 101),))):
        vals = [mv for pts in out.values() for s_, mv in pts if lo <= s_ < hi]
        if vals:
            alueet.append({"alue": nimi, "pienin_mv": min(vals), "ka_mv": statistics.fmean(vals), "suurin_mv": max(vals),
                           "jyrkka": any(lo == a for a, _ in jyrkka)})
    return {"sarjat": out, "jyrkat": jyrkka, "alueet": alueet}


def classify_cells(cs: dict | None, chem: str | None, res_mv: float | None = None) -> None:
    """Luokittelee kennoryhmien jännite-eron ja poikkeavat ryhmät akkukemian ja varaustilan mukaan.

    res_mv on akunhallinnan ilmoittaman kennojännitteen tarkkuus. Karkealla tarkkuudella (Hyundai, Kia:
    20 mV) yhden portaan ero voi syntyä pyöristyksestä, joten luokitus tehdään yhden portaan verran pienemmästä
    erosta, eikä yhden portaan poikkeamaa merkitä poikkeavaksi."""
    if not cs:
        return
    alue = ero_alue(cs.get("soc"), chem)
    rajat = ero_rajat(cs.get("soc"), chem)
    cs["luokka"] = delta_class(max(0.0, cs["ero_mv"] - (res_mv or 0.0)), cs.get("soc"), chem)
    cs["alue"] = alue
    cs["rajat_mv"] = list(rajat)
    if res_mv:
        cs["resoluutio_mv"] = res_mv
    # Poikkeavaksi merkitään ryhmä, joka eroaa mediaanista yli puolet hyvän rajasta (15 tai 25 mV)
    # tai yli nelinkertaisen tavanomaisen hajonnan verran.
    cs["poikkeama_raja_mv"] = max(rajat[1] / 2, 1.5 * (res_mv or 0.0))
    cs["selite"] = ALUE_SELITE.get(alue)
    # LFP: keskivarauksen selite (pieni ero ei yksin todista tasapainoa) ei koske lähes täyttä akkua, jossa
    # jännitekäyrä alkaa jo nousta ja ero näkyy. Silloin selitettä ei näytetä.
    if alue == "lfp_tasainen" and cs.get("soc") is not None and cs["soc"] >= LFP_LAHES_TAYSI:
        cs["selite"] = None
    vals = [(k + 1, v) for k, v in enumerate(cs.get("jannitteet") or []) if v]
    if len(vals) >= 2:
        vs = [v for _, v in vals]
        med = statistics.median(vs)
        mad = statistics.median([abs(v - med) for v in vs]) * 1.4826
        limit = max(cs["poikkeama_raja_mv"] / 1000, 4 * mad)
        cs["poikkeavat"] = [{"nro": n, "v": v, "poikkeama_mv": (v - med) * 1000}
                            for n, v in vals if abs(v - med) > limit]


def expected_loss_pct(km: float | None, model_code: str | None = None) -> float | None:
    """Suuntaa antava keskimääräinen kapasiteetin alenema ajomäärän mukaan.

    Käyrä on sovitettu Teslan vaikuttavuusraportin (Impact Report 2023)
    keskiarvoon: Model 3/Y noin 15 % noin 320 000 km:n jälkeen, ja alenema on
    nopeinta ensimmäisten kymmenien tuhansien kilometrien aikana."""
    if km is None or km < 0:
        return None
    loss = 5.0 * (1 - math.exp(-km / 30000)) + 10.0 * km / 320000
    if model_code and model_code in "SX":
        loss *= 12.0 / 15.0       # Model S / X: noin 12 % 320 000 km:n jälkeen
    return loss


def fmt(x, d=1):
    if x is None:
        return "–"
    x = round(float(x), d)
    if x == 0:
        x = 0.0
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace("-", "−")


# ----------------------------------------------------------------------
def cell_stats(volts: list, soc: float | None = None, current: float | None = None) -> dict | None:
    vals = [(k + 1, v) for k, v in enumerate(volts or []) if v]
    if len(vals) < 2:
        return None
    # Jännite-ero arvioidaan vain, kun lähes kaikkien kennoryhmien jännitteet on luettu. Muutaman ryhmän perusteella
    # ero näyttäisi pienemmältä kuin se on (esimerkiksi väärä malli valittuna tai akunhallinta ei vastannut kaikkiin
    # kennokyselyihin).
    if len(vals) < max(2, 0.9 * len(volts)):
        return None
    vs = [v for _, v in vals]
    med = statistics.median(vs)
    mad = statistics.median([abs(v - med) for v in vs]) * 1.4826
    limit = max(0.015, 4 * mad)
    out_list = [{"nro": n, "v": v, "poikkeama_mv": (v - med) * 1000}
                for n, v in vals if abs(v - med) > limit]
    vmin = min(vals, key=lambda x: x[1])
    vmax = max(vals, key=lambda x: x[1])
    delta = (vmax[1] - vmin[1]) * 1000
    at_rest = current is None or abs(current) < 3.0
    return {
        "lkm": len(vals),
        "yht": len(volts),
        "ka_v": statistics.fmean(vs),
        "mediaani_v": med,
        "min_v": vmin[1], "min_nro": vmin[0],
        "max_v": vmax[1], "max_nro": vmax[0],
        "ero_mv": delta,
        "keskihajonta_mv": statistics.pstdev(vs) * 1000,
        "poikkeavat": out_list,
        "jannitteet": [v for v in volts],
        "levossa": at_rest,
        "virta_a": current,
        "soc": soc,
        "luokka": delta_class(delta, soc),
    }


LEPO_ARVIO_MIN = 1.0      # tätä lyhyemmän levon jälkeen luettuja kennojännitteitä ei verrata (min)
MATALA_SOC_RAJA = 40.0    # "matalan varauksen" kennovertailu vain tätä pienemmällä varauksella (%)


def _snap(snaps, *names):
    for name in names:
        for s in reversed(snaps):
            if s["nimi"] == name:
                return s
    return None


def _ilman_vuosia(nimi: str) -> str:
    """Mallipohjan nimi ilman loppuun merkittyä vuosiväliä."""
    import re
    return re.sub(r"\s*\([^)]*\)\s*$", "", nimi)


# Akunhallinnan ilmoittaman alkuperäisen energian tarkistus. Arvoa käytetään vain, jos se läpäisee kaikki
# tarkistukset; muuten käytetään mallin ilmoitettua kapasiteettia ja syy kerrotaan raportissa.
#  - Teslan akunhallinnan arvo poikkeaa mallitaulukon arvosta tyypillisesti 1–4 %. Yli 8 %:n poikkeama
#    tarkoittaa, että arvo ei kuulu tähän akkuun.
#  - Energia kennoryhmää kohden on oltava mahdollinen: nykyisissä sähköautoissa 0,2–1,4 kWh.
#  - Arvon on oltava ilmoitettu vähintään puolessa mittauksen tilannekuvista, eikä se saa vaihdella
#    (sama arvo vähintään 90 %:ssa niistä tilannekuvista, joissa arvo on).
#  - Mitattu kapasiteetti ei voi olla selvästi suurempi kuin akku uutena (_tarkista_viite_mittauksella).
BOL_MAX_POIKKEAMA = 0.08
BOL_KWH_RYHMA = (0.2, 1.4)


def bol_tarkistus(bol: float | None, model: dict | None, nfp: float | None = None,
                  ryhmat: int | None = None) -> str | None:
    """Palauttaa syyn, jos akunhallinnan alkuperäinen energia ei kelpaa; None, jos kelpaa."""
    if not bol or not (15 <= bol <= 250):
        return "arvo on mahdoton"
    if nfp and bol < nfp * 0.97:
        return f"akunhallinnan mukaan akussa on nyt enemmän energiaa ({fmt(nfp)} kWh) kuin uutena"
    if ryhmat and not (BOL_KWH_RYHMA[0] <= bol / ryhmat <= BOL_KWH_RYHMA[1]):
        return f"arvo ei ole mahdollinen {ryhmat} kennoryhmän akulle"
    if model and model.get("viite_kwh") and not model.get("likiarvo"):
        if nfp and nfp > model["viite_kwh"] * 1.05:
            return None                    # akku on suurempi kuin valittu malli: malli on väärä, ei akunhallinta
        if abs(bol / model["viite_kwh"] - 1) > BOL_MAX_POIKKEAMA:
            return f"arvo ei sovi tämän mallin akkuun ({_ilman_vuosia(model.get('nimi') or '')})"
    return None


def bol_sopii(bol: float | None, model: dict | None, nfp: float | None = None, ryhmat: int | None = None) -> bool:
    return bol_tarkistus(bol, model, nfp, ryhmat) is None


def _bol_huomio(bol, syy, ref_kwh, ref_src) -> str:
    alku = (f"Akunhallinnan ilmoittamaa alkuperäistä energiaa ({fmt(bol)} kWh) ei käytetä, koska {syy}."
            if bol else f"Akunhallinnan ilmoittamaa alkuperäistä energiaa ei käytetä, koska {syy}.")
    if ref_kwh:
        lahde = {"Mallitaulukko": "mallin ilmoitetusta kapasiteetista",
                 "Mallitaulukko (likiarvo)": "mallin ilmoitetusta kapasiteetista",
                 "Käyttäjän ilmoittama": "käyttäjän ilmoittamasta alkuperäisestä kapasiteetista"}.get(
            ref_src, "auton aiemmasta mittauksesta")
        return f"{alku} Akun kunto on laskettu {lahde} ({fmt(ref_kwh)} kWh)."
    return alku + " Akun kuntoprosenttia ei voitu laskea."


def bol_mittauksesta(snaps: list) -> tuple[float | None, str | None]:
    """Mittauksen aikana ilmoitettu alkuperäinen energia: yleisin arvo, jos se pysyy samana."""
    vals = [round(s["data"]["bol_kwh"], 1) for s in snaps if s["data"].get("bol_kwh")]
    if not vals:
        return None, None
    if len(vals) < 0.5 * len(snaps):
        # Kenttä on useimmissa viesteissä tyhjä tai mahdoton: auton ohjelmistoversio ei käytä sitä luotettavasti
        return None, (f"akunhallinta ilmoitti arvon vain {round(100 * len(vals) / len(snaps))} %:ssa "
                      "mittauksen tilannekuvista")
    from collections import Counter
    val = Counter(vals).most_common(1)[0][0]
    near = sum(1 for v in vals if abs(v - val) <= 0.3)
    if near < 0.9 * len(vals):
        return None, f"arvo vaihteli mittauksen aikana ({fmt(min(vals))}–{fmt(max(vals))} kWh)"
    return val, None


def reference_capacity(vehicle: dict, bms_bol: float | None, model: dict | None,
                       nfp: float | None = None, ryhmat: int | None = None) -> tuple[float | None, str]:
    learned = (vehicle or {}).get("opitut", {})
    if bol_sopii(bms_bol, model, nfp, ryhmat):
        return bms_bol, "Auton akunhallinta"
    if learned.get("bol_kwh") and bol_sopii(learned["bol_kwh"], model, nfp, ryhmat):
        return learned["bol_kwh"], "Auton akunhallinta (aiempi mittaus)"
    if learned.get("viite_kayttaja"):
        return float(learned["viite_kayttaja"]), "Käyttäjän ilmoittama"
    if model:
        return model["viite_kwh"], "Mallitaulukko (likiarvo)"
    return None, "Ei tiedossa"


MERKKI_GEN = {"Tesla": "Teslan", "Hyundai": "Hyundain", "Kia": "Kian", "Nissan": "Nissanin",
              "Volkswagen": "Volkswagenin", "Škoda": "Škodan", "Audi": "Audin", "Cupra": "Cupran",
              "MG": "MG:n", "Genesis": "Genesiksen", "Peugeot": "Peugeot'n", "Opel": "Opelin",
              "Citroën": "Citroënin", "DS": "DS:n", "BYD": "BYD:n"}


def _resolution(platform):
    """Kennojännitteen tarkkuus akunhallinnan tiedoissa (mV), jos se on karkeampi kuin Teslan."""
    from . import polled
    pm = polled.module(platform)
    return getattr(pm, "RESOLUUTIO_MV", None) if pm else None


def _brand_texts(obj, gen: str):
    """Korvaa Teslan nimen tulosten teksteissä auton merkillä (genetiivi)."""
    if isinstance(obj, str):
        return obj.replace("Teslan ", f"{gen} ")
    if isinstance(obj, list):
        return [_brand_texts(x, gen) for x in obj]
    if isinstance(obj, dict):
        return {k: (v if k == "meta" else _brand_texts(v, gen)) for k, v in obj.items()}
    return obj


def _platform_notes(model, platform, ref_src, last) -> list[str]:
    out = []
    from . import polled
    pm = polled.module(platform)
    if pm:
        gen = MERKKI_GEN.get((model or {}).get("merkki"), "Auton")
        # Huomautus kuntoarvion lähteestä näytetään vain, kun akunhallinta ilmoitti kunnon tai energiasisällön.
        if getattr(pm, "SOH_HUOM", None) and (last or {}).get("nfp_kwh") \
                and not _soh_jumissa_alusta(platform, (last or {}).get("bms_soh_pct")):
            out.append(pm.SOH_HUOM.format(gen=gen))
        if getattr(pm, "KENNO_HUOM", None):
            out.append(pm.KENNO_HUOM.format(gen=gen))
        if pm.RESOLUUTIO_MV and pm.RESOLUUTIO_MV > 1:
            out.append(f"Akunhallinta ilmoittaa kennojännitteet {pm.RESOLUUTIO_MV:.0f} mV:n tarkkuudella, joten "
                       "kennojen jännite-ero on arvioitu tämä tarkkuus huomioiden.")
    if ref_src.startswith("Mallitaulukko") and (platform == "sx" or (model or {}).get("likiarvo")):
        out.append("Tämän mallin akunhallinta ei ilmoita akun alkuperäistä energiaa. Kunto on laskettu mallitaulukon "
                   "likiarvosta. Tarkempi tulos saadaan, kun auton tietoihin syötetään akun alkuperäinen kapasiteetti.")
    return out


# Järkevyystarkistus ennen raportin rekisteröintiä. Jos mitatut arvot ovat mahdottomia (esimerkiksi väärin valittu
# automalli tai autosta luettu arvo on tulkittu väärin), raporttia ei tehdä ja krediitit palautetaan.
USKOTTAVA_KUNTO_PCT = (40.0, 110.0)
USKOTTAVA_KAPASITEETTI_YLI = 1.10          # mitattu kapasiteetti enintään 10 % yli akun koon uutena
USKOTTAVA_KENNO_V = (2.0, 4.5)
USKOTTAVA_ERO_MV = 1000.0


# Mallin tuki on kokeellinen, kun mallilla ei vielä ole tehty riittävästi mittauksia oikeilla autoilla (profiles.tuki)
KOKEELLINEN_HUOMIO = ("Tämän automallin tuki on kokeellinen: malli on toteutettu julkaistujen tietojen ja simulointien "
                      "perusteella, mutta mallilla ei ole vielä tehty riittävästi mittauksia oikeilla autoilla. Tulos on "
                      "laskettu samalla menetelmällä kuin muillakin malleilla, mutta poikkeamat ovat mahdollisia.")


def uskottavuus(r: dict | None) -> list[str]:
    """Palauttaa syyt, joiden vuoksi mittauksen tulos ei ole uskottava. Tyhjä lista, kun tulos on uskottava."""
    if not r:
        return []
    if ((r.get("meta") or {}).get("merkinnat") or {}).get("keskeytetty_sovitin"):
        # Lukulaitteen tiedonsiirto heikkeni mittauksen aikana: tulosta ei käytetä, ja krediitit palautetaan.
        from .laatu import KESKEYTYS_SYY  # noqa: PLC0415
        return [KESKEYTYS_SYY]
    if ((r.get("meta") or {}).get("merkinnat") or {}).get("keskeytetty_varaustila"):
        # Auton varaustila ei vastannut kennojännitteitä: tulosta ei käytetä, ja krediitit palautetaan.
        from .varaustila import SYY  # noqa: PLC0415
        return [SYY]
    if r.get("virhe") and not r.get("yhteenveto"):
        # Laskenta epäonnistui: tyhjää raporttia ei rekisteröidä, ja krediitit palautetaan.
        return ["Mittauksen tulosta ei voitu laskea. Lähetä mittauksesta ongelmailmoitus, jotta vika voidaan korjata."]
    syyt = []
    y = r.get("yhteenveto") or {}
    kunto, kwh = y.get("kunto_pct"), y.get("kapasiteetti_kwh")
    uutena = (r.get("viite") or {}).get("kwh")
    if kunto is not None and not (USKOTTAVA_KUNTO_PCT[0] <= kunto <= USKOTTAVA_KUNTO_PCT[1]):
        syyt.append(f"Akun kunnoksi saatiin {fmt(kunto)} %, mikä ei ole mahdollinen.")
    if kwh and uutena and kwh > uutena * USKOTTAVA_KAPASITEETTI_YLI:
        syyt.append(f"Mitattu kapasiteetti {fmt(kwh)} kWh on selvästi suurempi kuin akku uutena ({fmt(uutena)} kWh). "
                    "Tarkista, että auton malli ja akun koko on valittu oikein.")
    if r.get("tyyppi") in ("pikatarkastus", "pika_ajo") and kunto is None:
        # Pikatarkastus ja pika-ajotesti nojaavat akunhallinnan kuntoarvioon. Ilman sitä tulos ei vastaa sitä,
        # mistä maksettiin: tulosta ei rekisteröidä, ja krediitit palautetaan.
        syyt.append("Akun kuntoa ei saatu tällä mittauksella. "
                    "Akun kunto saadaan ajotestillä tai kapasiteettimittauksella.")
    if r.get("tyyppi") == "itsepurkaus" and (r.get("itsepurkaus") or {}).get("ladattu"):
        syyt.append("Autoa ladattiin seisonnan aikana, joten itsepurkautumista ei voitu arvioida. Tee testi uudelleen.")
    if r.get("tyyppi") == "pika_ajo" and not (r.get("purku") or {}).get("valmis"):
        # Pika-ajotesti vahvistaa akunhallinnan arvion ajossa: ilman laskettua ajoa vahvistusta ei saatu
        syyt.append("Ajo jäi liian lyhyeksi, joten akunhallinnan arviota ei voitu vahvistaa. Tee mittaus uudelleen.")
    if r.get("tyyppi") in ("ajotesti", "kapasiteetti", "taysi") and not (r.get("paatulos") or {}).get("valmis"):
        # Kapasiteetin mittaavan testin tulos ei täyttänyt tarkkuusvaatimusta tai jäi saamatta: raportti ei vastaa sitä,
        # mistä maksettiin, joten tulosta ei rekisteröidä ja krediitit palautetaan.
        syyt.append("Mittaus ei täyttänyt raportin tarkkuusvaatimusta, joten akun mitattua kuntoa ei saatu. "
                    "Tee mittaus uudelleen.")
    k = r.get("kennot") or {}
    if k.get("lkm"):
        lo, hi = k.get("min_v"), k.get("max_v")
        if (lo is not None and lo < USKOTTAVA_KENNO_V[0]) or (hi is not None and hi > USKOTTAVA_KENNO_V[1]):
            syyt.append("Kennoryhmien jännitteet ovat mahdollisen alueen ulkopuolella.")
        elif (k.get("ero_mv") or 0) > USKOTTAVA_ERO_MV:
            syyt.append("Kennoryhmien jännite-ero on mahdottoman suuri.")
    return syyt


def parse_date(txt):
    """Hyväksyy muodot 2020-05-14, 14.5.2020, 14/05/2020, 14-05-2020 ja 5/2020. Palauttaa (vuosi, kuukausi, päivä).
    Mahdoton päivämäärä (kuukausi tai päivä yli rajan) hylätään."""
    import re
    if not txt:
        return None
    txt = str(txt).strip()
    # Päivä ensin myös kauttaviivoilla ja väliviivoilla (15/03/2021, 15-03-2021), kuten Euroopassa kirjoitetaan.
    # Sovellus antaa päivämäärävalitsimesta muodon 2021-03-15.
    for pat, order in ((r"(\d{4})-(\d{1,2})-(\d{1,2})$", "ymd"), (r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})$", "dmy"),
                       (r"(\d{1,2})[./](\d{4})$", "my")):
        m = re.match(pat, txt)
        if m:
            g = [int(x) for x in m.groups()]
            y, mth, day = (g[0], g[1], g[2]) if order == "ymd" else (g[2], g[1], g[0]) if order == "dmy" else (g[1], g[0], 1)
            if not (1 <= mth <= 12 and 1 <= day <= 31):
                return None
            return y, mth, day
    return None


def warranty_status(vehicle, model, km, at_ts) -> dict:
    w = profiles.warranty(model)
    out = {"vuotta": w["vuotta"], "km": w["km"], "sailyvyys_pct": w["sailyvyys_pct"], "voimassa": None}
    d = parse_date((vehicle or {}).get("kayttoonotto"))
    if d:
        y, mth, day = d
        out["kayttoonotto"] = f"{day}.{mth}.{y}"
        out["paattyy"] = f"{day}.{mth}.{y + w['vuotta']}"
        end_ts = time.mktime((y + w["vuotta"], mth, day, 0, 0, 0, 0, 0, -1))
        at = at_ts or time.time()
        out["aika_jaljella_v"] = max(0.0, (end_ts - at) / (365.25 * 86400))
        time_ok = at < end_ts
    else:
        time_ok = None
    if km is not None:
        out["km_jaljella"] = max(0.0, w["km"] - km)
        km_ok = km < w["km"]
    else:
        km_ok = None
    if time_ok is False or km_ok is False:
        out["voimassa"] = False
    elif time_ok and km_ok:
        out["voimassa"] = True
    return out


# ----------------------------------------------------------------------
def analyze_test(storage, tid: int, meta: dict) -> dict:
    test = storage.test(tid)
    vehicle = storage.vehicle(test["vehicle_id"])
    snaps = storage.snapshots(tid)
    samples = storage.samples(tid)
    last = snaps[-1]["data"] if snaps else {}

    # -- ajoneuvon tunnistus --------------------------------------------
    vin_txt = (vehicle or {}).get("vin") or last.get("vin")
    vin_info = vinmod.decode(vin_txt) if vin_txt else None
    bol, bol_syy = bol_mittauksesta(snaps)
    bol_ilmoitettu = bol
    brick_count = last.get("brick_count")
    model = profiles.get((vehicle or {}).get("malli_id"))
    reasons = ["valittu käsin"] if model else []
    if not model and last.get("malli_id"):
        model = profiles.get(last["malli_id"])
        reasons = ["valittu yhdistettäessä"] if model else []
    platform = last.get("platform")
    nfp_now = last.get("nfp_kwh")
    if model and platform and model.get("alusta", "m3") != platform:
        model = None          # väylä kertoo toisesta alustasta kuin valittu pohja
    if model and model.get("likiarvo") and nfp_now and nfp_now > model["viite_kwh"] * 1.02:
        model = None          # akku on suurempi kuin valittu pohja
    if not model:
        model, reasons = profiles.identify(vin_info, bol_kwh=bol, brick_count=brick_count,
                                           cell_v_max=last.get("cell_v_max"), soc=last.get("soc_avg"),
                                           platform=platform, nfp_kwh=nfp_now)
        if model and bol and not bol_sopii(bol, model, nfp_now, brick_count):
            # Akunhallinnan alkuperäinen energia ei sovi tunnistettuun malliin: tunnistetaan ilman sitä
            model, reasons = profiles.identify(vin_info, bol_kwh=None, brick_count=brick_count,
                                               cell_v_max=last.get("cell_v_max"), soc=last.get("soc_avg"),
                                               platform=platform, nfp_kwh=nfp_now)
    chem_key = (model or {}).get("kemia", "NCA")
    ref_kwh, ref_src = reference_capacity(vehicle, bol, model, nfp_now, brick_count)
    bol_hylatty = None
    if bol and ref_src != "Auton akunhallinta":
        bol_syy = bol_tarkistus(bol, model, nfp_now, brick_count)
    if bol_syy and ref_src != "Auton akunhallinta":
        bol_hylatty = bol_ilmoitettu
    # Autosta luettu lukema hylätään, jos se ei sovi elinkaaren purkuenergiaan (rikkinäinen viesti).
    from .decoder import mittarilukema_uskottava  # noqa: PLC0415
    auto_odo = last.get("odometer_km") if mittarilukema_uskottava(last.get("odometer_km"), last.get("total_discharge_kwh")) else None
    odo = test.get("mittarilukema") or auto_odo

    res: dict = {
        "tyyppi": test["tyyppi"],
        "versio": VERSIO,
        "analysoitu": time.time(),
        "ajoneuvo": {
            "vin": vin_txt,
            "vin_tiedot": vin_info,
            "malli_id": (model or {}).get("id"),
            "malli": (model or {}).get("nimi"),
            "kemia": chem_key,
            "kemia_nimi": profiles.chemistry(chem_key)["nimi"],
            # Valmistaja näytetään vain, kun se on mallille yksiselitteinen (ei vaihtoehtojen luetteloa).
            "kennovalmistaja": (lambda k: k if k and "/" not in k else None)((model or {}).get("kennovalmistaja")),
            "kennotyyppi": (model or {}).get("kennotyyppi"),
            "kennoryhmat": brick_count,
            "tunnistus": reasons,
            "mittarilukema_km": odo,
            "mittarilukema_lahde": "Käyttäjän ilmoittama" if test.get("mittarilukema") else (
                "Auton väylä" if auto_odo else None),
            "akun_massa_kg": last.get("pack_mass_kg"),
            "alusta": platform,
            "alusta_nimi": last.get("platform_name"),
            "akun_matkamittari_km": last.get("battery_odometer_km"),
            "tuki": profiles.tuki(model, profiles.varmistetut(storage)),
            "kokeellinen": profiles.tuki(model, profiles.varmistetut(storage)) == "kokeellinen",
            "merkki": (model or {}).get("merkki") or ("Tesla" if platform in (None, "m3", "sx") else None),
            "kenno_resoluutio_mv": _resolution(platform),
        },
        "viite": {"kwh": ref_kwh, "lahde": ref_src, "hylatty_bol_kwh": bol_hylatty},
        "huomiot": list(meta.get("huomiot", [])) + (
            [KOKEELLINEN_HUOMIO] if profiles.tuki(model, profiles.varmistetut(storage)) == "kokeellinen" else []) +
        _platform_notes(model, platform, ref_src, last) + (
            [_bol_huomio(bol_hylatty, bol_syy, ref_kwh, ref_src)] if bol_syy and ref_src != "Auton akunhallinta" else []),
        "meta": meta,
        "arviot": [],
    }

    # -- akunhallinnan tiedot -------------------------------------------
    nfp = last.get("nfp_kwh")
    buffer = last.get("buffer_kwh")
    soh_jumissa = _soh_jumissa_alusta(platform, last.get("bms_soh_pct"))
    if soh_jumissa:
        # Akunhallinnan kuntoarvio ei kerro todellista kuntoa, joten siitä laskettuja arvoja ei käytetä missään.
        nfp = None
        last = {**last, "nominal_remaining_kwh": None}
    bms = {
        "nfp_kwh": nfp, "ner_kwh": last.get("nominal_remaining_kwh"), "puskuri_kwh": buffer,
        "soc_ui": last.get("soc_ui"), "soc_avg": last.get("soc_avg"),
        "soc_min": last.get("soc_min"), "soc_max": last.get("soc_max"),
        "kaytettava_kwh": (nfp - buffer) if (nfp and buffer is not None) else None,
        "energiamuoto": last.get("energy_format"),
        "virtatarkistus": last.get("current_check"),
        "max_lataus_v": last.get("max_charge_v"),
    }
    if nfp and ref_kwh:
        bms["soh_pct"] = nfp / ref_kwh * 100
    res["bms"] = bms
    if soh_jumissa:
        res["huomiot"].append(
            "Tämän merkin akunhallinta ilmoittaa akun kunnoksi 100 % pitkään, vaikka akun kapasiteetti olisi jo "
            "alentunut. Lukemaa ei siksi käytetä tässä raportissa. Tarkin kunto saadaan kapasiteettimittauksella "
            "tai täydellä akkutestillä.")

    # -- elinkaari ------------------------------------------------------
    dis = last.get("total_discharge_kwh")
    chg = last.get("total_charge_kwh")
    res["elinkaari"] = {
        "purku_kwh": dis, "lataus_kwh": chg,
        "syklit": (dis / ref_kwh) if (dis and ref_kwh) else None,
        "kulutus_wh_km": (dis * 1000 / odo) if (dis and odo and odo > 1000) else None,
    }

    # -- lämpötilat -----------------------------------------------------
    tmins = [s["t_min"] for s in samples if s["t_min"] is not None]
    tmaxs = [s["t_max"] for s in samples if s["t_max"] is not None]
    res["lampotilat"] = {
        "min": min(tmins) if tmins else last.get("temp_min"),
        "max": max(tmaxs) if tmaxs else last.get("temp_max"),
        "alku_min": tmins[0] if tmins else None, "alku_max": tmaxs[0] if tmaxs else None,
        "loppu_min": tmins[-1] if tmins else None, "loppu_max": tmaxs[-1] if tmaxs else None,
    }

    res["takuu"] = warranty_status(vehicle, model, odo, test.get("aloitettu"))

    from . import analysis_ext as ext
    tyyppi = test["tyyppi"]
    n_bricks = brick_count or (model or {}).get("sarjakennot") or 96
    if isinstance(n_bricks, list):
        n_bricks = n_bricks[-1]
    if tyyppi == "pikatarkastus":
        _analyze_quick(res, snaps, samples, meta)
        res["huomiot"].append("Pikatarkastus ei mittaa kapasiteettia. Akun kunto ja kapasiteetti ovat akunhallinnan "
                              "ilmoittamia arvoja. Tarkin kunto saadaan kapasiteettimittauksella tai täydellä "
                              "akkutestillä.")
    elif tyyppi in ("kapasiteetti", "taysi"):
        _analyze_capacity(res, snaps, samples, meta, chem_key, ref_kwh, nfp, buffer)
    else:
        _analyze_cells_other(res, snaps, meta, tyyppi)

    # Kennoryhmien resistanssi lasketaan ajosta: kiihdytykset ja jarrutukset vaihtelevat virtaa nopeasti
    load = ext.analyze_load(meta, brick_count) if tyyppi in ("kuormitus", "ajotesti", "pika_ajo", "taysi") else None
    if load:
        res["kuorma"] = load
    if tyyppi in ("ajotesti", "pika_ajo", "taysi"):
        res["purku"] = ext.analyze_discharge(res, meta, chem_key, n_bricks, ref_kwh, nfp, tyyppi, load)
        pu = res["purku"]
        if not pu.get("valmis") and pu.get("liian_lyhyt"):
            res["huomiot"].append(f"Ajo jäi liian lyhyeksi purkumittaukseen: varaustila laski {fmt(pu['soc_muutos'])} "
                                  f"%-yksikköä, mittaukseen tarvitaan vähintään {pu['min_soc_muutos']}.")
        elif not pu.get("valmis") and pu.get("syy"):
            res["huomiot"].append("Purkumittausta ei voitu laskea: " + pu["syy"])
        if not pu.get("valmis"):
            # Vanhojen versioiden merkinnät ("tulos on tavallista epävarmempi") eivät päde, kun tulosta ei laskettu
            res["huomiot"] = [h.replace(" Purkumittauksen tulos on tavallista epävarmempi.", ".").replace("..", ".")
                              if isinstance(h, str) else h for h in res["huomiot"]]
    if tyyppi == "taysi":
        res["yhdistetty"] = ext.combine(res.get("kapasiteetti") or {}, res.get("purku") or {}, ref_kwh)
    _tarkista_viite_mittauksella(res, model, nfp)
    ref_kwh = res["viite"]["kwh"]
    if tyyppi == "pikalataus":
        res["pikalataus"] = ext.analyze_dc(meta, chem_key)
    if tyyppi == "itsepurkaus":
        res["itsepurkaus"] = ext.analyze_self_discharge(meta, chem_key, _resolution(platform))

    # Raportin päätulos: täydessä testissä yhdistetty, ajotestissä purkumittaus
    _yh = res.get("yhdistetty") or {}
    cands = {"taysi": ([(_yh, "Täysi akkutesti")] if _yh.get("valmis") and not _yh.get("yhtapitavat") else
                       # Ristiriitaiset lataus- ja purkumittaus: kumpaakaan ei käytetä yksinään päätuloksena
                       [(res.get("yhdistetty"), "Täysi akkutesti"), (res.get("kapasiteetti"), "Kapasiteettimittaus"),
                        (res.get("purku"), "Ajotesti")]),
             "ajotesti": [(res.get("purku"), "Ajotesti")],
             "kapasiteetti": [(res.get("kapasiteetti"), "Kapasiteettimittaus")]}.get(tyyppi, [])
    # Pika-ajotesti ei anna kuntoprosenttia: lyhyen ajon varaustilan muutos ei riitä tarkkaan tulokseen.
    # Se tarkistaa, vastaako akunhallinnan oma arvio ajossa mitattua.
    pk = res.get("purku") or {}
    if tyyppi == "pika_ajo" and pk.get("valmis") and nfp:
        diff = pk["taysi_kwh"] - nfp
        pk["vahvistaa_bms"] = abs(diff) <= max(2 * pk["epavarmuus_kwh"], 0.02 * nfp)
    # Laatuportti: päätulokseksi kelpaa vain riittävän tarkka ja hyvälaatuinen mittaus
    primary = None
    rejected = []
    for c in cands:
        p0 = c[0]
        if not (p0 and p0.get("valmis")):
            continue
        u_pct = p0.get("soh_epavarmuus_pct")
        if u_pct is None and ref_kwh and p0.get("epavarmuus_kwh"):
            u_pct = p0["epavarmuus_kwh"] / ref_kwh * 100
        if p0.get("laatu_luokka") == "Heikko" or (u_pct is not None and u_pct > TARKKUUSRAJA_PCT):
            p0["hylatty"] = True
            rejected.append(f"{c[1]} ei täyttänyt raportin tarkkuusvaatimusta (epävarmuus ±{fmt(u_pct)} "
                            f"%-yksikköä, vaatimus enintään ±{fmt(TARKKUUSRAJA_PCT, 0)}"
                            + (", mittauksen laatu heikko" if p0.get("laatu_luokka") == "Heikko" else "") + ").")
            continue
        primary = c
        break
    if rejected:
        res["huomiot"].extend(rejected)
        if not primary and (res.get("bms") or {}).get("soh_pct"):
            res["huomiot"].append("Akun kuntona näytetään akunhallinnan ilmoittama arvo.")
    if primary and primary[0] and primary[0].get("valmis"):
        res["paatulos"] = {**{k: primary[0].get(k) for k in ("taysi_kwh", "epavarmuus_kwh", "soh_pct",
                                                              "soh_epavarmuus_pct", "laatu_luokka")},
                           "valmis": True, "lahde": primary[1],
                           "ero_bms_pct": ((primary[0]["taysi_kwh"] - nfp) / nfp * 100) if nfp else None}

    _summarize(res)
    _kunto_puuttuu(res, tyyppi, rejected)
    ext.assessments(res)
    res["kapasiteetit"] = _gross_net(res, ref_kwh, buffer)
    res["tarkiste"] = test.get("tarkiste")
    brand = res["ajoneuvo"].get("merkki") or "Tesla"
    if brand != "Tesla":
        res = _brand_texts(res, MERKKI_GEN.get(brand, f"{brand}in"))
    return res


KUNTO_OHJE = "Tarkin kunto saadaan kapasiteettimittauksella tai täydellä akkutestillä."


def _kunto_puuttuu(res: dict, tyyppi: str, rejected: list) -> None:
    """Raportin etusivulle: miksi akun kuntoa ei saatu ja miten se saadaan."""
    y = res.get("yhteenveto")
    if not isinstance(y, dict) or y.get("kunto_pct") is not None:
        return
    if tyyppi in ("kuormitus", "pikalataus", "itsepurkaus"):
        y["kunto_puuttuu"] = "Tämä testi ei mittaa akun kuntoa. " + KUNTO_OHJE
        return
    syy = None
    for k in ("yhdistetty", "kapasiteetti", "purku"):
        x = res.get(k) or {}
        if x and not x.get("valmis") and x.get("syy"):
            syy = x["syy"]
            break
    if syy is None and rejected:
        syy = rejected[0]
    if syy is None:
        syy = "Akunhallinta ei ilmoittanut akun kuntoa luotettavasti."
    y["kunto_puuttuu"] = syy + " " + KUNTO_OHJE


def _tarkista_viite_mittauksella(res, model, nfp) -> None:
    """Mitattu kapasiteetti ei voi olla selvästi suurempi kuin akku uutena. Jos akunhallinnan alkuperäinen
    energia on yli 5 % mitattua pienempi ja mallin kapasiteetti sopii mittaukseen, akunhallinnan arvo hylätään."""
    v = res["viite"]
    if not (v.get("kwh") and str(v.get("lahde", "")).startswith("Auton akunhallinta")):
        return
    best = None
    for k in ("yhdistetty", "kapasiteetti", "purku"):
        x = res.get(k) or {}
        if x.get("valmis") and x.get("taysi_kwh"):
            best = x
            break
    if not best or best["taysi_kwh"] - best.get("epavarmuus_kwh", 0) <= v["kwh"] * 1.05:
        return
    mk = (model or {}).get("viite_kwh")
    if not mk or best["taysi_kwh"] > mk * 1.05:
        return
    old = v["kwh"]
    v.update(kwh=mk, lahde="Mallitaulukko (likiarvo)" if model.get("likiarvo") else "Mallitaulukko",
             hylatty_bol_kwh=old)
    f = old / mk
    for k in ("kapasiteetti", "purku", "yhdistetty", "bms"):
        x = res.get(k) or {}
        for kk in ("soh_pct", "soh_epavarmuus_pct"):
            if x.get(kk) is not None:
                x[kk] *= f
    res["huomiot"].append(_bol_huomio(old, f"mitattu kapasiteetti ({fmt(best['taysi_kwh'])} kWh) on selvästi "
                                           "sitä suurempi", mk, v["lahde"]))


def bms_lahde(platform) -> str:
    """Mistä akunhallinnan täyden akun energia on peräisin (raportin selitys)."""
    from . import polled
    if polled.is_polled(platform):
        return ("Arvo on laskettu akunhallinnan ilmoittamasta kuntoprosentista ja mallin kapasiteetista; "
                "se ei riipu AKVERIn mittauksesta.")
    return "Arvo on luettu suoraan auton akunhallinnasta; se ei riipu AKVERIn mittauksesta."


def bms_vertailu(ero_pct, epavarmuus_kwh=None, taysi_kwh=None) -> tuple[str, str]:
    """Mitatun kapasiteetin ja akunhallinnan arvion vertailu: (tila, lauseke etusivulle)."""
    tol = max(2.0, (epavarmuus_kwh / taysi_kwh * 100) if epavarmuus_kwh and taysi_kwh else 0.0)
    e = abs(ero_pct)
    if e <= tol:
        return "Vastaa mittausta", "vastaa mittausta"
    if e <= 5.0:
        return "Pieni ero", "poikkeaa mittauksesta vähän"
    return "Poikkeaa mittauksesta", "poikkeaa mittauksesta selvästi; raportin tulos perustuu mittaukseen"


def _gross_net(res, ref_kwh, buffer) -> dict:
    """Brutto = akun koko energia, netto = käytettävissä oleva energia (brutto miinus akunhallinnan suojavara)."""
    y = res.get("yhteenveto") or {}
    now = y.get("kapasiteetti_kwh")
    b = buffer if (buffer is not None and 0 <= buffer < 15) else None
    out = {"puskuri_kwh": b,
           "brutto_uutena": ref_kwh, "netto_uutena": (ref_kwh - b) if (ref_kwh and b is not None) else None,
           "brutto_nyt": now, "netto_nyt": (now - b) if (now and b is not None) else None,
           "uutena_lahde": res["viite"]["lahde"], "nyt_lahde": y.get("kunto_lahde")}
    if out["netto_uutena"] is None:
        # Valmistajan ilmoittama käytettävä energia uutena (esimerkiksi Volkswagen-konsernin MEB-autot)
        m = profiles.get((res.get("ajoneuvo") or {}).get("malli_id"))
        if m and m.get("netto_kwh"):
            out["netto_uutena"] = float(m["netto_kwh"])
    return out


def _analyze_quick(res, snaps, samples, meta=None):
    s = _snap(snaps, "pikatarkastus_ka", "pikatarkastus")
    d = s["data"] if s else {}
    if ((meta or {}).get("merkinnat") or {}).get("pika_tasaantunut") is False:
        # Kennoryhmien erot eivät tasaantuneet (esim. tarkastus heti ajon tai latauksen jälkeen)
        res["kennot"] = None
        res["kennot_ei_arvioitu"] = "tasaantuminen"
    else:
        cs = cell_stats(d.get("kennot"), d.get("soc_avg"), d.get("pack_i"))
        res["kennot"] = cs
        res["kennot_otsikko"] = "Kennoryhmien jännitteet mittaushetkellä"
        if cs and not cs["levossa"] and "pika_tasaantunut" not in ((meta or {}).get("merkinnat") or {}):
            res["huomiot"].append("Akun virta oli mittaushetkellä yli 3 A. Kennojännitteiden ero on luotettavin "
                                  "levossa mitattuna.")
        if d.get("kennot_naytteita") and res["kennot"]:
            res["kennot"]["naytteita"] = d["kennot_naytteita"]
        kuorma = ((meta or {}).get("merkinnat") or {}).get("pika_kuorma_a")
        if kuorma and res["kennot"]:
            res["huomiot"].append(f"Akun virta ei laskenut lepotasolle (alle 3 A), joten kennoryhmät verrattiin "
                                  f"{fmt(kuorma)} A:n kuormassa. Kennoryhmien ero voi olla hieman todellista suurempi.")
    if res["ajoneuvo"].get("kemia") == "LFP":
        res["huomiot"].append("LFP-akun akunhallinta arvioi kapasiteetin luotettavimmin, kun akku on ladattu täyteen "
                              "viime päivinä. Valmistajat suosittelevat LFP-akun lataamista täyteen säännöllisesti, "
                              "esimerkiksi kerran viikossa. Tarkin tulos saadaan kapasiteettimittauksella.")


def _analyze_cells_other(res, snaps, meta, tyyppi):
    """Kennoryhmien jännitteet ajo-, kuormitus-, pikalataus- ja itsepurkaustesteissä."""
    m = meta.get("merkinnat", {})
    if tyyppi in ("ajotesti", "pika_ajo"):
        from .recorder import LEPO_VAHIMMAIS_MIN  # noqa: PLC0415
        s_hi = _snap(snaps, "ajo_alku")
        # Täydestä akkutestistä erotetussa ajotestissä ajon jälkeinen lepo on ennen latausta
        s_lo = _snap(snaps, "lepo_alku", "loppu")
        # Uudelleenlaskennassa raakadatasta rajatut levon arvot korvaavat vanhan version kennokuvan
        korj = meta.get("lepokennot") or {}
        if korj:
            s_hi, s_lo = [({**s, "data": {**s["data"], "kennot": korj[s["nimi"]]}} if s and s["nimi"] in korj else s)
                          for s in (s_hi, s_lo)]
        a, b = m.get("ajo_alku") or {}, m.get("ajo_loppu") or {}
        lepo_ennen, lepo_jalkeen = a.get("lepo_min"), b.get("lepo_min")

        def kelpaa(merk, lepo):
            # Uudet mittaukset: kennoryhmien erot tasaantuivat levossa (recorder.Tasaantuminen).
            # Vanhemmat mittaukset: vähintään minuutin lepo.
            if "tasaantunut" in merk:
                return bool(merk["tasaantunut"])
            return lepo is not None and lepo >= LEPO_ARVIO_MIN

        # Kennoryhmät verrataan vain levossa luetuista jännitteistä. Virran muuttuessa kennoryhmät luetaan eri
        # hetkinä ja eri kuormassa, jolloin ero näkyy todellista suurempana (todettu Model 3:lla: 93 ja 294 mV
        # ilman lepoa, 13 mV levossa).
        ehdokkaat = [(lepo, s, aika, merk) for lepo, s, aika, merk in (
            (lepo_ennen, s_hi, "ennen ajoa", a), (lepo_jalkeen, s_lo, "ajon jälkeen", b)) if s and kelpaa(merk, lepo)]
        if not ehdokkaat:
            # Vanhoissa mittauksissa lepoaikaa ei ole kirjattu: käytetään ennen ajoa luettuja arvoja kuten ennenkin
            ehdokkaat = [(None, s_hi, "ennen ajoa", a)] if s_hi and lepo_ennen is None else []
        if not ehdokkaat:
            if s_hi or s_lo:
                res["kennot_ei_arvioitu"] = "lepo"
            return
        # Ensisijaisesti ennen ajoa luetut arvot (korkeampi varaus), jos niitä edelsi riittävä lepo. Jos levossa ei
        # ehditty lukea kaikkia kennoryhmiä (auto lähettää osaa ryhmistä levossa harvoin), käytetään sitä lepoa,
        # jossa ryhmiä luettiin enemmän.
        def kattavuus(e):
            kv = e[1]["data"].get("kennot") or []
            return sum(1 for v in kv if v) / len(kv) if kv else 0.0
        lepo, paa, aika, merk = next(
            (e for e in ehdokkaat if e[2] == "ennen ajoa" and (e[0] is None or "tasaantunut" in e[3]
                                                                or e[0] >= LEPO_VAHIMMAIS_MIN)),
            max(ehdokkaat, key=lambda e: (e[0] or 0)))
        paras = max(ehdokkaat, key=kattavuus)
        if kattavuus(paras) > kattavuus((lepo, paa, aika, merk)):
            lepo, paa, aika, merk = paras
        res["kennot"] = cs = cell_stats(paa["data"].get("kennot"), paa["data"].get("soc_avg"), paa["data"].get("pack_i"))
        res["kennot_otsikko"] = f"Kennoryhmien jännitteet levossa {aika}"
        if cs and "tasaantunut" in merk:
            cs["lepo_min"] = lepo
            cs["lepo_riittava"] = True
        elif cs and lepo is not None:
            cs["lepo_min"] = lepo
            cs["lepo_riittava"] = bool(lepo >= LEPO_VAHIMMAIS_MIN)
            if not cs["lepo_riittava"]:
                res["kennot_otsikko"] = f"Kennoryhmien jännitteet {aika} (lepo {fmt(lepo, 0)} min)"
                res["huomiot"].append(f"Kennoryhmien jännitteet {aika} on luettu {fmt(lepo, 0)} minuutin "
                                      "levon jälkeen, joten ne eivät ole ehtineet täysin tasaantua. Jännite-ero voi "
                                      "näkyä todellista suurempana.")
        # Matalan varauksen vertailu vain, kun ajon jälkeen levättiin ja varaus on oikeasti matala
        if paa is s_hi and s_lo and (lepo_jalkeen is None or kelpaa(b, lepo_jalkeen)) \
                and (s_lo["data"].get("soc_avg") or 100) <= MATALA_SOC_RAJA:
            res["kennot_matala"] = cell_stats(s_lo["data"].get("kennot"), s_lo["data"].get("soc_avg"),
                                              s_lo["data"].get("pack_i"))
        return
    src = {"kuormitus": (m.get("kuorma_lepo") or {}), "itsepurkaus": (m.get("itse_loppu") or {})}.get(tyyppi)
    if src and src.get("kennot"):
        res["kennot"] = cell_stats(src["kennot"], src.get("soc_avg"), 0.0)
        res["kennot_otsikko"] = {"kuormitus": "Kennoryhmien jännitteet levossa ennen kuormitusta",
                                 "itsepurkaus": "Kennoryhmien jännitteet seisonnan jälkeen"}[tyyppi]
        return
    s_end = _snap(snaps, "loppu")
    if s_end:
        res["kennot"] = cell_stats(s_end["data"].get("kennot"), s_end["data"].get("soc_avg"), s_end["data"].get("pack_i"))
        res["kennot_otsikko"] = "Kennoryhmien jännitteet mittauksen lopussa"


def _median(vals):
    vals = [v for v in vals if v is not None]
    return statistics.median(vals) if vals else None


def _analyze_capacity(res, snaps, samples, meta, chem_key, ref_kwh, nfp, buffer):
    m = meta.get("merkinnat", {})
    A = m.get("lataus_alku")
    L = m.get("lataus_loppu")
    rest0 = m.get("lepo_alku", {})
    rest1 = m.get("lepo_loppu", {})
    s_low = _snap(snaps, "lepo_alku")
    s_high = _snap(snaps, "lepo_loppu", "lataus_loppu")
    cs_high = cell_stats(s_high["data"].get("kennot"), s_high["data"].get("soc_avg"),
                         s_high["data"].get("pack_i")) if s_high else None
    cs_low = cell_stats(s_low["data"].get("kennot"), s_low["data"].get("soc_avg"),
                        s_low["data"].get("pack_i")) if s_low else None
    # Kennoryhmien arvio tehdään vain levossa luetuista jännitteistä. Jos lepo jäi vaadittua lyhyemmäksi
    # (vaihe ohitettiin tai mittaus päättyi ennen lepoa), jännitteet eivät ole ehtineet tasaantua ja ero voi
    # näkyä todellista suurempana. Se kerrotaan raportissa.
    def _lepo(cs, rest, snap_name):
        if not cs:
            return
        req = rest.get("vaadittu_min") or 30
        mins = rest.get("kesto_min") if snap_name.startswith("lepo") else 0.0
        cs["lepo_min"] = mins
        cs["lepo_riittava"] = bool(mins is not None and mins >= 0.9 * req and not rest.get("ohitettu"))

    _lepo(cs_high, rest1, s_high["nimi"] if s_high else "")
    _lepo(cs_low, rest0, s_low["nimi"] if s_low else "")
    res["kennot"] = cs_high
    res["kennot_otsikko"] = ("Kennoryhmien jännitteet täyden latauksen jälkeen levossa"
                             if not cs_high or cs_high.get("lepo_riittava")
                             else f"Kennoryhmien jännitteet täyden latauksen jälkeen (lepo {fmt(cs_high.get('lepo_min'), 0)} min)")
    res["kennot_matala"] = cs_low
    for cs_, nimi in ((cs_high, "täyden latauksen jälkeen"), (cs_low, "ennen latausta")):
        if cs_ and not cs_.get("lepo_riittava"):
            res["huomiot"].append(f"Kennoryhmien jännitteet {nimi} on luettu {fmt(cs_.get('lepo_min'), 0)} minuutin "
                                  "levon jälkeen, joten ne eivät ole ehtineet täysin tasaantua. Jännite-ero voi näkyä "
                                  "todellista suurempana.")

    cap: dict = {"valmis": False}
    res["kapasiteetti"] = cap
    if not A or not L:
        res["huomiot"].append("Latausta ei saatu mitattua, joten kapasiteettia ei voitu laskea.")
        return

    soc0, soc1 = A.get("soc_avg"), L.get("soc_avg")
    e_in, e_out = L.get("e_in_kokonais", 0.0), L.get("e_out_kokonais", 0.0)
    ah_in, ah_out = L.get("ah_in_kokonais", 0.0), L.get("ah_out_kokonais", 0.0)
    flipped = False
    if soc0 is not None and soc1 is not None and soc1 > soc0 and e_out > e_in:
        e_in, e_out, ah_in, ah_out = e_out, e_in, ah_out, ah_in
        flipped = True
        res["huomiot"].append("Virran etumerkki tulkittiin käänteisesti, koska varaustila nousi.")
    e_term = e_in - e_out
    ah_net = ah_in - ah_out

    # Vertailu akunhallinnan elinkaarilaskureihin (1 Wh:n tarkkuus)
    cnt_kwh = None
    c0, c1 = A.get("laskurit"), L.get("laskurit")
    if c0 and c1:
        # Latauksessa latauslaskuri kasvaa ja purkulaskuri pysyy lähes paikallaan. Erotus on
        # akkuun mennyt nettoenergia kenttien järjestyksestä riippumatta.
        cnt_kwh = abs((c1[0] - c0[0]) - (c1[1] - c0[1]))
        if cnt_kwh <= 0.5:
            cnt_kwh = None
    cnt_diff = (e_term - cnt_kwh) / cnt_kwh * 100 if (cnt_kwh and e_term > 0) else None
    cnt_used = False
    if cnt_kwh and res["ajoneuvo"].get("alusta") == "sx" and (cnt_diff is None or abs(cnt_diff) > 8):
        # Model S/X 2012–2021: virran mittakaava ei ole julkisesti varmistettu. Jos integroitu
        # energia poikkeaa laskurista, käytetään laskuria ja skaalataan varaus samassa suhteessa.
        k = cnt_kwh / e_term if e_term > 0 else 1.0
        e_term, ah_net = cnt_kwh, ah_net * k
        cnt_used = True
        res["huomiot"].append("Latausenergia on laskettu akunhallinnan latauslaskurista, koska virran "
                              "mittakaava ei vastannut laskuria.")

    # Sisäinen resistanssi latauksen alun jännitehypystä. Lepojännitteen nousu
    # latauksen alussa vähennetään kemian lepojännitekäyrän kulmakertoimella.
    r_est = None
    v_rest = A.get("v_lepo")
    win = m.get("r_ikkuna") or []
    n_cells = res["ajoneuvo"]["kennoryhmat"] or 96
    if v_rest and win and soc0 is not None and A.get("nfp"):
        ah_full_est = A["nfp"] * 1000 / (n_cells * profiles.mean_ocv(chem_key, 0, 100))
        slope = (profiles.mean_ocv(chem_key, soc0 + 1.0, soc0 + 1.0) -
                 profiles.mean_ocv(chem_key, soc0, soc0)) * n_cells          # V / %-yks.
        rs = []
        for row in win:
            v, i = row[0], row[1]
            ah = row[2] if len(row) > 2 else 0.0
            if i < -2:
                ocv_rise = slope * ah / ah_full_est * 100
                rs.append((v - v_rest - ocv_rise) / (-i))
        r_est = _median(rs)
        if r_est is not None and not (0.02 <= r_est <= 0.30):
            r_est = None
    i2 = L.get("i2_kokonais", 0.0)
    e_loss = (r_est * i2 / 3.6e6) if r_est else 0.0
    e_chem = e_term - e_loss

    gap_kwh = 0.0
    for g in meta.get("aukot", []):
        g.pop("_e_mark", None)
        if cnt_used:
            continue          # laskuri sisältää myös katkojen aikana ladatun energian
        c0g, c1g = g.get("laskurit_alku"), g.get("laskurit_loppu")
        if c0g and c1g:
            # Tauko: elinkaarilaskurien nettomuutos (lataus − purku), josta vähennetään jatkon jälkeen jo
            # mitattu energia. Tauon aikainen kulutus (lämmitys, valvontatila) vähentää tulosta oikein.
            net_cnt = (c1g[1] - c0g[1]) - (c1g[0] - c0g[0])
            # Laskurin muutoksesta vähennetään energia, joka on jo mitattu ennen katkoa (laskurilukeman jälkeen)
            # ja jatkon jälkeen (ennen ensimmäistä uutta lukemaa)
            g_kwh = net_cnt - g.get("e_jatkon_jalkeen", 0.0) - g.get("e_ennen_katkoa", 0.0)
            gap_kwh += g_kwh
            g["laskuri_kwh"] = g_kwh
        elif g.get("ner_alku") is not None and g.get("ner_loppu") is not None:
            d_ner = g["ner_loppu"] - g["ner_alku"]
            gap_kwh += d_ner if g.get("tauko") else max(0.0, d_ner)
    if gap_kwh:
        lahde = ("akunhallinnan elinkaaren energialaskureista; tauon aikainen kulutus, kuten lämmitys, on vähennetty"
                 if any(g.get("laskurit_loppu") for g in meta.get("aukot", [])) else "akunhallinnan energialaskennasta")
        res["huomiot"].append(f"Mittausdatan katkojen ja taukojen aikana akkuun mennyt nettoenergia "
                              f"({fmt(gap_kwh, 2)} kWh) on täydennetty {lahde}.")
    e_chem += gap_kwh
    if gap_kwh and ah_net > 0 and e_term > 0:
        # Katkojen energia myös varaukseksi (Ah) latauksen keskijännitteellä; muuten täyden akun varaus ja
        # mittausvälin ulkopuolinen energia jäisivät liian pieniksi.
        ah_net += gap_kwh * ah_net / e_term
        if cnt_kwh and not cnt_used:
            # Laskurivertailu koko lataukselle: mitattu ja katkoista täydennetty energia
            cnt_diff = (e_term + gap_kwh - cnt_kwh) / cnt_kwh * 100

    dsoc = (soc1 - soc0) if (soc0 is not None and soc1 is not None) else None
    cap.update({
        "soc_alku": soc0, "soc_loppu": soc1, "dsoc": dsoc,
        "soc_ui_alku": A.get("soc_ui"), "soc_ui_loppu": L.get("soc_ui"),
        "taysi": L.get("taysi"), "lataus_kesto_s": L["t"] - A["t"],
        "e_napa_kwh": e_term, "ah": ah_net, "r_ohm": r_est, "e_haviot_kwh": e_loss,
        "e_kemia_kwh": e_chem, "katkot_kwh": gap_kwh, "etumerkki_kaannetty": flipped,
        "lepo_alku_min": rest0.get("kesto_min"), "lepo_loppu_min": rest1.get("kesto_min"),
        "lepo_alku_ohitettu": rest0.get("ohitettu"),
        "t_alku": [A.get("t_min"), A.get("t_max")], "t_loppu": [L.get("t_min"), L.get("t_max")],
        "nfp_alku": A.get("nfp"), "nfp_loppu": L.get("nfp"),
        "ner_alku": A.get("ner"), "ner_loppu": L.get("ner"),
        "keskiteho_kw": (e_term / ((L["t"] - A["t"]) / 3600)) if L["t"] > A["t"] else None,
        "laskuri_kwh": cnt_kwh, "laskuri_ero_pct": cnt_diff, "laskuri_kaytetty": cnt_used,
    })
    if not dsoc or dsoc < 20:
        res["huomiot"].append("Varaustila muuttui latauksen aikana alle 20 %-yksikköä, joten kapasiteettia ei voida "
                              "laskea luotettavasti. Aloita lataus mahdollisimman tyhjästä akusta.")
        return

    n = res["ajoneuvo"]["kennoryhmat"] or 96
    if ah_net > 0 and e_term > 0:
        # Sarjaan kytkettyjen kennojen määrä tarkistetaan mitatusta keskijännitteestä. Osa akunhallinnoista
        # ilmoittaa kennot lohkoittain (MG), jolloin ryhmien määrä ei ole sarjakennojen määrä.
        n_mit = (e_term + gap_kwh) * 1000 / ah_net / profiles.mean_ocv(chem_key, soc0, soc1)
        if abs(n_mit - n) / n > 0.15:
            n = round(n_mit)
    ah_full = ah_net / dsoc * 100
    v_low = profiles.mean_ocv(chem_key, 0, soc0) * n
    v_high = profiles.mean_ocv(chem_key, soc1, 100) * n
    e_below = ah_full * soc0 / 100 * v_low / 1000
    e_above = ah_full * max(0.0, 100 - soc1) / 100 * v_high / 1000
    e_full = e_chem + e_below + e_above
    cap.update({"ah_taysi": ah_full, "e_alapuoli_kwh": e_below, "e_ylapuoli_kwh": e_above,
                "taysi_kwh": e_full, "suora_kwh": e_chem / dsoc * 100, "valmis": True})

    # Rinnakkaisarvio lepojännitteistä (ei LFP)
    chem = profiles.chemistry(chem_key)
    if chem.get("ocv_soc_arvio") and cs_low and cs_high and \
            (rest0.get("kesto_min") or 0) >= 20 and (rest1.get("kesto_min") or 0) >= 20:
        so0 = profiles.ocv_to_soc(cs_low["ka_v"], chem_key)
        so1 = profiles.ocv_to_soc(cs_high["ka_v"], chem_key)
        if so0 is not None and so1 is not None and so1 - so0 > 20:
            cap["ocv_soc_alku"], cap["ocv_soc_loppu"] = so0, so1
            cap["ocv_kwh"] = e_chem / (so1 - so0) * 100

    # Epävarmuusarvio
    u_meas = 0.010 * e_full
    end_err = 0.3 if L.get("taysi") else 1.0
    u_soc = e_full * math.sqrt(1.0 ** 2 + end_err ** 2) / dsoc
    u_ext = 0.03 * (e_below + e_above)
    u_loss = 0.5 * e_loss if r_est else 0.01 * e_term
    u_gap = 0.10 * gap_kwh
    u = math.sqrt(u_meas ** 2 + u_soc ** 2 + u_ext ** 2 + u_loss ** 2 + u_gap ** 2)
    cap["epavarmuus_kwh"] = u
    cap["epavarmuus_osat"] = {"mittaus": u_meas, "varaustila": u_soc, "ekstrapolointi": u_ext,
                              "haviot": u_loss, "katkot": u_gap}
    if ref_kwh:
        cap["soh_pct"] = e_full / ref_kwh * 100
        cap["soh_epavarmuus_pct"] = u / ref_kwh * 100
    if buffer is not None:
        cap["kaytettava_kwh"] = e_full - buffer
    if nfp:
        cap["ero_bms_pct"] = (e_full - nfp) / nfp * 100

    # Mittauksen laatu
    q_points = []
    if dsoc >= 75:
        q_points.append(("Varaustilan muutos", True, f"{fmt(dsoc)} %-yks."))
    else:
        q_points.append(("Varaustilan muutos", dsoc >= 50, f"{fmt(dsoc)} %-yks."))
    q_points.append(("Lepo ennen latausta", (rest0.get("kesto_min") or 0) >= 20, f"{fmt(rest0.get('kesto_min'), 0)} min"))
    q_points.append(("Lepo latauksen jälkeen", (rest1.get("kesto_min") or 0) >= 20, f"{fmt(rest1.get('kesto_min'), 0)} min"))
    q_points.append(("Lataus täyteen", bool(L.get("taysi")), "kyllä" if L.get("taysi") else "ei"))
    if cnt_diff is not None:
        q_points.append(("Vastaa akunhallinnan latauslaskuria", abs(cnt_diff) <= 5 or cnt_used,
                         f"ero {fmt(cnt_diff)} %" + (", laskuri käytössä" if cnt_used else "")))
    _aukot = meta.get("aukot") or []
    _siltaus = bool(_aukot) and all(g.get("laskurit_loppu") for g in _aukot)
    # Katko, jonka energia saatiin auton elinkaaren energialaskureista, ei heikennä mittausta
    q_points.append(("Katkoton mittausdata", not _aukot or _siltaus, "kyllä" if not _aukot else
                     (f"{len(_aukot)} katkoa, täydennetty laskureista" if _siltaus else f"{len(_aukot)} katkoa")))
    tl = [x for x in (A.get("t_min"), A.get("t_max"), L.get("t_min"), L.get("t_max")) if x is not None]
    if tl:
        q_points.append(("Akun lämpötila", 15 <= min(tl) and max(tl) <= 35, f"{fmt(min(tl))}–{fmt(max(tl))} °C"))
    fails = sum(1 for _, ok, _ in q_points if not ok)
    cap["laatu"] = [{"nimi": a, "ok": b, "arvo": c} for a, b, c in q_points]
    cap["laatu_luokka"] = "Hyvä" if fails == 0 else ("Kohtalainen" if fails <= 2 else "Heikko")

    # Heikoin kennoryhmä matalassa varauksessa
    if cs_low and cs_low["lkm"] > 3:
        vs = [v for v in cs_low["jannitteet"] if v]
        med = statistics.median(vs)
        dev = (cs_low["min_v"] - med) * 1000
        cap["heikoin_ryhma"] = {"nro": cs_low["min_nro"], "poikkeama_mv": dev}


# ----------------------------------------------------------------------
def _soh_jumissa_alusta(platform, soh) -> bool:
    """Akunhallinnan kuntoarvio, joka ei kerro todellista kuntoa (alustamoduulin SOH_JUMISSA_YLI)."""
    from . import polled
    pm = polled.module(platform)
    raja = getattr(pm, "SOH_JUMISSA_YLI", None) if pm else None
    return raja is not None and soh is not None and soh >= raja


def merkki_gen(res, alku: bool = False) -> str:
    """Auton merkin genetiivi tekstiin (Teslan, Kian, MG:n…), jonka kääntäjä tunnistaa (kielet.MERKIT). Teksti ei
    saa puhua Teslasta, kun auto on muu merkki."""
    merkki = ((res or {}).get("ajoneuvo") or {}).get("merkki")
    gen = MERKKI_GEN.get(merkki) or (f"{merkki}in" if merkki else "auton")
    return gen[:1].upper() + gen[1:] if alku else gen


def _summarize(res):
    chem = res["ajoneuvo"].get("kemia")
    rmv = res["ajoneuvo"].get("kenno_resoluutio_mv")
    classify_cells(res.get("kennot"), chem, rmv)
    classify_cells(res.get("kennot_matala"), chem, rmv)
    ar = res["arviot"]
    cap = res.get("kapasiteetti") or {}
    bms = res.get("bms") or {}
    ref = res["viite"]["kwh"]
    km = res["ajoneuvo"].get("mittarilukema_km")
    summary = {}

    pt = res.get("paatulos") or {}
    if pt.get("valmis") and pt.get("soh_pct"):
        soh = pt["soh_pct"]
        summary.update(kunto_pct=soh, kunto_lahde=pt["lahde"], kapasiteetti_kwh=pt["taysi_kwh"],
                       epavarmuus_kwh=pt.get("epavarmuus_kwh"), epavarmuus_pct=pt.get("soh_epavarmuus_pct"))
    elif bms.get("soh_pct"):
        soh = bms["soh_pct"]
        # Väärä malli valittuna: akunhallinnan kuntoprosentti pitää, mutta siitä laskettu kapasiteetti ei.
        ristiriita = ((res.get("meta") or {}).get("merkinnat") or {}).get("malli_ristiriita")
        summary.update(kunto_pct=soh, kunto_lahde="Akunhallinnan arvio",
                       kapasiteetti_kwh=None if ristiriita else bms.get("nfp_kwh"))
    else:
        soh = None

    if soh is not None:
        luokka = soh_class(soh)
        summary["kunto_luokka"] = luokka
        ar.append({"nimi": "Akun kunto (SOH)", "arvo": f"{fmt(soh)} %", "luokka": luokka,
                   "kuvaus": f"Nykyinen kapasiteetti suhteessa alkuperäiseen ({fmt(ref)} kWh)."})
        # Vertailukäyrä perustuu Teslan julkaisemaan aineistoon, joten sitä käytetään vain Teslalle
        exp = expected_loss_pct(km, ((res["ajoneuvo"].get("vin_tiedot") or {}).get("malli_koodi"))) \
            if res["ajoneuvo"].get("merkki", "Tesla") == "Tesla" else None
        if exp is not None and km and km > 5000:
            actual_loss = 100 - soh
            diff = actual_loss - exp
            if diff < -3:
                verdict = "Parempi kuin keskimäärin"
            elif diff > 3:
                verdict = "Heikompi kuin keskimäärin"
            else:
                verdict = "Tavanomainen"
            summary["vertailu"] = {"odotettu_alenema_pct": exp, "toteutunut_alenema_pct": actual_loss,
                                   "arvio": verdict}
            ar.append({"nimi": "Ajomäärään suhteutettuna", "arvo": verdict,
                       "luokka": {"Parempi kuin keskimäärin": "Erinomainen", "Tavanomainen": "Hyvä",
                                  "Heikompi kuin keskimäärin": "Tyydyttävä"}[verdict],
                       "kuvaus": f"Kapasiteetin alenema {fmt(actual_loss)} %, keskimäärin noin {fmt(exp)} % "
                                 f"{fmt(km, 0)} km:n kohdalla."})

    if pt.get("valmis"):
        ar.append({"nimi": "Mitattu kapasiteetti", "arvo": f"{fmt(pt['taysi_kwh'])} kWh",
                   "luokka": None, "kuvaus": f"{pt['lahde']}. Mittaustarkkuus ±{fmt(pt['epavarmuus_kwh'])} kWh. "
                                             f"Mittauksen luotettavuus: {(pt.get('laatu_luokka') or '–').lower()}."})
        if bms.get("nfp_kwh") and pt.get("ero_bms_pct") is not None:
            tila, _ = bms_vertailu(pt["ero_bms_pct"], pt.get("epavarmuus_kwh"), pt.get("taysi_kwh"))
            ar.append({"nimi": "Vertailu akunhallinnan arvioon", "arvo": tila, "luokka": None,
                       "kuvaus": f"{merkki_gen(res, alku=True)} akunhallinnan oma arvio {fmt(bms['nfp_kwh'])} kWh, mitattu "
                                 f"{fmt(pt['taysi_kwh'])} kWh, ero {fmt(pt['ero_bms_pct'])} %. "
                                 + bms_lahde(res.get("ajoneuvo", {}).get("alusta"))})

    cs = res.get("kennot")
    if not cs and res.get("kennot_ei_arvioitu") == "lepo":
        ar.append({"nimi": "Kennoryhmien jännite-ero", "arvo": "Ei arvioitu", "luokka": None,
                   "kuvaus": "Akku ei ollut levossa ennen ajoa eikä ajon jälkeen, joten kennoryhmien jännitteitä ei "
                             "voitu verrata luotettavasti. Vertailuun tarvitaan vähintään minuutin lepo, jonka aikana "
                             "auto on paikallaan ja ilmastointi pois päältä."})
    elif not cs and res.get("kennot_ei_arvioitu") == "tasaantuminen":
        ar.append({"nimi": "Kennoryhmien jännite-ero", "arvo": "Ei arvioitu", "luokka": None,
                   "kuvaus": "Kennoryhmien jännitteet eivät ehtineet tasaantua mittauksen aikana, joten niitä ei voitu "
                             "verrata luotettavasti. Toista tarkastus, kun auto on seissyt muutaman minuutin."})
    elif not cs and res.get("tyyppi") in ("pikatarkastus", "kapasiteetti", "taysi", "ajotesti", "pika_ajo", "kuormitus",
                                          "itsepurkaus"):
        ar.append({"nimi": "Kennoryhmien jännite-ero", "arvo": "Ei luettu", "luokka": None,
                   "kuvaus": "Akunhallinta ei ilmoittanut kaikkien kennoryhmien jännitteitä, joten jännite-eroa ei "
                             "arvioitu. Tarkista, että yhdistettäessä on valittu auton oikea malli."})
    if cs:
        if _polled_lohko((res.get("ajoneuvo") or {}).get("alusta")):
            kuv = (f"Suurin {fmt(cs['max_v'], 3)} V (lohko {(cs['max_nro'] + 1) // 2}), "
                   f"pienin {fmt(cs['min_v'], 3)} V (lohko {(cs['min_nro'] + 1) // 2}).")
        else:
            kuv = (f"Suurin {fmt(cs['max_v'], 3)} V (ryhmä {cs['max_nro']}), "
                   f"pienin {fmt(cs['min_v'], 3)} V (ryhmä {cs['min_nro']}).")
        if cs.get("alue") in ("lfp_taysi", "lfp_matala", "lfp_tasainen", "matala") and cs.get("soc") is not None:
            r = cs["rajat_mv"]
            kuv += (f" Mitattu {fmt(cs['soc'], 0)} %:n varauksessa, raja-arvot tällä varauksella: "
                    f"alle {fmt(r[1], 0)} mV hyvä, alle {fmt(r[2], 0)} mV tyydyttävä.")
        if cs.get("yht") and cs["lkm"] < cs["yht"]:
            kuv += f" Vertailussa {cs['lkm']}/{cs['yht']} kennoryhmää; muita ei ehditty lukea levon aikana."
        if cs.get("lepo_riittava") is False:
            kuv += (f" Luettu {fmt(cs.get('lepo_min'), 0)} minuutin levon jälkeen, joten ero voi näkyä todellista "
                    "suurempana.")
        ar.append({"nimi": "Kennoryhmien jännite-ero", "arvo": f"{fmt(cs['ero_mv'], 0)} mV", "luokka": cs["luokka"],
                   "kuvaus": kuv})
        n_out = len(cs["poikkeavat"])
        ar.append({"nimi": "Poikkeavat kennoryhmät", "arvo": "Ei havaittu" if n_out == 0 else f"{n_out} kpl",
                   "luokka": "Erinomainen" if n_out == 0 else ("Tyydyttävä" if n_out == 1 else "Poikkeava"),
                   "kuvaus": "Yksikään kennoryhmä ei poikkea muista selvästi."
                             if n_out == 0 else ", ".join(f"ryhmä {p['nro']} ({fmt(p['poikkeama_mv'], 0)} mV)"
                                                         for p in cs["poikkeavat"][:6])})

    tk = res.get("takuu") or {}
    if tk:
        if tk.get("voimassa") is True:
            arvo, luokka = "Voimassa", "Hyvä"
            kuv = (f"Päättyy {tk['paattyy']} tai {fmt(tk['km'], 0)} km:n kohdalla, kumpi täyttyy ensin "
                   f"(jäljellä {fmt(tk['km_jaljella'], 0)} km). Takuu kattaa kapasiteetin laskun alle "
                   f"{tk['sailyvyys_pct']} %:n.")
        elif tk.get("voimassa") is False:
            arvo, luokka = "Päättynyt", None
            kuv = f"Takuu on {tk['vuotta']} vuotta tai {fmt(tk['km'], 0)} km, kumpi täyttyy ensin."
        else:
            arvo, luokka = "Ei arvioitu", None
            kuv = (f"Takuu on {tk['vuotta']} vuotta tai {fmt(tk['km'], 0)} km, kumpi täyttyy ensin. "
                   "Voimassaolo lasketaan, kun autolle syötetään käyttöönottopäivä.")
        ar.append({"nimi": "Akkutakuu", "arvo": arvo, "luokka": luokka, "kuvaus": kuv})

    low = res.get("kennot_matala")
    if low:
        lcls = low["luokka"]
        hr = cap.get("heikoin_ryhma") or {}
        jalkeen = "ajon jälkeen" if res.get("tyyppi") in ("ajotesti", "pika_ajo") else "ennen latausta"
        desc = (f"Mitattu levossa {fmt(low.get('soc'))} %:n varauksessa {jalkeen}. Tyhjän lähellä ero on "
                "luonnostaan suurempi, joten arviossa on käytetty jyrkän alueen raja-arvoja.")
        if hr.get("poikkeama_mv", 0) < -low["poikkeama_raja_mv"]:
            desc += f" Pienin jännite ryhmässä {hr['nro']} ({fmt(hr['poikkeama_mv'], 0)} mV mediaanista)."
        ar.append({"nimi": "Jännite-ero matalassa varauksessa", "arvo": f"{fmt(low['ero_mv'], 0)} mV",
                   "luokka": lcls, "kuvaus": desc})

    t = res.get("lampotilat") or {}
    if t.get("min") is not None:
        ok = 15 <= t["min"] and t["max"] <= 35
        ar.append({"nimi": "Akun lämpötila mittauksessa", "arvo": f"{fmt(t['min'])}–{fmt(t['max'])} °C",
                   "luokka": "Hyvä" if ok else "Tyydyttävä",
                   "kuvaus": "Vertailukelpoisella alueella." if ok else
                   "Lämpötila oli suositellun alueen (15–35 °C) ulkopuolella, mikä voi vaikuttaa tulokseen."})

    # Sanallinen yhteenveto
    parts = []
    if soh is not None:
        kwh = summary.get("kapasiteetti_kwh")
        src = f"{merkki_gen(res)} akunhallinnan ilmoittama" if summary.get("kunto_lahde") == "Akunhallinnan arvio" else "mitattu"
        parts.append(f"Akun kapasiteetti on {fmt(soh, 1)} % alkuperäisestä ({src} {fmt(kwh)} kWh, "
                     f"uutena {fmt(ref)} kWh).")
        v = summary.get("vertailu")
        if v:
            parts.append({"Parempi kuin keskimäärin": "Tulos on ajomäärään nähden keskimääräistä parempi.",
                          "Tavanomainen": "Tulos on ajomäärään nähden tavanomainen.",
                          "Heikompi kuin keskimäärin": "Tulos on ajomäärään nähden keskimääräistä heikompi."}[v["arvio"]])
    if cs:
        txt = {"Erinomainen": "osoittaa akun olevan erinomaisessa tasapainossa",
               "Hyvä": "on tavanomaisella tasolla",
               "Tyydyttävä": "on hieman tavanomaista suurempi",
               "Poikkeava": "on selvästi tavanomaista suurempi ja kannattaa tarkistaa"}[cs["luokka"]]
        if cs.get("alue") == "lfp_tasainen" and cs["luokka"] == "Hyvä":
            txt = "on pieni"
        parts.append(f"Kennoryhmien jännite-ero levossa on {fmt(cs['ero_mv'], 0)} mV, mikä {txt}.")
        if cs.get("alue") == "lfp_taysi":
            parts.append("LFP-akun kennojännitteet eroavat täyteen ladattuna luonnostaan enemmän kuin "
                         "keskivarauksella, ja tämä on huomioitu arviossa.")
        elif cs.get("alue") == "lfp_tasainen" and (cs.get("soc") is None or cs["soc"] < LFP_LAHES_TAYSI):
            parts.append("LFP-akun kennojen tasapaino arvioidaan luotettavimmin täyden latauksen jälkeen.")
        if cs["poikkeavat"]:
            if _polled_lohko((res.get("ajoneuvo") or {}).get("alusta")):
                lohkot = sorted({(p["nro"] + 1) // 2 for p in cs["poikkeavat"]})[:6]
                parts.append("Poikkeavia kennoja havaittiin: " + ", ".join(f"lohko {k}" for k in lohkot) + ".")
            else:
                parts.append("Poikkeavia kennoryhmiä havaittiin: " +
                             ", ".join(f"ryhmä {p['nro']}" for p in cs["poikkeavat"][:6]) + ".")
        else:
            parts.append("Täydessä akussa poikkeavia kennoryhmiä ei havaittu." if res.get("kennot_matala")
                         else "Poikkeavia kennoryhmiä ei havaittu.")
    hr = cap.get("heikoin_ryhma")
    low = res.get("kennot_matala") or {}
    if hr and hr["poikkeama_mv"] < -(low.get("poikkeama_raja_mv") or 15):
        if _polled_lohko((res.get("ajoneuvo") or {}).get("alusta")):
            parts.append(f"Lohkon {(hr['nro'] + 1) // 2} {'matalin' if hr['nro'] % 2 else 'korkein'} kenno on "
                         f"matalassa varauksessa {fmt(abs(hr['poikkeama_mv']), 0)} mV muita alempana, mikä viittaa "
                         "muita pienempään kapasiteettiin.")
        else:
            parts.append(f"Kennoryhmä {hr['nro']} on matalassa varauksessa {fmt(abs(hr['poikkeama_mv']), 0)} mV muita "
                         "alempana, mikä viittaa muita pienempään kapasiteettiin.")
    summary["teksti"] = " ".join(parts) if parts else "Mittauksesta ei saatu riittävästi tietoa tuloksen muodostamiseen."
    if soh is not None:
        summary["tulkinta"] = interpretation(soh, cs, cap)
    res["yhteenveto"] = summary


def interpretation(soh, cs, cap) -> str:
    """Selkokielinen tulkinta ostajalle tai omistajalle."""
    if soh >= 90:
        t = "Akku on hyvässä kunnossa. Kapasiteettia on jäljellä lähes yhtä paljon kuin uutena."
    elif soh >= 85:
        t = "Akku on hyvässä kunnossa. Kapasiteetti on alentunut tavanomaisesti käytön myötä."
    elif soh >= 80:
        t = "Akku on käyttökunnossa, mutta kapasiteetti on alentunut selvästi uudesta."
    elif soh >= 70:
        t = "Akun kapasiteetti on alentunut huomattavasti. Toimintamatka on selvästi uutta lyhyempi."
    else:
        t = "Akun kapasiteetti on alle akkutakuun rajan. Akun kunto kannattaa selvittää valtuutetussa huollossa."
    t += f" Toimintamatka on noin {fmt(soh, 0)} % uuden auton toimintamatkasta samoissa olosuhteissa."
    if cs and cs["luokka"] in ("Tyydyttävä", "Poikkeava"):
        t += " Kennoryhmien jännite-ero on tavanomaista suurempi, joten akku kannattaa tarkistaa uudelleen täyden latauksen ja levon jälkeen."
    hr = (cap or {}).get("heikoin_ryhma")
    # Yli 100 mV:n poikkeama tyhjän lähellä viittaa vikaan (julkaistut käytettyjen sähköautojen akkutestit)
    if hr and hr.get("poikkeama_mv", 0) < -100:
        t += f" Kennoryhmä {hr['nro']} poikkeaa muista matalassa varauksessa, ja sen kehitystä kannattaa seurata seuraavissa mittauksissa."
    return t


# ----------------------------------------------------------------------
def _kennoerot_raakadatasta(polku, kayra: list) -> list:
    """Pikalatauskäyrän kennoryhmien jännite-erot puretaan uudelleen raakadatasta nykyisellä purulla. Vanhemmat versiot
    hyväksyivät katkenneita viestejä, jolloin yksittäinen väärä kennoarvo saattoi näkyä suurena jännite-erona."""
    import gzip  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415
    from .decoder import TeslaDecoder  # noqa: PLC0415
    if not polku or not Path(polku).exists() or not kayra:
        return kayra
    try:
        dec, out, k = TeslaDecoder(), [list(c) for c in kayra], 0
        with gzip.open(polku, "rt", encoding="ascii") as f:
            for line in f:
                if line.startswith("#"):
                    continue
                osat = line.strip().split(";")
                if len(osat) != 3:
                    continue
                t = float(osat[0])
                while k < len(out) and t > out[k][0]:
                    st = dec.state
                    br = [v for n, v in st.bricks.items() if v and n <= (st.brick_count or 999)]
                    out[k][4] = round((max(br) - min(br)) * 1000, 1) if br else None
                    k += 1
                if k >= len(out):
                    break
                dec.feed(t, int(osat[1], 16), bytes.fromhex(osat[2]))
        if k < len(out) - 1:
            return kayra                      # raakadata ei kata käyrää
        for c in out[k:]:
            br = [v for n, v in dec.state.bricks.items() if v and n <= (dec.state.brick_count or 999)]
            c[4] = round((max(br) - min(br)) * 1000, 1) if br else None
        return out
    except (OSError, ValueError, EOFError):
        return kayra


def _lepokennot_raakadatasta(polku, ikkunat: dict) -> dict:
    """Levon kennoryhmäjännitteet puretaan uudelleen raakadatasta (Tesla): vain levon aikana (virta alle 20 A)
    luetut arvot, kunkin ryhmän levon jälkimmäisen puoliskon keskiarvo. Vanhemmat versiot ottivat levon kennokuvaan
    myös ennen lepoa luettuja arvoja, jos auto ei ehtinyt lähettää ryhmää levossa uudelleen.
    ikkunat: kennokuvan nimi -> (levon alku, loppu). Palauttaa nimi -> jännitteet."""
    import gzip  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415
    from .decoder import TeslaDecoder  # noqa: PLC0415
    if not polku or not Path(polku).exists() or not ikkunat:
        return {}
    luetut = {nimi: {} for nimi in ikkunat}

    def kuuntelija(t, k, v, i):
        if i is None or abs(i) >= 20:
            return
        for nimi, (a, b) in ikkunat.items():
            if a <= t <= b:
                luetut[nimi].setdefault(k, []).append((t, v))

    try:
        dec = TeslaDecoder()
        dec.add_brick_listener(kuuntelija)
        loppu = max(b for _, b in ikkunat.values())
        with gzip.open(polku, "rt", encoding="ascii") as f:
            for line in f:
                if line.startswith("#"):
                    continue
                osat = line.strip().split(";")
                if len(osat) != 3:
                    continue
                t = float(osat[0])
                if t > loppu:
                    break
                dec.feed(t, int(osat[1], 16), bytes.fromhex(osat[2]))
    except (OSError, ValueError, EOFError):
        return {}
    n = dec.state.brick_count
    if not n:
        return {}
    out = {}
    for nimi, (a, b) in ikkunat.items():
        puoli = a + (b - a) / 2
        arvot = []
        for k in range(1, n + 1):
            lst = luetut[nimi].get(k, [])
            myoh = [v for tt, v in lst if tt >= puoli]
            arvot.append(sum(myoh) / len(myoh) if myoh else (lst[-1][1] if lst else None))
        out[nimi] = arvot
    return out


def _lepoikkunat(storage, tid: int, meta: dict) -> dict:
    """Ajotestin lepojen aikaikkunat kennokuville, jotka on tallennettu ennen levon arvojen rajausta."""
    m = meta.get("merkinnat") or {}
    snaps = storage.snapshots(tid)
    out = {}
    for merkki, nimet in (("ajo_alku", ("ajo_alku",)), ("ajo_loppu", ("lepo_alku", "loppu"))):
        mk, s = m.get(merkki) or {}, _snap(snaps, *nimet)
        lepo_s = (mk.get("tasaantuminen") or {}).get("lepo_s")
        if s and not s["data"].get("kennot_levosta") and mk.get("t") and lepo_s and lepo_s > 0:
            out[s["nimi"]] = (mk["t"] - lepo_s, mk["t"])
    return out


def reanalyze(storage, tid: int) -> dict:
    """Laskee valmiin mittauksen tuloksen uudelleen tämän version laskennalla samasta tallennetusta datasta.
    Mittausdata ei muutu; aiemman laskennan versio ja kunto jäävät talteen raporttia varten."""
    t = storage.test(tid)
    old = (t or {}).get("tulos") or {}
    meta = old.get("meta")
    if not t or t.get("tila") != "valmis" or not meta:
        raise ValueError("Mittauksesta ei ole valmista tulosta, jota voisi laskea uudelleen.")
    if meta.get("kayra") and (old.get("ajoneuvo") or {}).get("alusta") in ("m3", "sx"):
        meta = {**meta, "kayra": _kennoerot_raakadatasta(t.get("raakadata"), meta["kayra"])}
    if (old.get("ajoneuvo") or {}).get("alusta") in ("m3", "sx") and t.get("tyyppi") in ("ajotesti", "pika_ajo"):
        korjatut = _lepokennot_raakadatasta(t.get("raakadata"), _lepoikkunat(storage, tid, meta))
        if korjatut:
            meta = {**meta, "lepokennot": korjatut}
    res = analyze_test(storage, tid, meta)
    res["mittausversio"] = old.get("mittausversio") or old.get("versio")
    if old.get("versio") != VERSIO or old.get("aiempi_laskenta"):
        prev = old.get("aiempi_laskenta") or {"versio": old.get("versio"),
                                               "kunto_pct": (old.get("yhteenveto") or {}).get("kunto_pct")}
        res["aiempi_laskenta"] = prev
    if old.get("osa_testista"):
        res["osa_testista"] = old["osa_testista"]
    storage.update_test(tid, tulos=res)
    return res


OSAT = {"kapasiteetti": ("kapasiteetti", "Kapasiteettimittaus"), "ajotesti": ("purku", "Ajotesti")}


def split_full_test(storage, tid: int) -> list[dict]:
    """Jakaa valmiin täyden akkutestin erillisiksi mittauksiksi: kapasiteettimittaus (lataus) ja
    ajotesti (purku). Kumpikin saa oman raportin samasta mittausdatasta."""
    t = storage.test(tid)
    res = (t or {}).get("tulos") or {}
    if not t or t.get("tyyppi") != "taysi" or t.get("tila") != "valmis" or not res.get("meta"):
        raise ValueError("Vain valmiin täyden akkutestin voi jakaa osiin.")
    meta = res["meta"]
    m = meta.get("merkinnat", {})
    t0, t1 = meta.get("t_alku"), meta.get("t_loppu")
    t_ajo_loppu = (m.get("ajo_loppu") or {}).get("t")
    t_lepo = (m.get("lepo_alku") or {}).get("t") or (m.get("lataus_alku") or {}).get("t")
    # Kummankin osan näytteet ja kesto rajataan omaan jaksoonsa: ajotesti ajon alusta ajon jälkeisen
    # levon loppuun, kapasiteettimittaus ajon lopusta latauksen jälkeisen levon loppuun.
    jaksot = {"ajotesti": (t0, t_lepo or t1), "kapasiteetti": (t_ajo_loppu or t0, t1)}
    out = []
    for tyyppi, (key, nimi) in OSAT.items():
        if not (res.get(key) or {}).get("valmis"):
            out.append({"tyyppi": tyyppi, "nimi": nimi, "id": None, "syy": f"{nimi} ei valmistunut täydessä testissä."})
            continue
        lis = (t.get("lisatiedot") or "").strip()
        a, b = jaksot[tyyppi]
        rng = (a - 1, b + 1) if (a is not None and b is not None) else None
        new = storage.copy_test(tid, tyyppi, (lis + "\n" if lis else "") + f"{nimi}, osa täyttä akkutestiä nro {tid}.",
                                t_range=rng)
        sub = dict(meta)
        if rng:
            sub["t_alku"], sub["t_loppu"] = a, b
        r = analyze_test(storage, new, sub)
        r["mittausversio"] = res.get("mittausversio") or res.get("versio")
        r["osa_testista"] = tid
        storage.update_test(new, tulos=r)
        pt = r.get("paatulos") or {}
        out.append({"tyyppi": tyyppi, "nimi": nimi, "id": new, "valmis": bool(pt.get("valmis")),
                    "kunto_pct": (r.get("yhteenveto") or {}).get("kunto_pct")})
    return out


def learn_vehicle(storage, tid: int, res: dict):
    test = storage.test(tid)
    vid = test["vehicle_id"]
    v = storage.vehicle(vid)
    if not v:
        return
    upd = {}
    veh = res.get("ajoneuvo", {})
    if not v.get("vin") and veh.get("vin"):
        upd["vin"] = veh["vin"]
    if veh.get("malli_id") and v.get("malli_id") != veh["malli_id"] and veh.get("tunnistus") != ["valittu käsin"]:
        upd["malli_id"] = veh["malli_id"]
    if not v.get("vuosimalli") and (veh.get("vin_tiedot") or {}).get("vuosimalli"):
        upd["vuosimalli"] = veh["vin_tiedot"]["vuosimalli"]
    if upd:
        storage.update_vehicle(vid, upd)
    learned = {
        "kennoryhmat": veh.get("kennoryhmat"),
        "energiamuoto": (res.get("bms") or {}).get("energiamuoto"),
        "kemia": veh.get("kemia"),
        "alusta": veh.get("alusta"),
        "viimeisin_kunto_pct": (res.get("yhteenveto") or {}).get("kunto_pct"),
        "viimeisin_mittaus": tid,
    }
    if res["viite"]["lahde"] == "Auton akunhallinta":
        learned["bol_kwh"] = res["viite"]["kwh"]
    storage.learn(vid, learned)
