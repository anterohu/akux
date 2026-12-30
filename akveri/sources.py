"""Tietolähteet: OBD-lukulaite (STN-piirilliset ja ELM327-yhteensopivat) ja esittelytilan simulaattori."""
from __future__ import annotations

import re
import threading
import time
from typing import Callable

from . import sovittimet
from .decoder import KAYTETYT_TUNNISTEET

FrameCallback = Callable[[float, int, bytes], None]

# Android-sovellus korvaa sarjaportin omalla USB-toteutuksellaan (ks. android.py)
SERIAL_FACTORY = None
PORT_LISTER = None


def yhteystapa(port) -> str:
    """Lukulaitteen yhteystapa portin nimestä: ble, bluetooth tai usb (kehitysaineisto)."""
    p = str(port or "")
    if not p:
        return ""
    return "ble" if p.startswith("BLE: ") else ("bluetooth" if p.startswith("Bluetooth: ") or "Bluetooth" in p else "usb")


class UnsupportedAdapter(Exception):
    """Sovitin vastaa, mutta sitä ei voi käyttää (ei vastaa ELM327- eikä STN-komentoihin)."""


class AdapterUnavailable(Exception):
    """Sovitin ei ole käytettävissä (puuttuu tai käyttölupa odottaa). Viesti näytetään käyttäjälle sellaisenaan."""


class Source:
    name = "lähde"
    max_gap = 5.0         # suurin hyväksytty aukko virtamittauksessa (s)
    simulated = False
    scan_supported = True
    laatuseula = None     # tiedonsiirron laatuseula: None = oikealla lukulaitteella aina (laatu.py)

    def __init__(self):
        self.status = "Ei yhteyttä"
        self.error: str | None = None
        self.info: dict = {}
        self._cb: FrameCallback | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._scan_req = None
        self.scanning_until = None

    def request_scan(self, seconds: float):
        """Väylän kartoitus: kuunnellaan hetki ilman suodatusta, jotta nähdään kaikki viestit."""
        self._scan_req = seconds

    @property
    def scanning(self) -> bool:
        return bool(self._scan_req or (self.scanning_until and self.now() < self.scanning_until))

    def start(self, cb: FrameCallback):
        self._cb = cb
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name=self.name)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def now(self) -> float:
        return time.time()

    def _run(self):  # pragma: no cover - toteutetaan aliluokissa
        raise NotImplementedError


# ----------------------------------------------------------------------
BT_NAME_LOOKUP = None   # testit voivat korvata nimen haun


def bt_device_name(mac: str) -> str | None:
    """Paritetun Bluetooth-laitteen nimi Windowsin rekisteristä. None, jos nimeä ei saada."""
    if BT_NAME_LOOKUP:
        return BT_NAME_LOOKUP(mac)
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             rf"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices\{mac.lower()}")
        raw, _ = winreg.QueryValueEx(key, "Name")
        winreg.CloseKey(key)
        if isinstance(raw, bytes):
            raw = raw.split(b"\x00", 1)[0].decode("utf-8", "ignore")
        return str(raw).strip() or None
    except Exception:  # noqa: BLE001
        return None


def list_ports() -> list[dict]:
    if PORT_LISTER:
        return PORT_LISTER()
    try:
        from serial.tools import list_ports as lp
    except ImportError:
        return []
    out = []
    for p in lp.comports():
        desc = p.description or ""
        hwid = (p.hwid or "").upper()
        if "BTHENUM" in hwid:
            # Windows luo paritetulle Bluetooth-laitteelle kaksi porttia. Lähtevän portin tunnisteessa on
            # laitteen osoite, saapuvan portin tunnisteessa nollat; vain lähtevä toimii. Listalle otetaan
            # vain OBDLink-sovittimet; laitteen nimi luetaan Windowsin Bluetooth-rekisteristä.
            m = re.search(r"&([0-9A-F]{12})_", hwid)
            if not (m and m.group(1) != "0" * 12):
                continue
            name = bt_device_name(m.group(1))
            if not sovittimet.bt_sallittu(name):
                continue
            out.append({"laite": p.device, "todennakoinen": True, "nimi": name or "",
                        "kuvaus": f"Bluetooth: {name}" if name else "Bluetooth",
                        "merkinta": sovittimet.merkinta(sovittimet.nimesta(name))})
            continue
        likely = sovittimet.usb_vihje(p.vid) is not None or "OBDLink" in desc or "FTDI" in (p.manufacturer or "") \
            or "ScanTool" in (p.manufacturer or "")
        out.append({"laite": p.device, "kuvaus": desc, "todennakoinen": likely, "nimi": desc,
                    "merkinta": sovittimet.merkinta(sovittimet.nimesta(desc)) if sovittimet.nimesta(desc) else ""})
    out.sort(key=lambda x: not x["todennakoinen"])
    return out


