"""Mittausten ohjaus: tallennus, vaiheet ja energian integrointi."""
from __future__ import annotations

import gzip
import hashlib
import math
import threading
import time
from pathlib import Path

from . import analysis, profiles
from .analysis import fmt

PIKA = "pikatarkastus"
KAPASITEETTI = "kapasiteetti"
TAYSI = "taysi"
AJO = "ajotesti"
PIKA_AJO = "pika_ajo"
KUORMITUS = "kuormitus"
# Kuormitustestin lähtöehdot (alalla käytetyt akkutestin vaatimukset): resistanssi riippuu voimakkaasti
# lämpötilasta ja varaustilasta, joten mittaus tehdään vain vertailukelpoisissa olosuhteissa.
KUORMA_SOC = (40.0, 80.0)
KUORMA_LAMPO = (10.0, 30.0)
KUORMA_LAMPOERO = 2.0
PIKALATAUS = "pikalataus"
ITSEPURKAUS = "itsepurkaus"

TYYPIT = {
    PIKA: "Pikatarkastus",
    KAPASITEETTI: "Kapasiteettimittaus",
    TAYSI: "Täysi akkutesti",
    AJO: "Ajotesti",
    PIKA_AJO: "Pika-ajotesti",
    KUORMITUS: "Kuormitustesti",
    PIKALATAUS: "Pikalataustesti",
    ITSEPURKAUS: "Itsepurkaustesti",
}

_AJO_VAIHEET = [("lepo_ajo_alku", "Lepo ennen ajoa"), ("ajo", "Ajo")]
_LATAUS_VAIHEET = [("lepo_alku", "Lepo ennen latausta"), ("odota_lataus", "Latauksen aloitus"),
                   ("lataus", "Lataus täyteen"), ("lepo_loppu", "Lepo latauksen jälkeen")]
VAIHEET = {
    PIKA: [("keruu", "Tietojen keruu"), ("valmis", "Valmis")],
    KAPASITEETTI: _LATAUS_VAIHEET + [("valmis", "Valmis")],
    TAYSI: _AJO_VAIHEET + _LATAUS_VAIHEET + [("valmis", "Valmis")],
    AJO: _AJO_VAIHEET + [("lepo_ajo_loppu", "Lepo ajon jälkeen"), ("valmis", "Valmis")],
    PIKA_AJO: _AJO_VAIHEET + [("lepo_ajo_loppu", "Lepo ajon jälkeen"), ("valmis", "Valmis")],
    KUORMITUS: [("kuorma_lepo", "Lepoarvot"), ("kuormitus", "Kiihdytykset"), ("valmis", "Valmis")],
    PIKALATAUS: [("odota_pikalataus", "Pikalatauksen aloitus"), ("pikalataus", "Pikalataus"), ("valmis", "Valmis")],
    ITSEPURKAUS: [("lepo_itse_alku", "Lepo ja lähtöarvot"), ("odotus", "Seisonta"),
                  ("itse_loppu", "Loppuarvot"), ("valmis", "Valmis")],
}
# Mittaukset, jotka voi keskeyttää ja jatkaa myöhemmin (myös ohjelman sulkemisen jälkeen)
JATKETTAVAT = {AJO, PIKA_AJO, TAYSI, ITSEPURKAUS, KAPASITEETTI}
JATKETTAVAT_VAIHEET = {"lepo_ajo_alku", "ajo", "lepo_ajo_loppu", "lepo_alku", "odota_lataus",
                       "lataus", "lepo_loppu", "lepo_itse_alku", "odotus", "itse_loppu"}
KUORMA_A = 80.0           # kuormitustapahtuman virtaraja (A)

REG_WINDOW_S = 60.0       # resistanssin laskennan aikaikkuna (s)
LEPO_VIRTA_A = 3.0        # tätä pienempi virta = auto levossa
# Lepojakso ennen kennoryhmien vertailua: sama periaate kaikille merkeille ja mittauksille. Lepo päättyy, kun
# kennoryhmien keskinäiset erot ovat tasaantuneet, ei kiinteän ajan jälkeen. Akun kokonaisjännite asettuu tunneissa
# (NMC ja LFP noin 3 h), mutta keskinäiset erot tasaantuvat minuuteissa: Model 3 (LFP) noin minuutissa ajon jälkeen,
# ja levossa Volkswagen ID.4:n (NMC) erot pysyivät 1,4 mV:n hajonnassa, vaikka kokonaisjännite laski 1 mV/min.
# Kapasiteettimittauksen ja itsepurkaustestin levot perustuvat kokonaisjännitteeseen, joten ne ovat ajallisia.
LEPO_MIN_S = 60.0          # lepo vähintään (s), vaikka erot näyttäisivät heti vakailta (karkea lukutarkkuus)
LEPO_MAX_S = 600.0         # tämän jälkeen lepo riittää, vaikka lukemat vaihtelisivat (kohina)
TASAANTUMINEN_IKKUNA_S = 30.0
PIKA_VARA_S = 60.0         # pikatarkastus: jos virta ei laske alle LEPO_VIRTA_A minuutissa (kyselyalustat) ...
PIKA_LAMPO_S = 120.0       # Tesla: jos virta ei laske lepotasolle näin kauan, akun lämmitys tai jäähdytys on käynnissä
PIKA_VARA_A = 10.0         # ... kennoryhmät verrataan enintään tällä virralla, ja kuorma kerrotaan raportissa
PIKA_TAYDENNYS_S = 60.0    # pikatarkastus: tasaantumisen jälkeen odotetaan harvoin lähetettyjä kennoryhmiä näin kauan
PIKA_TAYDENNYS_MAX_S = 180.0  # ... ja kokonaan lukematta jääneitä ryhmiä enintään näin kauan
TAYDENNYS_S = 60.0         # tasaantumisen jälkeen odotetaan enintään näin kauan levossa lukematta jääneitä kennoryhmiä
LEPO_VAHIMMAIS_MIN = 5.0   # vanhojen mittausten (ilman tasaantumistietoa) tulkinta
# Ajotestin levoissa vähimmäisaika riippuu kennojännitteiden lukutarkkuudesta: karkealla tarkkuudella (Hyundai ja Kia
# 20 mV) tasaantumisraja on niin väljä, ettei sen täyttyminen kerro levon riittävän. Lepo kestää silloin vähintään
# 15 s jokaista lukutarkkuuden millivolttia kohden (20 mV → 5 min), muuten vähintään LEPO_MIN_S.
LEPO_S_PER_MV = 15.0
AJO_VAIHEET = ("lepo_ajo_alku", "ajo", "lepo_ajo_loppu")
KATKO_SILTA_S = 60.0       # ilman energialaskureita tätä lyhyempi katko ajossa siltautetaan (epävarmuus kasvaa)
TUORE_ODOTUS_S = 180.0     # katkon jälkeen varaustilaa ja energialaskureita odotetaan enintään näin kauan
KATKO_HALYTYS_S = 15.0     # ajossa: tätä pidempi tauko tiedoissa → hälytys (johto irti tai sovitin pois)
KATKEILU_KPL = 3           # näin monen katkon jälkeen kerrotaan, että yhteys katkeilee
LATAUS_VALISSA_S = 60.0    # näin pitkä lataus ajossa = latauskaapeli kytketty
AJOVIRTA_A = 15.0          # tätä suurempi virta akusta = ajo tai muu selvä kuorma (ei latauskaapelissa)
EI_AJOA_S = 60.0           # latauskaapelin lataus tunnistetaan vasta, kun ajovirtaa ei ole ollut näin kauan
JATKO_EI_LATAUSTA_S = 30.0 # latauksen jälkeen uusi ajojakso alkaa, kun lataus on ollut poissa näin kauan


class Tasaantuminen:
    """Seuraa levossa, ovatko kennoryhmien keskinäiset erot (kunkin ryhmän poikkeama keskiarvosta) tasaantuneet.

    Tasaantunut, kun lepoa on kestänyt vähintään LEPO_MIN_S ja jokaisen kennoryhmän poikkeama on muuttunut alle rajan
    vähintään TASAANTUMINEN_IKKUNA_S:n aikana. Vähintään 90 % ryhmistä on oltava luettu levossa ja neljännes
    uudelleen ikkunan aikana, ja kennoryhmien määrän on oltava auton ilmoittama. Raja on 4 mV tai kolme
    lukutarkkuuden askelta. Jos jokin ryhmä on tasaantumisen hetkellä vielä lukematta levossa, sitä odotetaan
    enintään TAYDENNYS_S (sovitin voi pudottaa yksittäisen viestin tai kyselyvastauksen useiksi kierroksiksi).
    Ilman kennotietoja riittää vähimmäisaika; LEPO_MAX_S:n jälkeen lepo riittää aina."""

    def __init__(self, resoluutio_mv: float | None = None, min_s: float = LEPO_MIN_S):
        self.raja_mv = max(4.0, 3.0 * (resoluutio_mv or 0.0))
        self.min_s = min(LEPO_MAX_S, max(LEPO_MIN_S, min_s))
        self.alku = None
        self.historia: list[tuple[float, dict[int, float]]] = []
        self.muutos_mv: float | None = None
        self.valmis = False
        self.syy = ""
        self._viim = -1e18
        self.tasaantunut_t: float | None = None   # hetki, jolloin erot todettiin tasaantuneiksi
        self.puuttuvat: list[int] = []            # levossa vielä lukemattomat kennoryhmät

    def aloita(self, t):
        self.alku, self.historia, self.muutos_mv, self.valmis, self.syy, self._viim = t, [], None, False, "", -1e18
        self.tasaantunut_t, self.puuttuvat = None, []

    def keskeyta(self):
        self.alku, self.historia, self.muutos_mv, self.valmis, self.syy = None, [], None, False, ""
        self.tasaantunut_t, self.puuttuvat = None, []

    def paivita(self, t, decoder, ika_kerroin: float = 1.0) -> bool:
        self._ika = ika_kerroin
        if self.alku is None:
            return False
        if self.valmis:
            return True
        kesto = t - self.alku
        # Lepoajat ovat akun fysiikkaa (mittausaikaa); vain lukukierroksiin liittyvät ajat venyvät simulaattorin
        # nopeutetussa ajassa (ika_kerroin).
        if kesto >= LEPO_MAX_S:
            self.valmis, self.syy = True, "enimmaisaika"
            return True
        if t - self._viim < 2.0 * ika_kerroin:
            return False
        self._viim = t
        st = decoder.state
        if not st.bricks:
            if kesto >= self.min_s:
                self.valmis, self.syy = True, "ei_kennotietoja"
            return self.valmis
        # Kennoryhmien määrä on tiedossa vasta, kun auto on sen ilmoittanut (Model 3 kertoo sen harvoin lähetetyssä
        # viimeisessä viestissä). Suurin tähän mennessä luettu ryhmänumero ei kelpaa määräksi: ennen kuin määrä on
        # tiedossa, tasaantumista ei voida todeta, joten levon arvoja vain kerätään.
        n = st.brick_count
        ajat = decoder._kenno_ajat
        # Vain levon aikana luetut arvot: ennen lepoa (kuormassa) luettuja ei verrata. Arvot tallennetaan ryhmän
        # numeron mukaan, koska kennoryhmien määrä voi selvitä vasta kesken levon.
        arvot = {k: v for k, v in st.bricks.items()
                 if v is not None and (not n or k <= n) and ajat.get(k, -1e18) >= self.alku}
        # Vertailukohta: uusin tila, joka on vähintään ikkunan verran vanha
        vert = next((h for h in reversed(self.historia) if t - h[0] >= TASAANTUMINEN_IKKUNA_S), None)
        self.historia.append((t, arvot))
        if len(self.historia) > 400:
            self.historia = self.historia[-400:]
        if not n:
            return False
        self.puuttuvat = [k for k in range(1, n + 1) if k not in arvot]
        if self.tasaantunut_t is not None:
            # Erot ovat jo tasaantuneet: odotetaan vain lukematta jääneitä ryhmiä enintään TAYDENNYS_S.
            if not self.puuttuvat:
                self.valmis, self.syy = True, "tasaantunut"
            elif t - self.tasaantunut_t >= TAYDENNYS_S * ika_kerroin:
                self.valmis, self.syy = True, "tasaantunut_osittain"
            return self.valmis
        if vert is None:
            return False
        tv, va = vert
        # Verrataan kennoryhmiä, joilla on levossa luettu arvo sekä nyt että vertailukohdassa. Auto ei välttämättä lähetä
        # levossa kaikkia ryhmiä jokaisella kierroksella (esim. Model 3 lähettää ryhmiä harvakseltaan), joten ryhmää ei
        # vaadita luetuksi uudelleen. Tietoa on kuitenkin pitänyt tulla ikkunan aikana vähintään neljännekseltä ryhmistä,
        # jotta katkennut tiedonsiirto ei näytä tasaantumiselta.
        yht = [k for k in arvot if k in va]
        if len(yht) < 0.9 * n:
            return False
        if sum(1 for k in yht if ajat.get(k, -1e18) > tv) < 0.25 * n:
            return False
        ka_nyt = sum(arvot[k] for k in yht) / len(yht)
        ka_vert = sum(va[k] for k in yht) / len(yht)
        self.muutos_mv = max(abs((arvot[k] - ka_nyt) - (va[k] - ka_vert)) for k in yht) * 1000
        if self.muutos_mv < self.raja_mv and kesto >= self.min_s:
            if self.puuttuvat:
                self.tasaantunut_t = t
            else:
                self.valmis, self.syy = True, "tasaantunut"
        return self.valmis

    def tila(self, t) -> dict:
        return {"lepo_s": (t - self.alku) if self.alku is not None else 0, "valmis": self.valmis, "min_s": self.min_s,
                "muutos_mv": self.muutos_mv, "raja_mv": self.raja_mv, "syy": self.syy,
                "tasaantunut": self.tasaantunut_t is not None or self.syy.startswith("tasaantunut"),
                "puuttuu": len(self.puuttuvat) if not self.valmis or self.syy == "tasaantunut_osittain" else 0,
                # Tasaantumisen jälkeen puuttuvia ryhmiä odotetaan enintään TAYDENNYS_S (todellista aikaa)
                "taydennys_jaljella_s": (max(0.0, TAYDENNYS_S - (t - self.tasaantunut_t) / getattr(self, "_ika", 1.0))
                                         if self.tasaantunut_t is not None and self.puuttuvat and not self.valmis else None)}
LATAUS_VIRTA_A = 2.0      # latausvirran tunnistusraja
SAMPLE_INTERVAL = 5.0     # näytteenottoväli (s, mittausaikaa)
SNAPSHOT_INTERVAL = 600.0


def _reg_add(acc: list, win: list):
    """Lisää aikaikkunan keskistetyt summat: Σ(i−ī)², Σ(i−ī)(v−v̄), Σ(v−v̄)²."""
    if len(win) < 3:
        return
    n = len(win)
    mi = sum(x[1] for x in win) / n
    mv = sum(x[2] for x in win) / n
    acc[0] += n - 1
    acc[1] += sum((x[1] - mi) ** 2 for x in win)
    acc[2] += sum((x[1] - mi) * (x[2] - mv) for x in win)
    acc[3] += sum((x[2] - mv) ** 2 for x in win)



