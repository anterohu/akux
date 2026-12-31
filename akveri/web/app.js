"use strict";
/* AKVERI – käyttöliittymä */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const view = $("#view");
let S = null;            // viimeisin /api/tila
let current = null;      // aktiivinen näkymä
let pollTimer = null;

// ---------- apufunktiot ----------
const ANDROID = !!window.AkveriAndroid;
// Esittelytila ja esimerkkiautot: testitileillä aina, muilla kun akveri.fi:n hallinnassa on valittu Esittelytila
// kaikille (Google Playn tarkastus ja kokeilu ilman autoa). Asiakkaalle esittely näytetään huomaamattomasti.
async function esittelySallittu() { try { return !!(await api("/api/tietoja")).esittely; } catch (e) { return false; } }
// Testitilin omat oikeudet: raakadata, kehittäjän työkalut ja näkyvä esittelypaneeli.
async function testitiliKaytossa() { try { return !!(await api("/api/tietoja")).testitili; } catch (e) { return false; } }
const MALLIRYHMAT = [
  ["Model 3", m => m.malli_koodi === "3"],
  ["Model Y", m => m.malli_koodi === "Y"],
  ["Model S ja Model X 2021–", m => m.alusta !== "sx" && /[SX]/.test(m.malli_koodi)],
  ["Model S 2012–2021 ja Model X 2015–2021", m => m.alusta === "sx"],
  ["Cybertruck", m => m.malli_koodi === "C"],
  ["Hyundai", m => m.merkki === "Hyundai"],
  ["Kia", m => m.merkki === "Kia"],
  ["Nissan", m => m.merkki === "Nissan"],
  ["Volkswagen-konserni (MEB)", m => m.alusta === "meb"],
  ["MG", m => m.merkki === "MG"],
];
const MERKIT = ["Tesla", "Hyundai", "Kia", "Genesis", "Nissan", "Volkswagen", "Škoda", "Audi", "Cupra", "MG", "Peugeot", "Opel", "Citroën", "DS", "BYD"];
const merkki = m => (m && m.merkki) || "Tesla";
// Mallivalikon sisältö merkin mukaan; Teslan mallit ryhmitellään mallisarjoittain
function malliOptions(mallit, brand, selected) {
  const opt = m => `<option value="${m.id}" ${m.id === selected ? "selected" : ""}>${esc(m.nimi)}${m.tuki === "kokeellinen" ? " (kokeellinen)" : ""}</option>`;
  const list = mallit.filter(m => merkki(m) === brand);
  const first = `<option value="">${brand === "Tesla" ? "Tunnista automaattisesti" : "Valitse malli"}</option>`;
  if (brand === "Tesla")
    return first + MALLIRYHMAT.slice(0, 5).map(([nimi, f]) => `<optgroup label="${nimi}">${list.filter(f).map(opt).join("")}</optgroup>`).join("");
  return first + list.map(opt).join("");
}
const cellsTxt = c => (Array.isArray(c) ? c.join(" tai ") : (c || ""));
const guideHtml = (g, card = false) => `${card ? "<h2>Kytkentä autoon</h2>" : `<h3 style="margin:14px 0 6px">Kytkentä autoon</h3>`}<div class="small"><b>${esc(g.liitin)}.</b> ${esc(g.ohje)}</div>${g.varmistettu ? "" : `<div class="small muted" style="margin-top:6px">Tätä kytkentää ei ole vielä varmistettu AKVERIlla. Tarkista väylä ensimmäisellä kytkentäkerralla Yleiskuvan kohdasta Kartoita väylä.</div>`}`;
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function n(x, d = 1) {
  if (x === null || x === undefined || Number.isNaN(x)) return "–";
  const t = Number(x).toLocaleString(LOKAALI, { minimumFractionDigits: d, maximumFractionDigits: d });
  // Englanniksi tuhannet erotetaan välilyönnillä kuten raportissa: pilkku tulkittaisiin desimaalipilkuksi (235,000 → 235.000)
  return KIELI === "en" ? t.replace(/,/g, "\u00a0") : t;
}
function date(ts, time = true) {
  if (!ts) return "–";
  // Englanniksi kuukauden nimi: 28 Dec 2026 on yksiselitteinen kaikissa maissa (03/12 olisi eri päivä Euroopassa ja Yhdysvalloissa)
  const o = { day: "numeric", month: KIELI === "en" ? "short" : "numeric", year: "numeric" };
  if (time) Object.assign(o, { hour: "2-digit", minute: "2-digit" });
  return new Date(ts * 1000).toLocaleString(LOKAALI, o);
}
// Päivämäärä vvvv-kk-pp-muotoon päivämäärävalitsinta varten. Aiemmin tallennetut 15.3.2021 ja 3/2021 muunnetaan.
function isoPvm(x) {
  const t = String(x || "").trim();
  let m;
  if ((m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(t))) return `${m[1]}-${m[2].padStart(2, "0")}-${m[3].padStart(2, "0")}`;
  if ((m = /^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/.exec(t))) return `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
  if ((m = /^(\d{1,2})[./](\d{4})$/.exec(t))) return `${m[2]}-${m[1].padStart(2, "0")}-01`;
  return "";
}
function dur(s) {
  if (s == null) return "–";
  s = Math.max(0, Math.round(s));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  if (h) return `${h} h ${m} min`;
  if (m) return `${m} min ${String(sec).padStart(2, "0")} s`;
  return `${sec} s`;
}
function pillClass(l) {
  return { "Erinomainen": "good", "Hyvä": "info", "Tyydyttävä": "warn", "Heikentynyt": "bad",
    "Poikkeava": "bad", "Takuurajan alittava": "bad" }[l] || "";
}
// AKVERIn oma vahvistusikkuna selaimen confirm/alert-ikkunoiden sijaan (niissä näkyisi sivun osoite).
// Tapahtumat: päivämäärä otsikkona kerran, kellonaika aina samanlevyisessä sarakkeessa. Ei omaa vieritysaluetta.
function tapahtumalista(rivit) {
  let pv = null;
  return `<div class="tapahtumat small">${rivit.map(e => {
    const d = new Date(e.t * 1000);
    const p = date(e.t, false);
    const otsikko = p !== pv ? `<div class="tp-pv muted">${esc(p)}</div>` : "";
    pv = p;
    const klo = `${d.getHours()}.${String(d.getMinutes()).padStart(2, "0")}`;
    return `${otsikko}<div class="tp"><span class="tp-klo muted">${klo}</span><span class="tp-teksti">${esc(e.teksti)}</span></div>`;
  }).join("")}</div>`;
}

function kysy(teksti, { ok = "OK", peru = "Peruuta", vaara = false, peruEnsin = false } = {}) {
  return new Promise(valmis => {
    const tausta = document.createElement("div");
    tausta.className = "kysely-tausta";
    tausta.innerHTML = `<div class="kysely" role="alertdialog" aria-modal="true"><p></p><div class="row"><span class="spacer"></span>
      ${peru ? `<button class="btn${peruEnsin ? " primary" : ""}" data-v="0"></button>` : ""}<button class="btn ${vaara ? "danger" : (peruEnsin ? "" : "primary")}" data-v="1"></button></div></div>`;
    tausta.querySelector("p").textContent = teksti;
    tausta.querySelector('[data-v="1"]').textContent = ok;
    if (peru) tausta.querySelector('[data-v="0"]').textContent = peru;
    const nappain = e => { if (e.key === "Escape") loppu(false); };
    const loppu = v => { tausta.remove(); document.removeEventListener("keydown", nappain); valmis(v); };
    tausta.onclick = e => {
      const b = e.target.closest("[data-v]");
      if (b) loppu(b.dataset.v === "1");
      else if (e.target === tausta && peru) loppu(false);
    };
    document.addEventListener("keydown", nappain);
    document.body.appendChild(tausta);
    tausta.querySelector(peruEnsin && peru ? '[data-v="0"]' : '[data-v="1"]').focus();
  });
}
const ilmoita = teksti => kysy(teksti, { peru: null });

// Ilmoita ongelmasta: kuvaus, vapaaehtoinen sähköposti vastausta varten ja halutessa mittaustiedosto.
function ilmoitaOngelma(mittaus = null) {
  const tausta = document.createElement("div");
  tausta.className = "kysely-tausta";
  tausta.innerHTML = `<div class="kysely" role="dialog" aria-modal="true" style="max-width:520px">
    <h2 style="margin-top:0">Ilmoita ongelmasta tai anna palautetta</h2>
    <p class="small muted" style="margin-top:0">Ilmoitukset ja palaute menevät suoraan AKVERIn kehitykseen. Kerro, jos jokin ei toiminut, tulos tuntui oudolta tai jokin kohta oli epäselvä. Myös kehitysideat ovat tervetulleita.</p>
    <label class="f"><span>Mitä tapahtui tai mitä toivoisit?</span><textarea id="ioKuvaus" rows="5" maxlength="3000" placeholder="Kerro lyhyesti, mitä teit ja mitä ohjelma näytti, tai mitä toivoisit."></textarea></label>
    <label class="f"><span>Sähköposti (vapaaehtoinen)</span><input id="ioSposti" type="email" autocomplete="email" maxlength="200"></label>
    <p class="small muted" style="margin-top:-4px">Jos annat osoitteen, voimme vastata ja kertoa lisätietoa. Osoitetta käytetään vain tähän ilmoitukseen.</p>
    ${mittaus ? `<label class="row" style="gap:8px;align-items:flex-start;margin:10px 0"><input type="checkbox" id="ioLiite" checked style="margin-top:4px"><span class="small">Liitä mittaustiedosto. Sen avulla ongelma selvitetään ja ohjelmaa kehitetään juuri tälle automallille. Tiedostossa on auton valmistenumero ja mittauksen tiedot.</span></label>` : ""}
    <label class="f"><span>Kuvakaappaus (vapaaehtoinen)</span><input id="ioKuva" type="file" accept="image/*"></label>
    <p class="small muted" style="margin-top:-4px">Kuvakaappaus näyttää, miltä näkymä näytti. Liitä se vain, jos siinä ei ole muita kuin AKVERIn tietoja.</p>
    <div id="ioViesti"></div>
    <div class="row"><span class="spacer"></span><button class="btn" id="ioPeru">Peruuta</button><button class="btn primary" id="ioLaheta">Lähetä</button></div></div>`;
  const loppu = () => { tausta.remove(); document.removeEventListener("keydown", nappain); };
  const nappain = e => { if (e.key === "Escape") loppu(); };
  document.addEventListener("keydown", nappain);
  document.body.appendChild(tausta);
  const q = s => tausta.querySelector(s);
  q("#ioPeru").onclick = loppu;
  q("#ioLaheta").onclick = async () => {
    const b = q("#ioLaheta");
    b.disabled = true; b.textContent = "Lähetetään…";
    try {
      const kuva = q("#ioKuva").files && q("#ioKuva").files[0] ? await kuvaLiitteeksi(q("#ioKuva").files[0]) : "";
      await api("/api/palaute", { method: "POST", body: { kuvaus: q("#ioKuvaus").value, sahkoposti: q("#ioSposti").value,
        mittaus, liita: !!(q("#ioLiite") && q("#ioLiite").checked), kuva } });
      loppu();
      ilmoita("Kiitos, viesti on lähetetty." + (q("#ioSposti").value.trim() ? " Vastaamme antamaasi sähköpostiosoitteeseen." : ""));
    } catch (e) {
      q("#ioViesti").innerHTML = `<div class="notice bad">${esc(e.message)}</div>`;
      b.disabled = false; b.textContent = "Lähetä";
    }
  };
  q("#ioKuvaus").focus();
}
// Kuvakaappaus ongelmailmoitukseen: iso kuva pienennetään (enintään 2000 px, JPEG), jotta lähetys onnistuu hitaallakin
// yhteydellä. Palautetaan base64-muodossa ilman data-etuliitettä.
async function kuvaLiitteeksi(tiedosto) {
  if (!/^image\//.test(tiedosto.type || "")) throw new Error("Liitä kuva PNG-, JPEG- tai WebP-muodossa.");
  const lue = blob => new Promise((ok, virhe) => { const fr = new FileReader(); fr.onload = () => ok(String(fr.result).split(",")[1] || ""); fr.onerror = virhe; fr.readAsDataURL(blob); });
  if (tiedosto.size <= 1.5 * 1024 * 1024 && /^image\/(png|jpeg|webp)$/.test(tiedosto.type)) return lue(tiedosto);
  const url = URL.createObjectURL(tiedosto);
  try {
    const img = await new Promise((ok, virhe) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => virhe(new Error("Kuvaa ei voitu avata.")); i.src = url; });
    const k = Math.min(1, 2000 / Math.max(img.naturalWidth, img.naturalHeight));
    const c = document.createElement("canvas");
    c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k);
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    const blob = await new Promise(ok => c.toBlob(ok, "image/jpeg", 0.85));
    if (!blob || blob.size > 5 * 1024 * 1024) throw new Error("Kuva on liian suuri.");
    return lue(blob);
  } finally { URL.revokeObjectURL(url); }
}
function toast(msg, err = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "show" + (err ? " err" : "");
  clearTimeout(t._h);
  t._h = setTimeout(() => (t.className = ""), err ? 5200 : 2600);
}
async function api(path, opts = {}) {
  const o = { method: opts.method || "GET", headers: {} };
  if (opts.body !== undefined) {
    o.body = JSON.stringify(opts.body);
    o.headers["Content-Type"] = "application/json";
  }
  // Ohjelma vastaa yleensä heti. Aikaraja estää jumittumisen, jos vastaus viipyy (esim. hidas verkkoyhteys).
  // Aikaraja koskee hakuja (GET). Tallennukset, laskennat ja ostot saavat kestää niin kauan kuin tarvitaan.
  const raja = opts.aikaraja != null ? opts.aikaraja : (o.method === "GET" ? 60000 : 0);
  const ohjain = raja && typeof AbortController === "function" ? new AbortController() : null;
  const ajastin = ohjain ? setTimeout(() => ohjain.abort(), raja) : null;
  if (ohjain) o.signal = ohjain.signal;
  let r;
  try { r = await fetch(path, o); }
  catch (e) {
    if (e && e.name === "AbortError") throw new Error("Ohjelma ei vastannut ajoissa. Yritä uudelleen.");
    throw new Error("Ohjelma ei vastaa. Yritä hetken kuluttua uudelleen.");
  }
  finally { if (ajastin) clearTimeout(ajastin); }
  let data = {};
  try { data = await r.json(); } catch (e) { /* tyhjä */ }
  if (!r.ok) throw new Error(data.virhe || `Virhe ${r.status}`);
  return data;
}
async function act(fn, okMsg) {
  try {
    const r = await fn();
    if (okMsg) toast(okMsg);
    return r;
  } catch (e) {
    toast(e.message, true);
    throw e;
  }
}
function form(el) {
  const o = {};
  // Valintanapeista (radio) vain valittu: muuten ryhmän viimeinen vaihtoehto korvaisi valinnan
  $$("[name]", el).forEach(i => { if (i.type === "radio") { if (i.checked) o[i.name] = i.value; } else o[i.name] = i.type === "checkbox" ? i.checked : i.value; });
  return o;
}

// ---------- tilan haku ----------
// Tilakysely ei käynnisty uudelleen, ennen kuin edellinen on valmis: hitaassa tilanteessa pyyntöjä ei kasaannu jonoon.
let pollKesken = false;
async function poll() {
  if (pollKesken) return;
  pollKesken = true;
  try {
    S = await api("/api/tila", { aikaraja: 15000 });
  } catch (e) {
    $(".conn-txt").textContent = "Ohjelma ei vastaa";
    $(".conn .dot").className = "dot";
    return;
  } finally { pollKesken = false; }
  // Näkymän päivitys erikseen: piirtovirhe ei näy käyttäjälle virheellisenä yhteysilmoituksena.
  try {
    renderConn();
    renderPaivitys();
    if (current && current.update) current.update(S);
  } catch (e) { console.error(e); }
}
// Autosta ei ole saatu tietoja hetkeen (sovitin irrotettu tai auto lepotilassa): lukemat ovat viimeisimmät saadut.
const TUORE_S = 30;
const SOVITIN_VASTUU = "<b>Kokeellinen lukulaite.</b> Tällä lukulaitteella ei ole vielä tehty riittävästi mittauksia oikeilla autoilla. Lukulaitteen sopivuus ja kunto ovat käyttäjän vastuulla: halvat ja väärennetyt lukulaitteet voivat toimia virheellisesti. AKVERI tarkistaa tiedonsiirron ennen mittausta ja koko mittauksen ajan ja keskeyttää mittauksen, jos tiedot eivät tule luotettavasti. Silloin tulosta ei tehdä, eikä mittauksesta veloiteta.";
function laatuIlmoitus(l) {
  return `<div class="notice bad"><b>Tiedonsiirto ei ole riittävän luotettava mittaukseen.</b> ${esc(l.syy || "")} Mittausta ei voi aloittaa, ennen kuin tiedot tulevat luotettavasti. Tarkista lukulaitteen kiinnitys. Jos ilmoitus ei poistu, käytä luotettavampaa lukulaitetta. Suosittelemme OBDLink EX -lukulaitetta.</div>`;
}
function tiedotVanhoja() { return S && S.tiedot_ika_s != null && S.tiedot_ika_s > TUORE_S; }
function ikaTeksti(s) {
  if (s < 90) return `${Math.round(s)} s`;
  if (s < 5400) return `${Math.round(s / 60)} min`;
  return `${n(s / 3600, 1)} h`;
}
function renderConn() {
  const y = S.yhteys;
  const dot = $(".conn .dot");
  const busOk = S.vaylatesti && S.vaylatesti.kunnossa;
  dot.className = "dot " + (y.kaynnissa ? (busOk ? "ok" : "wait") : "");
  let txt = y.kaynnissa ? (y.simuloitu ? "Esittelytila" : y.tila) : "Ei yhteyttä";
  if (y.kaynnissa && !y.simuloitu && busOk) txt = S.mittaus ? "Mittaus käynnissä" : "Auto yhdistetty";
  else if (y.kaynnissa && !y.simuloitu && tiedotVanhoja()) txt = "Ei yhteyttä autoon";
  else if (S.mittaus) txt += " · mittaus käynnissä";
  $(".conn-txt").textContent = txt;
}

// ---------- pakollinen päivitys ----------
// Palvelin ilmoittaa vähimmäisversion. Liian vanhalla versiolla ei voi aloittaa uusia mittauksia eikä ostaa
// krediittejä; kesken olevan mittauksen voi viedä loppuun. Androidissa avataan Google Playn päivitysikkuna.
// Myynti on hyllyllä (hallinnan asetus), kunnes palvelin ilmoittaa sen olevan käytössä: silloin sovellus ei näytä
// hintoja, ostoja eikä krediittejä. Ennen kuin palvelimen tieto on saatu, oletus on hyllytila.
function maksutonJakso() { return !(S && S.paivitys && S.paivitys.maksuton === false); }
function paivitysPakollinen() { return !!(S && S.paivitys && S.paivitys.paivitys_pakollinen); }
function paivitaNappi() {
  return ANDROID && window.AkveriAndroid.paivita ? `<button class="btn primary" type="button" data-paivita>Päivitä nyt</button>` : "";
}
let paivitysKysytty = false;
// Uudempi versio Google Playssa (Android ilmoittaa versionCoden: 100000 + pää·10000 + väli·100 + korjaus)
let playUusin = null;
window.akveriPaivitysSaatavilla = koodi => {
  const k = Number(koodi) - 100000;
  if (k > 0) playUusin = `${Math.floor(k / 10000)}.${Math.floor(k / 100) % 100}.${k % 100}`;
};
if (ANDROID && window.AkveriAndroid.tarkistaPaivitys) setTimeout(() => { try { window.AkveriAndroid.tarkistaPaivitys(); } catch (e) { /* vanha sovellus */ } }, 2500);
function uusinSaatavilla() {
  if (playUusin) return playUusin;
  return S && S.paivitys && S.paivitys.paivitys_saatavilla ? S.paivitys.uusin : null;
}
let uusiKysytty = false;
function renderPaivitys() {
  // Myynnin ollessa hyllyllä Krediitit-näkymässä on vain tilin tiedot: valikossa se on "Tili".
  const kn = $('#nav a[data-v="krediitit"]');
  if (kn) kn.textContent = maksutonJakso() ? "Tili" : "Krediitit";
  let b = $("#paivitysBanneri");
  let lukko = $("#paivitysLukko");
  if (!paivitysPakollinen()) {
    if (b) b.remove();
    if (lukko) lukko.remove();
    // Ehdollinen päivitys: uudempi versio on saatavilla. Kysytään kerran avauksen jälkeen, ei mittauksen aikana.
    const uusin = uusinSaatavilla();
    if (uusin && !uusiKysytty && !S.mittaus && !$(".kysely-tausta")) {
      uusiKysytty = true;
      kysy(`Uusi versio ${uusin} on saatavilla. Päivitetäänkö AKVERI nyt?`, { ok: "Päivitä", peru: "Myöhemmin" }).then(ok => {
        if (!ok) return;
        if (ANDROID && window.AkveriAndroid.paivita) window.AkveriAndroid.paivita();
        else toast("Asenna uusi versio samalla tavalla kuin edellinen. Tiedot säilyvät.");
      });
    }
    return;
  }
  // Pakollinen päivitys on ehdoton: vanhalla versiolla ei voi jatkaa. Kesken olevan mittauksen saa viedä loppuun,
  // jotta asiakkaan mittaus ja krediitit eivät mene hukkaan; sen jälkeen ohjelma lukittuu päivitykseen.
  if (S.mittaus) {
    if (lukko) lukko.remove();
    if (!b) {
      b = document.createElement("div");
      b.id = "paivitysBanneri";
      b.className = "notice bad paivitys-banneri";
      b.innerHTML = `<div><b>Päivitä AKVERI.</b> Versio ${esc(S.paivitys.nykyinen)} on liian vanha. Kesken olevan mittauksen voi viedä loppuun. Sen jälkeen AKVERI on päivitettävä vähintään versioon ${esc(S.paivitys.vahimmaisversio)}.</div>${paivitaNappi()}`;
      view.prepend(b);
    }
    return;
  }
  if (b) b.remove();
  if (!lukko) {
    lukko = document.createElement("div");
    lukko.id = "paivitysLukko";
    lukko.className = "kysely-tausta paivityslukko";
    lukko.innerHTML = `<div class="kysely" role="alertdialog" aria-modal="true"><h2>Päivitä AKVERI</h2>
      <p>Versio ${esc(S.paivitys.nykyinen)} on liian vanha, eikä sitä voi enää käyttää. Päivitä AKVERI vähintään versioon ${esc(S.paivitys.vahimmaisversio)}. Autot, mittaukset ja raportit säilyvät.</p>
      ${ANDROID && window.AkveriAndroid.paivita ? `<div class="row"><span class="spacer"></span><button class="btn primary" type="button" data-paivita>Päivitä nyt</button></div>`
        : `<p class="small muted">Asenna uusi versio samalla tavalla kuin edellinen.</p>`}</div>`;
    document.body.appendChild(lukko);
  }
  // Androidissa päivitysikkuna avataan kerran itsestään; myöhemmin napista.
  if (!paivitysKysytty && ANDROID && window.AkveriAndroid.paivita) {
    paivitysKysytty = true;
    window.AkveriAndroid.paivita();
  }
}
document.addEventListener("click", e => {
  if (e.target.closest("[data-paivita]") && ANDROID && window.AkveriAndroid.paivita) window.AkveriAndroid.paivita();
  if (e.target.closest("[data-virransaasto]") && ANDROID && window.AkveriAndroid.avaaVirransaasto) window.AkveriAndroid.avaaVirransaasto();
});
// Mittaukset, jotka kestävät tunteja: puhelimen virransäästö ei saa pysäyttää niitä
const BETA_VIHJE = "Beta-vaihe: raporttiin tulee BETA-merkintä, ja raportti on omaan käyttöösi eikä kelpaa todistukseksi kaupassa. Mittauksesta lähetetään kehitystiedosto ilman tunnistetietoja, myös jos mittaus keskeytyy.";
const PITKAT_TESTIT = ["kapasiteetti", "taysi", "ajotesti", "itsepurkaus"];

// ---------- valikko puhelimessa ----------
$("#menuBtn").onclick = () => document.body.classList.toggle("menu-open");
$$("#nav a").forEach(a => a.addEventListener("click", () => document.body.classList.remove("menu-open")));

// ---------- reititys ----------
const views = {};
// Mistä alanäkymään tultiin: Takaisin-painike palaa samaan paikkaan
let prevHash = "", curHash = "";
function backLink(fallback, label) {
  const from = prevHash && prevHash !== curHash ? prevHash : "";
  const target = from && (/^#\/autot\/\d+$/.test(from) || from === "#/mittaukset" || from === "#/autot") ? from : fallback;
  const lbl = target === "#/mittaukset" ? "Mittaukset" : target === "#/autot" ? "Autot" : /^#\/autot\/\d+$/.test(target) ? "Auton tiedot" : label;
  return { html: `<a class="back" href="${target}">← ${esc(lbl)}</a>`, target };
}
let rekisterointiSeuranta = null;
// Näkymän vaihto: kesken jäänyt edellisen näkymän haku ei saa piirtää vanhaa näkymää uuden päälle (hidas yhteys).
let reittiNro = 0;
function route() {
  const g = ++reittiNro;
  if (location.hash !== curHash) { prevHash = curHash; curHash = location.hash; }
  const [name, arg] = (location.hash.replace(/^#\//, "") || "yleiskuva").split("/");
  const v = views[name] || views.yleiskuva;
  $$("#nav a").forEach(a => a.classList.toggle("active", a.dataset.v === name));
  current = v;
  view.innerHTML = "";
  let piirto;
  try { piirto = v.render(arg); } catch (e) { piirto = Promise.reject(e); }
  Promise.resolve(piirto).catch(e => {
    // Tietoja ei saatu ohjelmalta: näytetään syy ja uudelleenyritys tyhjän näkymän sijaan.
    if (g !== reittiNro) return;
    view.innerHTML = `<div class="card"><div class="notice warn"><b>Näkymää ei voitu näyttää.</b> ${esc(e.message)}</div>
      <div class="row" style="margin-top:12px"><button class="btn primary" id="rUudelleen">Yritä uudelleen</button></div></div>`;
    $("#rUudelleen").onclick = route;
  });
  if (S && v.update) { try { v.update(S); } catch (e) { console.error(e); } }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);

// ---------- kennokaavio ----------
function cellSvg(volts, raja = 15) {
  const vals = volts.filter(Boolean);
  if (!vals.length) return `<div class="empty small">Kennojännitteitä ei vielä vastaanotettu.</div>`;
  const mean = vals.reduce((a, b) => a + b, 0) / vals.length;
  const dev = volts.map(v => (v ? (v - mean) * 1000 : 0));
  // Asteikko on aina vähintään poikkeamarajan levyinen: pienet erot näkyvät pieninä, ja rajan ylittävä
  // ryhmä erottuu katkoviivan yli menevänä.
  const lim = Math.max(raja, ...dev.map(Math.abs)) * 1.15;
  const W = 960, H = 150, cnt = volts.length, bw = W / cnt;
  const yr = raja / lim * (H / 2 - 6);
  let bars = "";
  dev.forEach((d, i) => {
    const h = Math.abs(d) / lim * (H / 2 - 6);
    const y = d >= 0 ? H / 2 - h : H / 2;
    bars += `<rect x="${(i * bw + bw * .14).toFixed(1)}" y="${y.toFixed(1)}" width="${(bw * .72).toFixed(1)}" height="${Math.max(.8, h).toFixed(1)}" rx="1" fill="${Math.abs(d) > raja ? "var(--bad)" : "var(--accent)"}"><title>Ryhmä ${i + 1}: ${volts[i] ? volts[i].toFixed(4).replace(".", ",") + " V" : "–"} (${d >= 0 ? "+" : ""}${n1(d)} mV)</title></rect>`;
  });
  return `<div class="small muted" style="margin-bottom:4px">Poikkeama keskiarvosta · katkoviiva ±${n(raja, 0)} mV</div>
    <svg class="cells" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Kennoryhmien poikkeama keskiarvosta">
    <line x1="0" x2="${W}" y1="${(H / 2 - yr).toFixed(1)}" y2="${(H / 2 - yr).toFixed(1)}" stroke="var(--muted)" stroke-width="1" stroke-dasharray="6 6" opacity=".7"/>
    <line x1="0" x2="${W}" y1="${(H / 2 + yr).toFixed(1)}" y2="${(H / 2 + yr).toFixed(1)}" stroke="var(--muted)" stroke-width="1" stroke-dasharray="6 6" opacity=".7"/>
    <line x1="0" x2="${W}" y1="${H / 2}" y2="${H / 2}" stroke="var(--muted)" stroke-width="1"/>${bars}</svg>
    <div class="small muted" style="display:flex;justify-content:space-between;white-space:nowrap"><span>Ryhmä 1</span><span>Ryhmä ${cnt}</span></div>`;
}
function n1(x) { return n(x, 1); }

// Viimeksi mitattu auto (uusin mittaus); jos mittauksia ei ole ja autoja on yksi, se.
function viimeisinAuto(ajoneuvot, mittaukset) {
  const uusin = [...mittaukset].sort((x, y) => (y.aloitettu || 0) - (x.aloitettu || 0))[0];
  const v = (uusin && ajoneuvot.find(a => a.id === uusin.ajoneuvo_id)) || (ajoneuvot.length === 1 ? ajoneuvot[0] : null);
  return v ? { id: v.id, nimi: v.nimi } : null;
}

// =====================================================================
// YLEISKUVA
// =====================================================================
views.yleiskuva = {
  render() {
    view.innerHTML = `
      <div class="head"><div><h1>Yleiskuva</h1><div class="muted">Yhteys autoon ja akun tiedot reaaliajassa</div></div></div>
      <div id="keskeytynytCard"></div>
      <div id="startCard"></div>
      <div id="connCard" class="card"></div>
      <div id="autoCard"></div>
      <div class="grid g4" style="margin-top:16px" id="stats"></div>
      <div class="grid g2" style="margin-top:16px">
        <div class="card"><h2>Kennoryhmät</h2><div id="cellBox"></div></div>
        <div class="card"><h2>Yhteystesti</h2><div id="busBox"><div class="empty small">Yhdistä sovittimeen nähdäksesi, mitä tietoja autosta vastaanotetaan.</div></div><div id="scanBox"></div></div>
      </div>`;
    this.connRendered = null;
    this.renderStart();
  },
  async renderStart() {
    const g = reittiNro;
    const [st, { ajoneuvot }, { mittaukset }, E] = await Promise.all([api("/api/asetukset"), api("/api/ajoneuvot"), api("/api/mittaukset"), testitiliKaytossa()]);
    if (g !== reittiNro) return;
    this.viimeAuto = viimeisinAuto(ajoneuvot, mittaukset);
    this.autoKey = null;
    const steps = [
      [!!(st.kaytto || st.yritys_nimi), "Valitse käyttötapa: yksityinen tai yritys", "#/asetukset"],
      [!!(S && S.yhteys.kaynnissa) || mittaukset.length > 0, E ? "Yhdistä autoon tai kokeile esittelytilaa" : "Yhdistä autoon", null],
      [ajoneuvot.length > 0, "Lisää auto", "#/autot/uusi"],
      [mittaukset.some(m => m.tila === "valmis"), "Tee ensimmäinen mittaus", "#/mittaus"],
    ];
    const box = $("#startCard");
    if (!box || steps.every(x => x[0])) { if (box) box.innerHTML = ""; return; }
    box.innerHTML = `<div class="card start"><h2>Käyttöönotto</h2><ol class="steps-list">${steps.map(([ok, t, h]) =>
      `<li class="${ok ? "done" : ""}"><span class="ic">${ok ? "✓" : ""}</span>${h && !ok ? `<a href="${h}">${t}</a>` : t}</li>`).join("")}</ol></div>`;
  },
  async renderConnCard() {
    const g = reittiNro;
    const y = S.yhteys;
    const key = y.kaynnissa + ":" + y.simuloitu;
    if (this.connRendered === key) return this.updateConn();
    this.connRendered = key;
    const c = $("#connCard");
    if (!y.kaynnissa) {
      let ports = { portit: [], pyserial: true };
      try { ports = await api("/api/portit"); } catch (e) { /* */ }
      if (g !== reittiNro) return;
      let hkOpts = "";
      try {
        const { mallit } = await api("/api/mallit");
        if (g !== reittiNro) return;
        // Kaikki merkit samanarvoisina aakkosjärjestyksessä. Teslan malli luetaan autosta, joten sillä on yksi valinta.
        const hk = mallit.filter(m => m.merkki && m.merkki !== "Tesla");
        const brands = [...new Set(hk.map(m => m.merkki).concat(["Tesla"]))].sort((a, b) => a.localeCompare(b, "fi"));
        hkOpts = brands.map(b => `<optgroup label="${esc(b)}">${b === "Tesla" ? `<option value="tesla">Tesla (malli tunnistetaan automaattisesti)</option>` : hk.filter(m => m.merkki === b).map(m =>
          `<option value="${esc(m.id)}">${esc(m.nimi)}</option>`).join("")}</optgroup>`).join("");
      } catch (e) { /* */ }
      const [E, T] = await Promise.all([esittelySallittu(), testitiliKaytossa()]);
      // Yhteyden tila ehti muuttua haun aikana: uudempi piirto on jo tehty, vanhaa ei piirretä sen päälle.
      if (g !== reittiNro || this.connRendered !== key) return;
      const opts = ports.portit.map(p => `<option value="${esc(p.laite)}">${esc(p.laite)} – ${esc(p.kuvaus)}${p.merkinta ? ` (${esc(tr(p.merkinta))})` : ""}</option>`).join("");
      c.innerHTML = `
        <h2>Yhdistä</h2>
        ${ports.pyserial ? "" : `<div class="notice warn">Sovittimen yhteysosa puuttuu ohjelmasta. Asenna ohjelma uudelleen.</div>`}
        ${ports.pyserial && !ports.portit.length ? `<div class="notice"><b>Kytke sovitin, niin pääset alkuun.</b>
          <ol class="small" style="margin:8px 0 0 18px;padding:0">
            <li>Kytke lukulaite auton diagnostiikkaliittimeen. Suosittelemme OBDLink EX -lukulaitetta.</li>
            <li>${ANDROID ? "Liitä USB-lukulaite puhelimeen OTG-sovittimella. Bluetooth-lukulaite paritetaan ensin puhelimen Bluetooth-asetuksista. Bluetooth LE -lukulaitetta (esimerkiksi Veepeak BLE tai OBDLink CX) ei pariteta: se löytyy listalta, kun painat Päivitä portit." : "Liitä USB-lukulaite tietokoneeseen USB-kaapelilla. Bluetooth-lukulaite paritetaan ensin Windowsin Bluetooth-asetuksista."}</li>
            <li>Paina Päivitä portit. Sovitin tulee näkyviin listaan.</li>
          </ol>${ports.windows ? `<p class="small muted" style="margin:8px 0 0">Windows asentaa sovittimen ajurin yleensä itse ensimmäisellä kytkentäkerralla, kun tietokone on verkossa. Jos sovitin ei näy hetken kuluttua, asenna FTDI:n VCP-ajuri osoitteesta ftdichip.com/drivers/vcp-drivers.</p>` : ""}</div>` : ""}
        <div class="grid g2">
          <div>
            <label class="f"><span>Auto</span>
              <select id="connModel"><option value="" disabled selected>Valitse merkki ja malli</option>
                <option value="auto">Tunnista auto automaattisesti</option>${hkOpts || `<optgroup label="Tesla"><option value="tesla">Tesla (malli tunnistetaan automaattisesti)</option></optgroup>`}</select></label>
            <label class="f"><span>${ANDROID ? "Lukulaite" : "Lukulaitteen portti"}</span>
              <select id="port">${opts || `<option value="">Ei sovitinta kytkettynä</option>`}</select></label>
            <div class="row"><button class="btn primary" id="bConnect" disabled>Yhdistä autoon</button>
              <button class="btn" id="bRefresh">Päivitä portit</button></div>
            <details class="kartoitus" id="kartoitus" style="margin-top:12px"><summary>Autoa ei vielä tueta? Kartoita auto</summary>
              <p class="small">Kartoitus selvittää, mitä tietoja autosi ilmoittaa, jotta autosi tuki voidaan rakentaa. AKVERI lähettää autolle vain lukukyselyjä, jotka eivät muuta auton asetuksia. Kartoitus kestää enintään kuusi minuuttia. Auton on oltava käynnistettynä (virta päällä) ja paikallaan.</p>
              <p class="small muted">Tulokset lähetetään kehitykseen ilman valmistenumeroa: siitä tallennetaan vain 8 ensimmäistä merkkiä. Lopuksi voit kertoa auton merkin, mallin ja akun koon.</p>
              <div class="row"><button class="btn" id="bKartoita" ${opts ? "" : "disabled"}>Kartoita auto</button></div>
              <div id="kartoitusTila" class="small" style="margin-top:8px"></div>
            </details>
            <p class="small muted" style="margin-top:10px">${ANDROID ? "Kytke sovitin auton diagnostiikkaliittimeen ja OTG-sovittimella puhelimeen. Kun Android kysyy lupaa käyttää sovitinta, valitse Salli." : "Kytke sovitin auton diagnostiikkaliittimeen ja tietokoneeseen."} Auton on oltava hereillä: Teslassa riittää oven avaaminen, muissa merkeissä virta päälle. <a href="#/ohjeet/yhdistaminen">Ohje</a></p>
          </div>
          ${E && T ? `<div class="demo-paneeli">
            <div class="row" style="align-items:baseline"><h3>Esittelytila</h3><span class="spacer"></span><span class="merkinta">Testitili</span></div>
            ${demoValinnat()}
          </div>` : ""}
        </div>
        ${E && !T ? `<details class="demo-kokeilu" id="demoKokeilu">
          <summary>Kokeile ilman autoa (esittelytila)</summary>
          <div class="demo-paneeli">${demoValinnat()}</div>
        </details>` : ""}`;
      function demoValinnat() {
        return `<p class="small muted">Kokeile kaikkia toimintoja ilman autoa. Valittu auto simuloidaan, ja aika kulkee nopeutettuna. Esittelyn raporteissa on ESIMERKKI-leima, eikä niitä voi tarkistaa akveri.fi:ssä.</p>
            <label class="f"><span>Simuloitava auto</span>
            <select id="demoCar">
              <optgroup label="Tesla"><option value="m3-lr">Model 3 Long Range 2020 (NCA)</option><option value="m3-nmc">Model 3 Long Range 2022 (NMC)</option><option value="m3-lfp">Model 3 SR+ 2020, LFP-akku</option>
                <option value="my-lr">Model Y Long Range 2022 (NMC)</option><option value="ms-85">Model S 85 2015</option></optgroup>
              <optgroup label="Hyundai ja Kia"><option value="kona-64">Hyundai Kona Electric 64 kWh</option><option value="ioniq-28">Hyundai Ioniq Electric 28 kWh</option>
                <option value="ev6-77">Kia EV6 77,4 kWh</option><option value="ev9-100">Kia EV9 99,8 kWh</option><option value="ev3-81">Kia EV3 81,4 kWh</option></optgroup>
              <optgroup label="Nissan"><option value="leaf-40">Nissan Leaf 40 kWh</option><option value="leaf-24">Nissan Leaf 24 kWh</option><option value="ariya-87">Nissan Ariya 87 kWh</option></optgroup>
              <optgroup label="Volkswagen-konserni"><option value="id3-58">Volkswagen ID.3 58 kWh</option><option value="id7-86">Volkswagen ID.7 86 kWh</option><option value="enyaq-77">Škoda Enyaq 77 kWh</option>
                <option value="q4-77">Audi Q4 e-tron 77 kWh</option><option value="born-58">Cupra Born 58 kWh</option></optgroup>
              <optgroup label="MG"><option value="mg4-64">MG4 Electric 64 kWh</option><option value="mgzs-44">MG ZS EV 44,5 kWh</option></optgroup>
              <optgroup label="Peugeot, Opel, Citroën ja DS"><option value="e208-50">Peugeot e-208 50 kWh</option></optgroup>
              <optgroup label="BYD"><option value="atto3-60">BYD Atto 3 60,48 kWh</option></optgroup>
            </select></label>
            <div class="row"><button class="btn primary" id="bDemo">Käynnistä esittelytila</button>
              <button class="btn" id="bEx">Esimerkkiraportit</button></div>`;
      }
      const sel = $("#port");
      if (S && sel && ports.portit.length) {
        api("/api/asetukset").then(s => {
          if (s.portti && [...sel.options].some(o => o.value === s.portti)) sel.value = s.portti;
          const cm = $("#connModel");
          if (cm && s.yhteys_malli && [...cm.options].some(o => o.value === s.yhteys_malli)) cm.value = s.yhteys_malli;
          const b = $("#bConnect"); if (b && cm) b.disabled = !cm.value;
        });
      }
      // Yhdistä on käytössä, kun sovitin on löytynyt ja auton merkki ja malli on valittu.
      const paivitaYhdista = () => { const b = $("#bConnect"); if (b) b.disabled = !(opts && $("#connModel").value); };
      $("#connModel").onchange = paivitaYhdista;
      paivitaYhdista();
      $("#bRefresh").onclick = () => { this.connRendered = null; this.renderConnCard(); };
      $("#bConnect").onclick = () => {
        const auto = $("#connModel").value === "auto";
        if (auto) toast("Tunnistetaan autoa. Tämä kestää enintään puoli minuuttia.");
        return act(() => api("/api/yhdista", { method: "POST", body: { tyyppi: "obdlink", portti: $("#port").value, malli_id: $("#connModel").value } }), auto ? "Auto tunnistettu" : "Yhdistetään…").then(poll);
      };
      const kt = $("#kartoitusTila");
      const kartoitusTila = async () => {
        let k;
        try { k = await api("/api/autokartoitus"); } catch (e) { return; }
        if (!k.vaihe || !$("#kartoitusTila")) return;
        $("#kartoitus").open = true;
        if (!k.valmis) {
          kt.innerHTML = `<b>Kartoitetaan…</b> <span>${k.edistyminen} %</span> · <span>ohjainlaitteita ${k.ohjainlaitteita}</span>`;
          setTimeout(kartoitusTila, 2000);
          return;
        }
        if (k.virhe) { kt.innerHTML = `<div class="notice warn">${esc(tr(k.virhe))}</div>`; return; }
        if (k.tallennettu) { kt.innerHTML = `<div class="notice">Kiitos! Kartoitus on tallennettu, ja se lähetetään kehitykseen.</div>`; return; }
        kt.innerHTML = `<div class="notice"><b>Kartoitus valmis.</b> <span>Vastanneita ohjainlaitteita ${k.ohjainlaitteita}.</span> Kerro vielä autosi tiedot. Älä kirjoita rekisterinumeroa tai nimiä.</div>
          <div class="grid g2" id="kartoitusLomake" style="margin-top:8px">
            <label class="f"><span>Merkki</span><input name="merkki" maxlength="40"></label>
            <label class="f"><span>Malli</span><input name="malli" maxlength="80"></label>
            <label class="f"><span>Vuosimalli</span><input name="vuosimalli" inputmode="numeric" maxlength="4"></label>
            <label class="f"><span>Akun koko (kWh), jos tiedossa</span><input name="akku_kwh" inputmode="decimal"></label>
            <label class="f"><span>Näytön varaustila (%)</span><input name="soc_naytto" inputmode="decimal"></label>
            <label class="f"><span>Lisätiedot</span><input name="lisatiedot" maxlength="300" placeholder="Esimerkiksi varustetaso"></label>
          </div>
          <div class="row"><button class="btn primary" id="bKartTall">Tallenna ja lähetä</button><button class="btn" id="bKartOhita">Lähetä ilman tietoja</button></div>`;
        const tallenna = body => act(() => api("/api/autokartoitus/tiedot", { method: "POST", body }), "Kiitos! Kartoitus lähetetään kehitykseen.").then(kartoitusTila);
        $("#bKartTall").onclick = () => tallenna(form($("#kartoitusLomake")));
        $("#bKartOhita").onclick = () => tallenna({});
      };
      if ($("#bKartoita")) $("#bKartoita").onclick = async () => {
        if (!(await kysy("Kartoitus lähettää autolle vain lukukyselyjä, jotka eivät muuta auton asetuksia. Auton on oltava käynnistettynä ja paikallaan, ja kartoitus kestää enintään kuusi minuuttia. Tulokset lähetetään kehitykseen ilman valmistenumeroa. Aloitetaanko?", { ok: "Aloita kartoitus" }))) return;
        act(() => api("/api/autokartoitus", { method: "POST", body: { suostumus: true, portti: $("#port").value } }), "Kartoitus aloitettu").then(() => setTimeout(kartoitusTila, 1000));
      };
      kartoitusTila();
      if ($("#bEx")) $("#bEx").onclick = () => act(() => api("/api/esimerkit", { method: "POST", body: {} }), "Esimerkkiautot ovat käytettävissä").then(() => (location.hash = "#/mittaukset"));
      if ($("#bDemo")) $("#bDemo").onclick = () => act(() => api("/api/yhdista", { method: "POST", body: { tyyppi: "demo", soc: 12, nopeutus: 60, auto: $("#demoCar").value } }), "Esittelytila käynnistetty").then(poll);
    } else {
      c.innerHTML = `
        <div class="row"><div><h2 style="margin:0" id="connOts">${y.simuloitu ? "Esittelytila" : "Yhdistetty sovittimeen"}</h2>
          <div class="small muted" id="connInfo"></div><div class="notice warn small" id="connErr" hidden style="margin:8px 0 0"></div>
          <div class="notice small" id="connSovitin" hidden style="margin:8px 0 0"></div>
          <div class="notice small" id="connMalli" hidden style="margin:8px 0 0"></div></div><span class="spacer"></span>
          <button class="btn" id="bDisc">Katkaise yhteys</button></div>
        ${y.simuloitu ? demoControls() : ""}`;
      $("#bDisc").onclick = async () => {
        if (S.mittaus && !(await kysy("Mittaus on käynnissä. Yhteyden katkaisu keskeyttää sen. Jatketaanko?", { ok: "Katkaise yhteys", vaara: true }))) return;
        act(() => api("/api/katkaise", { method: "POST" }), "Yhteys katkaistu").then(poll);
      };
      bindDemo(c);
      this.updateConn();
    }
  },
  async scan() {
    const box = $("#scanBox");
    try { await api("/api/vaylakartoitus", { method: "POST", body: {} }); } catch (e) { toast(e.message, true); return; }
    box.innerHTML = `<h3>Väylän kartoitus</h3><p class="small muted">Kuunnellaan liitäntää 10 sekuntia ilman suodatusta…</p><div class="bar"><i class="indet"></i></div>`;
    let r;
    for (let i = 0; i < 30; i++) {
      await new Promise(ok => setTimeout(ok, 1000));
      r = await api("/api/vaylakartoitus");
      if (r.tila === "valmis") break;
    }
    const cls = { ok: "good", rajattu: "bad", ei: "warn" }[r.arvio] || "";
    box.innerHTML = `<h3>Väylän kartoitus</h3><div class="notice ${cls}">${esc(r.teksti)}</div>
      <p class="small muted">Liitännässä liikkui ${r.lajeja} erilaista viestiä.</p>
      ${r.viestit.length ? `<table class="t"><tr><th>Tunniste</th><th class="num">Taajuus</th><th>Tieto</th></tr>
      ${r.viestit.map(v => `<tr><td>${esc(v.tunniste)}</td><td class="num">${n(v.taajuus_hz, 1)} Hz</td><td class="small ${v.kuvaus ? "" : "muted"}">${esc(v.kuvaus || "Ei käytössä AKVERIssa")}${v.pituus ? ` <span class="muted">· <span>${v.pituus} tavua</span></span>` : ""}${v.vastaamatta ? ` <span class="pill warn">Ei vastausta</span>` : ""}</td></tr>`).join("")}</table>` : ""}`;
  },
  // Mittaus pysähtyi, koska sovellus suljettiin (akunsäästö, uudelleenkäynnistys tai pakkosulku): kerrotaan kerran.
  renderKeskeytyneet(lista) {
    const k = $("#keskeytynytCard");
    if (!k) return;
    const avain = lista.map(x => x.id).join(",");
    if (k.dataset.avain === avain) return;
    k.dataset.avain = avain;
    if (!lista.length) { k.innerHTML = ""; return; }
    const jatkettava = lista.some(x => x.jatkettava);
    k.innerHTML = `<div class="notice warn" style="margin-bottom:16px"><b>Mittaus pysähtyi, koska sovellus suljettiin kesken mittauksen.</b>
      ${jatkettava ? "Mittausta voi jatkaa Mittaus-sivulta, kun lukulaite on kytketty samaan autoon." : "Mittausta ei voi jatkaa, joten tee se uudelleen."}
      ${lista.some(x => !x.jatkettava) ? "Keskeytyneen mittauksen testilupa perutaan automaattisesti, kun verkkoyhteys on käytettävissä. Jos perumisaika on jo kulunut, krediiteistä lähetetään hyvityspyyntö ylläpidolle. Keskeytyksen tiedot lähetetään kehitykseen." : ""}
      ${ANDROID ? "Ennen seuraavaa pitkää mittausta ota AKVERI pois puhelimen akunsäästöstä ja pidä puhelin latauksessa." : "Ennen seuraavaa pitkää mittausta varmista, ettei tietokone mene lepotilaan eikä käynnisty uudelleen päivitysten takia."}
      <div style="margin-top:8px"><button class="btn" id="kKuittaa">Selvä</button></div></div>`;
    $("#kKuittaa").onclick = async () => { try { await api("/api/keskeytyneet/kuittaa", { method: "POST", body: {} }); } catch (e) { /* */ } k.innerHTML = ""; };
  },
  updateConn() {
    const y = S.yhteys, el = $("#connInfo");
    if (!el) return;
    const ots = $("#connOts");
    if (ots && !y.simuloitu) {
      const o = tiedotVanhoja() ? "Yhteys autoon on katkennut" : "Yhdistetty sovittimeen";
      if (ots.dataset.o !== o) { ots.dataset.o = o; ots.textContent = o; }
    }
    const t = y.tiedot || {};
    // Osat omina tekstisolmuinaan, jotta jokainen käännetään erikseen
    const osat = [y.tila, t.sovitin, t.portti && t.portti !== "-" ? t.portti : null, S.vaylatesti ? `${n(S.vaylatesti.kehyksia, 0)} viestiä vastaanotettu` : null].filter(Boolean);
    const html = osat.map(o => `<span>${esc(o)}</span>`).join(" · ");
    if (el.dataset.h !== html) { el.dataset.h = html; el.innerHTML = html; }
    const sv = $("#connSovitin");
    if (sv) {
      // Kokeellinen lukulaite: vastuuhuomautus ja tunnistuksen varoitukset. Varmistetulla lukulaitteella ei mitään.
      const h = !y.simuloitu && t.tuki === "kokeellinen"
        ? SOVITIN_VASTUU + (t.varoitukset || []).map(v => `<br>${esc(v)}`).join("") : "";
      if (sv.dataset.h !== h) { sv.dataset.h = h; sv.innerHTML = h; sv.hidden = !h; }
    }
    const km = $("#connMalli");
    if (km) {
      // Akun koko tunnistetaan autosta: korjattu koko kerrotaan, ja epäselvä tilanne estää mittauksen
      const r = !y.simuloitu && S.mallitunnistus;
      // Mallien nimet omina riveinään: nimessä voi olla piste (ID. Buzz), joten niitä ei liitetä käännettävään lauseeseen
      // Vaihtoehdot ovat painikkeita: käyttäjä valitsee autonsa akun koon suoraan tästä
      const lista = r && r.vaihtoehdot && r.vaihtoehdot.length
        ? `<br><span>Valitse autosi akku:</span><div class="row" style="margin-top:6px;gap:8px;flex-wrap:wrap">${r.vaihtoehdot.map((n, i) =>
            (r.idt && r.idt[i]) ? `<button class="btn sm" data-malli="${esc(r.idt[i])}">${esc(n)}</button>` : `<span>${esc(n)}</span>`).join("")}</div>` : "";
      const vahv = r && r.vahvistettava
        ? `<br><b>${esc(r.vahvistettava)}</b><br><span>Onko tämä autosi?</span><div class="row" style="margin-top:6px;gap:8px">
           <button class="btn primary sm" id="bMalliKylla">Kyllä, oikea malli</button><button class="btn sm" id="bMalliEi">Ei, valitsen itse</button></div>` : "";
      const h = !r ? "" : r.esto ? `<span>${esc(r.esto)}</span>${lista}${vahv}`
        : `<b>Akun koko tunnistettiin autosta.</b> <span>${esc(r.vaihdettu)}</span>`;
      km.className = "notice small " + (r && r.esto ? "warn" : "good");
      if (km.dataset.h !== h) {
        km.dataset.h = h; km.innerHTML = h; km.hidden = !h;
        const ky = $("#bMalliKylla"), ei = $("#bMalliEi");
        if (ky) ky.onclick = () => act(() => api("/api/malli/vahvista", { method: "POST", body: { kylla: true } }), "Malli vahvistettu").then(poll);
        if (ei) ei.onclick = () => act(() => api("/api/malli/vahvista", { method: "POST", body: { kylla: false } })).then(poll);
        km.querySelectorAll("button[data-malli]").forEach(b => {
          b.onclick = () => act(() => api("/api/malli/valitse", { method: "POST", body: { malli_id: b.dataset.malli } }), "Akun koko valittu").then(poll);
        });
      }
    }
    const er = $("#connErr");
    if (er) {
      // Virhe näytetään myös, kun yhteys on katkennut (esim. sovitin irrotettu tai lupa kysytään uudelleen)
      const msg = y.virhe && (!S.vaylatesti || tiedotVanhoja()) ? y.virhe : "";
      er.textContent = msg;
      er.hidden = !msg;
    }
    updateDemo();
  },
  update(S) {
    this.renderConnCard();
    this.renderKeskeytyneet(S.keskeytyneet || []);
    const L = S.live || {};
    const st = $("#stats");
    if (!S.yhteys.kaynnissa) {
      st.innerHTML = "";
      $("#autoCard").innerHTML = ""; $("#autoCard").dataset.key = "";
      $("#cellBox").innerHTML = `<div class="empty small">Ei yhteyttä.</div>`;
      return;
    }
    const soh = L.nfp_kwh && L.viite_kwh ? L.nfp_kwh / L.viite_kwh * 100 : null;
    const vanha = !S.yhteys.simuloitu && tiedotVanhoja();
    st.classList.toggle("vanha", vanha);
    let vh = $("#vanhaHuom");
    if (!vh) { vh = document.createElement("div"); vh.id = "vanhaHuom"; vh.className = "notice warn"; vh.style.marginTop = "16px"; st.before(vh); }
    vh.hidden = !vanha;
    if (vanha) vh.textContent = `Viimeisin tieto autosta saatiin ${ikaTeksti(S.tiedot_ika_s)} sitten. Lukemat eivät ole ajantasaisia. Tarkista, että sovitin on kiinni ja auto hereillä.`;
    st.innerHTML = [
      stat("Varaustila", L.soc_ui != null ? n(L.soc_ui) : "–", "%", L.soc_avg != null ? `Kennojen keskiarvo ${n(L.soc_avg)} %` : "", true),
      stat("Akun jännite", L.pack_v != null ? n(L.pack_v) : "–", "V", L.pack_i != null ? `Virta ${n(L.pack_i)} A` : ""),
      stat("Teho", L.power_kw != null ? n(Math.abs(L.power_kw)) : "–", "kW", L.power_kw == null ? "" : (L.power_kw < -0.3 ? "Lataus" : (L.power_kw > 0.3 ? "Purku" : "Levossa"))),
      stat("Akun lämpötila", L.temp_min != null ? `${n(L.temp_min)}–${n(L.temp_max)}` : "–", "°C", ""),
      ...(L.kunto_piilotettu ? [
        stat("Täyden akun energia", "–", "kWh", "Näkyy mittauksen aikana"),
        stat("Akun kunto", "–", "%", "Näkyy mittauksen aikana ja raportissa")] : [
        stat("Täyden akun energia", L.nfp_kwh != null ? n(L.nfp_kwh) : "–", "kWh", L.kyselyalusta ? "Akunhallinnan kuntoarviosta" : "Teslan akunhallinta"),
        L.soh_jumissa
          ? stat("Akunhallinnan kunto", n(L.bms_soh_pct), "%", "Akunhallinnan oma lukema, ei todellinen kunto. Tarkin kunto saadaan kapasiteettimittauksella tai täydellä akkutestillä.")
          : stat("Akun kunto", soh != null ? n(soh) : "–", "%", L.viite_kwh ? `Uutena ${n(L.viite_kwh)} kWh, ${esc(L.viite_lahde || "")}` : "Alkuperäistä kapasiteettia ei tiedetä")]),
      L.kunto_piilotettu
        ? stat("Kennoryhmät", L.bricks_seen ? `${L.bricks_seen}/${L.brick_count || "–"}` : "–", "", "Jännite-ero näkyy mittauksen aikana ja raportissa")
        : stat("Kennoryhmien ero", L.brick_delta_mv != null && L.kennot_valmiit ? n(L.brick_delta_mv, 0) : (L.bricks_seen ? "Luetaan" : "–"), L.brick_delta_mv != null && L.kennot_valmiit ? "mV" : "", L.bricks_seen ? `${L.bricks_seen}/${L.brick_count || "–"} ryhmää luettu` : ""),
      stat("Mittarilukema", L.odometer_km != null ? n(matkaksi(L.odometer_km), 0) : "–", YKSIKKO, L.vin || ""),
    ].join("") + (L.kennolukutapa ? `<div class="small muted" style="grid-column:1/-1">${esc(L.kennolukutapa)}</div>` : "");
    // tunnistettu auto
    const ac = $("#autoCard");
    // Aloituskortti: näkyy heti, kun yhteys toimii. Mittauksen voi aloittaa jo ennen kuin auto on tunnistettu
    // valmistenumerosta (osa autoista lähettää sen harvoin); valmistenumero tarkistetaan mittauksen aikana.
    const yhteysOk = S.vaylatesti && S.vaylatesti.kunnossa && !vanha && !paivitysPakollinen();
    const aloitaNappi = `<a class="btn primary" href="#/mittaus">${S.mittaus ? "Näytä mittaus" : "Aloita mittaus"}</a>`;
    const tarkistus = `<svg class="ok-ic" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>`;
    let key = "", html = "";
    if (S.auto_tunnettu && !paivitysPakollinen()) {
      key = "t" + S.auto_tunnettu.id + ":" + !!S.mittaus;
      html = `<div class="card aloitus tunnistettu"><div class="aloitus-tila"><span class="ok-pallo">${tarkistus}</span>Auto tunnistettu valmistenumerosta</div>
        <div class="aloitus-auto">${esc(S.auto_tunnettu.nimi)}</div>
        <div class="napit">${aloitaNappi}<a class="btn" href="#/autot/${S.auto_tunnettu.id}">Auton tiedot</a></div></div>`;
    } else if (S.mittaus && S.mitattava_auto && !paivitysPakollinen()) {
      // Mittaus on käynnissä valitulla autolla. Valmistenumero tarkistetaan, kun auto lähettää sen.
      key = "m" + S.mitattava_auto.id;
      html = `<div class="card aloitus"><div class="aloitus-tila">Mittaus käynnissä</div>
        <div class="aloitus-auto">${esc(S.mitattava_auto.nimi)}</div>
        <p class="small muted" style="margin:8px 0 0">Auto tarkistetaan valmistenumerosta, kun auto lähettää sen.</p>
        <div class="napit">${aloitaNappi}</div></div>`;
    } else if (L.vin) {
      key = "v" + L.vin;
      html = `<div class="card aloitus"><div class="aloitus-tila">Autoa ei ole vielä tallennettu</div>
        <div class="small muted" style="margin-top:6px">Valmistenumero ${esc(L.vin)} luettiin autosta.</div>
        <div class="napit"><a class="btn primary" href="#/autot/uusi">Lisää auto</a></div></div>`;
    } else if (yhteysOk) {
      const va = this.viimeAuto;
      key = "u" + (va ? va.id : "") + ":" + !!S.mittaus;
      html = `<div class="card aloitus"><div class="aloitus-tila"><span class="pyorii" aria-hidden="true"></span>Tunnistetaan autoa…</div>
        ${va ? `<div class="small muted" style="margin-top:10px">Viimeksi mitattu</div><div class="aloitus-auto" style="margin-top:2px">${esc(va.nimi)}</div>` : ""}
        <p class="small muted" style="margin:8px 0 0">Voit aloittaa heti. Auto tarkistetaan valmistenumerosta mittauksen aikana.</p>
        <div class="napit">${aloitaNappi}${va && !S.mittaus ? `<a class="btn" href="#/mittaus/auto">Valitse toinen auto</a>` : ""}</div></div>`;
    }
    if (ac.dataset.key !== key) { ac.dataset.key = key; ac.innerHTML = html; }
    // kennot
    if (!this._cellT || Date.now() - this._cellT > 2000) {
      this._cellT = Date.now();
      api("/api/kennot").then(r => {
        const b = $("#cellBox");
        if (!b) return;
        b.innerHTML = !S.yhteys.simuloitu && tiedotVanhoja() ? `<div class="empty small">Ei yhteyttä autoon.</div>`
          : r.piilotettu
          ? `<div class="empty small">${r.luettu ? `${r.luettu} kennoryhmän jännitteet luettu.` : "Kennoryhmien jännitteitä luetaan."} Jännitteet ja jännite-ero näkyvät mittauksen aikana ja raportissa.</div>`
          : cellSvg(r.kennot);
      });
    }
    // väylätesti
    const vt = S.vaylatesti;
    const restricted = vt && !vt.kyselyt && !vt.kunnossa && vt.kehyksia > 300 &&
      !vt.viestit.some(r => r.pakollinen && r.nakyy) && vt.viestit.some(r => r.nakyy);
    // Kyselyihin perustuva merkki: muut ohjainlaitteet vastaavat, mutta akunhallinta ei.
    const bmsHiljaa = vt && vt.kyselyt && !vt.kunnossa && !vt.viestit.some(r => r.pakollinen && r.nakyy && r.tunniste !== "–");
    if (vt) {
      $("#busBox").innerHTML = `
        ${!vt.kunnossa && !S.yhteys.simuloitu && tiedotVanhoja() ? `<div class="notice warn"><b>Yhteys autoon on katkennut.</b> Yhteys palautuu itsestään, kun sovitin on kiinni ja auto hereillä.</div>` :
          vt.laatu && vt.laatu.tila === "heikko" && !vt.puuttuvat.length ? laatuIlmoitus(vt.laatu) :
          vt.laatu && vt.laatu.tila === "odottaa" && !vt.puuttuvat.length ? `<div class="notice warn"><b>Lukulaitteen tiedonsiirtoa tarkistetaan.</b> Mittauksen voi aloittaa muutaman sekunnin kuluttua, kun tiedot tulevat luotettavasti.</div>` :
          vt.kunnossa ? `<div class="notice good"><b>Yhteys toimii.</b> Kaikki mittauksessa tarvittavat tiedot vastaanotetaan.${L.platform_name ? ` Viestiarkkitehtuuri: ${esc(L.platform_name)}.` : ""}</div>` :
          (restricted ? `<div class="notice bad"><b>Tämä liitäntä ei välitä akun tietoja.</b> Autosta tulee viestejä, mutta vain muutama tieto, kuten nopeus ja virtatila. Kytke sovitin Teslan diagnostiikkaliittimeen välikaapelilla. Liitin on keskikonsolin takapäässä takamatkustajien puolella paneelin takana: vuosien 2019–2020 autoissa 20-pinninen ja 2021 alkaen 26-pinninen. <a href="#/ohjeet/yhdistaminen">Ohje</a></div>` :
          bmsHiljaa ? `<div class="notice warn"><b>Akunhallinta ei vielä vastaa.</b> Käynnistä auto (READY tai virta päällä) ja varmista, että yhdistettäessä on valittu auton oikea malli.</div>` :
          `<div class="notice warn"><b>Tietoja saatu ${vt.saatu}/${vt.tarvitaan}.</b> Odota hetki. Puuttuvat tiedot on merkitty alla. ${vt.kyselyt ? "Jos ne eivät ilmesty minuutin kuluessa, tarkista, että auto on käynnissä (READY) ja malli on oikea." : "Jos ne eivät ilmesty minuutin kuluessa, auto ei lähetä niitä tähän liitäntään."}</div>`)}
        ${vt.kunnossa && !this.busAuki ? `<div class="row" style="margin-top:10px"><button class="btn sm" id="busAuki" type="button">Näytä vastaanotetut tiedot</button></div>` : `
        <table class="t ${this.tech ? "tech" : ""}"><tr><th>Tieto</th><th class="techcol">Tunniste</th><th class="num techcol">Taajuus</th><th></th></tr>
        ${vt.viestit.map(r => `<tr><td>${esc(r.kuvaus)}${r.pakollinen ? "" : ' <span class="muted small">(lisätieto)</span>'}</td><td class="muted techcol">${r.tunniste}</td>
          <td class="num techcol">${r.taajuus_hz ? n(r.taajuus_hz, 1) + " Hz" : "–"}</td>
          <td class="num">${r.maara && !r.nakyy ? `<span class="pill warn">${esc(r.maara)}</span>` : r.nakyy ? `<span class="pill good">${r.maara ? esc(r.maara) : (vt.kyselyt ? "Vastaa" : "Vastaanotetaan")}</span>` : (r.pakollinen ? `<span class="pill warn">${vt.kyselyt ? "Ei vastaa" : "Ei näy"}</span>` : `<span class="pill">${vt.kyselyt ? "Ei vastaa" : "Ei näy"}</span>`)}</td></tr>`).join("")}
        </table>
        <div class="row" style="margin-top:10px"><button class="btn sm" id="techT" type="button">${this.tech ? "Piilota tekniset tiedot" : "Näytä tekniset tiedot"}</button>
          ${S.yhteys.simuloitu ? "" : `<button class="btn sm" id="scanB" type="button">Kartoita väylä</button>`}
          ${vt.kunnossa ? `<button class="btn sm" id="busKiinni" type="button">Piilota</button>` : ""}</div>`}`;
      const ba = $("#busAuki"), bk = $("#busKiinni"), tt = $("#techT");
      if (ba) ba.onclick = () => { this.busAuki = true; this.update(S); };
      if (bk) bk.onclick = () => { this.busAuki = false; this.update(S); };
      if (tt) tt.onclick = () => { this.tech = !this.tech; this.update(S); };
      const sb = $("#scanB");
      if (sb) sb.onclick = () => this.scan();
    }
  },
};
function stat(l, v, u, sub, paa = false) {
  return `<div class="card stat${paa ? " paa" : ""}"><div class="lbl">${esc(l)}</div><div class="val">${v}<small>${u}</small></div><div class="sub">${esc(sub)}</div></div>`;
}
function demoControls() {
  return `<div class="card demo" style="margin-top:14px;padding:12px 14px">
    <div class="row small"><b>Esittelytilan ohjaus</b><span class="muted" id="demoState"></span></div>
    <div class="row" style="margin-top:8px">
      <button class="btn sm" data-d="park">Pysäköity</button>
      <button class="btn sm" data-d="drive">Ajo</button>
      <button class="btn sm" data-d="kiihdytys">Kiihdytykset</button>
      <button class="btn sm" data-d="pikalataus">Pikalataus</button>
      <button class="btn sm" data-d="charge" data-p="7">Lataus 7 kW</button>
      <button class="btn sm" data-d="charge" data-p="11">Lataus 11 kW</button>
      <span class="spacer"></span>
      <label class="small muted">Nopeutus <select id="demoAcc" style="width:auto;padding:4px 8px">
        <option value="1">1×</option><option value="10">10×</option><option value="60">60×</option><option value="300">300×</option><option value="600">600×</option></select></label>
    </div></div>`;
}
function bindDemo(root) {
  $$("[data-d]", root).forEach(b => (b.onclick = () => act(() => api("/api/demo", { method: "POST", body: { tila: b.dataset.d, teho: b.dataset.p ? Number(b.dataset.p) : undefined } })).then(poll)));
  const acc = $("#demoAcc", root);
  if (acc) acc.onchange = () => act(() => api("/api/demo", { method: "POST", body: { nopeutus: Number(acc.value) } }), "Nopeutus muutettu");
}
function updateDemo() {
  const d = S.yhteys.demo, el = $("#demoState");
  if (!d || !el) return;
  el.textContent = " · " + ({ park: "pysäköity", drive: "ajossa", kiihdytys: "kiihdytyksiä", pikalataus: "pikalatauksessa", charge: "latauksessa", sleep: "lepotilassa" }[d.tila] || d.tila);
  const acc = $("#demoAcc");
  if (acc && document.activeElement !== acc) acc.value = String(d.nopeutus);
}

// =====================================================================
// MITTAUS
// =====================================================================
const TYYPPI = {
  pikatarkastus: "Pikatarkastus", kapasiteetti: "Kapasiteettimittaus", taysi: "Täysi akkutesti",
  ajotesti: "Ajotesti", pika_ajo: "Pika-ajotesti", kuormitus: "Kuormitustesti",
  pikalataus: "Pikalataustesti", itsepurkaus: "Itsepurkaustesti",
};
const tyyppi = t => TYYPPI[t] || t;
const AJO_AUKI = ANDROID ? "Älä sulje sovellusta ajon aikana. Mittaus jatkuu, vaikka näyttö sammuu." : "Älä sulje ohjelmaa ajon aikana.";
const AJO_TURVA = ANDROID ? "Älä käytä sovellusta ajon aikana. Aseta puhelin telineeseen tai paikkaan, jossa se ei liiku ajossa." : "Älä käytä ohjelmaa ajon aikana. Aseta tietokone niin, ettei se liiku ajossa.";
// Muut merkit kuin Tesla (akunhallinta vastaa kyselyihin vain, kun auto on päällä tai latautuu)
const PIDA_PAALLA = "Pidä auto käynnistettynä (READY tai virta päällä) tämän vaiheen ajan, muuten akunhallinta ei vastaa kyselyihin. Ilmastointi kannattaa sammuttaa, jotta akun virta pysyy pienenä.";
// Tesla lähettää tiedot itse, kunnes auto nukahtaa: levon aikana kerrotaan, miten sen saa hereille
const HERATA_TESLA = "Jos auto nukahtaa, herätä se avaamalla ovi tai Tesla-sovellus. Mittaus jatkuu itsestään.";
const PHASE_TEXT_KYSELY = {
  lepo_alku: "Pidä auto pysäköitynä. Lepo tasaa kennojännitteet ja antaa tarkan lähtötason. Jos kytket latauksen jo nyt, mittaus siirtyy suoraan lataukseen.",
  odota_lataus: "Aseta latausrajaksi 100 % auton näytöllä tai sovelluksessa. Kytke latauskaapeli ja aloita lataus. Käytä tavallista vaihtovirtalatausta, enintään 11 kW. Pikalatausta ei käytetä, koska suuri virta lisää häviöitä ja lämpenemistä. Ohjelma tunnistaa latauksen alkamisen itse.",
  lepo_ajo_alku: "Pidä auto pysäköitynä, kunnes kennoryhmien jännitteet ovat tasaantuneet. Se kestää yleensä 1–3 minuuttia. Jos lähdet ajamaan aiemmin, mittaus jatkuu normaalisti ja kennoryhmät verrataan ajon jälkeen.",
  lepo_itse_alku: "Pysäköi auto lepojakson ajaksi. Lopuksi ohjelma lukee kaikkien kennoryhmien lähtöjännitteet.",
  lepo_ajo_loppu: "Pysäköi auto, kunnes kennoryhmien jännitteet ovat tasaantuneet. Se kestää yleensä 1–3 minuuttia, minkä jälkeen raportti tehdään. Älä kytke latausta ennen kuin mittaus on valmis.",
};
const PHASE_TEXT = {
  mittarilukema: ["Mittarilukema", "Auto ei ilmoittanut mittarilukemaa. Kirjoita lukema mittaristosta, niin se tulee raporttiin."],
  keruu: ["Tietoja luetaan", "Ohjelma lukee akunhallinnan tiedot ja kaikkien kennoryhmien jännitteet. Pidä auto paikallaan ja sammuta ilmastointi. Tarkastus kestää yleensä 1–3 minuuttia."],
  lepo_alku: ["Akku lepää ennen latausta", "Pidä auto pysäköitynä ja hereillä, mutta sammuta ilmastointi, jotta akun virta laskee alle 3 A. Lepo tasaa kennojännitteet ja antaa tarkan lähtötason. Jos kytket latauksen jo nyt, mittaus siirtyy suoraan lataukseen."],
  odota_lataus: ["Aloita lataus", "Aseta latausrajaksi 100 % Tesla-sovelluksessa tai auton näytöllä. Kytke latauskaapeli ja aloita lataus. Käytä tavallista vaihtovirtalatausta, enintään 11 kW. Pikalatausta ei käytetä, koska suuri virta lisää häviöitä ja lämpenemistä. Ohjelma tunnistaa latauksen alkamisen itse."],
  lataus: ["Lataus käynnissä", "Mittaus jatkuu itsestään, kunnes akunhallinta ilmoittaa akun täydeksi. Älä irrota sovitinta. " + (ANDROID
    ? "Puhelin saa jäädä autoon. Pidä se laturissa, jos lataus kestää pitkään."
    : "Tietokone saa jäädä autoon, kunhan se ei mene lepotilaan.")],
  lepo_loppu: ["Akku lepää latauksen jälkeen", "Lataus on valmis. Älä käytä autoa lepojakson aikana. Kennojännitteet tasaantuvat, ja lopulliset arvot tallennetaan raporttia varten."],
  lepo_ajo_alku: ["Akku lepää ennen ajoa", "Pidä auto pysäköitynä ja hereillä, kunnes kennoryhmien jännitteet ovat tasaantuneet. Sovellus kertoo, kun voit lähteä ajamaan."],
  ajo: ["Aja autoa", "Aja tavalliseen tapaan, kunnes tavoite on saavutettu. Ajon voi jakaa useaan kertaan: valitse Tallenna ja jatka myöhemmin, kun pysäköit, ja jatka mittausta seuraavalla ajokerralla. Voit tarvittaessa ladata ajojen välissä, sillä lataus jätetään laskennan ulkopuolelle. " + AJO_AUKI + " " + AJO_TURVA],
  lepo_ajo_loppu: ["Akku lepää ajon jälkeen", "Pidä auto pysäköitynä ja hereillä, kunnes kennoryhmien jännitteet ovat tasaantuneet. Raportti tehdään itsestään, kun lepo on valmis. Älä kytke latausta ennen kuin mittaus on valmis."],
  kuorma_lepo: ["Lepoarvot", "Pidä auto paikallaan. Ohjelma lukee kennoryhmien lepojännitteet ennen kiihdytyksiä."],
  kuormitus: ["Tee kiihdytykset", "Tee turvallisessa paikassa reippaita kiihdytyksiä, esimerkiksi 30–80 km/h, ja noudata liikennesääntöjä. Ohjelma laskee kiihdytykset itse. Pysäköi auto lopuksi, niin mittaus päättyy. " + AJO_TURVA],
  odota_pikalataus: ["Aloita pikalataus", "Jos autossa on akun esilämmitys, navigoi pikalaturille auton navigaattorilla, jotta akku lämpenee ja teho on vertailukelpoinen. Kytke laturi. Ohjelma tunnistaa latauksen alkamisen itse."],
  pikalataus: ["Pikalataus käynnissä", "Anna latauksen jatkua vähintään 80 %:iin. Mittaus päättyy, kun lataus loppuu, tai voit lopettaa sen painikkeesta."],
  lepo_itse_alku: ["Lepo ja lähtöarvot", "Pysäköi auto ja pidä se hereillä lepojakson ajan. Lopuksi ohjelma lukee kaikkien kennoryhmien lähtöjännitteet."],
  odotus: ["Seisonta", "Auto saa nyt nukkua. Valitse Tallenna ja jatka myöhemmin ja sulje ohjelma. Kun seisonta-aika on kulunut, herätä auto, kytke sovitin ja jatka mittausta Mittaus-sivulta. Älä aja tai lataa autoa seisonnan aikana."],
  itse_loppu: ["Loppuarvot", "Ohjelma lukee kennoryhmien loppujännitteet. Pidä auto paikallaan."],
  valmis: ["Valmis", "Mittaus on valmis."],
};
const TESTIRYHMAT = s => [
  ["Paikallaan", [
    ["pikatarkastus", "Akunhallinnan kapasiteettiarvio, kaikkien kennoryhmien jännitteet, lämpötilat ja elinkaaritiedot. Sopii esimerkiksi kauppatilanteeseen.", "1–3 minuuttia"],
    ["kapasiteetti", `Akun todellinen kapasiteetti mitattuna latauksen aikana. Aloita mahdollisimman tyhjästä akusta, enintään ${s.kapasiteetti_lahto_soc_max} %:n varauksesta.`, "Yleensä 8–14 tuntia"],
    ["itsepurkaus", "Kennoryhmien jännitteet seisonnan alussa ja lopussa. Paljastaa kennoryhmän, joka purkautuu muita nopeammin. LFP-akussa aloitetaan täydestä akusta. Ei anna kuntoprosenttia.", `Yön yli, vähintään ${Math.max(Number(s.itsepurkaus_tunnit) || 0, Number(S && S.itsepurkaus_min_h) || 0)} tuntia`],
  ]],
  ["Ajossa", [
    ["taysi", "Kapasiteetti mitataan kahdesti: purkamalla ajossa ja lataamalla täyteen. Kaksi riippumatonta mittausta antaa tarkimman tuloksen.", "Ajo täydestä akusta alle 15 %:iin ja lataus, yleensä 1–2 päivää"],
    ["ajotesti", `Kapasiteetti mitattuna tavallisessa ajossa. Aloita täydestä akusta ja aja enintään ${s.ajo_loppu_soc} %:n varaukseen. Ajon voi jakaa useaan kertaan, ja välissä voi ladata.`, "Yksi tai useampi ajokerta"],
    ["pika_ajo", `Tarkistaa, vastaako akunhallinnan kapasiteettiarvio ajossa mitattua. Varaus laskee ${s.pika_ajo_soc} %-yksikköä. Ei anna omaa kuntoprosenttia.`, "Noin 1–2 tunnin ajo"],
    ["kuormitus", `Kennoryhmien sisäinen resistanssi ${s.kuormitus_tapahtumat} reippaalla kiihdytyksellä. Paljastaa heikon kennoryhmän tai liitoksen. Edellyttää: varaus 40–80 %, akku 10–30 °C ja lämpötilaero alle 2 °C. Ei anna kuntoprosenttia.`, "Noin 10 minuuttia"],
  ]],
  ["Pikalaturilla", [
    ["pikalataus", "Latausteho, latauskäyrä ja kennoryhmien tasaisuus suurella latausvirralla. Aloita alle 30 %:n varauksesta. Ei anna kuntoprosenttia.", "30–45 minuuttia"],
  ]],
];
const SKIP = {
  lepo_alku: ["Ohita lepo", "Ohitetaanko lepo? Lyhyt lepo heikentää tuloksen tarkkuutta.", "Ohita lepo", true],
  lataus: ["Lopeta lataus tähän", "Lopetetaanko lataus tähän? Kapasiteetti lasketaan siihen asti mitatusta osuudesta.", "Lopeta lataus"],
  lepo_loppu: ["Ohita lepo", "Ohitetaanko lepo? Raportti tehdään nyt, mutta lopulliset arvot luetaan ennen kuin jännitteet ovat tasaantuneet.", "Ohita lepo", true],
  lepo_ajo_alku: ["Ohita lepo", "Ohitetaanko lepo? Mittaus onnistuu, mutta kennoryhmät verrataan silloin vasta ajon jälkeen.", "Ohita lepo", true],
  ajo: ["Ajo on valmis", "Päätetäänkö ajo tähän? Tulos lasketaan tähän asti ajetusta osuudesta, ja lyhyt ajo heikentää tarkkuutta.", "Päätä ajo"],
  lepo_ajo_loppu: ["Ohita lepo", "Ohitetaanko lepo? Raportti tehdään nyt, mutta kennoryhmiä ei silloin arvioida.", "Ohita lepo", true],
  kuorma_lepo: ["Ohita lepoarvot", "Ohitetaanko lepoarvojen lukeminen?", "Ohita lepoarvot"],
  kuormitus: ["Tee raportti nyt", "Lopetetaanko kuormitustesti ja tehdäänkö raportti nyt?", "Tee raportti nyt"],
  pikalataus: ["Tee raportti nyt", "Lopetetaanko pikalataustesti ja tehdäänkö raportti nyt?", "Tee raportti nyt"],
  lepo_itse_alku: ["Ohita lepo", "Ohitetaanko lepo? Lähtöarvot luetaan heti.", "Ohita lepo", true],
};
// "Tallenna ja jatka myöhemmin" vain vaiheissa, joista käyttäjä oikeasti lähtee ja palaa myöhemmin. Levot ovat
// lyhyitä odotuksia, joissa ei ole tallennettavaa.
const TAUKOVAIHEET = new Set(["ajo", "odota_lataus", "odotus"]);

views.mittaus = {
  render(arg) {
    view.innerHTML = `<div class="head"><div><h1>Mittaus</h1><div class="muted" id="mSub">Valitse auto ja mittaus</div></div></div><div id="mBody"></div>`;
    this.mode = null;
    this.valitseAuto = arg === "auto";
  },
  async update(S) {
    if (S.mittaus) {
      // Näkymä vaihtuu samalla sivulla: siirrytään alkuun, ettei sivu jää aloituslomakkeen kohdalle.
      if (this.mode !== "active") { this.mode = "active"; this.renderActive(); window.scrollTo(0, 0); }
      this.updateActive(S);
    } else {
      if (this.mode === "active") {
        const last = this.lastId;
        this.mode = null;
        if (last) { location.hash = `#/mittaukset/${last}`; return; }
      }
      if (this.mode !== "new") { this.mode = "new"; await this.renderNew(); window.scrollTo(0, 0); }
      this.updateNew(S);
    }
  },
  async renderNew() {
    const g = reittiNro;
    if ($("#mSub")) $("#mSub").textContent = "Valitse auto ja mittaus";
    const { ajoneuvot } = await api("/api/ajoneuvot");
    if (g !== reittiNro) return;
    const s = await api("/api/asetukset");
    if (g !== reittiNro) return;
    const b = $("#mBody");
    // Autosta luettu valmistenumero, jota ei ole vielä tallennettu: auto lisätään tässä autosta luetuilla tiedoilla
    const liveVin = (S && S.live && S.live.vin) ? String(S.live.vin).toUpperCase() : "";
    this.renderVin = liveVin;
    if (liveVin && !ajoneuvot.some(v => String(v.vin || "").toUpperCase() === liveVin)) {
      await this.renderQuickAdd(b, liveVin, g);
      return;
    }
    if (!ajoneuvot.length) {
      b.innerHTML = `<div class="card empty"><p>Yhdistä autoon, niin auton tiedot luetaan autosta ja voit aloittaa mittauksen heti. Voit myös lisätä auton käsin.</p><a class="btn" href="#/autot/uusi">Lisää auto käsin</a></div>`;
      return;
    }
    const { mittaukset } = await api("/api/mittaukset");
    if (g !== reittiNro) return;
    // Oletuksena valmistenumerosta tunnistettu auto; ennen tunnistusta viimeksi mitattu auto.
    const va = viimeisinAuto(ajoneuvot, mittaukset);
    const vinAuto = liveVin ? ajoneuvot.find(v => String(v.vin || "").toUpperCase() === liveVin) : null;
    const known = S && S.auto_tunnettu ? S.auto_tunnettu.id : (vinAuto ? vinAuto.id : (va ? va.id : null));
    this.ajoneuvot = ajoneuvot;
    this.autoKasin = false;
    const open = mittaukset.filter(t => t.tila === "kesken");
    b.innerHTML = `
      ${open.length ? `<div class="card"><h2>Kesken olevat mittaukset</h2>
        <p class="small muted">Nämä mittaukset jatkuvat siitä, mihin ne jäivät. Kytke sovitin samaan autoon ja valitse Jatka mittausta.</p>
        ${open.map(t => `<div class="kesken"><b>${esc(tyyppi(t.tyyppi))}</b><div class="small muted">${esc(t.ajoneuvo || "")}${t.rekisteri ? " · " + esc(t.rekisteri) : ""} · <span>aloitettu ${date(t.aloitettu)}</span></div>
          <div class="napit"><button class="btn primary" data-jatka="${t.id}">Jatka mittausta</button><button class="btn danger" data-hylkaa="${t.id}">Peruuta mittaus</button></div></div>`).join("")}</div>` : ""}
      <div id="mWarn"></div>
      <div class="card">
        <h2>1. Valitse auto</h2>
        <select id="mVeh">${ajoneuvot.map(v => `<option value="${v.id}" ${v.id === known ? "selected" : ""}>${esc(v.nimi)}${v.rekisteri ? " · " + esc(v.rekisteri) : ""}${v.vin ? " · " + esc(v.vin) : ""}</option>`).join("")}</select>
        <div id="mVehHint" class="small muted" style="margin-top:8px"></div>
      </div>
      <div class="card">
        <h2>2. Valitse mittaus</h2>
        <div id="mEi" class="notice" style="display:none"></div>
        ${TESTIRYHMAT(s).map(([g, items]) => [g, items.filter(([k]) => !(S.live && (S.live.ei_testit || []).includes(k)))]).filter(([, items]) => items.length).map(([g, items]) => `<h3 class="grp">${g}</h3><div class="choice">${items.map(([k, txt, d]) =>
          `<button data-t="${k}"><div class="ttl">${tyyppi(k)}</div><div class="small muted">${esc(txt)}</div><div class="dur">${esc(d)}<span data-hinta="${k}"></span></div></button>`).join("")}</div>`).join("")}
      </div>
      <div class="card">
        <h2>3. Tiedot raporttiin</h2>
        <div class="grid g3">
          <label class="f"><span>Mittarilukema (km)</span><input id="mOdo" inputmode="numeric" placeholder="Luetaan autosta, jos tyhjä"></label>
          <label class="f"><span>Mittauksen suorittaja</span><input id="mWho" maxlength="80" value="${esc(s.mittaaja)}" placeholder="Nimi tai yritys"></label>
          <label class="f"><span>Lisätiedot</span><input id="mNote" placeholder="Esimerkiksi tilaajan nimi"></label>
        </div>
        <p class="small muted">Mittauksen suorittaja näkyy raportissa ja akveri.fi:n tarkistussivulla. Tulokset luetaan auton akunhallinnasta, eikä niitä voi muuttaa.</p>
        <div class="row"><button class="btn primary" id="mStart" disabled>Aloita mittaus</button><span class="small muted" id="mStartHint"></span></div>
      </div>`;
    const vs = Object.fromEntries(ajoneuvot.map(v => [v.id, v]));
    const hint = () => {
      const v = vs[$("#mVeh").value];
      if (!v) return;
      const o = v.opitut || {};
      $("#mVehHint").innerHTML = [v.malli ? esc(v.malli) : "Malli tunnistetaan ensimmäisessä mittauksessa",
        o.bol_kwh ? `alkuperäinen kapasiteetti ${n(o.bol_kwh)} kWh` : null,
        o.viimeisin_kunto_pct ? `edellinen kunto ${n(o.viimeisin_kunto_pct)} %` : "ei aiempia mittauksia"].filter(Boolean).map(x => `<span>${x}</span>`).join(" · ");
    };
    // Piilotetaan testit, jotka eivät anna todellista tulosta valitun auton mallilla (myös ilman yhteyttä).
    const rajaa = () => {
      const v = vs[$("#mVeh").value] || {};
      const ei = new Set([...(v.ei_testit || []), ...((S && S.live && S.live.ei_testit) || [])]);
      // Piilotetuista testeistä kerrotaan syy: auton akunhallinnan tieto ei riitä niihin, joten kunto mitataan toisella testillä
      const syyt = { ...(v.ei_testit_syyt || {}), ...((S && S.live && S.live.ei_testit_syyt) || {}) };
      const mEi = $("#mEi", b);
      if (mEi) {
        const rivit = [...ei].filter(k => syyt[k]).map(k => `<li><b>${esc(tyyppi(k))}:</b> ${esc(tr(syyt[k]))}</li>`);
        mEi.innerHTML = rivit.length ? `<b>Kaikkia testejä ei tehdä tälle autolle.</b><ul class="small" style="margin:6px 0 0 18px;padding:0">${rivit.join("")}</ul>` : "";
        mEi.style.display = rivit.length ? "" : "none";
      }
      $$(".choice button[data-t]", b).forEach(x => {
        const pois = ei.has(x.dataset.t);
        x.style.display = pois ? "none" : "";
        if (pois && x.classList.contains("sel")) { x.classList.remove("sel"); this.type = null; this.updateNew(S); }
      });
      $$(".choice", b).forEach(c => {
        const nakyy = [...c.querySelectorAll("button[data-t]")].some(x => x.style.display !== "none");
        c.style.display = nakyy ? "" : "none";
        const h = c.previousElementSibling;
        if (h && h.classList.contains("grp")) h.style.display = nakyy ? "" : "none";
      });
    };
    $("#mVeh").onchange = () => { this.autoKasin = true; hint(); rajaa(); }; hint();
    this.vaihdaAuto = id => { $("#mVeh").value = String(id); hint(); rajaa(); };
    if (this.valitseAuto) { this.valitseAuto = false; const sel = $("#mVeh"); sel.scrollIntoView({ block: "center" }); sel.focus(); }
    $$("[data-jatka]", b).forEach(x => (x.onclick = () => act(() => api(`/api/mittaukset/${x.dataset.jatka}/jatka`, { method: "POST" }), "Mittaus jatkuu").then(poll)));
    $$("[data-hylkaa]", b).forEach(x => (x.onclick = async () => {
      if (!(await kysy("Peruutetaanko tallennettu mittaus? Siitä ei tehdä raporttia.", { ok: "Peruuta mittaus", peru: "Säilytä mittaus", vaara: true }))) return;
      act(() => api(`/api/mittaukset/${x.dataset.hylkaa}/hylkaa`, { method: "POST" }), "Mittaus peruutettu").then(() => { this.mode = null; poll(); });
    }));
    $$(".choice button").forEach(btn => (btn.onclick = () => {
      $$(".choice button").forEach(x => x.classList.remove("sel"));
      btn.classList.add("sel");
      this.type = btn.dataset.t;
      this.updateNew(S);
      // Valinnan jälkeen näkyviin tulee seuraava vaihe (raportin tiedot ja Aloita mittaus), jottei sitä tarvitse etsiä.
      const seuraava = $("#mStart") && $("#mStart").closest(".card");
      if (seuraava) setTimeout(() => seuraava.scrollIntoView({ behavior: "smooth", block: "nearest" }), 150);
    }));
    this.type = null;
    rajaa();
    // Mittausten hinnat haetaan palvelimelta: hallinnassa tehty muutos näkyy tässä heti.
    this.hinnat = null; this.maksuton = maksutonJakso();
    if (!(S && S.yhteys.simuloitu)) api("/api/krediitit").then(d => {
      this.hinnat = d.hinnat || null; this.saldo = d.saldo; this.testitili = !!d.testitili; this.maksuton = "maksuton" in d ? !!d.maksuton : maksutonJakso(); this.beta = !!d.beta;
      // Hinta näkyy jokaisessa mittaustyypin kortissa, jotta valinnan voi tehdä hinnan perusteella (maksuttomalla
      // jaksolla hintoja ei näytetä)
      $$("[data-hinta]").forEach(e => { const h = !this.maksuton && this.hinnat && this.hinnat[e.dataset.hinta]; e.innerHTML = h ? ` · <b>${h}</b> ${h === 1 ? "krediitti" : "krediittiä"}` : ""; });
      this.updateNew(S);
    }).catch(() => {});
    $("#mStart").onclick = () => !$("#mWho").value.trim() ? ilmoita("Kirjoita mittauksen suorittaja (nimi tai yritys). Se näkyy raportissa.") : act(() => api("/api/mittaukset", { method: "POST", body: {
      ajoneuvo_id: Number($("#mVeh").value), tyyppi: this.type, mittarilukema: mittaristosta($("#mOdo").value),
      mittaaja: $("#mWho").value.trim(), lisatiedot: $("#mNote").value } }), S && S.yhteys.simuloitu ? "Esittelymittaus aloitettu" : "Mittaus aloitettu").then(poll);
  },
  async renderQuickAdd(b, vin, g) {
    const [r, { mallit }] = await Promise.all([api("/api/vin", { method: "POST", body: { vin } }), api("/api/mallit")]);
    if (g !== reittiNro) return;
    const t = r.tiedot || {};
    const mid = (S && S.live && S.live.malli_id) || (r.malli && r.malli.id) || "";
    const m = mallit.find(x => x.id === mid) || r.malli || null;
    b.innerHTML = `<div class="card" id="qForm">
        <h2>Uusi auto</h2>
        <p class="small muted">Auton tiedot luettiin autosta. Lisää nimi ja rekisterinumero, niin voit aloittaa mittauksen.</p>
        <dl class="kv"><dt>Valmistenumero</dt><dd>${esc(vin)}</dd><dt>Merkki</dt><dd>${esc(t.merkki || merkki(m) || "–")}</dd>
          <dt>Malli ja akku</dt><dd>${m ? esc(m.nimi) : "<span>Valitse malli auton tiedoista</span>"}</dd><dt>Vuosimalli</dt><dd>${esc(t.vuosimalli || "–")}</dd></dl>
        <div class="grid g2" style="margin-top:12px">
          <label class="f"><span>Nimi</span><input name="nimi" placeholder="${esc(m ? m.nimi : "Esimerkiksi asiakkaan auto")}"></label>
          <label class="f"><span>Rekisterinumero</span><input name="rekisteri"></label>
          <label class="f"><span>Omistaja tai tilaaja</span><input name="omistaja"></label>
        </div>
        <input type="hidden" name="vin" value="${esc(vin)}"><input type="hidden" name="malli_id" value="${esc(m ? m.id : "")}">
        <input type="hidden" name="vuosimalli" value="${esc(t.vuosimalli || "")}">
        <div class="row"><button class="btn primary" id="qSave">Tallenna ja jatka mittaukseen</button><a class="btn" href="#/autot/uusi">Muokkaa kaikkia tietoja</a></div>
      </div>`;
    $("#qSave").onclick = () => {
      const body = form($("#qForm"));
      if (!String(body.nimi || "").trim() && m) body.nimi = m.nimi;   // nimeksi malli, jos nimeä ei annettu
      act(() => api("/api/ajoneuvot", { method: "POST", body }), "Tallennettu").then(() => {
        if (g !== reittiNro) return;
        this.mode = "new";
        this.renderNew();
      });
    };
  },
  updateNew(S) {
    // Uusi valmistenumero luettiin autosta näkymän avaamisen jälkeen: näkymä päivitetään
    const lv = (S && S.live && S.live.vin) ? String(S.live.vin).toUpperCase() : "";
    if (lv && lv !== this.renderVin && !S.auto_tunnettu && !this.quickBusy) {
      this.renderVin = lv;
      this.quickBusy = true;
      Promise.resolve(this.renderNew()).finally(() => { this.quickBusy = false; });
      return;
    }
    const w = $("#mWarn"), st = $("#mStart");
    if (!w || !st) return;
    let msg = "";
    // Auto ei ilmoita akun kuntoa (esim. akunhallinnan vanha ohjelmistoversio): pikatarkastusta ei voi ostaa.
    const puuttuu = !!(S.live && S.live.kunto_puuttuu);
    for (const t of ["pikatarkastus", "pika_ajo"]) {
      const pk = $(`.choice button[data-t="${t}"]`);
      if (!pk) continue;
      pk.classList.toggle("estetty", puuttuu);
      let h = pk.querySelector(".estoteksti");
      if (puuttuu && !h) { h = document.createElement("div"); h.className = "estoteksti small"; h.textContent = "Tämä auto ei ilmoita akun kuntoa. Akun kunto saadaan ajotestillä tai kapasiteettimittauksella."; pk.appendChild(h); }
      if (!puuttuu && h) h.remove();
    }
    // Valmistenumero tarkistetaan heti, kun auto on lähettänyt sen: väärää autoa ei voi mitata vahingossa.
    const sel = $("#mVeh");
    if (sel && S.auto_tunnettu && !this.autoKasin && sel.value !== String(S.auto_tunnettu.id)) this.vaihdaAuto(S.auto_tunnettu.id);
    const valittu = sel && (this.ajoneuvot || []).find(v => String(v.id) === sel.value);
    const vinEri = !!(S.live && S.live.vin && valittu && valittu.vin && valittu.vin !== S.live.vin);
    const vanha = paivitysPakollinen();
    if (vanha) msg = "";   // sivun yläreunan päivitysilmoitus kertoo syyn; aloitus on estetty
    else if (vinEri) msg = `<div class="notice warn"><b>Valittu auto ei ole kytketty auto.</b> Autosta luettiin valmistenumero ${esc(S.live.vin)}, valitun auton valmistenumero on ${esc(valittu.vin)}. Valitse oikea auto.</div>`;
    else if (puuttuu && ["pikatarkastus", "pika_ajo"].includes(this.type)) msg = `<div class="notice warn"><b>Mittaus ei ole saatavilla tälle autolle.</b> Auton akunhallinta ei ilmoita akun kuntoa. Valitse ajotesti tai kapasiteettimittaus.</div>`;
    else if (!S.yhteys.kaynnissa) msg = `<div class="notice warn"><b>Ei yhteyttä autoon.</b> Yhdistä sovittimeen <a href="#/yleiskuva">Yleiskuva</a>-sivulla.</div>`;
    else if (S.vaylatesti && S.vaylatesti.laatu && S.vaylatesti.laatu.tila === "heikko" && !(S.vaylatesti.puuttuvat || []).length) msg = laatuIlmoitus(S.vaylatesti.laatu);
    else if (S.vaylatesti && S.vaylatesti.laatu && S.vaylatesti.laatu.tila === "odottaa" && !(S.vaylatesti.puuttuvat || []).length) msg = `<div class="notice warn">Lukulaitteen tiedonsiirtoa tarkistetaan…</div>`;
    else if (!S.vaylatesti || !S.vaylatesti.kunnossa) msg = `<div class="notice warn">Odotetaan akun tietoja autosta…</div>`;
    else if (this.type === "kapasiteetti" && S.live.soc_ui > 15) msg = `<div class="notice warn">Akun varaus on ${n(S.live.soc_ui)} %. Tarkin tulos saadaan, kun lataus aloitetaan enintään 15 %:n varauksesta. Voit silti aloittaa mittauksen.</div>`;
    else if ((this.type === "taysi" || this.type === "ajotesti") && S.live.soc_ui != null && S.live.soc_ui < 80) msg = `<div class="notice warn">Akun varaus on ${n(S.live.soc_ui)} %. Tarkin tulos saadaan, kun ajo aloitetaan vähintään 80 %:n varauksesta. Voit silti aloittaa mittauksen.</div>`;
    else if (this.type === "pikalataus" && S.live.soc_ui != null && S.live.soc_ui > 30) msg = `<div class="notice warn">Akun varaus on ${n(S.live.soc_ui)} %. Latauskäyrä saadaan kattavimmin, kun lataus aloitetaan alle 30 %:n varauksesta.</div>`;
    // Mallin tuki on kokeellinen: kerrotaan ennen aloitusta (sama tieto näkyy raportissa ja tarkistussivulla)
    if (!vanha && valittu && valittu.tuki === "kokeellinen" && !S.yhteys.simuloitu)
      msg += `<div class="notice">Tämän automallin tuki on kokeellinen: mallilla ei ole vielä tehty riittävästi mittauksia oikeilla autoilla. Mittaus tehdään samalla menetelmällä kuin muillakin malleilla, ja raportissa kerrotaan tuen olevan kokeellinen.</div>`;
    // Kokeellinen lukulaite: käyttö on käyttäjän vastuulla. Varmistetulla lukulaitteella huomautusta ei näytetä.
    // Tiedonsiirron laatu tarkistetaan jokaisessa mittauksessa lukulaitteesta riippumatta.
    if (!vanha && !S.yhteys.simuloitu && (S.yhteys.tiedot || {}).tuki === "kokeellinen")
      msg += `<div class="notice">${SOVITIN_VASTUU}</div>`;
    // Pitkät mittaukset puhelimella: virransäästö voi pysäyttää sovelluksen yön aikana
    if (!vanha && ANDROID && window.AkveriAndroid.virransaastoPoissa && PITKAT_TESTIT.includes(this.type)) {
      let vapaa = true;
      try { vapaa = window.AkveriAndroid.virransaastoPoissa(); } catch (e) { /* vanha sovellus */ }
      if (!vapaa) msg += `<div class="notice warn"><b>Salli AKVERIn toimia taustalla.</b> Puhelimen virransäästö voi pysäyttää pitkän mittauksen esimerkiksi yön aikana. Valitse virransäästöasetuksista AKVERI ja Älä optimoi (tai Rajoittamaton).<div style="margin-top:8px"><button class="btn" type="button" data-virransaasto>Avaa virransäästöasetukset</button></div></div>`;
    }
    // Mittaavan laitteen tila ennen pitkää mittausta: lataus ja kannettavan kannen sulkeminen
    const lt = S.laite || {};
    if (!vanha && !S.yhteys.simuloitu && PITKAT_TESTIT.includes(this.type)) {
      if (lt.lataa === false)
        msg += `<div class="notice warn"><b>${ANDROID ? "Puhelin ei ole latauksessa." : "Tietokone ei ole verkkovirrassa."}</b> Pitkä mittaus kestää useita tunteja. Kytke laite laturiin, jotta mittaus ei keskeydy akun loppuessa.${ANDROID ? " Jos lukulaite on kytketty USB-porttiin, käytä sovitinta, jossa on erillinen latausportti, tai Bluetooth-lukulaitetta." : ""}</div>`;
      if (lt.kansi_lepo === true)
        msg += `<div class="notice warn"><b>Älä sulje kannettavan kantta mittauksen aikana.</b> Tietokone on asetettu menemään lepotilaan, kun kansi suljetaan, ja mittaus pysähtyisi. Näytön saa sammua: AKVERI pitää tietokoneen hereillä mittauksen ajan.</div>`;
      if (lt.alusta === "windows")
        msg += `<div class="notice">Jos Windows-päivityksiä odottaa asennusta, asenna ne ennen pitkää mittausta, jotta tietokone ei käynnisty uudelleen kesken mittauksen.</div>`;
    }
    // Verrataan edelliseen piirrettyyn tekstiin (selaimen muotoilu ja käännös muuttavat innerHTML:ää): ei turhaa uudelleenpiirtoa
    if (this._wmsg !== msg || !w.isConnected || w.dataset.p !== "1") { w.innerHTML = msg; this._wmsg = msg; w.dataset.p = "1"; }
    const ready = S.yhteys.kaynnissa && S.vaylatesti && S.vaylatesti.kunnossa && this.type && !vinEri && !vanha && !(puuttuu && ["pikatarkastus", "pika_ajo"].includes(this.type));
    st.disabled = !ready;
    const hinta = this.hinnat && this.hinnat[this.type];
    const hylly = this.maksuton || (S.yhteys.simuloitu && maksutonJakso());
    $("#mStartHint").textContent = !this.type ? "Valitse mittauksen tyyppi."
      : hylly ? (S.yhteys.simuloitu ? "Esittelytilan mittaus. Raporttiin tulee ESIMERKKI-leima." : this.testitili ? "Testitili: raporttiin tulee TESTIMITTAUS-leima." : "")
      : S.yhteys.simuloitu ? "Esittelytilan mittaus ei käytä krediittejä."
      : this.testitili ? "Testitili: mittaus ei käytä krediittejä."
      : hinta ? `Hinta ${hinta} ${hinta === 1 ? "krediitti" : "krediittiä"}${this.saldo != null ? ` (sinulla ${this.saldo})` : ""}. Jos mittaus keskeytyy heti alussa, krediitit palautuvat.`
      : "Mittauksen hinta näytetään, kun yhteys AKVERI-palveluun on muodostettu.";
    // Beta-vaihe (akveri.fi:n hallinnassa, erillään myynnistä): BETA-merkintä ja kehitystiedosto jokaisesta mittauksesta
    if (this.type && this.beta && !S.yhteys.simuloitu && !this.testitili) {
      const h = $("#mStartHint");
      h.textContent = (h.textContent ? h.textContent + " " : "") + BETA_VIHJE;
    }
  },
  renderActive() {
    $("#mBody").innerHTML = `
      <div class="steps" id="aSteps"></div>
      <div class="grid g2">
        <div class="card paa"><h2 id="aTitle"></h2><p id="aText"></p><div id="aProg"></div>
          <div class="napit"><button class="btn" id="aSkip"></button><button class="btn" id="aPause" style="display:none">Tallenna ja jatka myöhemmin</button><button class="btn danger" id="aCancel">Peruuta mittaus</button></div>
        </div>
        <div class="card"><h2>Tarkistukset</h2><ul class="checks" id="aChecks"></ul>
          <h3>Mittaus</h3><dl class="kv" id="aKv"></dl></div>
      </div>
      <div id="aDemo"></div>
      <div class="card"><h2>Huomiot</h2><div id="aNotes" class="small muted">Ei huomioita.</div></div>`;
    $("#aCancel").onclick = async () => {
      if (!(await kysy("Peruutetaanko mittaus? Peruutetusta mittauksesta ei tehdä raporttia.", { ok: "Peruuta mittaus", peru: "Jatka mittausta", vaara: true }))) return;
      act(() => api("/api/mittaukset/aktiivinen/keskeyta", { method: "POST" })).then(r => {
        toast(maksutonJakso() ? "Mittaus peruutettu." : { peruttu: "Mittaus peruutettu. Krediitti palautui tilillesi.", peru_odottaa: "Mittaus peruutettu. Krediitti palautuu, kun verkkoyhteys palaa.",
          hyvitettavissa: "Mittaus peruutettu. Jos peruutus johtui AKVERIsta, pyydä hyvitystä mittauksen sivulla." }[r.lupa] || "Mittaus peruutettu");
        this.lastId = null; poll(); });
    };
    $("#aPause").onclick = async () => {
      if (S.mittaus && S.mittaus.tauko_hylkaa && !(await kysy("Tämä auto ei ilmoita energialaskureita, joten tauon aikaista latausta ei voida mitata. Jos mittaus tallennetaan nyt ja sitä jatketaan myöhemmin, tulosta ei voida varmistaa, eikä raporttia tehdä. Anna latauksen jatkua mittauksen loppuun asti.",
        { ok: "Tallenna silti", peru: "Jatka mittausta", peruEnsin: true }))) return;
      act(() => api("/api/mittaukset/aktiivinen/tauko", { method: "POST" }),
        "Mittaus tallennettu. Jatka sitä myöhemmin Mittaus-sivulta.").then(() => { this.lastId = null; poll(); });
    };
    $("#aSkip").onclick = async () => {
      const [, q, ok, lepo] = SKIP[S.mittaus.vaihe] || [];
      if (q && !(await kysy(q, lepo ? { ok, peru: "Odotan", peruEnsin: true } : { ok, peru: "Jatka mittausta" }))) return;
      act(() => api("/api/mittaukset/aktiivinen/ohita", { method: "POST" })).then(poll);
    };
    if (S.yhteys.simuloitu) { $("#aDemo").innerHTML = demoControls(); bindDemo($("#aDemo")); }
  },
  updateActive(S) {
    const m = S.mittaus, L = S.live;
    this.lastId = m.test_id;
    $("#mSub").textContent = tyyppi(m.tyyppi) + ` · kesto ${dur(m.kesto_s)}` + (m.osat > 1 ? ` · osa ${m.osat}` : "");
    const idx = m.vaiheet.findIndex(v => v.id === m.vaihe);
    $("#aSteps").innerHTML = m.vaiheet.map((v, i) => `<div class="s ${i < idx ? "done" : (i === idx ? "now" : "")}">${i + 1}. ${esc(v.nimi)}</div>`).join("");
    let [ttl, txt] = PHASE_TEXT[m.vaihe] || ["", ""];
    if (S.live && S.live.kyselyalusta) {
      // Muut merkit kuin Tesla: akunhallinta vastaa vain, kun auto on päällä tai latautuu
      if (PHASE_TEXT_KYSELY[m.vaihe]) txt = PHASE_TEXT_KYSELY[m.vaihe];
      if (/^(lepo_|kuorma_lepo|itse_loppu|keruu)/.test(m.vaihe)) txt += " " + PIDA_PAALLA;
    } else if (/^(lepo_|itse_loppu)/.test(m.vaihe)) txt += " " + HERATA_TESLA;
    $("#aTitle").textContent = ttl;
    $("#aText").textContent = txt;
    let prog = "";
    if (m.lepo_tavoite_s) {
      const p = Math.min(100, m.lepo_s / m.lepo_tavoite_s * 100);
      prog = `<div class="odota"><svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg><div><b>Odota</b><div class="small muted">Lepoaika ${dur(m.lepo_s)} · tavoite ${dur(m.lepo_tavoite_s)}</div></div></div><div class="bar"><i style="width:${p}%"></i></div>
        ${m.lepo_s === 0 ? `<p class="small muted" style="margin-top:8px">Lepoaika alkaa, kun akun virta on alle 3 A.</p>` : ""}`;
    } else if (m.tasaantuminen) {
      const z = m.tasaantuminen;
      const p = z.valmis ? 100 : Math.min(90, z.lepo_s / Math.max(180, z.min_s || 0) * 100);
      // Tasaantumisen jälkeen kerrotaan aina, mitä vielä luetaan ja kauanko odotus enintään kestää.
      const pt = m.pika_taydennys;
      const enint = s => (s != null && s >= 1 ? ` (enintään ${dur(Math.ceil(s))})` : "");
      const luetaan = (lkm, s) => (lkm === 1 ? `Jännitteet ovat tasaantuneet. Luetaan vielä 1 kennoryhmä${enint(s)}.` : `Jännitteet ovat tasaantuneet. Luetaan vielä ${lkm} kennoryhmää${enint(s)}.`);
      const tila = pt && pt.energia ? `Jännitteet ovat tasaantuneet. Odotetaan vielä akunhallinnan energiatietoja${enint(pt.jaljella_s)}.`
        : pt && pt.puuttuu ? luetaan(pt.puuttuu, pt.jaljella_s)
        : pt && pt.varmistus ? `Jännitteet ovat tasaantuneet. Varmistetaan kennoryhmien lukemat${enint(pt.jaljella_s)}.`
        : z.valmis ? (m.tyyppi === "pikatarkastus" ? "Kennoryhmien jännitteet ovat tasaantuneet. Raporttia tehdään." : "Kennoryhmien jännitteet ovat tasaantuneet.")
        : z.tasaantunut && z.puuttuu ? luetaan(z.puuttuu, z.taydennys_jaljella_s)
        : z.muutos_mv != null ? "Kennoryhmien jännitteet muuttuvat vielä hieman. Mittaus jatkuu itsestään, kun ne pysyvät tasaisina."
        : "";
      prog = `<div class="odota"><svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg><div><b>${z.valmis ? "Lepo valmis" : "Odota"}</b><div class="small muted">${z.valmis ? `Lepoaika ${dur(z.lepo_s)}` : (z.min_s > 180 ? `Lepo kestää tällä autolla vähintään ${n(z.min_s / 60, 0)} minuuttia · nyt ${dur(z.lepo_s).replace(/ /g, "\u00a0")}` : z.lepo_s > 180 ? `Lepo kestää tällä kertaa tavallista pidempään · nyt ${dur(z.lepo_s).replace(/ /g, "\u00a0")}` : `Lepo kestää yleensä 1–3 minuuttia · nyt ${dur(z.lepo_s).replace(/ /g, "\u00a0")}`)}</div></div></div><div class="bar"><i style="width:${p}%"></i></div>
        ${tila ? `<p class="small muted" style="margin-top:8px">${tila}</p>` : ""}
        ${m.tyyppi === "pikatarkastus" && m.kennot_yht ? `<p class="small muted" style="margin-top:4px">Kennoryhmiä luettu ${m.kennot_luettu}/${m.kennot_yht}</p>` : ""}
        ${z.lepo_s === 0 && m.vaihe !== "keruu" ? `<p class="small muted" style="margin-top:8px">Lepoaika alkaa, kun akun virta on alle 3 A.</p>` : ""}`;
    } else if (m.vaihe === "lataus") {
      const p = L.soc_avg || 0;
      prog = `<div class="row small"><span>Varaus ${n(L.soc_ui)} %</span><span class="spacer"></span><span class="muted">alussa ${n(m.lataus_alku_soc)} %</span></div><div class="bar"><i style="width:${p}%"></i></div>
        <div class="grid g3" style="margin-top:14px">
          ${miniStat("Akkuun ladattu", n(m.lataus_kwh, 2), "kWh")}
          ${miniStat("Teho", L.power_kw != null ? n(Math.abs(L.power_kw)) : "–", "kW")}
          ${miniStat("Alustava kapasiteetti", m.arvio_taysi_kwh ? n(m.arvio_taysi_kwh) : "–", "kWh")}
        </div>${m.tauko ? `<div class="notice warn" style="margin-top:12px">Lataus on keskeytynyt. Mittaus jatkuu, kun lataus jatkuu.</div>` : ""}`;
    } else if (m.vaihe === "keruu") {
      const p = m.kennot_yht ? m.kennot_luettu / m.kennot_yht * 100 : 0;
      const kaikki = m.kennot_yht && m.kennot_luettu >= m.kennot_yht;
      prog = `<div class="row small"><span>Kennoryhmiä luettu ${m.kennot_luettu}/${m.kennot_yht || "–"}</span></div><div class="bar"><i style="width:${p}%"></i></div>
        <p class="small muted" style="margin-top:8px">${kaikki ? "Kaikki kennoryhmät on luettu. Tarkastus varmistaa vielä lukemat ja valmistuu automaattisesti." : "Tarkastus valmistuu automaattisesti, kun kaikki tiedot on luettu."}</p>`;
    } else if (m.vaihe === "odota_lataus") {
      prog = `<div class="notice">Odotetaan latauksen alkamista. Varaus nyt ${n(L.soc_ui)} %.</div>`;
    } else if (m.vaihe === "ajo") {
      const a = m.ajo_alku_soc, z = m.ajo_tavoite_soc, c = m.soc_nyt;
      const p = (a != null && z != null && c != null && a > z) ? Math.max(0, Math.min(100, (a - c) / (a - z) * 100)) : 0;
      const lahto = (m.ajo_kwh || 0) < 0.05 && !m.tavoite_saavutettu;
      // "Lepo valmis" vain, jos lepo todella valmistui; jos auto lähti kesken levon, kerrotaan se.
      const lahtoTeksti = m.lepo_tila === "auto_liikkui"
        ? `<div class="notice">Lepo jäi kesken, koska auto lähti liikkeelle. Kennoryhmät verrataan ajon jälkeen.</div>`
        : m.lepo_tila === "ohitettu"
        ? `<div class="notice">Voit lähteä ajamaan. Ajo alkaa itsestään, kun auto liikkuu.</div>`
        : `<div class="notice good lepo-valmis"><b>Lepo valmis.</b> Voit lähteä ajamaan. Ajo alkaa itsestään, kun auto liikkuu.</div>`;
      // Ajojaksot: lataus tai pitkä katko ajon aikana jätetään laskennan ulkopuolelle, ja mittaus jatkuu uudella jaksolla.
      const jakso = m.jakso_odottaa === "lataus"
        ? `<div class="notice" style="margin-bottom:12px"><b>Akkua ladataan.</b> Lataus jätetään laskennan ulkopuolelle. Mittaus jatkuu itsestään, kun lataus päättyy ja jatkat ajoa.</div>`
        : m.jakso_odottaa
        ? `<div class="notice" style="margin-bottom:12px">Mittaus jatkuu uudella ajojaksolla, kun autosta on saatu varaustila ja energiatiedot.</div>`
        : m.odottaa_tietoja
        ? `<div class="notice" style="margin-bottom:12px">Yhteys autoon palasi. Varaustila ja energiatiedot luetaan uudelleen.</div>` : "";
      const matka = m.ajo_jaljella_km != null && !m.tavoite_saavutettu && !m.jakso_odottaa && !lahto
        ? `<p class="small muted" style="margin-top:8px">Tavoitteeseen on arviolta ${n(Math.max(5, Math.round(m.ajo_jaljella_km / 5) * 5), 0)} km.${m.ajojaksot > 1 ? ` Ajojakso ${m.ajojaksot}.` : ""}</p>` : "";
      prog = `${lahto ? lahtoTeksti : ""}${jakso}<div class="row small"><span>Tavoite: ${esc(m.ajo_tavoite)}</span><span class="spacer"></span><span class="muted">alussa ${n(a)} %</span></div><div class="bar"><i style="width:${p}%"></i></div>${matka}
        <div class="grid g3" style="margin-top:14px">
          ${miniStat("Varaus nyt", n(c), "%")}
          ${miniStat("Ajettu", m.ajo_km != null ? n(matkaksi(m.ajo_km), 0) : "–", YKSIKKO)}
          ${miniStat("Energiaa akusta", n(m.ajo_kwh, 1), "kWh")}
        </div>${m.tavoite_saavutettu ? `<div class="notice good" style="margin-top:12px"><b>Tavoite saavutettu.</b> Pysäköi auto, niin mittaus jatkuu lepojaksolla.</div>` : ""}`;
    } else if (m.tyyppi === "kuormitus" && m.vaihe === "kuormitus") {
      const p = Math.min(100, m.kuorma_tapahtumat / m.kuorma_tavoite * 100);
      prog = `<div class="row small"><span>Kiihdytyksiä ${m.kuorma_tapahtumat}/${m.kuorma_tavoite}</span><span class="spacer"></span><span class="muted">suurin teho ${m.teho_max_kw ? n(m.teho_max_kw, 0) + " kW" : "–"}</span></div><div class="bar"><i style="width:${p}%"></i></div>
        ${m.kuorma_tapahtumat >= m.kuorma_tavoite ? `<div class="notice good" style="margin-top:12px">Kiihdytyksiä on riittävästi. Pysäköi auto, niin mittaus päättyy.</div>` : ""}`;
    } else if (m.vaihe === "pikalataus") {
      prog = `<div class="row small"><span>Varaus ${n(m.soc_nyt)} %</span></div><div class="bar"><i style="width:${m.soc_nyt || 0}%"></i></div>
        <div class="grid g3" style="margin-top:14px">
          ${miniStat("Teho akkuun", m.teho_kw != null ? n(Math.max(0, m.teho_kw), 0) : "–", "kW")}
          ${miniStat("Huipputeho", m.huipputeho_kw != null ? n(m.huipputeho_kw, 0) : "–", "kW")}
          ${miniStat("Ladattu akkuun", n(m.lataus_kwh, 1), "kWh")}
        </div>
        <p class="small muted" style="margin-top:10px">Arvot ovat akunhallinnan mittaamia. Auton näytön latausteho ja ladattu energia ovat yleensä hieman suurempia, koska niihin sisältyy myös akun lämmitys ja auton muu sähkönkulutus.</p>`;
    } else if (m.vaihe === "odota_pikalataus") {
      prog = `<div class="notice">Odotetaan pikalatauksen alkamista. Varaus nyt ${n(L.soc_ui)} %.</div>`;
    } else if (m.vaihe === "odotus") {
      const p = Math.min(100, m.odotus_s / m.odotus_tavoite_s * 100);
      prog = `<div class="row small"><span>Seisonta ${dur(m.odotus_s)}</span><span class="spacer"></span><span class="muted">tavoite ${dur(m.odotus_tavoite_s)}</span></div><div class="bar"><i style="width:${p}%"></i></div>`;
    }
    // Kennoryhmien keruu keskiarvoa varten (kuormitus- ja itsepurkaustesti): kerrotaan eteneminen ja enimmäisaika.
    const kk = m.kennokeruu;
    if (kk) {
      prog += kk.odota_lepo
        ? `<div class="notice warn" style="margin-top:12px"><b>Sammuta ilmastointi ja muut sähkölaitteet.</b> Akun virta on nyt ${n(kk.a)} A. Loppuarvot luetaan, kun virta on alle 3 A.</div>`
        : `<div class="row small" style="margin-top:12px"><span>Kennoryhmiä luettu ${kk.luettu}/${kk.yht}</span></div><div class="bar"><i style="width:${Math.round(kk.valmius * 100)}%"></i></div>
           <p class="small muted" style="margin-top:8px">${kk.luettu < kk.yht ? "Luetaan kennoryhmien jännitteitä" : "Kaikki kennoryhmät on luettu. Lukemia kerätään vielä keskiarvoa varten"}${kk.jaljella_s >= 1 ? ` (enintään ${dur(Math.ceil(kk.jaljella_s))})` : ""}.</p>`;
    }
    // Hälytys (esim. yhteys autoon katkesi ajotestin aikana): näkyvä ilmoitus ja äänimerkki kerran hälytystä kohden.
    const hl = S.halytys;
    if (hl) {
      prog = `<div class="notice bad" style="margin-bottom:12px"><b>${esc(hl.otsikko)}.</b> ${esc(hl.teksti)}</div>` + prog;
      if (this.halytysAika !== hl.aika) { this.halytysAika = hl.aika; aaniMerkki(); }
    }
    // Pikatarkastus: akun virta ei ole lepotasolla. Pyydetään sammuttamaan kulutus ja kerrotaan, mitä seuraavaksi tapahtuu.
    const pv = m.pika_virta;
    if (pv) {
      const a = n(pv.a);
      const viesti = pv.lampohallinta
        ? `<b>Akun virta ei laske.</b> Akun virta on nyt ${a} A. Jos ilmastointi on pois päältä, auto todennäköisesti lämmittää tai jäähdyttää akkua. Odota, kunnes se loppuu, tai tee tarkastus myöhemmin. Tarkastus alkaa itsestään, kun virta on alle 3 A.`
        : pv.kuormassa && pv.a < pv.raja
        ? `Akun virta ei laskenut alle 3 A:n, joten kennoryhmät verrataan pienessä kuormassa (nyt ${a} A). Sammuta ilmastointi ja muut sähkölaitteet, jos mahdollista.`
        : pv.kuormassa
          ? `<b>Sammuta ilmastointi ja muut sähkölaitteet.</b> Akun virta on nyt ${a} A. Tarkastus jatkuu, kun virta on alle ${n(pv.raja, 0)} A.`
          : `<b>Sammuta ilmastointi ja muut sähkölaitteet.</b> Akun virta on nyt ${a} A. Tarkastus alkaa, kun virta on alle 3 A.` +
            (pv.vara_s != null && pv.vara_s >= 1 ? ` Jos virta ei laske, tarkastus tehdään pienessä kuormassa ${dur(Math.ceil(pv.vara_s))} kuluttua.` : "");
      prog = `<div class="notice warn" style="margin-bottom:12px">${viesti}</div>` + prog;
    }
    if (m.vaihe === "mittarilukema") {
      // Auto ei ilmoittanut mittarilukemaa: se kysytään ennen raportin tekemistä. Kenttää ei piirretä uudelleen kirjoittaessa.
      if (!$("#aOdo")) {
        $("#aProg").innerHTML = `<label class="f"><span>Mittarilukema (km)</span><input id="aOdo" inputmode="numeric" autocomplete="off"></label>
          <div class="row" style="margin-top:10px"><button class="btn primary" id="aOdoOk">Tee raportti</button><button class="btn" id="aOdoEi">Lukema ei ole tiedossa</button></div>`;
        const laheta = km => act(() => api("/api/mittaukset/aktiivinen/mittarilukema", { method: "POST", body: { mittarilukema: km } })).then(poll);
        $("#aOdoOk").onclick = () => {
          const km = $("#aOdo").value.replace(/\s/g, "");
          if (!/^\d{1,7}$/.test(km)) return ilmoita("Kirjoita mittarilukema numeroina samassa yksikössä kuin mittaristossa. Yksikön voi vaihtaa asetuksista.");
          laheta(kilometreiksi(Number(km)));
        };
        $("#aOdoEi").onclick = () => laheta(null);
        $("#aOdo").focus();
      }
    } else $("#aProg").innerHTML = prog;
    const skip = (SKIP[m.vaihe] || [])[0];
    $("#aSkip").style.display = skip ? "" : "none";
    $("#aSkip").textContent = skip || "";
    $("#aPause").style.display = m.voi_tauottaa && TAUKOVAIHEET.has(m.vaihe) ? "" : "none";
    $("#aChecks").innerHTML = m.tarkistukset.map(c => `<li><span class="ic ${c.ok === true ? "ok" : (c.ok === false ? "no" : "na")}">${c.ok === true ? "✓" : (c.ok === false ? "!" : "·")}</span>
      <div style="flex:1"><div class="row"><span>${esc(c.nimi)}</span><span class="spacer"></span><b>${esc(c.arvo)}</b></div>${c.ohje ? `<div class="small muted">${esc(c.ohje)}</div>` : ""}</div></li>`).join("");
    $("#aKv").innerHTML = `<dt>Varaus</dt><dd>${n(L.soc_ui)} %</dd><dt>Jännite</dt><dd>${n(L.pack_v)} V</dd><dt>${L.pack_i != null && L.pack_i < -0.5 ? "Latausvirta" : "Virta"}</dt><dd>${n(L.pack_i != null && L.pack_i < -0.5 ? -L.pack_i : L.pack_i)} A</dd>
      <dt>Energia akkuun</dt><dd>${n(m.e_in_kwh, 2)} kWh</dd><dt>Energia akusta</dt><dd>${n(m.e_out_kwh, 2)} kWh</dd>
      <dt>Kennoryhmien ero</dt><dd>${L.brick_delta_mv != null ? `${n(L.brick_delta_mv, 0)} mV` : (L.bricks_seen ? "Näkyy tuloksessa" : "–")}</dd>`;
    $("#aNotes").innerHTML = m.huomiot.length ? m.huomiot.map(esc).join("<br>") : "Ei huomioita.";
    if (S.yhteys.simuloitu) updateDemo();
  },
};
// Lyhyt äänimerkki hälytyksestä (Web Audio). Ääni sallitaan, koska käyttäjä on jo painanut painiketta mittauksen alussa.
let _aani = null;
function aaniMerkki() {
  try {
    _aani = _aani || new (window.AudioContext || window.webkitAudioContext)();
    if (_aani.state === "suspended") _aani.resume();
    [0, 0.35, 0.7].forEach(d => {
      const o = _aani.createOscillator(), g = _aani.createGain();
      o.frequency.value = 880;
      g.gain.setValueAtTime(0.25, _aani.currentTime + d);
      g.gain.exponentialRampToValueAtTime(0.001, _aani.currentTime + d + 0.25);
      o.connect(g); g.connect(_aani.destination);
      o.start(_aani.currentTime + d); o.stop(_aani.currentTime + d + 0.26);
    });
  } catch (e) { /* ääni ei ole käytettävissä */ }
}
function miniStat(l, v, u) {
  return `<div class="stat"><div class="lbl">${l}</div><div class="val" style="font-size:20px">${v}<small>${u}</small></div></div>`;
}

