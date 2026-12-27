"""Tietoturva: muut ohjelmat ja nettisivut eivät pääse käyttämään AKVERIa, eivätkä muokatut tiedostot pääse ohjelmaan.

  - paikallinen ohjelma vastaa vain istuntoavaimella (oma ikkuna evästeellä, sovelluksen osat otsakkeella)
  - toisen sivuston lähettämä pyyntö hylätään, vaikka se tulisi samasta koneesta
  - ilman avainta näkyy vain ohjelman nimi ja versio
  - raakadatan lataus vain testitileillä
  - mittaustiedoston ja pyyntöjen kokorajat, muokattu varmuuskopio ei kirjoita muualle kuin datakansioon
  - PDF-raportti näyttää käyttäjän tekstit tekstinä (ei kuvia, linkkejä eikä muotoiluja)

Ajo: python tests/test_tietoturva.py
"""
import http.client
import io
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

JUURI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(JUURI))
os.environ.setdefault("AKVERI_PALVELU", "http://127.0.0.1:9")    # ei yhteyttä oikeaan palveluun
from akveri import istunto, maintenance, mittaustiedosto  # noqa: E402
from akveri.app import App  # noqa: E402
from akveri.server import Api, make_handler  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402


def _palvelin(tmp, istunnolla=True):
    app = App(data_dir=tmp)
    api = Api(app)
    if istunnolla:
        api.istunto = istunto.lue_tai_luo(app.storage.dir)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(api))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return app, api, srv, srv.server_address[1]


