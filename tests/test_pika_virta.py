"""Pikatarkastuksen lepovirta kaikilla merkeillä, joille pikatarkastus tehdään (versio 1.0.2).

Lepo on akun virta alle 3 A kuten muissa mittauksissa. Teslalla virta laskee aina lepotasolle, kun ilmastointi
sammutetaan, joten vaatimus on aina 3 A, ja jos virta ei laske kahdessa minuutissa, käyttäjälle kerrotaan akun
lämmityksestä tai jäähdytyksestä. Merkeillä, joiden akunhallinta vastaa vain auton ollessa päällä (Leaf, ID.3, MG4),
tarkastus tehdään minuutin jälkeen enintään 10 A:n kuormassa, ja kuorma kerrotaan raportin huomioissa.

Ajo: python tests/test_pika_virta.py [auto ...]
"""
import os
import sys
import tempfile as _tf
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", _tf.mkdtemp(prefix="akveri-testi-"))

from akveri.simulator import ESITTELYAUTOT  # noqa: E402
from test_autot_ja_kemiat import _sim, _start  # noqa: E402
from test_testityypit import _app, wait_until  # noqa: E402

TESLAT = ["m3-lfp", "ms-85"]
KYSELY = ["leaf-40", "id3-58", "mg4-64"]
ACCEL = 20
KUORMA_HUOMIO = "Akun virta ei laskenut lepotasolle"


def _aja(car, tmp, lepo_a, muutos=None, katkaise=None):
    """Pikatarkastus pysäköidyn auton virralla lepo_a. muutos=(s, A): virta muuttuu s sekunnin kohdalla (esim.
    ilmastointi sammutetaan). katkaise(tila) -> True lopettaa mittauksen (tilanne todettu). Palauttaa tiedot."""
    app = _app(tmp)
    src = _sim(car, soc=0.6, accel=ACCEL)
    src.lepo_a = lepo_a
    tid = _start(app, src, "pikatarkastus")
    r = app.recorder
    nahty = []
    tarkistukset = []

    def seuraa():
        if muutos and r.t_start is not None and app.source.now() - r.t_start >= muutos[0]:
            src.lepo_a = muutos[1]
        m = r.progress() or {}
        if m.get("pika_virta"):
            nahty.append(dict(m["pika_virta"]))
        tarkistukset[:] = [c for c in m.get("tarkistukset") or [] if c.get("nimi") == "Akun virta"]
        if katkaise and katkaise(nahty):
            return True
        return not r.active
    assert wait_until(seuraa, 900 / ACCEL * 3, 0.05), f"{car}: tarkastus ei päättynyt ({r.vaihe})"
    tulos = None
    if r.active:
        r.cancel()
    else:
        assert wait_until(lambda: (app.storage.test(tid) or {}).get("tulos"), 30)
        tulos = app.storage.test(tid)["tulos"]
    marks = dict(r.marks)
    app.disconnect()
    return {"nahty": nahty, "tulos": tulos, "marks": marks, "tarkistus": tarkistukset}


def _huomiot(tulos):
    return " ".join((tulos or {}).get("huomiot") or [])


def tarkista(car, juuri):
    nimi = ESITTELYAUTOT[car]["nimi"]
    tesla = car in TESLAT
    with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
        a = _aja(car, tmp, 0.35)
    assert a["tulos"] and not a["marks"].get("pika_kuorma_a"), f"{nimi}: levossa kuormamerkintä"
    assert KUORMA_HUOMIO not in _huomiot(a["tulos"]), nimi
    assert a["tulos"].get("kennot"), f"{nimi}: kennoryhmiä ei arvioitu levossa"
    with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
        b = _aja(car, tmp, 6.0, katkaise=(lambda n: any(x.get("lampohallinta") for x in n)) if tesla else None)
    if tesla:
        assert b["nahty"] and b["nahty"][0]["raja"] == 3.0 and b["nahty"][0]["vara_s"] is None, f"{nimi}: {b['nahty'][:1]}"
        assert any(x.get("lampohallinta") for x in b["nahty"]), f"{nimi}: lämmitysilmoitus puuttuu"
        assert not b["marks"].get("pika_kuorma_a"), f"{nimi}: Teslalle ei tehdä kuormassa"
    else:
        assert b["nahty"] and b["nahty"][0]["vara_s"] is not None, f"{nimi}: varajärjestelyä ei kerrottu"
        assert 5.0 <= (b["marks"].get("pika_kuorma_a") or 0) <= 7.0, f"{nimi}: {b['marks'].get('pika_kuorma_a')}"
        assert KUORMA_HUOMIO in _huomiot(b["tulos"]), f"{nimi}: kuorma ei näy huomioissa"
        assert b["tulos"].get("kennot"), f"{nimi}: kennoryhmiä ei arvioitu kuormassa"
        with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
            c = _aja(car, tmp, 15.0, katkaise=lambda n: any(x.get("kuormassa") for x in n))
        k = [x for x in c["nahty"] if x.get("kuormassa")]
        assert k and k[-1]["raja"] == 10.0, f"{nimi}: yli 10 A:n virtaa ei kerrottu ({c['nahty'][-1:]})"
    # Ilmastointi sammutetaan kesken: tarkastus valmistuu levossa ilman kuormamerkintää (myös Teslalla)
    with _tf.TemporaryDirectory(dir=juuri, ignore_cleanup_errors=True) as tmp:
        d = _aja(car, tmp, 6.0, muutos=(30, 0.35))
    assert d["tulos"] and d["tulos"].get("kennot"), f"{nimi}: ei valmistunut, kun virta laski"
    if tesla:
        assert not d["marks"].get("pika_kuorma_a"), nimi
    print(f"   {nimi}: lepo, 6 A, {'lämmitysilmoitus' if tesla else 'kuorma ja 15 A'}, ilmastointi pois kesken – OK")


def test_pika_lepovirta_kaikilla_merkeilla(tmp_path):
    for car in TESLAT + KYSELY:
        tarkista(car, str(tmp_path))


if __name__ == "__main__":
    autot = sys.argv[1:] or TESLAT + KYSELY
    with _tf.TemporaryDirectory() as juuri:
        for c in autot:
            t0 = time.time()
            tarkista(c, juuri)
            print(f"   ({time.time() - t0:.0f} s)")
    print("OK")
