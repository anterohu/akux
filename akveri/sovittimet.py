"""Lukulaitteet (OBD-sovittimet): tunnistus vastauksista, tuki ja Bluetooth-nimien esivalinta.

Sovitin tunnistetaan aina sen omista vastauksista (ATI, AT@1, STI, STDI) ja siitä, hyväksyykö se STN-piirin
suodatuskomennot. Bluetooth-nimi on vain vihje: halpa kopio voi kutsua itseään miksi tahansa.

Tuki:
- varmistettu: mittauksia on tehty oikeilla autoilla (OBDLink EX). Palvelin voi lisätä listaan malleja (hallinta).
- kokeellinen: sovitin toimii periaatteessa samoilla komennoilla, mutta sillä ei ole vielä mitattu oikeita autoja.
  Tiedonsiirron laatu tarkistetaan ennen mittausta ja koko mittauksen ajan (laatu.py), joten heikko sovitin ei pääse
  mittaamaan eikä vääristä tulosta.
"""
from __future__ import annotations

import re

VARMISTETUT = ("obdlink-ex",)

# avain: (näyttönimi, perhe). Perhe: stn = STN-piirin komennot ja suodatus, elm = ELM327-komennot.
MALLIT = {
    "obdlink-ex": ("OBDLink EX", "stn"),
    "obdlink-sx": ("OBDLink SX", "stn"),
    "obdlink-mxplus": ("OBDLink MX+", "stn"),
    "obdlink-mx": ("OBDLink MX", "stn"),
    "obdlink-lx": ("OBDLink LX", "stn"),
    "obdlink-cx": ("OBDLink CX", "stn"),
    "obdlink": ("OBDLink", "stn"),
    "vlinker-fs": ("Vgate vLinker FS", "stn"),
    "vlinker-mc": ("Vgate vLinker MC", "stn"),
    "vlinker-fd": ("Vgate vLinker FD", "stn"),
    "vlinker-ms": ("Vgate vLinker MS", "stn"),
    "vlinker-bm": ("Vgate vLinker BM", "stn"),
    "vlinker": ("Vgate vLinker", "stn"),
    "stn": ("STN-yhteensopiva sovitin", "stn"),
    "els27": ("ELS27", "elm"),
    "elm327": ("ELM327-yhteensopiva sovitin", "elm"),
}
# Piirin tunnus (STI) -> OBDLink-malli, kun laite ei kerro nimeään (STDI puuttuu vanhoista ohjelmistoista)
STN_PIIRIT = {"STN1130": "obdlink-sx", "STN1150": "obdlink-mx", "STN1151": "obdlink-mx", "STN1155": "obdlink-lx",
              "STN2255": "obdlink-mxplus", "STN2232": "obdlink-ex"}
_OBDLINK_MALLIT = (("MX+", "obdlink-mxplus"), ("MXPLUS", "obdlink-mxplus"), ("EX", "obdlink-ex"), ("SX", "obdlink-sx"),
                   ("LX", "obdlink-lx"), ("CX", "obdlink-cx"), ("MX", "obdlink-mx"))
_VLINKER_MALLIT = ("FS", "MC", "FD", "MS", "BM")

# Bluetooth-laitteet, jotka näytetään sovitinlistalla. Muut paritetut laitteet (kuulokkeet, auto, kello) eivät näy.
# Android-sovellus antaa kaikki paritetut laitteet, ja suodatus tehdään tässä (android.list_ports).
BT_NIMET = ("OBD", "ELM", "ELS27", "VLINK", "VGATE", "ICAR", "VEEPEAK", "KONNWEI", "KW90", "VIECAR", "LELINK",
            "CARLY", "THINKCAR", "FOXWELL", "ANCEL", "TOPDON", "AUTEL")


def bt_sallittu(nimi: str | None, ble: bool = False) -> bool:
    """Näytetäänkö Bluetooth-laite sovitinlistalla. Nimetön paritettu laite näytetään (nimeä ei saatu luettua).
    Bluetooth Low Energy -haussa näkyy kaikki lähellä oleva, joten nimetön BLE-laite jätetään pois."""
    if not nimi:
        return not ble
    n = nimi.upper().replace(" ", "").replace("-", "")
    return any(k in n for k in BT_NIMET)


def nimesta(nimi: str | None) -> str | None:
    """Arvio mallista laitteen nimen perusteella (vain vihje ennen yhdistämistä)."""
    n = (nimi or "").upper().replace("V-LINK", "VLINK")
    if "OBDLINK" in n:
        for tunnus, avain in _OBDLINK_MALLIT:
            if re.search(r"OBDLINK\s*" + re.escape(tunnus) + r"(?![A-Z+])", n):
                return avain
        return "obdlink"
    if "VLINK" in n:
        m = re.search(r"VLINKER\s*([A-Z]{2})", n)
        return f"vlinker-{m.group(1).lower()}" if m and m.group(1) in _VLINKER_MALLIT else "vlinker"
    if "ELS27" in n:
        return "els27"
    if any(k in n.replace(" ", "").replace("-", "") for k in BT_NIMET):
        return "elm327"
    return None