def _pyynto(port, polku, method="GET", otsakkeet=None, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request(method, polku, body=body, headers=otsakkeet or {})
    r = c.getresponse()
    data = r.read()
    return r.status, dict(r.getheaders()), data


def test_istuntoavain_vaaditaan():
    with tempfile.TemporaryDirectory() as tmp:
        app, api, srv, port = _palvelin(tmp)
        try:
            avain = api.istunto
            assert len(avain) >= 40
            assert istunto.lue(app.storage.dir) == avain, "avain ei säily datakansiossa"
            # Ilman avainta: ei tietoja eikä käskyjä
            for polku, method in (("/api/tila", "GET"), ("/api/asetukset", "GET"), ("/api/mittaukset", "GET"),
                                  ("/api/krediitit", "GET"), ("/api/mittaukset/1/raportti.pdf", "GET")):
                assert _pyynto(port, polku, method)[0] == 401, polku
            st, _, _ = _pyynto(port, "/api/asetukset", "POST", {"Content-Type": "text/plain"}, b'{"yritys_nimi":"X"}')
            assert st == 401
            assert _pyynto(port, "/api/tietosuoja/poista-tili", "POST", {"Content-Type": "application/json"}, b"{}")[0] == 401
            assert _pyynto(port, "/")[0] == 403
            # Väärä avain ei kelpaa
            assert _pyynto(port, "/api/tila", otsakkeet={"Cookie": f"{istunto.EVASTE}=vaara"})[0] == 401
            assert _pyynto(port, "/api/tila", otsakkeet={istunto.OTSAKE: avain[:-1] + "x"})[0] == 401
            # Ohjelman tunnistus toimii ilman avainta, mutta kertoo vain nimen ja version
            st, _, data = _pyynto(port, "/api/tietoja")
            assert st == 200 and set(json.loads(data)) == {"nimi", "versio"}
            # Oma ikkuna: avain osoitteessa → eväste (SameSite=Strict, HttpOnly) ja siisti osoite
            st, h, _ = _pyynto(port, f"/?istunto={avain}")
            assert st == 302 and h["Location"] == "/"
            assert "SameSite=Strict" in h["Set-Cookie"] and "HttpOnly" in h["Set-Cookie"]
            ev = {"Cookie": h["Set-Cookie"].split(";")[0]}
            assert _pyynto(port, "/", otsakkeet=ev)[0] == 200
            assert _pyynto(port, "/api/tila", otsakkeet=ev)[0] == 200
            assert _pyynto(port, "/api/tila", otsakkeet={istunto.OTSAKE: avain})[0] == 200
            st, _, data = _pyynto(port, "/api/tietoja", otsakkeet=ev)
            assert "datakansio" in json.loads(data)
            # Toisen sivuston pyyntö hylätään, vaikka evästekin tulisi mukana (sama kone, eri portti)
            vieras = dict(ev, Origin="http://127.0.0.1:9999", Host=f"127.0.0.1:{port}")
            st, _, _ = _pyynto(port, "/api/asetukset", "POST", dict(vieras, **{"Content-Type": "application/json"}), b'{"yritys_nimi":"X"}')
            assert st == 403
            assert app.settings.get("yritys_nimi") != "X"
            oma = dict(ev, Origin=f"http://127.0.0.1:{port}", Host=f"127.0.0.1:{port}")
            st, _, _ = _pyynto(port, "/api/asetukset", "POST", dict(oma, **{"Content-Type": "application/json"}), b'{"yritys_nimi":"Oma Oy"}')
            assert st == 200 and app.settings.get("yritys_nimi") == "Oma Oy"
            # DNS rebinding: verkkotunnus ohjattu tähän koneeseen → hylätään, vaikka avainkin olisi mukana
            assert _pyynto(port, "/api/tila", otsakkeet=dict(ev, Host=f"hyokkaaja.example:{port}"))[0] == 403
            assert _pyynto(port, "/api/tietoja", otsakkeet={"Host": f"127.0.0.1.nip.io:{port}"})[0] == 403
            assert _pyynto(port, "/api/tila", otsakkeet=dict(ev, Host=f"localhost:{port}"))[0] == 200
            # Puhelin samassa verkossa: suojakoodia ei voi arvata osoitteessa eikä evästeessä
            from akveri import server as palvelinmoduuli
            api.key = "12345678"
            palvelinmoduuli._VAARAT_KOODIT.clear()
            vieras_ip = "192.0.2.10"
            for i in range(20):
                palvelinmoduuli._vaara_koodi(vieras_ip)
            assert palvelinmoduuli._koodi_lukittu(vieras_ip)
            assert not palvelinmoduuli._koodi_lukittu("192.0.2.11")
            palvelinmoduuli._VAARAT_KOODIT.clear()
            # Paikallinen kone ei lukitu, ja oikea eväste toimii edelleen
            assert _pyynto(port, "/api/tila", otsakkeet=ev)[0] == 200
            api.key = None
            # Polku ei johda käyttöliittymän kansion ulkopuolelle (vain index.html palautetaan)
            for polku in ("/../server.py", "/../../akveri/krediitit.py", "/..%2fserver.py", "/fonts/../../server.py"):
                st, _, data = _pyynto(port, polku, otsakkeet=ev)
                assert not data.startswith(b'"""') and b"from __future__" not in data, polku
                assert st == 404 or data == (JUURI / "akveri" / "web" / "index.html").read_bytes(), polku
            # Liian suuri pyyntö hylätään lukematta
            st, _, _ = _pyynto(port, "/api/asetukset", "POST", dict(ev, **{"Content-Type": "application/json", "Content-Length": str(50 * 1024 ** 2)}), b"{}")
            assert st == 413
        finally:
            srv.shutdown()
            app.disconnect()


def test_raakadata_vain_testitileille():
    # CI ajaa testit esittelytilassa (AKVERI_ESITTELY=1), joka sallii raakadatan: tässä testataan tavallinen asiakas
    vanha = os.environ.pop("AKVERI_ESITTELY", None)
    try:
        _raakadata_vain_testitileille()
    finally:
        if vanha is not None:
            os.environ["AKVERI_ESITTELY"] = vanha


def _raakadata_vain_testitileille():
    with tempfile.TemporaryDirectory() as tmp:
        app, api, srv, port = _palvelin(tmp)
        try:
            esim = sorted((JUURI / "akveri" / "data" / "esimerkit").glob("*pikatarkastus.akveri"))[0]
            r = mittaustiedosto.import_file(app.storage, esim.read_bytes())
            h = {istunto.OTSAKE: api.istunto}
            app.storage.save_settings({"esittely": False})
            st, _, _ = _pyynto(port, f"/api/mittaukset/{r['id']}/raakadata.csv.gz", otsakkeet=h)
            assert st == 403, st
            assert _pyynto(port, f"/api/mittaukset/{r['id']}/tiedosto.akveri", otsakkeet=h)[0] == 200
            # Esittelytila kaikille ei avaa raakadataa: se on testitilin oikeus
            app.storage.save_settings({"esittely": True, "testitili": False})
            assert _pyynto(port, f"/api/mittaukset/{r['id']}/raakadata.csv.gz", otsakkeet=h)[0] == 403
            app.storage.save_settings({"esittely": True, "testitili": True})
            assert _pyynto(port, f"/api/mittaukset/{r['id']}/raakadata.csv.gz", otsakkeet=h)[0] == 200
        finally:
            srv.shutdown()
            app.disconnect()


def _zip(osat):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nimi, data in osat.items():
            z.writestr(nimi, data)
    return buf.getvalue()


def test_muokatut_tiedostot():
    with tempfile.TemporaryDirectory() as tmp:
        app = App(data_dir=tmp)
        try:
            # Purettuna valtava tiedosto (pakkaus täyttäisi muistin) hylätään ennen purkamista
            pommi = _zip({"mittaus.json": b'{"muoto": "x"}', "naytteet.json": b" " * (401 * 1024 ** 2)})
            for virhe_data in (pommi, b"roskaa", _zip({"mittaus.json": b"[]"}), _zip({"mittaus.json": b"\xff\xfe"})):
                try:
                    mittaustiedosto.import_file(app.storage, virhe_data)
                    raise AssertionError("muokattu tiedosto hyväksyttiin")
                except ValueError:
                    pass
            # Varmuuskopio: vain varmuuskopioon kuuluvat tiedostot ja vain datakansioon
            app.storage.save_settings({"yritys_nimi": "Ennen"})
            oikea = maintenance.backup(app.storage).read_bytes()
            z = zipfile.ZipFile(io.BytesIO(oikea))
            osat = {n: z.read(n) for n in z.namelist()}
            ulkopuolelle = Path(tmp).parent / f"akveri_ulkopuolella_{int(time.time())}.txt"
            osat.update({"../" + ulkopuolelle.name: b"x", "istunto.avain": b"tunnettu-avain-" * 4,
                         "raakadata/../../ohi.txt": b"x", "C:/Windows/ohi.txt": b"x", "raportit/x.exe": b"MZ"})
            avain_ennen = istunto.lue_tai_luo(app.storage.dir)
            maintenance.restore(app.storage, _zip(osat))
            assert not ulkopuolelle.exists()
            assert not (Path(tmp).parent / "ohi.txt").exists()
            assert not (app.storage.dir / "raportit" / "x.exe").exists()
            assert istunto.lue(app.storage.dir) == avain_ennen, "varmuuskopio korvasi istuntoavaimen"
        finally:
            app.disconnect()


def test_pdf_nayttaa_kayttajan_tekstit_tekstina():
    from akveri.report import P
    for teksti, odotus in (("Autokauppa A&B Oy", "Autokauppa A&B Oy"), ("Matti <Testaaja>", "Matti <Testaaja>"),
                           ('<img src="/etc/passwd"/>', '<img src="/etc/passwd"/>'),
                           ('<a href="https://esimerkki.invalid">linkki</a>', '<a href="https://esimerkki.invalid">linkki</a>'),
                           ("Nimi <b> rikki", "Nimi <b> rikki"), ("<b>Kunto</b> hyvä", "Kunto hyvä")):
        p = P(teksti)
        p.wrap(400, 200)
        assert p.getPlainText() == odotus, (teksti, p.getPlainText())


if __name__ == "__main__":
    for nimi, f in list(globals().items()):
        if nimi.startswith("test_") and callable(f):
            f()
            print("OK", nimi)
