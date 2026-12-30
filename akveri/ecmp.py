"""Stellantis e-CMP: Peugeot e-208 ja e-2008, Opel Corsa-e ja Mokka-e, Citroën ë-C4 ja ë-C4 X, DS 3 E-Tense.

Akun tiedot luetaan kyselyinä akunhallinnalta (BMS, osoite 6B4, vastaus 694; 11-bittiset tunnisteet, 500 kbit/s,
OBD-protokolla 6, palvelu 22). Monikehyksisten vastausten vuonohjaus lähetetään akunhallinnalle (6B4), ei
oletusosoitteeseen; sovitin asettaa sen kyselyosoitteen mukaan (sources.PolledSource).

Kyselyt ja skaalaukset perustuvat avoimiin lähteisiin, joissa ne on tarkistettu oikeista autoista tallennetuista
vastauksista: OBDb:n Peugeot e-208 -signaalit tallennettuine vastauksineen (vuosimallit 2020 ja 2022) sekä WiCAN-
laitteen Opel Mokka-e- ja Peugeot e-208 -profiilit.

Vastausten arvot (tavut kyselyn tunnisteen jälkeen, iso tavujärjestys):
    22 D815  akun jännite: / 16 V
    22 D816  virta: 32-bittinen / 64 − 1200 A (suunta päätellään varaustilan muutoksesta, ks. alla)
    22 D410  varaustila (kalibroitu): / 512 %
    22 D860  akunhallinnan kuntoarvio: tavut 1–2 / 16 % (voi olla yli 100 %; käytetään enintään 100 %)
    22 D865  akun energia: / 64 kWh
    22 D440  kennojännitteet: 120 paikkaa × 16 bittiä, mV (e-CMP 50 kWh: 108 kennoa, loput nollia)
    22 D817 / D87D  korkein / matalin moduulilämpötila: − 40 °C
    22 D49C  mittarilukema: 32-bittinen / 1024 km
    Valmistenumero: OBD-palvelu 09 02 yleiskyselynä.

Virran suunnalle lähteet eivät anna yksiselitteistä tietoa, joten suunta päätellään kuten Nissan Leafissa:
kun varaustila on muuttunut vähintään 0,5 %-yksikköä ja virtaa on kulkenut vähintään 0,2 Ah, purkuvirran suunta
lukitaan. Ennen lukitusta käytetään tallennetuista vastauksista päätettyä suuntaa (positiivinen raaka-arvo = lataus).

Elinkaaren energialaskureita ei ole, joten kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana.
Kennojännitteet ilmoitetaan 1 mV:n tarkkuudella, joten itsepurkaustesti on mahdollinen (seisonta vähintään 12 h).
Akunhallinnan kuntoarvio on oikeissa autoissa laskenut käytössä (93–96 %), eikä se ole jäänyt 100 %:iin.
"""
from __future__ import annotations

import re

PLATFORM = "ecmp"
NIMI = "Stellantis e-CMP"
MERKIT = ("Peugeot", "Opel", "Citroën", "DS")
BMS = "6B4"
OBD = "7DF"                            # yleiskysely (valmistenumero)

_B = 0xEC0000                          # virtuaalitunnisteiden alue
E_V = _B + 0xD815
E_I = _B + 0xD816
E_SOC = _B + 0xD410
E_SOH = _B + 0xD860
E_ENERGY = _B + 0xD865
E_CELLS = _B + 0xD440
E_TMAX = _B + 0xD817
E_TMIN = _B + 0xD87D
E_ODO = _B + 0xD49C
E_VIN = _B + 0x0902
MAX_CELLS = 120                        # kennopaikkoja vastauksessa

