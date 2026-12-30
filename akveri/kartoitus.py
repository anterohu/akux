"""Auton kartoitus kehitystä varten (autot, joita ei vielä tueta).

Kartoitus kysyy autolta VAIN lukukyselyjä: palvelu 22 (tiedon luku tunnisteella), OBD-palvelu 01 (nykyiset arvot) ja
09 02 (valmistenumero). Jokainen lähetettävä komento tarkistetaan sallittujen listaa vasten ennen lähettämistä
(_turvallinen). Kirjoittavia, nollaavia, istuntoa vaihtavia tai ohjelmia käynnistäviä palveluja (esimerkiksi 10, 11,
14, 27, 28, 2E, 2F, 31, 34–37, 3E, 85) ei lähetetä koskaan, eikä niitä voi lisätä listaan muuttamatta tätä moduulia.

Kulku:
  1. Ohjainlaitteiden haku: tunnetut ja tavalliset osoitteet (11- ja 29-bittiset) kysytään lukukyselyllä 22 F190.
     Vastaus tai kieltävä vastaus (ohjainlaite on olemassa) kirjataan.
  2. Tunnisteiden kartoitus: enintään kaksi akunhallinnan todennäköisintä osoitetta, rajatuilta tunnistealueilta, joilla
     sähköautojen akkutiedot tavallisesti ovat. Kokonaiskesto on rajattu (oletus 6 minuuttia).
  3. OBD-palvelun 01 tuetut arvot ja akkuun liittyvät standardiarvot yleiskyselyllä.

Tulos tallennetaan kehitysaineistoon (kokemukset, tila "kartoitus") ilman tunnisteita: valmistenumerosta vain 8
ensimmäistä merkkiä, tunnistetiedot (F18x/F19x) eivät tallennu, ja näytteistä poistetaan valmistenumeron näköiset
merkkijonot. Käyttäjä voi lisätä auton tiedot (merkki, malli, vuosimalli, akun koko, näytön varaustila).
"""
from __future__ import annotations

import re
import threading
import time

_K = 0xCA000000                         # virtuaalitunnisteiden alue
KESTO_S = 360.0
MAX_OHJAINLAITTEET = 2
NAYTE_MAX = 512

# Ainoat sallitut komennot: 22 + kaksitavuinen tunniste, 01 + yksitavuinen tunniste, 09 02.
_SALLITTU = re.compile(r"^(22[0-9A-F]{4}|01[0-9A-F]{2}|0902)$")
# Tunnistetiedot, joita ei tallenneta (valmistenumero, sarjanumerot, ohjelmistotunnukset)
_TUNNISTEET = re.compile(r"^22F1[89][0-9A-F]$")
_VIN = re.compile(rb"[A-HJ-NPR-Z0-9]{17}")

# 11-bittiset osoitteet ja niiden vastausosoitteet (vastaus = osoite + 8, ellei toisin tiedetä)
OSOITTEET_11 = {**{f"{a:03X}": f"{a + 8:03X}" for a in range(0x7E0, 0x7E8)},
                "6B4": "694", "79B": "7BB", "781": "789", "7A1": "7A9", "710": "77A", "7C0": "7C8", "7C4": "7CC",
                "740": "748", "744": "74C", "74F": "757"}
# 29-bittiset fyysiset osoitteet (18DA<kohde>F1 -> 18DAF1<kohde>)
KOHTEET_29 = list(range(0x00, 0x20)) + list(range(0x40, 0x50)) + list(range(0x60, 0x70)) + [0xDB, 0xE0, 0xE1]
# Akunhallinnan tavallisimmat osoitteet: näistä vastanneet kartoitetaan ensin
BMS_ENSIN = ["7E4", "7E7", "7E5", "6B4", "79B", "18DADBF1", "18DA40F1", "18DA44F1", "7E2", "7E3", "7E1"]
# Tunnistealueet, joilla sähköautojen akkutiedot tavallisesti ovat (avoimet aineistot), tärkeimmät ensin
DID_ALUEET = [(0x0100, 0x010F), (0x0000, 0x003F), (0x1FF0, 0x200F), (0x9000, 0x90FF), (0xD800, 0xD8FF),
              (0xB000, 0xB0FF), (0x1E30, 0x1E4F), (0x0110, 0x01FF), (0x0200, 0x02FF), (0xDD00, 0xDD1F)]
