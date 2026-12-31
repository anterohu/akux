"""Kehitystiedostot akveri.fi-palveluun käyttäjän suostumuksella.

Rekisteröidystä mittauksesta lähetetään mittaustiedosto ilman tunnisteita (mittaustiedosto.kehitysversio), jos
käyttäjä on antanut siihen suostumuksen asetuksissa tai mittaus on tehty testitilillä. Suostumus ei ole sovelluksen
käytön ehto, ja sen voi perua milloin tahansa: peruminen poistaa jo lähetetyt tiedostot palvelusta.
"""
from __future__ import annotations

import base64
import time
from pathlib import Path

EHDOT_VERSIO = "2026-12-31"          # käyttöehtojen ja tietosuojaselosteen versio, joka on hyväksyttävä
ENIMMAISKOKO = 25 * 1024 * 1024      # palvelun raja (versiosta 1.0.5 alkaen 25 Mt; base64 kasvattaa pyyntöä kolmanneksella)


def _kansio(storage) -> Path:
    k = Path(storage.dir) / "kehitysdata"
    k.mkdir(parents=True, exist_ok=True)
    return k


def sallittu(storage, test: dict) -> bool:
    """Suostumus asetuksissa, testitili tai beta-vaiheen mittaus. Beta-vaiheessa (akveri.fi:n lupa, jossa beta on päällä) kehitystiedoston
    lähettäminen on osallistumisen ehto, ja siitä kerrotaan käyttöehdoissa ja mittausta aloitettaessa."""
    s = storage.settings()
    return bool(s.get("kehitysdata")) or bool(test.get("lupa_testi")) or bool(test.get("lupa_beta"))


def beta_keskeytynyt(storage, tid: int) -> None:
    """Mittaus keskeytyi tai hylättiin: kehitystiedosto lähetetään silti, jotta lukulaitteen tai auton ongelma voidaan
    selvittää. Ehto on sama kuin valmiilla mittauksella (beta-vaihe, testitili tai suostumus asetuksissa)."""
    try:
        t = storage.test(tid) or {}
        if not t.get("demo") and sallittu(storage, t):
            (_kansio(storage) / f"{int(tid)}.odottaa").write_text(str(time.time()), encoding="ascii")
    except Exception:  # noqa: BLE001
        pass


def jonoon(storage, tid: int) -> None:
    """Merkitsee rekisteröidyn mittauksen lähetettäväksi. Virhe ei koskaan estä mittausta."""
    try:
        t = storage.test(tid) or {}
        if t.get("demo") or not sallittu(storage, t):
            return
        (_kansio(storage) / f"{int(tid)}.odottaa").write_text(str(time.time()), encoding="ascii")
    except Exception:  # noqa: BLE001
        pass


def odottavia(storage) -> bool:
    try:
        return any(_kansio(storage).glob("*.odottaa"))
    except OSError:
        return False


def tyhjenna_jono(storage) -> None:
    """Suostumuksen peruminen: jonosta poistetaan suostumuksen varassa olevat. Beta-vaiheen mittaukset jäävät."""
    for p in _kansio(storage).glob("*.odottaa"):
        try:
            t = storage.test(int(p.stem)) or {}
        except (ValueError, Exception):  # noqa: BLE001
            t = {}
        if not t.get("lupa_beta"):
            p.unlink(missing_ok=True)


def laheta(krediitit, storage) -> None:
    """Lähettää odottavat kehitystiedostot. Epäonnistunut odottaa seuraavaa kertaa."""
    from . import VERSIO, mittaustiedosto  # noqa: PLC0415
    for p in sorted(_kansio(storage).glob("*.odottaa")):
        try:
            tid = int(p.stem)
            t = storage.test(tid)
            if not t or not sallittu(storage, t) or not t.get("lupa"):
                p.unlink(missing_ok=True)
                continue
            data = mittaustiedosto.kehitysversio(storage, tid)
            if len(data) > ENIMMAISKOKO:
                p.unlink(missing_ok=True)       # liian suuri: ei lähetetä (anonyymi aineisto kertyy silti)
                continue
            ajo = (t.get("tulos") or {}).get("ajoneuvo") or {}
            krediitit._kutsu("POST", "/api/v1/kehitystiedosto", {
                "tunnus": t["lupa"], "versio": VERSIO, "mittaustyyppi": t.get("tyyppi") or "",
                "merkki": ajo.get("merkki") or "", "malli": ajo.get("malli") or "",
                "keskeytynyt": t.get("tila") != "valmis",
                "sisalto": base64.b64encode(data).decode("ascii")}, aikaraja=120.0)
            p.unlink(missing_ok=True)
        except Exception as e:  # noqa: BLE001
            if getattr(e, "status", None) == 0:
                break                           # ei yhteyttä palveluun: muut tiedostot odottavat seuraavaa kertaa
            continue


def aseta_suostumus(app, ehdot: bool | None = None, kehitysdata: bool | None = None) -> dict:
    """Tallentaa käyttöehtojen hyväksynnän ja kehitysdatan suostumuksen. Suostumuksen peruminen poistaa jonon ja pyytää
    palvelua poistamaan jo lähetetyt tiedostot."""
    s = app.storage.settings()
    muutos = {}
    if ehdot:
        muutos.update(ehdot_hyvaksytty=EHDOT_VERSIO, ehdot_hyvaksytty_aika=time.time())
    if kehitysdata is not None and bool(kehitysdata) != bool(s.get("kehitysdata")):
        muutos.update(kehitysdata=bool(kehitysdata), kehitysdata_aika=time.time())
        if not kehitysdata:
            tyhjenna_jono(app.storage)
            muutos["kehitysdata_poisto_odottaa"] = True
    if muutos:
        app.storage.save_settings(muutos)
    if app.storage.settings().get("kehitysdata_poisto_odottaa"):
        poista_palvelusta(app)
    return tila(app)


def poista_palvelusta(app) -> bool:
    try:
        if not app.storage.settings().get("tili"):
            app.storage.save_settings({"kehitysdata_poisto_odottaa": False})
            return True
        app.krediitit._kutsu("POST", "/api/v1/kehitystiedosto/poista", {})
        app.storage.save_settings({"kehitysdata_poisto_odottaa": False})
        return True
    except Exception:  # noqa: BLE001
        return False                                # yritetään uudelleen seuraavalla kerralla


def tila(app) -> dict:
    s = app.storage.settings()
    return {"ehdot_versio": EHDOT_VERSIO, "ehdot_hyvaksytty": s.get("ehdot_hyvaksytty") == EHDOT_VERSIO,
            "kehitysdata": bool(s.get("kehitysdata")), "poisto_odottaa": bool(s.get("kehitysdata_poisto_odottaa"))}
