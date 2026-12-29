"""Ylläpito: varmuuskopiot, palautus ja laaduntarkistus."""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
import shutil
import sqlite3
import tempfile
import time
import zipfile
from pathlib import Path

from . import NIMI, VERSIO
from .storage import TIETOKANTA
from .yhteensopivuus import VANHA_TIETOKANTA, VANHA_VARMUUSKOPIOTIEDOT
from . import profiles

TIEDOT = "AKVERI-VARMUUSKOPIO.json"

PKG = Path(__file__).parent


# ----------------------------------------------------------------------
# Varmuuskopio ja palautus
# ----------------------------------------------------------------------
def backup(storage) -> Path:
    """Tekee koko tietokansiosta zip-varmuuskopion. Tietokanta kopioidaan SQLiten
    omalla varmuuskopiotoiminnolla, joten kopio on eheä myös mittauksen aikana."""
    out_dir = storage.dir / "varmuuskopiot"
    out_dir.mkdir(exist_ok=True)
    stamp = time.strftime("%Y-%m-%d_%H%M")
    out = out_dir / f"AKVERI-varmuuskopio_{stamp}.zip"
    with tempfile.TemporaryDirectory() as tmp:
        db_copy = Path(tmp) / TIETOKANTA
        with storage.lock:
            dst = sqlite3.connect(db_copy)
            storage.db.backup(dst)
            dst.close()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(TIEDOT, json.dumps(
                {"ohjelma": NIMI, "versio": VERSIO, "aika": time.time()}, ensure_ascii=False))
            z.write(db_copy, TIETOKANTA)
            for name in ("asetukset.json",):
                p = storage.dir / name
                if p.exists():
                    z.write(p, name)
            for p in storage.dir.glob("logo.*"):
                z.write(p, p.name)
            for sub in ("raakadata", "raportit"):
                for p in (storage.dir / sub).glob("*"):
                    if p.is_file():
                        z.write(p, f"{sub}/{p.name}", compress_type=zipfile.ZIP_STORED
                                if p.suffix in (".gz", ".pdf") else zipfile.ZIP_DEFLATED)
    return out


def inspect_backup(data: bytes) -> dict:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("Tiedosto ei ole AKVERIn varmuuskopio.")
    names = set(z.namelist())
    tiedot = next((n for n in (TIEDOT, VANHA_VARMUUSKOPIOTIEDOT) if n in names), None)
    kanta = next((n for n in (TIETOKANTA, VANHA_TIETOKANTA) if n in names), None)
    if not tiedot or not kanta:
        raise ValueError("Tiedosto ei ole AKVERIn varmuuskopio.")
    meta = json.loads(z.read(tiedot))
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / TIETOKANTA
        p.write_bytes(z.read(kanta))
        con = sqlite3.connect(p)
        ok = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        n_v = con.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
        n_t = con.execute("SELECT COUNT(*) FROM tests").fetchone()[0]
        con.close()
    if not ok:
        raise ValueError("Varmuuskopion tietokanta on vioittunut.")
    meta.update(autoja=n_v, mittauksia=n_t)
    return meta


_PALAUTETTAVAT = re.compile(r"(?:%s|%s|asetukset\.json|logo\.(?:png|jpe?g|webp|gif)|raakadata/[\w-][\w.-]{0,119}|raportit/[\w(-][\w.,() -]{0,159}\.pdf)"
                           % (re.escape(TIETOKANTA), re.escape(VANHA_TIETOKANTA)))
_PALAUTUS_ENINTAAN = 8 * 1024 ** 3      # koko varmuuskopio purettuna (tavua); estää muistin tai levyn täyttävän tiedoston