def tuki(avain: str | None, varmistetut=None) -> str:
    lista = set(VARMISTETUT) | {str(x).lower() for x in (varmistetut or [])}
    return "varmistettu" if avain in lista else "kokeellinen"


def merkinta(avain: str | None, varmistetut=None) -> str:
    """Lyhyt merkintä sovitinlistalle."""
    if avain is None:
        return ""
    if tuki(avain, varmistetut) == "varmistettu":
        return "suositus"
    if avain in ("elm327",):
        return "kokeellinen – halvat kopiot eivät yleensä pysy perässä"
    return "kokeellinen"


def tunnista(vastaukset: dict, laitenimi: str | None = None, st_suodatus: bool | None = None,
             varmistetut=None) -> dict:
    """Sovittimen tunnistus komentojen vastauksista.

    vastaukset: {"ATI": ..., "AT@1": ..., "STI": ..., "STDI": ...}. st_suodatus: hyväksyikö sovitin STN-suodattimen
    (STFAC). Palauttaa avaimen, näyttönimen, perheen, piirin, tuen ja mahdolliset varoitukset.
    """
    def v(k):
        x = str(vastaukset.get(k) or "").strip()
        return "" if ("?" in x or "ERROR" in x.upper()) else x
    ati, at1, sti, stdi = v("ATI"), v("AT@1"), v("STI"), v("STDI")
    kaikki = " ".join((ati, at1, sti, stdi)).upper()
    stn_piiri = re.search(r"STN\d{4}", sti.upper())
    stn = bool(stn_piiri) or "OBDLINK" in (sti + stdi).upper() or bool(st_suodatus)
    varoitukset = []
    avain = None
    if "VLINK" in kaikki:
        m = re.search(r"VLINKER\s*([A-Z]{2})", kaikki)
        avain = f"vlinker-{m.group(1).lower()}" if m and m.group(1) in _VLINKER_MALLIT else "vlinker"
    elif "OBDLINK" in stdi.upper() or "OBDLINK" in sti.upper():
        avain = nimesta(stdi or sti) or "obdlink"
    elif stn_piiri:
        vihje = nimesta(laitenimi)
        if vihje and vihje.startswith("vlinker"):
            # vLinker vastaa STN-komentoihin: laitteen nimi erottaa sen OBDLinkistä
            avain = vihje
        else:
            avain = STN_PIIRIT.get(stn_piiri.group(0)) or "stn"
    elif "ELS27" in kaikki:
        avain = "els27"
    elif stn:
        vihje = nimesta(laitenimi)
        avain = vihje if vihje and vihje.startswith("vlinker") else "stn"
    else:
        avain = "elm327"
    perhe = "stn" if stn else MALLIT.get(avain, ("", "elm"))[1]
    if perhe == "elm" and avain.startswith(("obdlink", "vlinker", "stn")):
        avain = "elm327"
    vihje = nimesta(laitenimi)
    if perhe == "elm" and vihje and vihje.startswith(("obdlink", "vlinker")):
        varoitukset.append("Laitteen nimi viittaa laadukkaaseen sovittimeen, mutta se vastaa kuin tavallinen ELM327. "
                           "Kyseessä voi olla väärennös.")
    piiri = (stn_piiri and sti) or ""
    if not piiri:
        m = re.search(r"(ELM327|ELS27)\s*v?\s*([0-9][0-9.a-z]*)", ati, re.I)
        piiri = f"{m.group(1).upper()} v{m.group(2)}" if m else ati
        if avain.startswith("vlinker"):
            piiri = ""        # vLinker ilmoittaa ELM327-version yhteensopivuuden vuoksi: se ei kerro piiristä mitään
    if avain == "elm327":
        varoitukset.append("Halvat ELM327-kopiot eivät yleensä pysy auton tiedonsiirron tahdissa. AKVERI tarkistaa "
                           "tiedonsiirron ennen mittausta ja keskeyttää mittauksen, jos tiedot eivät tule luotettavasti.")
        if re.search(r"v\s*2\.[1-9]", ati, re.I):
            varoitukset.append("Sovitin ilmoittaa ELM327-version 2.1 tai uudemman. Alkuperäistä piiriä ei ole tehty "
                               "sellaisena, joten kyseessä on kopio.")
    nimi = MALLIT.get(avain, (avain, perhe))[0]
    tila = tuki(avain, varmistetut)
    return {"avain": avain, "nimi": nimi, "perhe": perhe, "piiri": piiri, "tuki": tila,
            "kokeellinen": tila != "varmistettu", "varoitukset": varoitukset,
            "naytto": f"{nimi} ({piiri})" if piiri and piiri.upper() not in nimi.upper() else nimi}


def varmistetut(storage) -> list:
    """Palvelimen ilmoittamat varmistetut sovittimet (hallinta), tallessa asetuksissa."""
    try:
        return list(storage.settings().get("varmistetut_sovittimet") or [])
    except Exception:  # noqa: BLE001
        return []


def usb_vihje(vid: int | None) -> str | None:
    """USB-sarjapiirin valmistaja: FTDI (OBDLink EX ja SX, vLinker FS USB) tai halvoissa kopioissa yleiset piirit."""
    return {0x0403: "ftdi", 0x1A86: "ch340", 0x10C4: "cp210x", 0x067B: "pl2303"}.get(vid or -1)