// =====================================================================
// AUTOT
// =====================================================================
views.autot = {
  render(arg) {
    if (arg === "uusi") return this.renderForm(null);
    if (arg && location.hash.endsWith("/muokkaa")) {
      return api(`/api/ajoneuvot/${Number(arg)}`).then(v => this.renderForm(v));
    }
    if (arg) return this.renderOne(Number(arg));
    this.renderList();
  },
  async renderList() {
    const g = reittiNro;
    const [{ ajoneuvot }, E] = await Promise.all([api("/api/ajoneuvot"), testitiliKaytossa()]);
    if (g !== reittiNro) return;
    const hasEx = ajoneuvot.some(v => v.opitut && v.opitut.esimerkki);
    view.innerHTML = `<div class="head"><div><h1>Autot</h1><div class="muted">Tallennetut autot ja niiden mittaushistoria</div></div>
      <div class="row">${hasEx || E ? `<button class="btn" id="vEx">${hasEx ? "Poista esimerkkiautot" : "Lisää esimerkkiautot"}</button>` : ""}<a class="btn primary" href="#/autot/uusi">Lisää auto</a></div></div>
      ${hasEx || !E ? "" : `<p class="small muted" style="margin:-8px 0 16px">Esimerkkiautoissa (vähintään yksi auto kustakin tuetusta merkistä) on valmiit raportit kaikista mittaustyypeistä, joten näet heti, miltä kaikki näyttää.</p>`}
      <div class="card" id="vList"></div>`;
    if ($("#vEx")) $("#vEx").onclick = async () => hasEx
      ? ((await kysy("Poistetaanko esimerkkiautot ja niiden mittaukset? Omiin autoihisi ei kosketa.", { ok: "Poista esimerkkiautot", vaara: true })) &&
         act(() => api("/api/esimerkit", { method: "POST", body: { poista: true } }), "Esimerkkiautot poistettu").then(() => this.renderList()))
      : act(() => api("/api/esimerkit", { method: "POST", body: {} }), "Esimerkkiautot lisätty").then(() => this.renderList());
    $("#vList").innerHTML = ajoneuvot.length ? `<table class="t"><tr><th>Auto</th><th class="hide-m">Valmistenumero</th><th>Rekisteri</th><th class="num">Kunto</th><th class="num hide-m">Mittauksia</th><th class="hide-m">Viimeisin</th></tr>
      ${ajoneuvot.map(v => `<tr class="click" data-id="${v.id}"><td><b>${esc(v.nimi)}</b>${v.opitut && v.opitut.esimerkki ? ` <span class="pill">Esimerkki</span>` : ""}<div class="small muted">${esc(v.malli || "Malli tunnistetaan mittauksessa")}</div></td>
        <td class="hide-m">${esc(v.vin || "–")}</td><td>${esc(v.rekisteri || "–")}</td>
        <td class="num">${v.opitut && v.opitut.viimeisin_kunto_pct ? n(v.opitut.viimeisin_kunto_pct) + " %" : "–"}</td>
        <td class="num hide-m">${v.mittauksia}</td><td class="hide-m">${date(v.viimeisin, false)}</td></tr>`).join("")}</table>`
      : `<div class="empty">Ei tallennettuja autoja.</div>`;
    $$("tr.click").forEach(r => (r.onclick = () => (location.hash = `#/autot/${r.dataset.id}`)));
  },
  async renderForm(v) {
    const g = reittiNro;
    const { mallit } = await api("/api/mallit");
    if (g !== reittiNro) return;
    // Uutta autoa lisättäessä autosta luettu valmistenumero esitäytetään, jos sitä ei ole vielä tallennettu.
    const live = (!v && S && S.live && S.live.vin && !S.auto_tunnettu) ? S.live.vin : "";
    const sel0 = v ? v.malli_id || "" : (S && S.live && S.live.malli_id) || "";
    const brand0 = merkki(mallit.find(m => m.id === sel0)) || "Tesla";
    const bk = v ? { html: `<a class="back" href="#/autot/${v.id}">← ${esc(v.nimi)}</a>` } : backLink("#/autot", "Autot");
    view.innerHTML = `${bk.html}<div class="head"><div><h1>${v ? "Muokkaa autoa" : "Lisää auto"}</h1><div class="muted">Malli tunnistetaan valmistenumerosta. Tarkentuneet tiedot tallentuvat autolle ensimmäisen mittauksen jälkeen.</div></div></div>
      <div class="grid g2">
        <div class="card" id="vForm">
          <label class="f"><span>Valmistenumero (VIN)</span><div class="row" style="flex-wrap:nowrap"><input name="vin" value="${esc(v ? v.vin || "" : live)}" maxlength="17" style="text-transform:uppercase">
            ${S && S.live && S.live.vin ? `<button class="btn sm" id="vRead" type="button">Lue autosta</button>` : ""}</div></label>
          <div class="grid g2">
            <label class="f"><span>Nimi</span><input name="nimi" value="${esc(v ? v.nimi : "")}" placeholder="Esimerkiksi asiakkaan auto"></label>
            <label class="f"><span>Rekisterinumero</span><input name="rekisteri" value="${esc(v ? v.rekisteri || "" : "")}"></label>
            <label class="f"><span>Omistaja tai tilaaja</span><input name="omistaja" value="${esc(v ? v.omistaja || "" : "")}"></label>
            <label class="f"><span>Vuosimalli</span><input name="vuosimalli" inputmode="numeric" value="${esc(v ? v.vuosimalli || "" : "")}"></label>
            <label class="f"><span>Käyttöönottopäivä</span><input name="kayttoonotto" type="date" min="2008-01-01" max="${new Date().toISOString().slice(0, 10)}" value="${esc(isoPvm(v ? v.kayttoonotto : ""))}"><small class="muted">Rekisteriotteesta. Tarvitaan akkutakuun laskemiseen.</small></label>
            <label class="f"><span>Väri</span><input name="vari" value="${esc(v ? v.vari || "" : "")}"></label>
          </div>
          <div class="grid g2">
            <label class="f"><span>Merkki</span><select id="vBrand">${MERKIT.map(b => `<option ${b === brand0 ? "selected" : ""}>${esc(b)}</option>`).join("")}</select></label>
            <label class="f"><span>Malli ja akku</span><select name="malli_id" id="vModel">${malliOptions(mallit, brand0, sel0)}</select></label>
          </div>
          <label class="f"><span>Alkuperäinen kapasiteetti (kWh), jos tiedossa</span><input name="viite_kayttaja" inputmode="decimal" value="${esc(v && v.opitut && v.opitut.viite_kayttaja ? String(v.opitut.viite_kayttaja).replace(".", ",") : "")}" placeholder="Luetaan auton akunhallinnasta"></label>
          <label class="f"><span>Lisätiedot</span><textarea name="lisatiedot">${esc(v ? v.lisatiedot || "" : "")}</textarea></label>
          <div class="row"><button class="btn primary" id="vSave">${v ? "Tallenna" : "Lisää auto"}</button><a class="btn" href="#/autot${v ? "/" + v.id : ""}">Peruuta</a></div>
        </div>
        <div class="card"><h2>Tunnistus</h2><div id="vInfo" class="small muted">Syötä valmistenumero.</div></div>
      </div>`;
    const brandSel = $("#vBrand"), modelSel = $("#vModel");
    const setBrand = (b, keep) => {
      if (!MERKIT.includes(b)) return;
      brandSel.value = b;
      modelSel.innerHTML = malliOptions(mallit, b, keep ? modelSel.value : "");
    };
    brandSel.onchange = () => setBrand(brandSel.value, false);
    const vinInput = $("[name=vin]");
    const decode = async () => {
      const val = vinInput.value.trim();
      if (val.length < 17) { $("#vInfo").innerHTML = "Valmistenumerossa on 17 merkkiä."; return; }
      const r = await api("/api/vin", { method: "POST", body: { vin: val } });
      if (g !== reittiNro) return;
      const t = r.tiedot;
      if (!t.kelvollinen) { $("#vInfo").innerHTML = `<div class="notice warn">${esc(t.virheet.join(" "))}</div>`; return; }
      $("#vInfo").innerHTML = `<dl class="kv"><dt>Valmistaja</dt><dd>${esc(t.valmistaja)}</dd><dt>Malli</dt><dd>${esc(t.malli || "Valitse alta")}</dd>
        <dt>Vuosimalli</dt><dd>${esc(t.vuosimalli || "–")}</dd><dt>Tehdas</dt><dd>${esc(t.tehdas || "–")}</dd>
        <dt>Voimalinja</dt><dd>${esc(t.voimalinja || "–")}</dd><dt>Akku</dt><dd>${esc(t.akkutyyppi || "–")}</dd></dl>
        ${t.huomautus ? `<div class="notice warn" style="margin-top:14px">${esc(t.huomautus)}</div>` : ""}
        ${r.malli ? `<div class="notice" style="margin-top:14px">Todennäköinen mallipohja: <b>${esc(r.malli.nimi)}</b>. <span>Viitekapasiteetti ${n(r.malli.viite_kwh)} kWh</span>${r.malli.likiarvo ? " <span>(likiarvo)</span>" : ""}, ${esc(r.malli.kemia)}${cellsTxt(r.malli.sarjakennot) ? `, <span>${cellsTxt(r.malli.sarjakennot)} kennoryhmää</span>` : ""}.
          <div class="small muted"><span>Peruste:</span> ${r.perusteet.map(x => `<span>${esc(x)}</span>`).join(", ")}. <span>${r.malli.alusta === "sx" ? "Tämän mallin akunhallinta ei ilmoita alkuperäistä kapasiteettia. Syötä se alle, jos tiedät sen." : "Ensimmäinen mittaus varmistaa tiedot auton akunhallinnasta."}</span></div></div>` : (t.merkki && t.merkki !== "Tesla" ? `<div class="notice" style="margin-top:14px">Valmistenumerosta ei voi päätellä mallia ja akun kokoa. <b>Valitse malli alta</b> rekisteriotteen tai myyntitietojen mukaan.</div>` : "")}
        ${r.liitanta ? guideHtml(r.liitanta) : ""}`;
      // Merkki päätellään valmistenumerosta
      const vb = t.merkki || (t.kelvollinen ? "Tesla" : null);
      if (vb && vb !== brandSel.value) setBrand(vb, false);
      const yr = $("[name=vuosimalli]");
      if (!yr.value && t.vuosimalli) yr.value = t.vuosimalli;
    };
    vinInput.oninput = () => { vinInput.value = vinInput.value.toUpperCase(); if (vinInput.value.length === 17) decode(); };
    if (vinInput.value.length === 17) decode();
    const rb = $("#vRead");
    if (rb) rb.onclick = () => { vinInput.value = S.live.vin; decode(); };
    $("#vSave").onclick = () => {
      const body = form($("#vForm"));
      const p = v ? api(`/api/ajoneuvot/${v.id}`, { method: "PUT", body }) : api("/api/ajoneuvot", { method: "POST", body });
      act(() => p, "Tallennettu").then(r => (location.hash = `#/autot/${v ? v.id : r.id}`));
    };
  },
  async renderOne(id) {
    const g = reittiNro;
    const v = await api(`/api/ajoneuvot/${id}`);
    if (g !== reittiNro) return;
    const o = v.opitut || {};
    const m = v.malli || {};
    view.innerHTML = `<a class="back" href="#/autot">← Autot</a><div class="head"><div><h1>${esc(v.nimi)}</h1><div class="muted">${esc(m.nimi || "Malli tunnistetaan ensimmäisessä mittauksessa")}</div></div>
      <div class="row"><button class="btn" id="vEdit">Muokkaa</button><a class="btn primary" href="#/mittaus">Uusi mittaus</a></div></div>
      ${!v.mittaukset.length ? `<div class="notice"><b>Seuraava vaihe:</b> tee autolle pikatarkastus. Ohjelma lukee silloin akunhallinnasta alkuperäisen kapasiteetin, kennoryhmien määrän ja akun tyypin ja tallentaa ne autolle.</div>` : ""}
      <div class="grid g2">
        <div class="card"><h2>Perustiedot</h2><dl class="kv">
          <dt>Valmistenumero</dt><dd>${esc(v.vin || "–")}</dd><dt>Rekisteri</dt><dd>${esc(v.rekisteri || "–")}</dd>
          <dt>Omistaja</dt><dd>${esc(v.omistaja || "–")}</dd><dt>Vuosimalli</dt><dd>${esc(v.vuosimalli || "–")}</dd>
          <dt>Käyttöönottopäivä</dt><dd>${esc(isoPvm(v.kayttoonotto) ? date(Date.parse(isoPvm(v.kayttoonotto) + "T12:00:00") / 1000, false) : (v.kayttoonotto || "–"))}</dd>
          <dt>Tehdas</dt><dd>${esc((v.vin_tiedot || {}).tehdas || "–")}</dd><dt>Voimalinja</dt><dd>${esc((v.vin_tiedot || {}).voimalinja || "–")}</dd></dl></div>
        <div class="card"><h2>Akku</h2><dl class="kv">
          <dt>Akkutyyppi</dt><dd>${esc(m.kennotyyppi || m.kemia || o.kemia || "–")}</dd>
          <dt>Kennoryhmiä</dt><dd>${esc(o.kennoryhmat || cellsTxt(m.sarjakennot) || "–")}${o.kennoryhmat ? " (mitattu)" : (m.sarjakennot ? " (mallipohja)" : "")}</dd>
          <dt>Alkuperäinen kapasiteetti</dt><dd>${o.bol_kwh ? n(o.bol_kwh) + " kWh (akunhallinta)" : (o.viite_kayttaja ? n(o.viite_kayttaja) + " kWh (ilmoitettu)" : (m.viite_kwh ? n(m.viite_kwh) + " kWh (mallitaulukko)" : "–"))}</dd>
          <dt>Viimeisin kunto</dt><dd>${o.viimeisin_kunto_pct ? n(o.viimeisin_kunto_pct) + " %" : "–"}</dd>
          ${v.malli ? `<dt>Mallin tuki</dt><dd>${v.tuki === "varmistettu" ? "Varmistettu oikeilla autoilla" : "Kokeellinen"}</dd>` : ""}</dl></div>
      </div>
      ${v.malli && v.tuki !== "varmistettu" ? `<div class="notice" style="margin:16px 0">Tämän automallin tuki on kokeellinen: mallilla ei ole vielä tehty riittävästi mittauksia oikeilla autoilla. Mittaukset tehdään samalla menetelmällä kuin muillakin malleilla, ja raportissa kerrotaan tuen olevan kokeellinen.</div>` : ""}
      ${v.liitanta ? `<div class="card">${guideHtml(v.liitanta, true)}</div>` : ""}
      <div class="card"><h2>Mittaukset</h2>${testTable(v.mittaukset)}</div>
      <div class="vaaravyohyke"><button class="btn danger" id="vDel">Poista auto ja sen mittaukset</button></div>`;
    $("#vEdit").onclick = () => (location.hash = `#/autot/${v.id}/muokkaa`);
    bindTestRows();
    $("#vDel").onclick = async () => {
      if (!(await kysy(`Poistetaanko ${v.nimi} ja kaikki sen mittaukset pysyvästi?`, { ok: "Poista auto", vaara: true }))) return;
      act(() => api(`/api/ajoneuvot/${id}`, { method: "DELETE" }), "Auto poistettu").then(() => (location.hash = "#/autot"));
    };
  },
};

