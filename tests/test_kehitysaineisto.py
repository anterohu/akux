"""Kehitysaineisto akveri.fi-palveluun: anonyymit lisätiedot, mittauskäyrä ja hylättyjen viestien määrä."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from akveri.decoder import TeslaDecoder  # noqa: E402
from akveri.krediitit import KAYRA_PISTEET, anonyymi_kayra, anonyymi_tiedot  # noqa: E402


class _Varasto:
    def __init__(self, n):
        self.n = n

    def samples(self, tid):
        return [{"t": 1795952202.0 + 5 * k, "vaihe": "lepo_ajo_alku" if k < 20 else ("ajo" if k < 1900 else "lepo_ajo_loppu"),
                 "v": 395.0 - k * 0.01, "i": 50.0 if 20 <= k < 1900 else 1.0, "soc_avg": 90 - k * 0.03, "soc_ui": 88 - k * 0.03,
                 "t_min": 20.0, "t_max": 22.5, "c_min": 4.1012345, "c_max": 4.1123456, "vin": "LRW3E7FAXLC123456"}
                for k in range(self.n)]


def test_kayra_ilman_tunnisteita_ja_rajattu():
    k = anonyymi_kayra(_Varasto(2000), 1)
    assert len(k["pisteet"]) <= KAYRA_PISTEET + 1
    assert k["pisteet"][0][0] == 0 and k["pisteet"][-1][0] == 5 * 1999
    assert [v[1] for v in k["vaiheet"]] == ["lepo_ajo_alku", "ajo", "lepo_ajo_loppu"]
    assert all(len(p) == 9 for p in k["pisteet"])
    teksti = json.dumps(k)
    assert "LRW3E7" not in teksti and "1795952" not in teksti
    assert anonyymi_kayra(_Varasto(1), 1) is None


def test_lisatiedot_lepo_ja_laatu():
    r = {"ajoneuvo": {"vin": "LRW3E7FAXLC123456", "kemia": "LFP"}, "purku": {"soc_alku": 90.0, "soc_loppu": 20.0,
         "kesto_h": 1.5, "laatu_luokka": "Hyvä"}, "kuorma": {"r_akku_mohm": 61.2}, "bms": {"soh_pct": 92.9},
         "meta": {"merkinnat": {"ajo_loppu": {"tasaantuminen": {"lepo_s": 95.0, "syy": "tasaantunut"}}}}}
    a = anonyymi_tiedot(r)
    assert a["lepo_jalkeen_s"] == 95.0 and a["tasaantuminen_jalkeen"] == "tasaantunut"
    assert a["soc_alku_pct"] == 90.0 and a["purku_laatu"] == "Hyvä" and a["r_akku_mohm"] == 61.2 and a["kunto_bms_pct"] == 92.9
    assert "lepo_ennen_s" not in a and "LRW3E7" not in json.dumps(a)


def test_hylatyt_viestit_lasketaan():
    d = TeslaDecoder()
    hv = bytes.fromhex("BD8D30050000")
    for k in range(5):
        d.feed(k * 0.01, 0x132, hv)
    d.feed(0.1, 0x132, bytes.fromhex("CB8DFF3F"))
    assert d.hylatyt["pituus"] >= 1


# ---------------------------------------------------------------- kehitystiedosto (suostumuksella)
def _mittaus(tmp, vin="LRW3E7FA4LC110444", polled=False):
    import gzip
    import time as _t
    from akveri.storage import Storage
    st = Storage(Path(tmp))
    vid = st.add_vehicle({"vin": vin, "nimi": "Testiauto", "rekisteri": "ABC-123", "omistaja": "Olli Omistaja"})
    tid = st.add_test(vid, "ajotesti", mittarilukema=110306, mittaaja="Matti Mittaaja")
    t0 = _t.time()
    st.add_samples(tid, [(t0 + 5 * k, "ajo", 350.0, 40.0, 60.0, 61.0, 51.1, 30.0, 20.0, 22.0, 3.30, 3.32, 0.0, 1.0, 0.0)
                         for k in range(10)])
    st.add_event(tid, t0, "Testilupa AK-ABCDE-FGHIJ (testitili)")
    st.add_event(tid, t0 + 1, "Vaihe: Ajo")
    st.add_event(tid, t0 + 2, "Mittaustiedosto ja raportti tallennettu: Lataukset/AKVERI")
    vin_hex = vin.encode().hex().upper()
    if polled:
        rivit = [f"{t0 + 1:.3f};220101;FFFDE7FF6A00", f"{t0 + 2:.3f};22F190;{vin_hex}", f"{t0 + 3:.3f};22B002;E000000001B4",
                 f"{t0 + 4:.3f};22F18C;31323334353637383930", f"{t0 + 5:.3f};220105;00{vin[8:17].encode().hex().upper()}"]
    else:
        rivit = [f"{t0 + 1:.3f};132;BD8D30050000", f"{t0 + 2:.3f};405;10{vin_hex[:14]}", f"{t0 + 3:.3f};3B6;12345678",
                 f"{t0 + 4:.3f};2F1;{vin[9:16].encode().hex().upper()}", f"{t0 + 5:.3f};7FF;{vin[-6:].encode().hex()}"]
    raw = Path(tmp) / "raw.csv.gz"
    raw.write_bytes(gzip.compress(("# aika;tunniste;data\n" + "\n".join(rivit) + "\n").encode()))
    tulos = {"ajoneuvo": {"vin": vin, "vin_tiedot": {"vin": vin, "sarjanumero": vin[-6:], "malli": "Model 3"},
                          "mittarilukema_km": 110306.6, "alusta": "hkmc" if polled else "m3", "merkki": "Tesla"},
             "huomiot": [f"Mittarilukema 110 306 km. Auto {vin}."], "tarkiste": "ab" * 32,
             "meta": {"merkinnat": {"ajo_alku": {"t": t0, "km": 110306.6}}, "kayra": [[t0 + 10, 1, 2, 3, 4]]}}
    st.update_test(tid, tila="valmis", tulos=tulos, raakadata=str(raw), lupa="AKABCDEFGHIJ", paattynyt=t0 + 600)
    return st, tid, vin


def _sisalto(data):
    import gzip
    import io
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(data))
    teksti = {}
    for n in z.namelist():
        b = z.read(n)
        teksti[n] = (gzip.decompress(b) if n.endswith(".gz") else b).decode("utf-8")
    return teksti


def test_kehitystiedostosta_poistetaan_tunnisteet(tmp_path):
    from akveri import mittaustiedosto
    for polled in (False, True):
        st, tid, vin = _mittaus(tmp_path / ("k" if polled else "t"), polled=polled)
        t = _sisalto(mittaustiedosto.kehitysversio(st, tid))
        kaikki = "".join(t.values())
        for kielletty in (vin, vin[-6:], vin[11:16].encode().hex().upper(), "ABC-123", "Olli Omistaja", "Matti Mittaaja",
                          "AK-ABCDE", "AKABCDEFGHIJ", "110306", "110 306", "Lataukset", "ab" * 32):
            assert kielletty not in kaikki, (polled, kielletty)
        raw = t["raakadata.csv.gz"].splitlines()
        assert len(raw) == 2, raw                       # otsikko ja yksi mittausviesti; tunnisteviestit pois
        assert float(raw[1].split(";")[0]) < 100        # aika mittauksen alusta, ei kellonaikaa
        m = json.loads(t["mittaus.json"])
        assert m["mittaus"]["tulos"]["ajoneuvo"]["mittarilukema_km"] == 110000
        assert "vin" not in m["mittaus"]["tulos"]["ajoneuvo"] and "km" not in m["mittaus"]["tulos"]["meta"]["merkinnat"]["ajo_alku"]
        assert m["mittaus"]["tulos"]["meta"]["kayra"][0][0] < 100
        assert all(x["t"] < 1e6 for x in json.loads(t["naytteet.json"]))
        assert [e["teksti"] for e in json.loads(t["tapahtumat.json"])] == ["Vaihe: Ajo"]


class _Krediitit:
    def __init__(self):
        self.kutsut = []

    def _kutsu(self, method, polku, body=None, **kw):
        self.kutsut.append((polku, body))
        return {"ok": True}


class _App:
    def __init__(self, st):
        self.storage = st
        self.krediitit = _Krediitit()


def test_suostumus_jono_ja_peruminen(tmp_path):
    from akveri import kehitysdata
    st, tid, _ = _mittaus(tmp_path)
    app = _App(st)
    assert not kehitysdata.tila(app)["ehdot_hyvaksytty"]
    kehitysdata.jonoon(st, tid)
    assert not kehitysdata.odottavia(st), "ilman suostumusta ei lähetetä"
    kehitysdata.aseta_suostumus(app, ehdot=True, kehitysdata=True)
    assert kehitysdata.tila(app)["ehdot_hyvaksytty"] and kehitysdata.tila(app)["kehitysdata"]
    kehitysdata.jonoon(st, tid)
    assert kehitysdata.odottavia(st)
    kehitysdata.laheta(app.krediitit, st)
    assert app.krediitit.kutsut[-1][0] == "/api/v1/kehitystiedosto" and not kehitysdata.odottavia(st)
    body = app.krediitit.kutsut[-1][1]
    assert body["tunnus"] == "AKABCDEFGHIJ" and len(body["sisalto"]) > 100
    # Peruminen: jono tyhjenee ja palvelua pyydetään poistamaan lähetetyt (tili puuttuu → ei kutsua, merkintä pois)
    kehitysdata.jonoon(st, tid)
    st.save_settings({"tili": "T123"})
    kehitysdata.aseta_suostumus(app, kehitysdata=False)
    assert not kehitysdata.odottavia(st)
    assert app.krediitit.kutsut[-1][0] == "/api/v1/kehitystiedosto/poista"
    assert not kehitysdata.tila(app)["poisto_odottaa"]
    # Testitilin mittaus lähetetään aina (kehittäjän omat mittaukset)
    st.update_test(tid, lupa_testi=1)
    kehitysdata.jonoon(st, tid)
    assert kehitysdata.odottavia(st)
