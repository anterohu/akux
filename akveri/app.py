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
        from .varaustila import Varaustilavahti  # noqa: PLC0415
        self.varaustila = Varaustilavahti()  # varaustilan uskottavuus (varaustila.py)
        self.malli_epaselva = None          # akun koko ei selvinnyt autosta yksiselitteisesti (mallitarkistus)
        self.malli_vaihdettu = None         # akun koko korjattiin autosta (mallitarkistus)
        self.malli_vahvistettu = False      # käyttäjä on vahvistanut automaattisesti tunnistetun mallin
        self.malli_kayttajan = None         # käyttäjä valitsi akun koon vaihtoehdoista (mallitarkistus ei kysy uudelleen)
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
                self._sulje_keskeytynyt(t, "Ohjelma suljettiin kesken mittauksen.")

    def _sulje_keskeytynyt(self, t: dict, syy: str):
        """Keskeytynyt mittaus, jota ei voi jatkaa: lupa perutaan, kun yhteys on (maksuton tai testitilin lupa aina,
        muuten perumisaikana; krediittiajan jälkeen hyvityspyyntö), ja kehitykseen lähtee kokemus ja beta-vaiheessa
        mittaustiedosto. Näin palvelimelle ei jää avoimia lupia, ja keskeytyksetkin näkyvät kehityksessä."""
        from . import kehitysdata, kokemukset  # noqa: PLC0415
        try:
            if t.get("lupa") and krediittimoduuli.luvan_tila(t) == "varattu":
                # Lähetetään, kun yhteys on: perumisaikana lupa perutaan, sen jälkeen palvelu kieltäytyy (409) ja
                # hyvityspyyntö lähtee automaattisesti ylläpidon käsiteltäväksi (kasittele_odottavat).
                self.storage.update_test(t["id"], lupa_tila="peru_odottaa")
            kehitysdata.beta_keskeytynyt(self.storage, t["id"])
            kokemukset.tallenna_testista(self, self.storage.test(t["id"]) or t, "keskeytetty", syy)
        except Exception:  # noqa: BLE001
            pass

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
        try:
            self.mallitarkistus()
        except Exception:  # noqa: BLE001
            import traceback  # noqa: PLC0415
            traceback.print_exc()
        try:
            self.varaustilavahti()
        except Exception:  # noqa: BLE001
            import traceback  # noqa: PLC0415
            traceback.print_exc()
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
        k = getattr(self, "kartoitus", None)
        if k and not k.valmis and kind != "demo":
            raise ValueError("Auton kartoitus on käynnissä. Odota, että se valmistuu.")
        self._tallenna_kartoitus()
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
                auto_ehdokkaat = None
                if opts.get("malli_id") == "auto":
                    # Automaattinen tunnistus: alusta ja merkki autosta, akun koko tarkistetaan yhdistämisen jälkeen
                    opts["malli_id"], auto_ehdokkaat = self._tunnista_auto(port, baud)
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
                src.auto_ehdokkaat = auto_ehdokkaat
            self.laatu.reset()
            self.varaustila.reset()
            self.malli_epaselva = None
            self.malli_vaihdettu = None
            self.malli_vahvistettu = False
            self.malli_kayttajan = None
            self._configure_platform(getattr(src, "malli_id", None))
            self.source = src
            src.start(self._on_frame)
            self._yhteys_kirjattu = False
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

    def varaustilavahti(self):
        """Akunhallinnan varaustilaa verrataan levossa kennojännitteisiin (varaustila.py). Vahvistettu poikkeama estää
        mittauksen aloittamisen ja päättää käynnissä olevan mittauksen ilman tulosta."""
        from . import varaustila  # noqa: PLC0415
        src = self.source
        if not src:
            return None
        st = self.decoder.state
        model = profiles.get(getattr(src, "malli_id", None))
        kemia = (model or {}).get("kemia") or "NMC"
        if not varaustila.kaytossa(st.platform, kemia):
            return None
        nyt = src.now()
        ika = self.decoder.tiedon_ika(nyt)
        if ika is None or ika > 30:
            return self.varaustila.poikkeama       # auto lepotilassa: lepo jatkuu, vertailua ei tehdä vanhoilla arvoilla
        p = self.varaustila.syota(nyt, st.pack_i, st.soc_avg, self.decoder.bricks_list(max_ika=60), kemia)
        r = self.recorder
        if p and r.active and not r.finishing:
            r.keskeyta_varaustila(p)
        return p

    def _tunnista_auto(self, port, baud):
        """Kokeilee tuettujen alustojen lukukyselyt (tunnistus.py). Palauttaa (aloitusmalli, ehdokasmallit)."""
        from . import tunnistus, kokemukset  # noqa: PLC0415
        # Ensin kuunnellaan (ei lähetetä mitään): Tesla lähettää akun tiedot itse. Sitten muiden merkkien lukukyselyt.
        try:
            kuuntelu = tunnistus.kuuntele_tesla(port, baud, laitenimi=self._laitenimi(port))
        except Exception as e:  # noqa: BLE001
            kuuntelu = {"tesla": False, "viesteja": 0, "tesla_viesteja": 0, "virhe": str(e)}
        if kuuntelu.get("tesla"):
            self.tunnistus_tulos = {"alusta": "tesla", "kuuntelu": kuuntelu}
            return "tesla", None
        tulos = tunnistus.kokeile(port, baud, laitenimi=self._laitenimi(port))
        tulos["kuuntelu"] = kuuntelu
        self.tunnistus_tulos = tulos
        try:
            kokemukset.tallenna_tunnistus(self, tulos)
        except Exception:  # noqa: BLE001
            pass
        ehd = [profiles.get(i) for i in tulos.get("ehdokkaat") or []]
        ehd = [m for m in ehd if m]
        if not ehd:
            if not kokemukset.ehti_autoon(tulos):
                raise ValueError("Lukulaitteeseen ei saatu yhteyttä. Tarkista, että lukulaite on kytketty autoon ja "
                                 "yhdistetty tähän laitteeseen, ja yritä uudelleen. Tiedot lähetetään kehitykseen.")
            if tulos.get("tukematon"):
                raise ValueError("Auto vastasi, mutta sen alustaa ei vielä tueta. Tunnistuksen tiedot lähetetään "
                                 "kehitykseen.")
            if tulos.get("alusta"):
                raise ValueError("Auton akunhallinta vastasi, mutta tätä mallia tai vuosimallia ei vielä tueta. "
                                 "Tunnistuksen tiedot lähetetään kehitykseen.")
            raise ValueError("Autoa ei tunnistettu. Tämän auton akunhallinta ei vastannut yhdenkään tuetun merkin "
                             "kyselyihin. Tarkista, että auto on käynnistetty (READY) ja lukulaite on kytketty, tai "
                             "valitse auto luettelosta. Tunnistuksen tiedot lähetetään kehitykseen.")
        # Aloitusmalliksi suurin kennomäärä: autosta luettu kennomäärä voi korjata sitä vain alaspäin
        ehd.sort(key=lambda m: -(m.get("sarjakennot") or 0) if not isinstance(m.get("sarjakennot"), list) else 0)
        return ehd[0]["id"], [m["id"] for m in ehd]

    def mallitarkistus(self) -> str | None:
        """Tunnistaa akun koon autosta. Jos autossa on eri määrä kennoryhmiä kuin valitussa mallissa (tai akun
        energiasisältö ei sovi valittuun kokoon), malli vaihdetaan auton mukaiseksi ennen mittausta. Jos sopivia
        malleja on useita, mittausta ei aloiteta ennen kuin oikea akun koko on valittu (mallitarkistus_esto).
        Palauttaa vaihdetun mallin tunnisteen tai None."""
        src = self.source
        if not src or self.recorder.active:
            return None
        from . import polled  # noqa: PLC0415
        nykyinen = profiles.get(getattr(src, "malli_id", None))
        pm = polled.for_model(nykyinen)
        if not nykyinen or not pm:
            return None
        # Akun koko energiasisällöstä: akunhallinnan kuntoprosentti ei riipu valitusta koosta, joten energiasisällön
        # ja kuntoprosentin on sovittava yhteen (esimerkiksi 52 ja 77 kWh:n akussa on molemmissa 96 kennoa). Ilman
        # kuntoprosenttia korjataan vain mahdoton tilanne (energiaa enemmän kuin valitussa akussa uutena).
        YLA, SOH_TOL = 1.08, 8.0
        hk = self.decoder.hk or {}
        kennot = hk.get("cells")
        energia = hk.get("energia_kwh")
        soh = self.decoder.state.bms_soh_pct

        def sopii(m):
            if not energia:
                return True
            if energia > YLA * m["viite_kwh"]:
                return False
            return soh is None or abs(100 * energia / m["viite_kwh"] - min(soh, 100.0)) <= SOH_TOL

        # Akun jännitteestä laskettu kennomäärä paljastaa kennot, joita valitun mallin kyselyt eivät lue
        # (esimerkiksi 98-kennoinen Kona, kun valittuna on 96-kennoinen Ioniq).
        jannitteesta = self._kennot_jannitteesta(pm, kennot)
        # Käytetään vain, jos jännitteestä laskettu määrä vastaa jonkin saman merkin mallin kennomäärää: muuten
        # (esimerkiksi auto ilmoittaa akun jännitteen eri kohdasta) mittausta ei estetä tämän perusteella.
        lisaa = bool(jannitteesta and kennot and jannitteesta >= kennot + 2 and any(
            m.get("alusta") == nykyinen.get("alusta") and m.get("merkki") == nykyinen.get("merkki")
            and profiles._cells_match(m, jannitteesta) for m in profiles.models()))
        if lisaa:
            kennot = jannitteesta
        if self.malli_kayttajan == nykyinen["id"] and not lisaa and not (
                hk.get("kennomaara_valittu") and kennot and kennot != nykyinen.get("sarjakennot")):
            # Käyttäjä valitsi koon vaihtoehdoista; uusi kysymys vain, jos kennomäärä on ristiriidassa valinnan kanssa
            self.malli_epaselva = None
            return None
        auto = getattr(src, "auto_ehdokkaat", None)
        if auto and len(auto) > 1:
            return self._auto_ratkaisu(src, auto, nykyinen, kennot, sopii)
        ristiriita = (bool(hk.get("kennomaara_valittu")) or lisaa) and kennot and kennot != nykyinen.get("sarjakennot")
        energia_vaara = not sopii(nykyinen)
        kemia_vaara = self._kemia_ristiriita(nykyinen)
        if not ristiriita and not energia_vaara and not kemia_vaara:
            self.malli_epaselva = None
            return None
        n = kennot if (ristiriita or kemia_vaara or nykyinen.get("sarjakennot") is None) else nykyinen.get("sarjakennot")
        ehdokkaat = [m for m in profiles.models()
                     if m.get("alusta") == nykyinen.get("alusta") and m.get("merkki") == nykyinen.get("merkki")
                     and profiles._cells_match(m, n) and m["id"] != nykyinen["id"]]
        if ehdokkaat and ristiriita:
            # Saman merkin akut, joiden kennomäärää ei tiedetä (luetaan autosta), voivat olla yhtä hyvin oikeita:
            # ne tarjotaan vaihtoehtoina, eikä mallia vaihdeta yksin kennomäärän perusteella toiseen malliin
            # (esimerkiksi BYD Atto 2 45 kWh ja Dolphin 44,9 kWh: molemmissa 104 kennoa). Vuosimalli rajaa alla.
            ehdokkaat += [m for m in profiles.models()
                          if m.get("alusta") == nykyinen.get("alusta") and m.get("merkki") == nykyinen.get("merkki")
                          and m.get("sarjakennot") is None and m["id"] != nykyinen["id"] and m not in ehdokkaat]
        if kemia_vaara:
            ehdokkaat = [m for m in ehdokkaat if (m["kemia"] == "LFP") != (nykyinen["kemia"] == "LFP")]
        if not ehdokkaat and (ristiriita or kemia_vaara):
            # Kennomäärältään tuntematon saman merkin akku (esimerkiksi LFP-akku, jonka kennomäärä luetaan autosta)
            ehdokkaat = [m for m in profiles.models()
                         if m.get("alusta") == nykyinen.get("alusta") and m.get("merkki") == nykyinen.get("merkki")
                         and m.get("sarjakennot") is None and m["id"] != nykyinen["id"]
                         and (not kemia_vaara or (m["kemia"] == "LFP") != (nykyinen["kemia"] == "LFP"))]
        ehdokkaat = self._vuosimallin_ehdokkaat(ehdokkaat, nykyinen)
        if not n:
            # Kennomäärää ei tiedetä (MG ilmoittaa vain lohkojen ääriarvot): vain mallit, joiden kyselyihin auto
            # vastaa samalla tavalla (sama kyselyryhmä), kelpaavat.
            ehdokkaat = [m for m in ehdokkaat if m.get("kyselyryhma") == nykyinen.get("kyselyryhma")]
        if energia:
            ehdokkaat = [m for m in ehdokkaat if sopii(m)]
        ehdokkaat = self._rajaa_ehdokkaat(ehdokkaat, energia, soh)
        if not ehdokkaat and not ristiriita:
            # Energiasisältö tai akkukemia ei sovi mihinkään saman merkin akkuun: tilanne kirjataan kehitykseen,
            # mutta mittausta ei estetä (akunhallinnan kuntoprosentti pitää).
            self.malli_epaselva = None
            return None
        if len(ehdokkaat) != 1:
            self.malli_epaselva = {"kennot": n, "vaihtoehdot": [m["nimi"] for m in ehdokkaat],
                                   "idt": [m["id"] for m in ehdokkaat]}
            return None
        uusi = ehdokkaat[0]
        self._vaihda_malli(uusi, nykyinen, kennot)
        self.malli_epaselva = None
        return uusi["id"]

    def _vuosimallin_ehdokkaat(self, ehdokkaat, nykyinen):
        """Valmistenumeron vuosimalli rajaa saman kennomäärän akut. Jos yksikään ei sovi vuosimalliin (esimerkiksi
        88 kennoa: Ioniq Electric 38,3 kWh päättyi 2022, uusi Kona 48,4 kWh alkoi 2023), ehdokkaiksi otetaan saman
        merkin vuosimalliin sopivat akut, joiden kennomäärä luetaan autosta. Ilman vuosimallia mikään ei muutu."""
        from . import vin as vinmod  # noqa: PLC0415
        v = vinmod.decode(self.decoder.state.vin) if self.decoder.state.vin else {}
        vuosi = v.get("vuosimalli") if v.get("kelvollinen") else None
        if not vuosi or not ehdokkaat:
            return ehdokkaat
        vuodelta = [m for m in ehdokkaat if vuosi in m["vuodet"]]
        if vuodelta:
            return vuodelta
        tuntemattomat = [m for m in profiles.models()
                         if m.get("alusta") == nykyinen.get("alusta") and m.get("merkki") == nykyinen.get("merkki")
                         and m.get("sarjakennot") is None and m["id"] != nykyinen["id"] and vuosi in m["vuodet"]]
        return tuntemattomat or ehdokkaat

    def _rajaa_ehdokkaat(self, ehdokkaat, energia, soh):
        """Rajaa samaan kennomäärään sopivat akut. Valmistenumeron vuosimalli rajaa ensin. Energiasisältö ja kunto
        ratkaisevat vain, jos ero seuraavaksi parhaaseen on selvä (yli 4 %-yksikköä): esimerkiksi MEB 58 ja 59 kWh
        eroavat vain 1,6 %, jolloin käyttäjä valitsee."""
        if len(ehdokkaat) > 1:
            from . import vin as vinmod  # noqa: PLC0415
            v = vinmod.decode(self.decoder.state.vin) if self.decoder.state.vin else {}
            vuosi = v.get("vuosimalli") if v.get("kelvollinen") else None
            if vuosi:
                vuodelta = [m for m in ehdokkaat if vuosi in m["vuodet"]]
                if vuodelta:
                    ehdokkaat = vuodelta
        if len(ehdokkaat) > 1 and energia and soh is not None:
            ero = sorted(((abs(100 * energia / m["viite_kwh"] - min(soh, 100.0)), i) for i, m in enumerate(ehdokkaat)))
            if ero[1][0] - ero[0][0] > 4.0:
                ehdokkaat = [ehdokkaat[ero[0][1]]]
        return ehdokkaat

    def _kemia_ristiriita(self, malli) -> bool:
        """Valitun mallin akkukemia ei sovi kennojännitteisiin levossa. LFP-kennon lepojännite on enintään noin
        3,45 V (täydessä akussa hetkellisesti enemmän), NMC/NCA-kennon yli 3,55 V, kun varaustila on yli 20 %."""
        st = self.decoder.state
        if st.pack_i is None or abs(st.pack_i) > 3.0 or st.soc_avg is None:
            return False
        with self.decoder.lock:
            arvot = [v for v in st.bricks.values() if v]
        if len(arvot) < 10:
            return False
        ka = sum(arvot) / len(arvot)
        if malli["kemia"] == "LFP":
            return ka > 3.62 and st.soc_avg < 95
        return 20 < st.soc_avg and ka < 3.45

    def _kennot_jannitteesta(self, pm, kennot):
        """Sarjaan kytkettyjen kennoryhmien määrä akun jännitteestä ja kennojännitteiden keskiarvosta levossa.
        Oikeissa autoissa (Ioniq 38, ID.3, Model 3) laskettu määrä on 0,4 kennon tarkkuudella oikea. MG ilmoittaa vain
        lohkojen ääriarvot, joten sille määrää ei lasketa."""
        st = self.decoder.state
        if not pm or getattr(pm, "LOHKOITTAIN", False) or not kennot or not st.pack_v:
            return None
        if st.pack_i is None or abs(st.pack_i) > 3.0:
            return None
        with self.decoder.lock:
            arvot = [v for v in st.bricks.values() if v]
        if len(arvot) < kennot or not arvot:
            return None
        n = st.pack_v / (sum(arvot) / len(arvot))
        if abs(n - round(n)) > 0.45:
            return None
        return int(round(n))

    def _auto_ratkaisu(self, src, auto, nykyinen, kennot, sopii):
        """Automaattisessa tunnistuksessa akun koko valitaan ehdokkaista autosta luetun kennomäärän ja
        energiasisällön perusteella, kun ne on saatu. Jos ehdokkaita jää useita, käyttäjä valitsee."""
        from . import polled  # noqa: PLC0415
        pm = polled.module(self.decoder.state.platform)
        tilasto = getattr(src, "kyselytilasto", None) or {}
        tunnisteet = getattr(pm, "KUNTO_TUNNISTEET", ()) if pm else ()
        valmis = bool(kennot) and (src.simulated or not tunnisteet or
                                   all(sum((tilasto.get(c) or [0, 0])[:2]) >= 2 for c in tunnisteet))
        if not valmis:
            self.malli_epaselva = {"kennot": kennot or 0, "vaihtoehdot": [], "odottaa": True}
            return None
        ehd = [profiles.get(i) for i in auto]
        ehd = [m for m in ehd if m and (m.get("sarjakennot") is None or profiles._cells_match(m, kennot)) and sopii(m)]
        ehd = self._rajaa_ehdokkaat(ehd, (self.decoder.hk or {}).get("energia_kwh"), self.decoder.state.bms_soh_pct)
        if len(ehd) != 1:
            self.malli_epaselva = {"kennot": kennot, "vaihtoehdot": [m["nimi"] for m in ehd],
                                   "idt": [m["id"] for m in ehd], "auto": True}
            return None
        src.auto_ehdokkaat = [ehd[0]["id"]]
        self.malli_epaselva = None
        if ehd[0]["id"] != nykyinen["id"]:
            self._vaihda_malli(ehd[0], nykyinen, kennot)
            return ehd[0]["id"]
        return None

    def _vaihda_malli(self, uusi: dict, vanha: dict, kennot):
        from . import polled  # noqa: PLC0415
        src = self.source
        pm = polled.for_model(uusi)
        energia = (self.decoder.hk or {}).get("energia_kwh")
        src.malli_id = uusi["id"]
        loop, rare = pm.requests_for(uusi)
        src.loop, src.rare = loop, rare
        if hasattr(pm, "vaihtoehto_for"):
            src.vaihtoehto = pm.vaihtoehto_for(uusi)
        self.decoder.configure(pm.PLATFORM, **pm.decoder_opts(uusi))
        if energia:
            self.decoder.hk["energia_kwh"] = energia
        self.decoder.state.nfp_kwh = None          # kunto lasketaan uudelleen oikean mallin mukaan
        self.varaustila.reset()                    # varaustilan vertailu alkaa alusta oikean akkukemian mukaan
        self.malli_vaihdettu = {"vanha": vanha["nimi"], "uusi": uusi["nimi"], "kennot": kennot}
        # Tallennettu auto päivitetään samalla, ettei seuraava yhteys käytä väärää kokoa
        vin = self.decoder.state.vin
        try:
            v = self.storage.find_vehicle_by_vin(vin) if vin else None
            if v and v.get("malli_id") != uusi["id"]:
                self.storage.update_vehicle(v["id"], {"malli_id": uusi["id"]})
        except Exception:  # noqa: BLE001
            pass

    def valitse_malli(self, malli_id: str) -> str:
        """Käyttäjä valitsee akun koon mallitarkistuksen vaihtoehdoista. Vain tarjotut vaihtoehdot kelpaavat."""
        e = getattr(self, "malli_epaselva", None) or {}
        if not self.source or malli_id not in (e.get("idt") or []):
            raise ValueError("Valittua akkua ei ole vaihtoehdoissa.")
        if self.recorder.active:
            raise ValueError("Akun kokoa ei voi vaihtaa mittauksen aikana.")
        uusi = profiles.get(malli_id)
        nykyinen = profiles.get(getattr(self.source, "malli_id", None)) or uusi
        if uusi["id"] != nykyinen["id"]:
            self._vaihda_malli(uusi, nykyinen, (self.decoder.hk or {}).get("cells"))
        if getattr(self.source, "auto_ehdokkaat", None):
            self.source.auto_ehdokkaat = [uusi["id"]]
            self.malli_vahvistettu = True
        self.malli_kayttajan = uusi["id"]
        self.malli_epaselva = None
        self.malli_vaihdettu = None
        return uusi["nimi"]

    def malli_vahvistettava(self) -> dict | None:
        """Automaattisesti tunnistettu malli on vahvistettava ennen mittausta: tuntematon malli (esimerkiksi saman
        merkin uusi malli, jota ei vielä tueta) voi vastata samoihin kyselyihin kuin tuettu malli."""
        src = self.source
        auto = getattr(src, "auto_ehdokkaat", None) if src else None
        if not auto or len(auto) != 1 or getattr(self, "malli_epaselva", None) or self.malli_vahvistettu:
            return None
        m = profiles.get(src.malli_id)
        return {"nimi": m["nimi"] if m else src.malli_id, "malli_id": src.malli_id}

    def vahvista_malli(self, kylla: bool) -> str:
        v = self.malli_vahvistettava()
        if not v:
            raise ValueError("Vahvistettavaa mallia ei ole.")
        if kylla:
            self.malli_vahvistettu = True
            return v["nimi"]
        self.disconnect()
        raise ValueError("Yhteys katkaistiin. Valitse auto luettelosta. Jos autoasi ei ole luettelossa, sitä ei vielä "
                         "tueta.")

    def mallitarkistus_esto(self) -> str | None:
        e = getattr(self, "malli_epaselva", None)
        if not e:
            v = self.malli_vahvistettava()
            if v:
                # Mallin nimi näytetään erikseen: nimessä voi olla piste (ID. Buzz), joka katkaisisi käännöksen
                return "Vahvista automaattisesti tunnistettu malli ennen mittausta."
            return None
        from . import polled  # noqa: PLC0415
        src = self.source
        pm = polled.module(self.decoder.state.platform)
        tilasto = getattr(src, "kyselytilasto", None) or {}
        tunnisteet = getattr(pm, "KUNTO_TUNNISTEET", ()) if pm else ()
        if e.get("odottaa") or (src and not src.simulated and tunnisteet and
                                any(sum((tilasto.get(c) or [0, 0])[:2]) < 2 for c in tunnisteet)):
            return "Akun kokoa tunnistetaan vielä autosta. Odota noin kaksi minuuttia ja aloita mittaus uudelleen."
        if e.get("auto") and not e.get("vaihtoehdot"):
            # Automaattinen tunnistus: alusta vastasi, mutta kennomäärä tai akun koko ei sovi yhteenkään tuettuun
            # malliin (esimerkiksi saman merkin uusi malli). Mittausta ei tehdä väärän mallin tiedoilla.
            return ("Auton akunhallinta vastasi, mutta tätä mallia tai vuosimallia ei vielä tueta. Mittausta ei voi "
                    "aloittaa.")
        if e.get("vaihtoehdot"):
            # Vaihtoehdot näytetään erikseen (mallitunnistus-tila), ei käännettävän lauseen sisällä
            return "Akun koko ei selvinnyt autosta yksiselitteisesti. Valitse autosi akku vaihtoehdoista."
        return ("Autossa on {} kennoryhmää, eikä akun koko selvinnyt autosta yksiselitteisesti. Katkaise yhteys ja "
                "yhdistä uudelleen valitsemalla oikea akun koko.").format(e["kennot"])

    def varaustilaesto(self) -> str | None:
        from .varaustila import SYY  # noqa: PLC0415
        return SYY if self.varaustila.poikkeama else None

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

    # -- auton kartoitus (autot, joita ei vielä tueta) -----------------------
    def aloita_kartoitus(self, port: str, baud: int | None = None, lahde=None):
        """Käynnistää kartoituksen (kartoitus.py: vain lukukyselyt). Nykyinen yhteys katkaistaan ensin, koska
        lukulaitetta voi käyttää vain yksi lukija kerrallaan. Mittauksen aikana kartoitusta ei tehdä."""
        from . import kartoitus  # noqa: PLC0415
        if self.recorder.active:
            raise ValueError("Kartoitusta ei voi tehdä mittauksen aikana.")
        k = getattr(self, "kartoitus", None)
        if k and not k.valmis:
            raise ValueError("Kartoitus on jo käynnissä.")
        self._tallenna_kartoitus()                  # edellinen, jos tietoja ei annettu
        self.disconnect()
        self.kartoitus = kartoitus.Kartoitus(port, baud, laitenimi=self._laitenimi(port), lahde=lahde)
        self.kartoitus_tallennettu = False
        self.kartoitus.aloita()
        return self.kartoitus.tila()

    def _tallenna_kartoitus(self, kayttaja: dict | None = None) -> bool:
        k = getattr(self, "kartoitus", None)
        if not k or not k.valmis or getattr(self, "kartoitus_tallennettu", True):
            return False
        from . import kokemukset  # noqa: PLC0415
        self.kartoitus_tallennettu = True
        kokemukset.tallenna_valmis(self.storage, k.kokemus(kayttaja))
        return True

    def kartoituksen_tiedot(self, body: dict) -> bool:
        """Käyttäjän antamat auton tiedot liitetään kartoitukseen, ja se tallennetaan lähetettäväksi."""
        def luku(x, lo, hi):
            try:
                v = float(str(x).replace(",", ".").strip())
            except (TypeError, ValueError):
                return None
            return v if lo <= v <= hi else None
        vm = luku(body.get("vuosimalli"), 1990, 2100)
        kayttaja = {"merkki": str(body.get("merkki") or "").strip()[:40], "malli": str(body.get("malli") or "").strip()[:80],
                    "vuosimalli": int(vm) if vm else None, "akku_kwh": luku(body.get("akku_kwh"), 5, 250),
                    "soc_naytto": luku(body.get("soc_naytto"), 0, 100),
                    "lisatiedot": str(body.get("lisatiedot") or "").strip()[:300]}
        return self._tallenna_kartoitus(kayttaja)

    def _kirjaa_yhteys(self):
        """Yhteyskokemus kehitysaineistoon, kun yhteys suljetaan ilman mittausta (myös silloin, kun auto ei vastannut
        lainkaan): mihin kyselyihin auto vastasi, kennot sekä lukulaite ja tiedonsiirron laatu. Samat tunnisteiden
        poistot kuin muissa kokemuksissa (kokemukset.kokoa)."""
        src = self.source
        if not src or src.simulated or getattr(self, "_yhteys_kirjattu", True) or self.recorder.active:
            return
        self._yhteys_kirjattu = True
        try:
            from . import kokemukset  # noqa: PLC0415
            vin = self.decoder.state.vin
            v = self.storage.find_vehicle_by_vin(vin) if vin else None
            syy = "" if (self.decoder.state.pack_v or self.decoder.state.vin) else (src.error or "Auto ei vastannut.")
            kokemukset.tallenna(self, "yhteys", "", (v or {}).get("id"), syy=syy)
        except Exception:  # noqa: BLE001
            pass

    def disconnect(self):
        with self.lock:
            self._kirjaa_yhteys()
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
        self.mallitarkistus()
        este = self.laatuesto() or self.mallitarkistus_esto() or self.varaustilaesto()
        if este:
            # Heikolla tiedonsiirrolla tai epäuskottavalla varaustilalla mittausta ei aloiteta: tulos vääristyisi.
            # Krediittejä ei veloiteta.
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
            from . import kokemukset  # noqa: PLC0415
            kokemukset.tallenna(self, "estetty", kw.get("tyyppi"), kw.get("vehicle_id"),
                                syy="Akunhallinnan kuntolukema jumissa (ei kerro todellista kuntoa).")
            raise RuntimeError("Tämän auton akunhallinta ilmoittaa akun kunnoksi 100 %, mikä ei kerro todellista "
                               "kuntoa. Tarkin kunto saadaan kapasiteettimittauksella tai täydellä akkutestillä.")
        from . import kokemukset  # noqa: PLC0415
        try:
            lupa = self.krediitit.varaa(VERSIO, platform_name(), str(kw.get("tyyppi") or ""))
        except krediittimoduuli.PalveluVirhe as e:
            kokemukset.tallenna(self, "estetty", kw.get("tyyppi"), kw.get("vehicle_id"), syy="Testilupaa ei saatu: " + str(e))
            raise RuntimeError(str(e)) from None
        try:
            tid = self.recorder.start(**kw)
        except Exception as e:
            # Mittaus ei alkanut: lupa perutaan heti, jolloin krediitti palautuu.
            kokemukset.tallenna(self, "estetty", kw.get("tyyppi"), kw.get("vehicle_id"), syy="Mittaus ei alkanut: " + str(e))
            try:
                self.krediitit.peru(lupa["tunnus"], "Mittaus ei alkanut")
            except krediittimoduuli.PalveluVirhe:
                pass
            raise
        self.krediitit.kiinnita(tid, lupa)
        # Käyttö näkyy kehityksessä heti mittauksen alussa, vaikka mittaus ei koskaan päättyisi (sovellus suljetaan,
        # puhelin katkaisee sen tai mittaus jää kesken).
        kokemukset.tallenna(self, "aloitettu", kw.get("tyyppi"), kw.get("vehicle_id"))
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
        from . import kokemukset  # noqa: PLC0415
        este = self.laatuesto()
        if este:
            kokemukset.tallenna(self, "estetty", t.get("tyyppi"), t.get("vehicle_id"), syy="Jatko estetty: " + (self.laatuesto(jatko=True) or este))
            raise ValueError(self.laatuesto(jatko=True) or este)
        if self.varaustilaesto():
            kokemukset.tallenna(self, "estetty", t.get("tyyppi"), t.get("vehicle_id"), syy="Jatko estetty: " + self.varaustilaesto())
            raise ValueError(self.varaustilaesto())
        self.recorder.resume(tid)
        kokemukset.tallenna(self, "jatkettu", t.get("tyyppi"), t.get("vehicle_id"))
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
