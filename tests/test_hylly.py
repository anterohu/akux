"""Myynti hyllyllä: käyttöohjeessa ja sovelluksen teksteissä ei puhuta krediiteistä, ostoista, hinnoista eikä
hyvityksistä millään kielellä. Kun myynti otetaan käyttöön, ohje on ennallaan."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from akveri import docs, kielet  # noqa: E402

KIELLETYT = re.compile(r"krediit|credit|kredit|hyvity|refund|återbet|\bosto|\bostaa\b|ostetaan|purchas|maksu|maksetaan|"
                       r"\bhinta|hinnat|\bprice|\bpris\b|priser|maksuton|free of charge|kostnadsfri|kirjanpito|bokför|accounting",
                       re.IGNORECASE)


def _tekstit(osiot):
    for o in osiot:
        yield o["otsikko"]
        for _laji, body in o["osat"]:
            yield from (body if isinstance(body, list) else [body])


def test_ohje_hyllyllä_ilman_myyntiä_kaikilla_kielillä():
    for alusta in ("android", "windows"):
        for kieli in ("fi", "en", "sv"):
            for x in _tekstit(docs.osiot(alusta, hylly=True)):
                y = re.sub(r"<[^>]+>", "", kielet.t_html(x, kieli))
                assert not KIELLETYT.search(y), (alusta, kieli, y)


def test_jokainen_hyllykorvaus_löytyy_ohjeesta():
    kaikki = [x for a in ("android", "windows") for x in _tekstit(docs.osiot(a))]
    for k in docs.HYLLY_KOKONAISET:
        assert k in kaikki, k
    for mista, _ in docs.HYLLY_OSAT:
        assert any(mista in x for x in kaikki), mista
    assert any(docs.HYLLY_OTSIKOT.get(x) for x in kaikki)


def test_myynti_käytössä_ohje_ennallaan():
    teksti = " ".join(_tekstit(docs.osiot("android")))
    assert "Krediitit veloitetaan" in teksti and "hyvityspyyntö" in teksti