KUNTO_TUNNISTEET = (E_SOH,)
TUNNISTEET = [E_V, E_I, E_SOC, E_CELLS, E_TMAX, E_TMIN, E_SOH, E_ENERGY, E_ODO, E_VIN]
PAKOLLISET = [E_V, E_I, E_SOC, E_CELLS]
KUVAUS = {
    E_V: "Akun jännite", E_I: "Akun virta", E_SOC: "Varaustila", E_CELLS: "Kennojännitteet",
    E_TMAX: "Korkein lämpötila", E_TMIN: "Matalin lämpötila", E_SOH: "Akunhallinnan kuntoarvio",
    E_ENERGY: "Akun energia", E_ODO: "Mittarilukema", E_VIN: "Valmistenumero",
}
NAYTTO = {E_V: "BMS 22D815", E_I: "BMS 22D816", E_SOC: "BMS 22D410", E_CELLS: "BMS 22D440", E_TMAX: "BMS 22D817",
          E_TMIN: "BMS 22D87D", E_SOH: "BMS 22D860", E_ENERGY: "BMS 22D865", E_ODO: "BMS 22D49C", E_VIN: "0902"}

KENNOLUKUTAPA = "Akunhallinta ilmoittaa kaikki kennojännitteet yhdellä vastauksella 1 mV:n tarkkuudella."
RESOLUUTIO_MV = 1.0
ITSEPURKAUS_OK = True
ELINKAARILASKURIT = False
SOH_HUOM = ("{gen} akunhallinta ilmoittaa akun kunnon prosentteina. Akunhallinnan ilmoittama täyden akun energia "
            "on laskettu tästä prosentista ja mallin ilmoitetusta kapasiteetista.")
PROTOKOLLA = "6"                       # ISO 15765-4, 11-bittiset tunnisteet, 500 kbit/s
RX = {BMS: "694", OBD: None}
LAHDE = "avoimiin, oikeista autoista tallennettuihin Stellantis e-CMP -aineistoihin (OBDb ja WiCAN)"
OHJE = {"liitin": "OBD-II-diagnostiikkaliitin",
        "ohje": "Diagnostiikkaliitin on kuljettajan jalkatilassa kojelaudan alla; välikaapelia ei tarvita. Valitse "
                "yhdistettäessä auton merkki ja malli. Akunhallinta vastaa kyselyihin, kun auto on käynnistetty "
                "tai latautuu. Mittauksen lepojaksojen lopussa auto käynnistetään hetkeksi kuten muillakin "
                "merkeillä. Kennojännitteet tulevat yhdellä pitkällä vastauksella, joten lukulaitteen on tuettava "
                "pitkiä monikehyksisiä vastauksia.",
        "varmistettu": False}


def requests_for(model: dict) -> tuple[list, list]:
    core = [(BMS, "22D815", E_V), (BMS, "22D816", E_I)]
    loop = core + [(BMS, "22D440", E_CELLS)] + core + [(BMS, "22D410", E_SOC)] + core + [
        (BMS, "22D817", E_TMAX), (BMS, "22D87D", E_TMIN)]
    rare = [(OBD, "0902", E_VIN), (BMS, "22D49C", E_ODO), (BMS, "22D860", E_SOH), (BMS, "22D865", E_ENERGY)]
    return loop, rare


def decoder_opts(model: dict) -> dict:
    return {"cells": model.get("sarjakennot"), "ref_kwh": model["viite_kwh"], "malli_id": model["id"]}


def simulator(model: dict, **opts):
    from .simulator import EcmpSimulator
    return EcmpSimulator(model=model, **opts)


# ----------------------------------------------------------------------
def _u(d):
    return int.from_bytes(bytes(d), "big")


def _emit(dec, t):
    st = dec.state
    if st.pack_v is not None and st.pack_i is not None:
        for fn in list(dec._hv_listeners):
            dec._pending.append((fn, (t, st.pack_v, st.pack_i)))


