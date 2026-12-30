#!/usr/bin/env node
// etusivu.js — akveri.fi:n etusivu kolmella kielellä (suomi, englanti, ruotsi) yhdestä lähteestä.
// Muuta tekstit tähän ja aja: node etusivu.js  → kirjoittaa sivusto/index.html, sivusto/index-en.html ja sivusto/index-sv.html.
// Testi varmistaa, että tiedostot vastaavat tätä lähdettä.
'use strict';
const fs = require('fs');
const path = require('path');

const KIELET = {
  fi: {
    polku: '/', tiedosto: 'index.html', nimi: 'Suomi',
    otsikko: 'AKVERI – sähköauton akun kuntotesti puhelimella',
    kuvaus: 'Mittaa sähköauton akun kunto puhelimella ja saat raportin, jonka aitouden ostaja voi tarkistaa.',
    valikko: ['Näin se toimii', 'Hinta', 'Tarkista raportti', 'Yhteystiedot', 'Lataa sovellus'],
    ylaotsikko: 'Sähköauton akun kuntotesti',
    h1: 'Tiedä akun kunto ennen kauppaa.',
    johdanto: 'AKVERI mittaa sähköauton akun kunnon puhelimella. Saat selkeän raportin, jonka aitouden ostaja voi tarkistaa.',
    lataa: 'Lataa sovellus', play: 'Google Playsta', tarkistaNappi: 'Tarkista raportti', playTila: 'Android-sovellus · Google Play',
    esimerkki: 'Esimerkki', raportti: 'Raportti', kunto: 'Akun kunto', kapasiteetti: 'Käytettävissä', tunnus: 'Raportin tunnus', luku: ['93,7 %', '72,6 kWh'],
    perusteet: [['Mitattu autosta', 'Tulos tulee auton omista mittauksista, ei arviosta.'], ['Aito raportti', 'Ostaja tarkistaa raportin QR-koodilla.'], ['Maksu vain mittauksesta', 'Ei kuukausimaksua eikä sitoumusta.']],
    mitenOtsikko: 'Näin se toimii',
    vaiheet: [['Kytke lukulaite', 'Pieni lukulaite kytketään auton OBD-liitäntään ja yhdistetään puhelimeen.'], ['Tee mittaus', 'Sovellus neuvoo vaihe vaiheelta.'], ['Saat raportin', 'Raportissa on akun kunto ja QR-koodi, jolla ostaja voi tarkistaa sen.']],
    tarvitsetOtsikko: 'Mitä tarvitset',
    tarvitset: ['Android-puhelin (Android 10 tai uudempi)', 'OBD-lukulaite, suositus OBDLink EX', 'Teslaan lisäksi mallille sopiva OBD-välikaapeli. Muissa merkeissä lukulaite kytketään suoraan.', 'Sähköauto, esimerkiksi:'],
    kaapelit: {
      otsikko: 'Lukulaite ja kaapelit',
      johdanto: 'Akun tiedot luetaan auton OBD-liitännästä lukulaitteella. Useimpiin autoihin lukulaite kytketään suoraan. Teslaan tarvitaan lisäksi mallille sopiva välikaapeli. Lukulaite hankitaan itse, emmekä vastaa sen toimivuudesta autosi tai sovelluksen kanssa. Tarkista ennen ostamista, että automallisi on tuettu.',
      laiteOtsikko: 'Lukulaite',
      laitteet: [
        ['OBDLink EX (USB), varmistettu', 'Suosittelemme. Kytketään puhelimeen sen liitäntään sopivalla USB-sovittimella (OTG). Pitkässä mittauksessa sovittimessa pitää olla latausportti (PD).'],
        ['Kokeelliset', 'Muut OBDLink-mallit (MX+, LX, SX, CX), Vgate vLinker, ELS27 ja ELM327-yhteensopivat lukulaitteet sekä Android-sovelluksessa Bluetooth LE -lukulaitteet (esimerkiksi Veepeak BLE). Käyttö on käyttäjän vastuulla. AKVERI tarkistaa tiedonsiirron jokaisessa mittauksessa ja keskeyttää mittauksen, jos tiedot eivät tule luotettavasti.'],
        ['Ei käy', 'Halvat ELM327-kopiot eivät yleensä pysy Teslan tiedonsiirron tahdissa. Wi-Fi-lukulaitteita ei tueta.']
      ],
      autoOtsikko: 'Kytkentä autoon',
      autot: [
        ['Hyundai, Kia ja Genesis, Nissan Leaf ja Ariya, Volkswagen-konserni (ID.3, ID.4, ID.5, ID.7, ID. Buzz, Enyaq, Elroq, Q4 e-tron, Born, Tavascan), MG, Peugeot, Opel, Citroën ja DS (e-CMP) sekä BYD', 'Kuljettajan jalkatilan OBD-liitäntä', 'Lukulaite kytketään suoraan, välikaapelia ei tarvita.'],
        ['Tesla Model 3 ja Model Y 2019–2020', '20-pinninen huoltoliitin keskikonsolin takapäässä', '20-pinninen Model 3/Y -välikaapeli'],
        ['Tesla Model 3 ja Model Y 2021–2024', '26-pinninen huoltoliitin keskikonsolin takapäässä', '26-pinninen Model 3/Y -välikaapeli'],
        ['Uudistettu Tesla Model 3 (2024–) ja Model Y (2025–)', 'Liitin ja sen paikka poikkeavat aiemmista', 'Juuri tälle mallille tehty välikaapeli. Varmista sopivuus myyjältä.'],
        ['Tesla Model S 2012–2021 ja Model X 2015–2021', 'Huoltoliitin, josta akun tiedot saadaan', 'Model S/X -välikaapeli. Liitin on erilainen ennen 09/2015 valmistetussa Model S:ssä.'],
        ['Tesla Model S ja Model X 2021–04/2024', 'Sininen 20-napainen liitin kosketusnäytön alla', 'Model S/X -välikaapeli'],
        ['Tesla Model S ja Model X 05/2024 alkaen', 'Kuljettajan jalkatilan OBD-liitäntä', 'Lukulaite kytketään suoraan.']
      ],
      sarakkeet: ['Liitäntä', 'Tarvitset'],
      huom: 'Teslan Model 3:n ja Model Y:n jalkatilan OBD-liitäntä ei välitä akun tietoja. Sovelluksen yhteystesti kertoo, saadaanko akun tiedot. Välikaapeli kytketään valmistajan ohjeen mukaan, eikä auton johtoja leikata.'
    },
    hintaOtsikko: 'Hinta',
    hinta: 'Sovellus on maksuton. Mittaukset maksetaan krediiteillä, jotka ostetaan sovelluksessa Google Playn kautta. Mittauksen hinta näkyy ennen kuin aloitat. Jos mittaus keskeytyy heti alussa, krediitit palautuvat automaattisesti.',
    hinnasto: 'Hinnat näkyvät sovelluksessa ennen ostoa.',
    tarkistaOtsikko: 'Tarkista raportti', tarkistaOhje: 'Skannaa raportin QR-koodi puhelimen kameralla, niin näet raportin tiedot AKVERIn palvelimelta. Jos koodi ei lue, kirjoita raportin tunnus tarkistussivulle.', tarkista: 'Kirjoita tunnus',
    polut: [['Mittaa akku', 'Myyjälle ja omistajalle', 'Lataa sovellus'], ['Tarkista raportti', 'Ostajalle', 'Skannaa QR-koodi']], valikkoNappi: 'Valikko',
    ala: ['Käyttöehdot', 'Tietosuojaseloste', 'Yhteystiedot'], ytunnus: 'Y-tunnus', menetelma: 'Menetelmä ja usein kysytyt', kieliValikko: 'Kieli', alatunniste: 'Alatunniste', logo: 'AKVERI – etusivulle', paavalikko: 'Päävalikko'
  },
  en: {
    polku: '/en', tiedosto: 'index-en.html', nimi: 'English',
    otsikko: 'AKVERI – EV battery health check with your phone',
    kuvaus: 'Check an electric car battery with your phone and get a report that a buyer can verify.',
    valikko: ['How it works', 'Price', 'Verify a report', 'Contact', 'Get the app'],
    ylaotsikko: 'EV battery health check',
    h1: 'Know the battery before you buy.',
    johdanto: 'AKVERI checks the health of an electric car battery with your phone. You get a clear report that a buyer can verify.',
    lataa: 'Get the app', play: 'on Google Play', tarkistaNappi: 'Verify a report', playTila: 'Android app · Google Play',
    esimerkki: 'Example', raportti: 'Report', kunto: 'Battery health', kapasiteetti: 'Usable', tunnus: 'Report ID', luku: ['93.7 %', '72.6 kWh'],
    perusteet: [['Measured by the car', 'Results come from the car itself, not an estimate.'], ['Genuine report', 'Buyers verify the report with a QR code.'], ['Pay per test', 'No subscription, no commitment.']],
    mitenOtsikko: 'How it works',
    vaiheet: [['Plug in the reader', 'A small reader plugs into the car’s OBD port and connects to your phone.'], ['Run the check', 'The app guides you step by step.'], ['Get the report', 'The report shows battery health and a QR code the buyer can scan to verify it.']],
    tarvitsetOtsikko: 'What you need',
    tarvitset: ['Android phone (Android 10 or newer)', 'OBD reader, OBDLink EX recommended', 'For a Tesla, also an OBD adapter cable for the model. On other makes the reader plugs in directly.', 'An electric car, for example:'],
    kaapelit: {
      otsikko: 'Reader and cables',
      johdanto: 'Battery data is read from the car’s OBD port with an OBD reader. On most cars the reader plugs in directly. A Tesla also needs an adapter cable that fits the model. You obtain the reader yourself, and we are not responsible for whether it works with your car or the app. Before buying one, check that your car model is supported.',
      laiteOtsikko: 'Reader',
      laitteet: [
        ['OBDLink EX (USB), verified', 'Recommended. Connects to the phone with a USB adapter (OTG) that fits the phone’s port. For long tests the adapter needs a charging port (PD).'],
        ['Experimental', 'Other OBDLink models (MX+, LX, SX, CX), Vgate vLinker, ELS27 and ELM327-compatible readers, and in the Android app Bluetooth LE readers (for example Veepeak BLE). Used at the user’s own responsibility. AKVERI checks the data transfer in every test and stops the test if the data does not come through reliably.'],
        ['Not suitable', 'Low-cost ELM327 copies usually cannot keep up with a Tesla’s data traffic. Wi-Fi readers are not supported.']
      ],
      autoOtsikko: 'Connecting to the car',
      autot: [
        ['Hyundai, Kia and Genesis, Nissan Leaf and Ariya, Volkswagen Group (ID.3, ID.4, ID.5, ID.7, ID. Buzz, Enyaq, Elroq, Q4 e-tron, Born, Tavascan), MG, Peugeot, Opel, Citroën and DS (e-CMP) and BYD', 'OBD port in the driver’s footwell', 'The reader plugs in directly; no adapter cable needed.'],
        ['Tesla Model 3 and Model Y 2019–2020', '20-pin service connector at the rear of the centre console', '20-pin Model 3/Y adapter cable'],
        ['Tesla Model 3 and Model Y 2021–2024', '26-pin service connector at the rear of the centre console', '26-pin Model 3/Y adapter cable'],
        ['Refreshed Tesla Model 3 (2024–) and Model Y (2025–)', 'The connector and its location differ from earlier cars', 'An adapter cable made for this exact model. Check the fit with the seller.'],
        ['Tesla Model S 2012–2021 and Model X 2015–2021', 'Service connector that carries the battery data', 'Model S/X adapter cable. The connector differs on Model S built before 09/2015.'],
        ['Tesla Model S and Model X 2021–04/2024', 'Blue 20-pin connector below the touchscreen', 'Model S/X adapter cable'],
        ['Tesla Model S and Model X from 05/2024', 'OBD port in the driver’s footwell', 'The reader plugs in directly.']
      ],
      sarakkeet: ['Port', 'You need'],
      huom: 'The footwell OBD port in Tesla Model 3 and Model Y does not carry battery data. The app’s connection test shows whether battery data is received. The adapter cable is connected according to its maker’s instructions, and the car’s wiring is not cut.'
    },
    hintaOtsikko: 'Price',
    hinta: 'The app is free. Checks are paid with credits that you buy in the app through Google Play. You see the price of a check before you start. If a check stops right at the start, the credits are returned automatically.',
    hinnasto: 'Prices are shown in the app before you buy.',
    tarkistaOtsikko: 'Verify a report', tarkistaOhje: 'Scan the QR code on the report with your phone camera to see the report details from the AKVERI server. If the code cannot be read, enter the report ID on the verification page.', tarkista: 'Enter report ID',
    polut: [['Check a battery', 'For sellers and owners', 'Get the app'], ['Verify a report', 'For buyers', 'Scan the QR code']], valikkoNappi: 'Menu',
    ala: ['Terms of use', 'Privacy policy', 'Contact'], ytunnus: 'Business ID', menetelma: 'Method and FAQ', kieliValikko: 'Language', alatunniste: 'Footer', logo: 'AKVERI – home', paavalikko: 'Main menu'
  },
  sv: {
    polku: '/sv', tiedosto: 'index-sv.html', nimi: 'Svenska',
    otsikko: 'AKVERI – kontrollera elbilens batteri med telefonen',
    kuvaus: 'Kontrollera elbilens batteri med telefonen och få en rapport som köparen kan verifiera.',
    valikko: ['Så fungerar det', 'Pris', 'Kontrollera rapport', 'Kontakt', 'Ladda ner appen'],
    ylaotsikko: 'Batteritest för elbilar',
    h1: 'Känn till batteriet innan du köper.',
    johdanto: 'AKVERI mäter elbilens batterihälsa med telefonen. Du får en tydlig rapport som köparen kan verifiera.',
    lataa: 'Ladda ner appen', play: 'på Google Play', tarkistaNappi: 'Kontrollera rapport', playTila: 'Android-app · Google Play',
    esimerkki: 'Exempel', raportti: 'Rapport', kunto: 'Batterihälsa', kapasiteetti: 'Användbar', tunnus: 'Rapport-ID', luku: ['93,7 %', '72,6 kWh'],
    perusteet: [['Mätt av bilen', 'Resultatet kommer från bilens egna mätningar, inte en uppskattning.'], ['Äkta rapport', 'Köparen verifierar rapporten med en QR-kod.'], ['Betala per test', 'Ingen månadsavgift och ingen bindning.']],
    mitenOtsikko: 'Så fungerar det',
    vaiheet: [['Anslut läsaren', 'En liten läsare ansluts till bilens OBD-uttag och kopplas till telefonen.'], ['Gör testet', 'Appen guidar dig steg för steg.'], ['Få rapporten', 'Rapporten visar batterihälsan och en QR-kod som köparen kan skanna för att verifiera den.']],
    tarvitsetOtsikko: 'Det här behöver du',
    tarvitset: ['Android-telefon (Android 10 eller nyare)', 'OBD-läsare, OBDLink EX rekommenderas', 'För Tesla dessutom en OBD-adapterkabel för modellen. På andra märken ansluts läsaren direkt.', 'En elbil, till exempel:'],
    kaapelit: {
      otsikko: 'Läsare och kablar',
      johdanto: 'Batteridata läses från bilens OBD-uttag med en OBD-läsare. På de flesta bilar ansluts läsaren direkt. En Tesla behöver dessutom en mellankabel som passar modellen. Du skaffar läsaren själv, och vi ansvarar inte för att den fungerar med din bil eller appen. Kontrollera före köpet att din bilmodell stöds.',
      laiteOtsikko: 'Läsare',
      laitteet: [
        ['OBDLink EX (USB), verifierad', 'Rekommenderas. Ansluts till telefonen med en USB-adapter (OTG) som passar telefonens uttag. Vid långa tester behöver adaptern en laddningsport (PD).'],
        ['Experimentella', 'Andra OBDLink-modeller (MX+, LX, SX, CX), Vgate vLinker, ELS27 och ELM327-kompatibla läsare samt i Android-appen Bluetooth LE-läsare (till exempel Veepeak BLE). Används på användarens eget ansvar. AKVERI kontrollerar dataöverföringen vid varje test och avbryter testet om uppgifterna inte kommer fram tillförlitligt.'],
        ['Passar inte', 'Billiga ELM327-kopior hinner oftast inte med en Teslas dataöverföring. Wi-Fi-läsare stöds inte.']
      ],
      autoOtsikko: 'Anslutning till bilen',
      autot: [
        ['Hyundai, Kia och Genesis, Nissan Leaf och Ariya, Volkswagenkoncernen (ID.3, ID.4, ID.5, ID.7, ID. Buzz, Enyaq, Elroq, Q4 e-tron, Born, Tavascan), MG, Peugeot, Opel, Citroën och DS (e-CMP) samt BYD', 'OBD-uttaget i förarens fotutrymme', 'Läsaren ansluts direkt, ingen mellankabel behövs.'],
        ['Tesla Model 3 och Model Y 2019–2020', '20-polig servicekontakt baktill i mittkonsolen', '20-polig mellankabel för Model 3/Y'],
        ['Tesla Model 3 och Model Y 2021–2024', '26-polig servicekontakt baktill i mittkonsolen', '26-polig mellankabel för Model 3/Y'],
        ['Uppdaterad Tesla Model 3 (2024–) och Model Y (2025–)', 'Kontakten och dess placering skiljer sig från tidigare bilar', 'En mellankabel gjord för just den här modellen. Kontrollera passformen med säljaren.'],
        ['Tesla Model S 2012–2021 och Model X 2015–2021', 'Servicekontakt som förmedlar batteridata', 'Mellankabel för Model S/X. Kontakten är annorlunda i Model S tillverkad före 09/2015.'],
        ['Tesla Model S och Model X 2021–04/2024', 'Blå 20-polig kontakt under pekskärmen', 'Mellankabel för Model S/X'],
        ['Tesla Model S och Model X från 05/2024', 'OBD-uttaget i förarens fotutrymme', 'Läsaren ansluts direkt.']
      ],
      sarakkeet: ['Uttag', 'Du behöver'],
      huom: 'OBD-uttaget i fotutrymmet i Tesla Model 3 och Model Y förmedlar inte batteridata. Appens anslutningstest visar om batteridata tas emot. Mellankabeln ansluts enligt tillverkarens anvisningar, och bilens ledningar kapas inte.'
    },
    hintaOtsikko: 'Pris',
    hinta: 'Appen är gratis. Testerna betalas med krediter som du köper i appen via Google Play. Du ser testets pris innan du börjar. Om ett test avbryts direkt i början återförs krediterna automatiskt.',
    hinnasto: 'Priserna visas i appen innan du köper.',
    tarkistaOtsikko: 'Kontrollera en rapport', tarkistaOhje: 'Skanna QR-koden på rapporten med telefonens kamera, så ser du rapportens uppgifter från AKVERIs server. Om koden inte kan läsas, ange rapportkoden på kontrollsidan.', tarkista: 'Ange rapportkod',
    polut: [['Testa ett batteri', 'För säljare och ägare', 'Ladda ner appen'], ['Kontrollera en rapport', 'För köpare', 'Skanna QR-koden']], valikkoNappi: 'Meny',
    ala: ['Användarvillkor', 'Dataskydd', 'Kontakt'], ytunnus: 'FO-nummer', menetelma: 'Metod och vanliga frågor', kieliValikko: 'Språk', alatunniste: 'Sidfot', logo: 'AKVERI – startsida', paavalikko: 'Huvudmeny'
  }
};
const MERKIT = ['Tesla', 'Hyundai', 'Kia', 'Genesis', 'Nissan Leaf', 'Nissan Ariya', 'Volkswagen ID.', 'Škoda Enyaq', 'Škoda Elroq', 'Audi Q4 e-tron', 'Cupra Born', 'Cupra Tavascan', 'MG4', 'MG5', 'MG ZS EV', 'MG Marvel R', 'Peugeot', 'Opel', 'Citroën', 'DS', 'BYD'];
const JARJESTYS = ['fi', 'en', 'sv'];
// Alasivujen osoitteet kielittäin (sivut.js kirjoittaa sivut, server.js reitittää osoitteet).
const SIVUPOLUT = {
  tarkista: { fi: '/tarkista', en: '/en/verify', sv: '/sv/kontrollera' },
  yhteystiedot: { fi: '/yhteystiedot', en: '/en/contact', sv: '/sv/kontakt' },
  ehdot: { fi: '/ehdot', en: '/en/terms', sv: '/sv/villkor' },
  tietosuoja: { fi: '/tietosuoja', en: '/en/privacy', sv: '/sv/dataskydd' },
  menetelma: { fi: '/menetelma', en: '/en/method', sv: '/sv/metod' }
};
const LOGO = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46.5" fill="none" stroke="currentColor" stroke-width="6"/><circle cx="50" cy="50" r="37" fill="none" stroke="currentColor" stroke-opacity=".38" stroke-width="1.8" stroke-dasharray="2 4"/><path d="M33 71 L50 28 L67 71" fill="none" stroke="currentColor" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"/><line x1="40.5" y1="57" x2="59.5" y2="57" stroke="#6CC193" stroke-width="7.5" stroke-linecap="round"/></svg>';
const PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3.5v17a.5.5 0 0 0 .76.43l14-8.5a.5.5 0 0 0 0-.86l-14-8.5A.5.5 0 0 0 5 3.5z" fill="currentColor"/></svg>';
const e = (t) => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const IKONI_MITTAA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M13 2L4 14h7l-1 8 9-12h-7z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>';
const IKONI_QR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM18 18h2v2h-2zM14 18h2v2h-2zM18 14h2v2h-2z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>';
// Puhelimessa yläpalkissa näkyvät kielivalinta ja valikkopainike; valikko avautuu painikkeesta (sivusto.js).
const valikkonappi = (t, kielet) => `<span class="kielet mobiili-kielet" role="group" aria-label="${e(t.kieliValikko)}">${kielet}</span><button class="valikkonappi" type="button" aria-expanded="false" aria-controls="paavalikko" aria-label="${e(t.valikkoNappi)}"><span></span><span></span><span></span></button>`;