function testTable(rows, withCar = false) {
  if (!rows.length) return `<div class="empty">Ei mittauksia.</div>`;
  return `<table class="t"><tr><th class="hide-m">Päivämäärä</th>${withCar ? "<th>Auto</th>" : ""}<th>Mittaus</th><th class="num">Kunto</th><th class="num hide-m">Kapasiteetti</th><th class="num hide-m">Jännite-ero</th><th class="hide-m">Tila</th></tr>
    ${rows.map(t => `<tr class="click" data-tid="${t.id}"><td class="hide-m">${date(t.aloitettu)}</td>${withCar ? `<td>${esc(t.ajoneuvo || "–")}<div class="small muted">${esc(t.rekisteri || "")}</div></td>` : ""}
      <td>${esc(tyyppi(t.tyyppi))}<div class="small muted show-m">${date(t.aloitettu)}</div>${t.osat > 1 ? `<div class="small muted">${t.osat} osaa</div>` : ""}${t.tila !== "valmis" ? `<div class="show-m">${tilaPill(t.tila)}</div>` : ""}</td>
      <td class="num">${t.kunto_pct ? `<span class="pill ${pillClass(t.kunto_luokka)}">${n(t.kunto_pct)} %</span>` : "–"}</td>
      <td class="num hide-m">${t.kapasiteetti_kwh ? n(t.kapasiteetti_kwh) + " kWh" : "–"}</td>
      <td class="num hide-m">${t.ero_mv != null ? n(t.ero_mv, 0) + " mV" : "–"}</td>
      <td class="hide-m">${tilaPill(t.tila)}</td></tr>`).join("")}</table>`;
}
function tilaPill(tila) {
  return { "valmis": '<span class="pill good">Valmis</span>', "käynnissä": '<span class="pill info">Käynnissä</span>', "kesken": '<span class="pill warn">Kesken</span>', "keskeytetty": '<span class="pill">Keskeytetty</span>' }[tila] || `<span class="pill">${esc(tila)}</span>`;
}
function bindTestRows() {
  $$("tr[data-tid]").forEach(r => (r.onclick = () => (location.hash = `#/mittaukset/${r.dataset.tid}`)));
}

