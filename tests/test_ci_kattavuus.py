"""Jokainen testitiedosto ajetaan julkaisun automaattitesteissä (.github/workflows/ci.yml).

Testi, jota CI ei aja, voi rikkoutua huomaamatta. Ajo: python tests/test_ci_kattavuus.py
"""
from pathlib import Path

JUURI = Path(__file__).resolve().parents[1]


def test_kaikki_testit_ajetaan_julkaisussa():
    ci = (JUURI / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    puuttuu = [p.name for p in sorted((JUURI / "tests").glob("test_*.py")) if p.name not in ci]
    assert not puuttuu, "Testit puuttuvat julkaisun testeistä (ci.yml): " + ", ".join(puuttuu)


if __name__ == "__main__":
    test_kaikki_testit_ajetaan_julkaisussa()
    print("ok")
