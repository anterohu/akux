"""Krediitit ja testiluvat (akveri.fi).

Mittauksen hinta krediitteinä riippuu mittaustyypistä (asetetaan akveri.fi:n hallinnassa). Oikeasta autosta tehtävä mittaus alkaa vasta, kun palvelin on antanut testiluvan
(krediitti veloitetaan). Lupa on raportin tunnus, ja raportin QR-koodi avaa sen tarkistussivun.

Peruminen: lupa on perumisajan (oletus 60 min) sisällä peruttavissa, jos mittaus keskeytetään, ja krediitti
palautuu. Jotta keskeyttäminen ei antaisi akun kuntoa ilmaiseksi, reaaliaikainen kunto- ja kapasiteettiarvio
näytetään vain käynnissä olevassa mittauksessa ja vasta perumisajan jälkeen. Valmista mittausta ei voi perua.
Perutun luvan mittauksesta ei tehdä raporttia, ja tarkistussivu näyttää luvan perutuksi.

Esittelytilan (simuloitu auto) mittaukset eivät tarvitse lupaa. Niiden raportteihin tulee ESIMERKKI-leima.
Ennen versiota 2.0 tehdyillä mittauksilla ei ole lupaa: niiden raportissa kerrotaan, ettei raporttia voi tarkistaa.
"""
from __future__ import annotations

import json
import ssl
import re
import threading
import time
import urllib.error
import urllib.request

OLETUSOSOITE = "https://akveri.fi"
OLETUS_PERUMISAIKA_MIN = 60

# Live-tiedot, joista akun kunnon tai kapasiteetin voi päätellä. Näytetään vain, kun mittaukseen on oikeus.
KUNTOKENTAT = ("bol_kwh", "nfp_kwh", "nominal_remaining_kwh", "expected_remaining_kwh", "ideal_remaining_kwh",
               "to_charge_complete_kwh", "buffer_kwh", "bms_soh_pct", "viite_kwh", "viite_lahde", "full_charge_complete", "soh_jumissa",
               "brick_delta_mv")   # kennoryhmien jännite-ero ja yksittäiset jännitteet näkyvät vain mittauksessa


class PalveluVirhe(Exception):
    def __init__(self, viesti: str, status: int = 0):
        super().__init__(viesti)
        self.status = status


def _ssl_konteksti():
    try:
        import certifi  # noqa: PLC0415
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa: BLE001
        return ssl.create_default_context()


def _http(method: str, url: str, headers: dict, body: bytes | None, aikaraja: float):
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=aikaraja, context=_ssl_konteksti()) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")
        except (ValueError, OSError):
            return e.code, {}


# ---------------------------------------------------------------- luvan tila
def luvan_tila(t: dict) -> str:
    """esimerkki | vanha | osa | tuotu | varattu | rekisteroity | ei_rekisteroitavissa | peruttu | peru_odottaa |
    tarkistus_odottaa | tarkistettava (tulos ei läpäissyt järkevyystarkistusta: krediitit palautetaan)"""
    if t.get("demo"):
        return "esimerkki"
    if not t.get("lupa"):
        return "vanha"
    if t.get("lupa_tila") == "osa":
        return "osa"
    return t.get("lupa_tila") or "varattu"


def tulos_odottaa(t: dict, nyt: float | None = None) -> bool:
    """Valmiin mittauksen tulos odottaa rekisteröintiä: luvan voi vielä perua (krediitit palautuisivat), joten tulosta ei
    näytetä ennen kuin raportti on rekisteröity tai perumisaika on varmasti kulunut myös palvelimen kellolla."""
    if luvan_tila(t) != "varattu" or t.get("tila") != "valmis" or t.get("lupa_testi") or t.get("lupa_maksuton"):
        return False
    return (nyt or time.time()) <= float(t.get("lupa_peruttavissa") or 0) + 240


def tulos_naytettavissa(t: dict, nyt: float | None = None) -> bool:
    """Perutun luvan mittauksen tulosta ja raporttia ei näytetä, eikä rekisteröintiä odottavan mittauksen tulosta
    perumisaikana (muuten lyhyen mittauksen tuloksen voisi katsoa ja perua luvan)."""
    return luvan_tila(t) not in ("peruttu", "peru_odottaa", "tarkistus_odottaa", "tarkistettava") and not tulos_odottaa(t, nyt)


