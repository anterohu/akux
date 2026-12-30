"""Nissan Ariya (2022–), 63 ja 87 kWh.

Akun tiedot luetaan kyselyinä akunhallinnalta (osoite 18DADBF1, vastaus 18DAF1DB; 29-bittiset tunnisteet,
500 kbit/s, OBD-protokolla 7, palvelu 22). Kyselyt ja skaalaukset perustuvat avoimeen open-ariya-aineistoon
(github.com/natwilson/open-ariya, REFERENCE.md), jossa ne on varmistettu oikeasta autosta tallennetulla aineistolla.

Vastausten arvot (tavut kyselyn tunnisteen jälkeen, iso tavujärjestys):
    22 9006  akun jännite: etumerkillinen / 1024 V
    22 9284  virta: −(etumerkillinen) / 1000 A, positiivinen = purku
    22 9002  varaustila (kuten mittaristossa): / 100 %
    22 9003  akunhallinnan kuntoarvio (SOH): / 100 % (sisältää ikälaskennan)
    22 91C8  jäljellä oleva energia: / 1000 kWh
    22 9013 / 9014  matalin / korkein akun lämpötila: / 16 − 40 °C
    22 9021–903F, 9041–905F, 9061–907F, 9081–9083  kennot 1–96: / 1024 V
    22 925F  mittarilukema: / 100 km
    Valmistenumero: OBD-palvelu 09 02 yleiskyselynä.

Akunhallinta vastaa auton kaikissa tiloissa. Auto nukahtaa noin 45 sekunnin kuluttua viimeisestä kyselystä, kun se
on sammutettu, ja jokainen kysely herättää sen. Ensimmäinen vastaus herätyksen jälkeen voi olla virheellinen (nollia,
vanhoja arvoja tai väärä kuvio), joten herätyksen jälkeiset ensimmäiset vastaukset hylätään.

Elinkaaren energialaskureita ei ole, joten kapasiteettimittaus perustuu jännitteen ja virran mittaukseen eikä
kapasiteettimittausta voi tallentaa tauolle latauksen aikana.
"""
from __future__ import annotations

import re

PLATFORM = "ariya"
NIMI = "Nissan Ariya"
MERKIT = ("Nissan",)
BMS = "18DADBF1"
OBD = "18DB33F1"                       # yleiskysely (valmistenumero)

_B = 0xA10000                          # virtuaalitunnisteiden alue
A_V = _B + 0x9006
A_I = _B + 0x9284
A_SOC = _B + 0x9002
A_SOH = _B + 0x9003
A_ENERGY = _B + 0x91C8
A_TMIN = _B + 0x9013
A_TMAX = _B + 0x9014
A_ODO = _B + 0x925F
A_VIN = _B + 0x0902
A_CELL0 = _B + 0x20000                 # kenno 1; kenno k = A_CELL0 + k - 1
MAX_CELLS = 96
# Kennojen kyselytunnisteet: 9021–903F, 9041–905F, 9061–907F ja 9081–9083 (ei 9040, 9060, 9080)
CELL_DID = ([0x9021 + j for j in range(31)] + [0x9041 + j for j in range(31)] + [0x9061 + j for j in range(31)]
            + [0x9081, 0x9082, 0x9083])
assert len(CELL_DID) == MAX_CELLS

KUNTO_TUNNISTEET = (A_SOH,)
# Kuntoarvio sisältää ikälaskennan ja on omistajien mukaan pysynyt uusissa autoissa lähes 100 %:ssa: lähes 100 %:n
# lukemaa ei käytetä kuntona, vaan kunto mitataan.
SOH_JUMISSA_YLI = 99.5
SOH_HUOM = ("{gen} akunhallinnan kuntoarvio sisältää ikään perustuvan laskennan. Akun kunto on akunhallinnan arvio, "
            "ei mitattu. Tarkin kunto saadaan kapasiteettimittauksella tai täydellä akkutestillä.")
TUNNISTEET = [A_V, A_I, A_SOC, A_TMIN, A_TMAX, A_CELL0, A_SOH, A_ENERGY, A_ODO, A_VIN]
PAKOLLISET = [A_V, A_I, A_SOC, A_CELL0]
KUVAUS = {
    A_V: "Akun jännite", A_I: "Akun virta", A_SOC: "Varaustila", A_TMIN: "Matalin lämpötila",
    A_TMAX: "Korkein lämpötila", A_CELL0: "Kennojännitteet", A_SOH: "Akunhallinnan kuntoarvio",
    A_ENERGY: "Jäljellä oleva energia", A_ODO: "Mittarilukema", A_VIN: "Valmistenumero",
}
NAYTTO = {A_V: "BMS 229006", A_I: "BMS 229284", A_SOC: "BMS 229002", A_TMIN: "BMS 229013", A_TMAX: "BMS 229014",
          A_CELL0: "BMS 229021–", A_SOH: "BMS 229003", A_ENERGY: "BMS 2291C8", A_ODO: "BMS 22925F", A_VIN: "0902"}

