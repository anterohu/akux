"""Akunhallinnan tekstit kaikille merkeille (1.0.20): analyysi ei saa puhua Teslasta muun merkin raportissa, ja
käännöksissä merkin genetiivi on oikein (englanti: MG's, ruotsi: MG:s, Kias)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from akveri import kielet, profiles  # noqa: E402
from akveri.analysis import MERKKI_GEN, merkki_gen  # noqa: E402

LAUSEET = ["Akun kapasiteetti on 91,2 % alkuperäisestä ({g} akunhallinnan ilmoittama 70,1 kWh, uutena 77,4 kWh).",
           "{G} akunhallinnan oma arvio 70,1 kWh, mitattu 69,0 kWh, ero 1,6 %.",
           "Ajossa mitattu 69,0 ± 2,0 kWh, {g} akunhallinnan ilmoittama 70,1 kWh."]


def test_jokaisen_tuetun_mallin_merkilla_on_genetiivi():
    puuttuu = sorted({m.get("merkki") for m in profiles.models() if m.get("merkki") not in MERKKI_GEN})
    assert not puuttuu, puuttuu
    for merkki, gen in MERKKI_GEN.items():
        assert merkki_gen({"ajoneuvo": {"merkki": merkki}}) == gen
    assert merkki_gen({"ajoneuvo": {}}) == "auton" and merkki_gen({}, alku=True) == "Auton"


def test_kaannokset_kaikille_merkeille():
    virheet = []
    for merkki, gen in list(MERKKI_GEN.items()) + [(None, "auton")]:
        for lause in LAUSEET:
            x = lause.format(g=gen, G=gen[:1].upper() + gen[1:])
            for kieli in ("en", "sv"):
                out = kielet.t(x, kieli)
                if "akunhallinn" in out or (merkki and merkki != "Tesla" and "Tesla" in out) or (merkki and merkki not in out):
                    virheet.append(f"{kieli} {merkki}: {out}")
    assert not virheet, "\n".join(virheet)
    assert "MG:s" in kielet.t(LAUSEET[2].format(g="MG:n"), "sv")
    assert "BYD's" in kielet.t(LAUSEET[1].format(G="BYD:n"), "en")


def test_kaantamaton_teksti_ei_rikko_merkin_nimea():
    x = "Tätä lausetta ei ole sanastossa, MG:n akunhallinta vastasi."
    assert kielet.t(x, "sv") == x and kielet.t(x, "en") == x


if __name__ == "__main__":
    test_jokaisen_tuetun_mallin_merkilla_on_genetiivi()
    test_kaannokset_kaikille_merkeille()
    test_kaantamaton_teksti_ei_rikko_merkin_nimea()
    print("OK")