def _cnt(st):
    """Elinkaarilaskurit [purku, lataus] kWh, jos auto ilmoittaa ne."""
    if st.total_discharge_kwh is not None and st.total_charge_kwh is not None:
        return [st.total_discharge_kwh, st.total_charge_kwh]
    return None


def _soc_ui(st):
    """Näytön varaustila; jos auto ei ilmoita sitä (Nissan Leaf), akunhallinnan varaustila."""
    return st.soc_ui if st.soc_ui is not None else st.soc_avg

class Recorder:
    def __init__(self, app):
        self.app = app
        self.lock = threading.RLock()
        self.test_id: int | None = None
        self.tyyppi: str | None = None
        self.vaihe: str | None = None
        self.raw = None
        self.raw_hash = None
        self.raw_path: Path | None = None
        self._reset_counters()

    # ------------------------------------------------------------------
    def _reset_counters(self):
        self._vin_tark_t = -1e18     # valmistenumeron viimeisin tarkistus
        self._auto_vin: str | None = None
        self._vin_ero_kpl = 0          # peräkkäiset tarkistukset, joissa valmistenumero ei täsmää
        self._i_hist: list[float] = []  # viimeisimmät virtalukemat (mediaani vaihepäätöksiin)
        self._i_pat: float | None = None
        self.t_start = None
        self.t_phase = None
        self.last_hv = None          # (t, v, i)
        self.last_sample_t = 0.0
        self.last_snapshot_t = 0.0
        self.pending_samples: list[tuple] = []
        self.e_in = 0.0              # kWh akkuun (lataus)
        self.e_out = 0.0             # kWh akusta (purku)
        self.ah_in = 0.0
        self.ah_out = 0.0
        self.i2_in = 0.0             # ∫ I² dt latauksessa (A²s)
        self.ch_e_neg = self.ch_e_pos = 0.0   # latausvaiheen energiat merkin mukaan
        self.ch_ah_neg = self.ch_ah_pos = 0.0
        self.ch_i2 = 0.0
        self.ch_seconds = 0.0
        self.rest_since = None
        self.tas = None              # Tasaantuminen (luodaan mittauksen alussa)
        self.charge_since = None
        self.idle_since = None
        self.last_rest = None        # (t, v, i) viimeisin lepotilan lukema
        self.r_window: list[tuple] = []
        self.marks: dict = {}
        self.gaps: list[dict] = []
        self.brick_seen_at_start: set = set()
        self.brick_acc: dict = {}
        self.collect_bricks = False  # kerätäänkö tuoreita kennoryhmäjännitteitä keskiarvoon
        # Levon aikana luetut kennoryhmäjännitteet (aika, jännite) raportin kennovertailuun
        self._lepo_kennot: dict[int, list[tuple[float, float]]] = {}
        self.quick_started = None
        self._pika_tas_t = None      # pikatarkastus: hetki, jolloin jännitteet tasaantuivat
        self._pika_vara = False      # pikatarkastus tehdään pienessä kuormassa (virta ei laskenut lepotasolle)
        self._pika_virrat = []       # ... ja virrat kuormassa tehdyn levon aikana
        self.notes: list[str] = []
        self.finishing = False
        self.odo_kysytty = False     # mittarilukema kysytty lopussa (auto ei ilmoittanut sitä)
        self.i2_out = 0.0            # ∫ I² dt purussa (A²s)
        self.aukot_s = 0.0           # virtamittauksen katkojen yhteiskesto (s), jota ei voitu integroida
        # Resistanssi lasketaan lyhyistä aikaikkunoista, joissa varaustila ei ehdi muuttua: kunkin ikkunan
        # arvot keskistetään ikkunan keskiarvoon, jolloin lepojännitteen hidas muutos ei vääristä tulosta.
        self.bricks_reg: dict = {}   # kennoryhmä -> [n, Sii, Siv, Svv] (keskistetyt summat)
        self.pack_reg = [0, 0.0, 0.0, 0.0]
        self._brick_win: dict = {}   # kennoryhmä -> [(t, i, v), ...]
        self._pack_win: list = []
        self.p_max_kw = 0.0
        self.p_min_kw = 0.0
        self.v_min_load = None       # (V, numero, A) pienin kennoryhmän jännite kuormassa
        self.load_events = 0
        self._in_load = False
        self.curve: list = []        # pikalatauksen käyrä
        self.last_curve_t = 0.0
        self.osat = 1                # mittauksen osat (jatketut istunnot)
        self._viim_mark = None       # ajotestit: viimeisin tila ennen mahdollista katkoa (jakson päätepiste)
        self._viim_mark_t = -1e18
        self._lataus_mark = None     # ajotestit: tila juuri ennen latauksen alkua
        self._ei_latausta_t = None   # ajotestit: hetki, josta asti akkua ei ole ladattu (uuden jakson alku)
        self._ajovirta_t = -1e18     # viimeisin hetki, jolloin akusta otettiin ajovirtaa
        self._cnt_prev = None        # viimeisin elinkaarilaskurien lukema ja integroitu energia sen hetkellä
        self._cnt_e = 0.0
        self._ajo_latauksessa = None

    @property
    def active(self) -> bool:
        return self.test_id is not None

    # ------------------------------------------------------------------
    def start(self, vehicle_id: int, tyyppi: str, mittarilukema=None, mittaaja="", lisatiedot="",
              riippumaton=None) -> int:
        with self.lock:
            if self.active:
                raise RuntimeError("Mittaus on jo käynnissä.")
            if not self.app.source or not self.app.source.running:
                raise RuntimeError("Yhdistä ensin sovittimeen tai esittelytilaan.")
            st = self.app.storage
            from . import polled
            _pm = polled.module(self.app.decoder.platform)
            syy = (getattr(_pm, "EI_TESTIT", {}) or {}).get(tyyppi) if _pm else None
            if syy:
                raise RuntimeError(syy)
            if tyyppi == KUORMITUS:
                virheet = self.kuormitus_ehdot()
                if virheet:
                    # Jokainen syy omana virkkeenään, jotta ilmoitus kääntyy myös useamman syyn kanssa.
                    raise RuntimeError("Kuormitustestiä ei voi aloittaa. " + " ".join(v[0].upper() + v[1:] + "." for v in virheet))
            self._reset_counters()
            if tyyppi == AJO:
                self._tarkista_lahtovaraus(vehicle_id)
            tid = st.add_test(vehicle_id, tyyppi, mittarilukema, mittaaja, lisatiedot, riippumaton)
            self.test_id = tid
            self.tyyppi = tyyppi
            self.vehicle_id = vehicle_id
            self.raw_path = st.dir / "raakadata" / f"mittaus_{tid:05d}.csv.gz"
            self.raw = gzip.open(self.raw_path, "at", encoding="ascii")
            self.raw.write("# aika;tunniste;data\n")
            self.raw_hash = hashlib.sha256()
            st.update_test(tid, raakadata=str(self.raw_path))
            now = self.app.source.now()
            self.t_start = now
            self._lepo_kennot = {}
            self._event(now, f"Mittaus aloitettu ({TYYPIT.get(tyyppi, tyyppi).lower()})")
            self._set_phase(VAIHEET[tyyppi][0][0], now)
            if tyyppi in (PIKA, KUORMITUS, ITSEPURKAUS):
                self.quick_started = now
                self._pika_tas_t = None
                self._pika_vara, self._pika_virrat = False, []
                self.brick_acc = {}
            if tyyppi == KUORMITUS:
                d = self.app.decoder.state
                self.marks["lahtoehdot"] = {"soc": _soc_ui(d), "t_min": d.temp_min, "t_max": d.temp_max}
            self.app.decoder.add_hv_listener(self._on_hv)
            self.app.decoder.add_brick_listener(self._on_brick)
            self._snapshot(now, "alku")
            return tid

    # -- tauko ja jatkaminen -------------------------------------------
    def can_pause(self) -> bool:
        return self.active and self.tyyppi in JATKETTAVAT and self.vaihe in JATKETTAVAT_VAIHEET

    def pause(self, reason: str = "Mittaus keskeytettiin tauolle"):
        """Tallentaa jatkettavan mittauksen tilan ja vapauttaa yhteyden. Jatketaan myöhemmin."""
        with self.lock:
            if not self.active:
                return
            t = self.last_hv[0] if self.last_hv else time.time()
            self._event(t, f"{reason}. Mittausta voi jatkaa myöhemmin.")
            st = self.app.decoder.state
            self._flush_reg()
            self.marks["jatkotauko"] = {"t": t, "lataus_kwh": st.total_charge_kwh, "soc_avg": st.soc_avg,
                                   "vaihe": self.vaihe,
                                   "laskurit": self._cnt_prev or _cnt(st),
                                   # laskurilukeman jälkeen ennen taukoa jo mitattu energia (ks. _cnt_prev)
                                   "e_laskurin_jalkeen": ((self.e_in - self.e_out) - self._cnt_e)
                                   if self._cnt_prev else 0.0}
            if self.vaihe in AJO_VAIHEET:
                # Ajojakson päätepiste ennen taukoa: viimeisin tila, jossa varaustila ja laskurit olivat tuoreita.
                # Jos katkon käsittely on vielä kesken, käytetään katkoa edeltänyttä tilaa.
                tk = self.marks.get("jakso_tauko")
                self.marks["jatkotauko"]["mark"] = (tk or {}).get("mark") or self._viim_mark or self._state_mark(t)
            self.flush()
            self._close_raw()
            self._persist_state(tila="kesken")
            self.app.decoder.remove_hv_listener(self._on_hv)
            self.app.decoder.remove_brick_listener(self._on_brick)
            self.test_id = None
            self.vaihe = None

    def resume(self, tid: int):
        """Jatkaa tauolla olevaa mittausta. Autoon pitää olla yhteys."""
        with self.lock:
            if self.active:
                raise RuntimeError("Mittaus on jo käynnissä.")
            if not self.app.source or not self.app.source.running:
                raise RuntimeError("Yhdistä ensin autoon.")
            st = self.app.storage
            t = st.test(tid)
            if not t or t["tila"] != "kesken":
                raise RuntimeError("Mittausta ei voi jatkaa.")
            state = (t.get("tulos") or {}).get("keskeneräinen") or {}
            self._reset_counters()
            self.test_id, self.tyyppi, self.vehicle_id = tid, t["tyyppi"], t["vehicle_id"]
            self._load_state(state)
            self.raw_path = Path(t["raakadata"])
            self.raw = gzip.open(self.raw_path, "at", encoding="ascii")
            self.raw_hash = None              # lasketaan tiedostosta mittauksen lopussa
            self.osat += 1
            now = self.app.source.now()
            st.update_test(tid, tila="käynnissä")
            self._event(now, f"Mittaus jatkuu (osa {self.osat})")
            if self.vaihe == "lataus":
                # Tauon aikana akkuun mennyt energia täydennetään akunhallinnan energialaskennasta
                # samalla tavalla kuin lyhyissä datakatkoissa.
                # Elinkaarilaskureista saadaan tauon aikana akkuun mennyt nettoenergia tarkasti, myös
                # tauon aikainen kulutus (lämmitys, valvontatila) vähennettynä.
                tk = self.marks.get("jatkotauko") or {}
                t0 = tk.get("t") or state.get("t_viim") or now
                self.gaps.append({"alku": t0, "loppu": now, "kesto_s": max(0.0, now - t0),
                                  "ner_alku": self.marks.get("_ner_last"), "ner_loppu": None,
                                  "laskurit_alku": tk.get("laskurit"), "laskurit_loppu": None,
                                  "e_ennen_katkoa": tk.get("e_laskurin_jalkeen") or 0.0,
                                  "_e_mark": self.e_in - self.e_out, "tauko": True})
                self.marks.pop("jatkotauko", None)
            elif self.vaihe in AJO_VAIHEET and self.tyyppi in (AJO, PIKA_AJO, TAYSI):
                # Tauon aikana autoa on voitu ajaa tai ladata. Ratkaistaan, kun varaustila ja energialaskurit on luettu
                # uudelleen (_arvioi_tauko): ajo siltautetaan laskureilla, lataus jätetään ajojaksojen väliin.
                if self.vaihe == "lepo_ajo_alku":
                    self._check_pause_charging(now)
                else:
                    tk = self.marks.pop("jatkotauko", None) or {}
                    self.marks.pop("jakso_tauko", None)
                    if self._jakso_auki() and tk.get("mark"):
                        self.marks["jakso_tauko"] = {"t": tk.get("t") or now, "paluu_t": now, "syy": "tauko",
                                                     "kesto_s": max(0.0, now - (tk.get("t") or now)), "mark": tk["mark"]}
            else:
                self._check_pause_charging(now)
            if self.vaihe in ("lepo_ajo_alku", "lepo_ajo_loppu", "lepo_alku", "lepo_itse_alku", "lepo_loppu"):
                self.rest_since = None
            self.t_phase = now
            self._persist_state()
            self.app.decoder.add_hv_listener(self._on_hv)
            self.app.decoder.add_brick_listener(self._on_brick)
            self._snapshot(now, f"jatko_{self.osat}")
            return tid

    def _check_pause_charging(self, now):
        """Ladattiinko akkua mittauksen tauon aikana? Auton latauslaskuri kertoo sen luotettavasti."""
        st = self.app.decoder.state
        if st.total_charge_kwh is None and self.marks.get("jatkotauko", {}).get("lataus_kwh") is not None:
            return                       # laskuri ei vielä luettu: tarkistetaan seuraavasta viestistä
        tk = self.marks.pop("jatkotauko", None) or {}
        c0, c1 = tk.get("lataus_kwh"), st.total_charge_kwh
        if c0 is None or c1 is None or c1 - c0 < 0.3:
            return
        if tk.get("vaihe") == "lepo_ajo_alku":
            # Ajotesti ennen ajon alkua: tauon aikainen lataus ei vaikuta tulokseen (lepo alkaa alusta)
            self._event(now, f"Akkua ladattiin ennen ajon alkua ({c1 - c0:.1f} kWh)".replace(".", ","))
            return
        txt = f"Akkua ladattiin mittauksen tauon aikana ({c1 - c0:.1f} kWh)".replace(".", ",")
        self._event(now, txt)
        if self.tyyppi in (AJO, PIKA_AJO) or (self.tyyppi == TAYSI and tk.get("vaihe") in ("lepo_ajo_alku", "ajo")):
            self.marks.setdefault("ladattu_ajossa", now)
            self.notes.append(txt + ". Purkumittauksen tulos on tavallista epävarmempi.")
        elif self.tyyppi == ITSEPURKAUS:
            self.notes.append(txt + ". Itsepurkaustestin tulos ei ole luotettava.")

    def discard(self, tid: int):
        st = self.app.storage
        t = st.test(tid)
        if t and t["tila"] == "kesken":
            st.update_test(tid, tila="keskeytetty")
            st.add_event(tid, time.time(), "Kesken jäänyt mittaus hylättiin")

    _STATE_KEYS = ("vaihe", "marks", "gaps", "notes", "t_start", "e_in", "e_out", "ah_in", "ah_out", "i2_in",
                   "i2_out", "bricks_reg", "pack_reg", "p_max_kw", "p_min_kw", "v_min_load", "load_events", "curve", "osat",
                   "brick_acc", "quick_started", "ch_e_neg", "ch_e_pos", "ch_ah_neg", "ch_ah_pos", "ch_i2",
                   "ch_seconds", "r_window", "aukot_s")

    def _state_dict(self) -> dict:
        d = {k: getattr(self, k) for k in self._STATE_KEYS}
        d["merkinnat"], d["aukot"], d["huomiot"], d["t_alku"] = self.marks, self.gaps, self.notes, self.t_start
        d["brick_acc"] = {str(k): v for k, v in (self.brick_acc or {}).items()}
        d["bricks_reg"] = {str(k): v for k, v in self.bricks_reg.items()}
        d["t_viim"] = self.last_hv[0] if self.last_hv else None
        return d

    def _load_state(self, d: dict):
        for k in self._STATE_KEYS:
            if k in d and k not in ("brick_acc", "bricks_reg"):
                setattr(self, k, d[k])
        self.marks = d.get("merkinnat", d.get("marks", {})) or {}
        self.gaps = d.get("aukot", d.get("gaps", [])) or []
        self.notes = d.get("huomiot", d.get("notes", [])) or []
        self.t_start = d.get("t_alku", d.get("t_start"))
        self.brick_acc = {int(k): v for k, v in (d.get("brick_acc") or {}).items()}
        self.bricks_reg = {int(k): v for k, v in (d.get("bricks_reg") or {}).items()}

    def on_frame(self, t, cid, data):
        """Kutsutaan jokaisesta kehyksestä (raakadatan tallennus)."""
        if self.raw is not None:
            line = f"{t:.3f};{cid:03X};{data.hex().upper()}\n"
            try:
                self.raw.write(line)
                if self.raw_hash is not None:
                    self.raw_hash.update(line.encode("ascii"))
            except (ValueError, OSError):
                pass

    # ------------------------------------------------------------------
    def _set_phase(self, vaihe, t):
        self.vaihe = vaihe
        self.t_phase = t
        names = dict(VAIHEET[self.tyyppi])
        if self.test_id and vaihe in names:
            self._event(t, f"Vaihe: {names[vaihe]}")
            msg = {"odota_lataus": "Lepojakso on valmis. Aseta latausraja 100 %:iin ja aloita lataus.",
                   "lataus": "Lataus on alkanut. Mittaus jatkuu itsestään.",
                   "lepo_loppu": "Akku on täynnä. Mittaus jatkuu lepojaksolla.",
                   "ajo": "Lähtöarvot on tallennettu. Voit aloittaa ajon.",
                   "lepo_ajo_loppu": "Ajo on päättynyt. Pidä auto paikallaan lepojakson ajan.",
                   "odotus": "Lähtöarvot on tallennettu. Jätä auto seisomaan ilman latausta.",
                   "pikalataus": "Pikalataus on alkanut. Mittaus jatkuu itsestään."}.get(vaihe)
            if msg:
                self.app.notify("vaiheet", names[vaihe], msg)
        self._persist_state()

    def _event(self, t, txt):
        if self.test_id:
            self.app.storage.add_event(self.test_id, t, txt)

    def _persist_state(self, tila: str | None = None):
        if not self.test_id:
            return
        fields = {"tulos": {"keskeneräinen": self._state_dict()}}
        if tila:
            fields["tila"] = tila
        self.app.storage.update_test(self.test_id, **fields)

    def _lepo_kennoarvot(self, t) -> tuple[list, int]:
        """Kennoryhmien jännitteet levosta: kunkin ryhmän levon jälkimmäisen puoliskon lukemien keskiarvo, tai jos
        ryhmää ei luettu silloin, sen viimeisin levossa luettu arvo. Ennen lepoa (kuormassa) luettuja arvoja ei
        käytetä: auto ei välttämättä lähetä levossa kaikkia ryhmiä heti uudelleen, ja vanha kuormitettu lukema
        näkyisi virheellisesti poikkeavana ryhmänä. Palauttaa myös pienimmän ryhmäkohtaisen lukemien määrän."""
        rs = self.rest_since
        st = self.app.decoder.state
        n = st.brick_count or (max(st.bricks) if st.bricks else 0)
        puoli = rs + (t - rs) / 2
        out, kpl = [], []
        for k in range(1, n + 1):
            lst = [(tt, v) for tt, v in self._lepo_kennot.get(k, ()) if tt >= rs]
            myoh = [v for tt, v in lst if tt >= puoli]
            out.append(sum(myoh) / len(myoh) if myoh else (lst[-1][1] if lst else None))
            kpl.append(len(lst))
        return out, (min(kpl) if kpl else 0)

    def _snapshot(self, t, nimi):
        d = self.app.decoder
        snap = d.snapshot()
        if self.rest_since is not None and t >= self.rest_since:
            # Levossa: vain levon aikana luetut arvot (ks. _lepo_kennoarvot)
            snap["kennot"], snap["kennot_naytteita"] = self._lepo_kennoarvot(t)
            snap["kennot_levosta"] = True
        else:
            # Vain viimeisen kahden minuutin aikana luetut kennoarvot: kaikki kennoryhmät luetaan kaikilla alustoilla
            # tätä tiheämmin, joten vanhemmat arvot ovat edelliseltä yhteydeltä tai pysähtyneestä viestistä.
            # (Simulaattorin nopeutettu aika venyttää lukukierroksen samassa suhteessa.)
            src = self.app.source
            snap["kennot"] = d.bricks_list(max_ika=120.0 * max(1.0, float(getattr(src, "accel", 1.0) or 1.0)))
        self.app.storage.add_snapshot(self.test_id, t, nimi, snap)
        self.last_snapshot_t = t
        return snap

    # ------------------------------------------------------------------
    def _on_hv(self, t, v, i):
        with self.lock:
            if not self.active or self.finishing:
                return
            if t - self._vin_tark_t >= 5.0:
                self._vin_tark_t = t
                if self._vaara_auto(t):
                    return
            if "jatkotauko" in self.marks:
                self._check_pause_charging(t)
            src = self.app.source
            max_gap = src.max_gap if src else 5.0
            if self.last_hv:
                lt, lv, li = self.last_hv
                dt = t - lt
                if 0 < dt <= max_gap:
                    p = (v * i + lv * li) / 2          # W, + = purku
                    ia = (i + li) / 2
                    if p < 0:
                        self.e_in += -p * dt / 3.6e6
                        self.ah_in += -ia * dt / 3600
                        self.i2_in += ia * ia * dt
                    else:
                        self.e_out += p * dt / 3.6e6
                        self.ah_out += ia * dt / 3600
                        self.i2_out += ia * ia * dt
                    if self.vaihe == "lataus":
                        if p < 0:
                            self.ch_e_neg += -p * dt / 3.6e6
                            self.ch_ah_neg += -ia * dt / 3600
                        else:
                            self.ch_e_pos += p * dt / 3.6e6
                            self.ch_ah_pos += ia * dt / 3600
                        self.ch_i2 += ia * ia * dt
                        self.ch_seconds += dt
                elif dt > max_gap and self.vaihe != "lataus":
                    self.aukot_s += dt
                    if self.vaihe in AJO_VAIHEET:
                        self._katko_ajossa(lt, t, dt)
                elif dt > max_gap and self.vaihe == "lataus":
                    # Katkon jälkeinen energialukema otetaan vasta, kun akunhallinnan
                    # energiaviesti on ehditty vastaanottaa uudelleen.
                    g = {"alku": lt, "loppu": t, "kesto_s": dt,
                         "ner_alku": self.marks.get("_ner_last"), "ner_loppu": None,
                         "_e_mark": self.e_in - self.e_out}
                    if self.app.decoder.state.platform not in (None, "m3", "sx"):
                        # Kyselyihin vastaavat autot: katkon jälkeen arvot luetaan uudelleen, laskurit siltaavat katkon
                        g["laskurit_alku"] = self._cnt_prev
                        g["e_ennen_katkoa"] = (self.e_in - self.e_out) - self._cnt_e if self._cnt_prev else 0.0
                        self.app.decoder.vanhenna()
                    self.gaps.append(g)
                    self._event(t, f"Mittausdatassa {dt:.0f} s:n katko latauksen aikana")
                    self.app.notify("ongelmat", "Katko mittausdatassa",
                                    f"Autosta ei saatu tietoja {dt / 60:.0f} minuuttiin. Mittaus jatkuu.")
            self.last_hv = (t, v, i)
            if self.vaihe in ("ajo", "kuormitus", "pikalataus"):
                self._pack_win.append((t, i, v))
                if t - self._pack_win[0][0] >= REG_WINDOW_S / 2:
                    _reg_add(self.pack_reg, self._pack_win)
                    self._pack_win = []
            elif self._pack_win:
                _reg_add(self.pack_reg, self._pack_win)
                self._pack_win = []
            pk = v * i / 1000
            self.p_max_kw = max(self.p_max_kw, pk)
            self.p_min_kw = min(self.p_min_kw, pk)
            # Vaihepäätökset (lepo, ajon alku, kuorma, lataus) tehdään viiden viimeisimmän virtalukeman mediaanista:
            # yksittäinen vioittunut viesti (esim. −321 A seisovassa autossa) ei aloita ajoa eikä nollaa lepoa.
            # Energian integrointi käyttää jokaista lukemaa sellaisenaan.
            self._i_hist.append(i)
            if len(self._i_hist) > 5:
                del self._i_hist[0]
            jarj = sorted(self._i_hist)
            i_raw, i = i, jarj[(len(jarj) - 1) // 2]
            self._i_pat = i
            if abs(i) >= KUORMA_A and not self._in_load:
                self._in_load = True
                self.load_events += 1
            elif abs(i) < KUORMA_A * 0.5:
                self._in_load = False
            st = self.app.decoder.state
            kysely = st.platform not in (None, "m3", "sx")
            for g in self.gaps:
                if kysely:
                    # Kyselyihin vastaavat autot: katkon jälkeen arvot on hylätty (vanhenna) tai luettu uudelleen
                    # yhdistettäessä, joten luettu arvo on katkon jälkeinen. Laskurit ensisijaisesti, muuten akunhallinnan
                    # jäljellä oleva energia.
                    if "_e_mark" in g and (_cnt(st) is not None if g.get("laskurit_alku")
                                           else st.nominal_remaining_kwh is not None):
                        since = (self.e_in - self.e_out) - g.pop("_e_mark")
                        if st.nominal_remaining_kwh is not None and g.get("ner_alku") is not None:
                            g["ner_loppu"] = st.nominal_remaining_kwh - since
                        if g.get("laskurit_alku") and _cnt(st):
                            g["laskurit_loppu"] = _cnt(st)
                            g["e_jatkon_jalkeen"] = since
                    continue
                seen = self.app.decoder.seen.get(self.app.decoder.energy_id()) or {}
                if g.get("ner_loppu") is None and "_e_mark" in g and seen.get("last", 0) > g["loppu"] \
                        and st.nominal_remaining_kwh is not None:
                    since = (self.e_in - self.e_out) - g.pop("_e_mark")
                    g["ner_loppu"] = st.nominal_remaining_kwh - since
                    if g.get("laskurit_alku") and _cnt(st):
                        # laskurit luettu tauon jälkeen: jatkon jälkeen jo mitattu energia vähennetään
                        g["laskurit_loppu"] = _cnt(st)
                        g["e_jatkon_jalkeen"] = since
            if self.vaihe == "lataus":
                self.marks["_ner_last"] = st.nominal_remaining_kwh
            # Elinkaarilaskurit päivittyvät harvoin (kyselyautoilla noin minuutin välein): muistetaan, mihin
            # integroituun energiaan viimeisin laskurilukema kuuluu, jotta katkon siltaus ei laske samaa energiaa kahdesti.
            _c = _cnt(st)
            if _c is not None and _c != self._cnt_prev:
                self._cnt_prev, self._cnt_e = _c, self.e_in - self.e_out
            if abs(i_raw) < 1.0:
                self.last_rest = (t, v, i_raw)
            if i_raw > AJOVIRTA_A:
                self._ajovirta_t = t      # akusta otettiin selvästi virtaa (ajo): latausta ei tunnisteta heti tämän jälkeen

            self._phase_logic(t, v, i)

            if t - self.last_sample_t >= SAMPLE_INTERVAL:
                self.last_sample_t = t
                self.pending_samples.append((
                    t, self.vaihe, v, i_raw, st.soc_ui, st.soc_avg, st.nfp_kwh, st.nominal_remaining_kwh,
                    st.temp_min, st.temp_max, st.cell_v_min, st.cell_v_max,
                    self.e_in, self.e_out, self.ah_in))
                if len(self.pending_samples) >= 12:
                    self.flush()
            if self.vaihe not in ("valmis",) and t - self.last_snapshot_t >= SNAPSHOT_INTERVAL:
                self._snapshot(t, f"seuranta_{self.vaihe}")

    def _on_brick(self, t, k, v, i):
        """Juuri luettu kennoryhmän jännite ja samanhetkinen virta.

        Levossa jännitteet keskiarvoistetaan (jokainen viesti kerran). Kuormassa niistä määritetään
        kennoryhmäkohtainen sisäinen resistanssi.
        """
        if not self.active or self.finishing:
            return
        if self.rest_since is not None and t >= self.rest_since and i is not None and abs(i) < 20:
            lst = self._lepo_kennot.setdefault(k, [])
            lst.append((t, v))
            if len(lst) > 400:
                del lst[0]
        if self.collect_bricks:
            acc = self.brick_acc.setdefault(k, [0.0, 0, 0.0])
            if len(acc) < 3:
                acc.append(0.0)
            acc[0] += v
            acc[1] += 1
            acc[2] += v * v
        if self.vaihe not in ("ajo", "kuormitus", "pikalataus"):
            if self._brick_win:
                self._flush_reg()
            return
        w = self._brick_win.setdefault(k, [])
        w.append((t, i, v))
        if t - w[0][0] >= REG_WINDOW_S:
            _reg_add(self.bricks_reg.setdefault(k, [0, 0.0, 0.0, 0.0]), w)
            self._brick_win[k] = []
        if i >= KUORMA_A and (self.v_min_load is None or v < self.v_min_load[0]):
            self.v_min_load = (v, k, i)

    def _flush_reg(self):
        for k, w in self._brick_win.items():
            if w:
                _reg_add(self.bricks_reg.setdefault(k, [0, 0.0, 0.0, 0.0]), w)
        self._brick_win = {}
        if self._pack_win:
            _reg_add(self.pack_reg, self._pack_win)
            self._pack_win = []

    def flush(self):
        if self.test_id and self.pending_samples:
            self.app.storage.add_samples(self.test_id, self.pending_samples)
            self.pending_samples = []
            if self.tyyppi in JATKETTAVAT and not self.finishing:
                self._persist_state()
        if self.raw:
            try:
                self.raw.flush()
            except (ValueError, OSError):
                pass

    # ------------------------------------------------------------------
    def _phase_logic(self, t, v, i):
        if self.vaihe == "mittarilukema":
            return                   # odotetaan käyttäjän syöttämää mittarilukemaa
        s = self.app.settings
        st = self.app.decoder.state
        if self.tyyppi == PIKA:
            self._quick_logic(t, i)
            return
        if self.vaihe in ("lepo_ajo_alku", "ajo", "lepo_ajo_loppu"):
            self._drive_logic(t, v, i)
            return
        if self.tyyppi == KUORMITUS:
            self._load_logic(t, i)
            return
        if self.tyyppi == PIKALATAUS:
            self._dc_logic(t, v, i)
            return
        if self.tyyppi == ITSEPURKAUS:
            self._self_discharge_logic(t, i)
            return

        # Lataus: virta akkuun, eikä akusta ole otettu ajovirtaa viimeiseen minuuttiin. Ajon jarrutus lataa akkua
        # hetkellisesti, mutta ajossa akusta otetaan virtaa jatkuvasti välissä; latauskaapelissa auto seisoo.
        charging = i < -LATAUS_VIRTA_A and self._ei_ajoa(t)
        resting = abs(i) < LEPO_VIRTA_A

        if charging:
            if self.charge_since is None:
                self.charge_since = t
                self._charge_mark = (self.e_in, self.ah_in, self.i2_in, self.e_out, self.ah_out)
                self._charge_mark_cnt = st.counters_raw
        else:
            self.charge_since = None

        if self.vaihe == "lepo_alku":
            if resting:
                self.rest_since = self.rest_since or t
                if t - self.rest_since >= s["lepo_alku_min"] * 60:
                    self._end_start_rest(t, skipped=False)
            else:
                if self.rest_since and not charging:
                    self._event(t, "Virta kasvoi lepojakson aikana, lepojakso alkaa alusta")
                self.rest_since = None
            if self.charge_since and t - self.charge_since >= 10:
                self._end_start_rest(t, skipped=True)
                self._begin_charge(t)

        elif self.vaihe == "odota_lataus":
            if self.charge_since and t - self.charge_since >= 10:
                self._begin_charge(t)

        elif self.vaihe == "lataus":
            ch_t = t - self.marks["lataus_alku_t"]
            if ch_t < 600 and i > AJOVIRTA_A:
                self._ajo_latauksessa = self._ajo_latauksessa or t
                if t - self._ajo_latauksessa >= 30:
                    # Akusta otetaan jatkuvasti virtaa heti latauksen tunnistamisen jälkeen: kyse oli jarrutuksesta
                    # ajossa, ei latauksesta. Palataan odottamaan latauksen alkua.
                    self._ajo_latauksessa = None
                    self.charge_since = None
                    self.r_window = []
                    self._event(t, "Akusta otetaan virtaa, joten lataus ei ollut alkanut. Mittaus odottaa latauksen alkua.")
                    self._set_phase("odota_lataus", t)
                    return
            else:
                self._ajo_latauksessa = None
            if 5 <= ch_t <= 90 and charging:
                self.r_window.append((v, i, self.ah_in - self.marks.get("ah_in_ennen", self.ah_in)))
            if i > -0.5:
                self.idle_since = self.idle_since or t
            else:
                self.idle_since = None
            done = bool(st.full_charge_complete) and ch_t > 120
            soc = st.soc_avg or 0
            if st.platform not in (None, "m3", "sx"):
                # Kyselyihin vastaavien autojen akunhallinnan varaustila voi jäädä täydessä akussa alle 100 %;
                # näytön arvo on 100 %
                soc = max(soc, st.soc_ui or 0)
            if self.idle_since and t - self.idle_since >= 300 and soc >= 97.0:
                done = True
            if self.idle_since and t - self.idle_since >= 600 and soc < 97.0 and "tauko" not in self.marks:
                self.marks["tauko"] = t
                self._event(t, "Lataus on keskeytynyt ennen täyttä akkua. Mittaus odottaa latauksen jatkumista.")
                self.app.notify("ongelmat", "Lataus keskeytyi",
                                "Lataus pysähtyi ennen täyttä akkua. Tarkista latauskaapeli ja latausraja.")
            if self.idle_since is None and "tauko" in self.marks:
                self._event(t, "Lataus jatkuu")
                self.marks.pop("tauko")
            if done:
                self._end_charge(t)

        elif self.vaihe == "lepo_loppu":
            if resting:
                self.rest_since = self.rest_since or t
                if t - self.rest_since >= s["lepo_loppu_min"] * 60:
                    self._finish(t)
            else:
                self.rest_since = None

    def _quick_logic(self, t, i):
        d = self.app.decoder
        self.collect_bricks = True
        elapsed = t - self.quick_started
        st = d.state
        n = st.brick_count or 0
        counts = [self.brick_acc.get(k, [0, 0])[1] for k in range(1, n + 1)] if n else []
        enough_cells = n > 0 and counts and min(counts) >= 10
        enough_energy = st.nfp_kwh is not None and st.soc_avg is not None
        # Jos auto ei ilmoita akun kuntoa lainkaan, sitä ei jäädä odottamaan (tulos hylätään ja krediitit palautetaan).
        kunto_puuttuu = getattr(self.app, "kunto_puuttuu", lambda: False)()
        # Kennoryhmät verrataan levossa, kun erot ovat tasaantuneet. Lepo = akun virta alle 3 A kuten muissa
        # mittauksissa (ilmastointi ja muut sähkölaitteet pois päältä). Merkeillä, joiden akunhallinta vastaa vain auton
        # ollessa päällä (kyselyalustat), pumput ja 12 V:n akun lataus voivat pitää virran tämän yli: niillä
        # hyväksytään minuutin jälkeen enintään PIKA_VARA_A, ja kuorma kerrotaan raportissa. Teslalla virta laskee
        # aina lepotasolle, kun ilmastointi sammutetaan, joten vaatimus on aina 3 A.
        if not self._pika_vara and self._pika_vara_sallittu() and self.rest_since is None and elapsed >= PIKA_VARA_S:
            self._pika_vara = True
        lepo = abs(i) < (PIKA_VARA_A if self._pika_vara else LEPO_VIRTA_A)
        if lepo and self._pika_vara:
            self._pika_virrat.append(abs(i))
            if len(self._pika_virrat) > 2000:
                del self._pika_virrat[::2]
        tasaantunut = self._lepo_paivita(t, lepo)
        self.marks["pika_tasaantunut"] = bool(tasaantunut)
        tiedot = enough_cells and (enough_energy or kunto_puuttuu)
        if tasaantunut:
            self._pika_tas_t = self._pika_tas_t or t
        else:
            self._pika_tas_t = None
        # Auto lähettää osan kennoryhmistä harvoin. Kun jännitteet ovat tasaantuneet ja akunhallinnan tiedot on luettu,
        # harvoin tulevia ryhmiä odotetaan minuutti ja kokonaan puuttuvia enintään kolme minuuttia.
        k = self._ika_kerroin()
        tas_s = (t - self._pika_tas_t) if self._pika_tas_t is not None else 0.0
        kaikki_nahty = n > 0 and counts and min(counts) >= 1
        energia_ok = enough_energy or kunto_puuttuu
        taydennetty = elapsed >= 60 and tasaantunut and energia_ok and n > 0 and (
            (kaikki_nahty and tas_s >= PIKA_TAYDENNYS_S * k) or tas_s >= PIKA_TAYDENNYS_MAX_S * k)
        if (elapsed >= 60 and tiedot and tasaantunut) or taydennetty or (elapsed >= 300 and not tiedot) \
                or elapsed >= LEPO_MAX_S + 60:
            if not kaikki_nahty:
                self.notes.append("Kaikkien kennoryhmien jännitteitä ei saatu luettua mittausaikana.")
            if not enough_energy:
                self.notes.append("Akunhallinnan energiatietoja ei saatu luettua mittausaikana.")
            if self._pika_virrat:
                ka = sum(self._pika_virrat) / len(self._pika_virrat)
                if ka >= LEPO_VIRTA_A:
                    self.marks["pika_kuorma_a"] = round(ka, 1)
            self._finish(t)

    def _pika_vara_sallittu(self) -> bool:
        """Kuormassa tehty pikatarkastus sallitaan vain merkeille, joiden akunhallinta vastaa vain auton ollessa päällä."""
        from . import polled  # noqa: PLC0415
        return polled.module(self.app.decoder.platform) is not None

    # -- tasaantuminen ---------------------------------------------------
    def _ika_kerroin(self) -> float:
        return max(1.0, float(getattr(self.app.source, "accel", 1.0) or 1.0))

    def _tasaantuminen(self) -> Tasaantuminen:
        if self.tas is None:
            from .analysis import _resolution  # noqa: PLC0415
            res = _resolution(self.app.decoder.state.platform)
            min_s = max(LEPO_MIN_S, LEPO_S_PER_MV * (res or 0.0)) if self.tyyppi in (AJO, PIKA_AJO, TAYSI) else LEPO_MIN_S
            self.tas = Tasaantuminen(res, min_s)
        return self.tas

    def _lepo_paivita(self, t, resting: bool) -> bool:
        """Päivittää levon ja tasaantumisen. Palauttaa True, kun lepo on riittävä (erot tasaantuneet)."""
        tas = self._tasaantuminen()
        if not resting:
            self.rest_since = None
            tas.keskeyta()
            return False
        if self.rest_since is None or tas.alku is None:
            self.rest_since = self.rest_since or t
            tas.aloita(self.rest_since)
        try:
            return tas.paivita(t, self.app.decoder, self._ika_kerroin())
        except Exception:  # noqa: BLE001
            # Tunnistuksen vika ei saa pysäyttää mittausta: lepo päättyy silloin enimmäisaikaan.
            import traceback  # noqa: PLC0415
            traceback.print_exc()
            return t - tas.alku >= LEPO_MAX_S

    # -- ajotestit -------------------------------------------------------
    def _state_mark(self, t, extra=None) -> dict:
        st = self.app.decoder.state
        m = {"t": t, "soc_avg": st.soc_avg, "soc_ui": st.soc_ui, "soc_min": st.soc_min, "soc_max": st.soc_max,
             "ner": st.nominal_remaining_kwh, "nfp": st.nfp_kwh, "laskurit": st.counters_raw,
             "km": st.odometer_km, "v": st.pack_v, "t_min": st.temp_min, "t_max": st.temp_max,
             "e_in": self.e_in, "e_out": self.e_out, "i2_out": self.i2_out, "i2_in": self.i2_in,
             "ah_in": self.ah_in, "ah_out": self.ah_out, "aukot_s": self.aukot_s, "lp": _cnt(st),
             # Energia (lataus − purku), joka on mitattu viimeisimmän elinkaarilaskurien lukeman jälkeen. Laskurit
             # päivittyvät harvoin, joten jakson päätepisteen laskurilukemaa korjataan tällä.
             "lp_ika_kwh": ((self.e_in - self.e_out) - self._cnt_e) if self._cnt_prev is not None else None}
        if extra:
            m.update(extra)
        return m

    # Ajotesti koostuu ajojaksoista. Jakso alkaa ajon alussa ja päättyy ajon jälkeiseen lepoon. Jos ajon aikana akkua
    # ladataan tai yhteys katkeaa niin, ettei katkon aikaista energiaa voida mitata, jakso päätetään viimeiseen
    # luotettavaan tilaan ja uusi jakso alkaa, kun lataus on päättynyt ja varaustila ja laskurit on luettu uudelleen.
    # Tulos lasketaan jaksojen yhteenlasketusta energiasta ja varaustilan muutoksesta, joten jaksojen väliin jäänyt
    # lataus tai mittaamaton ajo ei vaikuta tulokseen.
    def _ei_ajoa(self, t) -> bool:
        """Akusta ei ole otettu ajovirtaa viimeiseen minuuttiin (eikä auto liiku, jos nopeus tiedetään)."""
        st = self.app.decoder.state
        if st.speed_kmh is not None and st.speed_kmh > 2:
            return False
        return t - self._ajovirta_t >= EI_AJOA_S

    def _jakso_auki(self) -> bool:
        return "ajo_alku" in self.marks and "jakso_odottaa" not in self.marks

    def _nyk_alku(self) -> dict:
        return self.marks.get("jakso_alku") or self.marks.get("ajo_alku") or {}

    @staticmethod
    def _soc_n(m) -> float | None:
        """Näytön varaustila merkinnästä (tavoitteet ilmaistaan näytön varauksena)."""
        if not m:
            return None
        return m.get("soc_ui") if m.get("soc_ui") is not None else m.get("soc_avg")

    def _suljetut_dsoc(self, kentta=None) -> float:
        """Suljettujen ajojaksojen yhteenlaskettu varaustilan muutos (näytön varaus tai annettu kenttä)."""
        yht = 0.0
        for j in self.marks.get("ajojaksot") or []:
            if kentta:
                a, b = (j.get("alku") or {}).get(kentta), (j.get("loppu") or {}).get(kentta)
            else:
                a, b = self._soc_n(j.get("alku")), self._soc_n(j.get("loppu"))
            if a is not None and b is not None and a > b:
                yht += a - b
        return yht

    def _tuore(self, st, tarvitsee_laskurit: bool) -> bool:
        return st.soc_avg is not None and (not tarvitsee_laskurit or _cnt(st) is not None)

    def _laskurialusta(self) -> bool:
        a = self.marks.get("ajo_alku") or {}
        return a.get("lp") is not None or a.get("laskurit") is not None

    def _paivita_viim_mark(self, t):
        """Ajojakson mahdollinen päätepiste: päivitetään sekunnin välein, kun tiedot ovat tuoreita."""
        if "jakso_tauko" in self.marks or t - self._viim_mark_t < 1.0:
            return
        st = self.app.decoder.state
        if not self._tuore(st, self._laskurialusta()):
            return
        self._viim_mark, self._viim_mark_t = self._state_mark(t), t

    def _katko_ajossa(self, t0, t1, dt):
        """Yhteys autoon katkesi ajotestin aikana (johto irti, sovitin uudelleenyhdistyi tai auto ei vastannut)."""
        self.app.decoder.vanhenna()
        # Yksittäinen muutaman sekunnin viive vastauksessa ei ole katko; vähintään 10 s:n katkot lasketaan
        n = self.marks.get("katkot_ajossa", 0)
        if dt >= 10:
            n += 1
            self.marks["katkot_ajossa"] = n
            self._event(t1, f"Yhteys autoon oli poikki {dt:.0f} s")
        if self.vaihe in ("ajo", "lepo_ajo_loppu") and self._jakso_auki() and "jakso_tauko" not in self.marks \
                and self._viim_mark is not None:
            self.marks["jakso_tauko"] = {"t": t0, "paluu_t": t1, "kesto_s": dt, "syy": "katko", "mark": self._viim_mark}
        if dt >= 10 and n == KATKEILU_KPL and self.vaihe == "ajo":
            self.notes.append("Yhteys autoon katkeili ajon aikana. Tarkista sovittimen ja johdon kiinnitys.")
            self.app.notify("ongelmat", "Yhteys autoon katkeilee",
                            "Yhteys autoon on katkennut ajon aikana jo useita kertoja. Tarkista sovittimen ja johdon "
                            "kiinnitys.")
            halyta = getattr(self.app, "halyta", None)
            if halyta:
                halyta("Yhteys autoon katkeilee", "Tarkista sovittimen ja johdon kiinnitys.")

    def _arvioi_tauko(self, t) -> bool:
        """Katkon tai tauon jälkeen: siltautetaanko katko vai päätetäänkö ajojakso? Palauttaa True, jos ratkaisu odottaa
        vielä tuoreita tietoja (varaustila ja energialaskurit luetaan katkon jälkeen uudelleen)."""
        tk = self.marks.get("jakso_tauko")
        if not tk:
            return False
        st = self.app.decoder.state
        pre = tk.get("mark") or {}
        tarvitsee = pre.get("lp") is not None
        if not self._tuore(st, tarvitsee):
            if t - (tk.get("paluu_t") or t) < TUORE_ODOTUS_S * self._ika_kerroin():
                return True
            if st.soc_avg is None:
                return True               # ilman varaustilaa ei voi jatkaa: odotetaan edelleen
        self.marks.pop("jakso_tauko", None)
        lp0, lp1 = pre.get("lp"), _cnt(st)
        syy, ladattu = None, None
        s0, s1 = self._soc_n(pre), (st.soc_ui if st.soc_ui is not None else st.soc_avg)
        if lp0 and lp1 and (lp1[1] - lp0[1]) - 0.35 * max(lp1[0] - lp0[0], 0.0) > 0.5:
            ladattu = lp1[1] - lp0[1]
        if s0 is not None and s1 is not None and s1 - s0 >= 2.0:
            syy = "lataus"               # varaus nousi: akkua ladattiin
        elif lp0 and lp1:
            dd, dc = lp1[0] - lp0[0], lp1[1] - lp0[1]
            if dd < -0.05 or dc < -0.05:
                syy = "laskurit"
            elif ladattu is not None:
                # Latauslaskuri kasvoi selvästi enemmän kuin jarrutuksissa on mahdollista: akkua ladattiin
                syy = "lataus"
        elif (tk.get("syy") == "tauko" or (tk.get("kesto_s") or 0) > KATKO_SILTA_S
              or (lp0 is not None and lp1 is None)):
            # Ilman energialaskureita katkon aikaista energiaa ei tiedetä
            syy = "katko"
        if syy is None:
            return False
        if not self._jakso_auki():
            return False
        self._sulje_jakso(pre, syy, t)
        tauko = tk.get("syy") == "tauko"
        if syy == "lataus":
            txt = (("Akkua ladattiin mittauksen tauon aikana" if tauko else "Akkua ladattiin ajon aikana") +
                   (f" ({ladattu:.1f} kWh)".replace(".", ",") if ladattu else "") +
                   ". Lataus jätetään laskennan ulkopuolelle.")
        elif tauko:
            txt = "Tauon ajalta ei saatu energiatietoja. Tauko jätetään laskennan ulkopuolelle."
        else:
            txt = "Katkon ajalta ei saatu energiatietoja. Katko jätetään laskennan ulkopuolelle."
        self._event(t, txt)
        if not (self._i_pat is not None and self._i_pat < -LATAUS_VIRTA_A):
            self._avaa_jakso(t)
        self._tarkista_tarkkuus(t)
        return False

    def _sulje_jakso(self, loppu: dict, syy: str, t):
        self.marks.setdefault("ajojaksot", []).append({"alku": self._nyk_alku(), "loppu": loppu, "syy": syy})
        self.marks.pop("jakso_alku", None)
        self.marks["jakso_odottaa"] = {"t": t, "syy": syy}
        self.rest_since = None

    def _avaa_jakso(self, t):
        self.marks["jakso_alku"] = self._state_mark(t, {"jatko": True})
        self.marks.pop("jakso_odottaa", None)
        self._viim_mark, self._viim_mark_t = self.marks["jakso_alku"], t
        nro = len(self.marks.get("ajojaksot") or []) + 1
        self._event(t, f"Mittaus jatkuu ajojaksolla {nro}")

    # -- tarkkuuden ennuste ------------------------------------------------
    def _malli(self, vehicle_id=None) -> dict:
        """Auton malli kuten raportissa: valittu malli tai valmistenumeron ja akun tietojen perusteella tunnistettu."""
        vid = vehicle_id if vehicle_id is not None else getattr(self, "vehicle_id", None)
        v = self.app.storage.vehicle(vid) or {}
        m = profiles.get(v.get("malli_id"))
        if m:
            return m
        st = self.app.decoder.state
        vin = v.get("vin") or st.vin
        if vin:
            try:
                from . import vin as vinmod  # noqa: PLC0415
                info = vinmod.decode(vin)
                if info.get("kelvollinen"):
                    m, _ = profiles.identify(info, brick_count=st.brick_count, platform=st.platform, nfp_kwh=st.nfp_kwh)
            except Exception:  # noqa: BLE001
                m = None
        return m or {}

    def _kemia(self, vehicle_id=None) -> tuple[str, float | None]:
        m = self._malli(vehicle_id)
        return m.get("kemia") or "NMC", m.get("viite_kwh")

    def _ennuste_pct(self, alku_soc: float | None, loppu_soc: float | None) -> float | None:
        """Ennuste ajotestin päätuloksen epävarmuudesta (kunto, %-yksikköä), jos ajo jatkuu tavoitteeseen asti."""
        from .analysis_ext import ennusta_epavarmuus_pct  # noqa: PLC0415
        if alku_soc is None or loppu_soc is None:
            return None
        jaksot = [(self._soc_n(j.get("alku")), self._soc_n(j.get("loppu"))) for j in self.marks.get("ajojaksot") or []]
        jaksot = [(a, b) for a, b in jaksot if a is not None and b is not None and a - b >= 0.5]
        jaksot.append((alku_soc, loppu_soc))
        chem, ref = self._kemia()
        nfp = self.app.decoder.state.nfp_kwh
        soh = min(1.0, nfp / ref) if (nfp and ref) else 1.0
        return ennusta_epavarmuus_pct(jaksot, chem, soh)

    def _tarkista_tarkkuus(self, t):
        """Ajotesti: jos raportin tarkkuusvaatimusta ei voi enää saavuttaa, mittaus päätetään heti."""
        if self.tyyppi != AJO or self.finishing:
            return
        from .analysis import TARKKUUSRAJA_PCT  # noqa: PLC0415
        st = self.app.decoder.state
        nyt = st.soc_ui if st.soc_ui is not None else st.soc_avg
        alku = self._soc_n(self._nyk_alku()) if self._jakso_auki() else nyt
        u = self._ennuste_pct(alku, self.app.settings["ajo_loppu_soc"])
        if u is None or u <= TARKKUUSRAJA_PCT:
            return
        n = len(self.marks.get("ajojaksot") or [])
        syy = (f"Ajo jakautui latauksen tai yhteyskatkojen vuoksi niin moneen osaan, ettei raportin tarkkuusvaatimusta "
               f"(±{TARKKUUSRAJA_PCT:.0f} %-yksikköä) voi enää saavuttaa." if n else
               f"Varaustila ei laske tavoitteeseen mennessä riittävästi raportin tarkkuusvaatimukseen "
               f"(±{TARKKUUSRAJA_PCT:.0f} %-yksikköä).")
        self.marks["keskeytetty_tarkkuus"] = syy
        self._event(t, "Ajotesti päätettiin. " + syy)
        hylly = True
        try:
            hylly = self.app.krediitit.hylly(self.app.storage.test(self.test_id))
        except Exception:  # noqa: BLE001
            pass
        ohje = " Tee uusi ajotesti täydestä akusta. Voit ladata ajojen välissä."
        self.app.notify("ongelmat", "Ajotesti päätettiin", syy + ohje + ("" if hylly else " Krediitit palautetaan."))
        halyta = getattr(self.app, "halyta", None)
        if halyta:
            halyta("Ajotesti päätettiin", syy)
        self._finish(t)

    def keskeyta_sovitin(self, arvio: dict):
        """Lukulaitteen tiedonsiirto on heikentynyt pysyvästi (laatu.py): mittaus päätetään heti, ettei heikko data
        vääristä tulosta. Tulosta ei tehdä raportiksi, ja krediitit palautetaan (analysis.uskottavuus)."""
        from .laatu import KESKEYTYS_SYY  # noqa: PLC0415
        with self.lock:
            if not self.active or self.finishing or "keskeytetty_sovitin" in self.marks:
                return
            src = self.app.source
            t = self.last_hv[0] if self.last_hv else (src.now() if src else time.time())
            syy = (arvio or {}).get("syy") or ""
            self.marks["keskeytetty_sovitin"] = {"syy": syy, "mittarit": dict((arvio or {}).get("mittarit") or {}),
                                                 "sovitin": dict(getattr(src, "info", None) or {})}
            self._event(t, KESKEYTYS_SYY + (" " + syy if syy else ""))
            hylly = True
            try:
                hylly = self.app.krediitit.hylly(self.app.storage.test(self.test_id))
            except Exception:  # noqa: BLE001
                pass
            ohje = " Tarkista lukulaitteen kiinnitys tai käytä luotettavampaa lukulaitetta, ja tee mittaus uudelleen."
            self.app.notify("ongelmat", "Mittaus keskeytettiin",
                            KESKEYTYS_SYY + ohje + ("" if hylly else " Krediitit palautetaan."))
            halyta = getattr(self.app, "halyta", None)
            if halyta:
                halyta("Mittaus keskeytettiin", KESKEYTYS_SYY)
            self._finish(t)

    def itsepurkaus_tunnit(self, s: dict) -> float:
        """Itsepurkaustestin seisonnan kesto. Merkeillä, joiden kennojännite ilmoitetaan 1 mV:n portain (MEB, Leaf,
        Ariya), seisonta kestää vähintään 12 tuntia: silloin yksi porras on alle vuodon rajan (0,3 %/vrk), ja todellinen
        vuoto erottuu pyöristyksestä."""
        from . import polled  # noqa: PLC0415
        pm = polled.module(self.app.decoder.state.platform)
        return max(float(s["itsepurkaus_tunnit"]), polled.itsepurkaus_min_h(pm))

    def keskeyta_varaustila(self, poikkeama: dict):
        """Auton ilmoittama varaustila ei vastaa kennojännitteitä (varaustila.py): mittaus päätetään heti, ettei väärä
        varaustila vääristä tulosta. Tulosta ei tehdä raportiksi, ja krediitit palautetaan (analysis.uskottavuus)."""
        from .varaustila import SYY  # noqa: PLC0415
        with self.lock:
            if not self.active or self.finishing or "keskeytetty_varaustila" in self.marks:
                return
            src = self.app.source
            t = self.last_hv[0] if self.last_hv else (src.now() if src else time.time())
            self.marks["keskeytetty_varaustila"] = dict(poikkeama or {})
            self._event(t, SYY)
            hylly = True
            try:
                hylly = self.app.krediitit.hylly(self.app.storage.test(self.test_id))
            except Exception:  # noqa: BLE001
                pass
            ohje = " Mittauksen tiedot lähetetään kehitykseen, ja tuki korjataan seuraavaan versioon."
            self.app.notify("ongelmat", "Mittaus keskeytettiin", SYY + ohje + ("" if hylly else " Krediitit palautetaan."))
            halyta = getattr(self.app, "halyta", None)
            if halyta:
                halyta("Mittaus keskeytettiin", SYY)
            self._finish(t)

    def lahtovaraus_min(self, vehicle_id=None) -> float | None:
        """Pienin lähtövaraus (näytön %), jolla ajotesti voi täyttää raportin tarkkuusvaatimuksen."""
        from .analysis import TARKKUUSRAJA_PCT  # noqa: PLC0415
        from .analysis_ext import ennusta_epavarmuus_pct  # noqa: PLC0415
        chem, ref = self._kemia(vehicle_id)
        nfp = self.app.decoder.state.nfp_kwh
        soh = min(1.0, nfp / ref) if (nfp and ref) else 1.0
        loppu = self.app.settings["ajo_loppu_soc"]
        for alku in range(int(loppu) + 10, 101):
            if ennusta_epavarmuus_pct([(float(alku), float(loppu))], chem, soh) <= TARKKUUSRAJA_PCT:
                return float(alku)
        return None

    def _tarkista_lahtovaraus(self, vehicle_id):
        """Ajotestiä ei aloiteta, jos varaus on niin pieni, ettei tulos voi täyttää tarkkuusvaatimusta."""
        st = self.app.decoder.state
        nyt = st.soc_ui if st.soc_ui is not None else st.soc_avg
        if nyt is None:
            return
        tarve = self.lahtovaraus_min(vehicle_id)
        if tarve is None or nyt + 0.5 >= tarve:
            return
        raise RuntimeError(f"Akun varaus on nyt {nyt:.0f} %. Ajotestiin tarvitaan vähintään {tarve:.0f} %:n lähtövaraus, "
                           "jotta varaus ehtii laskea ajossa riittävästi tarkkaan tulokseen. Lataa akku ja aloita "
                           "ajotesti sitten.")

    def _drive_target_reached(self) -> bool:
        st = self.app.decoder.state
        s = self.app.settings
        # Tavoitteet ilmaistaan auton näytön varauksena, jotta ne vastaavat sitä, mitä kuljettaja näkee
        soc = st.soc_ui if st.soc_ui is not None else st.soc_avg
        soc0 = self._soc_n(self._nyk_alku())
        if soc is None or soc0 is None:
            return False
        if self.tyyppi == PIKA_AJO:
            kertynyt = self._suljetut_dsoc() + (soc0 - soc if self._jakso_auki() else 0.0)
            return kertynyt >= s["pika_ajo_soc"]
        if self.tyyppi == TAYSI:
            return soc <= s["kapasiteetti_lahto_soc_max"]
        return soc <= s["ajo_loppu_soc"]

    def _drive_logic(self, t, v, i):
        resting = abs(i) < LEPO_VIRTA_A
        st = self.app.decoder.state
        if self.vaihe == "lepo_ajo_alku":
            if st.soc_avg is None:
                self._lepo_paivita(t, resting)    # varaustila ei vielä luettu: ajo alkaa, kun se on saatu
                return
            if resting:
                if self._lepo_paivita(t, True):
                    self._begin_drive(t, skipped=False)
            elif not self._ajo_odottaa_lepoa(t):
                # Auto lähti liikkeelle: kapasiteetin mittaus ei riipu levosta, kennoryhmät verrataan ajon jälkeen
                self._event(t, "Auto lähti liikkeelle ennen lepojakson loppua")
                self._begin_drive(t, skipped=True)
            else:
                self._lepo_paivita(t, False)      # pieni kulutus (esim. ilmastointi): lepo alkaa alusta
            return
        if self._arvioi_tauko(t):
            if self.vaihe == "lepo_ajo_loppu":
                self._lepo_paivita(t, resting)
            return                             # katkon jälkeisiä tietoja odotetaan
        if self.finishing or not self.active:
            return
        if i >= -LATAUS_VIRTA_A:
            self._paivita_viim_mark(t)
        if self.vaihe == "ajo":
            charging = i < -LATAUS_VIRTA_A and not (st.speed_kmh is not None and st.speed_kmh > 2)
            if charging:
                if self.charge_since is None:
                    self.charge_since = t
                    self._lataus_mark = self._viim_mark if self._jakso_auki() else None
                if not self._ei_ajoa(t):
                    self._lataus_mark = self._viim_mark if self._jakso_auki() else None
                self._ei_latausta_t = None
            else:
                self.charge_since = None
                self._ei_latausta_t = self._ei_latausta_t or t
            if (self.charge_since and t - self.charge_since >= LATAUS_VALISSA_S and self._jakso_auki()
                    and self._ei_ajoa(t)):
                if self.tyyppi == TAYSI and self._drive_target_reached():
                    # Latauskaapeli kytkettiin heti ajon jälkeen: purkuosuus päättyy tähän
                    self._end_drive(t, skipped=True)
                    return
                loppu = self._lataus_mark or self._viim_mark
                if loppu is not None:
                    self._sulje_jakso(loppu, "lataus", t)
                    self.marks["ladattu_valissa"] = self.marks.get("ladattu_valissa", 0) + 1
                    self._event(t, "Akkua ladataan. Lataus jätetään laskennan ulkopuolelle, ja mittaus jatkuu, "
                                   "kun lataus päättyy.")
                else:
                    self.marks["ladattu_ajossa"] = t
                    self.notes.append("Akkua ladattiin ajotestin aikana. Tulos on tavallista epävarmempi.")
                    self._event(t, "Akkua ladattiin ajotestin aikana")
            if "jakso_odottaa" in self.marks:
                # Uusi ajojakso alkaa, kun lataus on päättynyt ja varaustila ja laskurit on luettu
                if (not charging and self._ei_latausta_t is not None
                        and t - self._ei_latausta_t >= JATKO_EI_LATAUSTA_S
                        and self._tuore(st, self._laskurialusta())):
                    self._avaa_jakso(t)
                    self._tarkista_tarkkuus(t)
                return
            if self._drive_target_reached():
                if "tavoite" not in self.marks:
                    self.marks["tavoite"] = t
                    self._event(t, "Ajon tavoite saavutettu")
                    self.app.notify("vaiheet", "Ajo riittää", "Ajon tavoite on saavutettu. Pysäköi auto.")
                if resting:
                    self.rest_since = self.rest_since or t
                    if t - self.rest_since >= 60:
                        self._end_drive(t, skipped=False)
                else:
                    self.rest_since = None
            return
        if self.vaihe == "lepo_ajo_loppu":
            # Latauskaapeli kytkettiin ajon jälkeen ennen levon loppua: ajojakso päättyy latauksen alkuun
            if i < -LATAUS_VIRTA_A and not (st.speed_kmh is not None and st.speed_kmh > 2):
                if self.charge_since is None:
                    self.charge_since = t
                    self._lataus_mark = self._viim_mark if self._jakso_auki() else None
                if t - self.charge_since >= LATAUS_VALISSA_S and self._jakso_auki():
                    loppu = self._lataus_mark or self._viim_mark
                    if loppu is not None:
                        self._sulje_jakso(loppu, "lataus", t)
                        self._event(t, "Akkua ladataan ajon jälkeen. Lataus jätetään laskennan ulkopuolelle.")
            else:
                self.charge_since = None
            if self._lepo_paivita(t, resting):
                self._finish(t)

    def _ajo_odottaa_lepoa(self, t) -> bool:
        """Ennen ajoa virta voi olla hetken yli 3 A (esim. ilmastointi). Ajo alkaa vasta, kun virta on selvästi ajoa."""
        i = self._i_pat if self._i_pat is not None else self.app.decoder.state.pack_i
        return i is not None and abs(i) < 20

    def _begin_drive(self, t, skipped: bool, kasin: bool = False):
        rest_min = ((t - self.rest_since) / 60) if self.rest_since else 0.0
        tas = self._tasaantuminen()
        self._snapshot(t, "ajo_alku")
        self.marks["ajo_alku"] = self._state_mark(t, {"lepo_min": rest_min, "ohitettu": skipped, "kasin": kasin,
                                                      "tasaantunut": bool(tas.valmis and not skipped),
                                                      "tasaantuminen": tas.tila(t)})
        self._viim_mark, self._viim_mark_t = self.marks["ajo_alku"], t
        self.rest_since = None
        tas.keskeyta()
        self._set_phase("ajo", t)
        self._tarkista_tarkkuus(t)

    def _end_drive(self, t, skipped: bool):
        """Ajo-osuus päättyy. Ajotesteissä seuraa lepo, täydessä testissä lepo ennen latausta."""
        self.marks["ajo_paattyi"] = t
        self.rest_since = None
        if self.tyyppi == TAYSI:
            if skipped:
                # Lataus alkoi suoraan: purkuosuuden loppu on latauksen alku
                self.marks["ajo_loppu"] = self._state_mark(t, {"lepo_min": 0.0, "ohitettu": True})
                self.notes.append("Lataus aloitettiin heti ajon jälkeen ilman lepojaksoa.")
            self._set_phase("lepo_alku", t)
        else:
            self._set_phase("lepo_ajo_loppu", t)

    # -- kuormitustesti ----------------------------------------------------
    def _load_logic(self, t, i):
        s = self.app.settings
        if self.vaihe == "kuorma_lepo":
            d = self.app.decoder
            self.collect_bricks = True
            n = d.state.brick_count or 0
            ready = n and min((self.brick_acc.get(k, [0, 0])[1] for k in range(1, n + 1)), default=0) >= 5
            if (ready and t - self.quick_started >= 30) or t - self.quick_started >= 180:
                self.marks["kuorma_lepo"] = self._state_mark(t, {"kennot": [
                    (self.brick_acc[k][0] / self.brick_acc[k][1]) if k in self.brick_acc else None
                    for k in range(1, (n or max(self.brick_acc or {0: 0})) + 1)]})
                self.collect_bricks = False
                self._set_phase("kuormitus", t)
            return
        if self.vaihe == "kuormitus":
            if self.load_events >= s["kuormitus_tapahtumat"] and abs(i) < LEPO_VIRTA_A:
                self.rest_since = self.rest_since or t
                if t - self.rest_since >= 20:
                    self._finish(t)
            else:
                self.rest_since = None

    # -- pikalataustesti -------------------------------------------------
    def _dc_logic(self, t, v, i):
        st = self.app.decoder.state
        p_kw = -v * i / 1000
        if self.vaihe == "odota_pikalataus":
            if p_kw > 20:
                self.charge_since = self.charge_since or t
                if t - self.charge_since >= 5:
                    self.marks["pikalataus_alku"] = self._state_mark(t)
                    self._set_phase("pikalataus", t)
            else:
                self.charge_since = None
            return
        if self.vaihe == "pikalataus":
            if t - self.last_curve_t >= 10:
                self.last_curve_t = t
                bricks = [x for x in st.bricks.values() if x]
                self.curve.append([t, st.soc_avg, round(max(p_kw, 0.0), 2), st.temp_max,
                                   round((max(bricks) - min(bricks)) * 1000, 1) if bricks else None])
            if p_kw < 3:
                self.idle_since = self.idle_since or t
                if t - self.idle_since >= 60:
                    self._finish(t)
            else:
                self.idle_since = None

    # -- itsepurkaustesti ------------------------------------------------
    def _avg_bricks(self) -> list:
        n = self.app.decoder.state.brick_count or (max(self.brick_acc) if self.brick_acc else 0)
        return [(self.brick_acc[k][0] / self.brick_acc[k][1]) if k in self.brick_acc else None
                for k in range(1, n + 1)]

    def _noise_bricks(self) -> tuple[list, list]:
        """Kennoryhmien jännitelukemien keskihajonta (V) ja näytteiden määrä."""
        n = self.app.decoder.state.brick_count or (max(self.brick_acc) if self.brick_acc else 0)
        sd, cnt = [], []
        for k in range(1, n + 1):
            a = self.brick_acc.get(k)
            if not a or len(a) < 3 or a[1] < 2:
                sd.append(None)
                cnt.append(a[1] if a else 0)
                continue
            sd.append(math.sqrt(max(a[2] / a[1] - (a[0] / a[1]) ** 2, 0.0) * a[1] / (a[1] - 1)))
            cnt.append(a[1])
        return sd, cnt

    def _brick_mark(self) -> dict:
        sd, cnt = self._noise_bricks()
        return {"kennot": self._avg_bricks(), "kennot_sd": sd, "kennot_n": cnt}

    def _min_brick_samples(self) -> int:
        n = self.app.decoder.state.brick_count or 0
        return min((self.brick_acc.get(k, [0, 0])[1] for k in range(1, n + 1)), default=0) if n else 0

    def _self_discharge_logic(self, t, i):
        s = self.app.settings
        resting = abs(i) < LEPO_VIRTA_A
        if self.vaihe == "lepo_itse_alku":
            if resting:
                self.rest_since = self.rest_since or t
                target = s["itsepurkaus_lepo_min"] * 60
                el = t - self.rest_since
                self.collect_bricks = el >= max(0, target - 120)
                if el >= target and (self._min_brick_samples() >= 50 or el >= target + 900) and self.brick_acc:
                    self.marks["itse_alku"] = self._state_mark(t, self._brick_mark())
                    self.brick_acc = {}
                    self.collect_bricks = False
                    self.rest_since = None
                    self._set_phase("odotus", t)
            else:
                self.rest_since = None
                self.collect_bricks = False
                self.brick_acc = {}
            return
        if self.vaihe == "odotus":
            self.collect_bricks = False
            # Lataus seisonnan aikana tekee itsepurkautumisen arvioinnista epäluotettavan: merkitään ja kerrotaan
            if i < -LATAUS_VIRTA_A:
                self.charge_since = self.charge_since or t
                if t - self.charge_since >= 30 and "itse_ladattu" not in self.marks:
                    self.marks["itse_ladattu"] = t
                    self._event(t, "Akkua ladattiin seisonnan aikana. Itsepurkautumista ei voida arvioida luotettavasti.")
                    self.app.notify("ongelmat", "Akkua ladataan", "Itsepurkaustestin aikana autoa ei saa ladata. "
                                                                  "Irrota latauskaapeli ja tee testi uudelleen.")
            else:
                self.charge_since = None
            a = self.marks.get("itse_alku") or {}
            if t - a.get("t", t) >= self.itsepurkaus_tunnit(s) * 3600 and resting:
                self.brick_acc = {}
                self.marks["itse_loppu_alku"] = t
                self._set_phase("itse_loppu", t)
            return
        if self.vaihe == "itse_loppu":
            if not resting:
                return                     # odotetaan, että akku on taas levossa
            self.collect_bricks = True
            el = t - self.marks["itse_loppu_alku"]
            if (self._min_brick_samples() >= 50 and el >= 60) or el >= 900:
                self.marks["itse_loppu"] = self._state_mark(t, self._brick_mark())
                self.collect_bricks = False
                self._finish(t)

    # ------------------------------------------------------------------
    def _end_start_rest(self, t, skipped: bool):
        st = self.app.decoder.state
        snap = self._snapshot(t, "lepo_alku")
        rest_min = ((t - self.rest_since) / 60) if self.rest_since else 0.0
        self.marks["lepo_alku"] = {"t": t, "kesto_min": rest_min, "ohitettu": skipped,
                                   "vaadittu_min": self.app.settings.get("lepo_alku_min"),
                                   "soc_avg": st.soc_avg, "soc_ui": st.soc_ui, "v": st.pack_v,
                                   "kennot_ka": snap.get("brick_avg"),
                                   "t_min": st.temp_min, "t_max": st.temp_max}
        if self.tyyppi == TAYSI and "ajo_loppu" not in self.marks:
            self.marks["ajo_loppu"] = self._state_mark(t, {"lepo_min": rest_min, "ohitettu": skipped})
        if skipped:
            self.notes.append(f"Lepojakso ennen latausta jäi {rest_min:.0f} minuuttiin.")
        self.rest_since = None
        self._set_phase("odota_lataus", t)

    def _begin_charge(self, t):
        st = self.app.decoder.state
        lr = self.last_rest
        t0 = self.charge_since or t
        self.marks["lataus_alku_t"] = t0
        self.marks["lataus_alku"] = {"t": t0, "soc_avg": st.soc_avg, "soc_ui": st.soc_ui,
                                     "soc_min": st.soc_min, "soc_max": st.soc_max,
                                     "ner": st.nominal_remaining_kwh, "nfp": st.nfp_kwh,
                                     "v_lepo": lr[1] if lr else None,
                                     "t_min": st.temp_min, "t_max": st.temp_max}
        self.marks["lataus_alku"]["laskurit"] = getattr(self, "_charge_mark_cnt", None) or st.counters_raw
        # Lataus tunnistetaan 10 s viiveellä: energia lasketaan latauksen alusta
        self.ch_e_neg = self.ch_ah_neg = self.ch_i2 = 0.0
        self.ch_e_pos = self.ch_ah_pos = self.ch_seconds = 0.0
        self.idle_since = None
        mark = getattr(self, "_charge_mark", (self.e_in, self.ah_in, self.i2_in, self.e_out, self.ah_out))
        (self.marks["e_in_ennen"], self.marks["ah_in_ennen"], self.marks["i2_ennen"],
         self.marks["e_out_ennen"], self.marks["ah_out_ennen"]) = mark
        self._set_phase("lataus", t)

    def _end_charge(self, t):
        st = self.app.decoder.state
        # Lisätään latauksen tunnistusviiveen aikana kertynyt energia
        pre_e = self.e_in - self.marks.get("e_in_ennen", self.e_in)
        self.marks["lataus_loppu"] = {
            "t": t, "soc_avg": st.soc_avg, "soc_ui": st.soc_ui, "soc_min": st.soc_min,
            "soc_max": st.soc_max, "ner": st.nominal_remaining_kwh, "nfp": st.nfp_kwh,
            # Täysi: akunhallinta ilmoitti latauksen valmiiksi, tai (viestissä ei ole valmis-tietoa, kuten
            # Model S/X:n 10-bittisessä muodossa) lataus loppui itsestään yli 97 %:n varauksessa
            "taysi": bool(st.full_charge_complete) or bool(
                max(st.soc_avg or 0, (st.soc_ui or 0) if st.platform not in (None, "m3", "sx") else 0) >= 97.0
                and self.idle_since and t - self.idle_since >= 300),
            "t_min": st.temp_min, "t_max": st.temp_max,
            "laskurit": st.counters_raw,
            "e_neg": self.ch_e_neg, "e_pos": self.ch_e_pos, "ah_neg": self.ch_ah_neg,
            "ah_pos": self.ch_ah_pos, "i2": self.ch_i2, "kesto_s": self.ch_seconds,
            "e_in_kokonais": pre_e, "ah_in_kokonais": self.ah_in - self.marks.get("ah_in_ennen", self.ah_in),
            "i2_kokonais": self.i2_in - self.marks.get("i2_ennen", self.i2_in),
            "e_out_kokonais": self.e_out - self.marks.get("e_out_ennen", self.e_out),
            "ah_out_kokonais": self.ah_out - self.marks.get("ah_out_ennen", self.ah_out),
        }
        if self.r_window:
            self.marks["r_ikkuna"] = self.r_window[:]
        self._snapshot(t, "lataus_loppu")
        self.rest_since = None
        self._set_phase("lepo_loppu", t)

    # -- käyttäjän toiminnot -------------------------------------------
    def skip_phase(self):
        with self.lock:
            if not self.active or not self.last_hv:
                return
            t = self.last_hv[0]
            if self.vaihe == "lepo_alku":
                self._end_start_rest(t, skipped=True)
            elif self.vaihe == "lataus":
                self.notes.append("Lataus lopetettiin käyttäjän toimesta ennen täyttä akkua.")
                self._end_charge(t)
            elif self.vaihe == "lepo_loppu":
                rest_min = ((t - self.rest_since) / 60) if self.rest_since else 0
                self.notes.append(f"Lepojakso latauksen jälkeen jäi {rest_min:.0f} minuuttiin.")
                self._finish(t)
            elif self.vaihe == "keruu":
                self._finish(t)
            elif self.vaihe == "lepo_ajo_alku":
                self._begin_drive(t, skipped=True, kasin=True)
            elif self.vaihe == "ajo":
                self._end_drive(t, skipped=False)
            elif self.vaihe == "lepo_ajo_loppu":
                # Raportti tehdään heti; jos erot eivät ole tasaantuneet, kennoryhmiä ei arvioida
                self._finish(t)
            elif self.vaihe in ("kuormitus", "pikalataus"):
                self._finish(t)
            elif self.vaihe == "kuorma_lepo":
                self._load_logic(t + 999, 0.0)
            elif self.vaihe == "lepo_itse_alku":
                # Lepo lyhennetään: lähtöarvot kerätään heti (vähintään 50 näytettä kennoryhmää kohden)
                self.notes.append("Lepojakso ennen itsepurkaustestiä lyhennettiin.")
                self.rest_since = t - self.app.settings["itsepurkaus_lepo_min"] * 60

    def _vaara_auto(self, t) -> bool:
        """Mittauksen voi aloittaa ennen kuin auto on lähettänyt valmistenumeronsa. Kun numero saadaan, se verrataan
        valittuun autoon: väärästä autosta ei tehdä raporttia, vaan mittaus keskeytetään ja lupa perutaan."""
        from . import vin as vinmod  # noqa: PLC0415
        luettu = self.app.decoder.state.vin
        if not luettu or not self.test_id:
            return False
        if self._auto_vin is None:
            tst = self.app.storage.test(self.test_id) or {}
            veh = self.app.storage.vehicle(tst.get("vehicle_id")) if tst.get("vehicle_id") else None
            self._auto_vin = vinmod.normalize((veh or {}).get("vin") or "") or ""
        odotettu = self._auto_vin
        luettu = vinmod.normalize(luettu) or ""
        if not odotettu or not luettu or luettu == odotettu:
            self._vin_ero_kpl = 0
            return False
        # Yksittäinen virheellinen viesti ei saa keskeyttää mittausta: ero on nähtävä kolmessa peräkkäisessä
        # tarkistuksessa (noin 10 s).
        self._vin_ero_kpl += 1
        if self._vin_ero_kpl < 3:
            return False
        tid = self.test_id
        self._event(t, f"Mittaus keskeytettiin: autosta luettu valmistenumero {luettu} ei vastaa valitun auton "
                       f"valmistenumeroa {odotettu}. Väärästä autosta ei tehdä raporttia.")
        tyyppi, vid = self.tyyppi, self.vehicle_id
        self.cancel()
        try:
            from . import kokemukset  # noqa: PLC0415
            kokemukset.tallenna(self.app, "keskeytetty", tyyppi, vid, syy="Väärä auto: valmistenumero ei täsmää valittuun autoon.")
        except Exception:  # noqa: BLE001
            pass
        threading.Thread(target=self.app.peru_lupa, args=(tid, "Väärä auto: valmistenumero ei täsmää"),
                         name="akveri-vaara-auto", daemon=True).start()
        return True

    def cancel(self):
        with self.lock:
            if not self.active:
                return
            t = self.last_hv[0] if self.last_hv else time.time()
            self._event(t, "Mittaus keskeytettiin")
            self.flush()
            self._close_raw()
            self.app.storage.update_test(self.test_id, tila="keskeytetty", paattynyt=t,
                                         tarkiste=self._raw_digest())
            self.app.decoder.remove_hv_listener(self._on_hv)
            self.app.decoder.remove_brick_listener(self._on_brick)
            self.test_id = None
            self.vaihe = None

    def _raw_digest(self) -> str | None:
        """Raakadatan tarkiste. Jatketussa mittauksessa lasketaan koko tiedostosta."""
        if self.raw_hash is not None and self.osat == 1:
            return self.raw_hash.hexdigest()
        if not self.raw_path or not self.raw_path.exists():
            return None
        h = hashlib.sha256()
        with gzip.open(self.raw_path, "rt", encoding="ascii") as f:
            for line in f:
                if not line.startswith("#"):
                    h.update(line.encode("ascii"))
        return h.hexdigest()

    def _close_raw(self):
        if self.raw:
            try:
                self.raw.close()
            except (ValueError, OSError):
                pass
            self.raw = None

    def _mittarilukema_puuttuu(self) -> bool:
        src = self.app.source
        st = self.app.decoder.state
        from .decoder import mittarilukema_uskottava  # noqa: PLC0415
        if self.odo_kysytty or (src and src.simulated) or mittarilukema_uskottava(st.odometer_km, st.total_discharge_kwh):
            return False
        return not (self.app.storage.test(self.test_id) or {}).get("mittarilukema")

    def anna_mittarilukema(self, km):
        """Käyttäjä kirjoitti mittarilukeman (tai ilmoitti, ettei sitä tiedetä). Mittauksen lopussa kysytty lukema päättää
        mittauksen; mittauksen aikana annettu lukema tallennetaan, eikä sitä kysytä enää lopussa."""
        with self.lock:
            if not self.active or self.finishing:
                raise RuntimeError("Mittarilukemaa ei nyt kysytä.")
            if km is not None:
                self.app.storage.update_test(self.test_id, mittarilukema=km)
            self.odo_kysytty = True
            if self.vaihe == "mittarilukema":
                self._finish(time.time())

    def _finish(self, t):
        if self._mittarilukema_puuttuu() and "keskeytetty_sovitin" not in self.marks and \
                "keskeytetty_varaustila" not in self.marks:
            # Auto ei ilmoittanut mittarilukemaa: se kysytään ennen raportin tekemistä.
            self.odo_kysytty = True
            self.vaihe = "mittarilukema"
            return
        self.finishing = True
        self._flush_reg()
        hk = getattr(self.app.decoder, "hk", None) or {}
        if hk.get("kennomaara_valittu"):
            self.marks["malli_ristiriita"] = {"valittu": hk["kennomaara_valittu"], "auto": hk["cells"]}
            self.notes.append(f"Auto ilmoitti {hk['cells']} kennoryhmän jännitteet, mutta valitussa mallissa kennoryhmiä "
                              f"on {hk['kennomaara_valittu']}. Tarkista, että auton tiedoissa on valittu oikea malli.")
        snap_name = {KAPASITEETTI: "lepo_loppu", TAYSI: "lepo_loppu", PIKA: "pikatarkastus"}.get(self.tyyppi, "loppu")
        snap = self._snapshot(t, snap_name)
        if self.tyyppi in (AJO, PIKA_AJO):
            rest_min = ((t - self.rest_since) / 60) if self.rest_since else 0.0
            tas = self._tasaantuminen()
            self.marks["ajo_loppu"] = self._state_mark(t, {"lepo_min": rest_min, "tasaantunut": bool(tas.valmis),
                                                          "tasaantuminen": tas.tila(t)})
        if self.tyyppi == PIKALATAUS:
            self.marks["pikalataus_loppu"] = self._state_mark(t)
        if self.tyyppi == PIKA and snap.get("kennot_levosta"):
            # Levon aikana luetut arvot (levon jälkimmäisen puoliskon keskiarvo)
            self.app.storage.add_snapshot(self.test_id, t, "pikatarkastus_ka", snap)
        elif self.tyyppi == PIKA and self.brick_acc:
            n = self.app.decoder.state.brick_count or max(self.brick_acc)
            snap["kennot"] = [(self.brick_acc[k][0] / self.brick_acc[k][1]) if k in self.brick_acc else None
                              for k in range(1, n + 1)]
            snap["kennot_naytteita"] = min(v[1] for v in self.brick_acc.values())
            self.app.storage.add_snapshot(self.test_id, t, "pikatarkastus_ka", snap)
        if self.tyyppi in (KAPASITEETTI, TAYSI):
            st = self.app.decoder.state
            rest_min = ((t - self.rest_since) / 60) if self.rest_since else 0.0
            self.marks["lepo_loppu"] = {"t": t, "kesto_min": rest_min, "soc_avg": st.soc_avg,
                                        "vaadittu_min": self.app.settings.get("lepo_loppu_min"),
                                        "kennot_ka": snap.get("brick_avg"), "v": st.pack_v}
        self.flush()
        self._event(t, "Mittaus valmis")
        self._close_raw()
        tid = self.test_id
        self.app.decoder.remove_hv_listener(self._on_hv)
        self.app.decoder.remove_brick_listener(self._on_brick)
        self.vaihe = "valmis"
        self.app.storage.update_test(tid, tila="valmis", paattynyt=t, tarkiste=self._raw_digest())
        meta = {"merkinnat": self.marks, "aukot": self.gaps, "huomiot": self.notes,
                "t_alku": self.t_start, "t_loppu": t, "lahde": self.app.source.name if self.app.source else None,
                "sovitin": self._sovitintiedot(),
                "kuorma": {"kennot": {str(k): v for k, v in self.bricks_reg.items()}, "pakka": self.pack_reg,
                           "p_max_kw": self.p_max_kw,
                           "p_min_kw": self.p_min_kw, "v_min": self.v_min_load, "tapahtumat": self.load_events,
                           "i2_out": self.i2_out, "e_out": self.e_out, "e_in": self.e_in},
                "kayra": self.curve, "osat": self.osat}
        try:
            result = analysis.analyze_test(self.app.storage, tid, meta)
            self.app.storage.update_test(tid, tulos=result)
            analysis.learn_vehicle(self.app.storage, tid, result)
            # Ilmoitus, raportin rekisteröinti akveri.fi:hin ja tallennus kansioon (App.mittaus_valmis)
            if hasattr(self.app, "mittaus_valmis"):
                self.app.mittaus_valmis(tid, result)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            virhe = {"virhe": f"Analyysi epäonnistui: {e}", "meta": meta}
            self.app.storage.update_test(tid, tulos=virhe)
            # Tulosta ei saatu: raporttia ei rekisteröidä, ja lupa perutaan tai hyvitetään (App.mittaus_valmis)
            if hasattr(self.app, "mittaus_valmis"):
                try:
                    self.app.mittaus_valmis(tid, virhe)
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
        self.test_id = None
        self.finishing = False

    def _sovitintiedot(self) -> dict:
        """Lukulaite ja tiedonsiirron laatu mittauksen lopussa (raportti, kehitysaineisto)."""
        src = self.app.source
        if not src:
            return {}
        d = dict(src.info or {})
        lt = getattr(src, "laatutilasto", None)
        if lt:
            d["laatutilasto"] = dict(lt)
        vahti = getattr(self.app, "laatu", None)
        if vahti is not None and not src.simulated:
            v = vahti.viimeisin or {}
            d["laatu"] = {"tila": v.get("tila"), "mittarit": dict(v.get("mittarit") or {})}
        return d

    # ------------------------------------------------------------------
    def progress(self) -> dict | None:
        with self.lock:
            if not self.active:
                return None
            t = self.last_hv[0] if self.last_hv else (self.t_start or 0)
            st = self.app.decoder.state
            s = self.app.settings
            out = {
                "test_id": self.test_id, "tyyppi": self.tyyppi, "vaihe": self.vaihe,
                "vaiheet": [{"id": k, "nimi": n} for k, n in VAIHEET[self.tyyppi]],
                "kesto_s": t - (self.t_start or t), "vaihe_kesto_s": t - (self.t_phase or t),
                "e_in_kwh": self.e_in, "e_out_kwh": self.e_out, "ah_in": self.ah_in,
                "huomiot": self.notes,
            }
            if self.vaihe in ("lepo_alku", "lepo_loppu"):
                target = s["lepo_alku_min" if self.vaihe == "lepo_alku" else "lepo_loppu_min"] * 60
                out["lepo_s"] = (t - self.rest_since) if self.rest_since else 0
                out["lepo_tavoite_s"] = target
            if self.vaihe == "lataus":
                start = self.marks.get("lataus_alku", {})
                out["lataus_kwh"] = self.e_in - self.marks.get("e_in_ennen", self.e_in) + 0.0
                out["lataus_alku_soc"] = start.get("soc_avg")
                out["tauko"] = "tauko" in self.marks
                if st.soc_avg and start.get("soc_avg") is not None and st.soc_avg - start["soc_avg"] > 5:
                    # Alustava arvio ampeeritunneista ja kemian keskimääräisestä lepojännitteestä
                    ah = self.ah_in - self.marks.get("ah_in_ennen", self.ah_in)
                    v = self.app.storage.vehicle(self.vehicle_id) or {}
                    chem = (profiles.get(v.get("malli_id")) or {}).get("kemia", "NCA")
                    n = st.brick_count or 96
                    ah_full = ah / ((st.soc_avg - start["soc_avg"]) / 100)
                    out["arvio_taysi_kwh"] = ah_full * n * profiles.mean_ocv(chem, 0, 100) / 1000
            out["voi_tauottaa"] = self.can_pause()
            # Latauksen aikainen tauko siltautetaan auton elinkaaren energialaskureilla. Autot, jotka eivät ilmoita
            # niitä (Nissan Leaf, MG), eivät voi täydentää tauon aikaista latausta: tulos hylätään. Kerrotaan etukäteen.
            out["tauko_hylkaa"] = bool(self.vaihe == "lataus" and _cnt(st) is None)
            out["osat"] = self.osat
            if self.vaihe == "lepo_itse_alku":
                out["lepo_s"] = (t - self.rest_since) if self.rest_since else 0
                out["lepo_tavoite_s"] = s["itsepurkaus_lepo_min"] * 60
            if self.vaihe in ("lepo_ajo_alku", "lepo_ajo_loppu") or (self.tyyppi == PIKA and self.vaihe == "keruu"):
                out["tasaantuminen"] = self._tasaantuminen().tila(t)
            if self.vaihe in AJO_VAIHEET and "jakso_tauko" in self.marks:
                out["odottaa_tietoja"] = True     # katkon jälkeen varaustila ja laskurit luetaan uudelleen
            if self.vaihe == "ajo":
                a = self.marks.get("ajo_alku") or {}
                a_soc = self._soc_n(a)
                out["ajo_alku_soc"] = a_soc
                out["soc_nyt"] = st.soc_ui if st.soc_ui is not None else st.soc_avg
                out["ajojaksot"] = len(self.marks.get("ajojaksot") or []) + (1 if self._jakso_auki() else 0)
                if "jakso_odottaa" in self.marks:
                    out["jakso_odottaa"] = self.marks["jakso_odottaa"].get("syy")
                if self.tyyppi == PIKA_AJO:
                    out["ajo_tavoite"] = f"varaus laskee {s['pika_ajo_soc']} %-yksikköä"
                    j_soc = self._soc_n(self._nyk_alku()) if self._jakso_auki() else out["soc_nyt"]
                    jaljella = s["pika_ajo_soc"] - self._suljetut_dsoc()
                    out["ajo_tavoite_soc"] = (j_soc - jaljella) if j_soc is not None else None
                    if self._suljetut_dsoc() > 0 and out["ajo_tavoite_soc"] is not None:
                        out["ajo_alku_soc"] = out["ajo_tavoite_soc"] + s["pika_ajo_soc"]
                else:
                    lim = s["kapasiteetti_lahto_soc_max"] if self.tyyppi == TAYSI else s["ajo_loppu_soc"]
                    out["ajo_tavoite"] = f"varaus enintään {lim} %"
                    out["ajo_tavoite_soc"] = lim
                if a.get("km") and st.odometer_km:
                    out["ajo_km"] = st.odometer_km - a["km"]
                out["ajo_kwh"] = self.e_out - a.get("e_out", self.e_out)
                # Arvio tavoitteeseen jäljellä olevasta matkasta: ajon keskikulutus, tai ennen ensimmäisiä
                # kilometrejä akun koko ja tavallinen kulutus 0,18 kWh/km
                if out.get("ajo_tavoite_soc") is not None and out["soc_nyt"] is not None and "tavoite" not in self.marks:
                    jaljella_pct = max(0.0, out["soc_nyt"] - out["ajo_tavoite_soc"])
                    kwh_pct = (st.nfp_kwh or self._kemia()[1] or 60.0) / 100
                    km_ = out.get("ajo_km")
                    kulutus = (out["ajo_kwh"] / km_) if (km_ and km_ > 10 and out["ajo_kwh"] > 1) else 0.18
                    out["ajo_jaljella_km"] = jaljella_pct * kwh_pct / max(0.08, min(0.5, kulutus))
                out["lepo_tila"] = ("ohitettu" if a.get("kasin") else "auto_liikkui" if a.get("ohitettu") else "valmis")
                out["tavoite_saavutettu"] = "tavoite" in self.marks
            if self.tyyppi == KUORMITUS:
                out["kuorma_tapahtumat"] = self.load_events
                out["kuorma_tavoite"] = s["kuormitus_tapahtumat"]
                out["teho_max_kw"] = self.p_max_kw
            if self.tyyppi == PIKALATAUS:
                p = (-(st.pack_v or 0) * (st.pack_i or 0) / 1000) if st.pack_v and st.pack_i is not None else None
                out["teho_kw"] = p
                out["soc_nyt"] = st.soc_ui if st.soc_ui is not None else st.soc_avg
                out["huipputeho_kw"] = max((c[2] for c in self.curve), default=None)
                a = self.marks.get("pikalataus_alku") or {}
                out["lataus_kwh"] = self.e_in - a.get("e_in", self.e_in) if a else 0.0
            if self.vaihe == "odotus":
                a = self.marks.get("itse_alku") or {}
                total = self.itsepurkaus_tunnit(s) * 3600
                out["odotus_s"] = t - a.get("t", t)
                out["odotus_tavoite_s"] = total
            if self.tyyppi == PIKA:
                n = st.brick_count or 0
                counts = [self.brick_acc.get(k, [0, 0])[1] for k in range(1, n + 1)] if n else []
                # Ryhmä on luettu, kun siitä on saatu vähintään yksi lukema. Kymmenen lukemaa on tavoite, jota
                # odotetaan vain hetki (varmistus); käyttäjälle ei näytetä harvoin tulevia ryhmiä lukemattomina.
                got = sum(1 for c in counts if c >= 10)
                luettu = sum(1 for c in counts if c >= 1)
                out["kennot_luettu"] = luettu
                out["kennot_yht"] = n
                # Tasaantumisen jälkeen kerrotaan, mitä vielä luetaan ja kauanko odotus enintään kestää.
                if self._pika_tas_t is not None and n and self.quick_started is not None:
                    k = self._ika_kerroin()
                    tas_s = t - self._pika_tas_t
                    kunto_puuttuu = getattr(self.app, "kunto_puuttuu", lambda: False)()
                    energia_ok = (st.nfp_kwh is not None and st.soc_avg is not None) or kunto_puuttuu
                    if not energia_ok:
                        out["pika_taydennys"] = {"energia": True,
                                                 "jaljella_s": max(0.0, (300.0 - (t - self.quick_started)) / k)}
                    elif luettu < n:
                        out["pika_taydennys"] = {"puuttuu": n - luettu,
                                                 "jaljella_s": max(0.0, (PIKA_TAYDENNYS_MAX_S * k - tas_s) / k)}
                    elif got < n:
                        out["pika_taydennys"] = {"varmistus": True,
                                                 "jaljella_s": max(0.0, (PIKA_TAYDENNYS_S * k - tas_s) / k)}
                # Virta ei ole lepotasolla: pyydetään sammuttamaan ilmastointi ja kerrotaan, mitä tapahtuu.
                if self.vaihe == "keruu" and st.pack_i is not None and self.quick_started is not None:
                    raja_a = PIKA_VARA_A if self._pika_vara else LEPO_VIRTA_A
                    if abs(st.pack_i) >= raja_a:
                        vara = self._pika_vara_sallittu() and not self._pika_vara
                        out["pika_virta"] = {"a": abs(st.pack_i), "raja": raja_a, "kuormassa": self._pika_vara,
                                             "vara_s": max(0.0, PIKA_VARA_S - (t - self.quick_started)) if vara else None,
                                             # Teslalla virta laskee lepotasolle, kun ilmastointi sammutetaan. Jos se ei
                                             # laske kahdessa minuutissa, auto todennäköisesti lämmittää tai jäähdyttää akkua.
                                             "lampohallinta": (not self._pika_vara_sallittu() and self.rest_since is None
                                                               and t - self.quick_started >= PIKA_LAMPO_S)}
                    elif self._pika_vara and abs(st.pack_i) >= LEPO_VIRTA_A:
                        out["pika_virta"] = {"a": abs(st.pack_i), "raja": raja_a, "kuormassa": True, "vara_s": None}
            kk = self._kennokeruu_tila(t)
            if kk:
                out["kennokeruu"] = kk
            out["tarkistukset"] = self.checks()
            return out

    def _kennokeruu_tila(self, t) -> dict | None:
        """Vaiheet, joissa kennoryhmien jännitteitä kerätään keskiarvoa varten (kuormitustestin lepoarvot,
        itsepurkaustestin lähtö- ja loppuarvot): montako ryhmää on luettu ja kauanko keruu enintään kestää."""
        st = self.app.decoder.state
        n = st.brick_count or 0
        if not n:
            return None
        s = self.app.settings
        if self.vaihe == "kuorma_lepo" and self.quick_started is not None:
            tavoite, loppu = 5, self.quick_started + 180
        elif self.vaihe == "lepo_itse_alku" and self.rest_since is not None \
                and t - self.rest_since >= s["itsepurkaus_lepo_min"] * 60:
            tavoite, loppu = 50, self.rest_since + s["itsepurkaus_lepo_min"] * 60 + 900
        elif self.vaihe == "itse_loppu" and self.marks.get("itse_loppu_alku"):
            if st.pack_i is not None and abs(st.pack_i) >= LEPO_VIRTA_A:
                return {"odota_lepo": True, "a": abs(st.pack_i)}
            tavoite, loppu = 50, self.marks["itse_loppu_alku"] + 900
        else:
            return None
        counts = [self.brick_acc.get(k, [0, 0])[1] for k in range(1, n + 1)]
        return {"luettu": sum(1 for c in counts if c >= 1), "yht": n, "valmius": min(1.0, min(counts) / tavoite),
                "jaljella_s": max(0.0, loppu - t)}

    def kuormitus_ehdot(self) -> list[str]:
        """Kuormitustestin lähtöehdot. Palauttaa täyttymättömät ehdot; tyhjä lista, kun testin voi aloittaa."""
        st = self.app.decoder.state
        out = []
        soc, tmin, tmax = _soc_ui(st), st.temp_min, st.temp_max
        if soc is None:
            out.append("varaustilaa ei ole vielä saatu autosta")
        elif not KUORMA_SOC[0] <= soc <= KUORMA_SOC[1]:
            out.append(f"varaus on {fmt(soc)} %, vaaditaan {KUORMA_SOC[0]:.0f}–{KUORMA_SOC[1]:.0f} %")
        if tmin is None or tmax is None:
            out.append("akun lämpötilaa ei ole vielä saatu autosta")
        else:
            if tmin < KUORMA_LAMPO[0] or tmax > KUORMA_LAMPO[1]:
                out.append(f"akun lämpötila on {fmt(tmin)}–{fmt(tmax)} °C, vaaditaan "
                           f"{KUORMA_LAMPO[0]:.0f}–{KUORMA_LAMPO[1]:.0f} °C")
            if tmax - tmin >= KUORMA_LAMPOERO:
                out.append(f"akun lämpötilaero on {fmt(tmax - tmin)} °C, vaaditaan alle {fmt(KUORMA_LAMPOERO, 0)} °C")
        return out

    def checks(self) -> list[dict]:
        """Mittausolosuhteiden tarkistukset käyttöliittymää varten."""
        st = self.app.decoder.state
        s = self.app.settings
        out = []

        def add(nimi, ok, arvo, ohje=""):
            out.append({"nimi": nimi, "ok": ok, "arvo": arvo, "ohje": ohje})

        tmin, tmax = st.temp_min, st.temp_max
        if tmin is not None and tmax is not None:
            lo, hi = KUORMA_LAMPO if self.tyyppi == KUORMITUS else (s["lampotila_min"], s["lampotila_max"])
            ok = lo <= tmin and tmax <= hi
            add("Akun lämpötila", ok, f"{fmt(tmin)}–{fmt(tmax)} °C",
                "" if ok else f"Vertailukelpoinen tulos saadaan, kun akku on {fmt(lo, 0)}–{fmt(hi, 0)} °C.")
        else:
            add("Akun lämpötila", None, "ei tietoa")
        if self.tyyppi == KAPASITEETTI and self.vaihe in ("lepo_alku", "odota_lataus"):
            soc = _soc_ui(st)
            lim = s["kapasiteetti_lahto_soc_max"]
            if soc is not None:
                ok = soc <= lim
                add("Lähtövaraus", ok, f"{fmt(soc)} %",
                    "" if ok else f"Tarkin tulos saadaan, kun latauksen alussa varaus on enintään {lim} %.")
        if self.tyyppi in (AJO, TAYSI) and self.vaihe == "lepo_ajo_alku" and _soc_ui(st) is not None:
            ok = _soc_ui(st) >= 80
            add("Lähtövaraus", ok, f"{fmt(_soc_ui(st))} %",
                "" if ok else "Tarkin tulos saadaan, kun ajo aloitetaan vähintään 80 %:n varauksesta.")
        if self.tyyppi == ITSEPURKAUS and self.vaihe == "lepo_itse_alku" and _soc_ui(st) is not None:
            v = self.app.storage.vehicle(self.vehicle_id) or {}
            if (profiles.get(v.get("malli_id")) or {}).get("kemia") == "LFP" or \
                    (v.get("opitut") or {}).get("kemia") == "LFP":
                ok = _soc_ui(st) >= 90
                add("Lähtövaraus", ok, f"{fmt(_soc_ui(st))} %",
                    "" if ok else "LFP-akun itsepurkautuminen voidaan mitata luotettavasti vain yli 90 %:n "
                                  "varauksessa. Lataa akku täyteen ennen testiä.")
        if self.tyyppi == KUORMITUS and _soc_ui(st) is not None:
            ok = KUORMA_SOC[0] <= _soc_ui(st) <= KUORMA_SOC[1]
            add("Varaus", ok, f"{fmt(_soc_ui(st))} %", "" if ok else "Kuormitustesti tehdään 40–80 %:n varauksessa.")
        if self.tyyppi == KUORMITUS and tmin is not None and tmax is not None:
            ok = tmax - tmin < KUORMA_LAMPOERO
            add("Akun lämpötilaero", ok, f"{fmt(tmax - tmin)} °C", "" if ok else "Lämpötilaeron pitää olla alle 2 °C.")
        if self.tyyppi == PIKALATAUS and self.vaihe == "odota_pikalataus" and _soc_ui(st) is not None:
            ok = _soc_ui(st) <= 30
            add("Lähtövaraus", ok, f"{fmt(_soc_ui(st))} %",
                "" if ok else "Latauskäyrä saadaan kattavimmin, kun lataus aloitetaan alle 30 %:n varauksesta.")
        if st.pack_i is not None:
            # Latauksessa virta näytetään positiivisena ja nimetään latausvirraksi (sisäisesti lataus on negatiivinen).
            lataa = st.pack_i < -0.5
            lepo = self.vaihe in ("lepo_alku", "lepo_loppu", "keruu", "lepo_ajo_alku", "lepo_ajo_loppu", "lepo_itse_alku")
            raja = PIKA_VARA_A if (self.tyyppi == PIKA and self._pika_vara) else LEPO_VIRTA_A
            vihje = ""
            if lepo and abs(st.pack_i) >= raja:
                vihje = ("Sammuta ilmastointi ja muut sähkölaitteet, jotta akun virta saadaan mahdollisimman pieneksi. "
                         "Lepoaika alkaa, kun virta on alle 3 A.") if raja == LEPO_VIRTA_A else \
                        "Sammuta ilmastointi ja muut sähkölaitteet, jotta akun virta saadaan mahdollisimman pieneksi."
            elif lepo and abs(st.pack_i) >= LEPO_VIRTA_A:
                vihje = "Virta ei laskenut alle 3 A:n, joten kennoryhmät verrataan pienessä kuormassa."
            add("Latausvirta" if lataa else "Akun virta", abs(st.pack_i) < raja if lepo else None,
                f"{fmt(-st.pack_i if lataa else st.pack_i)} A", vihje)
        return out
