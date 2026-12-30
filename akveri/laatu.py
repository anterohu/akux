"""Tiedonsiirron laatuseula: heikolla datalla mittausta ei aloiteta, eikä heikko data pääse vääristämään tulosta.

Vahti seuraa autosta tulevia viestejä ja sovittimen virheitä liukuvassa ikkunassa:
- akun virta- ja jänniteviestien taajuus ja suurin aukko (virta lasketaan yhteen näistä, joten aukot vääristäisivät
  energian),
- muiden pakollisten tietojen saanti,
- sovittimen puskurin ylivuodot (sovitin ei pysy väylän tahdissa ja hukkaa viestejä),
- rikkinäiset rivit (sarjayhteys tai halpa kopio sotkee viestejä),
- kyselyihin vastaavilla merkeillä kyselyiden onnistumisosuus.

Arvio:
- ok: tiedot tulevat luotettavasti
- odottaa: yhteys on vasta muodostunut, arvio ei ole vielä mahdollinen
- ei_dataa: autosta ei tule tietoja (auto nukkuu tai sovitin irti). Tätä hoitaa yhteyskatkojen käsittely.
- heikko: tietoja tulee, mutta ei riittävästi. sovitin=True, kun syy on sovittimessa (ylivuodot, rikkinäiset rivit,
  harvat tai katkeilevat viestit, epäonnistuvat kyselyt).

Mittausta ei aloiteta, ellei arvio ole ok. Mittauksen aikana sovittimesta johtuva heikkous, joka jatkuu
KATKAISU_S sekuntia, keskeyttää mittauksen: tulosta ei tehdä, eikä krediittejä veloiteta.
"""
from __future__ import annotations

import threading
from collections import deque

IKKUNA_S = 20.0          # arvioinnin ikkuna (s)
ARVIO_ALKAA_S = 8.0      # näin kauan tietoja on saatava ennen ensimmäistä arviota
HILJAA_S = 5.0           # näin pitkä hiljaisuus on katko (ei laatuongelma)
KATKAISU_S = 45.0        # näin pitkään jatkuva sovittimen heikkous keskeyttää mittauksen
KATKO_KIRJAUS_S = 4.0    # näin pitkä viestin aukko kirjataan
KATKO_IKKUNA_S = 60.0    # toistuvien aukkojen seurantajakso
KATKO_RAJA = 3           # näin monta virtaviestien aukkoa minuutissa on katkeileva yhteys
YLIVUOTO_RAJA = 2        # ylivuotoja ikkunassa
ROSKA_RAJA = 0.05        # rikkinäisten rivien osuus
KYSELY_OK_RAJA = 0.6     # kyselyiden onnistumisosuus

# Alustan vaatimukset: hv = virran ja jännitteen viestit, min_hz ja max_vali niille; muut pakolliset viestit on
# saatava ikkunan aikana. Tesla lähettää akun virran kymmeniä kertoja sekunnissa; kyselyihin vastaavat merkit
# kierroksen kerrallaan (noin kerran sekunnissa).
VAATIMUKSET = {
    # Rajat on tarkistettu oikeilla OBDLink EX -mittauksilla: Teslan virtaviesti tuli niissä 3–5 kertaa sekunnissa ja
    # yksittäinen aukko oli enintään noin 7 s. Lähettävällä väylällä (Tesla) harvat viestit kertovat sovittimesta,
    # kyselyihin vastaavilla merkeillä myös autosta (akunhallinta vastaa hitaasti tai auto on menossa lepoon).
    "m3": {"hv": (0x132,), "min_hz": 1.0, "max_vali": 5.0, "lahettaa": True},
    "sx": {"hv": (0x102,), "min_hz": 1.0, "max_vali": 5.0, "lahettaa": True},
    "hkmc": {"hv": (0x220101,), "min_hz": 0.15, "max_vali": 8.0, "lahettaa": False},
    "leaf": {"hv": (0x7B2101,), "min_hz": 0.15, "max_vali": 8.0, "lahettaa": False},
    "meb": {"hv": (0x7B1E3B, 0x7B1E3D), "min_hz": 0.15, "max_vali": 8.0, "lahettaa": False},
    "mg": {"hv": (0x4DB042, 0x4DB043), "min_hz": 0.15, "max_vali": 8.0, "lahettaa": False},
    "ariya": {"hv": (0xA19006, 0xA19284), "min_hz": 0.15, "max_vali": 8.0, "lahettaa": False},
    "ecmp": {"hv": (0xECD815, 0xECD816), "min_hz": 0.15, "max_vali": 8.0, "lahettaa": False},
    "byd": {"hv": (0xBD0008, 0xBD0009), "min_hz": 0.15, "max_vali": 8.0, "lahettaa": False},
}