def _learn_sign(dec, t, raw_i):
    """Purkuvirran suunta päätellään varaustilan muutoksesta (ks. moduulin kuvaus)."""
    hk = dec.hk
    if hk.get("sign_locked"):
        return
    soc = dec.state.soc_avg
    last = hk.get("_sl_t")
    hk["_sl_t"] = t
    if last is None or soc is None or hk.get("_sl_soc0") is None:
        hk["_sl_soc0"], hk["_sl_ah"] = soc, 0.0
        return
    dt = t - last
    if 0 < dt < 30:
        hk["_sl_ah"] = hk.get("_sl_ah", 0.0) + raw_i * dt / 3600
    dsoc = soc - hk["_sl_soc0"]
    ah = hk.get("_sl_ah", 0.0)
    if abs(dsoc) >= 0.5 and abs(ah) >= 0.2:
        # varaustila laskee purussa: purun raakavirran etumerkki on sama kuin -ΔSOC:n
        hk["sign"] = 1 if (ah > 0) == (dsoc < 0) else -1
        hk["sign_locked"] = True


def _v(dec, t, d):
    if len(d) >= 2:
        v = _u(d[:2]) / 16
        if 150.0 < v < 500.0:
            dec.state.pack_v = v


def _i(dec, t, d):
    if len(d) >= 4:
        raw = _u(d[:4]) / 64 - 1200
        if -1200 < raw < 1200:
            _learn_sign(dec, t, raw)
            i = raw * dec.hk.get("sign", -1)        # AKVERIn tiedoissa positiivinen = purku
            st = dec.state
            st.pack_i = i
            st.power_state = "lataus" if i < -1.0 and dec.hk.get("sign_locked") else None
            _emit(dec, t)


def _soc(dec, t, d):
    if len(d) >= 2:
        soc = _u(d[:2]) / 512
        if 0 <= soc <= 100:
            st = dec.state
            st.soc_avg = st.soc_min = st.soc_max = soc
            if st.nfp_kwh:
                st.nominal_remaining_kwh = st.nfp_kwh * soc / 100
            _energia_kokoon(dec)


def _temp(which):
    def h(dec, t, d):
        if len(d) >= 1:
            c = d[0] - 40
            if -40 <= c <= 80:
                setattr(dec.state, which, float(c))
    return h


