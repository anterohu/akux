// testaajat.js — beta-testaajat: ilmoittautuminen yhteydenottolomakkeelta, Google Play Consolen testaajalista ja ohjeviestit.
//
// Kulku hallinnassa (Beta-testaajat): 1) uudet Google-tilit kopioidaan Play Consolen testaajaluetteloon, 2) ohjeet lähetetään
// sähköpostilla. Jokainen testaaja saa oman viestin, joten kukaan ei näe toisten osoitteita.
//
// Tila: uusi → kutsuttu (ohjeet lähetetty) → lopettanut. Osoitteen saa viedä Google Play Consoleen vain, kun testaaja on saanut
// siitä tiedon (googleTieto): uusi lomake kertoo sen ennen lähettämistä, ja ennen sitä ilmoittautuneilta lupa pyydetään viestillä.
'use strict';
const crypto = require('crypto');
const { Virhe, puhdista, yksiRivi } = require('./apu');

const VRK = 86400000;
const LOPETTANUT_SAILYTYS = 183 * VRK;     // lopettaneen testaajan tiedot
const ENINTAAN_SAILYTYS = 2 * 365 * VRK;   // kaikki ilmoittautumiset
const ENINTAAN = 2000;                     // Google Play Consolen testaajaluettelon enimmäiskoko
const SAHKOPOSTI = /^[^\s@<>()",;:]+@[^\s@<>()",;:]+\.[^\s@<>()",;:]{2,}$/;
const OSOITE_TEKSTISTA = /[^\s@<>()",;:]+@[^\s@<>()",;:]+\.[A-Za-z]{2,}/g;
const TILAT = ['uusi', 'kutsuttu', 'lopettanut'];
const KIELET = ['fi', 'en', 'sv'];
const BETA_AIHE = 'Beta-testaus';
const LIITTYMISLINKKI = /^https:\/\/play\.google\.com\/(apps\/testing\/[A-Za-z][A-Za-z0-9._]*|store\/apps\/details\?id=[A-Za-z][A-Za-z0-9._]*)$/;

// Lomakkeen virheet kävijän kielellä
const VIRHEET = {
  pois: { fi: 'Beta-testaajien haku ei ole käynnissä.', en: 'We are not looking for beta testers at the moment.', sv: 'Vi söker inga betatestare just nu.' },
  nimi: { fi: 'Kirjoita nimesi.', en: 'Please enter your name.', sv: 'Ange ditt namn.' },
  sahkoposti: { fi: 'Tarkista sähköpostiosoite.', en: 'Please check your email address.', sv: 'Kontrollera e-postadressen.' },
  google: { fi: 'Tarkista Google-tilin sähköpostiosoite.', en: 'Please check the email address of your Google account.', sv: 'Kontrollera Google-kontots e-postadress.' },
  auto: { fi: 'Kirjoita auton merkki, malli ja vuosimalli.', en: "Please enter the car's make, model and year.", sv: 'Ange bilens märke, modell och årsmodell.' },
  suostumus: { fi: 'Vahvista, että olet lukenut tiedot osoitteen käytöstä.', en: 'Please confirm that you have read how your address is used.', sv: 'Bekräfta att du har läst hur din adress används.' },
  taynna: { fi: 'Kaikki testaajapaikat ovat täynnä.', en: 'All tester places have been taken.', sv: 'Alla testarplatser är fyllda.' }
};

// Viestipohjat. {nimi} ja {linkki} täytetään lähetettäessä. Hallinnassa muokattu teksti korvaa saman kielen oletustekstin.
const VIESTIT = {
  ohje: {
    fi: {
      otsikko: 'Tervetuloa AKVERIn beta-testaajaksi',
      teksti: `Hei {nimi},

kiitos, että lähdit testaamaan AKVERIa. Google-tilisi on nyt lisätty testaajaksi.

Näin pääset alkuun:

1. Avaa tämä linkki puhelimella samalla Google-tilillä, jonka ilmoitit:
{linkki}
2. Hyväksy testaajaksi liittyminen ja asenna AKVERI Google Playsta.
3. Kytke lukulaite autoon, yhdistä se sovellukseen ja tee ensin yhteystesti. Tee sen jälkeen jokin mittauksista, jotka sovellus tarjoaa autollesi.

Pysythän mukana testissä vähintään 14 päivää, vaikka et mittaisi joka päivä. Jos jokin ei toimi, valitse sovelluksessa Ilmoita ongelmasta.

Testaaminen on maksutonta. Tarvitset oman OBD-lukulaitteen. Emme korvaa sen hankintaa, vaikka se ei toimisi autosi tai AKVERIn kanssa. Jos sinulla ei vielä ole lukulaitetta, kysy meiltä ennen ostamista.

Beta-vaiheen tulokset on tarkoitettu omaan käyttöösi, ei auton kauppaan. Jokaisesta mittauksesta lähetetään sovelluksen kehittämistä varten mittaustiedosto, josta on poistettu tunnistetiedot. Lisätietoa: https://akveri.fi/tietosuoja

Voit lopettaa testaamisen milloin tahansa ja pyytää tietojesi poistamista vastaamalla tähän viestiin.

Terveisin
AKVERI`
    },
    en: {
      otsikko: 'Welcome to the AKVERI beta test',
      teksti: `Hi {nimi},

Thank you for joining the AKVERI beta test. Your Google account has now been added as a tester.

How to get started:

1. Open this link on your phone with the same Google account you gave us:
{linkki}
2. Accept the invitation to become a tester and install AKVERI from Google Play.
3. Plug the reader into your car, connect it to the app and run the connection test first. Then run one of the tests the app offers for your car.

Please stay in the test for at least 14 days, even if you do not run a test every day. If something does not work, choose Report a problem in the app.

Testing is free of charge. You need your own OBD reader. We do not refund its cost, even if it does not work with your car or with AKVERI. If you do not have a reader yet, please ask us before you buy one.

Results from the beta stage are for your own use, not for selling a car. A measurement file with identifying details removed is sent from every test to help us develop the app. More information: https://akveri.fi/en/privacy

You can stop testing at any time and ask us to delete your details by replying to this message.

Best regards,
AKVERI`
    },
    sv: {
      otsikko: 'Välkommen som betatestare av AKVERI',
      teksti: `Hej {nimi},

Tack för att du testar AKVERI. Ditt Google-konto har nu lagts till som testare.

Så här kommer du i gång:

1. Öppna länken på telefonen med samma Google-konto som du uppgav:
{linkki}
2. Godkänn att du blir testare och installera AKVERI från Google Play.
3. Anslut läsaren till bilen, koppla den till appen och gör först anslutningstestet. Gör sedan något av de test som appen erbjuder för din bil.

Var kvar i testet i minst 14 dagar, även om du inte testar varje dag. Om något inte fungerar väljer du Rapportera ett problem i appen.

Testningen är gratis. Du behöver en egen OBD-läsare. Vi ersätter inte kostnaden för den, även om den inte fungerar med din bil eller med AKVERI. Fråga oss innan du köper en läsare om du inte redan har en.

Resultaten under betafasen är för ditt eget bruk, inte för försäljning av bilen. Från varje test skickas en mätfil utan identifierande uppgifter för utveckling av appen. Mer information: https://akveri.fi/sv/dataskydd

Du kan sluta testa när som helst och be oss radera dina uppgifter genom att svara på det här meddelandet.

Vänliga hälsningar
AKVERI`
    }
  },
  lupa: {
    fi: {
      otsikko: 'AKVERIn beta-testaus: Google-tilisi lisääminen testaajaksi',
      teksti: `Hei {nimi},

kiitos ilmoittautumisestasi AKVERIn beta-testaajaksi.

Jotta voit asentaa beta-version, lisäämme Google-tilisi sähköpostiosoitteen Google Play Consolen testaajaluetteloon. Osoite välittyy silloin Googlelle. Nimeäsi, autosi tietoja tai viestiäsi emme lähetä Googlelle. Poistamme osoitteen luettelosta, kun lopetat testaamisen tai pyydät poistoa. Lisätietoa: https://akveri.fi/tietosuoja

Vastaa tähän viestiin, jos tämä sopii sinulle. Kerro samalla Google-tilisi osoite, jos se on eri kuin tämä sähköpostiosoite. Lähetämme sen jälkeen liittymislinkin ja ohjeet.

Terveisin
AKVERI`
    },
    en: {
      otsikko: 'AKVERI beta test: adding your Google account as a tester',
      teksti: `Hi {nimi},

Thank you for signing up for the AKVERI beta test.

So that you can install the beta version, we add the email address of your Google account to the tester list in Google Play Console. This means that the address is passed on to Google. We do not send Google your name, your car's details or your message. We remove the address from the list when you stop testing or ask us to remove it. More information: https://akveri.fi/en/privacy

Please reply to this message if this is all right with you. If your Google account uses a different address from this one, please include it in your reply. We will then send you the link and instructions.

Best regards,
AKVERI`
    },
    sv: {
      otsikko: 'Betatest av AKVERI: ditt Google-konto läggs till som testare',
      teksti: `Hej {nimi},

Tack för din anmälan till betatestet av AKVERI.

För att du ska kunna installera betaversionen lägger vi till Google-kontots e-postadress i testarlistan i Google Play Console. Adressen lämnas då ut till Google. Vi skickar inte ditt namn, bilens uppgifter eller ditt meddelande till Google. Vi tar bort adressen från listan när du slutar testa eller ber oss ta bort den. Mer information: https://akveri.fi/sv/dataskydd

Svara på det här meddelandet om detta är i sin ordning. Ange också Google-kontots adress om den är en annan än den här e-postadressen. Därefter skickar vi länken och anvisningarna.

Vänliga hälsningar
AKVERI`
    }
  }
};

// Vapaasta tekstistä (ennen versiota 1.0.16 tulleet ilmoittautumiset): Gmail-osoite ensin, muuten ensimmäinen osoite.
function googleTiliTekstista(teksti, sahkoposti) {
  const loydetyt = (String(teksti || '').match(OSOITE_TEKSTISTA) || []).map(x => x.replace(/[.]+$/, ''));
  const gmail = [...loydetyt, String(sahkoposti || '')].find(x => /@(gmail|googlemail)\.com$/i.test(x));
  return (gmail || loydetyt[0] || '').toLowerCase();
}

function luoTestaajat({ varasto, nyt = () => Date.now(), postitus }) {
  const kaikki = () => varasto.get('testaajat');
  const aikaleima = () => new Date(nyt()).toISOString();
  const lahetyksessa = new Set();
  const tallenna = () => varasto.tallenna('testaajat');
  const hae = (id) => { const x = kaikki()[id]; if (!x) throw new Virhe('Testaajaa ei löydy.', 404); return x; };
  const asetukset = () => varasto.get('asetukset');

  function uusiRivi(x) { return { aika: aikaleima(), tila: 'uusi', kopioitu: null, kutsuttu: null, lupaPyydetty: null, muistiinpano: '', ...x }; }

  // Ilmoittautuminen lomakkeelta. Sama Google-tili ei tule listalle kahdesti. Kävijälle vastataan aina samalla tavalla,
  // joten lomakkeella ei voi selvittää, kuka on testaajana.
  function ilmoittaudu(body, kieli) {
    const V = (k) => new Virhe(VIRHEET[k][kieli] || VIRHEET[k].fi, k === 'pois' ? 409 : k === 'taynna' ? 503 : 400);
    if (asetukset().betaHaku !== true) throw V('pois');
    const kentta = (k, n) => yksiRivi(puhdista(body[k], n)).trim();
    const nimi = kentta('nimi', 120), sahkoposti = kentta('sahkoposti', 160);
    const viesti = puhdista(body.viesti, 3000);
    if (!nimi) throw V('nimi');
    if (!SAHKOPOSTI.test(sahkoposti)) throw V('sahkoposti');
    if (body.suostumus !== true) throw V('suostumus');
    // Vanha, selaimen välimuistissa oleva lomake lähettää vain vapaan tekstin: silloin tietoa Googlesta ei ole annettu.
    const uusiLomake = body.googleTili !== undefined;
    let googleTili = kentta('googleTili', 160).toLowerCase();
    if (uusiLomake) {
      if (!SAHKOPOSTI.test(googleTili)) throw V('google');
      if (!kentta('auto', 160)) throw V('auto');
    } else googleTili = googleTiliTekstista(viesti, sahkoposti);
    const tiedot = { nimi, sahkoposti, googleTili, auto: kentta('auto', 160), lukulaite: kentta('lukulaite', 160), puhelin: kentta('puhelin', 120),
      maa: kentta('maa', 80), viesti, kieli, googleTieto: uusiLomake };
    const vanha = googleTili && Object.values(kaikki()).find(x => x.googleTili === googleTili);
    if (vanha) {
      // Kutsutun testaajan tietoja ei muuteta lomakkeelta: kuka tahansa voisi kirjoittaa toisen osoitteen.
      if (vanha.tila === 'kutsuttu') return { uusi: false };
      const palaa = vanha.tila === 'lopettanut';
      Object.assign(vanha, tiedot, { googleTieto: vanha.googleTieto || uusiLomake, aika: aikaleima() });
      if (palaa) Object.assign(vanha, { tila: 'uusi', kopioitu: null, kutsuttu: null, lopetti: null });
      tallenna();
      return { uusi: palaa };
    }
    if (Object.keys(kaikki()).length >= ENINTAAN) throw V('taynna');
    kaikki()[crypto.randomBytes(8).toString('hex')] = uusiRivi(tiedot);
    tallenna();
    return { uusi: true };
  }

  // Viestit-listaan aiemmin tulleet beta-ilmoittautumiset omaan näkymään
  const vanhatViestit = () => Object.entries(varasto.get('viestit')).filter(([, v]) => v.aihe === BETA_AIHE);
  function siirraViesteista() {
    const viestit = varasto.get('viestit');
    let n = 0;
    for (const [id, v] of vanhatViestit().sort((a, b) => a[1].aika.localeCompare(b[1].aika))) {
      const googleTili = googleTiliTekstista(v.viesti, v.sahkoposti);
      const osoite = String(v.sahkoposti || '').toLowerCase();
      const sama = Object.values(kaikki()).find(x => (googleTili && x.googleTili === googleTili) || (!googleTili && !x.googleTili && x.sahkoposti.toLowerCase() === osoite));
      if (sama) { if (!sama.viesti.includes(v.viesti)) sama.viesti = (sama.viesti ? sama.viesti + '\n\n' : '') + v.viesti; }
      else kaikki()[id] = uusiRivi({ aika: v.aika, nimi: v.nimi, sahkoposti: v.sahkoposti, googleTili, auto: '', lukulaite: '', puhelin: '', maa: '', viesti: v.viesti, kieli: KIELET.includes(v.kieli) ? v.kieli : 'fi', googleTieto: false });
      delete viestit[id]; n++;
    }
    // Ensin testaajat levylle, sitten viestien poisto: keskeytys ei hävitä ilmoittautumista.
    if (n) { tallenna(); varasto.tallenna('viestit'); }
    return { siirretty: n };
  }

  const kopioitavissa = (x) => x.tila !== 'lopettanut' && !!x.googleTili && !!x.googleTieto;
  function maarat() {
    const r = Object.values(kaikki());
    return {
      kaikki: r.length, uusia: r.filter(x => x.tila === 'uusi').length, kutsuttuja: r.filter(x => x.tila === 'kutsuttu').length, lopettaneita: r.filter(x => x.tila === 'lopettanut').length,
      kopioimatta: r.filter(x => kopioitavissa(x) && !x.kopioitu).length, ohjeOdottaa: r.filter(x => x.tila === 'uusi' && x.kopioitu).length,
      lupaPuuttuu: r.filter(x => x.tila !== 'lopettanut' && !x.googleTieto).length, viesteissa: vanhatViestit().length
    };
  }
  function lista() {
    const jarjestys = { uusi: 0, kutsuttu: 1, lopettanut: 2 };
    return { testaajat: Object.entries(kaikki()).map(([id, x]) => ({ id, ...x })).sort((a, b) => jarjestys[a.tila] - jarjestys[b.tila] || b.aika.localeCompare(a.aika)),
      maarat: maarat(), linkki: asetukset().betaLinkki || '', postiKaytossa: !!(postitus && postitus.kaytossa()), viestipohjat: viestipohjat() };
  }

  // Google-tilit Play Consoleen. uudet: vain ne, joita ei ole vielä kopioitu (lisätään luetteloon käsin). kaikki: koko luettelo,
  // koska CSV-tiedosto korvaa Play Consolessa aiemmin lisätyt osoitteet.
  function googleTilit(vain) {
    return Object.entries(kaikki()).filter(([, x]) => kopioitavissa(x) && (vain !== 'uudet' || !x.kopioitu))
      .sort((a, b) => a[1].aika.localeCompare(b[1].aika)).map(([id, x]) => ({ id, googleTili: x.googleTili }));
  }
  function merkitseKopioiduiksi(idt) {
    let n = 0;
    for (const id of Array.isArray(idt) ? idt.slice(0, ENINTAAN) : []) {
      const x = kaikki()[String(id)];
      if (x && kopioitavissa(x) && !x.kopioitu) { x.kopioitu = aikaleima(); n++; }
    }
    if (n) tallenna();
    return { merkitty: n };
  }

  function muokkaa(id, body) {
    const x = hae(id);
    if (body.tila !== undefined) {
      if (!TILAT.includes(body.tila)) throw new Virhe('Tuntematon tila.');
      if (body.tila === 'lopettanut' && x.tila !== 'lopettanut') x.lopetti = aikaleima();
      // Palaava testaaja lisätään Play Consoleen uudelleen, koska osoite on poistettu sieltä lopettamisen yhteydessä.
      if (body.tila !== 'lopettanut' && x.tila === 'lopettanut') { x.lopetti = null; x.kopioitu = null; x.kutsuttu = null; }
      x.tila = body.tila;
    }
    if (body.googleTieto !== undefined) x.googleTieto = body.googleTieto === true;
    if (body.googleTili !== undefined) {
      const g = yksiRivi(puhdista(body.googleTili, 160)).trim().toLowerCase();
      if (!SAHKOPOSTI.test(g)) throw new Virhe('Tarkista Google-tilin sähköpostiosoite.');
      if (Object.entries(kaikki()).some(([i, y]) => i !== id && y.googleTili === g)) throw new Virhe('Sama Google-tili on jo toisella testaajalla.', 409);
      if (g !== x.googleTili) { x.googleTili = g; x.kopioitu = null; }
    }
    if (body.muistiinpano !== undefined) x.muistiinpano = puhdista(body.muistiinpano, 1000);
    tallenna();
    return { id, ...x };
  }
  function poista(id) { hae(id); delete kaikki()[id]; tallenna(); return { ok: true }; }
  // Beta-testauksen päättyessä kaikki merkitään lopettaneiksi, jolloin säilytysaika alkaa kulua.
  function paataTestaus() {
    let n = 0;
    for (const x of Object.values(kaikki())) if (x.tila !== 'lopettanut') { x.tila = 'lopettanut'; x.lopetti = aikaleima(); n++; }
    if (n) tallenna();
    return { lopetettu: n };
  }

  // ------------------------------------------------------------ viestit
  function viestipohjat() {
    const omat = asetukset().betaViestit || {};
    return Object.fromEntries(KIELET.map(k => [k, omat[k] ? { ...omat[k], oma: true } : { ...VIESTIT.ohje[k], oma: false }]));
  }
  function tallennaViestipohja(body) {
    const kieli = String(body.kieli || '');
    if (!KIELET.includes(kieli)) throw new Virhe('Tuntematon kieli.');
    const a = asetukset();
    const omat = { ...(a.betaViestit || {}) };
    if (body.oletus === true) delete omat[kieli];
    else {
      const otsikko = yksiRivi(puhdista(body.otsikko, 150)).trim(), teksti = puhdista(body.teksti, 5000).replace(/\r\n?/g, '\n');
      if (!otsikko || !teksti) throw new Virhe('Täytä viestin otsikko ja teksti.');
      if (!teksti.includes('{linkki}')) throw new Virhe('Tekstistä puuttuu {linkki}. Ilman sitä testaaja ei saa liittymislinkkiä.');
      // Oletustekstin mukainen viesti ei tallennu omaksi: ohjelman päivitykset oletustekstiin tulevat silloin voimaan.
      if (otsikko === VIESTIT.ohje[kieli].otsikko && teksti === VIESTIT.ohje[kieli].teksti) delete omat[kieli];
      else omat[kieli] = { otsikko, teksti };
    }
    a.betaViestit = omat;
    varasto.tallenna('asetukset');
    return viestipohjat();
  }
  // Korvaus funktiolla: nimessä oleva $-merkki ei saa muuttaa viestiä.
  const tayta = (s, x, linkki) => s.replace(/\{nimi\}/g, () => x.nimi).replace(/\{linkki\}/g, () => linkki);

  // Lähettää yhden viestin yhdelle testaajalle. tyyppi: ohje (liittymislinkki) tai lupa (tieto osoitteen välittämisestä Googlelle).
  async function laheta(id, tyyppi) {
    const x = hae(id);
    if (!['ohje', 'lupa'].includes(tyyppi)) throw new Virhe('Tuntematon viesti.');
    if (x.tila === 'lopettanut') throw new Virhe('Testaaja on lopettanut, joten viestiä ei lähetetä.', 409);
    if (!postitus || !postitus.kaytossa()) throw new Virhe('Sähköpostia ei ole asetettu. Aseta se kohdassa Sivusto ja ehdot → Sähköposti.', 409);
    const linkki = asetukset().betaLinkki || '';
    if (tyyppi === 'ohje') {
      if (!linkki) throw new Virhe('Tallenna ensin Google Playn liittymislinkki.', 409);
      if (!x.kopioitu) throw new Virhe('Lisää testaajan Google-tili ensin Google Play Consoleen (vaihe 1). Muuten linkki ei toimi hänelle.', 409);
    }
    if (lahetyksessa.has(id)) throw new Virhe('Viestiä lähetetään jo.', 409);
    lahetyksessa.add(id);
    try {
      const p = tyyppi === 'ohje' ? viestipohjat()[x.kieli] : VIESTIT.lupa[x.kieli];
      try { await postitus.omaViesti(x.sahkoposti, tayta(p.otsikko, x, linkki), tayta(p.teksti, x, linkki)); }
      catch (e) { throw new Virhe(`Viestin lähetys osoitteeseen ${x.sahkoposti} epäonnistui: ${e.message}`, 502); }
      // Testaaja on voitu poistaa lähetyksen aikana
      if (kaikki()[id] === x) {
        if (tyyppi === 'ohje') { x.kutsuttu = aikaleima(); if (x.tila === 'uusi') x.tila = 'kutsuttu'; } else x.lupaPyydetty = aikaleima();
        tallenna();
      }
      return { id, ...x };
    } finally { lahetyksessa.delete(id); }
  }

  function tarkistaLinkki(s) {
    const l = puhdista(s, 300);
    if (l && !LIITTYMISLINKKI.test(l)) throw new Virhe('Liittymislinkki on muotoa https://play.google.com/apps/testing/fi.akveri.app. Kopioi se Play Consolesta.');
    return l;
  }

  // ------------------------------------------------------------ tietosuoja
  // Haku kummallakin osoitteella: yhteysosoite ja Google-tili
  function osoitteella(osoite) {
    const o = String(osoite || '').trim().toLowerCase();
    return Object.entries(kaikki()).filter(([, x]) => String(x.sahkoposti || '').toLowerCase() === o || x.googleTili === o).map(([id, x]) => ({ id, ...x }));
  }
  function poistaOsoitteella(osoite) {
    const pois = osoitteella(osoite);
    for (const x of pois) delete kaikki()[x.id];
    if (pois.length) tallenna();
    return pois.length;
  }
  function siivoa() {
    let n = 0;
    for (const [id, x] of Object.entries(kaikki())) {
      if (nyt() - Date.parse(x.aika) > ENINTAAN_SAILYTYS || (x.tila === 'lopettanut' && nyt() - Date.parse(x.lopetti || x.aika) > LOPETTANUT_SAILYTYS)) { delete kaikki()[id]; n++; }
    }
    if (n) tallenna();
    return n;
  }

  return { ilmoittaudu, siirraViesteista, lista, maarat, googleTilit, merkitseKopioiduiksi, muokkaa, poista, paataTestaus, viestipohjat, tallennaViestipohja, laheta, tarkistaLinkki, osoitteella, poistaOsoitteella, siivoa };
}

module.exports = { luoTestaajat, googleTiliTekstista, VIESTIT, VIRHEET, BETA_AIHE };
