"""Varaustilan uskottavuusvahti kyselyihin perustuville merkeille (Hyundai ja Kia, Nissan Leaf, MEB, MG).

Akunhallinnan ilmoittamaa varaustilaa verrataan levossa kennojen keskimääräisestä lepojännitteestä saatavaan
varaustilaan. Jos ne poikkeavat toisistaan selvästi ja toistuvasti, auto tai sen ohjelmistoversio ilmoittaa varaustilan
eri tavalla kuin AKVERI olettaa (esimerkiksi uudemman ohjelmiston muuttunut kysely). Silloin mittausta ei aloiteta,
ja käynnissä oleva mittaus päätetään, ettei raporttiin tule väärää tulosta. Tulosta ei tehdä, eikä mittauksesta
veloiteta.

Raja on tarkoituksella väljä: näytön ja akunhallinnan varaustilan ero, lämpötila ja lepojännitteen palautuminen
selittävät yhdessä enintään noin 10 %-yksikön eron. Vahti ei koske LFP-akkuja, joiden lepojännitteestä varaustilaa ei
voi päätellä, eikä Teslaa, jonka varaustila ja kennojännitteet tulevat auton omista viesteistä.
"""
from __future__ import annotations

from . import profiles

RAJA_PCT = 25.0          # akunhallinnan ja lepojännitteen varaustilan suurin hyväksytty ero (%-yksikköä)
LEPO_S = 600.0           # vähintään näin pitkä yhtäjaksoinen lepo ennen vertailua
VIRTA_A = 3.0            # tätä pienempi virta on lepoa (auton omat laitteet käynnissä)
TOISTOT = 3              # ero on havaittava näin monta kertaa ...
VALI_S = 60.0            # ... vähintään näin pitkin välein
KENNOT_OSUUS = 0.9       # tuoreita kennojännitteitä on oltava vähintään tämä osuus

SYY = ("Auton ilmoittama varaustila ei vastaa akun kennojännitteitä. Auton ohjelmistoversio ilmoittaa varaustilan "
       "todennäköisesti eri tavalla kuin AKVERI tällä hetkellä tukee, joten mittausta ei voida tehdä luotettavasti.")


class Varaustilavahti:
    def __init__(self):
        self.reset()

    def reset(self):
        self.kuorma_t = None       # viimeisin hetki, jolloin akkua kuormitettiin (tai seuranta alkoi)
        self.osumat = 0
        self.viim_osuma_t = None
        self.havainto = None       # viimeisin vertailu (dict)
        self.poikkeama = None      # vahvistettu poikkeama (dict) tai None

    def syota(self, nyt: float, virta: float | None, soc: float | None, kennot: list, kemia: str) -> dict | None:
        """Syötetään muutaman sekunnin välein. Palauttaa vahvistetun poikkeaman (dict) tai None."""
        if virta is None:
            return self.poikkeama
        if abs(virta) >= VIRTA_A:
            self.kuorma_t = nyt
            self.osumat = 0
            return self.poikkeama
        if self.kuorma_t is None:
            # Seurannan alussa ei tiedetä, kauanko akku on ollut levossa: lepo lasketaan tästä hetkestä.
            self.kuorma_t = nyt
            return self.poikkeama
        if nyt - self.kuorma_t < LEPO_S or soc is None or not kennot:
            return self.poikkeama
        arvot = [v for v in kennot if v]
        if len(arvot) < KENNOT_OSUUS * len(kennot):
            return self.poikkeama
        ka = sum(arvot) / len(arvot)
        lepo_soc = profiles.ocv_to_soc(ka, kemia)
        if lepo_soc is None:
            return self.poikkeama
        ero = soc - lepo_soc
        self.havainto = {"akunhallinta_soc": round(soc, 1), "jannite_soc": round(lepo_soc, 1), "ero": round(ero, 1),
                         "kennon_ka_v": round(ka, 4), "lepo_min": round((nyt - self.kuorma_t) / 60, 1)}
        if abs(ero) <= RAJA_PCT:
            self.osumat = 0
            self.viim_osuma_t = None
            return self.poikkeama
        if self.viim_osuma_t is None or nyt - self.viim_osuma_t >= VALI_S:
            self.osumat += 1
            self.viim_osuma_t = nyt
        if self.osumat >= TOISTOT:
            self.poikkeama = dict(self.havainto)
        return self.poikkeama


def kaytossa(platform: str | None, kemia: str | None) -> bool:
    """Vahti koskee kyselyihin perustuvia merkkejä, joiden kemiasta varaustila voidaan päätellä lepojännitteestä."""
    from . import polled  # noqa: PLC0415
    if not platform or not polled.module(platform):
        return False
    return bool(profiles.chemistry(kemia or "NMC").get("ocv_soc_arvio"))
