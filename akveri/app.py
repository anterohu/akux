"""Sovelluksen ydin: yhdistää tietolähteen, purkajan, tallennuksen ja mittaukset."""
from __future__ import annotations

import sys
import threading

import time

from .decoder import TeslaDecoder
from .notify import Notifier
from .recorder import Recorder
from . import profiles
from .sources import ObdLinkSource, PolledSource
from .simulator import BatterySimulator
from .storage import Storage
from . import krediitit as krediittimoduuli


# Android: mittauksen ajaksi etualapalvelu ja herätyslukko (android.py asettaa). Kutsu saa palauttaa False, jos
# etualalle siirtyminen ei onnistunut (esim. sovellus oli taustalla): silloin yritetään uudelleen seuraavalla kierroksella.
KEEP_AWAKE_HOOK = None
_hereilla = None
# Android: hälytys äänellä puhelimen ilmoituksena (android.py asettaa), esim. kun yhteys autoon katkeaa ajon aikana.
ALERT_HOOK = None


def _keep_awake(on: bool):
    """Pitää laitteen hereillä mittauksen aikana: Windowsissa estää lepotilan, Androidissa pitää mittauksen etualalla."""
    global _hereilla
    if KEEP_AWAKE_HOOK is not None:
        on = bool(on)
        if on != _hereilla:
            try:
                ok = KEEP_AWAKE_HOOK(on)
            except Exception:  # noqa: BLE001
                ok = False
            _hereilla = on if ok is not False else None
        return
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))
    except Exception:  # noqa: BLE001
        pass