def restore(storage, data: bytes) -> dict:
    """Palauttaa varmuuskopion. Nykyiset tiedot siirretään ensin talteen kansioon
    'ennen_palautusta_<aika>', joten mitään ei menetetä."""
    meta = inspect_backup(data)
    z = zipfile.ZipFile(io.BytesIO(data))
    if sum(i.file_size for i in z.infolist()) > _PALAUTUS_ENINTAAN:
        raise ValueError("Varmuuskopio on liian suuri palautettavaksi.")
    keep = storage.dir / f"ennen_palautusta_{time.strftime('%Y-%m-%d_%H%M%S')}"
    keep.mkdir()
    storage.close()
    for name in (TIETOKANTA, "asetukset.json"):
        p = storage.dir / name
        if p.exists():
            shutil.move(str(p), keep / name)
    for p in storage.dir.glob("logo.*"):
        shutil.move(str(p), keep / p.name)
    for sub in ("raakadata", "raportit"):
        if (storage.dir / sub).exists():
            shutil.move(str(storage.dir / sub), keep / sub)
        (storage.dir / sub).mkdir(exist_ok=True)
    for info in z.infolist():
        name = info.filename
        # Vain varmuuskopioon kuuluvat tiedostot palautetaan, ja vain datakansioon: muutettu tai väärennetty varmuuskopio
        # ei voi kirjoittaa muualle eikä korvata muita ohjelman tiedostoja (esimerkiksi istuntoavainta).
        if name in (TIEDOT, VANHA_VARMUUSKOPIOTIEDOT) or not _PALAUTETTAVAT.fullmatch(name):
            continue
        target = storage.dir / (TIETOKANTA if name == VANHA_TIETOKANTA else name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(info))
    # Raakadatan polut osoittamaan tähän kansioon
    con = sqlite3.connect(storage.dir / TIETOKANTA)
    for tid, path in con.execute("SELECT id, raakadata FROM tests").fetchall():
        if path:
            con.execute("UPDATE tests SET raakadata=? WHERE id=?",
                        (str(storage.dir / "raakadata" / Path(path).name), tid))
    s_path = storage.dir / "asetukset.json"
    if s_path.exists():
        try:
            s = json.loads(s_path.read_text(encoding="utf-8"))
            s.pop("logo", None)             # logo vain palautetusta tiedostosta, ei muuta polkua laitteelta
            for lg in storage.dir.glob("logo.*"):
                s["logo"] = str(lg)
            s_path.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
        except (json.JSONDecodeError, OSError):
            pass
    con.commit()
    con.close()
    meta["talteen"] = str(keep)
    return meta


# ----------------------------------------------------------------------
# Laaduntarkistus
# ----------------------------------------------------------------------
def _check(name, fn):
    t0 = time.time()
    try:
        status, detail = fn()
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        status, detail = "virhe", f"{type(e).__name__}: {e}"
    dt = round(time.time() - t0, 2)
    print(f"Laaduntarkistus: {name}: {status} ({dt} s)", flush=True)
    return {"nimi": name, "tila": status, "tieto": detail, "kesto_s": dt}


