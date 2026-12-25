"""Paikallisen käyttöliittymän istuntoavain.

Käyttöliittymä ja mittausmoottori keskustelevat koneen sisäisen osoitteen (127.0.0.1) kautta. Osoitteeseen voivat ottaa
yhteyttä myös muut samalla laitteella toimivat ohjelmat ja selaimessa avatut nettisivut. Siksi jokainen pyyntö vaatii
asennuskohtaisen salaisen avaimen: AKVERIn oma ikkuna saa sen evästeenä (SameSite=Strict, ei lähde muiden sivujen
pyynnöissä) ja sovelluksen omat osat otsakkeena. Avain säilyy asennuksen datakansiossa, joten ohjelman uudelleenkäynnistys
ei katkaise avointa ikkunaa.
"""
from __future__ import annotations

import hmac
import os
import secrets
from pathlib import Path

TIEDOSTO = "istunto.avain"
EVASTE = "akveri_istunto"
OTSAKE = "X-AKVERI-Istunto"


def lue_tai_luo(kansio: Path) -> str:
    p = Path(kansio) / TIEDOSTO
    try:
        avain = p.read_text(encoding="ascii").strip()
        if len(avain) >= 32:
            return avain
    except OSError:
        pass
    avain = secrets.token_urlsafe(32)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(avain, encoding="ascii")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, p)
    return avain


def lue(kansio: Path | None = None) -> str:
    """Toinen prosessi (Windows-käynnistin) lukee käynnissä olevan ohjelman avaimen."""
    if kansio is None:
        from .storage import default_data_dir  # noqa: PLC0415
        kansio = default_data_dir()
    try:
        return (Path(kansio) / TIEDOSTO).read_text(encoding="ascii").strip()
    except OSError:
        return ""


def sama(a: str, b: str) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())
