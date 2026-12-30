"""Mittaustiedosto (.akveri).

Jokainen mittaus tallennetaan omaksi tiedostokseen, joka sisältää kaiken: auton
tiedot, mittausnäytteet, kennoryhmien jännitteet, tapahtumat, tuloksen,
muuttamattoman raakadatan ja PDF-raportin. Tiedoston voi säilyttää missä
kansiossa tahansa, ja sen voi avata missä tahansa AKVERI-versiossa.

Tiedosto on zip-paketti, jonka sisältö on kuvattu tiedostossa mittaus.json.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path

from . import NIMI, VERSIO

MUOTO = "akveri-mittaus"
MUOTO_VERSIO = 1
PAATE = ".akveri"
LUETTAVAT_PAATTEET = (".akveri",)

# Android-sovellus tallentaa tiedostot puhelimen Lataukset-kansioon (ks. android.py)
SAVE_HOOK = None


def default_folder() -> Path:
    env = os.environ.get("AKVERI_MITTAUSKANSIO")
    if env:
        return Path(env)
    home = Path.home()
    if sys.platform.startswith("win"):
        return Path(os.environ.get("USERPROFILE", home)) / "Documents" / "AKVERI" / "Mittaukset"
    return home / "AKVERI" / "Mittaukset"


def _safe(txt: str) -> str:
    return re.sub(r"[^A-Za-z0-9ÅÄÖåäö_-]+", "-", txt or "").strip("-") or "auto"


def file_name(test: dict, vehicle: dict | None) -> str:
    v = vehicle or {}
    who = v.get("rekisteri") or v.get("nimi") or (v.get("vin") or "")[-6:] or "auto"
    day = time.strftime("%Y-%m-%d", time.localtime(test["aloitettu"]))
    kind = re.sub(r"[^a-z_]", "", str(test.get("tyyppi") or "mittaus")) or "mittaus"
    return f"AKVERI_{_safe(who)}_{day}_{kind}_{test['id']:05d}"


def export(storage, tid: int, with_report: bool = True) -> tuple[str, bytes]:
    """Palauttaa (tiedostonimi, sisältö)."""
    test = storage.test(tid)
    if not test:
        raise ValueError("Mittausta ei löydy.")
    vehicle = storage.vehicle(test["vehicle_id"])
    name = file_name(test, vehicle)
    manifest = {
        "muoto": MUOTO, "muoto_versio": MUOTO_VERSIO, "ohjelma": NIMI, "ohjelman_versio": VERSIO,
        "tallennettu": time.time(),
        "mittaus": {k: v for k, v in test.items() if k not in ("raakadata",)},
        "ajoneuvo": vehicle,
        "tiedostot": {},
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def put(path, data: bytes, compress=True):
            z.writestr(zipfile.ZipInfo(path, time.localtime()[:6]), data,
                       compress_type=zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED)
            manifest["tiedostot"][path] = hashlib.sha256(data).hexdigest()

        put("naytteet.json", json.dumps(storage.samples(tid), ensure_ascii=False).encode("utf-8"))
        put("kennot.json", json.dumps(storage.snapshots(tid), ensure_ascii=False).encode("utf-8"))
        put("tapahtumat.json", json.dumps(storage.events(tid), ensure_ascii=False).encode("utf-8"))
        raw = test.get("raakadata")
        if raw and Path(raw).exists():
            put("raakadata.csv.gz", Path(raw).read_bytes(), compress=False)
        if with_report and test["tila"] == "valmis" and (test.get("tulos") or {}).get("yhteenveto"):
            try:
                from . import report
                pdf = report.build(storage, tid)
                put("raportti.pdf", pdf.read_bytes(), compress=False)
            except Exception:  # noqa: BLE001
                pass
        z.writestr("mittaus.json", json.dumps(manifest, ensure_ascii=False, indent=1, default=str))
    return name + PAATE, buf.getvalue()


def save_to_folder(storage, tid: int, folder: Path | None = None) -> list[Path]:
    """Tallentaa mittaustiedoston ja raportin kansioon. Palauttaa tallennetut polut."""
    name, data = export(storage, tid)
    if SAVE_HOOK:
        saved = [SAVE_HOOK(name, "application/octet-stream", data)]
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if "raportti.pdf" in z.namelist():
                saved.append(SAVE_HOOK(name[: -len(PAATE)] + ".pdf", "application/pdf", z.read("raportti.pdf")))
        return [Path(str(p)) for p in saved if p]
    folder = Path(folder or storage.settings().get("mittaus_kansio") or default_folder())
    folder.mkdir(parents=True, exist_ok=True)
    out = [folder / name]
    out[0].write_bytes(data)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if "raportti.pdf" in z.namelist():
            pdf = folder / (name[: -len(PAATE)] + ".pdf")
            pdf.write_bytes(z.read("raportti.pdf"))
            out.append(pdf)
    return out


# Mittaustiedoston osien enimmäiskoot purettuna. Pitkänkin mittauksen tiedostot ovat näitä selvästi pienempiä; rajat
# estävät muokatun tiedoston, joka purettuna täyttäisi muistin ja kaataisi ohjelman.
_JSON_ENINTAAN = 400 * 1024 ** 2
_YHTEENSA_ENINTAAN = 2 * 1024 ** 3


def _tarkista_koot(z: zipfile.ZipFile):
    yht = 0
    for i in z.infolist():
        yht += i.file_size
        if i.filename.endswith(".json") and i.file_size > _JSON_ENINTAAN:
            raise ValueError("Mittaustiedosto on vioittunut tai sitä on muutettu.")
    if yht > _YHTEENSA_ENINTAAN:
        raise ValueError("Mittaustiedosto on vioittunut tai sitä on muutettu.")


def inspect(data: bytes) -> dict:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        _tarkista_koot(z)
        m = json.loads(z.read("mittaus.json"))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("Tiedosto ei ole AKVERIn mittaustiedosto.")
    if not isinstance(m, dict) or not isinstance(m.get("mittaus"), dict):
        raise ValueError("Tiedosto ei ole AKVERIn mittaustiedosto.")
    from .yhteensopivuus import VANHA_MUOTO
    if m.get("muoto") not in (MUOTO, VANHA_MUOTO):
        raise ValueError("Tiedosto ei ole AKVERIn mittaustiedosto.")
    if m.get("muoto_versio", 1) > MUOTO_VERSIO:
        raise ValueError("Mittaustiedosto on tehty uudemmalla AKVERI-versiolla. Päivitä AKVERI ja avaa tiedosto uudelleen.")
    for path, digest in (m.get("tiedostot") or {}).items():
        if hashlib.sha256(z.read(path)).hexdigest() != digest:
            raise ValueError("Mittaustiedosto on vioittunut tai sitä on muutettu.")
    return m


def import_file(storage, data: bytes, merkitse: bool = True) -> dict:
    """Avaa mittaustiedoston ohjelmaan. Auto yhdistetään valmistenumeron perusteella.
    Jos sama mittaus on jo ohjelmassa, sitä ei tuoda uudelleen."""
    m = inspect(data)
    z = zipfile.ZipFile(io.BytesIO(data))
    t = m["mittaus"]
    v = m.get("ajoneuvo") or {}

    # Sama mittaus on jo ohjelmassa, jos raakadatan tarkiste täsmää
    if t.get("tarkiste"):
        for old in storage.tests():
            if old.get("tarkiste") == t["tarkiste"]:
                return {"id": old["id"], "uusi": False, "ajoneuvo_id": old["vehicle_id"]}

    existing = storage.find_vehicle_by_vin(v["vin"]) if v.get("vin") else None
    if existing:
        vid = existing["id"]
        new_vehicle = False
    else:
        vid = storage.add_vehicle({k: v.get(k) for k in storage.VEHICLE_FIELDS} | {"opitut": v.get("opitut") or {}})
        new_vehicle = True

    tid = storage.add_test(vid, t["tyyppi"], t.get("mittarilukema"), t.get("mittaaja") or "", t.get("lisatiedot") or "",
                           t.get("riippumaton"))
    raw_path = None
    if "raakadata.csv.gz" in z.namelist():
        raw_path = storage.dir / "raakadata" / f"mittaus_{tid:05d}.csv.gz"
        raw_path.write_bytes(z.read("raakadata.csv.gz"))
    storage.update_test(tid, tila=t.get("tila") or "valmis", aloitettu=t.get("aloitettu"),
                        paattynyt=t.get("paattynyt"), tulos=t.get("tulos") or {},
                        raakadata=str(raw_path) if raw_path else None, tarkiste=t.get("tarkiste"),
                        # Testilupa kulkee tiedoston mukana, jotta raportin QR-koodi ja tarkistus säilyvät.
                        # Rekisteröimätöntä lupaa ei rekisteröidä tällä laitteella: se kuuluu mittauksen tehneen laitteen tilille.
                        lupa=t.get("lupa"), demo=t.get("demo"), lupa_testi=t.get("lupa_testi"), lupa_beta=t.get("lupa_beta"),
                        lupa_tila=("tuotu" if t.get("lupa") and (t.get("lupa_tila") or "varattu") in ("varattu", "peru_odottaa")
                                   else t.get("lupa_tila")))
    cols = ["t", "vaihe", "v", "i", "soc_ui", "soc_avg", "nfp", "ner", "t_min", "t_max",
            "c_min", "c_max", "e_in", "e_out", "ah_in"]
    samples = json.loads(z.read("naytteet.json"))
    storage.add_samples(tid, [tuple(s.get(c) for c in cols) for s in samples])
    for s in json.loads(z.read("kennot.json")):
        storage.add_snapshot(tid, s["t"], s["nimi"], s["data"])
    for e in json.loads(z.read("tapahtumat.json")):
        storage.add_event(tid, e["t"], e["teksti"])
    if merkitse:
        storage.add_event(tid, time.time(), f"Mittaus avattiin tiedostosta (tallennettu versiolla {m.get('ohjelman_versio')})")
    return {"id": tid, "uusi": True, "ajoneuvo_id": vid, "uusi_ajoneuvo": new_vehicle}


# ---------------------------------------------------------------------------------------------------------------------
# Kehitystiedosto: mittaustiedosto ilman tunnisteita akveri.fi:n kehitysaineistoon (vain käyttäjän suostumuksella).
# Pois: valmistenumero kaikkialta (myös raa'oista viesteistä), mittarilukema (pyöristetään tuhansiin km), auton ja
# akun sarjanumerot, rekisterinumero, omistaja, mittaaja, yrityksen tiedot, testiluvan tunnus, raportti-PDF, kuva ja
# kellonajat (ajat sekunteina mittauksen alusta). Jäljelle jää mittausdata, jota tarvitaan ohjelmiston kehittämiseen.
KEHITYS_MUOTO = "akveri-kehitysdata"
_POIS_AVAIMET = {"vin", "sarjanumero", "km", "odometer_km", "battery_odometer_km", "mittarilukema", "tarkiste", "mittaaja",
                 "rekisteri", "omistaja", "lupa", "lisatiedot", "suorittaja", "yritys", "kayttoonotto", "kuva"}
# Viestit, joissa on valmistenumero, mittarilukema tai ohjainlaitteiden tunnisteita
_POIS_TESLA = {0x405, 0x3B6, 0x508, 0x5D8, 0x562}
_POIS_KYSELYT = {"0902", "902", "0904", "904", "0906", "906", "22F190", "22F18C", "22F18A", "22F18B", "22F187",
                 "22F189", "22F191", "22F197", "22F19E", "22F1A0", "22F802", "22B002", "22295A", "22E101", "22B921",
                 "22220E", "2181"}
_VIN = re.compile(rb"[A-HJ-NPR-Z0-9]{17}")
_KM = re.compile(r"\d[\d  ]*(?:[.,]\d+)?\s?km\b")
_MAC = re.compile(r"\b[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\b")     # Bluetooth-lukulaitteen laiteosoite


def _puhdista(x, t0, tunnisteet):
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            if k in _POIS_AVAIMET or k.startswith("yritys_"):
                continue
            if k == "mittarilukema_km" and isinstance(v, (int, float)):
                out[k] = round(v / 1000) * 1000
            else:
                out[k] = _puhdista(v, t0, tunnisteet)
        return out
    if isinstance(x, list):
        return [_puhdista(v, t0, tunnisteet) for v in x]
    if isinstance(x, (int, float)) and not isinstance(x, bool) and 1.5e9 < x < 4e9:
        return round(x - t0, 3)          # kellonaika → sekunteja mittauksen alusta
    if isinstance(x, str):
        for tunniste in tunnisteet:
            if tunniste and tunniste in x:
                x = x.replace(tunniste, "[poistettu]")
        return _MAC.sub("[laite]", _KM.sub("[km]", x))
    return x


def _viesti_kelpaa(tunniste: str, data_hex: str, tunnisteet_b: list[bytes], polled: bool) -> bool:
    try:
        data = bytes.fromhex(data_hex)
    except ValueError:
        return False
    if _VIN.search(data) or any(t and t in data for t in tunnisteet_b):
        return False
    if polled:
        return tunniste.upper() not in _POIS_KYSELYT
    try:
        return int(tunniste, 16) not in _POIS_TESLA
    except ValueError:
        return False


def kehitysversio(storage, tid: int) -> bytes:
    """Mittaus ilman tunnisteita (ks. yllä). Palauttaa zip-paketin sisällön."""
    import gzip  # noqa: PLC0415
    test = storage.test(tid)
    if not test:
        raise ValueError("Mittausta ei löydy.")
    vehicle = storage.vehicle(test["vehicle_id"]) or {}
    samples = storage.samples(tid)
    t0 = (samples[0]["t"] if samples else None) or test.get("aloitettu") or 0
    vin = (vehicle.get("vin") or ((test.get("tulos") or {}).get("ajoneuvo") or {}).get("vin") or "").upper()
    s = storage.settings() if hasattr(storage, "settings") else {}
    tunnisteet = [x for x in {vin, vin[-6:] if len(vin) == 17 else "", vehicle.get("rekisteri") or "",
                              vehicle.get("omistaja") or "", test.get("mittaaja") or "", s.get("mittaaja") or "",
                              s.get("yritys_nimi") or "", test.get("lupa") or ""} if x and len(x) >= 4]
    tunnisteet_b = [t.encode("ascii", "ignore") for t in tunnisteet if t.isascii()]
    if len(vin) == 17:
        # Valmistenumero voi kulkea paloina usean viestin yli: myös viiden merkin pätkä sarjanumerosta poistetaan
        tunnisteet_b += [vin[11:16].encode(), vin[12:17].encode()]
    polled = ((test.get("tulos") or {}).get("ajoneuvo") or {}).get("alusta") not in (None, "m3", "sx")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def put(nimi, obj):
            z.writestr(nimi, json.dumps(_puhdista(obj, t0, tunnisteet), ensure_ascii=False, default=str))
        put("naytteet.json", [{k: v for k, v in n.items() if k != "test_id"} for n in samples])
        put("kennot.json", [{k: v for k, v in n.items() if k != "test_id"} for n in storage.snapshots(tid)])
        put("tapahtumat.json", [{"t": e["t"], "teksti": e["teksti"]} for e in storage.events(tid)
                                if not re.search(r"AK-|Testilupa|@|/|\\|tallennettu", str(e.get("teksti") or ""))])
        raw = test.get("raakadata")
        if raw and Path(raw).exists():
            rivit = []
            with gzip.open(raw, "rt", encoding="ascii", errors="replace") as f:
                for line in f:
                    if line.startswith("#"):
                        rivit.append("# aika;tunniste;data")
                        continue
                    osat = line.rstrip("\n").split(";")
                    if len(osat) != 3:
                        continue
                    try:
                        t = float(osat[0]) - t0
                    except ValueError:
                        continue
                    if _viesti_kelpaa(osat[1], osat[2], tunnisteet_b, polled):
                        rivit.append(f"{t:.3f};{osat[1]};{osat[2]}")
            z.writestr("raakadata.csv.gz", gzip.compress(("\n".join(rivit) + "\n").encode("ascii")),
                       compress_type=zipfile.ZIP_STORED)
        opitut = {k: v for k, v in (vehicle.get("opitut") or {}).items() if k not in ("viimeisin_mittaus",)}
        put("mittaus.json", {"muoto": KEHITYS_MUOTO, "muoto_versio": 1, "ohjelman_versio": VERSIO,
                             "mittaus": {"tyyppi": test.get("tyyppi"), "tila": test.get("tila"),
                                         "kesto_s": (test.get("paattynyt") or t0) - t0, "tulos": test.get("tulos")},
                             "ajoneuvo": {"malli_id": vehicle.get("malli_id"), "vuosimalli": vehicle.get("vuosimalli"),
                                          "opitut": opitut}})
    return buf.getvalue()