// =====================================================================
// MITTAUKSET
// =====================================================================
views.mittaukset = {
  render(arg) { if (arg) return this.renderOne(Number(arg)); this.renderList(); },
  async renderList() {
    const g = reittiNro;
    view.innerHTML = `<div class="head"><div><h1>Mittaukset</h1><div class="muted">Ohjelmaan tallennetut ja tiedostoista avatut mittaukset</div></div>
      <label class="btn primary" style="cursor:pointer">Avaa mittaustiedosto<input type="file" id="tOpen" ${ANDROID ? "" : `accept=".akveri"`} hidden></label></div>
      <div class="card" id="tList"></div>`;
    const { mittaukset } = await api("/api/mittaukset");
    if (g !== reittiNro) return;
    $("#tList").innerHTML = testTable(mittaukset, true);
    bindTestRows();
    $("#tOpen").onchange = async e => {
      const f = e.target.files[0];
      if (!f) return;
      try {
        const r = await upload("/api/mittaukset/avaa", f);
        if (g !== reittiNro) return;
        toast((r.uusi ? "Mittaus avattu tiedostosta" : "Mittaus oli jo ohjelmassa, ja se avattiin")
          + (r.laskettu_uudelleen ? `. Tulos laskettiin uudelleen versiolla ${r.laskettu_uudelleen}.` : ""));
        location.hash = `#/mittaukset/${r.id}`;
      } catch (err) { toast(err.message, true); }
      e.target.value = "";
    };
  },
  async renderOne(id) {
    const g = reittiNro;
    const [t, E] = await Promise.all([api(`/api/mittaukset/${id}`), testitiliKaytossa()]);
    if (g !== reittiNro) return;
    const r = t.tulos || {};
    const y = r.yhteenveto || {};
    const v = t.ajoneuvo || {};
    const done = t.tila === "valmis" && y.teksti;
    const bk = backLink("#/mittaukset", "Mittaukset");
    view.innerHTML = `${bk.html}<div class="head"><div><h1>${esc(tyyppi(t.tyyppi))}</h1>
      <div class="muted">${esc(v.nimi || "")} · ${date(t.aloitettu)}</div></div>
      <div class="row">${done ? `<a class="btn primary" href="/api/mittaukset/${id}/raportti.pdf" target="_blank">Avaa raportti (PDF)</a>` : ""}
        <a class="btn" href="/api/mittaukset/${id}/tiedosto.akveri">Mittaustiedosto</a>
        <a class="btn" href="/api/mittaukset/${id}/data.csv">Mittausdata (CSV)</a>
        <button class="btn" data-ongelma="${id}">Ilmoita ongelmasta</button></div></div>
      ${r.virhe ? `<div class="notice bad">${esc(r.virhe)}</div>` : ""}
      ${t.tulos_odottaa ? `<div class="notice warn"><b>Mittaus on valmis.</b> Tulos ja raportti näytetään, kun raportti on rekisteröity akveri.fi-palveluun. Rekisteröinti tehdään automaattisesti, kun verkkoyhteys on käytettävissä.</div>` : ""}
      ${!done && !r.virhe && !t.tulos_odottaa && !["peruttu", "peru_odottaa", "tarkistus_odottaa", "tarkistettava"].includes((t.lupa || {}).tila) ? (t.tila === "kesken" ? `<div class="notice warn"><b>Mittaus on kesken.</b> Jatka sitä <a href="#/mittaus">Mittaus</a>-sivulta, kun sovitin on kytketty samaan autoon.</div>`
        : `<div class="notice warn">Mittaus on tilassa: ${esc(t.tila)}. Raporttia ei voi muodostaa.</div>`) : ""}
      ${done ? `
      <div class="grid g3">
        ${stat("Akun kunto", n(y.kunto_pct), "%", `${y.kunto_luokka || ""} · ${(y.kunto_lahde || "").toLowerCase()}`)}
        ${stat("Kapasiteetti", n(y.kapasiteetti_kwh), "kWh", y.epavarmuus_kwh ? `±${n(y.epavarmuus_kwh)} kWh · uutena ${n(r.viite.kwh)} kWh` : (y.kunto_lahde === "Akunhallinnan arvio" ? `Akunhallinnan arvio, ei mitattu · uutena ${n(r.viite.kwh)} kWh` : `Uutena ${n(r.viite.kwh)} kWh`))}
        ${stat("Kennoryhmien ero", r.kennot ? n(r.kennot.ero_mv, 0) : "–", r.kennot ? "mV" : "", r.kennot ? r.kennot.luokka : "Ei luettu")}
      </div>
      <div class="card" style="margin-top:16px"><h2>Yhteenveto</h2><p>${esc(y.teksti)}</p>
        ${y.tulkinta ? `<div class="notice"><b>Mitä tulos tarkoittaa:</b> ${esc(y.tulkinta)}</div>` : ""}
        <table class="t arviot"><tr><th>Arvio</th><th>Tulos</th><th class="hide-m">Luokka</th><th class="hide-m">Selite</th></tr>
        ${(r.arviot || []).map(a => `<tr><td>${esc(a.nimi)}</td><td><b>${esc(a.arvo)}</b>${a.luokka ? `<div class="show-m"><span class="pill ${pillClass(a.luokka)}">${esc(a.luokka)}</span></div>` : ""}</td><td class="hide-m">${a.luokka ? `<span class="pill ${pillClass(a.luokka)}">${esc(a.luokka)}</span>` : ""}</td><td class="small muted hide-m">${esc(a.kuvaus)}</td></tr>`).join("")}</table>
        ${(r.huomiot || []).length ? `<h3>Huomiot</h3><ul class="small">${r.huomiot.map(h => `<li>${esc(h)}</li>`).join("")}</ul>` : ""}
      </div>
      ${r.kennot ? `<div class="card"><h2>${esc(r.kennot_otsikko || "Kennoryhmät")}</h2>${cellSvg(r.kennot.jannitteet, r.kennot.poikkeama_raja_mv || 15)}${r.kennot.selite ? `<p class="muted small">${esc(r.kennot.selite)}</p>` : ""}</div>` : ""}` : ""}
      ${done && !t.demo && (t.lupa || {}).tila === "rekisteroity" && !palauteAnnettu(id) ? `<div class="card" id="tPalaute"><h2>Vastasiko tulos odotuksiasi?</h2>
        <p class="small muted">Vastaus auttaa varmistamaan AKVERIn toiminnan tällä automallilla. Vastaukseen liitetään vain automalli ja mittaustyyppi.</p>
        <div class="row"><button class="btn" id="tPalKylla">Kyllä</button><button class="btn" id="tPalEi">Ei</button></div></div>` : ""}
      ${lupaKortti(t)}
      <div class="grid g2" style="margin-top:16px">
        <div class="card"><h2>Tietojen eheys</h2><p class="small muted">Kaikki vastaanotetut viestit on tallennettu muuttamattomina. Tarkistus laskee raakadatan tarkisteen uudelleen ja vertaa sitä raporttiin merkittyyn.</p>
          <div class="small" style="word-break:break-all"><span class="muted">Tarkiste</span> ${esc(t.tarkiste || "–")}</div>
          <div class="row" style="margin-top:10px"><button class="btn sm" id="tVerify">Tarkista raakadata</button>${E ? `<a class="btn sm" href="/api/mittaukset/${id}/raakadata.csv.gz">Lataa raakadata</a>` : ""}<span id="tVerRes" class="small"></span></div></div>
        <div class="card"><h2>Tapahtumat</h2>${tapahtumalista(t.tapahtumat || [])}</div>
      </div>
      ${done ? `<div class="card" style="margin-top:16px"><h2>Tuloksen laskenta</h2>
        <p class="small muted">Tulos on laskettu AKVERIn versiolla ${esc(r.versio || "–")}${r.mittausversio && r.mittausversio !== r.versio ? ` (mittaus tallennettu versiolla ${esc(r.mittausversio)})` : ""}.
        Uudelleenlaskenta käyttää samaa tallennettua mittausdataa ja ohjelman nykyisiä arviointiperusteita. Mittausdata ei muutu.</p>
        <div class="row"><button class="btn sm" id="tRecalc">Laske uudelleen nykyisellä versiolla</button>
        ${t.tyyppi === "taysi" ? `<button class="btn sm" id="tSplit">Jaa kapasiteettimittaukseksi ja ajotestiksi</button>` : ""}
        <span id="tCalcRes" class="small"></span></div></div>` : ""}
      <div class="vaaravyohyke"><button class="btn danger" id="tDel">Poista mittaus</button></div>`;
    const palautaVastaus = async (vastasi) => {
      merkitsePalaute(id);
      $("#tPalaute").remove();
      if (!vastasi) { ilmoitaOngelma(id); return; }
      try { await api("/api/palaute", { method: "POST", body: { kuvaus: "Palaute tuloksesta: tulos vastasi odotuksia.", mittaus: id } }); } catch (e) { /* palaute ei ole välttämätön */ }
      toast("Kiitos palautteesta.");
    };
    if ($("#tPalKylla")) { $("#tPalKylla").onclick = () => palautaVastaus(true); $("#tPalEi").onclick = () => palautaVastaus(false); }
    if ($("#tPoistaPalvelusta")) $("#tPoistaPalvelusta").onclick = async () => {
      if (!(await kysy("Poistetaanko raportin tiedot akveri.fi-palvelusta? Raporttia ei voi sen jälkeen tarkistaa QR-koodilla eikä tunnuksella. Poistoa ei voi perua.", { ok: "Poista tiedot", vaara: true }))) return;
      act(() => api(`/api/mittaukset/${id}/poista-palvelusta`, { method: "POST" }), "Raportin tiedot poistettu palvelusta.").then(() => this.renderOne(id));
    };
    if ($("#tRefund")) $("#tRefund").onclick = () => act(() => api(`/api/mittaukset/${id}/hyvityspyynto`, { method: "POST", body: { syy: $("#tRefundTxt").value } }),
      "Hyvityspyyntö lähetetty. Saat krediitin takaisin, kun pyyntö on käsitelty.").then(() => this.renderOne(id));
    const rc = $("#tRecalc");
    if (rc) rc.onclick = async () => {
      if (!(await kysy("Lasketaanko tulos uudelleen nykyisellä versiolla? Aiemmin tallennetut PDF-raportit eivät muutu, mutta uusi raportti muodostetaan uudella laskennalla.", { ok: "Laske uudelleen" }))) return;
      const res = await act(() => api(`/api/mittaukset/${id}/laske-uudelleen`, { method: "POST" }), "Tulos laskettu uudelleen");
      if (res) this.renderOne(id);
    };
    const sp = $("#tSplit");
    if (sp) sp.onclick = async () => {
      if (!(await kysy("Jaetaanko täysi akkutesti kahdeksi erilliseksi mittaukseksi (kapasiteettimittaus ja ajotesti)? Kumpikin saa oman raportin samasta mittausdatasta. Alkuperäinen täysi testi säilyy ennallaan.", { ok: "Jaa osiin" }))) return;
      const res = await act(() => api(`/api/mittaukset/${id}/jaa`, { method: "POST" }), "Täysi testi jaettu osiin");
      if (res) $("#tCalcRes").innerHTML = res.osat.map(o => o.id ? `<a href="#/mittaukset/${o.id}">${esc(o.nimi)} (nro ${o.id})</a>` : `<span class="muted">${esc(o.syy)}</span>`).join(" · ");
    };
    $("#tVerify").onclick = async () => {
      const res = await act(() => api(`/api/mittaukset/${id}/tarkista`, { aikaraja: 0 }));
      $("#tVerRes").innerHTML = `<span class="pill ${res.ok ? "good" : "bad"}">${esc(res.viesti)}</span> <span class="muted">${res.rivit ? n(res.rivit, 0) + " viestiä" : ""}</span>`;
    };
    $("#tDel").onclick = async () => {
      if (!(await kysy("Poistetaanko mittaus ja sen raakadata pysyvästi?", { ok: "Poista mittaus", vaara: true }))) return;
      act(() => api(`/api/mittaukset/${id}`, { method: "DELETE" }), "Mittaus poistettu").then(() => (location.hash = bk.target));
    };
    // Rekisteröinti tehdään taustalla mittauksen päätyttyä: näkymä päivittyy itsestään, kun tila muuttuu.
    clearTimeout(rekisterointiSeuranta);
    const odottaa = x => !!x.tulos_odottaa || (x.tila === "valmis" && ["varattu", "peru_odottaa", "tarkistus_odottaa"].includes((x.lupa || {}).tila));
    if (odottaa(t)) {
      const hash = location.hash, alku = Date.now();
      const tarkista = async () => {
        if (location.hash !== hash) return;
        try {
          const u = await api(`/api/mittaukset/${id}`);
          if (g !== reittiNro) return;
          if (location.hash !== hash) return;
          if (!!u.tulos_odottaa !== !!t.tulos_odottaa || (u.lupa || {}).tila !== (t.lupa || {}).tila || u.tila !== t.tila) {
            const y0 = window.scrollY;
            await this.renderOne(id);
            window.scrollTo(0, y0);
            return;
          }
        } catch (e) { /* yhteys palaa myöhemmin */ }
        if (Date.now() - alku < 30 * 60000) rekisterointiSeuranta = setTimeout(tarkista, Date.now() - alku < 60000 ? 2000 : 15000);
      };
      rekisterointiSeuranta = setTimeout(tarkista, 2000);
    }
  },
};

