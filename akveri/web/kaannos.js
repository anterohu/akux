"use strict";
/* AKVERI – käyttöliittymän kieli (suomi, englanti, ruotsi).
   Käyttöliittymä kirjoitetaan suomeksi. Kun kieli on englanti tai ruotsi, jokainen näkyvä teksti (myös palvelimen viestit)
   käännetään samalla sanastolla kuin raportit (akveri/data/kielet/*.json). {} sanastossa = vaihtuva osa, esim. luku.
   Käännös tehdään sivulle lisätyille tekstisolmuille sekä title-, placeholder-, aria-label- ja valintalistan ryhmien label-määreille. */
/* Teema: "jarjestelma" (oletus), "vaalea" tai "tumma". Androidissa järjestelmän tila kysytään sovellukselta, koska
   WebView ei aina välitä sitä sivulle. Tumma tai vaalea asetetaan html-elementin data-teema-määreeseen ennen piirtoa. */
const TEEMA_MQ = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
function teemaValinta() { try { return localStorage.getItem("akveri-teema") || "jarjestelma"; } catch (e) { return "jarjestelma"; } }
function jarjestelmaTumma() {
  try { if (window.AkveriAndroid && window.AkveriAndroid.jarjestelmaTumma) return !!window.AkveriAndroid.jarjestelmaTumma(); } catch (e) { /* vanha sovellus */ }
  return !!(TEEMA_MQ && TEEMA_MQ.matches);
}
function asetaTeema(valinta) {
  if (valinta) { try { localStorage.setItem("akveri-teema", valinta); } catch (e) { /* */ } }
  const v = valinta || teemaValinta();
  const tumma = v === "tumma" || (v !== "vaalea" && jarjestelmaTumma());
  document.documentElement.dataset.teema = tumma ? "tumma" : "vaalea";
  try { if (window.AkveriAndroid && window.AkveriAndroid.asetaTeema) window.AkveriAndroid.asetaTeema(tumma); } catch (e) { /* vanha sovellus */ }
}
asetaTeema();
if (TEEMA_MQ && TEEMA_MQ.addEventListener) TEEMA_MQ.addEventListener("change", () => asetaTeema());
window.akveriJarjestelmanTeemaMuuttui = () => asetaTeema();   // Android kutsuu, kun puhelimen tila vaihtuu
const KIELI = (() => { try { return localStorage.getItem("akveri-kieli") || "fi"; } catch (e) { return "fi"; } })();
const LOKAALI = { fi: "fi-FI", en: "en-GB", sv: "sv-FI" }[KIELI] || "fi-FI";
// Matkan yksikkö asetuksista: km tai mi. Tiedot ovat aina kilometreinä, ja tekstit muunnetaan vasta näytettäessä (kuten kielet.py).
const YKSIKKO = (() => { try { return localStorage.getItem("akveri-yksikko") === "mi" ? "mi" : "km"; } catch (e) { return "km"; } })();
function asetaYksikko(y) { try { localStorage.setItem("akveri-yksikko", y); } catch (e) { /* */ } }
const KM_MAILI = 1.609344;
const matkaksi = km => (km == null ? km : YKSIKKO === "mi" ? km / KM_MAILI : km);       // näytettävä luku
const kilometreiksi = x => (YKSIKKO === "mi" ? Math.round(x * KM_MAILI) : x);             // käyttäjän syöttämä luku
const _LUKU = "\\d{1,3}(?:[ \\u00a0\\u202f]\\d{3})+(?:[.,]\\d+)?|\\d+(?:[.,]\\d+)?";
const _WH_RX = new RegExp(`(${_LUKU}) Wh/km`, "g");
const _KM_RX = new RegExp(`((?:^|[^\\wåäö])(?:noin|about|around|approximately|cirka|ungefär|omkring) )?(?<![\\d.,])(${_LUKU})[ \\u00a0]km(:n)?(?![\\w/²])`, "g");
function _muunna(luku, kerroin, pyorista) {
  const puhdas = luku.replace(/[ \u00a0\u202f]/g, ""), erotin = puhdas.includes(",") ? "," : ".";
  const des = puhdas.includes(erotin) ? puhdas.split(erotin)[1].length : 0;
  let arvo = Number(puhdas.replace(",", ".")) * kerroin;
  if (pyorista) arvo = Math.round(arvo / 1000) * 1000;
  const [koko, murto] = arvo.toFixed(des).split(".");
  return koko.replace(/\B(?=(\d{3})+$)/g, " ") + (murto ? erotin + murto : "");
}
function matkat(teksti) {
  if (YKSIKKO !== "mi" || typeof teksti !== "string" || !teksti.includes("km")) return teksti;
  return teksti.replace(/(\d+)(?:–(\d+))? km\/h/g, (m, a, b) => _muunna(a, 1 / KM_MAILI) + (b ? "–" + _muunna(b, 1 / KM_MAILI) : "") + " mph")
    .replace(_WH_RX, (m, a) => _muunna(a, KM_MAILI) + " Wh/mi")
    .replace(_KM_RX, (m, noin, a, n) => (noin || "") + _muunna(a, 1 / KM_MAILI, !!noin && a.replace(/\D/g, "").endsWith("0000")) + (n ? " mailin" : " mi"))
    .replace(/\(km\)/g, "(mi)");
}
const KAANNOS = () => KIELI !== "fi" || YKSIKKO !== "km";   // muutetaanko näkyviä tekstejä lainkaan
let SANASTO = {}, KUVIOT = [];