class ObdLinkSource(Source):
    """OBD-lukulaite: OBDLink EX (varmistettu) sekä muut STN-piirilliset ja ELM327-yhteensopivat (kokeellinen).

    Sovitin tunnistetaan sen omista vastauksista (sovittimet.py). Sovitin asetetaan kuuntelemaan 11-bittistä
    CAN-väylää (500 kbit/s) ilman automaattista muotoilua. Sovitin ei lähetä autolle mitään. STN-piirissä tarvittavat
    viestit suodatetaan sovittimessa (STFPA); ELM327:ssä käytetään sen ainoaa maski-suodatinta (ATCF/ATCM).
    Tiedonsiirron laatu (rivit, rikkinäiset rivit, puskurin ylivuodot) kirjataan laatuseulaa varten (laatu.py).
    """
    name = "OBDLink"
    BAUDS = (115200, 2000000, 500000, 230400, 38400)

    def __init__(self, port: str, baud: int | None = None, laitenimi: str | None = None, varmistetut=None):
        super().__init__()
        self.port = port
        self.baud = baud
        self.laitenimi = laitenimi or port
        self.varmistetut = list(varmistetut or [])
        self.tunnistus: dict | None = None
        self.laatutilasto = {"rivit": 0, "roska": 0, "ylivuodot": 0}
        self.ser = None
        self.stn = False
        self.suodatin_ok = False      # sovitin hyväksyi läpäisysuodattimet: kuunnellaan komennolla STM
        self._suodatin = None         # STFPA (nykyinen) tai STFAP (vanha nimi)
        self._kaikki = False          # kuunnellaan kaikkea (STMA): suodatus ei toimi tai sitä kokeillaan

    # -- matalan tason apufunktiot --------------------------------------
    def _cmd(self, cmd: str, timeout: float = 1.5) -> str:
        ser = self.ser
        ser.reset_input_buffer()
        ser.write((cmd + "\r").encode("ascii"))
        buf = b""
        end = time.time() + timeout
        while time.time() < end:
            chunk = ser.read(ser.in_waiting or 1)
            if chunk:
                buf += chunk
                if b">" in buf:
                    break
        return buf.decode("ascii", "ignore").replace(">", "").strip()

    def _open(self):
        if SERIAL_FACTORY:
            factory = SERIAL_FACTORY
        else:
            import serial  # pyserial
            factory = serial.Serial
        bauds = [self.baud] if self.baud else list(self.BAUDS)
        last = None
        for b in bauds:
            try:
                self.ser = factory(self.port, b, timeout=0.2)
                self.ser.write(b"\r")
                time.sleep(0.1)
                resp = self._cmd("ATI", 1.0)
                if any(k in resp.upper() for k in ("ELM", "STN", "OBD", "ELS", "VLINK")):
                    self.baud = b
                    return
                self.ser.close()
            except AdapterUnavailable:
                raise
            except Exception as e:  # noqa: BLE001
                last = e
                try:
                    if self.ser:
                        self.ser.close()
                except Exception:  # noqa: BLE001
                    pass
        raise RuntimeError(f"Sovitin ei vastaa portissa {self.port}" + (f" ({last})" if last else ""))

    def _tunnista(self) -> dict:
        """Sovittimen tunnistus sen vastauksista. Kyselyt ovat vain lukukyselyitä sovittimelle, eivät autolle."""
        vast = {k: self._cmd(k) for k in ("ATI", "AT@1", "STI", "STDI")}
        st_suodatus = None
        if "STN" not in vast["STI"].upper() and "OBDLINK" not in (vast["STI"] + vast["STDI"]).upper():
            # STN-yhteensopiva sovitin ei välttämättä kerro piiriään: kokeillaan, hyväksyykö se STN-suodattimen.
            v = self._cmd("STFAC").upper()
            st_suodatus = "OK" in v and "?" not in v
        if not any(k in " ".join(vast.values()).upper() for k in ("ELM", "STN", "OBDLINK", "ELS", "VLINK")) \
                and not st_suodatus:
            raise UnsupportedAdapter(
                f"Sovitin ({vast['ATI'] or 'tuntematon'}) ei vastaa ELM327- eikä STN-komentoihin, joten sitä ei voi "
                "käyttää. Suosittelemme OBDLink EX -lukulaitetta.")
        self.tunnistus = sovittimet.tunnista(vast, self.laitenimi, st_suodatus, self.varmistetut)
        self.stn = self.tunnistus["perhe"] == "stn"
        return self.tunnistus

    def _info(self, **lisa) -> dict:
        t = self.tunnistus or {}
        # Yhteystapa kehitysaineistoon: millä yhteydellä mittaukset onnistuvat milläkin autolla
        tapa = yhteystapa(self.port)
        return {"sovitin": t.get("naytto") or "", "malli": t.get("avain"), "tuki": t.get("tuki"),
                "perhe": t.get("perhe"), "piiri": t.get("piiri"), "varoitukset": t.get("varoitukset") or [],
                "portti": self.port, "nopeus": self.baud, "yhteystapa": tapa, **lisa}

    def _init_adapter(self):
        self._cmd("ATZ", 3.0)
        for c in ("ATE0", "ATL0", "ATS0", "ATH1", "ATD0", "ATSP6", "ATCAF0", "ATAL"):
            self._cmd(c)
        self._tunnista()
        self._kaikki = False
        self._apply_filters(True)
        self.info = self._info(suodatus=self.suodatin_ok)

    def _apply_filters(self, on: bool) -> bool:
        """Läpäisysuodattimet AKVERIn käyttämille tunnisteille. Suodatus tehdään sovittimessa (STM), jolloin
        sarjayhteydellä kulkevat vain tarvittavat viestit eikä niitä katoa väylän kuormasta. Komennon nimi on
        uusissa ohjelmistoissa STFPA ja vanhoissa STFAP; vastaus tarkistetaan. Jos sovitin ei hyväksy suodattimia,
        kuunnellaan kaikkea (STMA), kuten ennenkin."""
        self.suodatin_ok = False
        if not self.stn:
            return self._elm_suodatin(on)
        self._cmd("STFAC")
        if not on:
            return False

        def hylatty(vastaus: str) -> bool:
            v = vastaus.upper()
            return "?" in v or "ERROR" in v or "MEMORY" in v
        for komento in ([self._suodatin] if self._suodatin else ["STFPA", "STFAP"]):
            if hylatty(self._cmd(f"{komento} {KAYTETYT_TUNNISTEET[0]:03X},7FF")):
                continue
            if any(hylatty(self._cmd(f"{komento} {cid:03X},7FF")) for cid in KAYTETYT_TUNNISTEET[1:]):
                break
            self._suodatin = komento
            self.suodatin_ok = True
            return True
        self._cmd("STFAC")
        return False

    def _elm_suodatin(self, on: bool) -> bool:
        """ELM327:ssä on yksi maski-suodatin: se päästää läpi tunnisteet, joiden maskin bitit vastaavat suodatinta.
        Maski lasketaan AKVERIn käyttämistä tunnisteista (bitit, jotka ovat kaikissa samat). Jos sovitin ei hyväksy
        komentoja, kuunnellaan kaikkea."""
        if not on:
            self._cmd("ATCM000")
            self._cmd("ATCF000")
            return False
        ids = KAYTETYT_TUNNISTEET
        maski = 0x7FF
        for cid in ids[1:]:
            maski &= ~(cid ^ ids[0]) & 0x7FF
        if not maski:
            return False
        if any("?" in self._cmd(c) for c in (f"ATCM{maski:03X}", f"ATCF{ids[0] & maski:03X}")):
            self._cmd("ATCM000")
            self._cmd("ATCF000")
            return False
        self.suodatin_ok = True
        return True

    def _stop_monitor(self):
        self.ser.write(b"\r")
        time.sleep(0.3)
        self.ser.reset_input_buffer()

    def _monitor_komento(self) -> str:
        if not self.stn:
            return "ATMA"
        return "STM" if self.suodatin_ok and not self._kaikki else "STMA"

    def _start_monitor(self):
        self.ser.reset_input_buffer()
        self.ser.write((self._monitor_komento() + "\r").encode("ascii"))

    def _parse(self, line: str):
        line = line.strip().replace(" ", "")
        if len(line) < 5 or len(line) > 3 + 16 or len(line) % 2 == 0:
            return None
        try:
            cid = int(line[:3], 16)
            data = bytes.fromhex(line[3:])
        except ValueError:
            return None
        return cid, data

    def _run(self):
        while not self._stop.is_set():
            try:
                self.status = "Yhdistetään sovittimeen"
                self._open()
                self._init_adapter()
                self.status = "Kuunnellaan väylää"
                self.error = None
                self._start_monitor()
                buf = b""
                last_frame = time.time()
                yhdistetty = time.time()
                akku_nahty = False
                koe_paattyy = None        # STMA-koe: tuleeko suodatetun hiljaisuuden aikana viestejä ilman suodatusta
                while not self._stop.is_set():
                    if self._scan_req:
                        secs, self._scan_req = self._scan_req, None
                        self._stop_monitor()
                        self._apply_filters(False)
                        self.scanning_until = time.time() + secs
                        self._start_monitor()
                    elif self.scanning_until and time.time() > self.scanning_until:
                        self.scanning_until = None
                        self._stop_monitor()
                        self._apply_filters(True)
                        self._start_monitor()
                    chunk = self.ser.read(self.ser.in_waiting or 1)
                    now = time.time()
                    if chunk:
                        buf += chunk
                        *lines, buf = buf.split(b"\r")
                        for raw in lines:
                            txt = raw.decode("ascii", "ignore").strip().lstrip(">")
                            if not txt:
                                continue
                            lt = self.laatutilasto
                            lt["rivit"] += 1
                            if "BUFFER FULL" in txt or "STOPPED" in txt:
                                if "BUFFER FULL" in txt and not self.scanning_until:
                                    lt["ylivuodot"] += 1      # sovitin ei pysynyt perässä: viestejä katosi
                                self._start_monitor()
                                continue
                            if "NO DATA" in txt or "CAN ERROR" in txt or "?" == txt:
                                self.status = "Väylä hiljaa – onko auto hereillä?"
                                self._start_monitor()
                                continue
                            fr = self._parse(txt)
                            if fr is None and not _tilarivi(txt):
                                lt["roska"] += 1              # rikkinäinen tai sotkeutunut rivi
                            if fr and koe_paattyy and fr[0] in KAYTETYT_TUNNISTEET:
                                # Ilman suodatusta tarvittavat viestit tulevat, suodatettuna eivät: sovitin ei
                                # suodata oikein. Jatketaan kaiken kuuntelulla (STMA) tämän yhteyden ajan.
                                koe_paattyy = None
                                self.suodatin_ok = False
                                self.info["suodatus"] = False
                            if fr and self._cb:
                                last_frame = now
                                if not akku_nahty:
                                    from .decoder import KAIKKI_PAKOLLISET
                                    akku_nahty = fr[0] in KAIKKI_PAKOLLISET
                                # Viestejä tulee, mutta ei akun tietoja: sovitin on liitännässä, joka ei välitä niitä.
                                self.status = ("Kuunnellaan väylää" if akku_nahty or now - yhdistetty < 15 else
                                               "Väylällä ei akun tietoja – tarkista sovittimen liitäntä")
                                self._cb(now, fr[0], fr[1])
                    if koe_paattyy and now > koe_paattyy:
                        # Väylä on hiljaa myös ilman suodatusta: auto nukkuu. Palataan suodatettuun kuunteluun.
                        koe_paattyy = None
                        self._kaikki = False
                        self._stop_monitor()
                        self._start_monitor()
                        last_frame = now
                    elif now - last_frame > 5:
                        self.status = "Väylä hiljaa – onko auto hereillä?"
                        last_frame = now
                        if self._monitor_komento() == "STM" and not self.scanning_until:
                            koe_paattyy = now + 3
                            self._kaikki = True
                            self._stop_monitor()
                        self._start_monitor()
            except UnsupportedAdapter as e:
                self.error = str(e)
                self.status = "Sovitinta ei tueta"
                try:
                    self.ser.close()
                except Exception:  # noqa: BLE001
                    pass
                self._stop.wait(3600)
                continue
            except AdapterUnavailable as e:
                self.error = str(e)
                self.status = "Odotetaan sovitinta"
                self._stop.wait(2)
                continue
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                self.status = "Yhteys katkesi, yritetään uudelleen"
                try:
                    if self.ser:
                        self.ser.close()
                except Exception:  # noqa: BLE001
                    pass
                self._stop.wait(3)
        try:
            if self.ser:
                self.ser.write(b"\r")
                self.ser.close()
        except Exception:  # noqa: BLE001
            pass
        self.status = "Ei yhteyttä"


