"""BYD e-Platform 3.0: Atto 3, Dolphin, Dolphin Surf, Atto 2, Seal, Seal U ja Sealion 7 (Blade-akku, LFP).

Akun tiedot luetaan kyselyinä akunhallinnalta (BMS, osoite 7E7, vastaus 7EF; 11-bittiset tunnisteet, 500 kbit/s,
OBD-protokolla 6, palvelu 22). Kyselyt ja skaalaukset perustuvat OBDb:n BYD Atto 3 -signaaleihin, jotka on
tarkistettu oikeista autoista tallennetuista vastauksista (vuosimallit 2022–2025). Muut e-Platform 3.0 -mallit
käyttävät samaa akunhallintaa; niiden vastaukset varmistetaan ensimmäisistä mittauksista (kokeellinen).

Vastausten arvot (tavut kyselyn tunnisteen jälkeen, PIENI tavujärjestys):
    22 0005  varaustila: tavu %
    22 0008  akun jännite: u16 V (1 V:n tarkkuus)
    22 0009  virta: u16 / 10 − 500 A, positiivinen = purku (tallennetuissa vastauksissa ajossa +365 A,
             pikalatauksessa −178 A); suunta varmistetaan lisäksi varaustilan muutoksesta
    22 000F / 0010  ladattu / purettu varaus elinkaaren aikana: u24 Ah
    22 0011 / 0012  ladattu / purettu energia elinkaaren aikana: u16 kWh
    22 002B / 002D  matalin / korkein kennojännite: u16 / 1000 V
    22 0032  akun keskilämpötila: tavu − 40 °C
    22 1FFC  varaustila u16 / 100 % ja akunhallinnan kapasiteettiarvio u16 / 100 Ah
    22 1FFE  varaustila u16 / 100 % ja akun kapasiteetti u16 / 100 Ah
    22 016D + 8k / 016F + 8k  akun osan k (0…) matalin / korkein kenno: u16 / 1000 V (Atto 3: 6–10 osaa)
    Valmistenumero: OBD-palvelu 09 02 ja mittarilukema: OBD-palvelu 01 A6 (u32 / 10 km, iso tavujärjestys)
    yleiskyselyinä. Mittarilukema on tallennetuissa vastauksissa vuosimallista 2025 alkaen; jos auto ei ilmoita
    sitä, se kysytään mittauksen lopussa.

Akunhallinta ilmoittaa kennojännitteet akun osittain (osan matalin ja korkein kenno), kuten MG lohkoittain, joten
itsepurkaustestiä ei tehdä. Elinkaaren laskurit ovat 1 kWh:n ja 1 Ah:n tarkkuudella; kapasiteettimittaus perustuu
jännitteen ja virran mittaukseen. Akunhallinnan kapasiteettiarvion (1FFC) ja kapasiteetin (1FFE) suhdetta
käytetään akunhallinnan kuntoarviona, mutta kentän merkitystä ei ole varmistettu valmistajan tiedoista, joten
pikatarkastusta ei tehdä: kunto mitataan. LFP-akussa varaustilaa ei voi päätellä lepojännitteestä.
Akun koko tarkistetaan autosta: sarjakennojen määrä lasketaan akun jännitteestä ja lohkojen kennojännitteistä levossa.
"""
from __future__ import annotations

import re

PLATFORM = "byd"
NIMI = "BYD e-Platform 3.0"
MERKIT = ("BYD",)
BMS = "7E7"
OBD = "7DF"

_B = 0xBD0000                          # virtuaalitunnisteiden alue
B_SOC = _B + 0x0005
B_V = _B + 0x0008
B_I = _B + 0x0009
B_AH_CHG = _B + 0x000F
B_AH_DCH = _B + 0x0010
B_KWH_CHG = _B + 0x0011
B_KWH_DCH = _B + 0x0012
B_CMIN = _B + 0x002B
B_CMAX = _B + 0x002D
B_TEMP = _B + 0x0032
B_CAP = _B + 0x1FFC
B_CAP0 = _B + 0x1FFE
B_OSA0 = _B + 0x10000                  # akun osa 1: matalin; osa k: B_OSA0 + 2(k−1) (matalin), +1 (korkein)
B_VIN = _B + 0x0902
B_ODO = _B + 0x01A6
MAX_OSAT = 13

KUNTO_TUNNISTEET = (B_CAP, B_CAP0)
TUNNISTEET = [B_V, B_I, B_SOC, B_CAP, B_OSA0, B_CMIN, B_CMAX, B_TEMP, B_CAP0, B_AH_CHG, B_AH_DCH, B_KWH_CHG,
              B_KWH_DCH, B_ODO, B_VIN]