function _rakennaKuviot() {
  KUVIOT = Object.keys(SANASTO).filter(k => k.includes("{}")).map(k => {
    const osat = k.split("{}").map(s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    return [new RegExp("^" + osat.join("(.+?)") + "$", "s"), SANASTO[k]];
  }).sort((a, b) => b[0].source.length - a[0].source.length);
}
const _VALIMUISTI = new Map();
// Englanniksi desimaalipilkku → piste (vain numeroiden välissä, luettelot "1, 2" säilyvät).
const _desimaalit = s => (KIELI === "en" ? s.replace(/(?<=\d),(?=\d)/g, ".") : s);
function tr(teksti) {
  if (typeof teksti !== "string") return teksti;
  if (KIELI === "fi") return matkat(teksti);
  const ydin = teksti.trim();
  if (!ydin) return teksti;
  if (!/[A-Za-zÅÄÖåäö]/.test(ydin)) return _desimaalit(teksti);
  if (_VALIMUISTI.has(teksti)) return _VALIMUISTI.get(teksti);
  const tulos = matkat(_desimaalit(_tr(teksti, ydin)));
  if (_VALIMUISTI.size > 5000) _VALIMUISTI.clear();
  _VALIMUISTI.set(teksti, tulos);
  return tulos;
}
const _MERKIT = { "Hyundain": "Hyundai", "Kian": "Kia", "Nissanin": "Nissan", "Volkswagenin": "Volkswagen", "Škodan": "Škoda", "Audin": "Audi", "Cupran": "Cupra", "MG:n": "MG" };
const _MERKKI_RX = new RegExp("(^|[^A-Za-zÅÄÖåäöŠš])(" + Object.keys(_MERKIT).join("|") + ")(?= )");
const _LAUSE_RX = /(?<=[.!?])\s+(?=[A-ZÅÄÖ0-9(])/;
function _tr(teksti, ydin) {
  const m = _MERKKI_RX.exec(teksti);
  if (m) {
    const merkki = _MERKIT[m[2]];
    return _tr2(teksti.replace(new RegExp(_MERKKI_RX.source, "g"), "$1Teslan"), null).replace(/Tesla/g, merkki);
  }
  return _tr2(teksti, ydin);
}
function _tr2(teksti, ydin) {
  ydin = ydin || teksti.trim();
  const alku = teksti.slice(0, teksti.length - teksti.trimStart().length), loppu = teksti.slice(teksti.trimEnd().length);
  if (Object.prototype.hasOwnProperty.call(SANASTO, ydin)) return alku + SANASTO[ydin] + loppu;
  for (const [rx, kohde] of KUVIOT) {
    const m = rx.exec(ydin);
    if (m && !m.slice(1).some(g => _LAUSE_RX.test(g))) {
      const osat = kohde.split("{}");
      let tulos = osat[0];
      m.slice(1).forEach((g, i) => { tulos += _tr2(g, null) + (osat[i + 1] ?? ""); });
      return alku + tulos + loppu;
    }
  }
  const lauseet = ydin.split(_LAUSE_RX);
  if (lauseet.length > 1) return alku + lauseet.map(x => _tr2(x, null)).join(" ") + loppu;
  return teksti;
}
const _MAAREET = ["title", "placeholder", "aria-label", "label"];  // label: valintalistan ryhmän otsikko (optgroup)
function kaannaSolmu(juuri) {
  if (!KAANNOS() || !juuri) return;
  if (juuri.nodeType === 3) { const u = tr(juuri.nodeValue); if (u !== juuri.nodeValue) juuri.nodeValue = u; return; }
  if (juuri.nodeType !== 1 || juuri.tagName === "SCRIPT" || juuri.tagName === "STYLE" || juuri.tagName === "TEXTAREA") return;
  const kaynti = document.createTreeWalker(juuri, NodeFilter.SHOW_TEXT, { acceptNode: n => (n.parentNode && /^(SCRIPT|STYLE|TEXTAREA)$/.test(n.parentNode.tagName) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT) });
  const solmut = []; while (kaynti.nextNode()) solmut.push(kaynti.currentNode);
  for (const s of solmut) { const u = tr(s.nodeValue); if (u !== s.nodeValue) s.nodeValue = u; }
  const el = [juuri, ...juuri.querySelectorAll("[title],[placeholder],[aria-label],optgroup[label],input[type=button],input[type=submit]")];
  for (const e of el) {
    for (const a of _MAAREET) if (e.hasAttribute && e.hasAttribute(a)) { const v = e.getAttribute(a), u = tr(v); if (u !== v) e.setAttribute(a, u); }
    if (e.tagName === "INPUT" && (e.type === "button" || e.type === "submit")) { const u = tr(e.value); if (u !== e.value) e.value = u; }
  }
}
async function alustaKieli() {
  document.documentElement.lang = KIELI;
  if (!KAANNOS()) return;
  // Sanasto haetaan ohjelmalta. Jos haku epäonnistuu, yritetään uudelleen, jottei näkymä jää osin suomeksi.
  for (let i = 0; i < 20 && KIELI !== "fi"; i++) {
    try { const r = await fetch("/api/kieli/sanasto?kieli=" + KIELI); if (r.ok) { SANASTO = await r.json(); break; } } catch (e) { /* uudelleen */ }
    await new Promise(ok => setTimeout(ok, 500 + i * 250));
  }
  _rakennaKuviot();
  kaannaSolmu(document.body);
  document.title = tr(document.title);
  new MutationObserver(muutokset => {
    for (const m of muutokset) {
      if (m.type === "characterData") kaannaSolmu(m.target);
      else if (m.type === "attributes") kaannaSolmu(m.target.nodeType === 1 ? m.target : null);
      else m.addedNodes.forEach(kaannaSolmu);
    }
  }).observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: _MAAREET });
  // Selaimen omat ikkunat
  const _alert = window.alert.bind(window), _confirm = window.confirm.bind(window), _prompt = window.prompt.bind(window);
  window.alert = m => _alert(tr(String(m)));
  window.confirm = m => _confirm(tr(String(m)));
  window.prompt = (m, d) => _prompt(tr(String(m)), d);
}
function asetaKieli(kieli) {
  try { localStorage.setItem("akveri-kieli", kieli); } catch (e) { /* */ }
}
