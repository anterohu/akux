// kayntiaika.js — palvelinkatkojen tunnistus. Palvelin merkitsee kerran minuutissa tiedostoon, että se on käynnissä. Kun palvelin
// käynnistyy, merkinnästä nähdään, kauanko se oli poissa. Pidemmästä katkosta kirjataan tietoturvatapahtuma ja lähtee sähköposti.
//
// Tämä kertoo katkosta jälkikäteen. Katkon aikana ilmoittaa vain ulkopuolinen valvonta (README, Käytettävyysvalvonta).
'use strict';
const fs = require('fs');
const path = require('path');

const VALI_MS = 60000;
const RAJA_MS = 5 * 60000;   // päivitys ja uudelleenkäynnistys kestävät tavallisesti alle minuutin

function kesto(ms) {
  const min = Math.round(ms / 60000);
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60);
  return h < 48 ? `${h} h ${min % 60} min` : `${Math.round(h / 24)} vrk`;
}

function luoKayntiaika({ kansio, nyt = () => Date.now(), valvonta }) {
  const polku = path.join(kansio, 'kaynnissa.txt');
  let ajastin = null;
  function merkitse() {
    try { fs.writeFileSync(polku + '.uusi', String(nyt()), { mode: 0o600 }); fs.renameSync(polku + '.uusi', polku); }
    catch (e) { console.error('[käyntiaika]', e.message); }
  }
  // Palauttaa katkon keston millisekunteina tai 0
  function tarkistaKatko() {
    let viimeksi = 0;
    try { viimeksi = Number(fs.readFileSync(polku, 'utf8')); } catch (e) { return 0; }   // ensimmäinen käynnistys
    const poissa = nyt() - viimeksi;
    if (!Number.isFinite(poissa) || !viimeksi || poissa < RAJA_MS) return 0;
    const klo = (t) => new Date(t).toLocaleString('fi-FI', { timeZone: 'Europe/Helsinki', day: 'numeric', month: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' });
    valvonta.kirjaa('katko', { lisatieto: `Palvelin oli poissa käytöstä noin ${kesto(poissa)} (${klo(viimeksi)} – ${klo(nyt())}).` });
    return poissa;
  }
  function kaynnista() {
    tarkistaKatko(); merkitse();
    ajastin = setInterval(merkitse, VALI_MS); ajastin.unref();
  }
  function sammuta() { if (ajastin) { clearInterval(ajastin); ajastin = null; } }
  return { kaynnista, sammuta, tarkistaKatko, merkitse };
}

module.exports = { luoKayntiaika, kesto };