// Krediitit hyllyllä (hallinnan asetus): sivustolla ei puhuta hinnoista eikä krediiteistä. Palvelin näyttää silloin
// <sivu>.hylly.html-version (ks. server.js). Kolmas peruste korvataan, ja Hinta-osio ja sen valikkokohta jäävät pois.
const HYLLY_PERUSTE = {
  fi: ['Toimii puhelimella', 'Mittaus tehdään Android-puhelimella ja OBD-lukulaitteella.'],
  en: ['Works on your phone', 'The test is done with an Android phone and an OBD reader.'],
  sv: ['Fungerar med mobilen', 'Testet görs med en Android-telefon och en OBD-läsare.']
};
const hyllyTiedosto = (tiedosto) => tiedosto.replace(/\.html$/, '.hylly.html');

function sivu(kieli, hylly = false) {
  const t = KIELET[kieli];
  const perusteet = hylly ? [...t.perusteet.slice(0, 2), HYLLY_PERUSTE[kieli]] : t.perusteet;
  const playNappi = (iso) => `<a class="play-nappi${iso ? ' iso' : ''}" data-play href="#lataa">${PLAY}<span><small>${e(t.lataa)}</small>${e(t.play)}</span></a>`;
  const playTila = `<p class="play-tila" data-play-tila hidden><span class="piste"></span><span data-play-teksti></span></p>`;
  const kielet = JARJESTYS.map(k => k === kieli
    ? `<a href="${KIELET[k].polku}" lang="${k}" aria-current="page">${k.toUpperCase()}</a>`
    : `<a href="${KIELET[k].polku}" lang="${k}" hreflang="${k}">${k.toUpperCase()}</a>`).join('');
  return `<!doctype html>
<html lang="${kieli}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${e(t.otsikko)}</title>
<meta name="description" content="${e(t.kuvaus)}">
${JARJESTYS.map(k => `<link rel="alternate" hreflang="${k}" href="https://akveri.fi${KIELET[k].polku}">`).join('\n')}
<link rel="icon" href="/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="/sivusto.css">
<script src="/sivusto.js" defer></script>
</head>
<body data-sivu="etusivu">
<div class="yla-tausta"><header class="leveys yla">
  <a class="logo" href="${t.polku}" aria-label="${e(t.logo)}">${LOGO}<span>AKVERI</span></a>
  ${valikkonappi(t, kielet)}
  <nav class="valikko" id="paavalikko" aria-label="${e(t.paavalikko)}"><a href="#miten">${e(t.valikko[0])}</a>${hylly ? '' : `<a href="#hinta">${e(t.valikko[1])}</a>`}<a href="#tarkista">${e(t.valikko[2])}</a><a href="${SIVUPOLUT.yhteystiedot[kieli]}">${e(t.valikko[3])}</a><span class="kielet" role="group" aria-label="${e(t.kieliValikko)}">${kielet}</span><a class="nappi pieni" href="#lataa">${e(t.valikko[4])}</a></nav>
</header></div>
<main>

<section class="leveys sankari">
  <div>
    <p class="ylaotsikko">${e(t.ylaotsikko)}</p>
    <h1>${e(t.h1)}</h1>
    <p class="johdanto">${e(t.johdanto)}</p>
    <div class="polut">
      <a class="polku ensisijainen" data-play-linkki href="#lataa">${IKONI_MITTAA}<b>${e(t.polut[0][0])}</b><span>${e(t.polut[0][1])}</span><em>${e(t.polut[0][2])} ›</em></a>
      <a class="polku" href="${SIVUPOLUT.tarkista[kieli]}">${IKONI_QR}<b>${e(t.polut[1][0])}</b><span>${e(t.polut[1][1])}</span><em>${e(t.polut[1][2])} ›</em></a>
    </div>
  </div>
  <div class="kortti raporttikuva" aria-label="${e(t.esimerkki)}">
    <div class="otsake"><span>${e(t.raportti)}</span><span class="merkki neutraali">${e(t.esimerkki)}</span></div>
    <div class="kunto"><span class="iso">${e(t.luku[0])}</span><span>${e(t.kunto)}</span></div>
    <div class="palkki" aria-hidden="true"><span></span></div>
    <div class="rivi"><span>${e(t.kapasiteetti)}</span><b>${e(t.luku[1])}</b></div>
    <div class="rivi"><span>${e(t.tunnus)}</span><b class="tunnus">AK-7H2QK-M4XPC</b></div>
  </div>
</section>

<section class="leveys perusteet">
${perusteet.map(([o, s]) => `  <div><b>${e(o)}</b><span>${e(s)}</span></div>`).join('\n')}
</section>

<section class="osio" id="miten"><div class="leveys">
  <h2>${e(t.mitenOtsikko)}</h2>
  <div class="ruudukko vaiheet">
${t.vaiheet.map(([o, s], i) => `    <div class="kortti"><span class="numero">${i + 1}</span><h3>${e(o)}</h3><p>${e(s)}</p></div>`).join('\n')}
  </div>
</div></section>

<section class="osio" id="lataa"><div class="leveys">
  <div class="kortti lataa">
    <div>
      <h2>${e(t.tarvitsetOtsikko)}</h2>
      <ul class="lista">
${t.tarvitset.map(r => `        <li>${e(r)}</li>`).join('\n')}
      </ul>
      <div class="merkit">${MERKIT.map(m => `<span>${e(m)}</span>`).join('')}</div>
    </div>
    <div class="lataa-toiminto">
      ${playNappi(true)}
      ${playTila}
    </div>
  </div>
</div></section>

<section class="osio" id="kaapelit"><div class="leveys">
  <h2>${e(t.kaapelit.otsikko)}</h2>
  <p class="selite">${e(t.kaapelit.johdanto)}</p>
  <h3 class="valiotsikko">${e(t.kaapelit.laiteOtsikko)}</h3>
  <div class="ruudukko laitteet">
${t.kaapelit.laitteet.map(([o, s], i) => `    <div class="kortti${i === 2 ? ' ei-kay' : ''}"><h3>${e(o)}</h3><p>${e(s)}</p></div>`).join('\n')}
  </div>
  <h3 class="valiotsikko">${e(t.kaapelit.autoOtsikko)}</h3>
  <div class="kytkennat">
${t.kaapelit.autot.map(([a, l, tr]) => `    <div class="kortti kytkenta"><h4>${e(a)}</h4><dl><dt>${e(t.kaapelit.sarakkeet[0])}</dt><dd>${e(l)}</dd><dt>${e(t.kaapelit.sarakkeet[1])}</dt><dd>${e(tr)}</dd></dl></div>`).join('\n')}
  </div>
  <p class="huomio">${e(t.kaapelit.huom)}</p>
</div></section>

${hylly ? '' : `<section class="osio" id="hinta"><div class="leveys">
  <h2>${e(t.hintaOtsikko)}</h2>
  <p class="selite">${e(t.hinta)}</p>
  <p class="selite"${kieli === 'fi' ? ' id="hinnasto"' : ''}>${e(t.hinnasto)}</p>
</div></section>
`}
<section class="osio" id="tarkista"><div class="leveys">
  <h2>${e(t.tarkistaOtsikko)}</h2>
  <p class="selite">${e(t.tarkistaOhje)}</p>
  <p><a class="nappi toissijainen" href="${SIVUPOLUT.tarkista[kieli]}">${e(t.tarkista)}</a></p>
</div></section>

</main>
<footer class="ala">
  <div class="leveys">
    <div><b data-yt="nimi">[yrityksen nimi]</b><span data-yt-rivi="yTunnus"> · ${e(t.ytunnus)} <span data-yt="yTunnus"></span></span><br><span data-yt="osoite"></span></div>
    <nav aria-label="${e(t.alatunniste)}"><a href="${SIVUPOLUT.ehdot[kieli]}">${e(t.ala[0])}</a><a href="${SIVUPOLUT.tietosuoja[kieli]}">${e(t.ala[1])}</a><a href="${SIVUPOLUT.yhteystiedot[kieli]}">${e(t.ala[2])}</a><a href="${SIVUPOLUT.menetelma[kieli]}">${e(t.menetelma)}</a></nav>
  </div>
</footer>
</body>
</html>
`;
}

function kaikki() {
  return JARJESTYS.flatMap(k => [{ tiedosto: KIELET[k].tiedosto, sisalto: sivu(k) },
    { tiedosto: hyllyTiedosto(KIELET[k].tiedosto), sisalto: sivu(k, true) }]);
}

module.exports = { KIELET, JARJESTYS, SIVUPOLUT, LOGO, e, valikkonappi, kaikki, hyllyTiedosto };

if (require.main === module) {
  for (const s of kaikki()) fs.writeFileSync(path.join(__dirname, 'sivusto', s.tiedosto), s.sisalto);
  console.log('Etusivu kirjoitettu: ' + kaikki().map(s => s.tiedosto).join(', '));
}