def live_kunto_sallittu(t: dict | None, simuloitu: bool, nyt: float | None = None) -> bool:
    """Reaaliaikainen kuntoarvio: esittelytilassa aina, oikeassa autossa vain käynnissä olevassa luvallisessa mittauksessa
    perumisajan jälkeen."""
    if simuloitu:
        return True
    if not t or luvan_tila(t) != "varattu":
        return bool(t) and luvan_tila(t) == "rekisteroity"
    if t.get("lupa_maksuton"):
        return True    # maksuton mittaus: perumisella ei saa mitään takaisin
    return (nyt or time.time()) > float(t.get("lupa_peruttavissa") or 0)


def peruttavissa(t: dict, nyt: float | None = None) -> bool:
    if t.get("lupa_maksuton") or t.get("lupa_testi"):
        return luvan_tila(t) == "varattu"     # maksuton tai testitilin lupa perutaan aina (ei avoimia lupia jää palvelimelle)
    return luvan_tila(t) == "varattu" and (nyt or time.time()) <= float(t.get("lupa_peruttavissa") or 0)


def _versio(v: str) -> tuple:
    try:
        return tuple(int(x) for x in str(v).split(".")[:3])
    except ValueError:
        return (0, 0, 0)


def muotoile_tunnus(t: str | None) -> str:
    return f"{t[:2]}-{t[2:7]}-{t[7:]}" if t and len(t) == 12 else (t or "")


def anonyymi_tiedot(r: dict) -> dict:
    """Mittauksen anonyymit lisätiedot akveri.fi:n tilastoaineistoon (ei tunnisteita: ei valmistenumeroa, rekisterinumeroa,
    nimiä eikä tarkkaa aikaa). Palvelin tallentaa ne erilliseen aineistoon, jota ei voi yhdistää raporttiin."""
    a = r.get("ajoneuvo") or {}
    k = r.get("kennot") or {}
    lt = r.get("lampotilat") or {}
    kk = r.get("kapasiteetit") or {}
    y = r.get("yhteenveto") or {}
    pt = next((x for x in (r.get("paatulos"), r.get("yhdistetty"), r.get("kapasiteetti"), r.get("purku"))
               if x and x.get("ero_bms_pct") is not None), {}) or {}
    out = {"alusta": a.get("alusta"), "kemia": a.get("kemia"), "kennotyyppi": a.get("kennotyyppi"),
           "vuosimalli": a.get("vuosimalli") or (a.get("vin_tiedot") or {}).get("vuosimalli"),
           "kennoryhmat": a.get("kennoryhmat"), "uutena_kwh": (r.get("viite") or {}).get("kwh"),
           "jannite_ero_mv": k.get("ero_mv"), "ero_bms_pct": pt.get("ero_bms_pct"),
           "epavarmuus_kwh": y.get("epavarmuus_kwh"), "lampo_min_c": lt.get("min"), "lampo_max_c": lt.get("max"),
           "suojavara_kwh": kk.get("puskuri_kwh")}
    # Kehitystä varten: lepo ja tasaantuminen, mittausikkuna, ajotestin laatu, akun resistanssi ja akunhallinnan kunto
    m = (r.get("meta") or {}).get("merkinnat") or {}
    pu, kap = r.get("purku") or {}, r.get("kapasiteetti") or {}
    ikkuna = pu if pu.get("soc_alku") is not None else kap
    for nimi, avain in (("ennen", "ajo_alku"), ("jalkeen", "ajo_loppu")):
        ta = (m.get(avain) or {}).get("tasaantuminen") or {}
        out[f"lepo_{nimi}_s"] = ta.get("lepo_s")
        out[f"tasaantuminen_{nimi}"] = ta.get("syy") or None
    out.update(soc_alku_pct=ikkuna.get("soc_alku"), soc_loppu_pct=ikkuna.get("soc_loppu"), kesto_h=ikkuna.get("kesto_h"),
               purku_laatu=pu.get("laatu_luokka"), r_akku_mohm=(r.get("kuorma") or {}).get("r_akku_mohm"),
               kunto_bms_pct=(r.get("bms") or {}).get("soh_pct"), kennot_ei_arvioitu=r.get("kennot_ei_arvioitu"))
    return {k_: v for k_, v in out.items() if v not in (None, "")}