OBD01 = ["0100", "0120", "0140", "0160", "0180", "01A0", "015B", "01A6", "0142", "0146"]


def _turvallinen(cmd: str) -> bool:
    return bool(_SALLITTU.match(cmd))


def _rx(hdr: str) -> str | None:
    if len(hdr) == 8 and hdr.startswith("18DA") and hdr.endswith("F1"):
        return "18DAF1" + hdr[4:6]
    return OSOITTEET_11.get(hdr)


class Kartoitus:
    """Kartoitus taustasäikeessä. tila(): käynnissä / valmis / virhe, edistyminen 0–100 %."""

    def __init__(self, port: str, baud: int | None = None, laitenimi: str | None = None, kesto_s: float = KESTO_S,
                 lahde=None):
        self.port, self.baud, self.laitenimi, self.kesto_s = port, baud, laitenimi, kesto_s
        self._lahde = lahde                 # testit: valmis lähde (simuloitu auto)
        self.kyselyt: dict = {}             # virtuaalitunniste -> (osoite, komento)
        self.naytteet: dict = {}
        self.vin = None
        self.ohjainlaitteet: list = []
        self.vaihe = "aloitus"
        self.edistyminen = 0
        self.virhe = None
        self.valmis = False
        self.info: dict = {}
        self.tilasto: dict = {}
        self._stop = threading.Event()
        self._thread = None

    # ------------------------------------------------------------------
    def _lista(self, pyynnot):
        out = []
        for hdr, cmd in pyynnot:
            if not _turvallinen(cmd):
                raise ValueError(f"Kartoitus ei lähetä komentoa {cmd}.")
            cid = _K + len(self.kyselyt)
            self.kyselyt[cid] = (hdr, cmd)
            out.append((hdr, cmd, cid))
        return out

    def _cb(self, t, cid, data):
        if cid not in self.kyselyt:
            return
        hdr, cmd = self.kyselyt[cid]
        data = bytes(data)
        if cmd == "0902" or cmd == "22F190":
            m = _VIN.search(data)
            if m and not self.vin:
                self.vin = m.group(0).decode()
        if _TUNNISTEET.match(cmd) or cmd == "0902":
            return
        if cid not in self.naytteet:
            self.naytteet[cid] = _VIN.sub(b"\x00" * 17, data[:NAYTE_MAX]).hex().upper()

    def _odota(self, src, lista, loppu):
        """Kysyy listan kerran läpi (tai kunnes aika loppuu)."""
        src.loop = lista
        alku = time.time()
        while not self._stop.is_set() and time.time() < loppu:
            t = src.kyselytilasto
            kysytty = sum(1 for _, _, c in lista if sum((t.get(c) or [0, 0])[:2]) >= 1)
            self.edistyminen = min(99, int(100 * (time.time() - self._alku) / self.kesto_s))
            if kysytty >= len(lista):
                return True
            if src.error and not src.running:
                raise RuntimeError(src.error)
            if time.time() - alku > 5 and not src.running:
                raise RuntimeError("Yhteys lukulaitteeseen katkesi.")
            time.sleep(0.2)
        return False

    def _aja(self):
        from .sources import PolledSource  # noqa: PLC0415
        self._alku = time.time()
        loppu = self._alku + self.kesto_s
        haku = [(h, "22F190") for h in OSOITTEET_11] + [(f"18DA{k:02X}F1", "22F190") for k in KOHTEET_29] \
            + [("7DF", "0902"), ("18DB33F1", "0902")]
        lista = self._lista(haku)
        rx = {h: _rx(h) for h, _, _ in lista}
        rx.update({"7DF": None, "18DB33F1": None})
        src = self._lahde or PolledSource(self.port, self.baud, loop=lista, rare=[], rx=rx, protocol="7",
                                          laitenimi=self.laitenimi)
        src.hiljainen_s = 1e9
        try:
            self.vaihe = "ohjainlaitteet"
            src.start(self._cb)
            self._odota(src, lista, loppu)
            t = src.kyselytilasto
            vastanneet = []
            for hdr, cmd, cid in lista:
                k = t.get(cid) or [0, 0, 0, None]
                if cmd == "22F190" and (k[0] or (len(k) > 3 and k[3] is not None)):
                    vastanneet.append(hdr)
            jarj = sorted(vastanneet, key=lambda h: (BMS_ENSIN.index(h) if h in BMS_ENSIN else 99, h))
            self.ohjainlaitteet = jarj
            # OBD-palvelun 01 standardiarvot
            self.vaihe = "obd"
            obd = self._lista([("7DF", c) for c in OBD01])
            src.rx = {**src.rx, "7DF": None}
            self._odota(src, obd, loppu)
            # Tunnisteiden kartoitus enintään kahdelta todennäköisimmältä ohjainlaitteelta
            self.vaihe = "tunnisteet"
            for hdr in jarj[:MAX_OHJAINLAITTEET]:
                dids = [(hdr, f"22{d:04X}") for a, b in DID_ALUEET for d in range(a, b + 1)]
                osa = self._lista(dids)
                src.rx = {**src.rx, hdr: _rx(hdr)}
                for i in range(0, len(osa), 64):
                    if self._stop.is_set() or time.time() >= loppu:
                        break
                    self._odota(src, osa[i:i + 64], loppu)
            self.edistyminen = 100
            self.vaihe = "valmis"
        except Exception as e:  # noqa: BLE001
            self.virhe = str(e) or "Kartoitus keskeytyi."
            self.vaihe = "virhe"
        finally:
            self.tilasto = {c: list(v) for c, v in dict(src.kyselytilasto).items()}
            self.info = dict(src.info or {})
            src.stop()
            time.sleep(1.0)
            self.valmis = True

    def aloita(self):
        self._thread = threading.Thread(target=self._aja, name="akveri-kartoitus", daemon=True)
        self._thread.start()

    def lopeta(self):
        self._stop.set()

    def tila(self) -> dict:
        return {"vaihe": self.vaihe, "edistyminen": self.edistyminen, "valmis": self.valmis, "virhe": self.virhe,
                "ohjainlaitteita": len(self.ohjainlaitteet),
                "vastauksia": sum(1 for v in self.tilasto.values() if v and v[0]) if self.valmis else len(self.naytteet)}

    def kokemus(self, kayttaja: dict | None = None) -> dict:
        """Kehitysaineistoon lähetettävä tulos (ks. kokemukset)."""
        from . import VERSIO, kokemukset, vin as vinmod  # noqa: PLC0415
        kyselyt = {}
        for cid, (hdr, cmd) in self.kyselyt.items():
            k = self.tilasto.get(cid) or [0, 0, 0, None]
            kielto = k[3] if len(k) > 3 else None
            # Vain vastanneet ja kieltävästi vastanneet (muu kuin "tietoa ei ole") lähetetään
            if not k[0] and kielto in (None, 0x31):
                continue
            nimi = f"{hdr} {cmd}"[:40]
            kyselyt[nimi] = {"vastauksia": k[0], "ei_vastausta": k[1], "kielto": kielto, "pituus": k[2]}
            if cid in self.naytteet:
                kyselyt[nimi]["nayte"] = self.naytteet[cid]
        vin = (self.vin or "").upper()
        info = vinmod.decode(vin) if len(vin) == 17 else {}
        k = kayttaja or {}
        return {"versio": VERSIO, "tila": "kartoitus", "mittaustyyppi": "kartoitus", "alusta": "",
                "malli_id": "", "merkki": str(k.get("merkki") or info.get("merkki") or "")[:40],
                "malli": str(k.get("malli") or "")[:80],
                "vuosimalli": k.get("vuosimalli") if isinstance(k.get("vuosimalli"), int) else info.get("vuosimalli"),
                "vin_alku": vin[:8] if len(vin) == 17 else None, "auto": kokemukset.auto_tunniste(vin),
                "sovitin": str(self.info.get("sovitin") or "")[:60],
                "sovitin_malli": str(self.info.get("malli") or "")[:20],
                "yhteystapa": str(self.info.get("yhteystapa") or "")[:12],
                "syy": self.virhe or "", "kunto_saatu": False, "mittarilukema_autosta": False,
                "vin_autosta": bool(self.vin), "kennoryhmat_autosta": 0, "kennoryhmat_mallissa": None,
                "kyselyt": kyselyt, "ohjainlaitteet": self.ohjainlaitteet[:40],
                "kayttajan_tiedot": {"akku_kwh": k.get("akku_kwh"), "soc_naytto": k.get("soc_naytto"),
                                     "lisatiedot": str(k.get("lisatiedot") or "")[:300]}}