PAKOLLISET = [B_V, B_I, B_SOC, B_OSA0]
KUVAUS = {
    B_V: "Akun jännite", B_I: "Akun virta", B_SOC: "Varaustila", B_CAP: "Akunhallinnan kapasiteettiarvio",
    B_CAP0: "Akun kapasiteetti", B_OSA0: "Kennojännitteet lohkoittain", B_CMIN: "Matalin kennojännite",
    B_CMAX: "Korkein kennojännite", B_TEMP: "Akun lämpötila", B_AH_CHG: "Ladattu varaus (elinkaari)",
    B_AH_DCH: "Purettu varaus (elinkaari)", B_KWH_CHG: "Ladattu energia (elinkaari)",
    B_KWH_DCH: "Purettu energia (elinkaari)", B_ODO: "Mittarilukema", B_VIN: "Valmistenumero",
}
NAYTTO = {B_V: "BMS 220008", B_I: "BMS 220009", B_SOC: "BMS 220005", B_CAP: "BMS 221FFC", B_CAP0: "BMS 221FFE",
          B_OSA0: "BMS 22016D–", B_CMIN: "BMS 22002B", B_CMAX: "BMS 22002D", B_TEMP: "BMS 220032",
          B_AH_CHG: "BMS 22000F", B_AH_DCH: "BMS 220010", B_KWH_CHG: "BMS 220011", B_KWH_DCH: "BMS 220012",
          B_ODO: "01A6", B_VIN: "0902"}

KENNOLUKUTAPA = ("Akunhallinta ilmoittaa kennojännitteet lohkoittain: kunkin lohkon matalimman ja korkeimman kennon "
                 "jännitteen 1 mV:n tarkkuudella.")
RESOLUUTIO_MV = 1.0
LOHKOITTAIN = True
ITSEPURKAUS_OK = False
ELINKAARILASKURIT = False
EI_TESTIT = {
    "itsepurkaus": "Itsepurkaustestiä ei tehdä BYD:lle: akunhallinta ilmoittaa kennojännitteet vain lohkoittain, "
                   "joten yksittäisen kennon itsepurkausta ei voi erottaa.",
    "pikatarkastus": "Pikatarkastusta ei tehdä BYD:lle: akunhallinnan kapasiteettiarvion merkitystä ei ole vielä "
                     "varmistettu. Akun kunto mitataan kapasiteettimittauksella tai ajotestillä.",
    "pika_ajo": "Pika-ajotestiä ei tehdä BYD:lle: 20 %:n varauksen laskusta mitattu kapasiteetti ei ole raportin "
                "tarkkuusvaatimuksen mukainen, eikä akunhallinnan kapasiteettiarviota voi käyttää vertailuun. "
                "Valitse ajotesti tai kapasiteettimittaus.",
}
SOH_HUOM = ("{gen} akunhallinnan kapasiteettiarvio on akunhallinnan oma arvio, jonka merkitystä ei ole varmistettu. "
            "Akun kunto mitataan kapasiteettimittauksella tai ajotestillä.")
KENNO_HUOM = ("{gen} akunhallinta ilmoittaa kennojännitteet lohkoittain: kunkin lohkon matalimman ja korkeimman "
              "kennon jännitteen. Kaaviossa ja taulukossa on lohkojen ääriarvot, ja jännite-ero on koko akun "
              "korkeimman ja matalimman kennon erotus.")
PROTOKOLLA = "6"
RX = {BMS: "7EF", OBD: None}
LAHDE = "avoimeen, oikeista autoista tallennettuun BYD Atto 3 -aineistoon (OBDb)"
OHJE = {"liitin": "OBD-II-diagnostiikkaliitin",
        "ohje": "Diagnostiikkaliitin on kuljettajan jalkatilassa kojelaudan alla; välikaapelia ei tarvita. Valitse "
                "yhdistettäessä auton merkki ja malli. Akunhallinta vastaa kyselyihin, kun auto on käynnistetty "
                "tai latautuu. Mittauksen lepojaksojen lopussa auto käynnistetään hetkeksi kuten muillakin "
                "merkeillä.",
        "varmistettu": False}


def requests_for(model: dict) -> tuple[list, list]:
    core = [(BMS, "220008", B_V), (BMS, "220009", B_I)]
    loop = []
    for k0 in range(0, MAX_OSAT, 4):
        loop += core
        for k in range(k0, min(k0 + 4, MAX_OSAT)):
            loop += [(BMS, f"22{0x016D + 8 * k:04X}", B_OSA0 + 2 * k), (BMS, f"22{0x016F + 8 * k:04X}", B_OSA0 + 2 * k + 1)]
    loop += core + [(BMS, "221FFC", B_CAP), (BMS, "220005", B_SOC), (BMS, "220032", B_TEMP),
                    (BMS, "22002B", B_CMIN), (BMS, "22002D", B_CMAX)]
    rare = [(OBD, "0902", B_VIN), (OBD, "01A6", B_ODO), (BMS, "221FFE", B_CAP0), (BMS, "22000F", B_AH_CHG), (BMS, "220010", B_AH_DCH),
            (BMS, "220011", B_KWH_CHG), (BMS, "220012", B_KWH_DCH)]
    return loop, rare


