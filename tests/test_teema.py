"""Vaalea ja tumma tila: valinta asetuksissa, sama tumma paletti järjestelmän tilalle ja valitulle tummalle tilalle,
Android-sovelluksen palkit ja järjestelmän tumma tila."""
import re
from pathlib import Path

JUURI = Path(__file__).resolve().parents[1]
WEB = JUURI / "akveri" / "web"
ANDROID = JUURI / "android" / "app" / "src" / "main"


def _muuttujat(lohko: str) -> dict:
    return dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", lohko))


def test_tumma_paletti_sama_valinnalla_ja_jarjestelmalla():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    valittu = re.search(r':root\[data-teema="tumma"\]\s*\{([^}]*)\}', css).group(1)
    jarj = re.search(r'@media \(prefers-color-scheme: dark\)\s*\{\s*:root:not\(\[data-teema="vaalea"\]\)'
                     r':not\(\[data-teema="tumma"\]\)\s*\{([^}]*)\}', css).group(1)
    assert _muuttujat(valittu) == _muuttujat(jarj) and len(_muuttujat(valittu)) >= 15
    vaalea = re.search(r":root\s*\{([^}]*)\}", css).group(1)
    # Jokaisella vaalean tilan värillä on tumma vastine
    puuttuu = set(_muuttujat(vaalea)) - set(_muuttujat(valittu)) - {"--radius"}
    assert not puuttuu, puuttuu
    assert "color-scheme: dark" in valittu


def test_teeman_valinta_ja_kaynnistys():
    kaannos = (WEB / "kaannos.js").read_text(encoding="utf-8")
    app = (WEB / "app.js").read_text(encoding="utf-8")
    html = (WEB / "index.html").read_text(encoding="utf-8")
    # Teema asetetaan ennen sovelluksen piirtoa (kaannos.js ladataan ennen app.js:ää)
    assert html.index("kaannos.js") < html.index("app.js")
    assert "asetaTeema();" in kaannos and "akveri-teema" in kaannos
    assert "akveriJarjestelmanTeemaMuuttui" in kaannos and 'addEventListener("change"' in kaannos
    for v in ('"jarjestelma"', '"vaalea"', '"tumma"'):
        assert v in app
    assert 'id="sTeema"' in app and "asetaTeema(e.target.value)" in app
    assert 'name="color-scheme" content="light dark"' in html


def test_android_tumma_tila():
    yo = (ANDROID / "res" / "values-night" / "themes.xml").read_text(encoding="utf-8")
    assert "Theme.Material.NoActionBar" in yo and "windowLightStatusBar\">false" in yo
    assert (ANDROID / "res" / "values-night" / "colors.xml").exists()
    kt = (ANDROID / "java" / "fi" / "akveri" / "app" / "MainActivity.kt").read_text(encoding="utf-8")
    assert "fun jarjestelmaTumma()" in kt and "fun asetaTeema(tumma: Boolean)" in kt
    assert "onConfigurationChanged" in kt and "akveriJarjestelmanTeemaMuuttui" in kt
    assert "isAppearanceLightStatusBars" in kt