// =====================================================================
// OHJEET
// =====================================================================
views.ohjeet = {
  async render(arg) {
    const g = reittiNro;
    view.innerHTML = `<div class="head"><div><h1>Ohjeet</h1><div class="muted">Käyttöönotto, mittaukset ja tulosten tulkinta</div></div>
      <a class="btn" href="/api/ohjeet.pdf" target="_blank">Käyttöohje (PDF)</a></div>
      <div class="guide-wrap"><nav class="toc card" id="gToc"></nav><div id="gBody"></div></div>`;
    const { osiot } = await api("/api/ohjeet");
    if (g !== reittiNro) return;
    $("#gToc").innerHTML = osiot.map((o, i) => `<a href="#/ohjeet/${o.id}" data-id="${o.id}">${i + 1}. ${esc(o.otsikko)}</a>`).join("");
    $("#gBody").innerHTML = osiot.map((o, i) => `<section class="card guide" id="g-${o.id}"><h2>${i + 1}. ${esc(o.otsikko)}</h2>${o.html}</section>`).join("");
    if (arg) {
      const el = document.getElementById("g-" + arg);
      if (el) setTimeout(() => el.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
      $$("#gToc a").forEach(a => a.classList.toggle("active", a.dataset.id === arg));
    }
  },
};

// =====================================================================
// KREDIITIT
// =====================================================================
// ---------- testilupa ja krediitit ----------
const LUPA_TILAT = {
  rekisteroity: ["good", "Rekisteröity", "Raportti on rekisteröity. Vastaanottaja voi tarkistaa sen QR-koodilla tai osoitteessa akveri.fi/v/"],
  varattu: ["warn", "Odottaa rekisteröintiä", "Raportti rekisteröidään tarkistettavaksi, kun mittaus on valmis ja verkkoyhteys on käytettävissä. Tarkistusosoite: akveri.fi/v/"],
  peruttu: ["bad", "Peruttu", "Testilupa peruttiin ja krediitit palautuivat. Mittauksesta ei tehdä raporttia."],
  peru_odottaa: ["warn", "Peruminen odottaa", "Lupa perutaan ja krediitit palautuvat, kun verkkoyhteys palaa."],
  tarkistus_odottaa: ["bad", "Tulosta ei voitu varmistaa", "Mitatut arvot eivät läpäisseet järkevyystarkistusta, joten raporttia ei tehdä. Krediitit palautetaan, kun verkkoyhteys on käytettävissä. Syy näkyy mittauksen tapahtumissa."],
  tarkistettava: ["bad", "Tulosta ei voitu varmistaa", "Mitatut arvot eivät läpäisseet järkevyystarkistusta, joten raporttia ei tehdä. Hyvityspyyntö lähetettiin automaattisesti, ja krediitit palautetaan, kun se on käsitelty. Syy näkyy mittauksen tapahtumissa."],
  osa: ["good", "Osa mittauksesta", "Tämä on osa täydestä akkutestistä. Tarkistettava raportti on koko mittauksen raportti: akveri.fi/v/"],
  tuotu: ["", "Avattu tiedostosta", "Mittaus on avattu mittaustiedostosta. Raportti rekisteröidään sillä laitteella, jolla mittaus tehtiin. Tarkistusosoite: akveri.fi/v/"],
  ei_rekisteroitavissa: ["bad", "Rekisteröinti hylätty", "AKVERI-palvelu ei hyväksynyt raportin rekisteröintiä. Syy näkyy tapahtumissa. Ota tarvittaessa yhteyttä asiakaspalveluun."],
  esimerkki: ["", "Esittelytila", "Esittelytilan mittaus. Raporttiin tulee ESIMERKKI-leima, eikä sitä voi tarkistaa akveri.fi:ssä."],
  vanha: ["", "Ei tarkistettavissa", "Mittaus on tehty ennen raporttien tarkistuspalvelua (versio 2.0), joten raporttia ei voi tarkistaa akveri.fi:ssä."],
  poistettu: ["", "Poistettu palvelusta", "Raportin tiedot on poistettu akveri.fi-palvelusta, joten raporttia ei voi enää tarkistaa. Mittaus ja raportti ovat edelleen tällä laitteella."],
};
// Palaute tuloksesta kysytään kerran mittausta kohden (muistetaan tällä laitteella)
function palauteAnnettu(id) { try { return localStorage.getItem("akveri-palaute-" + id) === "1"; } catch (e) { return true; } }
function merkitsePalaute(id) { try { localStorage.setItem("akveri-palaute-" + id, "1"); } catch (e) { /* */ } }
function lupaKortti(t) {
  const l = t.lupa || {};
  const [cls, otsikko, teksti0] = LUPA_TILAT[l.tila] || LUPA_TILAT.vanha;
  // Myynti hyllyllä tai maksuton mittaus: selitteissä ei puhuta krediiteistä eikä hyvityksistä.
  const HYLLY_TEKSTIT = {
    peruttu: "Mittaus peruttiin. Siitä ei tehdä raporttia.",
    peru_odottaa: "Mittaus perutaan, kun verkkoyhteys palaa.",
    tarkistus_odottaa: "Mitatut arvot eivät läpäisseet järkevyystarkistusta, joten raporttia ei tehdä. Syy näkyy mittauksen tapahtumissa.",
    tarkistettava: "Mitatut arvot eivät läpäisseet järkevyystarkistusta, joten raporttia ei tehdä. Syy näkyy mittauksen tapahtumissa.",
  };
  const teksti = (l.maksuton || maksutonJakso()) && HYLLY_TEKSTIT[l.tila] ? HYLLY_TEKSTIT[l.tila] : teksti0;
  const linkki = l.tunnus && ["rekisteroity", "varattu", "osa", "tuotu"].includes(l.tila) ? `<a href="https://akveri.fi/v/${esc(l.tunnus)}" target="_blank" rel="noopener">${esc(l.tunnus)}</a>` : "";
  return `<div class="card" style="margin-top:16px"><h2>Raportin tarkistus ${cls ? `<span class="pill ${cls}">${otsikko}</span>` : `<span class="pill">${otsikko}</span>`}</h2>
    <p class="small">${esc(teksti)}${linkki}</p>
    ${["tarkistus_odottaa", "tarkistettava"].includes(l.tila) ? (() => {
      const e = [...(t.tapahtumat || [])].reverse().find(x => /^Tulosta ei voitu varmistaa: /.test(x.teksti || ""));
      return e ? `<div class="notice bad small">${esc(e.teksti.replace(/^Tulosta ei voitu varmistaa: /, ""))}</div>` : "";
    })() : ""}
    ${l.testi ? `<div class="notice warn">${maksutonJakso() ? "Testimittaus: tehty testitilillä." : "Testimittaus: tehty testitilillä, ei kuluttanut krediittiä."} Raporttiin tulee TESTIMITTAUS-leima, eikä sitä voi käyttää todistuksena.</div>` : ""}
    ${l.tunnus ? `<p class="small muted">Raportin tunnus ${esc(l.tunnus)}</p>` : ""}
    ${l.hyvitettavissa ? `<h3>Pyydä hyvitystä</h3><p class="small muted">Jos mittaus keskeytyi AKVERIsta johtuvasta syystä (esimerkiksi ohjelma pysähtyi tai yhteys katkesi ohjelman virheen vuoksi), kerro mitä tapahtui. Mittauksen tapahtumaloki lähetetään pyynnön mukana.</p>
      <textarea id="tRefundTxt" rows="3" style="width:100%" maxlength="1500" placeholder="Mitä tapahtui?"></textarea>
      <div class="row" style="margin-top:8px"><button class="btn sm primary" id="tRefund">Lähetä hyvityspyyntö</button></div>` : ""}
    ${l.tila === "rekisteroity" ? `<h3>Tietosuoja</h3><p class="small muted">Voit poistaa raportin tiedot akveri.fi-palvelusta. Tarkistussivu näyttää sen jälkeen, että tiedot on poistettu, eikä raporttia voi enää tarkistaa. Mittaus ja raportti säilyvät tällä laitteella. Poistoa ei voi perua.</p>
      <div class="vaaravyohyke"><button class="btn danger" id="tPoistaPalvelusta">Poista raportti palvelusta</button></div>` : ""}</div>`;
}

views.krediitit = {
  async render() {
    const g = reittiNro;
    const otsikko = mk => `<div class="head"><div><h1>${mk ? "Tili" : "Krediitit"}</h1><div class="muted">${mk ? "Tilin tunnus ja tietosuoja." : "Mittaukset maksetaan krediiteillä. Kunkin mittauksen hinta näkyy ennen aloitusta."}</div></div></div>`;
    view.innerHTML = `${otsikko(maksutonJakso())}<div id="kBody"><div class="card">Haetaan…</div></div>`;
    let d;
    try { d = await api("/api/krediitit"); }
    catch (e) { if (g !== reittiNro) return; $("#kBody").innerHTML = `<div class="notice warn"><b>${maksutonJakso() ? "Tilin tietoja ei saatu." : "Krediittitilannetta ei saatu."}</b> ${esc(e.message)}</div>`; return; }
    if (g !== reittiNro) return;
    const ostot = ANDROID && window.AkveriAndroid.osta;
    const kpl = x => `${x} ${x === 1 ? "krediitti" : "krediittiä"}`;
    const hyvitys = d.hyvitysaikaMin || 60;
    const maksuton = "maksuton" in d ? !!d.maksuton : maksutonJakso();
    // Näkymän otsikko palvelimen tiedon mukaan (myynti hyllyllä: vain tilin tiedot)
    const head = $(".head"); if (head) head.outerHTML = otsikko(maksuton);
    const nav = $('#nav a[data-v="krediitit"]'); if (nav) nav.textContent = maksuton ? "Tili" : "Krediitit";
    $("#kBody").innerHTML = `
      ${maksuton ? "" : `<div class="card ksaldo">
        <div class="lbl">Krediittejä käytettävissä</div>
        <div class="ksaldo-arvo">${esc(d.saldo)}</div>
        ${d.avoimetLuvat ? `<div class="small muted">${d.avoimetLuvat} mittausta kesken</div>` : ""}
      </div>`}
      ${d.versiot && d.versiot.paivitys_pakollinen ? `<div class="notice bad kvali"><b>Päivitä AKVERI.</b> Versio ${esc(d.versiot.nykyinen)} on liian vanha. Mittauksia voi aloittaa vasta, kun AKVERI on päivitetty vähintään versioon ${esc(d.versiot.vahimmaisversio)}.${paivitaNappi() ? `<div style="margin-top:10px">${paivitaNappi()}</div>` : ""}</div>`
        : d.versiot && d.versiot.paivitys_saatavilla ? `<div class="notice kvali">Uusi versio ${esc(d.versiot.uusin)} on saatavilla.${paivitaNappi() ? `<div style="margin-top:10px">${paivitaNappi().replace("btn primary", "btn")}</div>` : ""}</div>` : ""}
      ${d.testitili ? `<div class="notice warn kvali"><b>Testitili.</b> ${maksuton ? "" : "Mittaukset eivät kuluta krediittejä. "}Raportteihin tulee TESTIMITTAUS-leima, ja tarkistussivu näyttää ne testimittauksina.</div>` : ""}
      ${maksuton ? "" : `<div class="card kvali"><h2>Osta krediittejä</h2>
        ${ostot ? `<div class="notice"><b>Tarvitset oman lukulaitteen.</b> Tee yhteystesti autollasi ennen krediittien ostamista. Emme vastaa lukulaitteen toimivuudesta autosi tai sovelluksen kanssa emmekä korvaa sen hankintaa.</div>
          <p class="muted">Maksu tehdään Google Playssa. Krediitit tulevat tilillesi heti, kun Google on vahvistanut maksun.</p>
          <div class="ktuotteet" id="kTuotteet">${(d.tuotteet || []).map(p => `<button class="btn ktuote" data-tuote="${esc(p.tuote)}"><span class="ktuote-n">${p.krediitit}</span><span>${p.krediitit === 1 ? "krediitti" : "krediittiä"}</span></button>`).join("")}</div>
          <p class="small muted" id="kHinnat">Hinnat näkyvät Google Playn ostoikkunassa.</p>`
        : `<p>Krediitit ostetaan AKVERIn Android-sovelluksessa Google Playn kautta. Tällä laitteella käytetään tilin krediittejä.</p>`}
        <div id="kViesti"></div>
      </div>`}
      ${d.hinnat && !maksuton ? `<div class="card kvali"><h2>Mittausten hinnat</h2>
        <table class="t khinnat">${["pikatarkastus", "kapasiteetti", "taysi", "ajotesti", "pika_ajo", "kuormitus", "pikalataus", "itsepurkaus"].filter(k => d.hinnat[k]).map(k => `<tr><td>${esc(tyyppi(k))}</td><td class="num"><b>${kpl(d.hinnat[k])}</b></td></tr>`).join("")}</table>
        <p class="small muted">Krediitit veloitetaan, kun mittaus aloitetaan. Jos mittaus keskeytyy ${hyvitys} minuutin kuluessa alusta, krediitit palautuvat automaattisesti. Myöhemmin keskeytyneestä mittauksesta voit lähettää hyvityspyynnön mittauksen sivulta.</p></div>` : ""}
      <div class="card kvali tietosuoja"><h2>Tili ja tietosuoja</h2>
        <dl class="kv"><dt>Tilitunnus</dt><dd><code>${esc(d.tili)}</code></dd></dl>
        <p class="small muted">${maksuton ? "Tilitunnus yksilöi tämän laitteen tilin akveri.fi-palvelussa. Kerro se asiakaspalvelulle, jos otat yhteyttä mittauksista tai raporteista. Tilin salaista avainta ei näytetä." : "Tilitunnus yksilöi tämän laitteen krediitit. Kerro se asiakaspalvelulle, jos kysyt ostosta tai hyvityksestä. Tilin salaista avainta ei näytetä."}</p>
        <details class="kvali"><summary>Mitä tietoja tilistä tallennetaan</summary>
          ${maksuton ? `<p class="small muted">akveri.fi-palvelussa on tästä tilistä vain satunnainen tilitunnus ja rekisteröityjen raporttien tiedot. Mittaukset ja autot ovat vain tällä laitteella.</p>
          <p class="small muted">Anonyymi mittausaineisto ei sisällä tunnisteita, joten se ei muutu.</p>` : `<p class="small muted">akveri.fi-palvelussa on tästä tilistä vain satunnainen tilitunnus, krediittien kirjanpito, ostot ja rekisteröityjen raporttien tiedot. Mittaukset ja autot ovat vain tällä laitteella.</p>
          <p class="small muted">Krediittien kirjanpito ja ostot säilytetään kirjanpitolain edellyttämän ajan ilman muita tunnisteita. Anonyymi mittausaineisto ei sisällä tunnisteita, joten se ei muutu.</p>`}
          <p class="small"><a href="https://akveri.fi${({ en: "/en/privacy", sv: "/sv/dataskydd" })[typeof KIELI === "string" ? KIELI : "fi"] || "/tietosuoja"}" target="_blank" rel="noopener">Tietosuojaseloste</a></p>
        </details>
        <div class="ktoiminnot"><a class="btn" href="/api/tietosuoja/akveri-tietoni.zip">Lataa tietoni</a></div>
        <div class="vaaravyohyke">
          <p class="small muted"><b>Tilin poisto:</b> ${maksuton ? "tili poistuu, eikä sitä voi palauttaa." : "tili ja sen jäljellä olevat krediitit poistuvat, eikä niitä voi palauttaa."} Voit poistaa samalla rekisteröityjen raporttien tiedot.</p>
          <button class="btn danger" id="kPoistaTili">Poista tili</button>
        </div></div>`;
    $("#kPoistaTili").onclick = async () => {
      if (!(await kysy(maksuton ? "Poistetaanko tili? Poistoa ei voi perua." : `Poistetaanko tili? Tilillä on ${d.saldo} krediittiä, jotka poistuvat tilin mukana eikä niitä voi palauttaa. Poistoa ei voi perua.`, { ok: "Poista tili", vaara: true }))) return;
      const raportit = await kysy("Poistetaanko myös rekisteröityjen raporttien tiedot tarkistuspalvelusta? Valitse Jätä raportit, jos ne jäävät tarkistettaviksi esimerkiksi auton ostajalle.", { ok: "Poista myös raportit", peru: "Jätä raportit", vaara: true });
      try {
        const r = await api("/api/tietosuoja/poista-tili", { method: "POST", body: { vahvista: true, raportit } });
        if (g !== reittiNro) return;
        toast((r.raportteja ? `Tili poistettu. Raportteja poistettu palvelusta: ${r.raportteja}.` : "Tili poistettu.") + (maksuton ? " Sovellus luo uuden tilin, kun aloitat seuraavan mittauksen." : " Sovellus luo uuden tyhjän tilin, kun käytät krediittejä seuraavan kerran."));
        views.krediitit.render();
      } catch (e) { toast(e.message, true); }
    };
    $$("[data-tuote]").forEach(b => (b.onclick = () => {
      $("#kViesti").innerHTML = "";
      try { window.AkveriAndroid.osta(b.dataset.tuote, d.tili); } catch (e) { toast("Ostoa ei voitu aloittaa.", true); }
    }));
  },
};

// Android-sovellus kutsuu tätä, kun Google Play on käsitellyt oston (myös sovelluksen käynnistyessä keskeneräisille ostoille).
window.akveriOsto = async function (tuote, ostotunnus) {
  try {
    const r = await api("/api/krediitit/osto", { method: "POST", body: { tuote, ostotunnus } });
    if (r.odottaa) { toast("Maksu odottaa vahvistusta. Krediitit tulevat tilillesi, kun Google on vahvistanut maksun."); return; }
    try { window.AkveriAndroid.kuluta(ostotunnus); } catch (e) { /* kulutetaan seuraavalla käynnistyksellä */ }
    if (r.hyvitetty) toast(`${r.hyvitetty} ${r.hyvitetty === 1 ? "krediitti" : "krediittiä"} lisätty. Saldo ${r.saldo}.`);
    if (current === views.krediitit) views.krediitit.render();
  } catch (e) {
    toast("Oston kirjaus epäonnistui: " + e.message + " Osto on tallessa Google Playssa, ja se kirjataan uudelleen, kun avaat sovelluksen.", true);
  }
};
window.akveriOstoVirhe = function (viesti) { if (viesti) toast(viesti, true); };

// =====================================================================
// ASETUKSET
// =====================================================================
views.asetukset = {
  async render() {
    const g = reittiNro;
    const [s, E, info, su] = await Promise.all([api("/api/asetukset"), testitiliKaytossa(), api("/api/tietoja"), api("/api/suostumus")]);
    if (g !== reittiNro) return;
    // Käyttötapa: aiemmissa asennuksissa valintaa ei ole, jolloin yritys, jos yrityksen nimi on täytetty
    const kaytto = s.kaytto || (s.yritys_nimi ? "yritys" : "henkilo");
    const valinta = (name, arvo, opts) => `<select name="${name}">${opts.map(([k, t]) => `<option value="${k}" ${arvo === k ? "selected" : ""}>${t}</option>`).join("")}</select>`;
    view.innerHTML = `<div class="head"><div><h1>Asetukset</h1></div>
      <button class="btn primary" id="sSave">Tallenna</button></div>
    <div id="sForm">
      <div class="card"><h2>Kieli ja yksiköt</h2>
        <label class="f"><span>Ohjelman ja raporttien kieli</span><select id="sKieli">${[["fi", "Suomi"], ["en", "English"], ["sv", "Svenska"]].map(([k, t]) => `<option value="${k}" ${KIELI === k ? "selected" : ""}>${t}</option>`).join("")}</select></label>
        <label class="f"><span>Matkan yksikkö</span><select id="sYksikko">${[["km", "Kilometrit"], ["mi", "Mailit"]].map(([k, t]) => `<option value="${k}" ${YKSIKKO === k ? "selected" : ""}>${t}</option>`).join("")}</select></label>
      </div>
      <div class="card"><h2>Ulkoasu</h2>
        <label class="f"><span>Teema</span><select id="sTeema">${[["jarjestelma", "Järjestelmän mukaan"], ["vaalea", "Vaalea"], ["tumma", "Tumma"]].map(([k, t]) => `<option value="${k}" ${teemaValinta() === k ? "selected" : ""}>${t}</option>`).join("")}</select></label>
        <p class="small muted" style="margin:0">Raportit tulostetaan aina vaaleina.</p>
      </div>
      <div class="card"><h2>Raporttien tiedot</h2>
        <div class="valinta" role="radiogroup">
          <label class="check"><input type="radio" name="kaytto" value="henkilo" ${kaytto === "henkilo" ? "checked" : ""}><span><b>Yksityinen käyttö</b><span class="small muted">Raportissa on AKVERIn tunnus ja nimesi mittaajana.</span></span></label>
          <label class="check"><input type="radio" name="kaytto" value="yritys" ${kaytto === "yritys" ? "checked" : ""}><span><b>Yritys</b><span class="small muted">Yrityksen nimi, yhteystiedot ja logo raportin yläreunassa.</span></span></label>
        </div>
        <div id="sYritys" class="grid g2" style="margin-top:14px" ${kaytto === "yritys" ? "" : "hidden"}>
            <label class="f"><span>Yrityksen nimi</span><input name="yritys_nimi" maxlength="80" value="${esc(s.yritys_nimi)}"></label>
            <label class="f"><span>Y-tunnus tai muu yritystunnus</span><input name="yritys_ytunnus" maxlength="20" value="${esc(s.yritys_ytunnus)}"></label>
            <label class="f"><span>Osoite</span><input name="yritys_osoite" maxlength="120" value="${esc(s.yritys_osoite)}" placeholder="Katuosoite, postinumero ja toimipaikka"></label>
            <label class="f"><span>Puhelin</span><input name="yritys_puhelin" maxlength="40" value="${esc(s.yritys_puhelin)}"></label>
            <label class="f"><span>Sähköposti</span><input name="yritys_sahkoposti" maxlength="80" value="${esc(s.yritys_sahkoposti)}"></label>
            <label class="f"><span>Verkkosivu</span><input name="yritys_www" maxlength="80" value="${esc(s.yritys_www)}"></label>
        </div>
        <div class="grid g2" style="margin-top:14px">
          <label class="f"><span id="sNimiOtsikko">${kaytto === "yritys" ? "Mittauksen suorittaja" : "Nimesi"}</span><input name="mittaaja" maxlength="80" value="${esc(s.mittaaja)}" placeholder="Etunimi Sukunimi"></label>
        </div>
        <div id="sLogoRivi" class="row" ${kaytto === "yritys" ? "" : "hidden"}><label class="btn sm" style="cursor:pointer">Valitse logo<input type="file" id="sLogo" accept="image/png,image/jpeg" hidden></label>
          <span class="small muted">${s.logo ? "Logo on käytössä raporteissa." : "Logoa ei ole valittu. Käytä PNG- tai JPEG-kuvaa."}</span>
          ${s.logo ? `<button class="btn sm" id="sLogoDel" type="button">Poista logo</button>` : ""}</div>
      </div>
    </div>
    <div class="card"><h2>Tietosuoja</h2>
      ${E ? `<div class="notice">Testitilin mittaukset lähetetään aina kehitykseen ilman tunnisteita. Valinta koskee muita tilejä.</div>` : ""}
      <div class="valinta"><label class="check"><input type="checkbox" id="sKehitys" ${su.kehitysdata ? "checked" : ""}><span><b>Lähetä mittaustiedostot kehitykseen</b><span class="small muted">${KEHITYSDATA_SELITE}</span></span></label></div>
      <p class="small muted" style="margin-top:10px">${ehtolinkki("ehdot", "Käyttöehdot")} · ${ehtolinkki("tietosuoja", "Tietosuojaseloste")}</p></div>
    <div class="card"><h2>Varmuuskopio</h2>
      <p class="small muted">Ohjelma tekee varmuuskopion automaattisesti kerran viikossa. Tallenna kopio välillä myös muualle.</p>
      <div class="row"><a class="btn" href="/api/yllapito/varmuuskopio" id="bNow">Tee varmuuskopio nyt</a>
        <label class="btn" style="cursor:pointer">Palauta varmuuskopio<input type="file" id="rFile" accept=".zip" hidden></label></div>
      <div id="rRes" style="margin-top:12px"></div>
      <div id="bList" style="margin-top:12px"></div></div>
    <div class="card"><h2>Tietoja</h2>
      <dl class="kv"><dt>Versio</dt><dd>${esc(info.nimi)} ${esc(info.versio)}</dd>
        <dt>Päivitykset</dt><dd>${ANDROID ? "Google Play päivittää AKVERIn automaattisesti." : "Asenna uusi versio vanhan päälle. Tiedot säilyvät."}</dd></dl>
      <details class="small muted" style="margin-top:10px"><summary>Tavaramerkit ja aineistot</summary>
        <p>Viestimäärittelyt perustuvat Tesla-omistajien yhteisön ylläpitämään avoimeen aineistoon. Muiden merkkien kyselyt perustuvat avoimiin aineistoihin (OBD-PIDs-for-HKMC-EVs, evDash, Open Vehicle Monitoring System, Battery-Emulator, py-nissan-leaf-obd-ble ja open-ariya). Tesla, Model 3, Model Y, Model S, Model X ja Cybertruck ovat Tesla, Inc:n tavaramerkkejä; Hyundai, Ioniq ja Kona Hyundai Motor Companyn; Kia, EV6, Niro, e-Niro ja e-Soul Kia Corporationin; Nissan, Leaf ja Ariya Nissan Motor Co:n; Volkswagen, ID.3, ID.4, ID.5, ID.7 ja ID. Buzz Volkswagen AG:n; Škoda, Enyaq ja Elroq Škoda Auto a.s:n; Audi ja Q4 e-tron Audi AG:n; Cupra, Born ja Tavascan SEAT S.A:n sekä MG ja ZS SAIC Motor Corporationin tavaramerkkejä.</p></details>
      <p class="small muted" style="margin-top:8px">AKVERI ei ole minkään autonvalmistajan tekemä eikä hyväksymä.</p></div>
    ${E ? `<div class="card kehittaja"><h2>Kehittäjän työkalut</h2>
      <p class="small muted">Näkyy vain testitileillä.</p>
      <div class="row" style="margin-top:14px"><h3 style="margin:0">Laaduntarkistus</h3><span class="spacer"></span><button class="btn" id="qRun" type="button">Aja tarkistus</button></div>
      <div id="qRes"></div>
      <div class="row" style="margin-top:14px"><h3 style="margin:0">Tapahtumaloki</h3><span class="spacer"></span><button class="btn sm" id="lLoad" type="button">Näytä loki</button></div>
      <pre id="lBox" class="log" hidden></pre>
    </div>` : ""}`;
    const paivitaKaytto = () => {
      const yritys = $('input[name="kaytto"]:checked').value === "yritys";
      $("#sYritys").hidden = !yritys;
      $("#sLogoRivi").hidden = !yritys;
      $("#sNimiOtsikko").textContent = yritys ? "Mittauksen suorittaja" : "Nimesi";
    };
    $$('input[name="kaytto"]').forEach(r => (r.onchange = paivitaKaytto));
    $("#sKehitys").onchange = async e => {
      const paalle = e.target.checked;
      if (!paalle && !(await kysy("Perutaanko suostumus? Jo lähetetyt mittaustiedostot poistetaan palvelusta.", { ok: "Peru suostumus" }))) { e.target.checked = true; return; }
      act(() => api("/api/suostumus", { method: "POST", body: { kehitysdata: paalle } }), paalle ? "Mittaustiedostot lähetetään kehitykseen" : "Suostumus peruttu");
    };
    $("#sSave").onclick = () => act(() => api("/api/asetukset", { method: "POST", body: form($("#sForm")) }), "Asetukset tallennettu").then(() => this.render());
    $("#sYksikko").onchange = async e => {
      try { await api("/api/asetukset", { method: "POST", body: { matkayksikko: e.target.value } }); } catch (x) { toast(x.message, true); return; }
      asetaYksikko(e.target.value); location.reload();
    };
    $("#sTeema").onchange = e => asetaTeema(e.target.value);
    $("#sKieli").onchange = async e => {
      try { await api("/api/kieli", { method: "POST", body: { kieli: e.target.value } }); } catch (x) { toast(x.message, true); return; }
      asetaKieli(e.target.value); location.reload();
    };
    $("#sLogo").onchange = e => {
      const f = e.target.files[0];
      if (!f) return;
      const rd = new FileReader();
      rd.onload = () => act(() => api("/api/logo", { method: "POST", body: { data: rd.result } }), "Logo tallennettu").then(() => this.render());
      rd.readAsDataURL(f);
    };
    const del = $("#sLogoDel");
    if (del) del.onclick = () => act(() => api("/api/logo", { method: "POST", body: { poista: true } }), "Logo poistettu").then(() => this.render());
    this.varmuuskopiot();
    if (E) this.kehittaja();
  },
  varmuuskopiot() {
    $("#rFile").onchange = async e => {
      const f = e.target.files[0];
      if (!f) return;
      const box = $("#rRes");
      try {
        const r = await upload("/api/yllapito/palauta/tarkista", f);
        box.innerHTML = `<div class="notice warn">Varmuuskopio ${date(r.aika)}, versio ${esc(r.versio)}: ${r.autoja} autoa ja ${r.mittauksia} mittausta. Palautus korvaa nykyiset tiedot. Nykyiset tiedot siirretään ensin talteen.</div>
          <button class="btn primary" id="rGo">Palauta varmuuskopio</button>`;
        $("#rGo").onclick = async () => {
          if (!(await kysy("Palautetaanko varmuuskopio? Ohjelma käynnistyy sen jälkeen uudelleen.", { ok: "Palauta" }))) return;
          try {
            await upload("/api/yllapito/palauta", f);
            toast("Varmuuskopio palautettu. Ohjelma käynnistyy uudelleen…");
            waitRestart();
          } catch (err) { toast(err.message, true); }
        };
      } catch (err) {
        box.innerHTML = `<div class="notice bad">${esc(err.message)}</div>`;
      }
      e.target.value = "";
    };
    const list = async () => {
      const r = await api("/api/yllapito/varmuuskopiot");
      const b = $("#bList");
      if (!b) return;
      b.innerHTML = r.varmuuskopiot.length ? `<table class="t"><tr><th>Varmuuskopio</th><th class="num">Koko</th><th></th></tr>
        ${r.varmuuskopiot.map(x => `<tr><td>${date(x.aika)}</td><td class="num">${sizeTxt(x.koko)}</td><td class="num"><a class="btn sm" href="/api/yllapito/varmuuskopiot/${encodeURIComponent(x.nimi)}">Lataa</a></td></tr>`).join("")}</table>`
        : `<div class="small muted">Varmuuskopioita ei ole vielä tehty.</div>`;
    };
    list();
    $("#bNow").onclick = () => { toast("Varmuuskopio tehdään…"); setTimeout(list, 2500); };
  },
  kehittaja() {
    $("#qRun").onclick = async () => {
      const b = $("#qRun");
      b.disabled = true;
      b.textContent = "Tarkistetaan…";
      $("#qRes").innerHTML = `<div class="bar" style="margin-top:12px"><i class="indet"></i></div>`;
      try {
        const r = await api("/api/yllapito/tarkistus", { aikaraja: 0 });
        $("#qRes").innerHTML = `<div class="notice ${STATUS[r.tulos][0]}" style="margin-top:12px"><b>${r.tulos === "ok" ? "Kaikki tarkistukset kunnossa." : (r.tulos === "varoitus" ? "Tarkistus valmis, huomioitavaa löytyi." : "Tarkistuksessa löytyi virheitä.")}</b> ${date(r.aika)}</div>
          <table class="t"><tr><th>Tarkistus</th><th>Tulos</th><th class="hide-m">Tieto</th></tr>
          ${r.tarkistukset.map(c => `<tr><td>${esc(c.nimi)}<div class="small muted show-m">${esc(c.tieto)}</div></td><td><span class="pill ${STATUS[c.tila][0]}">${STATUS[c.tila][1]}</span></td><td class="small muted hide-m">${esc(c.tieto)}</td></tr>`).join("")}</table>`;
      } catch (e) {
        $("#qRes").innerHTML = `<div class="notice bad" style="margin-top:12px">${esc(e.message)}</div>`;
      }
      b.disabled = false;
      b.textContent = "Aja tarkistus uudelleen";
    };
    $("#lLoad").onclick = async () => {
      const r = await api("/api/yllapito/loki");
      const b = $("#lBox");
      b.hidden = false;
      b.textContent = r.loki || "Loki on tyhjä.";
      b.scrollTop = b.scrollHeight;
    };
  },
};
const STATUS = { ok: ["good", "Kunnossa"], varoitus: ["warn", "Huomioitava"], virhe: ["bad", "Virhe"], info: ["", "Tieto"] };
// Vanha Ylläpito-osoite avaa Asetukset
views.yllapito = views.asetukset;

function waitRestart() {
  let n = 0;
  const t = setInterval(async () => {
    n++;
    try { await api("/api/tila"); clearInterval(t); location.reload(); } catch (e) { if (n > 40) clearInterval(t); }
  }, 1000);
}
async function upload(path, file) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file });
  let d = {};
  try { d = await r.json(); } catch (e) { /* */ }
  if (!r.ok) throw new Error(d.virhe || `Virhe ${r.status}`);
  return d;
}
function sizeTxt(b) { return b > 1e6 ? n(b / 1e6, 1) + " Mt" : n(b / 1e3, 0) + " kt"; }

