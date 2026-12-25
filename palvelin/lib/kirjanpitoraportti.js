// kirjanpitoraportti.js — krediittien kirjanpidon kuukausiyhteenveto ja CSV-viennit kirjanpitoa varten.
//
// Lähteet: krediittien kirjanpito (kirjanpito.jsonl, tarkisteketjulla suojattu) ja ostot (ostot.json, Googlen
// tilausnumerot). Euromäärät eivät tule palvelimelta: Google Play on myyjä kuluttajalle, joten kirjanpidon tosite on
// Play Consolen kuukausittainen tuloraportti ja tilitys. Tämä raportti antaa määrät, tilausnumerot täsmäytystä varten
// sekä arvion euroina hallinnassa asetetuista hinnoista (Suomen hinta, sis. alv).
//
// Testiostot (Play Consolen lisenssitestaajat) eivät ole myyntiä: ne erotellaan omaksi sarakkeekseen.
'use strict';

const KK_RE = /^\d{4}-(0[1-9]|1[0-2])$/;
const SYYT = {
  osto: 'Osto', testi: 'Mittaus (krediittejä käytetty)', peruutus: 'Mittaus peruttu (krediitit palautettu)',
  hyvitys: 'Hyvitys', 'osto peruttu': 'Google Play perui oston', 'ylläpito': 'Ylläpidon korjaus'
};

function kuukausi(aika) {
  // Suomen aika: kuukauden raja kirjanpidossa on paikallinen keskiyö
  const d = new Date(aika);
  const osat = new Intl.DateTimeFormat('fi-FI', { timeZone: 'Europe/Helsinki', year: 'numeric', month: '2-digit' }).formatToParts(d);
  return osat.find(o => o.type === 'year').value + '-' + osat.find(o => o.type === 'month').value;
}
function paiva(aika) {
  return new Intl.DateTimeFormat('fi-FI', { timeZone: 'Europe/Helsinki', day: 'numeric', month: 'numeric', year: 'numeric' }).format(new Date(aika));
}
function kello(aika) {
  return new Intl.DateTimeFormat('fi-FI', { timeZone: 'Europe/Helsinki', hour: '2-digit', minute: '2-digit', second: '2-digit' }).format(new Date(aika));
}

function tarkistaKausi(alku, loppu) {
  if (!KK_RE.test(alku) || !KK_RE.test(loppu)) throw new Error('Anna kausi kuukausina muodossa VVVV-KK.');
  if (alku > loppu) throw new Error('Kauden alku on lopun jälkeen.');
  const [a1, a2] = alku.split('-').map(Number), [b1, b2] = loppu.split('-').map(Number);
  if ((b1 - a1) * 12 + (b2 - a2) > 120) throw new Error('Kausi voi olla enintään 10 vuotta.');
}

function kuukaudet(alku, loppu) {
  const out = [];
  let [v, k] = alku.split('-').map(Number);
  while (true) {
    const s = v + '-' + String(k).padStart(2, '0');
    out.push(s);
    if (s === loppu) break;
    k++; if (k > 12) { k = 1; v++; }
  }
  return out;
}

// rivit: kirjanpidon rivit vanhimmasta uusimpaan. ostot: { avain: { tilaus, tuote, krediitit, testiosto } }.
// tuotteet: [{ tuote, krediitit, hinta }] (hinta = Suomen hinta euroina sis. alv, valinnainen).
function yhteenveto({ rivit, ostot, tuotteet, alku, loppu }) {
  tarkistaKausi(alku, loppu);
  const testiTilaukset = new Set(Object.values(ostot || {}).filter(o => o.testiosto && o.tilaus).map(o => o.tilaus));
  const hinta = Object.fromEntries((tuotteet || []).filter(t => Number.isFinite(t.hinta)).map(t => [t.tuote, t.hinta]));
  const kk = Object.fromEntries(kuukaudet(alku, loppu).map(m => [m, {
    kuukausi: m, ostoja: 0, ostetutKrediitit: 0, arvioEur: 0, arvioPuuttuu: false, tuotteittain: {},
    testiostoja: 0, testiostoKrediitit: 0, kaytetyt: 0, palautetut: 0, hyvitykset: 0, perututOstot: 0, perututOstoKrediitit: 0,
    yllapito: 0, saldoKaudenLopussa: 0
  }]));
  let saldo = 0;
  const saldoKuukaudenLopussa = {};
  for (const r of rivit) {
    saldo += r.muutos;
    const m = kuukausi(r.aika);
    saldoKuukaudenLopussa[m] = saldo;
    const x = kk[m];
    if (!x) continue;
    const tuote = String(r.selite || '').replace(/ \(testiosto\)$/, '');
    if (r.syy === 'osto') {
      if (testiTilaukset.has(r.viite) || / \(testiosto\)$/.test(r.selite || '')) { x.testiostoja++; x.testiostoKrediitit += r.muutos; continue; }
      x.ostoja++; x.ostetutKrediitit += r.muutos;
      const t = x.tuotteittain[tuote] || (x.tuotteittain[tuote] = { tuote, maara: 0, krediitit: 0, arvioEur: 0 });
      t.maara++; t.krediitit += r.muutos;
      if (hinta[tuote] !== undefined) { t.arvioEur += hinta[tuote]; x.arvioEur += hinta[tuote]; } else x.arvioPuuttuu = true;
    } else if (r.syy === 'testi') x.kaytetyt += -r.muutos;
    else if (r.syy === 'peruutus') x.palautetut += r.muutos;
    else if (r.syy === 'hyvitys') x.hyvitykset += r.muutos;
    else if (r.syy === 'osto peruttu') { x.perututOstot++; x.perututOstoKrediitit += -r.muutos; }
    else x.yllapito += r.muutos;
  }
  // Käyttämättömät krediitit kunkin kuukauden lopussa (asiakkaiden ennakkomaksut)
  let edellinen = 0;
  const kaikki = Object.keys(saldoKuukaudenLopussa).sort();
  for (const m of Object.keys(kk)) {
    for (const s of kaikki) if (s <= m) edellinen = saldoKuukaudenLopussa[s];
    kk[m].saldoKaudenLopussa = edellinen;
  }
  const lista = Object.values(kk).map(x => ({ ...x, arvioEur: Math.round(x.arvioEur * 100) / 100, tuotteittain: Object.values(x.tuotteittain) }));
  const summa = k => lista.reduce((a, x) => a + x[k], 0);
  return {
    alku, loppu, kuukaudet: lista,
    yhteensa: { ostoja: summa('ostoja'), ostetutKrediitit: summa('ostetutKrediitit'), arvioEur: Math.round(summa('arvioEur') * 100) / 100,
      testiostoja: summa('testiostoja'), kaytetyt: summa('kaytetyt'), palautetut: summa('palautetut'), hyvitykset: summa('hyvitykset'),
      perututOstot: summa('perututOstot'), yllapito: summa('yllapito'), saldoKaudenLopussa: lista.length ? lista[lista.length - 1].saldoKaudenLopussa : 0 },
    hinnatAsetettu: Object.keys(hinta).length > 0
  };
}

