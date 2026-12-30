"""Tuetut mallit -raportti ja tarkastusraportti palvelinpaketissa ovat ajan tasalla ohjelman tietojen kanssa.

Jos testi epäonnistuu, aja: python tools/tuetut_mallit.py (päivittää palvelin/raportit/)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import tuetut_mallit  # noqa: E402

from akveri import profiles  # noqa: E402


def test_raportit_ajan_tasalla():
    assert tuetut_mallit.ajan_tasalla(), "Aja python tools/tuetut_mallit.py"


def test_raportissa_jokainen_malli_ja_alusta():
    teksti = tuetut_mallit.kokoa()
    for m in profiles.models():
        assert f"| {m['nimi']} |" in teksti, m["id"]
    for otsikko in ("Hyundai ja Kia", "Nissan Leaf", "Volkswagen-konsernin MEB", "MG", "Nissan Ariya",
                    "Stellantis e-CMP", "Tesla (kaikki mallit)"):
        assert f"### {otsikko}" in teksti
    assert "Ei tehdä – Pikatarkastus" in teksti and "Ei tehdä – Itsepurkaustesti" in teksti