// ---------- sulkeminen ----------
async function quitApp() {
  let body = {};
  if (S && S.mittaus) {
    if (!(await kysy("Mittaus on käynnissä. Ohjelman sulkeminen keskeyttää mittauksen. Suljetaanko silti?\n\nVoit myös vain sulkea ikkunan: mittaus jatkuu taustalla, ja saat sen näkyviin avaamalla ohjelman uudelleen.", { ok: "Sulje AKVERI", vaara: true }))) return;
    body = { vahvistettu: true };
  } else if (!(await kysy("Suljetaanko AKVERI?", { ok: "Sulje" }))) return;
  try { await api("/api/sulje", { method: "POST", body }); } catch (e) { toast(e.message, true); return; }
  clearInterval(pollTimer);
  document.body.innerHTML = `<div style="padding:40px;font-family:Inter,system-ui;color:var(--ink)"><h1>AKVERI on suljettu</h1><p class="muted">Voit sulkea tämän ikkunan.</p></div>`;
  setTimeout(() => {
    if (ANDROID) window.AkveriAndroid.close();
    else if (window.pywebview && window.pywebview.api) window.pywebview.api.sulje();
    else window.close();
  }, 400);
}
$("#quit").onclick = quitApp;

// Windowsin sovellusikkunassa tiedostot avataan oletusohjelmassa ja tallennetaan valittuun paikkaan
document.addEventListener("click", e => {
  const a = e.target.closest && e.target.closest('a[href^="/api/"]');
  if (!a || !window.pywebview || !window.pywebview.api) return;
  e.preventDefault();
  const href = a.getAttribute("href");
  const open = a.target === "_blank";
  window.pywebview.api[open ? "avaa" : "tallenna"](href).then(r => {
    if (r && r.ok && r.polku) toast("Tallennettu: " + r.polku);
    else if (r && !r.ok && !r.peruttu) toast(r.virhe || "Tiedoston käsittely epäonnistui", true);
  });
});
$("#quitM").onclick = e => { e.preventDefault(); document.body.classList.remove("menu-open"); quitApp(); };
$("#navOngelma").onclick = e => { e.preventDefault(); document.body.classList.remove("menu-open"); ilmoitaOngelma(); };
document.addEventListener("click", e => {
  const b = e.target.closest("[data-ongelma]");
  if (b) { e.preventDefault(); ilmoitaOngelma(Number(b.dataset.ongelma) || null); }
});