KAYRA_PISTEET = 400
KAYRA_KENTAT = ("v", "i", "soc_avg", "soc_ui", "t_min", "t_max", "c_min", "c_max")


def anonyymi_kayra(storage, tid: int) -> dict | None:
    """Mittauksen aikasarja kehitystä varten ilman tunnisteita: aika mittauksen alusta (s), jännite, virta, varaus,
    lämpötilat ja kennoryhmien pienin ja suurin jännite sekä vaiheiden vaihtumishetket. Enintään 400 pistettä."""
    try:
        naytteet = storage.samples(tid)
    except Exception:  # noqa: BLE001
        return None
    if len(naytteet) < 2:
        return None
    t0 = naytteet[0]["t"]
    askel = max(1, -(-len(naytteet) // KAYRA_PISTEET))
    valitut = naytteet[::askel]
    if valitut[-1] is not naytteet[-1]:
        valitut.append(naytteet[-1])
    vaiheet, edel = [], None
    for n in naytteet:
        if n.get("vaihe") != edel:
            edel = n.get("vaihe")
            vaiheet.append([round(n["t"] - t0), str(edel or "")[:30]])

    def luku(x, des):
        return None if x is None else round(float(x), des)
    pisteet = [[round(n["t"] - t0)] + [luku(n.get(k), 4 if k.startswith("c_") else 2) for k in KAYRA_KENTAT]
               for n in valitut]
    out = {"vaiheet": vaiheet[:50], "pisteet": pisteet[:KAYRA_PISTEET + 1]}
    # Kennoryhmien jännitteet mittauksen vaiheissa (alku, ennen ajoa, ajon jälkeen, levon jälkeen...)
    try:
        kennot = []
        for sn in storage.snapshots(tid)[:12]:
            d = sn.get("data") or {}
            k = d.get("kennot")
            if isinstance(k, list) and k and len(k) <= 1000:
                kennot.append({"nimi": str(sn.get("nimi") or "")[:30], "s": max(0, round(sn["t"] - t0)),
                               "soc": luku(d.get("soc_avg"), 2), "a": luku(d.get("pack_i"), 2),
                               "v": [luku(x, 4) for x in k]})
        out["kennot"] = kennot
    except Exception:  # noqa: BLE001
        pass
    # Tapahtumat ilman tunnisteita: vain tekstit, joissa ei ole tunnuksia, nimiä, numeroita tai tiedostopolkuja
    try:
        tap = []
        for ev in storage.events(tid):
            txt = str(ev.get("teksti") or "")
            if re.search(r"\d|AK-|Testilupa|@|/|\\|tallennettu|rekisteröity", txt):
                continue
            tap.append([max(0, round(ev["t"] - t0)), txt[:120]])
        out["tapahtumat"] = tap[:100]
    except Exception:  # noqa: BLE001
        pass
    return out


class Krediitit:
    """akveri.fi-palvelun asiakas. Tilin tunnus ja avain tallennetaan ohjelman asetuksiin."""

    def __init__(self, storage, http=_http):
        self.storage = storage
        self.http = http
        self.lock = threading.Lock()
        self._rekisteroinnit: set[int] = set()
        self._paivitys: dict | None = None      # viimeisin palvelimelta saatu versiotieto
        self._paivitys_t = 0.0
        self._paivitys_haku = False

    @property
    def osoite(self) -> str:
        # Palvelun osoitetta ei voi vaihtaa käyttöliittymästä. Kehityksessä sen voi ohittaa ympäristömuuttujalla.
        import os  # noqa: PLC0415
        return (os.environ.get("AKVERI_PALVELU") or OLETUSOSOITE).rstrip("/")

    def _kutsu(self, method: str, polku: str, body: dict | None = None, tunnistus=True, aikaraja=20.0) -> dict:
        from . import VERSIO  # noqa: PLC0415
        headers = {"Accept": "application/json", "User-Agent": f"AKVERI/{VERSIO}", "X-AKVERI-Versio": VERSIO}
        if tunnistus:
            s = self.varmista_tili()
            headers["Authorization"] = f"AKVERI {s['tili']}.{s['avain']}"
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        try:
            status, d = self.http(method, self.osoite + polku, headers, data, aikaraja)
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise PalveluVirhe("AKVERI-palveluun ei saatu yhteyttä. Tarkista verkkoyhteys ja yritä uudelleen.") from e
        if status >= 400:
            raise PalveluVirhe(d.get("virhe") or f"AKVERI-palvelu vastasi virheellä ({status}).", status)
        return d

    def varmista_tili(self) -> dict:
        with self.lock:
            s = self.storage.settings()
            if s.get("tili") and s.get("tili_avain"):
                return {"tili": s["tili"], "avain": s["tili_avain"]}
            d = self._kutsu("POST", "/api/v1/tili", {}, tunnistus=False)
            self.storage.save_settings({"tili": d["tili"], "tili_avain": d["avain"]})
            return {"tili": d["tili"], "avain": d["avain"]}

    def tilanne(self) -> dict:
        # Haut tehdään rinnakkain: hitaalla yhteydellä tili-näkymä ei odota kolmen peräkkäisen haun aikarajoja.
        from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415
        with ThreadPoolExecutor(max_workers=3) as ex:
            f_saldo = ex.submit(self._kutsu, "GET", "/api/v1/saldo", None, True, 15.0)
            f_tuotteet = ex.submit(self._kutsu, "GET", "/api/v1/tuotteet", None, False, 15.0)
            f_versiot = ex.submit(self.versiot)
            d = f_saldo.result()
            self._muista_esittely(d)
            d["tuotteet"] = f_tuotteet.result().get("tuotteet", [])
            v = f_versiot.result()
            # Versiot haettiin rinnakkain: myynnin tila lasketaan vasta, kun tilin koekäyttötieto on tallennettu
            v = {**v, "maksuton": bool(v.get("palvelu_maksuton", v.get("maksuton"))) and not self.storage.settings().get("tili_myynti")}
            d["versiot"] = self._paivitys = v
        return d

    # ------------------------------------------------------------ esittelytila
    # Esittelytila (simuloitu auto, ESIMERKKI-leima) on käytössä testitileillä ja kaikilla, kun omistaja on ottanut
    # akveri.fi:n hallinnassa käyttöön Esittelytila kaikille -valinnan (Google Playn tarkastus, kokeilu ilman autoa).
    # Testitilin omat oikeudet (raakadata, kehittäjän asetukset, ilmoitusten testaus) ovat erikseen: testitili().
    # Kehitys- ja testiversioissa (AKVERI_ESITTELY=1) molemmat ovat käytössä.
    def _muista_esittely(self, d: dict):
        testi = bool(d.get("testitili"))
        sallittu = bool(d.get("esittely", testi))  # vanha palvelin ei kerro esittelyä erikseen
        # Myynnin koekäyttö: testitilillä ostot näkyvät, vaikka myynti on muilta hyllyllä (Play-ostojen testaus)
        myynti = testi and d.get("maksuton") is False
        nyt = self.storage.settings()
        if bool(nyt.get("esittely")) != sallittu or bool(nyt.get("testitili")) != testi or bool(nyt.get("tili_myynti")) != myynti:
            self.storage.save_settings({"esittely": sallittu, "testitili": testi, "tili_myynti": myynti})
        if self._paivitys is not None:
            p = self._paivitys
            self._paivitys = {**p, "maksuton": bool(p.get("palvelu_maksuton", p.get("maksuton"))) and not myynti}

    def testitili(self) -> bool:
        import os  # noqa: PLC0415
        if os.environ.get("AKVERI_ESITTELY") == "1":
            return True
        return bool(self.storage.settings().get("testitili"))

    def esittely_sallittu(self, tarkista: bool = False) -> bool:
        import os  # noqa: PLC0415
        if os.environ.get("AKVERI_ESITTELY") == "1":
            return True
        if tarkista:
            try:
                self._muista_esittely(self._kutsu("GET", "/api/v1/saldo", aikaraja=10.0))
            except PalveluVirhe:
                pass
        return bool(self.storage.settings().get("esittely"))

    def versiot(self) -> dict:
        """Palvelimen ilmoittama vähimmäis- ja uusin versio verrattuna tähän versioon."""
        from . import VERSIO  # noqa: PLC0415
        t = self._kutsu("GET", "/api/v1/tila", tunnistus=False, aikaraja=10.0)
        nyt = _versio(VERSIO)
        vm = t.get("varmistetutMallit")
        if isinstance(vm, list):
            # Oikeilla autoilla varmistetut mallit (hallinta): säilytetään, jotta tieto on käytössä myös ilman verkkoa
            vm = sorted({str(x) for x in vm if isinstance(x, str) and len(x) <= 40})[:300]
            if self.storage.settings().get("varmistetut_mallit") != vm:
                self.storage.save_settings({"varmistetut_mallit": vm})
        vs = t.get("varmistetutSovittimet")
        if isinstance(vs, list):
            # Oikeilla autoilla varmistetut lukulaitteet (hallinta): OBDLink EX on aina varmistettu (sovittimet.py)
            vs = sorted({str(x).lower() for x in vs if isinstance(x, str) and len(x) <= 30})[:50]
            if self.storage.settings().get("varmistetut_sovittimet") != vs:
                self.storage.save_settings({"varmistetut_sovittimet": vs})
        return {"nykyinen": VERSIO, "vahimmaisversio": t.get("vahimmaisversio"), "uusin": t.get("uusinVersio") or "",
                "paivitys_pakollinen": bool(t.get("vahimmaisversio")) and nyt < _versio(t["vahimmaisversio"]),
                "paivitys_saatavilla": bool(t.get("uusinVersio")) and nyt < _versio(t["uusinVersio"]),
                "palvelu_maksuton": bool(t.get("maksuton")),
                "maksuton": bool(t.get("maksuton")) and not self.storage.settings().get("tili_myynti")}

    PAIVITYS_VALI_S = 1800.0

    def hylly(self, t: dict | None = None) -> bool:
        """Myynti hyllyllä (hallinnan asetus): tapahtumissa ja ilmoituksissa ei puhuta krediiteistä. Maksuton lupa on
        aina hyllytilan lupa; muuten käytetään palvelimen viimeisintä tietoa (oletus hyllytila, kunnes tieto on saatu)."""
        if t and t.get("lupa_maksuton"):
            return True
        return not (self._paivitys and self._paivitys.get("maksuton") is False)

    def paivitystila(self) -> dict | None:
        """Versiotieto käyttöliittymän tilaan ilman odottamista: haetaan taustalla käynnistyksessä ja puolen tunnin
        välein. Ilman yhteyttä palautetaan viimeisin tieto (tai None)."""
        nyt = time.time()
        if not self._paivitys_haku and nyt - self._paivitys_t >= (self.PAIVITYS_VALI_S if self._paivitys else 60.0):
            self._paivitys_haku = True
            self._paivitys_t = nyt

            def hae():
                try:
                    self._paivitys = self.versiot()
                except Exception:  # noqa: BLE001 – ilman yhteyttä yritetään minuutin päästä uudelleen
                    pass
                finally:
                    self._paivitys_haku = False
            threading.Thread(target=hae, name="akveri-versiot", daemon=True).start()
        return self._paivitys

    def osto(self, tuote: str, ostotunnus: str) -> dict:
        return self._kutsu("POST", "/api/v1/osto", {"tuote": tuote, "ostotunnus": ostotunnus}, aikaraja=40.0)

    def varaa(self, versio: str, alusta: str, tyyppi: str = "") -> dict:
        body = {"versio": versio, "alusta": alusta}
        if tyyppi:
            body["tyyppi"] = tyyppi  # palvelin veloittaa mittaustyypin hinnan (hallinnassa asetettu)
        return self._kutsu("POST", "/api/v1/testi/varaa", body)

    def peru(self, tunnus: str, syy: str) -> dict:
        return self._kutsu("POST", "/api/v1/testi/peru", {"tunnus": tunnus, "syy": syy})

    def hyvityspyynto(self, tunnus: str, syy: str, tiedot: str) -> dict:
        return self._kutsu("POST", "/api/v1/testi/hyvityspyynto", {"tunnus": tunnus, "syy": syy, "tiedot": tiedot})

    # ------------------------------------------------------------ mittauksen elinkaari
    def kiinnita(self, tid: int, lupa: dict):
        """Tallentaa saadun luvan mittaukselle."""
        perumisaika = float(lupa.get("hyvitysaikaMin") or OLETUS_PERUMISAIKA_MIN) * 60
        self.storage.update_test(tid, lupa=lupa["tunnus"], lupa_tila="varattu", lupa_varattu=time.time(),
                                 lupa_testi=1 if lupa.get("testi") else None,
                                 lupa_maksuton=1 if lupa.get("maksuton") else None,
                                 lupa_beta=1 if lupa.get("beta") and not lupa.get("testi") else None,
                                 lupa_peruttavissa=time.time() + perumisaika - 120)  # pieni varmuusmarginaali kellolle

    def peru_mittauksen_lupa(self, tid: int, syy: str) -> str:
        """Perii keskeytyneen mittauksen luvan, jos se on vielä mahdollista. Palauttaa tilan selitteen."""
        t = self.storage.test(tid) or {}
        if luvan_tila(t) != "varattu" or t.get("tila") == "valmis":
            return ""          # valmista mittausta ei peruta: raportti rekisteröidään, kun verkkoyhteys palaa
        from . import kehitysdata  # noqa: PLC0415
        # Beta-vaiheessa keskeytyneen mittauksen tiedosto lähtee kehitykseen aina, myös kun lupaa ei voi enää perua
        # tai peruminen odottaa verkkoyhteyttä.
        kehitysdata.beta_keskeytynyt(self.storage, tid)
        if not peruttavissa(t):
            return "hyvitettavissa"
        try:
            self.peru(t["lupa"], syy)
        except PalveluVirhe as e:
            if e.status == 409:
                return "hyvitettavissa"
            self.storage.update_test(tid, lupa_tila="peru_odottaa")
            return "peru_odottaa"
        self.storage.update_test(tid, lupa_tila="peruttu")
        return "peruttu"

    def hylkaa_epauskottava(self, tid: int, syyt: list[str]) -> str:
        """Tulos ei läpäissyt järkevyystarkistusta: raporttia ei rekisteröidä, ja krediitit palautetaan. Lupa perutaan,
        jos se on vielä mahdollista; muuten lähetetään hyvityspyyntö automaattisesti."""
        self.storage.update_test(tid, lupa_tila="tarkistus_odottaa")
        self.storage.add_event(tid, time.time(), "Tulosta ei voitu varmistaa: " + " ".join(syyt))
        return self.laheta_hylkays(tid)

    def laheta_hylkays(self, tid: int) -> str:
        from .analysis import uskottavuus  # noqa: PLC0415
        from . import VERSIO  # noqa: PLC0415
        t = self.storage.test(tid) or {}
        syyt = uskottavuus(t.get("tulos")) or ["Tulos ei läpäissyt järkevyystarkistusta."]
        syy = "Tulos ei läpäissyt järkevyystarkistusta: " + " ".join(syyt)
        y = self.yhteenveto(t)
        tiedot = (f"Automaattinen hyvityspyyntö. Auto: {y.get('merkki')} {y.get('malli')}, malli "
                  f"{(self.storage.vehicle(t.get('vehicle_id')) or {}).get('malli_id') or '-'}, mittaus {y.get('tyyppi')}, "
                  f"AKVERI {VERSIO}. {syy}")
        try:
            self.peru(t["lupa"], syy[:300])
        except PalveluVirhe as e:
            if e.status != 409:
                return "tarkistus_odottaa"             # ei yhteyttä: lähetetään myöhemmin uudelleen
            try:
                self.hyvityspyynto(t["lupa"], syy, tiedot)
            except PalveluVirhe as e2:
                if e2.status != 409:
                    return "tarkistus_odottaa"
            self.storage.update_test(tid, lupa_tila="tarkistettava")
            self.storage.add_event(tid, time.time(), "Tulos lähetettiin ylläpidon tarkistettavaksi." if self.hylly(t) else
                                   "Hyvityspyyntö lähetettiin automaattisesti. Krediitit palautetaan, kun ylläpito on käsitellyt sen.")
            return "tarkistettava"
        self.storage.update_test(tid, lupa_tila="peruttu")
        self.storage.add_event(tid, time.time(), "Testilupa peruttiin." if self.hylly(t) else "Testilupa peruttiin, krediitit palautuivat tilille.")
        from . import kehitysdata  # noqa: PLC0415
        kehitysdata.beta_keskeytynyt(self.storage, tid)
        return "peruttu"

    def yhteenveto(self, t: dict) -> dict:
        r = t.get("tulos") or {}
        y = r.get("yhteenveto") or {}
        v = self.storage.vehicle(t.get("vehicle_id")) or {}
        ajo = r.get("ajoneuvo") or {}
        from .recorder import TYYPIT  # noqa: PLC0415
        aloitettu = t.get("aloitettu") or time.time()
        return {
            "tyyppi": TYYPIT.get(t.get("tyyppi"), t.get("tyyppi") or ""),
            "merkki": v.get("merkki") or ajo.get("merkki") or "", "malli": v.get("malli") or ajo.get("malli") or "",
            "vin": (ajo.get("vin") or v.get("vin") or "").upper(),
            "mittarilukema": t.get("mittarilukema"), "kunto_pct": y.get("kunto_pct"), "kapasiteetti_kwh": y.get("kapasiteetti_kwh"),
            # Tarkistussivulla kerrotaan, onko kunto mitattu vai akunhallinnan arvio
            "kunto_lahde": (None if y.get("kunto_pct") is None else
                            "akunhallinta" if y.get("kunto_lahde") == "Akunhallinnan arvio" else "mitattu"),
            "mitattu": aloitettu, "paattynyt": t.get("paattynyt"),
            "raporttinumero": f"{time.strftime('%Y', time.localtime(aloitettu))}-{int(t['id']):05d}",
            "mittaustyyppi": t.get("tyyppi") or "",
            "suorittaja": (t.get("mittaaja") or "").strip()[:80],
            "anonyymi": anonyymi_tiedot(r),
            "anonyymi_kayra": anonyymi_kayra(self.storage, t["id"]),
            "riippumaton": None if t.get("riippumaton") is None else bool(t["riippumaton"]),
            "mallin_tuki": ajo.get("tuki") or "kokeellinen",
            # Lukulaite ja sen tuki mittaushetkellä (tarkistussivu)
            "sovitin": str(((r.get("meta") or {}).get("sovitin") or {}).get("sovitin") or "")[:60],
            "sovittimen_tuki": ((r.get("meta") or {}).get("sovitin") or {}).get("tuki") or None,
        }

    # ---- Tietosuoja: tilin tiedot, raportin poisto palvelusta ja tilin poisto (tietosuojaseloste)
    def tilin_tiedot(self) -> dict:
        return self._kutsu("POST", "/api/v1/tili/tiedot", {})

    def poista_raportti(self, tid: int) -> None:
        t = self.storage.test(tid) or {}
        if not t.get("lupa") or luvan_tila(t) != "rekisteroity":
            raise PalveluVirhe("Mittauksen raporttia ei ole rekisteröity akveri.fi-palveluun.")
        self._kutsu("POST", "/api/v1/testi/poista-tiedot", {"tunnus": t["lupa"]})
        self.storage.update_test(tid, lupa_tila="poistettu")

    def poista_tili(self, raportit: bool) -> dict:
        d = self._kutsu("POST", "/api/v1/tili/poista", {"vahvista": True, "raportit": bool(raportit)})
        # Paikallinen tilitieto pois: seuraava krediittitoiminto luo uuden tilin.
        self.storage.save_settings({"tili": None, "tili_avain": None})
        if raportit:
            for t in self.storage.tests():
                if luvan_tila(t) == "rekisteroity":
                    self.storage.update_test(t["id"], lupa_tila="poistettu")
        return d

    def rekisteroi(self, tid: int, versio: str) -> bool:
        """Rekisteröi valmiin mittauksen raportin. Palauttaa True, kun raportti on rekisteröity (myös aiemmin)."""
        t = self.storage.test(tid) or {}
        if luvan_tila(t) not in ("varattu", "rekisteroity") or t.get("tila") != "valmis" or not t.get("tarkiste"):
            return luvan_tila(t) == "rekisteroity"
        with self.lock:
            if tid in self._rekisteroinnit:
                return False
            self._rekisteroinnit.add(tid)
        try:
            self._kutsu("POST", "/api/v1/testi/raportti", {"tunnus": t["lupa"], "tarkiste": t["tarkiste"],
                                                            "yhteenveto": self.yhteenveto(t), "versio": versio})
            self.storage.update_test(tid, lupa_tila="rekisteroity")
            from . import kehitysdata  # noqa: PLC0415
            kehitysdata.jonoon(self.storage, tid)
            return True
        finally:
            with self.lock:
                self._rekisteroinnit.discard(tid)

    def odottavat(self) -> list[dict]:
        """Valmiit mittaukset, joiden raportti odottaa rekisteröintiä, ja perumiset, jotka odottavat yhteyttä."""
        return [t for t in self.storage.tests()
                if t.get("lupa") and ((t.get("lupa_tila") == "varattu" and t.get("tila") == "valmis")
                                      or t.get("lupa_tila") in ("peru_odottaa", "tarkistus_odottaa"))]


def suodata_live(snap: dict, sallittu: bool) -> dict:
    """Poistaa kunnon ja kapasiteetin paljastavat arvot, kun mittaukseen ei ole oikeutta."""
    if sallittu:
        return snap
    out = {k: v for k, v in snap.items() if k not in KUNTOKENTAT}
    out["kunto_piilotettu"] = True
    return out


def _epauskottava(t: dict) -> list[str]:
    from .analysis import uskottavuus  # noqa: PLC0415
    return uskottavuus(t.get("tulos"))


def kasittele_odottavat(krediitit: "Krediitit", versio: str, valmis=None) -> int:
    """Rekisteröi odottavat raportit ja lähettää odottavat perumiset. valmis(tid) kutsutaan rekisteröinnin jälkeen."""
    tehty = 0
    for t in krediitit.odottavat():
        try:
            if t.get("lupa_tila") == "tarkistus_odottaa":
                krediitit.laheta_hylkays(t["id"])
            elif t.get("lupa_tila") == "peru_odottaa":
                try:
                    krediitit.peru(t["lupa"], "Mittaus keskeytettiin (lähetetty, kun yhteys palasi)")
                    krediitit.storage.update_test(t["id"], lupa_tila="peruttu")
                except PalveluVirhe as e:
                    if e.status != 409:
                        raise
                    # Perumisaika ehti kulua ennen yhteyttä: hyvityspyyntö lähtee automaattisesti, ettei lupa jää avoimeksi.
                    try:
                        y = krediitit.yhteenveto(t)
                        krediitit.hyvityspyynto(t["lupa"], "Mittaus keskeytyi, eikä lupaa ehditty perua ennen verkkoyhteyttä.",
                                                f"Automaattinen hyvityspyyntö. Auto: {y.get('merkki')} {y.get('malli')}, "
                                                f"mittaus {y.get('tyyppi')}.")
                        krediitit.storage.update_test(t["id"], lupa_tila="tarkistettava")
                        krediitit.storage.add_event(t["id"], time.time(), "Hyvityspyyntö lähetettiin automaattisesti. "
                                                    "Krediitit palautetaan, kun ylläpito on käsitellyt sen.")
                    except PalveluVirhe as e2:
                        if e2.status != 409:
                            raise
                        krediitit.storage.update_test(t["id"], lupa_tila="varattu")
            elif t.get("lupa_tila") == "varattu" and _epauskottava(t):
                # Tulos ei kelpaa raportiksi (esim. laskenta epäonnistui): ei rekisteröidä, krediitit palautetaan.
                krediitit.hylkaa_epauskottava(t["id"], _epauskottava(t))
            elif krediitit.rekisteroi(t["id"], versio):
                if valmis:
                    valmis(t["id"])
            tehty += 1
        except PalveluVirhe as e:
            if e.status in (403, 404, 409):
                # Palvelin hylkäsi rekisteröinnin (esim. lupa peruttu tai kuuluu toiselle tilille): ei yritetä uudelleen.
                krediitit.storage.update_test(t["id"], lupa_tila="ei_rekisteroitavissa")
                krediitit.storage.add_event(t["id"], time.time(), f"Raporttia ei voitu rekisteröidä: {e}")
                continue
            break          # ei yhteyttä: yritetään myöhemmin uudelleen
    return tehty