def selftest(app, full: bool = True) -> dict:
    st = app.storage
    out = []

    def files():
        need = [PKG / "web" / "index.html", PKG / "web" / "app.js", PKG / "web" / "style.css",
                PKG / "data" / "profiles.json", PKG / "web" / "kaannos.js", PKG / "data" / "kielet" / "en.json", PKG / "data" / "kielet" / "sv.json"] + [PKG / "data" / "fonts" / f"Inter-{w}.ttf"
                                                    for w in ("Regular", "Medium", "SemiBold", "Bold")]
        missing = [p.name for p in need if not p.exists()]
        return ("ok", "Kaikki ohjelmatiedostot löytyvät.") if not missing else ("virhe", "Puuttuu: " + ", ".join(missing))
    out.append(_check("Ohjelmatiedostot", files))

    def db():
        with st.lock:
            r = st.db.execute("PRAGMA integrity_check").fetchone()[0]
            nv = st.db.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
            nt = st.db.execute("SELECT COUNT(*) FROM tests").fetchone()[0]
        return ("ok", f"Tietokanta on eheä. Autoja {nv}, mittauksia {nt}.") if r == "ok" else ("virhe", r)
    out.append(_check("Tietokanta", db))

    def kieli_ok():
        from . import kielet  # noqa: PLC0415
        en, sv = kielet.sanasto("en"), kielet.sanasto("sv")
        if not en or set(en) != set(sv):
            return "virhe", "Kielitiedostot puuttuvat tai ovat keskenään eri laajuiset."
        if kielet.t("Aloita mittaus", "en") != "Start test" or kielet.t("Aloita mittaus", "sv") != "Starta testet":
            return "virhe", "Käännös ei toimi."
        if kielet.t("Akun varaus on 42,5 %.", "en") != "The battery charge level is 42.5 %." or kielet.desimaalit("70,2", "sv") != "70,2":
            return "virhe", "Lukujen desimaalierotin ei vastaa kieltä."
        return "ok", f"Suomi, englanti ja ruotsi käytössä ({len(en)} tekstiä). Valittu kieli: {kielet.KIELET.get(kielet.nykyinen())}."
    out.append(_check("Kielet", kieli_ok))

    def krediittisuoja():
        # Valmiin mittauksen tulosta ei näytetä perumisaikana ennen rekisteröintiä (muuten lyhyen mittauksen voisi katsoa
        # ja perua), eikä anonyymiin aineistoon lähde tunnisteita.
        from . import krediitit as kr  # noqa: PLC0415
        nyt = time.time()
        t = {"lupa": "AK0000000000", "lupa_tila": "varattu", "tila": "valmis", "lupa_peruttavissa": nyt + 600}
        if kr.tulos_naytettavissa(t, nyt) or not kr.tulos_naytettavissa({**t, "lupa_tila": "rekisteroity"}, nyt) \
                or not kr.tulos_naytettavissa({**t, "lupa_peruttavissa": nyt - 3600}, nyt):
            return "virhe", "Rekisteröintiä odottavan mittauksen tuloksen piilotus ei toimi oikein."
        a = kr.anonyymi_tiedot({"ajoneuvo": {"vin": "LRW3E7FAXLC123456", "kemia": "LFP", "kennoryhmat": 106},
                                "yhteenveto": {"kunto_pct": 94.0}, "kennot": {"ero_mv": 3}})
        if "LRW3E7FAXLC123456" in json.dumps(a) or any(k in a for k in ("vin", "rekisteri", "mittaaja", "lupa")):
            return "virhe", "Anonyymiin mittausaineistoon päätyisi tunnisteita."
        return "ok", "Tulos näytetään vasta rekisteröinnin jälkeen, ja anonyymissä aineistossa ei ole tunnisteita."
    out.append(_check("Krediittien suojaus ja anonyymi aineisto", krediittisuoja))

    def jarkevyys():
        # Mahdoton tulos (esim. väärin valittu malli) ei saa päätyä raportiksi, eikä sen tulosta näytetä.
        from . import krediitit as kr  # noqa: PLC0415
        from .analysis import uskottavuus  # noqa: PLC0415
        hyva = {"yhteenveto": {"kunto_pct": 92.0, "kapasiteetti_kwh": 60.0}, "viite": {"kwh": 64.0},
                "kennot": {"lkm": 98, "min_v": 3.6, "max_v": 3.62, "ero_mv": 20}}
        vaara_malli = {**hyva, "viite": {"kwh": 39.2}}
        mahdoton = {**hyva, "yhteenveto": {"kunto_pct": 160.0}}
        if uskottavuus(hyva) or not uskottavuus(vaara_malli) or not uskottavuus(mahdoton):
            return "virhe", "Järkevyystarkistus ei toimi."
        for tila in ("tarkistus_odottaa", "tarkistettava"):
            if kr.tulos_naytettavissa({"lupa": "x", "lupa_tila": tila, "tila": "valmis"}):
                return "virhe", "Hylätyn mittauksen tulos näytettäisiin."
        return "ok", "Mahdotonta tulosta ei rekisteröidä raportiksi, ja krediitit palautetaan automaattisesti."
    out.append(_check("Tulosten järkevyystarkistus", jarkevyys))

    def ajojaksot():
        # Ajotesti jaksoista: lataus ajojen välissä jää laskennan ulkopuolelle, ja mahdotonta tulosta ei näytetä.
        from . import analysis_ext as ext  # noqa: PLC0415

        def m(soc, cnt, e):
            return {"t": e * 100, "soc_avg": soc, "soc_ui": soc, "laskurit": [cnt, 500.0], "e_out": e, "e_in": 0.0,
                    "i2_out": 0.0, "aukot_s": 0.0}
        A1, L1, A2, L2 = m(95, 1000.0, 0.0), m(55, 1024.0, 24.0), m(85, 1024.0, 24.0), m(15, 1066.0, 66.0)
        jaksot = {"ajo_alku": A1, "ajojaksot": [{"alku": A1, "loppu": L1, "syy": "lataus"}], "jakso_alku": A2, "ajo_loppu": L2}
        pu = ext.analyze_discharge({}, {"merkinnat": jaksot}, "NMC", 96, 60.0, 60.0, "ajotesti", None)
        if not pu.get("valmis") or pu.get("jaksot") != 2 or abs(pu["taysi_kwh"] - 60.0) > 2.0:
            return "virhe", "Ajotestin ajojaksojen laskenta ei toimi."
        yksi = {"ajo_alku": A1, "ajo_loppu": {**L2, "laskurit": [1066.0, 500.0 + 30.0]}}
        pu2 = ext.analyze_discharge({}, {"merkinnat": yksi}, "NMC", 96, 30.0, 30.0, "ajotesti", None)
        if pu2.get("valmis") or not pu2.get("mahdoton"):
            return "virhe", "Mahdoton ajotestin tulos näytettäisiin."
        return "ok", "Ajojen välinen lataus jää laskennan ulkopuolelle, ja mahdotonta tulosta ei näytetä."
    out.append(_check("Ajotestin ajojaksot", ajojaksot))

    def disk():
        free = shutil.disk_usage(st.dir).free / 1e9
        if free < 1:
            return "varoitus", f"Levytilaa on vähän: {free:.1f} Gt. Kapasiteettimittaus vie noin 20–60 Mt."
        return "ok", f"Vapaata levytilaa {free:.0f} Gt."
    out.append(_check("Levytila", disk))

    def serial_ok():
        from . import sources
        try:
            if not sources.SERIAL_FACTORY:
                import serial  # noqa: F401
            from .sources import list_ports
        except ImportError:
            return "virhe", "Sarjaporttiosa puuttuu. Asenna ohjelma uudelleen."
        ports = list_ports()
        if not ports:
            return "varoitus", "Sarjaporttiosa toimii, mutta sovitinta ei ole kytketty."
        likely = [p for p in ports if p["todennakoinen"]]
        return "ok", f"Sovitin löytyy: {likely[0]['laite']}." if likely else f"Portteja {len(ports)}, lukulaitetta ei tunnistettu."
    out.append(_check("Sovittimen yhteys", serial_ok))

    def decode():
        from .decoder import TeslaDecoder
        from .simulator import BatterySimulator
        sim = BatterySimulator(soc=0.5, accel=1)
        dec = TeslaDecoder()
        for k in range(40):
            for cid, data in sim._frames(k * 0.1):
                dec.feed(k * 0.1, cid, data)
        s = dec.state
        errs = []
        if not s.vin or not s.vin.startswith("5YJ3"):
            errs.append("valmistenumero")
        if s.brick_count != 96:
            errs.append("kennoryhmien määrä")
        if not s.nfp_kwh or abs(s.nfp_kwh - sim.nfp) > 0.05:
            errs.append("akun energia")
        if not s.soc_avg or abs(s.soc_avg - 50) > 1:
            errs.append("varaustila")
        return ("ok", "Viestien purku tuottaa oikeat arvot.") if not errs else ("virhe", "Väärin: " + ", ".join(errs))
    out.append(_check("Viestien purku", decode))

    def decode_sx():
        from .decoder import TeslaDecoder
        from .simulator import ESITTELYAUTOT, BatterySimulator
        sim = BatterySimulator(soc=0.5, accel=1, **ESITTELYAUTOT["ms-85"]["opts"])
        dec = TeslaDecoder()
        for k in range(120):
            for cid, data in sim._frames(k * 0.1):
                dec.feed(k * 0.1, cid, data)
        s = dec.state
        errs = []
        if s.platform != "sx":
            errs.append("alustan tunnistus")
        if s.vin != sim.vin:
            errs.append("valmistenumero")
        if s.brick_count != 96:
            errs.append("kennoryhmien määrä")
        if not s.nfp_kwh or abs(s.nfp_kwh - sim.nfp) > 0.15:
            errs.append("akun energia")
        return ("ok", "Model S 2012–2021 ja Model X 2015–2021: purku tuottaa oikeat arvot.") if not errs else \
            ("virhe", "Väärin: " + ", ".join(errs))
    out.append(_check("Viestien purku, Model S/X 2012–2021", decode_sx))

    def kennomaara():
        """Akun koon tunnistus: auton todellinen kennomäärä selviää valitusta mallista riippumatta (MEB ja E-GMP)."""
        from . import hkmc, meb
        from .decoder import TeslaDecoder
        errs = []
        for valittu, todellinen in (("vw-meb-77", 104), ("vw-meb-86", 96), ("vw-meb-58", 108), ("vw-meb-45", 84)):
            d = TeslaDecoder()
            d.configure("meb", **meb.decoder_opts(profiles.get(valittu)))
            for k in range(meb.MAX_CELLS):
                d.feed(1.0, meb.M_CELL0 + k, meb.encode(meb.M_CELL0 + k, v=3.85 if k < todellinen else None))
            if d.hk.get("cells") != todellinen:
                errs.append(f"MEB {todellinen}")
        for valittu, todellinen in (("hy-ioniq5-63", 192), ("kia-ev6-84", 144)):
            d = TeslaDecoder()
            d.configure("hkmc", **hkmc.decoder_opts(profiles.get(valittu)))
            for _ in range(4):
                for sivu, pid in enumerate(hkmc.P_CELLS):
                    d.feed(1.0, pid, hkmc.encode_cells([3.8 if sivu * 32 + j < todellinen else None for j in range(32)]))
            if d.hk.get("cells") != todellinen:
                errs.append(f"E-GMP {todellinen}")
        return ("ok", "Akun kennomäärä tunnistetaan autosta oikein.") if not errs else ("virhe", "Väärin: " + ", ".join(errs))
    out.append(_check("Akun koon tunnistus", kennomaara))

    def varaustila_ok():
        from . import varaustila
        ka = profiles.mean_ocv("NMC", 60, 60)
        v1, v2 = varaustila.Varaustilavahti(), varaustila.Varaustilavahti()
        p1 = p2 = None
        for k in range(300):
            t = k * 5.0
            p1 = v1.syota(t, -0.5, 61.0, [ka] * 96, "NMC")
            p2 = v2.syota(t, -0.5, 92.0, [ka] * 96, "NMC")
        if p1 is None and p2:
            return "ok", "Varaustilan tarkistus hyväksyy oikean ja tunnistaa virheellisen varaustilan."
        return "virhe", "Varaustilan tarkistus ei toimi odotetusti."
    out.append(_check("Varaustilan tarkistus", varaustila_ok))

    def integrity():
        bad, n = [], 0
        for t in st.tests():
            if not t.get("tarkiste") or not t.get("raakadata"):
                continue
            p = Path(t["raakadata"])
            if not p.exists():
                bad.append(f"{t['id']} (tiedosto puuttuu)")
                continue
            h = hashlib.sha256()
            with gzip.open(p, "rt", encoding="ascii") as f:
                for line in f:
                    if not line.startswith("#"):
                        h.update(line.encode("ascii"))
            n += 1
            if h.hexdigest() != t["tarkiste"]:
                bad.append(str(t["id"]))
        if bad:
            return "virhe", "Raakadata ei täsmää mittauksissa: " + ", ".join(bad)
        return "ok", f"{n} mittauksen raakadata tarkistettu, kaikki muuttumattomia." if n else "Ei tarkistettavia mittauksia."
    out.append(_check("Raakadatan eheys", integrity))

    def ext_calc():
        """Ajo-, kuormitus- ja itsepurkaustestien laskenta tunnetulla aineistolla."""
        import random
        from . import analysis_ext as ext
        rng = random.Random(3)
        from .recorder import _reg_add
        regs = {}
        for k in range(1, 97):
            r = 0.00075 * (1.5 if k == 40 else 1.0)
            acc = [0, 0.0, 0.0, 0.0]
            for w in range(4):                      # neljä aikaikkunaa, joissa lepojännite on eri
                ocv = 3.9 - 0.05 * w
                win = []
                for _ in range(20):
                    i = rng.choice((5.0, 350.0))
                    win.append((0.0, i, ocv - i * r + rng.gauss(0, 0.0003)))
                _reg_add(acc, win)
            regs[str(k)] = acc
        load = ext.analyze_load({"kuorma": {"kennot": regs}}, 96)
        if not load or load["r_max_nro"] != 40 or abs(load["r_akku_mohm"] - 72.6) > 3:
            return "virhe", "Kennoryhmien resistanssin laskenta ei tuottanut odotettua tulosta."
        base = [3.80 + rng.gauss(0, 0.002) for _ in range(96)]
        end = [b - 0.009 - (0.004 if k == 10 else 0.0) for k, b in enumerate(base)]
        mk = lambda t, v: {"t": t, "kennot": v, "kennot_sd": [0.0003] * 96, "kennot_n": [60] * 96}  # noqa: E731
        sd = ext.analyze_self_discharge({"merkinnat": {"itse_alku": mk(0, base), "itse_loppu": mk(8 * 3600, end)}}, "NCA")
        if not sd or [p["nro"] for p in sd["poikkeavat"]] != [11] or not sd["riittava"]:
            return "virhe", "Itsepurkautumisen laskenta ei tuottanut odotettua tulosta."
        c = ext.combine({"valmis": True, "taysi_kwh": 75.5, "epavarmuus_kwh": 1.2, "laatu_luokka": "Hyvä"},
                        {"valmis": True, "taysi_kwh": 76.0, "epavarmuus_kwh": 1.6}, 80.5)
        if not c["yhtapitavat"] or not (75.5 < c["taysi_kwh"] < 76.0) or c["epavarmuus_kwh"] >= 1.2:
            return "virhe", "Lataus- ja purkumittauksen yhdistäminen ei tuottanut odotettua tulosta."
        return "ok", "Resistanssi, itsepurkautuminen ja tulosten yhdistäminen laskettiin oikein."
    out.append(_check("Ajo-, kuormitus- ja itsepurkaustestien laskenta", ext_calc))

    if full:
        def chain():
            from .app import App
            from . import report
            # Windows voi pitää tiedostoa hetken varattuna; väliaikaiskansion siivous ei saa kaataa tarkistusta
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
                a = App(tmp)
                # Koemittausta ei tallenneta käyttäjän mittauskansioon
                a.storage.save_settings({"mittaus_tallennus": False, "ilmoitukset_kaytossa": False})
                src = a.connect("demo", soc=0.6, accel=60)
                end = time.time() + 20
                while time.time() < end and not (a.decoder.state.brick_count and a.decoder.state.nfp_kwh):
                    time.sleep(0.1)
                vid = a.storage.add_vehicle({"vin": a.decoder.state.vin, "nimi": "Laaduntarkistus"})
                tid = a.start_test(vehicle_id=vid, tyyppi="pikatarkastus")
                end = time.time() + 60
                while time.time() < end and a.recorder.active:
                    time.sleep(0.1)
                a.disconnect()
                t = a.storage.test(tid)
                r = t["tulos"] or {}
                soh = (r.get("bms") or {}).get("soh_pct")
                if t["tila"] != "valmis" or not soh or abs(soh - src.nfp / src.bol * 100) > 0.3:
                    return "virhe", "Mittauksen laskenta ei tuottanut odotettua tulosta."
                try:
                    pdf = report.build(a.storage, tid)
                    size = pdf.stat().st_size
                finally:
                    a.storage.close()
                # Pääsivu on itsenäinen raportti: ei sivunumeroa, ja tulosten alkuperä kerrotaan kaikilla kielillä.
                from . import kielet  # noqa: PLC0415
                if report.sivunumero("2026-00001", 1, 14) != "Testi nro 2026-00001" \
                        or report.sivunumero("2026-00001", 2, 14) != "Testi nro 2026-00001  ·  Sivu 2/14":
                    return "virhe", "Raportin sivunumerointi ei vastaa pääsivun ja lisäsivujen jakoa."
                if any(kielet.t(report.VARMENNUS, k) == report.VARMENNUS for k in ("en", "sv")):
                    return "virhe", "Raportin pääsivun tulosten alkuperää kertova teksti puuttuu käännöksistä."
                return "ok", f"Simuloitu pikatarkastus ja raportti onnistuivat ({size // 1024} kt)."
        out.append(_check("Mittaus ja raportti", chain))

    def notif():
        s = app.settings
        if not s.get("ilmoitukset_kaytossa"):
            return "info", "Ilmoitukset eivät ole käytössä."
        res = app.notifier.last_result
        if res and not res[0]:
            return "varoitus", f"Viimeisin ilmoitus epäonnistui: {res[1]}"
        return "ok", "Ilmoitukset on otettu käyttöön."
    out.append(_check("Puhelinilmoitukset", notif))

    worst = "ok"
    for c in out:
        if c["tila"] == "virhe":
            worst = "virhe"
        elif c["tila"] == "varoitus" and worst == "ok":
            worst = "varoitus"
    return {"tulos": worst, "tarkistukset": out, "aika": time.time(), "versio": VERSIO}


def read_log(storage, lines=300) -> str:
    p = storage.dir / "loki.txt"
    if not p.exists():
        return ""
    data = p.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(data[-lines:])
