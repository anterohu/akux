"""Mallin tuki: oikeilla autoilla varmistettu tai kokeellinen.

  - mallipohjassa jokaisella mallilla on tuki; tuntematon malli on kokeellinen
  - akveri.fi:n hallinnassa varmistetuiksi merkityt mallit näkyvät varmistettuina ilman uutta versiota
  - kokeellisesta tuesta kerrotaan tuloksen huomioissa, raportissa ja tarkistussivulle lähtevässä yhteenvedossa
  - varmistetun mallin raportissa ei ole kokeellisuusmerkintää

Ajo: python tests/test_mallin_tuki.py
"""
import sys
import tempfile
from pathlib import Path

JUURI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(JUURI))
from akveri import analysis, krediitit as kr, mittaustiedosto, profiles, report  # noqa: E402
from akveri.storage import Storage  # noqa: E402

ESIM = JUURI / "akveri" / "data" / "esimerkit"


def test_mallipohjan_tuki():
    for m in profiles.models():
        assert m.get("tuki") in ("varmistettu", "kokeellinen"), m["id"]
    assert profiles.tuki(None) == "kokeellinen"
    assert profiles.tuki(profiles.get("m3-srplus-2021-lfp")) == "varmistettu"
    assert profiles.tuki(profiles.get("hy-ioniq-38")) == "varmistettu"
    assert profiles.tuki(profiles.get("hy-kona-64")) == "kokeellinen"
    assert profiles.tuki(profiles.get("hy-kona-64"), ["hy-kona-64"]) == "varmistettu"


def test_hallinnan_varmistamat_mallit_tallentuvat():
    with tempfile.TemporaryDirectory() as d:
        st = Storage(Path(d))
        k = kr.Krediitit(st, http=lambda *a: (200, {"vahimmaisversio": "1.0.0", "varmistetutMallit": ["hy-kona-64", "<x>" * 20]}))
        k.versiot()
        assert profiles.varmistetut(st) == ["hy-kona-64"]
        assert profiles.tuki(profiles.get("hy-kona-64"), profiles.varmistetut(st)) == "varmistettu"


def test_kokeellinen_malli_raportissa_ja_yhteenvedossa():
    with tempfile.TemporaryDirectory() as d:
        st = Storage(Path(d))
        mallit = {}
        for f in sorted(ESIM.glob("*.akveri")):
            r = mittaustiedosto.import_file(st, f.read_bytes())
            v = st.vehicle(r["ajoneuvo_id"])
            mallit.setdefault(profiles.tuki(profiles.get(v.get("malli_id"))), r["id"])
        assert "kokeellinen" in mallit and "varmistettu" in mallit, mallit
        k = kr.Krediitit(st, http=lambda *a: (200, {}))
        for tuki, tid in mallit.items():
            res = analysis.reanalyze(st, tid)
            assert res["ajoneuvo"]["tuki"] == tuki
            onko = analysis.KOKEELLINEN_HUOMIO in res["huomiot"]
            assert onko == (tuki == "kokeellinen"), tuki
            assert k.yhteenveto(st.test(tid))["mallin_tuki"] == tuki
            from pypdf import PdfReader
            teksti = "".join(p.extract_text() for p in PdfReader(str(report.build(st, tid))).pages[:2])
            assert ("Kokeellinen, ks. huomiot" in teksti) == (tuki == "kokeellinen"), tuki


if __name__ == "__main__":
    test_mallipohjan_tuki()
    test_hallinnan_varmistamat_mallit_tallentuvat()
    test_kokeellinen_malli_raportissa_ja_yhteenvedossa()
    print("ok")