SYY_YLIVUOTO = "Sovitin ei pysy auton tiedonsiirron tahdissa: sen puskuri täyttyy, ja viestejä katoaa."
SYY_ROSKA = "Sovittimelta tulee rikkinäisiä viestejä."
SYY_HARVA = "Akun virtatiedot tulevat liian harvoin ({} kertaa sekunnissa, tarvitaan vähintään {})."
SYY_AUKKO = "Akun virtatiedoissa on {} sekunnin aukkoja (sallittu enintään {} s)."
SYY_KATKEILEE = "Yhteys autoon katkeilee: akun virtatiedoissa oli {} aukkoa minuutin aikana."
SYY_KYSELY = "Akunhallinta vastaa vain osaan kyselyistä ({} %)."
SYY_PUUTTUU = "Kaikkia mittauksessa tarvittavia tietoja ei saada."
SYY_EI_AKKUA = "Autosta tulee viestejä, mutta ei akun virtatietoja."


def _fmt(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


class Laatuvahti:
    def __init__(self):
        self.reset()

    def reset(self):
        self._lukko = threading.Lock()
        self._t: dict[int, deque] = {}
        self._katkot: dict[int, deque] = {}
        self.alku = None
        self.viim = None
        self._snap = deque()           # (t, rivit, roska, ylivuodot, kyselyt) sovittimen laskureista
        self.heikko_alkoi = None
        self.viimeisin = {"tila": "odottaa", "syy": None, "sovitin": False, "mittarit": {}}

    def syota(self, t: float, cid: int):
        with self._lukko:
            self._syota(t, cid)

    def _syota(self, t, cid):
        d = self._t.get(cid)
        if d is None:
            d = self._t[cid] = deque()
        if d and t - d[-1] > KATKO_KIRJAUS_S:
            # Viestin aukko: toistuvat aukot kertovat katkeilevasta yhteydestä (löysä kytkentä, heikko lukulaite)
            k = self._katkot.setdefault(cid, deque())
            k.append((t, t - d[-1]))
            while k and t - k[0][0] > KATKO_IKKUNA_S:
                k.popleft()
        d.append(t)
        while d and t - d[0] > IKKUNA_S:
            d.popleft()
        if self.alku is None:
            self.alku = t
        if self.viim is None or t > self.viim:
            self.viim = t

    def _ikkunassa(self, cid, nyt):
        d = self._t.get(cid)
        if not d:
            return []
        return [x for x in d if nyt - x <= IKKUNA_S]

    def _laskurit(self, source, nyt):
        """Sovittimen kumulatiiviset laskurit ikkunan ajalta (erotus ikkunan alun tilanteeseen)."""
        lt = getattr(source, "laatutilasto", None) or {}
        kys = {}
        try:
            # Lähteen säie päivittää tilastoa samaan aikaan: kopio otetaan kerralla
            rivit_kys = list((getattr(source, "kyselytilasto", None) or {}).items())
        except RuntimeError:
            rivit_kys = []
        for cid, ks in rivit_kys:
            kys[cid] = (ks[0], ks[1])
        nyky = (nyt, int(lt.get("rivit", 0)), int(lt.get("roska", 0)), int(lt.get("ylivuodot", 0)), kys)
        self._snap.append(nyky)
        while len(self._snap) > 1 and nyt - self._snap[1][0] >= IKKUNA_S:
            self._snap.popleft()
        vanha = self._snap[0]
        kd = {c: (v[0] - vanha[4].get(c, (0, 0))[0], v[1] - vanha[4].get(c, (0, 0))[1]) for c, v in kys.items()}
        return nyky[1] - vanha[1], nyky[2] - vanha[2], nyky[3] - vanha[3], kd

    def arvioi(self, platform: str | None, pakolliset, source, nyt: float, skannaus: bool = False) -> dict:
        with self._lukko:
            return self._arvioi(platform, pakolliset, source, nyt, skannaus)

    def _arvioi(self, platform, pakolliset, source, nyt, skannaus):
        rivit, roska, ylivuodot, kyselyt = self._laskurit(source, nyt)
        mittarit = {"ylivuodot": ylivuodot, "rivit": rivit, "roska": roska}
        tulos = None
        if self.viim is None or nyt - self.viim > HILJAA_S:
            tulos = {"tila": "ei_dataa", "syy": None, "sovitin": False}
        elif self.alku is None or nyt - self.alku < ARVIO_ALKAA_S:
            tulos = {"tila": "odottaa", "syy": None, "sovitin": False}
        syyt, sovitin = [], False
        if tulos is None:
            if ylivuodot >= YLIVUOTO_RAJA and not skannaus:
                syyt.append(SYY_YLIVUOTO)
                sovitin = True
            if rivit >= 30 and roska / rivit > ROSKA_RAJA:
                syyt.append(SYY_ROSKA)
                sovitin = True
                mittarit["roska_pct"] = round(100 * roska / rivit, 1)
            vaat = VAATIMUKSET.get(platform or "")
            kesto = min(IKKUNA_S, nyt - self.alku)
            if vaat:
                aukot = 0
                for cid in vaat["hv"]:
                    ts = self._ikkunassa(cid, nyt)
                    if not ts:
                        continue
                    hz = len(ts) / max(1.0, kesto)
                    valit = [b - a for a, b in zip(ts, ts[1:])] + [nyt - ts[-1]]
                    aukot = max(aukot, sum(1 for x in valit if x > vaat["max_vali"]))
                    mittarit["hv_hz"] = min(mittarit.get("hv_hz", 1e9), round(hz, 2))
                    mittarit["hv_max_vali_s"] = round(max(mittarit.get("hv_max_vali_s", 0), max(valit)), 2)
                # Lähettävällä väylällä harvat tai katkeilevat virtaviestit johtuvat sovittimesta. Kyselyihin vastaavalla
                # autolla syy voi olla myös autossa: silloin mittausta ei aloiteta, mutta käynnissä olevaa ei keskeytetä
                # (energialaskurit siltaavat aukot).
                sov = bool(vaat.get("lahettaa"))
                if "hv_hz" not in mittarit:
                    syyt.append(SYY_EI_AKKUA)
                else:
                    if mittarit["hv_hz"] < vaat["min_hz"]:
                        syyt.append(SYY_HARVA.format(_fmt(mittarit["hv_hz"]), _fmt(vaat["min_hz"])))
                        sovitin = sovitin or sov
                    # Yksittäinen aukko ei ole laatuongelma (oikeissakin mittauksissa niitä on harvoin); toistuvat tai
                    # hyvin pitkät ovat.
                    if aukot >= 2 or mittarit["hv_max_vali_s"] > 3 * vaat["max_vali"]:
                        syyt.append(SYY_AUKKO.format(_fmt(mittarit["hv_max_vali_s"]), _fmt(vaat["max_vali"], 0)))
                        sovitin = sovitin or sov
                katkot = max([sum(1 for (kt, g) in self._katkot.get(c, ()) if nyt - kt <= KATKO_IKKUNA_S
                                  and g > vaat["max_vali"]) for c in vaat["hv"]] + [0])
                if katkot >= KATKO_RAJA:
                    mittarit["katkoja_min"] = katkot
                    syyt.append(SYY_KATKEILEE.format(katkot))
                    sovitin = sovitin or sov
                if kyselyt:
                    ok = sum(kyselyt.get(c, (0, 0))[0] for c in vaat["hv"])
                    yht = ok + sum(kyselyt.get(c, (0, 0))[1] for c in vaat["hv"])
                    if yht >= 5:
                        mittarit["kysely_ok_pct"] = round(100 * ok / yht)
                        if 0 < ok and ok / yht < KYSELY_OK_RAJA:
                            syyt.append(SYY_KYSELY.format(mittarit["kysely_ok_pct"]))
                puuttuu = [c for c in (pakolliset or []) if c not in vaat["hv"] and not self._t.get(c)]
                if puuttuu and not syyt:
                    syyt.append(SYY_PUUTTUU)
            elif self.viim is not None:
                syyt.append(SYY_EI_AKKUA)
            tulos = {"tila": "heikko" if syyt else "ok", "syy": " ".join(dict.fromkeys(syyt)) or None,
                     "sovitin": sovitin}
        if tulos["tila"] == "heikko" and tulos["sovitin"]:
            if self.heikko_alkoi is None:
                self.heikko_alkoi = nyt
        elif tulos["tila"] != "ei_dataa":
            # Katkon aikana heikkouden kesto säilyy: katkeileva yhteys ei nollaa sitä joka katkossa.
            self.heikko_alkoi = None
        tulos["heikko_s"] = (nyt - self.heikko_alkoi) if self.heikko_alkoi is not None else 0.0
        tulos["mittarit"] = mittarit
        self.viimeisin = tulos
        return tulos

    def keskeytettava(self) -> bool:
        return self.viimeisin.get("tila") == "heikko" and self.viimeisin.get("sovitin") and \
            self.viimeisin.get("heikko_s", 0) >= KATKAISU_S


def aloitusesto(arvio: dict, sovitin: dict | None = None, jatko: bool = False) -> str | None:
    """Syy, miksi mittausta ei voi aloittaa tai jatkaa (None, kun tiedonsiirto on luotettava)."""
    tila = arvio.get("tila")
    if tila == "ok":
        return None
    if tila == "odottaa":
        return ("Lukulaitteen tiedonsiirtoa tarkistetaan vielä. Odota hetki ja jatka mittausta sitten." if jatko else
                "Lukulaitteen tiedonsiirtoa tarkistetaan vielä. Odota hetki ja aloita mittaus sitten uudelleen.")
    if tila == "ei_dataa":
        return ("Autosta ei tule tietoja. Tarkista, että auto on hereillä ja lukulaite kunnolla kiinni, ja jatka "
                "mittausta sitten." if jatko else
                "Autosta ei tule tietoja. Tarkista, että auto on hereillä ja lukulaite kunnolla kiinni, ja aloita "
                "mittaus sitten uudelleen.")
    syy = arvio.get("syy") or SYY_PUUTTUU
    osat = [("Mittausta ei voi jatkaa, koska tiedot eivät tule autosta luotettavasti." if jatko else
             "Mittausta ei voi aloittaa, koska tiedot eivät tule autosta luotettavasti."), syy]
    if arvio.get("sovitin"):
        osat.append("Mittaus vääristyisi, joten sitä ei jatkettu." if jatko else
                    "Mittaus vääristyisi, joten sitä ei aloitettu.")
    if (sovitin or {}).get("perhe") == "elm":
        osat.append("Halvat ELM327-kopiot eivät yleensä pysy perässä. Suosittelemme OBDLink EX -lukulaitetta.")
    return " ".join(osat)


KESKEYTYS_SYY = ("Mittaus keskeytettiin, koska lukulaitteen tiedonsiirto heikkeni niin, että tulos olisi vääristynyt. "
                 "Tulosta ei tehty.")