class App:
    def __init__(self, data_dir=None):
        try:
            from . import mittaustiedosto
            mittaustiedosto.default_folder()   # siirtää aiemman nimen mittauskansion ennen polkujen tarkistusta
        except Exception:  # noqa: BLE001
            pass
        self.storage = Storage(data_dir)
        self.krediitit = krediittimoduuli.Krediitit(self.storage)
        self._seuraava_rekisterointi = 0.0
        self.decoder = TeslaDecoder()
        self.recorder = Recorder(self)
        self.source = None
        from .laatu import Laatuvahti  # noqa: PLC0415
        self.laatu = Laatuvahti()        # tiedonsiirron laatuseula (laatu.py)
        self.lock = threading.RLock()
        self.notifier = Notifier(lambda: self.storage.settings())
        from . import kielet
        kielet.aseta(self.storage.settings().get("kieli"))
        kielet.aseta_yksikko(self.storage.settings().get("matkayksikko"))
        self.last_frame_wall = 0.0
        self._outage_notified = False
        self._katko_halytetty = False
        self.halytys: dict | None = None     # käyttöliittymälle: voimassa oleva hälytys (otsikko, teksti, aika)
        # Mittaukset, jotka pysähtyivät, koska sovellus suljettiin (puhelimen akunsäästö, uudelleenkäynnistys,
        # pakkosulku). Käyttöliittymä kertoo niistä seuraavalla avauskerralla, kunnes käyttäjä kuittaa.
        self.keskeytyneet: list[dict] = []
        self._mark_interrupted()

    @property
    def settings(self) -> dict:
        return self.storage.settings()

    def _mark_interrupted(self):
        from .recorder import JATKETTAVAT, JATKETTAVAT_VAIHEET
        for t in self.storage.tests():
            state = (t.get("tulos") or {}).get("keskeneräinen") or {}
            if t["tila"] == "käynnissä" and t["tyyppi"] in JATKETTAVAT and state.get("vaihe") in JATKETTAVAT_VAIHEET:
                self.storage.update_test(t["id"], tila="kesken")
                self.storage.add_event(t["id"], time.time(),
                                       "Ohjelma suljettiin kesken mittauksen. Mittausta voi jatkaa.")
                self.keskeytyneet.append({"id": t["id"], "tyyppi": t["tyyppi"], "jatkettava": True})
                continue
            if t["tila"] == "käynnissä":
                self.keskeytyneet.append({"id": t["id"], "tyyppi": t["tyyppi"], "jatkettava": False})
                self.storage.update_test(t["id"], tila="keskeytynyt")
                self.storage.add_event(t["id"], t["aloitettu"],
                                       "Ohjelma suljettiin kesken mittauksen. Mittaus merkittiin keskeytyneeksi.")

    # ------------------------------------------------------------------
    def notify(self, laji, title, message):
        name = None
        try:
            if self.recorder.active:
                v = self.storage.vehicle(self.recorder.vehicle_id) or {}
                name = v.get("rekisteri") or v.get("nimi")
        except Exception:  # noqa: BLE001
            pass
        from . import kielet  # noqa: PLC0415  otsikko käännetään ennen auton nimeä (muuten sanasto ei tunnista sitä)
        title = kielet.t(title)
        self.notifier.send(laji, f"{title} – {name}" if name else title, message)

    def halyta(self, title: str, message: str, kesto_s: float | None = 120.0):
        """Hälytys, joka huomataan ajon aikana: ääni ja ilmoitus puhelimessa sekä näkyvä ilmoitus ohjelmassa.
        Ilmoitus näkyy ohjelmassa kesto_s sekuntia (None = kunnes tilanne korjaantuu)."""
        from . import kielet  # noqa: PLC0415
        nyt = time.time()
        self.halytys = {"otsikko": title, "teksti": message, "aika": nyt,
                        "vanhenee": (nyt + kesto_s) if kesto_s else None}
        if ALERT_HOOK is not None:
            try:
                ALERT_HOOK(kielet.t(title), kielet.t(message))
            except Exception:  # noqa: BLE001
                pass

    def yhteysvahti(self):
        """Kutsutaan muutaman sekunnin välein. Ajotestin aikana katkos autoon hälytetään heti, jotta kuljettaja voi
        korjata johdon kiinnityksen ennen kuin mittaus kärsii."""
        from .recorder import AJO_VAIHEET, KATKO_HALYTYS_S  # noqa: PLC0415
        try:
            self.laatuvahti()
        except Exception:  # noqa: BLE001
            import traceback  # noqa: PLC0415
            traceback.print_exc()
        try:
            self.laitevahti()
        except Exception:  # noqa: BLE001
            pass
        r = self.recorder
        if not (r.active and r.vaihe in AJO_VAIHEET and self.source and not self.source.simulated):
            self._katko_halytetty = False
            return
        if self.last_frame_wall and time.time() - self.last_frame_wall > KATKO_HALYTYS_S:
            if not self._katko_halytetty:
                self._katko_halytetty = True
                self.storage.add_event(r.test_id, time.time(), "Yhteys autoon katkesi ajotestin aikana")
                self.notify("ongelmat", "Yhteys autoon katkesi",
                            "Tarkista sovittimen ja johdon kiinnitys. Mittaus jatkuu, kun yhteys palaa.")
                self.halyta("Yhteys autoon katkesi", "Tarkista sovittimen ja johdon kiinnitys. Mittaus jatkuu, kun yhteys palaa.",
                            kesto_s=None)
        elif self._katko_halytetty:
            self._katko_halytetty = False
            if self.halytys and self.halytys.get("vanhenee") is None:
                self.halytys = None

    def laitevahti(self):
        """Mittauksen aikana: hälytetään kerran, jos mittaavan laitteen akku on vähissä eikä laite lataudu."""
        from . import laite  # noqa: PLC0415
        r = self.recorder
        if not r.active:
            self._laite_halytetty = False
            return
        t = laite.tila()
        if laite.hairio(t) == "akku":
            if not getattr(self, "_laite_halytetty", False):
                self._laite_halytetty = True
                self.storage.add_event(r.test_id, time.time(), "Mittaavan laitteen akku on vähissä eikä laite lataudu")
                self.halyta("Laitteen akku on vähissä", "Kytke laite laturiin, jotta mittaus ei keskeydy.", kesto_s=600)
        elif t.get("lataa"):
            self._laite_halytetty = False

    def voimassa_oleva_halytys(self) -> dict | None:
        h = self.halytys
        if not h or not self.recorder.active:
            return None
        if h.get("vanhenee") is not None and time.time() > h["vanhenee"]:
            return None
        return {"otsikko": h["otsikko"], "teksti": h["teksti"], "aika": h["aika"]}

    def _on_frame(self, t, cid, data):
        self.last_frame_wall = time.time()
        self.laatu.syota(t, cid)
        self._outage_notified = False
        self.decoder.feed(t, cid, data)
        if self.recorder.active:
            self.recorder.on_frame(t, cid, data)

    def connect(self, kind: str, port: str | None = None, baud: int | None = None, **opts):
        with self.lock:
            self.disconnect()
            self.decoder.reset()
            if kind == "demo" and opts.get("sim") is not None:
                src = opts.pop("sim")          # testit: sama simuloitu auto uudelleen
            elif kind == "demo":
                from .simulator import ESITTELYAUTOT
                from . import polled
                car = ESITTELYAUTOT.get(opts.pop("auto", None) or "m3-lr", ESITTELYAUTOT["m3-lr"])
                model = profiles.get(car.get("malli_id"))
                pm = polled.for_model(model)
                if pm:
                    src = pm.simulator(model, **{**car["opts"], **opts})
                else:
                    src = BatterySimulator(**{**car["opts"], **opts})
                src.car_name = car["nimi"]
                src.malli_id = car.get("malli_id")
            else:
                if not port:
                    raise ValueError("Valitse sovittimen portti.")
                from . import polled, sovittimet
                model = profiles.get(opts.get("malli_id"))
                pm = polled.for_model(model)
                laitenimi = self._laitenimi(port)
                varm = sovittimet.varmistetut(self.storage)
                if pm:
                    loop, rare = pm.requests_for(model)
                    vaihto = pm.vaihtoehto_for(model) if hasattr(pm, "vaihtoehto_for") else None
                    src = PolledSource(port, baud or None, loop=loop, rare=rare, rx=pm.RX,
                                       protocol=getattr(pm, "PROTOKOLLA", "6"), fc=getattr(pm, "FC", None),
                                       vaihtoehto=vaihto, laitenimi=laitenimi, varmistetut=varm)
                else:
                    src = ObdLinkSource(port, baud or None, laitenimi=laitenimi, varmistetut=varm)
                src.malli_id = opts.get("malli_id")
            self.laatu.reset()
            self._configure_platform(getattr(src, "malli_id", None))
            self.source = src
            src.start(self._on_frame)
            return src

    @staticmethod
    def _laitenimi(port: str) -> str:
        """Laitteen nimi sovitinlistalta (Bluetooth-nimi tai USB-kuvaus) tunnistuksen vihjeeksi."""
        try:
            from .sources import list_ports  # noqa: PLC0415
            for p in list_ports():
                if p.get("laite") == port:
                    return p.get("nimi") or p.get("kuvaus") or port
        except Exception:  # noqa: BLE001
            pass
        return port

    # -- tiedonsiirron laatuseula (laatu.py) ------------------------------
    def laatuseula_kaytossa(self) -> bool:
        src = self.source
        if not src:
            return False
        ls = getattr(src, "laatuseula", None)
        return bool(ls if ls is not None else not src.simulated)

    def laatu_arvio(self) -> dict | None:
        src = self.source
        if not src:
            return None
        if not self.laatuseula_kaytossa():
            return {"tila": "ok", "syy": None, "sovitin": False, "mittarit": {}, "heikko_s": 0.0}
        return self.laatu.arvioi(self.decoder.state.platform, self.decoder.required_ids(), src, src.now(),
                                 skannaus=bool(src.scanning))

    def laatuesto(self, jatko: bool = False) -> str | None:
        """Syy, miksi mittausta ei voi aloittaa tai jatkaa heikon tiedonsiirron vuoksi (None: kunnossa)."""
        if not self.laatuseula_kaytossa():
            return None
        from .laatu import aloitusesto  # noqa: PLC0415
        return aloitusesto(self.laatu_arvio() or {}, getattr(self.source, "info", None) or {}, jatko=jatko)

    def laatuvahti(self):
        """Mittauksen aikana: sovittimesta johtuva jatkuva heikkous keskeyttää mittauksen ennen kuin tulos vääristyy."""
        r = self.recorder
        if not (r.active and not r.finishing and self.laatuseula_kaytossa()):
            return
        self.laatu_arvio()
        if self.laatu.keskeytettava():
            r.keskeyta_sovitin(dict(self.laatu.viimeisin))

    def _configure_platform(self, malli_id):
        """Kyselyihin perustuvan auton (Hyundai, Kia) tiedot asetetaan tulkitsijalle yhdistettäessä."""
        from . import polled
        model = profiles.get(malli_id)
        pm = polled.for_model(model)
        if pm:
            self.decoder.configure(pm.PLATFORM, **pm.decoder_opts(model))

    def disconnect(self):
        with self.lock:
            if self.recorder.active:
                if self.recorder.can_pause():
                    self.recorder.pause("Yhteys autoon katkaistiin")
                else:
                    self.recorder.cancel()
            if self.source:
                self.source.stop()
            self.source = None
            _keep_awake(False)

    def start_test(self, **kw):
        """Aloittaa mittauksen. Oikeasta autosta mittaus vaatii testiluvan (mittaustyypin hinta krediitteinä), esittelytilassa ei."""
        if self.source and self.source.simulated:
            tid = self.recorder.start(**kw)
            self.storage.update_test(tid, demo=1)
            _keep_awake(True)
            return tid
        from . import VERSIO
        from .server import platform_name
        este = self.laatuesto()
        if este:
            # Heikolla tiedonsiirrolla mittausta ei aloiteta: tulos vääristyisi. Krediittejä ei veloiteta.
            from . import kokemukset  # noqa: PLC0415
            kokemukset.tallenna(self, "estetty", kw.get("tyyppi"), kw.get("vehicle_id"), syy=este)
            raise RuntimeError(este)
        if kw.get("tyyppi") in ("pikatarkastus", "pika_ajo") and self.kunto_puuttuu():
            from . import kokemukset  # noqa: PLC0415
            kokemukset.tallenna(self, "estetty", kw.get("tyyppi"), kw.get("vehicle_id"))
            raise RuntimeError("Tämä auto ei ilmoita akun kuntoa, joten tämä mittaus ei anna tulosta. "
                               "Tarkin kunto saadaan kapasiteettimittauksella tai täydellä akkutestillä.")
        if kw.get("tyyppi") in ("pikatarkastus", "pika_ajo") and self.kunto_jumissa():
            # Akunhallinnan lukema ei kerro todellista kuntoa (esim. 100 % vuosia): raportilla ei saa voida esittää
            # sitä akun kuntona, joten testiä ei aloiteta eikä krediittejä veloiteta.
            raise RuntimeError("Tämän auton akunhallinta ilmoittaa akun kunnoksi 100 %, mikä ei kerro todellista "
                               "kuntoa. Tarkin kunto saadaan kapasiteettimittauksella tai täydellä akkutestillä.")
        try:
            lupa = self.krediitit.varaa(VERSIO, platform_name(), str(kw.get("tyyppi") or ""))
        except krediittimoduuli.PalveluVirhe as e:
            raise RuntimeError(str(e)) from None
        try:
            tid = self.recorder.start(**kw)
        except Exception:
            # Mittaus ei alkanut: lupa perutaan heti, jolloin krediitti palautuu.
            try:
                self.krediitit.peru(lupa["tunnus"], "Mittaus ei alkanut")
            except krediittimoduuli.PalveluVirhe:
                pass
            raise
        self.krediitit.kiinnita(tid, lupa)
        hylly = bool(lupa.get("maksuton")) or self.krediitit.hylly()
        self.storage.add_event(tid, time.time(), f"Testilupa {lupa.get('tunnusNaytto') or lupa['tunnus']}" + (
            ("" if not lupa.get("testi") else " (testitili: raportti merkitään testimittaukseksi)") if hylly else
            " (testitili: ei kuluta krediittiä, raportti merkitään testimittaukseksi)" if lupa.get("testi") else f" (krediittejä jäljellä {lupa.get('saldo')})"))
        _keep_awake(True)
        return tid

    def kunto_puuttuu(self) -> bool:
        """True, kun auto on vastannut kyselyihin mutta ei yhteenkään akun kunnon kyselyyn (esim. vanha ohjelmistoversio)."""
        from . import polled  # noqa: PLC0415
        src = self.source
        pm = polled.module(self.decoder.state.platform)
        tunnisteet = getattr(pm, "KUNTO_TUNNISTEET", None) if pm else None
        tilasto = getattr(src, "kyselytilasto", None) if src and not src.simulated else None
        if not tunnisteet or not tilasto or not getattr(src, "loop_lukittu", False):
            return False
        # Kuntotiedot on kysytty vähintään kahdesti, eikä niistä saatu kuntoa (ei vastausta, kielto tai mahdoton arvo).
        kysytty = all(sum((tilasto.get(c) or [0, 0])[:2]) >= 2 for c in tunnisteet)
        return kysytty and self.decoder.state.nfp_kwh is None

    def kunto_jumissa(self) -> bool:
        """Akunhallinnan kuntolukema on merkille tyypillisesti jumissa (alustamoduulin SOH_JUMISSA_YLI)."""
        from .analysis import _soh_jumissa_alusta  # noqa: PLC0415
        st = self.decoder.state
        return _soh_jumissa_alusta(st.platform, st.bms_soh_pct)

    def live_kunto_sallittu(self) -> bool:
        src = self.source
        t = self.storage.test(self.recorder.test_id) if self.recorder.active and self.recorder.test_id else None
        return krediittimoduuli.live_kunto_sallittu(t, bool(src and src.simulated))

    def peru_lupa(self, tid: int, syy: str) -> str:
        """Keskeytetyn mittauksen lupa perutaan, jos se on vielä mahdollista (krediitti palautuu)."""
        try:
            tila = self.krediitit.peru_mittauksen_lupa(tid, syy)
        except Exception:  # noqa: BLE001
            return ""
        if tila == "peruttu":
            self.storage.add_event(tid, time.time(), "Testilupa peruttiin." if self.krediitit.hylly(self.storage.test(tid))
                                   else "Testilupa peruttiin, krediitit palautuivat tilille.")
        elif tila == "peru_odottaa":
            self.storage.add_event(tid, time.time(), "Testiluvan peruminen lähetetään, kun verkkoyhteys palaa.")
        elif tila == "hyvitettavissa":
            self.storage.add_event(tid, time.time(), "Perumisaika on kulunut. Jos mittaus keskeytyi AKVERIsta johtuvasta syystä, lähetä hyvityspyyntö.")
        return tila

    def mittaus_valmis(self, tid: int, result: dict):
        """Kutsutaan, kun mittaus on valmis ja analysoitu. Luvallisen mittauksen rekisteröinti vaatii verkkoa, joten se
        tehdään taustalla. Esittelytilan mittaus käsitellään heti."""
        from . import kokemukset  # noqa: PLC0415
        from .analysis import uskottavuus  # noqa: PLC0415
        t0 = self.storage.test(tid) or {}
        kokemukset.tallenna(self, "hylatty" if uskottavuus(result) else "valmis", t0.get("tyyppi"), t0.get("vehicle_id"))
        if krediittimoduuli.luvan_tila(self.storage.test(tid) or {}) == "varattu":
            threading.Thread(target=self._jalkikasittely, args=(tid, result), name="akveri-valmis", daemon=True).start()
        else:
            self._jalkikasittely(tid, result)

    def _jalkikasittely(self, tid: int, result: dict):
        from . import VERSIO
        y = (result or {}).get("yhteenveto") or {}
        if y.get("kunto_pct") is not None:
            kwh = y.get("kapasiteetti_kwh")
            txt = f"Akun kunto {y['kunto_pct']:.1f} %".replace(".", ",") + \
                  (f", kapasiteetti {kwh:.1f} kWh".replace(".", ",") if kwh else "") + ". Raportti on valmis."
        else:
            txt = "Mittaus on valmis. Avaa tulos ohjelmasta."
        t = self.storage.test(tid) or {}
        if krediittimoduuli.luvan_tila(t) == "varattu":
            from .analysis import uskottavuus  # noqa: PLC0415
            syyt = uskottavuus(result or t.get("tulos"))
            if syyt:
                tila = self.krediitit.hylkaa_epauskottava(tid, syyt)
                self.notify("ongelmat", "Tulosta ei voitu varmistaa",
                            " ".join(syyt) + ("" if self.krediitit.hylly(self.storage.test(tid)) else
                                              " Krediitit palautuivat tilille." if tila == "peruttu" else
                                              " Krediitit palautetaan, kun hyvitys on käsitelty."))
                return
            try:
                self.krediitit.rekisteroi(tid, VERSIO)
                self.storage.add_event(tid, time.time(), "Raportti rekisteröity akveri.fi-palveluun.")
            except krediittimoduuli.PalveluVirhe as e:
                self.storage.add_event(tid, time.time(), f"Raportin rekisteröinti odottaa: {e}")
                txt += " Raportti rekisteröidään tarkistettavaksi, kun verkkoyhteys on käytettävissä."
        if not krediittimoduuli.tulos_naytettavissa(self.storage.test(tid) or {}):
            # Perumisaikana tulosta ei näytetä eikä tallenneta: ilmoitus ja tiedostot tehdään rekisteröinnin jälkeen.
            self.notify("valmis", "Mittaus valmis", "Mittaus on valmis. Tulos näytetään, kun raportti on rekisteröity "
                        "akveri.fi-palveluun. Tarkista verkkoyhteys.")
            return
        self._valmis_ilmoitus_ja_tallennus(tid, txt)

    def _valmis_ilmoitus_ja_tallennus(self, tid: int, txt: str):
        self.notify("valmis", "Mittaus valmis", txt)
        if self.settings.get("mittaus_tallennus", True):
            try:
                from . import mittaustiedosto
                paths = mittaustiedosto.save_to_folder(self.storage, tid)
                if paths:
                    self.storage.add_event(tid, time.time(), f"Mittaustiedosto ja raportti tallennettu: {paths[0].parent}")
            except Exception as e:  # noqa: BLE001
                self.storage.add_event(tid, time.time(), f"Mittaustiedoston tallennus epäonnistui: {e}")

    def _myohassa_rekisteroity(self, tid: int):
        """Verkkoyhteyden palattua rekisteröity raportti: nyt tulos ilmoitetaan ja tiedostot tallennetaan."""
        self.storage.add_event(tid, time.time(), "Raportti rekisteröity akveri.fi-palveluun.")
        t = self.storage.test(tid) or {}
        y = (t.get("tulos") or {}).get("yhteenveto") or {}
        if y.get("kunto_pct") is not None:
            kwh = y.get("kapasiteetti_kwh")
            txt = f"Akun kunto {y['kunto_pct']:.1f} %".replace(".", ",") + \
                (f", kapasiteetti {kwh:.1f} kWh".replace(".", ",") if kwh else "") + ". Raportti on valmis."
        else:
            txt = "Mittaus on valmis. Avaa tulos ohjelmasta."
        self._valmis_ilmoitus_ja_tallennus(tid, txt)

    def _rekisteroi_odottavat(self):
        from . import VERSIO
        try:
            krediittimoduuli.kasittele_odottavat(self.krediitit, VERSIO, self._myohassa_rekisteroity)
        except Exception:  # noqa: BLE001
            pass

    def resume_test(self, tid: int):
        t = self.storage.test(tid) or {}
        v = self.storage.vehicle(t.get("vehicle_id")) or {}
        live = self.decoder.state.vin
        if v.get("vin") and live and v["vin"] != live:
            raise ValueError("Kytketty auto ei ole sama kuin mittauksen auto.")
        este = self.laatuesto()
        if este:
            raise ValueError(self.laatuesto(jatko=True) or este)
        self.recorder.resume(tid)
        _keep_awake(True)
        return tid

    def _taustalla(self, nimi: str, kohde, *args) -> bool:
        """Käynnistää taustatyön, ellei saman niminen ole jo käynnissä. Hitaalla verkkoyhteydellä edellinen lähetys voi
        kestää seuraavaan kierrokseen asti: samaa työtä ei aloiteta rinnalle (ei päällekkäisiä lähetyksiä)."""
        if any(t.name == nimi and t.is_alive() for t in threading.enumerate()):
            return False
        threading.Thread(target=kohde, args=args, name=nimi, daemon=True).start()
        return True

    def tick(self):
        """Kutsutaan säännöllisesti: tallentaa puskurit, vapauttaa lepotilan eston ja rekisteröi odottavat raportit."""
        if time.time() >= self._seuraava_rekisterointi:
            self._seuraava_rekisterointi = time.time() + 120
            if self.krediitit.odottavat():
                self._taustalla("akveri-rekisterointi", self._rekisteroi_odottavat)
            from . import kehitysdata, kokemukset  # noqa: PLC0415
            if kokemukset.odottavia(self.storage):
                self._taustalla("akveri-kokemukset", kokemukset.laheta, self.krediitit, self.storage)
            if kehitysdata.odottavia(self.storage) and not self.recorder.active:
                self._taustalla("akveri-kehitysdata", kehitysdata.laheta, self.krediitit, self.storage)
            if self.storage.settings().get("kehitysdata_poisto_odottaa"):
                self._taustalla("akveri-kehitysdata-poisto", kehitysdata.poista_palvelusta, self)
        if self.recorder.active:
            _keep_awake(True)
            self.recorder.flush()
            if (self.source and not self.source.simulated and self.last_frame_wall
                    and time.time() - self.last_frame_wall > 300 and not self._outage_notified):
                self._outage_notified = True
                self.notify("ongelmat", "Yhteys autoon katkesi",
                            "Autosta ei ole saatu tietoja viiteen minuuttiin. Tarkista sovitin ja että auto on hereillä.")
        else:
            _keep_awake(False)