RESOLUUTIO_MV = 1.0
ITSEPURKAUS_OK = True
ITSEPURKAUS_MIN_H = 12.0                # 1 mV:n portaat: seisonta vähintään 12 h (recorder.itsepurkaus_tunnit)
ELINKAARILASKURIT = False
PROTOKOLLA = "7"                       # ISO 15765-4, 29-bittiset tunnisteet, 500 kbit/s
RX = {BMS: "18DAF1DB", OBD: None}
LAHDE = "avoimeen open-ariya-aineistoon"
OHJE = {"liitin": "OBD-II-diagnostiikkaliitin",
        "ohje": "Diagnostiikkaliitin on kuljettajan jalkatilassa kojelaudan alla; välikaapelia ei tarvita. Valitse "
                "yhdistettäessä auton malli ja akun koko. Akunhallinta vastaa myös auton ollessa sammutettuna. "
                "Mittauksen lepojaksojen lopussa auto käynnistetään hetkeksi kuten muillakin merkeillä.",
        "varmistettu": False}
HERATYS_S = 30.0                       # tauko, jonka jälkeen auto on nukkunut
HERATYS_HYLKAYS_S = 4.0                # herätyksen jälkeen hylätään näin pitkän ajan vastaukset


def requests_for(model: dict) -> tuple[list, list]:
    core = [(BMS, "229006", A_V), (BMS, "229284", A_I)]
    loop = []
    for k0 in range(0, MAX_CELLS, 8):
        loop += core
        loop += [(BMS, f"22{CELL_DID[k]:04X}", A_CELL0 + k) for k in range(k0, min(k0 + 8, MAX_CELLS))]
    loop += core + [(BMS, "229002", A_SOC), (BMS, "229013", A_TMIN), (BMS, "229014", A_TMAX)]
    rare = [(OBD, "0902", A_VIN), (BMS, "22925F", A_ODO), (BMS, "229003", A_SOH), (BMS, "2291C8", A_ENERGY)]
    return loop, rare


def decoder_opts(model: dict) -> dict:
    return {"cells": MAX_CELLS, "cells_malli": model.get("sarjakennot") or MAX_CELLS, "ref_kwh": model["viite_kwh"],
            "malli_id": model["id"]}


def simulator(model: dict, **opts):
    from .simulator import AriyaSimulator
    return AriyaSimulator(model=model, **opts)


# ----------------------------------------------------------------------
def _s(d):
    return int.from_bytes(bytes(d), "big", signed=True)


def _u(d):
    return int.from_bytes(bytes(d), "big")


def _heratys(dec, t) -> bool:
    """True, jos vastaus tuli heti herätyksen jälkeen (hylätään)."""
    hk = dec.hk
    viim = hk.get("_viim_t")
    hk["_viim_t"] = t
    if viim is not None and t - viim > HERATYS_S:
        hk["_hylkaa_asti"] = t + HERATYS_HYLKAYS_S
    return t < hk.get("_hylkaa_asti", -1.0)


def _emit(dec, t):
    st = dec.state
    if st.pack_v is not None and st.pack_i is not None:
        for fn in list(dec._hv_listeners):
            dec._pending.append((fn, (t, st.pack_v, st.pack_i)))


def _v(dec, t, d):
    if len(d) >= 2 and not _heratys(dec, t):
        v = _s(d) / 1024
        if 150.0 < v < 900.0:
            dec.state.pack_v = v


def _i(dec, t, d):
    if len(d) >= 2 and not _heratys(dec, t):
        i = -_s(d) / 1000
        if -1500 < i < 1500:
            st = dec.state
            st.pack_i = i
            st.power_state = "lataus" if i < -1.0 else None
            _emit(dec, t)


def _soc(dec, t, d):
    if len(d) >= 2 and not _heratys(dec, t):
        soc = _u(d) / 100
        if 0 <= soc <= 100:
            st = dec.state
            st.soc_avg = st.soc_min = st.soc_max = soc
            st.soc_ui = soc
            if st.nfp_kwh:
                st.nominal_remaining_kwh = st.nfp_kwh * soc / 100
            _energia_kokoon(dec)


