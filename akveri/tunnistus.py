"""Auton automaattinen tunnistus (kyselyihin vastaavat merkit).

Kun käyttäjä valitsee Auto-luettelosta "Tunnista automaattisesti", AKVERI kysyy vuorotellen kaikkien tuettujen
alustojen akunhallinnan tunnetun lukukyselyn ja valmistenumeron. Kyselyt ovat samoja pelkkiä lukupyyntöjä, joita
mittauksessakin käytetään, joten kokeilu ei muuta auton asetuksia. Alusta valitaan sen mukaan, mihin kyselyyn auto
vastaa, ja merkki valmistenumerosta. Akun koko tarkistetaan tämän jälkeen autosta (kennomäärä ja energiasisältö,
app.mallitarkistus). Jos sopivia malleja jää useita, mittausta ei aloiteta ennen kuin käyttäjä on valinnut oikean.

Teslaa ei tunnisteta näin: Teslan akunhallinta ei vastaa kyselyihin, vaan lähettää tietonsa itse, ja liitin on eri.
"""
from __future__ import annotations

import time

from . import profiles, vin as vinmod

# Kokeilukyselyt: (osoite, komento, virtuaalitunniste). Tunnisteet ovat tämän moduulin omia.
_T = 0xE10000
K_HK22 = _T + 1          # Hyundai ja Kia: Kona, e-Niro, e-Soul, Niro EV, uudistettu Ioniq Electric, E-GMP
K_HK21 = _T + 2          # Hyundai Ioniq Electric 28 kWh (palvelu 21)
K_EGMP = _T + 3          # E-GMP: neljäs kennosivu on vain E-GMP-autoissa
K_LEAF = _T + 4          # Nissan Leaf
K_MEB = _T + 5           # Volkswagen-konsernin MEB
K_MG_ZS1 = _T + 6        # MG ZS EV 2019–2021
K_MG_7E5 = _T + 7        # MG ZS EV 2022–, MG5 ja MG Marvel R
K_ARIYA = _T + 8         # Nissan Ariya
K_VIN11 = _T + 9         # valmistenumero, 11-bittinen yleiskysely
K_VIN29 = _T + 10        # valmistenumero, 29-bittinen yleiskysely
K_ECMP = _T + 11         # Stellantis e-CMP (Peugeot, Opel, Citroën, DS)
K_BYD = _T + 12          # BYD e-Platform 3.0

KOKEILUT = [
    ("7E4", "220101", K_HK22), ("7E4", "2101", K_HK21), ("7E4", "22010A", K_EGMP),
    ("79B", "2101", K_LEAF),
    ("17FC007B", "221E3B", K_MEB),
    ("781", "22B042", K_MG_ZS1), ("7E5", "22B042", K_MG_7E5),
    ("18DADBF1", "229006", K_ARIYA),
    ("6B4", "22D815", K_ECMP),
    ("7E7", "220008", K_BYD),
    ("7DF", "0902", K_VIN11), ("18DB33F1", "0902", K_VIN29),
]
RX = {"7E4": "7EC", "79B": "7BB", "17FC007B": "17FE007B", "781": "789", "7E5": "7ED", "18DADBF1": "18DAF1DB",
      "6B4": "694", "7E7": "7EF", "7DF": None, "18DB33F1": None}
# Kartoituskyselyt, joihin vastaaminen kertoo tukemattoman alustan: vastaus tallennetaan kehitysaineistoon.
# Uusi kartoituskysely lisätään tähän, kun alustan tukea valmistellaan (e-CMP oli tällainen versioon 1.0.19 asti).
TUKEMATTOMAT: dict = {}
NAYTE_MAX = 512                    # tallennettavan näytevastauksen enimmäispituus (tavua)
KESTO_S = 25.0


def _vin_vastauksesta(data: bytes) -> str | None:
    import re
    txt = bytes(b if 0x30 <= b <= 0x5A else 0x20 for b in data).decode("ascii", "ignore")
    m = re.search(r"[A-HJ-NPR-Z0-9]{17}", txt)
    return m.group(0) if m else None


def paattele(vastanneet: set, vin_txt: str | None) -> dict:
    """Päättelee alustan, kyselyryhmän ja ehdokasmallit vastanneista kyselyistä ja valmistenumerosta."""
    info = vinmod.decode(vin_txt) if vin_txt else {}
    merkki = info.get("merkki") if info.get("kelvollinen") else None
    alusta, ryhmat = None, None
    if K_ARIYA in vastanneet:
        alusta, ryhmat = "ariya", {"ariya"}
    elif K_MEB in vastanneet:
        alusta, ryhmat = "meb", {"meb"}
    elif K_ECMP in vastanneet:
        alusta, ryhmat = "ecmp", {"ecmp"}
    elif K_LEAF in vastanneet:
        alusta, ryhmat = "leaf", None
    elif K_EGMP in vastanneet:
        alusta, ryhmat = "hkmc", {"egmp"}
    elif K_HK21 in vastanneet and K_HK22 not in vastanneet:
        alusta, ryhmat = "hkmc", {"ioniq28"}
    elif K_HK22 in vastanneet:
        alusta, ryhmat = "hkmc", {"kona", "ioniq38"}
    elif K_MG_ZS1 in vastanneet:
        alusta, ryhmat = "mg", {"mg-zs1"}
    elif K_MG_7E5 in vastanneet:
        alusta, ryhmat = "mg", {"mg-zs2", "mg5", "mg-marvel"}
    elif merkki == "MG":
        # MG4:n akunhallinta vastaa vain yleiskyselyyn: muiden MG-osoitteiden vaiettua alusta on MG4
        alusta, ryhmat = "mg", {"mg4"}
    elif K_BYD in vastanneet and merkki in (None, "BYD"):
        # 7E7 on monen merkin ohjainlaitteen osoite: BYD:ksi tulkitaan vain viimeisenä, kun mikään muu alusta ei
        # vastannut eikä valmistenumero kerro muuta merkkiä
        alusta, ryhmat = "byd", {"byd"}
    tukematon = None
    if not alusta:
        tukematon = next((nimi for k, nimi in TUKEMATTOMAT.items() if k in vastanneet), None)
    ehdokkaat = []
    if alusta:
        for m in profiles.models():
            if m.get("alusta") != alusta:
                continue
            if ryhmat and m.get("kyselyryhma") not in ryhmat:
                continue
            if merkki and m.get("merkki") != merkki:
                continue
            vm = info.get("vuosimalli")
            if vm and m.get("vuodet") and vm not in m["vuodet"]:
                continue
            ehdokkaat.append(m["id"])
    return {"alusta": alusta, "merkki": merkki, "vin": vin_txt, "ehdokkaat": ehdokkaat, "tukematon": tukematon,
            "vuosimalli": info.get("vuosimalli")}


