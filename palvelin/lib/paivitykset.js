// paivitykset.js — palvelimen Node.js-version tietoturvapäivitysten ja tuen seuranta.
//
// Palvelin hakee kerran vuorokaudessa Node.js:n julkaisuluettelon (nodejs.org/dist/index.json) ja projektin virallisen
// tukiaikataulun (nodejs/Release, schedule.json). Tapahtuma kirjataan, kun
//   - samaan pääversioon on julkaistu käytössä olevaa uudempi versio, joka korjaa tietoturva-aukkoja (node_paivitys)
//   - pääversion tuki on päättynyt aikataulun mukaan (node_paivitys)
//   - tuki päättyy 90 päivän kuluessa (node_tuki, enintään kerran 30 päivässä).
// Tapahtuma näkyy hallinnassa (Tietoturva), ja omistajalle lähtee sähköposti-ilmoitus. Tuen päättymistä ei päätellä muista
// tiedoista: jos aikataulua ei saada, siitä ei myöskään hälytetä.
'use strict';

const VRK = 86400000, VKO = 7 * VRK;
const LUETTELO = 'https://nodejs.org/dist/index.json';
const AIKATAULU = 'https://raw.githubusercontent.com/nodejs/Release/main/schedule.json';
const ENNAKKO_MS = 90 * VRK;

function vertaa(a, b) {
  const x = String(a).replace(/^v/, '').split('.').map(Number), y = String(b).replace(/^v/, '').split('.').map(Number);
  for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) - (y[i] || 0);
  return 0;
}

// Tuen päättymispäivä virallisesta aikataulusta ('2027-04-30') tai null, jos sitä ei tiedetä.
function tukiPaattyy(aikataulu, nykyinen) {
  const paa = String(nykyinen).replace(/^v/, '').split('.')[0];
  const x = aikataulu && typeof aikataulu === 'object' ? aikataulu['v' + paa] : null;
  return x && /^\d{4}-\d{2}-\d{2}$/.test(String(x.end)) ? x.end : null;
}

// { nykyinen, uusin, turva, tuki: { paattyy, tila: 'paattynyt' | 'paattymassa' } | null } tai null, jos toimia ei tarvita.
function arvioi(luettelo, nykyinen, aikataulu = null, nytMs = Date.now()) {
  if (!Array.isArray(luettelo)) return null;
  const paa = Number(String(nykyinen).replace(/^v/, '').split('.')[0]);
  const sama = luettelo.filter(r => r && typeof r.version === 'string' && Number(r.version.replace(/^v/, '').split('.')[0]) === paa);
  const uudemmat = sama.filter(r => vertaa(r.version, nykyinen) > 0);
  const turva = uudemmat.some(r => r.security === true);
  const uusin = uudemmat.reduce((m, r) => (!m || vertaa(r.version, m) > 0 ? r.version : m), null);
  const paattyy = tukiPaattyy(aikataulu, nykyinen);
  // Versiota tuetaan päättymispäivän loppuun asti.
  const loppu = paattyy ? Date.parse(paattyy + 'T00:00:00Z') + VRK : Infinity;
  const tuki = nytMs >= loppu ? { paattyy, tila: 'paattynyt' } : loppu - nytMs <= ENNAKKO_MS ? { paattyy, tila: 'paattymassa' } : null;
  if (!turva && !tuki) return null;
  return { nykyinen: String(nykyinen), uusin: uusin || String(nykyinen), turva, tuki };
}

const pvm = (s) => s.split('-').reverse().map(Number).join('.');

function luoSeuranta({ valvonta, nyt = () => Date.now(), haku = null, aikatauluHaku = null, nykyinen = process.version }) {
  const ilmoitetut = new Map();
  const haeJson = async (osoite, nimi) => {
    const r = await fetch(osoite, { signal: AbortSignal.timeout(20000), headers: { 'User-Agent': 'akveri-palvelin' } });
    if (!r.ok) throw new Error(`${nimi} ei vastannut (${r.status})`);
    return r.json();
  };
  const hae = haku || (() => haeJson(LUETTELO, 'Node.js-julkaisuluettelo'));
  const haeAikataulu = aikatauluHaku || (() => haeJson(AIKATAULU, 'Node.js-tukiaikataulu'));
  let viimeisin = null;
  function kirjaa(avain, vali, tyyppi, lisatieto) {
    if (ilmoitetut.has(avain) && nyt() - ilmoitetut.get(avain) < vali) return;
    ilmoitetut.set(avain, nyt());
    valvonta.kirjaa(tyyppi, { lisatieto });
  }
  async function tarkista() {
    const luettelo = await hae();
    let aikataulu = null;
    try { aikataulu = await haeAikataulu(); } catch (e) { console.error('[päivitykset]', e.message); }
    const a = arvioi(luettelo, nykyinen, aikataulu, nyt());
    viimeisin = { aika: new Date(nyt()).toISOString(), tulos: a };
    if (!a) return null;
    if (a.turva) kirjaa('turva|' + a.uusin, VKO, 'node_paivitys', `Käytössä on Node.js ${a.nykyinen}. Versio ${a.uusin} korjaa tietoturva-aukkoja. Päivitä palvelimen Node.js ja käynnistä palvelin uudelleen.`);
    if (a.tuki && a.tuki.tila === 'paattynyt') kirjaa('tuki|paattynyt', VKO, 'node_paivitys', `Käytössä on Node.js ${a.nykyinen}, jonka tuki päättyi ${pvm(a.tuki.paattyy)}. Siirry pitkäaikaistuettuun versioon.`);
    if (a.tuki && a.tuki.tila === 'paattymassa') kirjaa('tuki|paattymassa', 30 * VRK, 'node_tuki', `Käytössä on Node.js ${a.nykyinen}, jonka tuki päättyy ${pvm(a.tuki.paattyy)}.`);
    return a;
  }
  return { tarkista, tila: () => viimeisin };
}

module.exports = { luoSeuranta, arvioi, vertaa, tukiPaattyy };