def _temp(which):
    def h(dec, t, d):
        if len(d) >= 1 and not _heratys(dec, t):
            c = _u(d) / 16 - 40
            if -40 <= c <= 80:
                setattr(dec.state, which, c)
    return h


def _cell(k):
    def h(dec, t, d):
        if len(d) < 2 or _heratys(dec, t):
            return
        v = _u(d) / 1024
        if 2.0 <= v <= 4.5:
            dec._brick_value(t, k, v)
            st = dec.state
            st.brick_count = dec.hk.get("cells") or MAX_CELLS
            vals = st.bricks
            hi = max(vals, key=lambda x: vals[x])
            lo = min(vals, key=lambda x: vals[x])
            st.cell_v_max, st.cell_v_max_num = vals[hi], hi
            st.cell_v_min, st.cell_v_min_num = vals[lo], lo
    return h


def _set_nfp(dec, kwh):
    st = dec.state
    ref = dec.hk.get("ref_kwh")
    if ref and 0.4 * ref <= kwh <= 1.1 * ref:
        st.bol_kwh = ref
        st.nfp_kwh = kwh
        if st.soc_avg is not None:
            st.nominal_remaining_kwh = kwh * st.soc_avg / 100


def _soh(dec, t, d):
    if len(d) >= 2 and not _heratys(dec, t):
        soh = _u(d) / 100
        if 40 <= soh <= 110:
            dec.state.bms_soh_pct = soh
            if dec.hk.get("ref_kwh"):
                _set_nfp(dec, dec.hk["ref_kwh"] * min(soh, 100.0) / 100)


def _energy(dec, t, d):
    if len(d) >= 2 and not _heratys(dec, t):
        kwh = _u(d) / 1000
        if 0 <= kwh <= 120:
            dec.hk["energia_jaljella_kwh"] = kwh
            _energia_kokoon(dec)


def _energia_kokoon(dec):
    """Akun koko jäljellä olevasta energiasta ja varaustilasta (63 ja 87 kWh:n akussa on molemmissa 96 kennoa)."""
    e, soc = dec.hk.get("energia_jaljella_kwh"), dec.state.soc_avg
    if e is not None and soc and soc >= 30:
        dec.hk["energia_kwh"] = e / (soc / 100)


def _odo(dec, t, d):
    if len(d) >= 2 and not _heratys(dec, t):
        km = _u(d) / 100
        if 0 < km < 2_000_000:
            dec.state.odometer_km = float(km)


def _vin(dec, t, d):
    txt = bytes(b if 0x30 <= b <= 0x5A else 0x20 for b in d).decode("ascii", "ignore")
    m = re.search(r"[A-HJ-NPR-Z0-9]{17}", txt)
    if m:
        dec.state.vin = m.group(0)


HANDLERS = {A_V: _v, A_I: _i, A_SOC: _soc, A_TMIN: _temp("temp_min"), A_TMAX: _temp("temp_max"), A_SOH: _soh,
            A_ENERGY: _energy, A_ODO: _odo, A_VIN: _vin, **{A_CELL0 + k: _cell(k + 1) for k in range(MAX_CELLS)}}


# ----------------------------------------------------------------------
def encode(cid: int, **kw) -> bytes:
    """Vastausten tavut (esittelytila ja testit)."""
    if cid == A_V:
        return round(kw["v"] * 1024).to_bytes(4, "big", signed=True)
    if cid == A_I:
        return (-round(kw["i"] * 1000)).to_bytes(4, "big", signed=True)
    if cid == A_SOC:
        return round(kw["soc"] * 100).to_bytes(2, "big")
    if cid == A_SOH:
        return round(kw["soh"] * 100).to_bytes(2, "big")
    if cid == A_ENERGY:
        return round(kw["kwh"] * 1000).to_bytes(3, "big")
    if cid in (A_TMIN, A_TMAX):
        return round((kw["c"] + 40) * 16).to_bytes(2, "big")
    if A_CELL0 <= cid < A_CELL0 + MAX_CELLS:
        return round(kw["v"] * 1024).to_bytes(2, "big")
    if cid == A_ODO:
        return round(kw["km"] * 100).to_bytes(4, "big")
    if cid == A_VIN:
        return b"\x01" + kw["vin"].encode("ascii")
    raise ValueError(cid)