// ---------- käynnistys ----------
// Kieli: ensimmäisellä käynnistyksellä asiakas valitsee kielen. Valinta tallennetaan ohjelmaan (koskee myös raportteja).
// Käynnistyksen haut yritetään uudelleen, kunnes ohjelma vastaa. Kielivalinta näytetään vain, kun ohjelma kertoo, ettei
// kieltä ole vielä valittu (ei silloin, kun vastaus vain viipyy).
async function haeKunnes(polku) {
  const alku = Date.now();
  for (;;) {
    try { return await api(polku, { aikaraja: 10000 }); } catch (e) { /* ohjelma käynnistyy tai vastaa hitaasti */ }
    if (Date.now() - alku > 1500 && !view.querySelector(".kaynnistyy")) {
      view.innerHTML = `<div class="card kaynnistyy" style="max-width:460px;margin:40px auto;text-align:center"><p class="muted">${
        { fi: "Käynnistetään…", en: "Starting…", sv: "Startar…" }[KIELI] || "Käynnistetään…"}</p><div class="bar"><i class="indet"></i></div></div>`;
    }
    await new Promise(ok => setTimeout(ok, 1000));
  }
}
async function kaynnista() {
  const { kieli: k, matkayksikko: yksikko } = await haeKunnes("/api/kieli");
  if (k && k !== KIELI) { asetaKieli(k); location.reload(); return; }
  if (yksikko && yksikko !== YKSIKKO) { asetaYksikko(yksikko); location.reload(); return; }
  if (!k) { naytaKielivalinta(); return; }
  await alustaKieli();
  if (ANDROID && window.AkveriAndroid.asetaKieli) { try { window.AkveriAndroid.asetaKieli(KIELI); } catch (e) { /* vanha sovellus */ } }
  const su = await haeKunnes("/api/suostumus");
  view.innerHTML = "";
  if (!su.ehdot_hyvaksytty) { naytaEhdot(); return; }
  route();
  poll();
  pollTimer = setInterval(poll, 1000);
}
// Käyttöehdot ja tietosuojaseloste hyväksytään ennen käyttöä (myös, kun ne päivittyvät). Kehitystiedostojen
// lähettäminen on erillinen vapaaehtoinen valinta, joka ei ole käytön ehto.
const SIVUPOLKU = { ehdot: { fi: "/ehdot", en: "/en/terms", sv: "/sv/villkor" }, tietosuoja: { fi: "/tietosuoja", en: "/en/privacy", sv: "/sv/dataskydd" } };
const ehtolinkki = (sivu, teksti) => `<a href="https://akveri.fi${SIVUPOLKU[sivu][KIELI] || SIVUPOLKU[sivu].fi}" target="_blank" rel="noopener">${teksti}</a>`;
// Käyttäjän kirjoittama mittarilukema kilometreiksi (asetuksen yksikkö). Muu kuin luku lähetetään sellaisenaan tarkistettavaksi.
function mittaristosta(teksti) { const s = String(teksti || "").replace(/\s/g, ""); return /^\d{1,7}$/.test(s) ? String(kilometreiksi(Number(s))) : teksti; }
const KEHITYSDATA_SELITE = "Lähetä rekisteröidyistä ja keskeytyneistä mittauksista mittaustiedosto ohjelmiston kehittämiseen. Tiedostosta poistetaan valmistenumero, mittarilukema, sarjanumerot, nimet, rekisterinumero, raportti ja kellonajat. Valinta on vapaaehtoinen, ja sen voi perua asetuksista. Peruminen poistaa jo lähetetyt tiedostot. Beta-vaiheessa mittaustiedosto lähetetään jokaisesta mittauksesta, myös keskeytyneestä, tästä valinnasta riippumatta, eikä peruminen koske beta-vaiheen tiedostoja.";
function naytaEhdot() {
  view.innerHTML = `<div class="card" style="max-width:560px;margin:32px auto">
    <h1>Käyttöehdot ja tietosuoja</h1>
    <p>Hyväksy käyttöehdot ennen kuin käytät AKVERIa. Tietosuojaselosteessa kerrotaan, mitä tietoja käsitellään.</p>
    <p class="small">${ehtolinkki("ehdot", "Käyttöehdot")} · ${ehtolinkki("tietosuoja", "Tietosuojaseloste")}</p>
    <ul class="small">
      <li>Rekisteröidyn raportin tiedot tallennetaan akveri.fi-palveluun, jotta raportin aitouden voi tarkistaa.</li>
      <li>Mittauksista tallennetaan anonyymia aineistoa ohjelmiston kehittämiseen: mittaustulokset, mittauskäyrät, kennoryhmien jännitteet ja tiedot siitä, mihin auto vastasi. Aineistossa ei ole valmistenumeroa, rekisterinumeroa eikä nimiä. Tiedot siitä, mihin auto vastasi, liitetään sovelluksen tiliin ja aikaan, jotta saman auton käyttökerrat voidaan yhdistää.</li>
      <li>Jos mittaat muun kuin oman autosi, varmista, että sinulla on omistajan lupa.</li>
    </ul>
    <div class="valinta" style="margin:14px 0"><label class="check"><input type="checkbox" id="eKehitys"><span><b>Lähetä mittaustiedostot kehitykseen (vapaaehtoinen)</b><span class="small muted">${KEHITYSDATA_SELITE}</span></span></label></div>
    <div class="row"><span class="spacer"></span><button class="btn primary" id="eHyvaksy">Hyväksyn käyttöehdot</button></div></div>`;
  $("#eHyvaksy").onclick = async () => {
    try { await api("/api/suostumus", { method: "POST", body: { ehdot: true, kehitysdata: $("#eKehitys").checked } }); }
    catch (e) { toast(e.message, true); return; }
    route(); poll(); pollTimer = setInterval(poll, 1000);
  };
}
// Laitteen kieli ensimmäiseksi: suomi tai ruotsi, jos laite on niillä, muuten englanti (muut kielet käyttävät englantia).
function kieliJarjestys() {
  const l = String((navigator.languages && navigator.languages[0]) || navigator.language || "").toLowerCase();
  const eka = l.startsWith("fi") ? "fi" : l.startsWith("sv") ? "sv" : "en";
  return [eka, ...["fi", "en", "sv"].filter(k => k !== eka)];
}
function naytaKielivalinta() {
  view.innerHTML = `<div class="card kielivalinta" style="max-width:460px;margin:40px auto;text-align:center">
    <h1>AKVERI</h1><p class="muted">Valitse kieli · Choose your language · Välj språk</p>
    <div class="row" style="justify-content:center;gap:10px;flex-wrap:wrap">
      ${kieliJarjestys().map(k => `<button class="btn ${k === kieliJarjestys()[0] ? "primary" : ""}" data-kieli="${k}">${{ fi: "Suomi", en: "English", sv: "Svenska" }[k]}</button>`).join("")}
    </div><p class="small muted" style="margin-top:14px">Kielen voi vaihtaa myöhemmin asetuksista. · You can change it later in Settings. · Du kan ändra det senare i inställningarna.</p></div>`;
  $$("[data-kieli]").forEach(b => (b.onclick = async () => {
    try { await api("/api/kieli", { method: "POST", body: { kieli: b.dataset.kieli } }); } catch (e) { toast(e.message, true); return; }
    asetaKieli(b.dataset.kieli); location.reload();
  }));
}
kaynnista();
// Google Play: kesken jääneet ostot kirjataan, kun käyttöliittymä on valmis
if (ANDROID && window.AkveriAndroid.palautaOstot) setTimeout(() => { try { window.AkveriAndroid.palautaOstot(); } catch (e) { /* ei Google Playta */ } }, 1500);