def decoder_opts(model: dict) -> dict:
    return {"cells": model.get("sarjakennot"), "ref_kwh": model["viite_kwh"], "malli_id": model["id"]}


def simulator(model: dict, **opts):
    from .simulator import BydSimulator
    return BydSimulator(model=model, **opts)


# ----------------------------------------------------------------------
def _le(d):
    return int.from_bytes(bytes(d), "little")


def _emit(dec, t):
    st = dec.state
    if st.pack_v is not None and st.pack_i is not None:
        for fn in list(dec._hv_listeners):
            dec._pending.append((fn, (t, st.pack_v, st.pack_i)))


def _learn_sign(dec, t, raw_i):
    """Purkuvirran suunta varmistetaan varaustilan muutoksesta (kuten Nissan Leafissa)."""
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
    if abs(dsoc) >= 1.0 and abs(ah) >= 0.5:
        hk["sign"] = 1 if (ah > 0) == (dsoc < 0) else -1
        hk["sign_locked"] = True


def _kennomaara(dec):
    """Sarjakennojen määrä akun jännitteestä ja lohkojen ääriarvojen keskiarvosta levossa (virta alle 3 A).
    LFP-kennojen jännite-erot levossa ovat muutamia millivoltteja, joten lohkojen ääriarvojen keskiarvo vastaa
    kennojen keskiarvoa; 1 V:n jännitetarkkuudella virhe on alle 0,3 kennoa. Määrä hyväksytään, kun neljä
    peräkkäistä arviota on samoja. Jos valitussa mallissa on eri määrä, akun koko korjataan ennen mittausta
    (app.mallitarkistus)."""
    st, hk = dec.state, dec.hk
    if hk.get("kennomaara_korjattu") or not st.pack_v or st.pack_i is None or abs(st.pack_i) > 3.0:
        return
    arvot = [v for v in st.bricks.values() if v]
    if len(arvot) < 8:
        return
    n = st.pack_v / (sum(arvot) / len(arvot))
    if abs(n - round(n)) > 0.45:
        hk["_n_arviot"] = []
        return
    arviot = (hk.get("_n_arviot") or [])[-3:] + [int(round(n))]
    hk["_n_arviot"] = arviot
    if len(arviot) == 4 and len(set(arviot)) == 1:
        valittu = hk.get("cells")
        hk["kennomaara_korjattu"] = True
        if valittu and valittu != arviot[0]:
            hk["kennomaara_valittu"] = valittu
        hk["cells"] = arviot[0]


def _v(dec, t, d):
    if len(d) >= 2:
        v = float(_le(d[:2]))
        if 150.0 < v < 900.0:
            dec.state.pack_v = v
            _kennomaara(dec)


def _i(dec, t, d):
    if len(d) >= 2:
        raw = _le(d[:2]) / 10 - 500
        if -500 < raw < 1000:
            _learn_sign(dec, t, raw)
            i = raw * dec.hk.get("sign", 1)
            st = dec.state
            st.pack_i = i
            st.power_state = "lataus" if i < -1.0 else None
            _emit(dec, t)


def _aseta_soc(dec, soc):
    st = dec.state
    st.soc_avg = st.soc_min = st.soc_max = soc
    if st.nfp_kwh:
        st.nominal_remaining_kwh = st.nfp_kwh * soc / 100


def _soc(dec, t, d):
    # 1 %:n varaustila käytetään vain, jos tarkempaa (1FFC, 0,01 %) ei ole saatu
    if len(d) >= 1 and 0 <= d[0] <= 100 and not dec.hk.get("soc_tarkka"):
        _aseta_soc(dec, float(d[0]))


def _kunto(dec):
    hk, st = dec.hk, dec.state
    ah, ah0 = hk.get("kapasiteetti_ah"), hk.get("kapasiteetti0_ah")
    if ah and ah0 and 0.5 * ah0 <= ah <= 1.1 * ah0:
        soh = 100 * ah / ah0
        st.bms_soh_pct = soh
        ref = hk.get("ref_kwh")
        if ref:
            st.nfp_kwh = ref * min(soh, 100.0) / 100
            if st.soc_avg is not None:
                st.nominal_remaining_kwh = st.nfp_kwh * st.soc_avg / 100


