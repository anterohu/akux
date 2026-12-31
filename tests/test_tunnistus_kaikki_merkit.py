"""Automaattinen tunnistus kattaa kaikki merkit samanarvoisesti (1.0.20): Tesla tunnistetaan kuuntelemalla (ei
lähetetä mitään), muut merkit lukukyselyillä. Valikossa ei ole Teslalle erillistä asemaa."""
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from akveri import tunnistus, sources  # noqa: E402
from akveri.decoder import M3_TUNNISTEET, SX_TUNNISTEET  # noqa: E402


class Kuuntelija:
    viestit: list = []

    def __init__(self, port, baud=None, laitenimi=None, **kw):
        self.status, self.error, self.running = "", None, True
        self.lahetetty = []

    def start(self, cb):
        def aja():
            self.status = "Kuunnellaan väylää"
            for _ in range(5):
                for cid in Kuuntelija.viestit:
                    cb(time.time(), cid, b"\0" * 8)
                time.sleep(0.05)
        threading.Thread(target=aja, daemon=True).start()

    def stop(self):
        self.running = False


def _kuuntele(viestit, monkeypatch):
    Kuuntelija.viestit = viestit
    monkeypatch.setattr(sources, "ObdLinkSource", Kuuntelija)
    return tunnistus.kuuntele_tesla("X", kesto_s=0.6)


def test_model3_ja_sx_tunnistetaan_kuuntelemalla(monkeypatch):
    assert _kuuntele(M3_TUNNISTEET[:4], monkeypatch)["tesla"]
    assert _kuuntele(SX_TUNNISTEET[:4], monkeypatch)["tesla"]


def test_muu_auto_tai_hiljainen_vayla_ei_ole_tesla(monkeypatch):
    assert not _kuuntele([], monkeypatch)["tesla"]
    assert not _kuuntele([0x7E8, 0x5A1, 0x3B0], monkeypatch)["tesla"]
    assert not _kuuntele(M3_TUNNISTEET[:2], monkeypatch)["tesla"], "kaksi satunnaista tunnistetta ei riitä"


def test_valikossa_kaikki_merkit_samanarvoisina():
    js = (Path(__file__).resolve().parents[1] / "akveri" / "web" / "app.js").read_text(encoding="utf-8")
    assert "muut kuin Tesla" not in js and '<option value="auto">Tunnista auto automaattisesti</option>' in js
    assert 'concat(["Tesla"])' in js and "localeCompare" in js


if __name__ == "__main__":
    print("aja pytestillä")
