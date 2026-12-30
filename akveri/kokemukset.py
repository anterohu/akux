"""Autokohtaiset kokemukset akveri.fi-palveluun: mihin tietoihin auto vastasi ja mihin ei.

Kokemus tallennetaan jokaisesta oikean auton mittauksesta lopputuloksesta riippumatta (valmis, hylätty, keskeytetty)
ja myös silloin, kun mittausta ei voitu aloittaa (estetty) tai yhteys suljettiin aloittamatta mittausta (yhteys). Tiedot lähetetään, kun verkkoyhteys on käytettävissä.
Tunnisteita ei lähetetä: valmistenumerosta vain 8 ensimmäistä merkkiä (valmistaja ja mallikoodi), ei rekisterinumeroa,
mittaajaa, raporttia eikä tarkkaa aikaa.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import VERSIO, polled, profiles
from .decoder import kuvaus


def _kansio(storage) -> Path:
    k = Path(storage.dir) / "kokemukset"
    k.mkdir(parents=True, exist_ok=True)
    return k


def kokoa(app, tila: str, tyyppi: str = "", vehicle_id=None, syy: str = "") -> dict | None:
    """Kokoaa kokemuksen nykyisestä yhteydestä. None esittelytilassa tai ilman yhteyttä."""
    src = app.source
    if not src or src.simulated:
        return None
    dec = app.decoder
    st = dec.state
    platform = dec.state.platform
    v = app.storage.vehicle(vehicle_id) if vehicle_id else None
    model = profiles.get((v or {}).get("malli_id")) if v and v.get("malli_id") else None
    vin = (st.vin or (v or {}).get("vin") or "").upper()
    kyselyt = {}
    pm = polled.module(platform)
    tilasto = getattr(src, "kyselytilasto", None)
    if tilasto:
        for cid, ks in tilasto.items():
            nimi = (getattr(pm, "NAYTTO", {}) or {}).get(cid) if pm else None
            kyselyt[(nimi or f"0x{cid:X}")[:40]] = {"vastauksia": ks[0], "ei_vastausta": ks[1],
                                                    "kielto": ks[3] if len(ks) > 3 else None, "pituus": ks[2]}
    else:
        # Tesla: auto lähettää viestit itse. Tallennetaan, mitkä ohjelman käyttämistä viesteistä kulkivat liitännässä.
        maarat = dec.counts()
        from .decoder import M3_TUNNISTEET, SX_TUNNISTEET  # noqa: PLC0415
        tunnisteet = SX_TUNNISTEET if platform == "sx" else M3_TUNNISTEET
        for cid in tunnisteet:
            n = maarat.get(cid, 0)
            kyselyt[f"0x{cid:03X} {kuvaus(cid, platform) or ''}".strip()[:40]] = {
                "vastauksia": n, "ei_vastausta": 0 if n else 1, "kielto": None, "pituus": None}
    vm = (v or {}).get("vuosimalli")
    return {
        "versio": VERSIO, "tila": tila, "mittaustyyppi": tyyppi or "",
        "alusta": platform or "", "malli_id": (model or {}).get("id") or "",
        "merkki": (v or {}).get("merkki") or _merkki_vinista(vin), "malli": (v or {}).get("malli") or (model or {}).get("nimi") or "",
        "vuosimalli": int(vm) if str(vm or "").isdigit() else None,
        "vin_alku": vin[:8] if len(vin) == 17 else None,
        "sovitin": str((src.info or {}).get("sovitin") or "")[:60],
        # Lukulaite ja tiedonsiirron laatu: kehitys näkee, millä lukulaitteilla mittaukset onnistuvat
        "sovitin_malli": str((src.info or {}).get("malli") or "")[:20],
        "sovitin_tuki": str((src.info or {}).get("tuki") or "")[:12],
        "sovitin_perhe": str((src.info or {}).get("perhe") or "")[:4],
        "yhteystapa": str((src.info or {}).get("yhteystapa") or "")[:12],
        "laatu": _laatu(app, src),
        "keskeytetty_sovitin": bool(_keskeytetty_sovitin(app)),
        # Varaustilan uskottavuusvahti (varaustila.py): viimeisin vertailu ja vahvistettu poikkeama
        "varaustila": _varaustila(app),
        "syy": str(syy or "")[:300],
        "kunto_saatu": st.nfp_kwh is not None, "mittarilukema_autosta": bool(st.odometer_km), "vin_autosta": bool(st.vin),
        "kennoryhmat_autosta": st.brick_count or len(st.bricks) or 0,
        "kennoryhmat_mallissa": (model or {}).get("sarjakennot"),
        "kyselyt": kyselyt,
        # Sovittimen ja väylän laatu: kuinka moni viesti hylättiin rikkinäisenä
        "viesteja": int(getattr(dec, "total_frames", 0) or 0),
        "hylatyt_viestit": dict(getattr(dec, "hylatyt", {}) or {}),
    }


def _merkki_vinista(vin: str) -> str:
    """Merkki valmistenumeron valmistajatunnuksesta, kun autoa ei ole tallennettu (yhteyskokemus)."""
    try:
        from . import vin as vinmod  # noqa: PLC0415
        return (vinmod.decode(vin).get("merkki") or "") if len(vin) == 17 else ""
    except Exception:  # noqa: BLE001
        return ""


def _laatu(app, src) -> dict:
    out = {}
    lt = getattr(src, "laatutilasto", None) or {}
    for k in ("rivit", "roska", "ylivuodot"):
        if isinstance(lt.get(k), int):
            out[k] = lt[k]
    vahti = getattr(app, "laatu", None)
    v = (getattr(vahti, "viimeisin", None) or {}) if vahti is not None else {}
    if v.get("tila"):
        out["tila"] = str(v["tila"])[:10]
    for k, x in (v.get("mittarit") or {}).items():
        if k in ("hv_hz", "hv_max_vali_s", "roska_pct", "kysely_ok_pct") and isinstance(x, (int, float)):
            out[k] = x
    return out


def _varaustila(app) -> dict | None:
    try:
        v = app.varaustila
        if not v.havainto:
            return None
        return {**v.havainto, "poikkeama": bool(v.poikkeama)}
    except Exception:  # noqa: BLE001
        return None


def _keskeytetty_sovitin(app) -> bool:
    try:
        return "keskeytetty_sovitin" in (app.recorder.marks or {})
    except Exception:  # noqa: BLE001
        return False


def tallenna(app, tila: str, tyyppi: str = "", vehicle_id=None, syy: str = "") -> None:
    """Tallentaa kokemuksen lähetettäväksi. Virhe ei koskaan estä mittausta."""
    app._yhteys_kirjattu = True       # yhteydestä on kokemus: erillistä yhteyskokemusta ei tallenneta katkaistaessa
    try:
        k = kokoa(app, tila, tyyppi, vehicle_id, syy)
        if k:
            (_kansio(app.storage) / f"{time.time():.3f}.json").write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def tallenna_tunnistus(app, tulos: dict) -> None:
    """Automaattisen tunnistuksen tulos kehitysaineistoon: mihin kokeilukyselyihin auto vastasi. Tunnisteita ei
    lähetetä: valmistenumerosta vain 8 ensimmäistä merkkiä."""
    from . import tunnistus  # noqa: PLC0415
    nimet = {c: f"{h} {k}" for h, k, c in tunnistus.KOKEILUT}
    kyselyt = {}
    for cid_hex, ks in (tulos.get("kyselyt") or {}).items():
        nimi = nimet.get(int(cid_hex, 16), cid_hex)[:40]
        kyselyt[nimi] = {"vastauksia": ks[0], "ei_vastausta": ks[1], "kielto": ks[3] if len(ks) > 3 else None,
                         "pituus": ks[2]}
        nayte = (tulos.get("naytteet") or {}).get(cid_hex)
        if nayte:
            kyselyt[nimi]["nayte"] = nayte
    vin = (tulos.get("vin") or "").upper()
    k = {"versio": VERSIO, "tila": "valmis" if tulos.get("ehdokkaat") else "estetty", "mittaustyyppi": "tunnistus",
         "alusta": tulos.get("alusta") or "", "malli_id": "", "merkki": tulos.get("merkki") or "", "malli": "",
         "vuosimalli": None, "vin_alku": vin[:8] if len(vin) == 17 else None,
         "sovitin": str((tulos.get("sovitin") or {}).get("sovitin") or "")[:60],
         "sovitin_malli": str((tulos.get("sovitin") or {}).get("malli") or "")[:20],
         "syy": "" if tulos.get("ehdokkaat") else ("Tukematon alusta: " + tulos["tukematon"] if tulos.get("tukematon")
                                                    else "Autoa ei tunnistettu automaattisesti."),
         "kunto_saatu": False, "mittarilukema_autosta": False, "vin_autosta": bool(vin),
         "kennoryhmat_autosta": 0, "kennoryhmat_mallissa": None, "kyselyt": kyselyt}
    (_kansio(app.storage) / f"{time.time():.3f}.json").write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")


def tallenna_valmis(storage, kokemus: dict) -> None:
    """Valmiiksi koottu kokemus (kartoitus) lähetettäväksi."""
    (_kansio(storage) / f"{time.time():.3f}.json").write_text(json.dumps(kokemus, ensure_ascii=False), encoding="utf-8")


def odottavia(storage) -> bool:
    try:
        return any(_kansio(storage).glob("*.json"))
    except OSError:
        return False


def laheta(krediitit, storage) -> int:
    """Lähettää odottavat kokemukset. Lähetetty tiedosto poistetaan; epäonnistunut odottaa seuraavaa kertaa."""
    from .krediitit import PalveluVirhe  # noqa: PLC0415
    n = 0
    for p in sorted(_kansio(storage).glob("*.json"))[:50]:
        try:
            body = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            p.unlink(missing_ok=True)
            continue
        try:
            krediitit._kutsu("POST", "/api/v1/kokemus", body)
        except PalveluVirhe as e:
            if e.status in (400, 413):
                p.unlink(missing_ok=True)      # palvelu ei hyväksy tiedostoa: ei yritetä uudelleen
                continue
            break                              # ei yhteyttä: yritetään myöhemmin
        p.unlink(missing_ok=True)
        n += 1
    return n