def _cap(dec, t, d):
    if len(d) >= 4:
        soc, ah = _le(d[0:2]) / 100, _le(d[2:4]) / 100
        if 0 <= soc <= 100:
            dec.hk["soc_tarkka"] = True
            _aseta_soc(dec, soc)
        if 20 <= ah <= 400:
            dec.hk["kapasiteetti_ah"] = ah
            _kunto(dec)


def _cap0(dec, t, d):
    if len(d) >= 4:
        ah = _le(d[2:4]) / 100
        if 20 <= ah <= 400:
            dec.hk["kapasiteetti0_ah"] = ah
            _kunto(dec)


def _laskuri(avain, n):
    def h(dec, t, d):
        if len(d) >= n:
            dec.hk[avain] = _le(d[:n])          # kehitysaineistoon (1 Ah / 1 kWh:n tarkkuus)
    return h


def _cell_extreme(which):
    def h(dec, t, d):
        if len(d) >= 2:
            v = _le(d[:2]) / 1000
            if 2.0 <= v <= 4.0:
                dec.hk[which] = v
    return h


def _osa(n):
    """Akun osan ääriarvo; osa k (1…) tallennetaan kennoryhminä 2k−1 (matalin) ja 2k (korkein). Osien määrä
    luetaan autosta: osa, joka ei vastaa, jää pois."""
    k, korkein = n // 2 + 1, n % 2 == 1

    def h(dec, t, d):
        if len(d) < 2:
            return
        v = _le(d[:2]) / 1000
        if not 2.0 <= v <= 4.0:
            return
        dec._brick_value(t, 2 * k if korkein else 2 * k - 1, v)
        st = dec.state
        osat = dec.hk.setdefault("osat", set())
        osat.add(k)
        st.brick_count = 2 * max(osat)
        vals = st.bricks
        hi = max(vals, key=lambda x: vals[x])
        lo = min(vals, key=lambda x: vals[x])
        st.cell_v_max, st.cell_v_max_num = vals[hi], hi
        st.cell_v_min, st.cell_v_min_num = vals[lo], lo
    return h


def _temp(dec, t, d):
    if len(d) >= 1:
        c = d[0] - 40
        if -40 <= c <= 80:
            dec.state.temp_min = dec.state.temp_max = float(c)


def _odo(dec, t, d):
    if len(d) >= 4:
        km = int.from_bytes(bytes(d[:4]), "big") / 10
        if 0 < km < 2_000_000:
            dec.state.odometer_km = float(round(km))


def _vin(dec, t, d):
    txt = bytes(b if 0x30 <= b <= 0x5A else 0x20 for b in d).decode("ascii", "ignore")
    m = re.search(r"[A-HJ-NPR-Z0-9]{17}", txt)
    if m:
        dec.state.vin = m.group(0)


HANDLERS = {B_V: _v, B_I: _i, B_SOC: _soc, B_CAP: _cap, B_CAP0: _cap0, B_TEMP: _temp, B_VIN: _vin, B_ODO: _odo,
            B_CMIN: _cell_extreme("cell_v_min_bms"), B_CMAX: _cell_extreme("cell_v_max_bms"),
            B_AH_CHG: _laskuri("ah_ladattu", 3), B_AH_DCH: _laskuri("ah_purettu", 3),
            B_KWH_CHG: _laskuri("kwh_ladattu", 2), B_KWH_DCH: _laskuri("kwh_purettu", 2),
            **{B_OSA0 + n: _osa(n) for n in range(2 * MAX_OSAT)}}


# ----------------------------------------------------------------------
def encode(cid: int, **kw) -> bytes:
    """Vastausten tavut (esittelytila ja testit), pieni tavujärjestys kuten autossa."""
    if cid == B_V:
        return round(kw["v"]).to_bytes(2, "little")
    if cid == B_I:
        return round((kw["i"] * kw.get("sign", 1) + 500) * 10).to_bytes(2, "little")
    if cid == B_SOC:
        return bytes([max(0, min(100, round(kw["soc"])))])
    if cid in (B_CAP, B_CAP0):
        return round(kw["soc"] * 100).to_bytes(2, "little") + round(kw["ah"] * 100).to_bytes(2, "little")
    if cid in (B_CMIN, B_CMAX) or B_OSA0 <= cid < B_OSA0 + 2 * MAX_OSAT:
        return round(kw["v"] * 1000).to_bytes(2, "little")
    if cid == B_TEMP:
        return bytes([max(0, min(255, round(kw["c"] + 40)))])
    if cid in (B_AH_CHG, B_AH_DCH):
        return int(kw["n"]).to_bytes(3, "little")
    if cid in (B_KWH_CHG, B_KWH_DCH):
        return int(kw["n"]).to_bytes(2, "little")
    if cid == B_ODO:
        return round(kw["km"] * 10).to_bytes(4, "big")
    if cid == B_VIN:
        return b"\x01" + kw["vin"].encode("ascii")
    raise ValueError(cid)