_TILARIVIT = ("OK", "SEARCHING", "ELM327", "ELS27", "STN", "OBDLINK", "VLINK", "BUS INIT", "ACT ALERT", "LV RESET",
              "LP ALERT", "BUS BUSY", "FB ERROR", "DATA ERROR", "UNABLE", "NO DATA", "CAN ERROR", "BUFFER FULL",
              "STOPPED", "ERROR", "?")


def _tilarivi(txt: str) -> bool:
    """Sovittimen tila- tai käynnistysrivi (ei auton viesti eikä rikkinäinen rivi)."""
    t = txt.upper().strip()
    return any(t.startswith(k) for k in _TILARIVIT)


# ----------------------------------------------------------------------
_ISOTP_LINE = re.compile(r"^([0-9A-F]):")


def parse_isotp(text: str) -> bytes | None:
    """ELM/STN-sovittimen vastaus (otsikot pois, automaattinen muotoilu päällä) tavuiksi.

    Monikehyksinen vastaus tulee muodossa "03E" + "0:..." + "1:...", yksikehyksinen yhtenä rivinä.
    """
    total = None
    parts = []
    for raw in text.replace("\n", "\r").split("\r"):
        line = raw.strip().replace(" ", "").upper()
        if not line or line.startswith("SEARCHING") or line == "OK":
            continue
        if any(x in line for x in ("NODATA", "ERROR", "STOPPED", "UNABLE", "?")):
            return None
        m = _ISOTP_LINE.match(line)
        if m:
            parts.append(line[2:])
        elif len(line) == 3 and total is None and not parts and re.fullmatch(r"[0-9A-F]{3}", line):
            total = int(line, 16)
        elif re.fullmatch(r"[0-9A-F]+", line):
            parts.append(line)
    hexs = "".join(parts)
    if not hexs or len(hexs) % 2:
        return None
    data = bytes.fromhex(hexs)
    return data[:total] if total else data