def kokeile(port: str, baud: int | None = None, kesto_s: float = KESTO_S, laitenimi=None) -> dict:
    """Kysyy kokeilukyselyt autolta ja palauttaa päättelyn tuloksen sekä kyselytilaston kehitysaineistoon."""
    from .sources import PolledSource
    vastanneet: set = set()
    vin_box: list = []

    naytteet: dict = {}

    def cb(t, cid, data):
        vastanneet.add(cid)
        if cid not in (K_VIN11, K_VIN29) and cid not in naytteet:
            naytteet[cid] = bytes(data[:NAYTE_MAX]).hex().upper()
        if cid in (K_VIN11, K_VIN29) and not vin_box:
            v = _vin_vastauksesta(data)
            if v:
                vin_box.append(v)

    src = PolledSource(port, baud, loop=list(KOKEILUT), rare=[], rx=RX, protocol="7", laitenimi=laitenimi)
    src.hiljainen_s = 1e9                  # tunnistuksen aikana ei harvenneta
    src.start(cb)
    loppu = time.time() + kesto_s
    try:
        while time.time() < loppu:
            akku = {K_ARIYA, K_MEB, K_LEAF, K_HK22, K_HK21, K_MG_ZS1, K_MG_7E5}
            # Valmis, kun jokin akunhallinta ja valmistenumero ovat vastanneet ja kaikki kokeilut on kysytty kahdesti
            tilasto = src.kyselytilasto
            kysytty = all(sum((tilasto.get(c) or [0, 0])[:2]) >= 2 for _, _, c in KOKEILUT)
            if kysytty and (vastanneet & akku) and vin_box:
                break
            if src.error and not src.running:
                break
            time.sleep(0.2)
    finally:
        tilasto = {hex(c): list(v) for c, v in dict(src.kyselytilasto).items()}
        info = dict(src.info or {})
        virhe = str(src.error or "")
        src.stop()
        # Bluetooth-lukulaite ehtii vapauttaa yhteyden ennen kuin mittauksen lukija avaa sen uudelleen
        time.sleep(1.0)
    tulos = paattele(vastanneet, vin_box[0] if vin_box else None)
    tulos["kyselyt"] = tilasto
    tulos["naytteet"] = {hex(c): v for c, v in naytteet.items()}
    tulos["sovitin"] = info
    # Kehitysaineistoon: miksi tunnistus ei onnistunut, jos lukulaite ei avannut yhteyttä
    tulos["virhe"] = virhe
    tulos["portti"] = port
    tulos["laitenimi"] = laitenimi or ""
    return tulos


TESLA_KUUNTELU_S = 4.0


def kuuntele_tesla(port: str, baud: int | None = None, kesto_s: float = TESLA_KUUNTELU_S, laitenimi=None) -> dict:
    """Tesla ei vastaa kyselyihin, vaan lähettää akun tiedot väylälle itse. Lyhyt kuuntelu (ei lähetä autolle mitään)
    kertoo, onko auto Tesla: vähintään kolme Teslan akkuviestiä, jotka toistuvat. Näin automaattinen tunnistus kattaa
    kaikki merkit samalla tavalla."""
    from .decoder import M3_TUNNISTEET, SX_TUNNISTEET  # noqa: PLC0415
    from .sources import ObdLinkSource  # noqa: PLC0415
    maarat: dict = {}

    def cb(t, cid, data):
        maarat[cid] = maarat.get(cid, 0) + 1

    src = ObdLinkSource(port, baud, laitenimi=laitenimi)
    src.start(cb)
    loppu = time.time() + kesto_s + 6.0          # lukulaitteen avaaminen ja alustus mukaan
    alkoi = None
    try:
        while time.time() < loppu:
            if alkoi is None and getattr(src, "status", "") == "Kuunnellaan väylää":
                alkoi = time.time()
                loppu = alkoi + kesto_s
            if src.error and not src.running:
                break
            m3 = [c for c in M3_TUNNISTEET if maarat.get(c, 0) >= 2]
            sx = [c for c in SX_TUNNISTEET if maarat.get(c, 0) >= 2]
            if len(m3) >= 3 or len(sx) >= 3:
                break
            time.sleep(0.2)
    finally:
        virhe = str(src.error or "")
        src.stop()
        time.sleep(1.0)
    m3 = [c for c in M3_TUNNISTEET if maarat.get(c, 0) >= 2]
    sx = [c for c in SX_TUNNISTEET if maarat.get(c, 0) >= 2]
    return {"tesla": len(m3) >= 3 or len(sx) >= 3, "viesteja": sum(maarat.values()),
            "tesla_viesteja": len(set(m3) | set(sx)), "virhe": virhe}