// CSV suomalaiseen taulukkolaskentaan: puolipiste erottimena, desimaalipilkku, UTF-8 BOM. Kaavaksi tulkittavat
// solut (=, +, -, @ alussa) suojataan heittomerkillä, jotta tiedosto ei voi ajaa kaavoja taulukko-ohjelmassa.
function solu(v) {
  if (v === null || v === undefined) return '';
  let s = typeof v === 'number' ? String(v).replace('.', ',') : String(v);
  if (typeof v !== 'number' && /^[=+\-@\t\r]/.test(s)) s = "'" + s;
  return /[";\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}
function csv(otsikot, rivit) {
  return '\ufeff' + [otsikot, ...rivit].map(r => r.map(solu).join(';')).join('\r\n') + '\r\n';
}
const eur = n => (Math.round(n * 100) / 100).toFixed(2).replace('.', ',');

function yhteenvetoCsv(y) {
  const rivit = y.kuukaudet.map(x => [x.kuukausi, x.ostoja, x.ostetutKrediitit, x.arvioPuuttuu && !x.arvioEur ? '' : eur(x.arvioEur),
    x.perututOstot, x.perututOstoKrediitit, x.kaytetyt, x.palautetut, x.hyvitykset, x.yllapito, x.saldoKaudenLopussa, x.testiostoja]);
  const t = y.yhteensa;
  rivit.push(['Yhteensä', t.ostoja, t.ostetutKrediitit, eur(t.arvioEur), t.perututOstot, '', t.kaytetyt, t.palautetut, t.hyvitykset, t.yllapito, t.saldoKaudenLopussa, t.testiostoja]);
  return csv(['Kuukausi', 'Ostoja (kpl)', 'Ostetut krediitit', 'Myynti arvio € sis. alv (hallinnan hinnoista)', 'Google perui ostoja (kpl)',
    'Perutut krediitit', 'Mittauksiin käytetyt krediitit', 'Peruutuksissa palautetut krediitit', 'Hyvitetyt krediitit',
    'Ylläpidon korjaukset (krediittiä)', 'Käyttämättömät krediitit kauden lopussa', 'Testiostot (ei myyntiä, kpl)'], rivit);
}

function tapahtumatCsv({ rivit, ostot, alku, loppu }) {
  tarkistaKausi(alku, loppu);
  const testiTilaukset = new Set(Object.values(ostot || {}).filter(o => o.testiosto && o.tilaus).map(o => o.tilaus));
  const ulos = rivit.filter(r => { const m = kuukausi(r.aika); return m >= alku && m <= loppu; }).map(r => {
    const testi = r.syy === 'osto' && (testiTilaukset.has(r.viite) || / \(testiosto\)$/.test(r.selite || ''));
    return [paiva(r.aika), kello(r.aika), (SYYT[r.syy] || r.syy) + (testi ? ' (testiosto, ei myyntiä)' : ''), r.tili, r.muutos,
      r.syy === 'osto' || r.syy === 'osto peruttu' ? r.viite : '', r.syy === 'osto' ? String(r.selite || '').replace(/ \(testiosto\)$/, '') : '',
      r.syy !== 'osto' && r.syy !== 'osto peruttu' ? r.viite : '', r.selite && r.syy !== 'osto' ? r.selite : '', r.tekija, r.ketju];
  });
  return csv(['Päivämäärä', 'Kellonaika', 'Tapahtuma', 'Tili', 'Krediittejä (+/-)', 'Google Play -tilausnumero', 'Tuote',
    'Mittauksen tunnus', 'Selite', 'Tekijä', 'Tarkiste'], ulos);
}

module.exports = { yhteenveto, yhteenvetoCsv, tapahtumatCsv, kuukausi };