class PolledSource(ObdLinkSource):
    """Kyselyihin perustuva lukutapa (Hyundai, Kia): sovitin kysyy tiedot akunhallinnalta vuorotellen.

    Vastaukset välitetään tulkitsijalle virtuaalitunnisteella. Kyselyt ovat lukukyselyitä (palvelut 21, 22 ja
    OBD-standardin 01 ja 09), jotka eivät muuta auton asetuksia.
    """
    name = "OBDLink"
    scan_supported = False

    def __init__(self, port: str, baud: int | None = None, *, loop: list, rare: list, rare_every: float = 60.0,
                 rx: dict | None = None, protocol: str = "6", fc: dict | None = None,
                 vaihtoehto: list | None = None, laitenimi: str | None = None, varmistetut=None):
        super().__init__(port, baud, laitenimi=laitenimi, varmistetut=varmistetut)
        self.loop, self.rare, self.rare_every = loop, rare, rare_every
        # Toinen kyselytapa: jos akunhallinta ei vastaa, vuorotellaan tapoja, kunnes jompikumpi vastaa.
        self.vaihtoehto = vaihtoehto or None
        self.loop_lukittu = False
        self.vaihto_s = 15.0                # kauanko odotetaan akunhallinnan vastausta ennen kyselytavan vaihtoa
        self.rx = rx or {}                  # kyselyosoite -> vastausosoite (oletus: osoite + 8, None: mikä tahansa)
        self.protocol = protocol            # 6 = 11-bittiset tunnisteet, 7 = 29-bittiset (MEB)
        self.fc = fc or {}                  # yleiskysely, jonka vastauksen vuonohjaus menee tietylle laitteelle (MG4)
        self.max_gap = 8.0
        self._hdr = None
        self.kyselytilasto = {}             # virtuaalitunniste -> [vastauksia, ei vastausta, pituus, kieltokoodi]
        self.hiljainen_s = 180.0            # näin kauan ilman vastausta: auto on sammutettu tai lepotilassa
        self.hiljainen_vali_s = 60.0        # silloin kysytään yksi tieto tämän välein (12 V:n akun säästö)
        self.viimeisin_kielto = None

    def _init_adapter(self):
        self._cmd("ATZ", 3.0)
        for c in ("ATE0", "ATL0", "ATS0", "ATH0", "ATD0", f"ATSP{self.protocol}", "ATCAF1", "ATAL", "ATST32"):
            self._cmd(c)
        self._tunnista()
        # Kyselyissä tarvittavat komennot (ELM327 1.4 ja uudemmat). Kopio voi jättää osan toteuttamatta: puuttuvat
        # kirjataan, ja laatuseula estää mittauksen, jos kyselyt eivät siksi onnistu.
        # STN-piirin polku pysyy ennallaan; vain ELM327-yhteensopivilta kysytään komentojen tuki.
        puuttuvat = []
        if not self.stn:
            for c in ("ATCRA7E8", "ATFCSH7E0", "ATFCSD300000", "ATFCSM1", "ATAR"):
                if "?" in self._cmd(c):
                    puuttuvat.append(c[:5] if c.startswith("ATFC") else c[:4] if c.startswith("ATAR") else c[:5])
            self._cmd("ATFCSM0")
            self._cmd("ATAR")
        self.info = self._info(lukutapa="kyselyt", puuttuvat_komennot=puuttuvat)
        self._hdr = None
        self._sp = str(self.protocol)

    def request(self, header: str, cmd: str) -> bytes | None:
        if header != self._hdr:
            # 29-bittisellä väylällä (MEB) yksittäinen ohjainlaite voi käyttää 11-bittistä tunnistetta (yhdyskäytävä
            # 710). Sovitin vaihdetaan sen ajaksi 11-bittiseen tilaan, muuten kysely ei mene perille.
            if str(self.protocol) == "7":
                sp = "6" if len(header) == 3 else "7"
                if sp != getattr(self, "_sp", "7"):
                    self._cmd(f"ATSP{sp}")
                    self._sp = sp
            self._cmd(f"ATSH{header}")
            if (header == "7DF" and header not in self.rx) or (header in self.rx and self.rx[header] is None):
                self._cmd("ATAR")           # yleiskysely: vastaus mistä tahansa ohjainlaitteesta
                self._cmd("ATFCSM0")        # sovittimen oma vuonohjaus
            else:
                rx = self.rx.get(header) or f"{int(header, 16) + 8:03X}"
                self._cmd(f"ATCRA{rx}")
                # Monikehyksisen vastauksen vuonohjaus lähetetään samalle ohjainlaitteelle (Nissan: 79B -> 7BB)
                self._cmd(f"ATFCSH{self.fc.get(header, header)}")
                self._cmd("ATFCSD300000")
                self._cmd("ATFCSM1")
            self._hdr = header
        vastaus = self._cmd(cmd, 2.0)
        data = parse_isotp(vastaus)
        self.viimeisin_kielto = None
        lt = self.laatutilasto
        lt["rivit"] += 1
        iso = vastaus.upper()
        if "BUFFER FULL" in iso:
            lt["ylivuodot"] += 1
        elif not data and iso.strip() and not any(k in iso.replace(" ", "") for k in (
                "NODATA", "CANERROR", "STOPPED", "UNABLE", "SEARCHING", "BUSBUSY", "BUSINIT", "FBERROR", "DATAERROR",
                "?", "7F")) and re.search(r"[^0-9A-F:\s.]", iso.replace("SEARCHING...", "")):
            lt["roska"] += 1                      # vastaus tuli, mutta se on sotkeutunut
        if not data:
            return None
        sid = int(cmd[:2], 16)
        if data[0] == 0x7F and len(data) >= 3:
            self.viimeisin_kielto = data[2]   # ohjainlaitteen kieltävä vastaus (esim. 0x31 = tietoa ei ole)
            return None
        if data[0] != sid + 0x40:
            return None
        echo = 2 if sid in (0x01, 0x21, 0x09) else 3
        if bytes.fromhex(cmd[2:]) != data[1:1 + len(cmd[2:]) // 2]:
            return None
        return data[echo:]

    def _run(self):
        while not self._stop.is_set():
            try:
                self.status = "Yhdistetään sovittimeen"
                self._open()
                self._init_adapter()
                self.error = None
                last_ok = time.time()
                last_bms = time.time()
                next_rare = 0.0
                while not self._stop.is_set():
                    jobs = list(self.loop)
                    # Auto ei ole vastannut hetkeen (sammutettu tai lepotilassa): kysytään vain yksi tieto kerran
                    # minuutissa. Jatkuvat kyselyt voisivat pitää auton ohjainlaitteet hereillä ja kuluttaa 12 V:n
                    # akkua pitkän lepojakson aikana. Täysi kyselykierros jatkuu heti, kun auto vastaa.
                    hiljainen = time.time() - last_ok > self.hiljainen_s
                    if hiljainen:
                        jobs = jobs[:1]
                    elif time.time() >= next_rare:
                        jobs = list(self.rare) + jobs
                        next_rare = time.time() + self.rare_every
                    for header, cmd, cid in jobs:
                        if self._stop.is_set():
                            break
                        data = self.request(header, cmd)
                        now = time.time()
                        ks = self.kyselytilasto.setdefault(cid, [0, 0, 0, None])
                        if data is None:
                            ks[1] += 1
                            if self.viimeisin_kielto is not None:
                                ks[3] = self.viimeisin_kielto
                        else:
                            ks[0] += 1
                            ks[2] = len(data)
                        if data is not None and self._cb:
                            last_ok = now
                            if (header, cmd, cid) in self.loop:
                                last_bms = now
                                self.loop_lukittu = True
                                self.status = "Luetaan akunhallintaa"
                            self._cb(now, cid, data)
                    if self.vaihtoehto and not self.loop_lukittu and time.time() - last_bms > self.vaihto_s:
                        # Akunhallinta ei vastannut tällä kyselytavalla: kokeillaan toista.
                        self.loop, self.vaihtoehto = self.vaihtoehto, self.loop
                        last_bms = time.time()
                    if hiljainen and time.time() - last_ok > self.hiljainen_s:
                        self.status = "Auto ei vastaa – onko auto käynnissä (READY) tai latauksessa?"
                        self._stop.wait(self.hiljainen_vali_s)
                    elif time.time() - last_ok > 5:
                        self.status = "Auto ei vastaa – onko auto käynnissä (READY) tai latauksessa?"
                        self._stop.wait(2)
                    elif time.time() - last_bms > 20:
                        # Muut ohjainlaitteet vastaavat, akunhallinta ei: auto ei ole käynnissä tai malli on väärä.
                        self.status = "Akunhallinta ei vastaa – käynnistä auto (READY) ja tarkista malli"
            except UnsupportedAdapter as e:
                self.error = str(e)
                self.status = "Sovitinta ei tueta"
                try:
                    self.ser.close()
                except Exception:  # noqa: BLE001
                    pass
                self._stop.wait(3600)
            except AdapterUnavailable as e:
                self.error = str(e)
                self.status = "Odotetaan sovitinta"
                self._stop.wait(2)
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                self.status = "Yhteys katkesi, yritetään uudelleen"
                try:
                    if self.ser:
                        self.ser.close()
                except Exception:  # noqa: BLE001
                    pass
                self._stop.wait(3)
        try:
            if self.ser:
                self.ser.close()
        except Exception:  # noqa: BLE001
            pass
        self.status = "Ei yhteyttä"
