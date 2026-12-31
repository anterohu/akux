"""Kokemusrivi jokaiselle tuetulle mallille tilanteessa, jossa auto ei vastaa (1.0.20). Varmistaa kaikilla alustoilla
ja malleilla: rivillä alustan omat kyselyt (ei toisen merkin viestejä), autosta luetuiksi ei kirjata valitun mallin
kennoja, ja merkki, malli ja alusta tulevat valitusta mallista."""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", tempfile.mkdtemp(prefix="akveri-testi-"))

from akveri import kokemukset, polled, profiles  # noqa: E402
from akveri.decoder import TeslaDecoder, M3_TUNNISTEET, SX_TUNNISTEET  # noqa: E402

TESLA_NIMET = {f"0x{c:03X}" for c in set(M3_TUNNISTEET) | set(SX_TUNNISTEET)}


def _rivi(model):
    pm = polled.for_model(model)
    dec = TeslaDecoder()
    if pm:
        loop, rare = pm.requests_for(model)
        alusta = pm.__name__.rsplit(".", 1)[-1]
        dec.configure(getattr(pm, "ALUSTA", None) or alusta, cells=model.get("sarjakennot") if isinstance(model.get("sarjakennot"), int) else None)
        src = SimpleNamespace(simulated=False, kyselytilasto={}, loop=loop, rare=rare, malli_id=model["id"], info={},
                              port="BLE: OBDII", laitenimi="BLE: OBDII", error="")
    else:
        src = SimpleNamespace(simulated=False, malli_id=model["id"], info={}, port="BLE: OBDII", laitenimi="BLE: OBDII", error="")
    app = SimpleNamespace(source=src, decoder=dec, storage=SimpleNamespace(dir=tempfile.mkdtemp(), vehicle=lambda v: None))
    return pm, kokemukset.kokoa(app, "yhteys", syy="Auto ei vastannut.")


def test_auto_ei_vastaa_kaikki_mallit():
    virheet = []
    mallit = profiles.models()
    assert len(mallit) > 50
    for m in mallit:
        pm, r = _rivi(m)
        nimi = m["id"]
        if not r:
            virheet.append(f"{nimi}: ei riviä")
            continue
        if r["malli_id"] != nimi or not r["merkki"] or not r["malli"]:
            virheet.append(f"{nimi}: malli/merkki puuttuu {r['malli_id']!r} {r['merkki']!r}")
        if r["kennoryhmat_autosta"]:
            virheet.append(f"{nimi}: kennoja autosta {r['kennoryhmat_autosta']} vaikka auto ei vastannut")
        if any(y["vastauksia"] for y in r["kyselyt"].values()):
            virheet.append(f"{nimi}: vastauksia kirjattu")
        if pm:
            if not r["kyselyt"]:
                virheet.append(f"{nimi}: kyselyt puuttuvat")
            vieraat = [k for k in r["kyselyt"] if k.split(" ")[0] in TESLA_NIMET]
            if vieraat:
                virheet.append(f"{nimi}: Teslan viestejä {vieraat[:3]}")
    assert not virheet, "\n".join(virheet[:40]) + f"\n({len(virheet)} virhettä)"


if __name__ == "__main__":
    test_auto_ei_vastaa_kaikki_mallit()
    print("OK")
