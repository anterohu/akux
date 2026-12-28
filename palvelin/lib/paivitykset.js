// paivitykset.js — palvelimen Node.js-version tietoturvapäivitysten seuranta.
//
// Palvelin hakee kerran vuorokaudessa Node.js:n julkaisuluettelon (nodejs.org/dist/index.json). Jos samaan
// pääversioon on julkaistu käytössä olevaa uudempi versio, joka korjaa tietoturva-aukkoja, tai jos pääversion
// tuki on päättynyt, siitä kirjataan tietoturvatapahtuma: se näkyy hallinnassa (Tietoturva) ja omistajalle
// lähtee sähköposti-ilmoitus. Samasta asiasta ilmoitetaan enintään kerran viikossa.
'use strict';

const VKO = 7 * 86400000;
const LUETTELO = 'https://nodejs.org/dist/index.json';

function vertaa(a, b) {
  const x = String(a).replace(/^v/, '').split('.').map(Number), y = String(b).replace(/^v/, '').split('.').map(Number);
  for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) - (y[i] || 0);
  return 0;
}

// Luettelosta: { uusin, turva, tukiPaattynyt } käytössä olevalle versiolle tai null, jos päivitystä ei tarvita.
function arvioi(luettelo, nykyinen) {
  if (!Array.isArray(luettelo)) return null;
  const paa = Number(String(nykyinen).replace(/^v/, '').split('.')[0]);
  const sama = luettelo.filter(r => r && typeof r.version === 'string' && Number(r.version.replace(/^v/, '').split('.')[0]) === paa);
  const uudemmat = sama.filter(r => vertaa(r.version, nykyinen) > 0);
  const turva = uudemmat.some(r => r.security === true);
  const uusin = uudemmat.reduce((m, r) => (!m || vertaa(r.version, m) > 0 ? r.version : m), null);
  // Pariton pääversio ei ole pitkäaikaistuettu, ja tuki on päättynyt, kun luettelossa on kaksi uudempaa LTS-pääversiota.
  const ltsPaat = [...new Set(luettelo.filter(r => r && r.lts).map(r => Number(String(r.version).replace(/^v/, '').split('.')[0])))];
  const tukiPaattynyt = paa % 2 === 1 || ltsPaat.filter(p => p > paa).length >= 2;
  if (!turva && !tukiPaattynyt) return null;
  return { nykyinen: String(nykyinen), uusin: uusin || String(nykyinen), turva, tukiPaattynyt };
}

function luoSeuranta({ valvonta, nyt = () => Date.now(), haku = null, nykyinen = process.version }) {
  const ilmoitetut = new Map();
  const hae = haku || (async () => {
    const r = await fetch(LUETTELO, { signal: AbortSignal.timeout(20000), headers: { 'User-Agent': 'akveri-palvelin' } });
    if (!r.ok) throw new Error('Node.js-julkaisuluettelo ei vastannut (' + r.status + ')');
    return r.json();
  });
  let viimeisin = null;
  async function tarkista() {
    const a = arvioi(await hae(), nykyinen);
    viimeisin = { aika: new Date(nyt()).toISOString(), tulos: a };
    if (!a) return null;
    const avain = a.uusin + (a.tukiPaattynyt ? '|eol' : '');
    if (ilmoitetut.has(avain) && nyt() - ilmoitetut.get(avain) < VKO) return a;
    ilmoitetut.set(avain, nyt());
    const lisatieto = a.turva
      ? `Käytössä on Node.js ${a.nykyinen}. Versio ${a.uusin} korjaa tietoturva-aukkoja. Päivitä palvelimen Node.js ja käynnistä palvelin uudelleen.`
      : `Käytössä on Node.js ${a.nykyinen}, jonka tuki on päättynyt. Siirry pitkäaikaistuettuun versioon.`;
    valvonta.kirjaa('node_paivitys', { lisatieto });
    return a;
  }
  return { tarkista, tila: () => viimeisin };
}

module.exports = { luoSeuranta, arvioi, vertaa };
