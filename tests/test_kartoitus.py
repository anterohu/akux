"""Auton kartoitus (1.0.19): vain lukukyselyt, ohjainlaitteiden haku, tunnisteiden kartoitus, ei tunnisteita
kehitysaineistossa ja käyttäjän antamat auton tiedot."""
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AKVERI_MITTAUSKANSIO", tempfile.mkdtemp(prefix="akveri-testi-"))

from akveri import kartoitus  # noqa: E402

VIN = "LGXCE4CB0P0012345"
# Kuviteltu auto: akunhallinta 7E7 (vastaa tunnisteisiin 0005 ja 0008, kieltää F190), moottorinohjain 7E0
VASTAUKSET = {("7E7", "220005"): bytes([60]), ("7E7", "220008"): (403).to_bytes(2, "little"),
              ("7E0", "22F190"): VIN.encode(), ("7DF", "0902"): b"\x01" + VIN.encode(), ("7DF", "015B"): bytes([150])}
KIELLOT = {("7E7", "22F190"): 0x31, ("7E7", "220006"): 0x33}


class Lahde:
    """Simuloitu lukulaite: käy kyselylistaa läpi kuten PolledSource ja kirjaa jokaisen lähetetyn komennon."""
    def __init__(self):
        self.loop, self.rx, self.kyselytilasto, self.info = [], {}, {}, {"sovitin": "OBDLink EX", "yhteystapa": "usb"}
        self.error, self.running, self.lahetetyt = None, False, []
        self._stop = threading.Event()

    def start(self, cb):
        self.running = True

        def aja():
            while not self._stop.is_set():
                for hdr, cmd, cid in list(self.loop):
                    if self._stop.is_set():
                        break
                    self.lahetetyt.append(cmd)
                    t = self.kyselytilasto.setdefault(cid, [0, 0, 0, None])
                    d = VASTAUKSET.get((hdr, cmd))
                    if d is not None:
                        t[0] += 1; t[2] = len(d); cb(0.0, cid, d)
                    else:
                        t[1] += 1
                        if (hdr, cmd) in KIELLOT:
                            t[3] = KIELLOT[(hdr, cmd)]
                time.sleep(0.001)
        threading.Thread(target=aja, daemon=True).start()

    def stop(self):
        self._stop.set(); self.running = False


def test_vain_lukukyselyt_sallitaan():
    for c in ("22F190", "220101", "0100", "015B", "0902"):
        assert kartoitus._turvallinen(c)
    for c in ("1003", "1101", "2E0101AA", "3101FF00", "2701", "3E00", "1902", "14FFFFFF", "2F0101", "22", "22F1", "0101AA", "0904"):
        assert not kartoitus._turvallinen(c), c


def test_kartoitus_loytaa_ohjainlaitteet_ja_tunnisteet_ilman_tunnisteita():
    src = Lahde()
    k = kartoitus.Kartoitus("COM9", lahde=src, kesto_s=60)
    k._aja()
    assert k.valmis and k.virhe is None, k.virhe
    # Vain sallittuja komentoja lähetettiin
    assert src.lahetetyt and all(kartoitus._turvallinen(c) for c in src.lahetetyt)
    # 7E7 kieltävästi vastannut F190:aan: ohjainlaite on olemassa ja kartoitetaan ensin (akunhallinta)
    assert k.ohjainlaitteet[:2] == ["7E7", "7E0"], k.ohjainlaitteet
    assert k.vin == VIN
    r = k.kokemus({"merkki": "BYD", "malli": "Atto 3", "vuosimalli": 2023, "akku_kwh": 60.48, "soc_naytto": 60,
                   "lisatiedot": "Ajettu talvella"})
    assert r["tila"] == "kartoitus" and r["vin_alku"] == VIN[:8] and VIN not in json.dumps(r)
    assert r["kyselyt"]["7E7 220005"]["nayte"] == "3C" and r["kyselyt"]["7E7 220008"]["nayte"] == "9301"
    assert r["kyselyt"]["7E7 220006"]["kielto"] == 0x33
    assert "7E7 22F190" not in r["kyselyt"] or "nayte" not in r["kyselyt"]["7E7 22F190"]
    assert "7E0 22F190" in r["kyselyt"] and "nayte" not in r["kyselyt"]["7E0 22F190"], "tunnistetiedot eivät tallennu"
    assert r["kyselyt"]["7DF 015B"]["nayte"] == "96"
    assert r["merkki"] == "BYD" and r["vuosimalli"] == 2023 and r["kayttajan_tiedot"]["akku_kwh"] == 60.48
    assert r["sovitin"] == "OBDLink EX" and r["yhteystapa"] == "usb"


def test_kesto_on_rajattu():
    src = Lahde()
    k = kartoitus.Kartoitus("COM9", lahde=src, kesto_s=1.0)
    t0 = time.time()
    k._aja()
    assert time.time() - t0 < 6 and k.valmis


def test_sovellus_tallentaa_kartoituksen_kehitykseen():
    from akveri.app import App
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        app = App(tmp)
        app.aloita_kartoitus("COM9", lahde=Lahde())
        app.kartoitus.kesto_s = 30
        end = time.time() + 60
        while not app.kartoitus.valmis and time.time() < end:
            time.sleep(0.1)
        assert app.kartoitus.valmis
        assert app.kartoituksen_tiedot({"merkki": "BYD", "malli": "Atto 3", "vuosimalli": "2023", "akku_kwh": "60,48"})
        assert not app.kartoituksen_tiedot({"merkki": "x"}), "tallennetaan kerran"
        tiedostot = list((Path(tmp) / "kokemukset").glob("*.json"))
        assert len(tiedostot) == 1
        r = json.loads(tiedostot[0].read_text(encoding="utf-8"))
        assert r["tila"] == "kartoitus" and r["kayttajan_tiedot"]["akku_kwh"] == 60.48 and r["vuosimalli"] == 2023