def _cells(dec, t, d):
    """Kaikki kennot yhdellä vastauksella. Nolla tai alueen ulkopuolinen arvo tarkoittaa puuttuvaa kennoa."""
    n_malli = dec.hk.get("cells")
    luettu = 0
    for k in range(min(MAX_CELLS, len(d) // 2)):
        mv = _u(d[2 * k:2 * k + 2])
        if 2000 <= mv <= 4500:
            if n_malli and k + 1 > n_malli:
                # Valitun mallin ylittävä kenno: lasketaan kennomäärän tunnistukseen, mutta ei käytetä ennen korjausta
                dec.hk["_max_kennoja"] = max(dec.hk.get("_max_kennoja", 0), k + 1)
                continue
            dec._brick_value(t, k + 1, mv / 1000)
            luettu = k + 1
    if not luettu:
        return
    dec.hk["_max_kennoja"] = max(dec.hk.get("_max_kennoja", 0), luettu)
    st = dec.state
    havaittu = dec.hk["_max_kennoja"]
    if not n_malli:
        # Valitun mallin kennomäärää ei tunneta (54 kWh): auton ilmoittama määrä käytetään akun koon tarkistukseen
        st.brick_count = havaittu
        if havaittu >= 80:
            dec.hk["cells"] = havaittu
    elif havaittu != n_malli and not dec.hk.get("kennomaara_korjattu"):
        # Autossa on eri määrä kennoja kuin valitussa mallissa (50 / 54 kWh): määrä korjataan autosta
        dec.hk["kennomaara_valittu"] = n_malli
        dec.hk["cells"] = havaittu
        dec.hk["kennomaara_korjattu"] = True
        for k in [k for k in st.bricks if k > havaittu]:
            del st.bricks[k]
        st.brick_count = havaittu
    else:
        st.brick_count = dec.hk.get("cells") or havaittu
    vals = st.bricks
    if vals:
        hi = max(vals, key=lambda x: vals[x])
        lo = min(vals, key=lambda x: vals[x])
        st.cell_v_max, st.cell_v_max_num = vals[hi], hi
        st.cell_v_min, st.cell_v_min_num = vals[lo], lo


def _set_nfp(dec, kwh):
    st = dec.state
    ref = dec.hk.get("ref_kwh")
    if ref and 0.4 * ref <= kwh <= 1.1 * ref:
        st.bol_kwh = ref
        st.nfp_kwh = kwh
        if st.soc_avg is not None:
            st.nominal_remaining_kwh = kwh * st.soc_avg / 100


def _soh(dec, t, d):
    if len(d) >= 3:
        soh = _u(d[1:3]) / 16
        if 40 <= soh <= 120:
            dec.state.bms_soh_pct = soh
            if dec.hk.get("ref_kwh"):
                _set_nfp(dec, dec.hk["ref_kwh"] * min(soh, 100.0) / 100)


def _energy(dec, t, d):
    if len(d) >= 2:
        kwh = _u(d[:2]) / 64
        if 0 <= kwh <= 100:
            dec.hk["energia_jaljella_kwh"] = kwh
            _energia_kokoon(dec)


def _energia_kokoon(dec):
    """Täyden akun energia jäljellä olevasta energiasta ja varaustilasta. Tallennetaan vain kehitysaineistoon:
    tallennetussa aineistossa (50 kWh:n akku) arvo jäi selvästi akunhallinnan kuntoarviota pienemmäksi, joten kentän
    suhdetta brutto- tai nettokapasiteettiin ei tunneta. Akun koko (50 / 54 kWh) ratkaistaan kennomäärästä ja
    valmistenumeron vuosimallista, ei tästä arvosta."""
    e, soc = dec.hk.get("energia_jaljella_kwh"), dec.state.soc_avg
    if e is not None and soc and soc >= 30:
        dec.hk["energia_taysi_kwh"] = e / (soc / 100)


def _odo(dec, t, d):
    if len(d) >= 4:
        km = _u(d[:4]) / 1024
        if 0 < km < 2_000_000:
            dec.state.odometer_km = float(round(km))


def _vin(dec, t, d):
    txt = bytes(b if 0x30 <= b <= 0x5A else 0x20 for b in d).decode("ascii", "ignore")
    m = re.search(r"[A-HJ-NPR-Z0-9]{17}", txt)
    if m:
        dec.state.vin = m.group(0)


HANDLERS = {E_V: _v, E_I: _i, E_SOC: _soc, E_CELLS: _cells, E_TMAX: _temp("temp_max"), E_TMIN: _temp("temp_min"),
            E_SOH: _soh, E_ENERGY: _energy, E_ODO: _odo, E_VIN: _vin}


# ----------------------------------------------------------------------
def encode(cid: int, **kw) -> bytes:
    """Vastausten tavut (esittelytila ja testit)."""
    if cid == E_V:
        return round(kw["v"] * 16).to_bytes(2, "big")
    if cid == E_I:
        # kw["i"] AKVERIn suunnassa (positiivinen = purku); raaka-arvo = i × sign (oletus: positiivinen = lataus)
        raw = kw["i"] * kw.get("sign", -1)
        return round((raw + 1200) * 64).to_bytes(4, "big")
    if cid == E_SOC:
        return round(kw["soc"] * 512).to_bytes(2, "big")
    if cid == E_SOH:
        return b"\x00" + round(kw["soh"] * 16).to_bytes(2, "big")
    if cid == E_ENERGY:
        return round(kw["kwh"] * 64).to_bytes(2, "big")
    if cid == E_CELLS:
        vs = list(kw["volts"])[:MAX_CELLS]
        vs += [None] * (MAX_CELLS - len(vs))
        return b"".join((round(v * 1000) if v else 0).to_bytes(2, "big") for v in vs)
    if cid in (E_TMAX, E_TMIN):
        return bytes([max(0, min(255, round(kw["c"] + 40)))])
    if cid == E_ODO:
        return round(kw["km"] * 1024).to_bytes(4, "big")
    if cid == E_VIN:
        return b"\x01" + kw["vin"].encode("ascii")
    raise ValueError(cid)
