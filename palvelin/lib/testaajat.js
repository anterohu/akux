// testaajat.js — beta-testaajat: ilmoittautuminen yhteydenottolomakkeelta, Google Play Consolen testaajalista ja ohjeviestit.
//
// Kulku hallinnassa (Beta-testaajat): 1) uudet Google-tilit kopioidaan Play Consolen testaajaluetteloon, 2) ohjeet lähetetään
// sähköpostilla. Jokainen testaaja saa oman viestin, joten kukaan ei näe toisten osoitteita.
//
// Tila: uusi → kutsuttu (ohjeet lähetetty) → lopettanut. Odottaa: testaaja pidetään listalla (esimerkiksi autoa ei vielä
// tueta tai paikat ovat täynnä), mutta hänen osoitettaan ei viedä Play Consoleen ennen kuin hänet palautetaan. Osoitteen saa viedä Google Play Consoleen vain, kun testaaja on saanut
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
const TILAT = ['uusi', 'odottaa', 'kutsuttu', 'lopettanut'];
const KIELET = ['fi', 'en', 'sv'];
const KIELINIMET = { fi: 'suomenkielinen', en: 'englanninkielinen', sv: 'ruotsinkielinen' };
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
3. Kytke lukulaite autoon, herätä auto ja yhdistä lukulaite sovellukseen. AKVERI lukee auton tiedot ja ehdottaa auton tallentamista.
4. Aloita kevyestä testistä, esimerkiksi pikatarkastuksesta, jos sovellus tarjoaa sitä autollesi. Näin näemme ensin, että lukulaite, auton tunnistus ja tiedonsiirto toimivat. Tee sen jälkeen muita testejä.

Jos autoasi ei vielä tueta, valitse yhdistämisen kohdasta Kartoita auto. Kartoitus lähettää autolle vain lukukyselyjä, jotka eivät muuta auton asetuksia, ja kysyy lopuksi auton merkin ja mallin. Auton on oltava käynnistettynä ja paikallaan, ja kartoitus kestää enintään kuusi minuuttia. Näin saamme tiedot, joiden avulla autollesi voidaan rakentaa tuki.

Jokainen testi on meille arvokas, myös epäonnistunut: siitä näemme, mitä pitää parantaa. Käymme tiedot läpi muutaman päivän sisällä, ja tuki paranee versio versiolta. Jos autollesi ei vielä voi tehdä kaikkia testejä, tuki laajenee vaiheittain.

Jos jokin näyttää oudolta, valitse sovelluksessa Ilmoita ongelmasta ja liitä mukaan kuvakaappaus. AKVERI siirtää autosta paljon tietoa, enemmän kuin moni muu sovellus, joten kaikki lukulaitteet eivät sovi siihen. Sovellus tarkistaa lukulaitteen tiedonsiirron ennen jokaista mittausta.

Pysythän mukana testissä vähintään 14 päivää, vaikka et mittaisi joka päivä. Päivitä AKVERI aina, kun Google Play tarjoaa uutta versiota: jokainen versio korjaa ja laajentaa tukea.

Testaaminen on maksutonta. Tarvitset oman OBD-lukulaitteen. Emme korvaa sen hankintaa, vaikka se ei toimisi autosi tai AKVERIn kanssa. Jos sinulla ei vielä ole lukulaitetta, kysy meiltä ennen ostamista.

Beta-vaiheen tulokset on tarkoitettu omaan käyttöösi, ei auton kauppaan. Jokaisesta mittauksesta lähetetään sovelluksen kehittämistä varten mittaustiedosto, josta on poistettu tunnistetiedot. Lisätietoa: https://akveri.fi/tietosuoja

Toivomme, että pysyt mukana mahdollisimman pitkään, sillä jokainen mittaus vie kehitystä eteenpäin. Voit silti lopettaa milloin tahansa ja pyytää tietojesi poistamista vastaamalla tähän viestiin.

Kiitos, että olet mukana!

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
3. Plug the reader into your car, wake the car and connect the reader to the app. AKVERI reads the car's details and offers to save the car.
4. Start with a light test, such as the quick check, if the app offers it for your car. This lets us first confirm that the reader, the car identification and the data transfer work. Then run other tests.

If your car is not supported yet, choose Map the car in the connection section. The mapping sends the car only read requests, which do not change the car's settings, and finally asks for the car's make and model. The car must be switched on and stationary, and the mapping takes at most six minutes. This gives us the information we need to build support for your car.

Every test is valuable to us, including one that fails: it shows us what needs to be improved. We review the data within a few days, and support improves with every version. If not all tests are available for your car yet, support will expand step by step.

If something looks odd, choose Report a problem in the app and attach a screenshot. AKVERI transfers a lot of data from the car, more than many other apps, so not every reader is suitable. The app checks the reader's data transfer before every test.

Please stay in the test for at least 14 days, even if you do not run a test every day. Update AKVERI whenever Google Play offers a new version: every version fixes and extends support.

Testing is free of charge. You need your own OBD reader. We do not refund its cost, even if it does not work with your car or with AKVERI. If you do not have a reader yet, please ask us before you buy one.

Results from the beta stage are for your own use, not for selling a car. A measurement file with identifying details removed is sent from every test to help us develop the app. More information: https://akveri.fi/en/privacy

We hope you will stay with us for as long as possible, as every test moves development forward. You can still stop at any time and ask us to delete your details by replying to this message.

Thank you for taking part!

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
3. Anslut läsaren till bilen, väck bilen och koppla läsaren till appen. AKVERI läser bilens uppgifter och föreslår att bilen sparas.
4. Börja med ett lätt test, till exempel snabbkontrollen, om appen erbjuder det för din bil. Då ser vi först att läsaren, identifieringen av bilen och dataöverföringen fungerar. Gör sedan andra test.

Om din bil ännu inte stöds väljer du Kartlägg bilen i anslutningsavsnittet. Kartläggningen skickar endast läsförfrågningar till bilen, som inte ändrar bilens inställningar, och frågar till sist efter bilens märke och modell. Bilen måste vara påslagen och stå still, och kartläggningen tar högst sex minuter. På så sätt får vi de uppgifter vi behöver för att bygga stöd för din bil.

Varje test är värdefullt för oss, även ett som misslyckas: det visar vad som behöver förbättras. Vi går igenom uppgifterna inom några dagar, och stödet blir bättre för varje version. Om alla test ännu inte är tillgängliga för din bil utökas stödet steg för steg.

Om något ser konstigt ut väljer du Rapportera ett problem i appen och bifogar en skärmbild. AKVERI överför mycket data från bilen, mer än många andra appar, så alla läsare passar inte. Appen kontrollerar läsarens dataöverföring före varje mätning.

Var kvar i testet i minst 14 dagar, även om du inte testar varje dag. Uppdatera AKVERI när Google Play erbjuder en ny version: varje version rättar fel och utökar stödet.

Testningen är gratis. Du behöver en egen OBD-läsare. Vi ersätter inte kostnaden för den, även om den inte fungerar med din bil eller med AKVERI. Fråga oss innan du köper en läsare om du inte redan har en.

Resultaten under betafasen är för ditt eget bruk, inte för försäljning av bilen. Från varje test skickas en mätfil utan identifierande uppgifter för utveckling av appen. Mer information: https://akveri.fi/sv/dataskydd

Vi hoppas att du stannar kvar så länge som möjligt, eftersom varje mätning för utvecklingen framåt. Du kan ändå sluta när som helst och be oss radera dina uppgifter genom att svara på det här meddelandet.

Tack för att du är med!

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

// Valmiit pohjat hallinnan omiin ja yhteisiin viesteihin. Pohja täyttää viestikentät, ja tekstiä voi muokata ennen
// lähettämistä. {nimi} täytetään jokaiseen viestiin, {linkki} vain, jos teksti sisältää sen.
const POHJAT = {
  malli_ei_viela: {
    nimi: 'Merkki tuettu, malli ei vielä',
    fi: { otsikko: 'AKVERI: autosi mallin tuki', teksti: `Hei {nimi},

kiitos ilmoittautumisestasi AKVERIn beta-testaajaksi.

AKVERI tukee jo autosi merkkiä, mutta mallisi tai sen akku ei ole vielä mukana. Lisäämme malleja sitä mukaa, kun saamme niistä tietoa oikeista autoista.

Voit auttaa jo nyt: kun yhdistät lukulaitteen autoosi, AKVERI tallentaa yhteydestä tiedot, joista näemme, mitä autosi ilmoittaa. Mittausta ei tarvitse aloittaa. Tiedoista on poistettu tunnistetiedot.

Ilmoitamme sinulle, kun mallisi tuki on valmis.

Terveisin
AKVERI` },
    en: { otsikko: 'AKVERI: support for your car model', teksti: `Hi {nimi},

Thank you for signing up for the AKVERI beta test.

AKVERI already supports your car's make, but your model or its battery is not included yet. We add models as we receive data on them from real cars.

You can already help: when you connect the reader to your car, AKVERI saves details of the connection that show us what your car reports. You do not need to start a test. Identifying details are removed from the data.

We will let you know when support for your model is ready.

Best regards,
AKVERI` },
    sv: { otsikko: 'AKVERI: stöd för din bilmodell', teksti: `Hej {nimi},

Tack för din anmälan som betatestare av AKVERI.

AKVERI stöder redan din bils märke, men din modell eller dess batteri är ännu inte med. Vi lägger till modeller i takt med att vi får uppgifter om dem från riktiga bilar.

Du kan redan hjälpa till: när du ansluter läsaren till bilen sparar AKVERI uppgifter om anslutningen som visar vad din bil rapporterar. Du behöver inte starta någon mätning. Identifierande uppgifter tas bort ur datan.

Vi meddelar dig när stödet för din modell är klart.

Vänliga hälsningar
AKVERI` }
  },
  merkki_ei_viela: {
    nimi: 'Merkki ei vielä tuettu',
    fi: { otsikko: 'AKVERI: autosi merkin tuki', teksti: `Hei {nimi},

kiitos ilmoittautumisestasi AKVERIn beta-testaajaksi.

AKVERI ei vielä tue autosi merkkiä. Valmistelemme uusia merkkejä, ja ilmoittautumisesi säilyy listallamme. Otamme sinuun yhteyttä, kun autosi tuki on testattavissa.

Terveisin
AKVERI` },
    en: { otsikko: 'AKVERI: support for your car make', teksti: `Hi {nimi},

Thank you for signing up for the AKVERI beta test.

AKVERI does not support your car's make yet. We are preparing new makes, and your sign-up stays on our list. We will contact you when support for your car is ready for testing.

Best regards,
AKVERI` },
    sv: { otsikko: 'AKVERI: stöd för ditt bilmärke', teksti: `Hej {nimi},

Tack för din anmälan som betatestare av AKVERI.

AKVERI stöder ännu inte din bils märke. Vi förbereder nya märken, och din anmälan finns kvar på vår lista. Vi kontaktar dig när stödet för din bil kan testas.

Vänliga hälsningar
AKVERI` }
  },
  odottaa_paikat: {
    nimi: 'Testaajapaikat täynnä',
    fi: { otsikko: 'AKVERI: ilmoittautumisesi on tallessa', teksti: `Hei {nimi},

kiitos ilmoittautumisestasi AKVERIn beta-testaajaksi.

Testaajapaikat ovat tällä hetkellä täynnä. Ilmoittautumisesi on tallessa, ja otamme sinuun yhteyttä, kun voimme ottaa mukaan lisää testaajia.

Terveisin
AKVERI` },
    en: { otsikko: 'AKVERI: your sign-up has been saved', teksti: `Hi {nimi},

Thank you for signing up for the AKVERI beta test.

All tester places are taken at the moment. Your sign-up has been saved, and we will contact you when we can take on more testers.

Best regards,
AKVERI` },
    sv: { otsikko: 'AKVERI: din anmälan är sparad', teksti: `Hej {nimi},

Tack för din anmälan som betatestare av AKVERI.

Alla testarplatser är fyllda just nu. Din anmälan är sparad, och vi kontaktar dig när vi kan ta med fler testare.

Vänliga hälsningar
AKVERI` }
  },
  odottaa_kasittely: {
    nimi: 'Käsittely kestää',
    fi: { otsikko: 'AKVERI: käsittelemme ilmoittautumistasi', teksti: `Hei {nimi},

kiitos ilmoittautumisestasi AKVERIn beta-testaajaksi.

Käsittelemme ilmoittautumisia järjestyksessä, ja se vie hetken. Ilmoittautumisesi on tallessa, ja saat liittymisohjeet heti, kun on sinun vuorosi.

Terveisin
AKVERI` },
    en: { otsikko: 'AKVERI: we are processing your sign-up', teksti: `Hi {nimi},

Thank you for signing up for the AKVERI beta test.

We process sign-ups in order, and it takes a little while. Your sign-up has been saved, and you will receive the joining instructions as soon as it is your turn.

Best regards,
AKVERI` },
    sv: { otsikko: 'AKVERI: vi behandlar din anmälan', teksti: `Hej {nimi},

Tack för din anmälan som betatestare av AKVERI.

Vi behandlar anmälningarna i tur och ordning, och det tar en stund. Din anmälan är sparad, och du får anvisningarna för att gå med så snart det är din tur.

Vänliga hälsningar
AKVERI` }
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

  // Testaajan lisäys käsin hallinnasta (esimerkiksi sähköpostilla tai muuta kautta ilmoittautunut). Sama Google-tili ei
  // tule listalle kahdesti. Testaajalle ei lähetetä mitään automaattisesti.
  function lisaaKasin(body) {
    const kentta = (k, n) => yksiRivi(puhdista((body || {})[k], n)).trim();
    const nimi = kentta('nimi', 120), sahkoposti = kentta('sahkoposti', 160).toLowerCase();
    const googleTili = (kentta('googleTili', 160) || sahkoposti).toLowerCase();
    const kieli = KIELET.includes(String((body || {}).kieli)) ? String(body.kieli) : 'fi';
    if (!nimi) throw new Virhe('Kirjoita testaajan nimi.');
    if (!SAHKOPOSTI.test(sahkoposti)) throw new Virhe('Tarkista testaajan sähköpostiosoite.');
    if (!SAHKOPOSTI.test(googleTili)) throw new Virhe('Tarkista Google-tilin sähköpostiosoite.');
    if (Object.values(kaikki()).some(x => x.googleTili === googleTili)) throw new Virhe('Tämä Google-tili on jo testaajalistalla.', 409);
    if (Object.keys(kaikki()).length >= ENINTAAN) throw new Virhe('Testaajalista on täynnä.', 409);
    const id = crypto.randomBytes(8).toString('hex');
    kaikki()[id] = uusiRivi({ nimi, sahkoposti, googleTili, auto: kentta('auto', 160), lukulaite: kentta('lukulaite', 160), puhelin: kentta('puhelin', 120),
      maa: kentta('maa', 80), viesti: '', kieli, googleTieto: true, kasin: true, muistiinpano: kentta('muistiinpano', 500) });
    tallenna();
    return { id, ...kaikki()[id] };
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

  const kopioitavissa = (x) => x.tila !== 'lopettanut' && x.tila !== 'odottaa' && !!x.googleTili && !!x.googleTieto;
  function maarat() {
    const r = Object.values(kaikki());
    return {
      kaikki: r.length, uusia: r.filter(x => x.tila === 'uusi').length, odottamassa: r.filter(x => x.tila === 'odottaa').length, kutsuttuja: r.filter(x => x.tila === 'kutsuttu').length, lopettaneita: r.filter(x => x.tila === 'lopettanut').length,
      kopioimatta: r.filter(x => kopioitavissa(x) && !x.kopioitu).length, ohjeOdottaa: r.filter(x => x.tila === 'uusi' && x.kopioitu).length,
      lupaPuuttuu: r.filter(x => x.tila !== 'lopettanut' && !x.googleTieto).length, viesteissa: vanhatViestit().length
    };
  }
  function lista() {
    const jarjestys = { uusi: 0, odottaa: 1, kutsuttu: 2, lopettanut: 3 };
    return { testaajat: Object.entries(kaikki()).map(([id, x]) => ({ id, ...x })).sort((a, b) => jarjestys[a.tila] - jarjestys[b.tila] || b.aika.localeCompare(a.aika)),
      maarat: maarat(), linkki: asetukset().betaLinkki || '', postiKaytossa: !!(postitus && postitus.kaytossa()), viestipohjat: viestipohjat(),
      pohjat: POHJAT, aiemmatViestit: !!(asetukset().betaViestitAiemmat && Object.keys(asetukset().betaViestitAiemmat).length) };
  }

  // Google-tilit Play Consoleen. uudet: vain ne, joita ei ole vielä kopioitu (lisätään luetteloon käsin). kaikki: koko luettelo,
  // koska CSV-tiedosto korvaa Play Consolessa aiemmin lisätyt osoitteet.
  function googleTilit(vain, idt) {
    const valitut = idt ? new Set(String(idt).split(',').filter(Boolean)) : null;
    return Object.entries(kaikki()).filter(([id, x]) => kopioitavissa(x) && (vain !== 'uudet' || !x.kopioitu) && (!valitut || valitut.has(id)))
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
    if (body.kieli !== undefined) {
      if (!KIELET.includes(body.kieli)) throw new Virhe('Tuntematon kieli.');
      x.kieli = body.kieli;
    }
    // Play Consoleen lisäämisen merkinnän voi poistaa käsin (osoite poistettu luettelosta tai lisäys ei onnistunut)
    if (body.kopioitu === false) x.kopioitu = null;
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
  // Versio 1.0.19: väliaikainen yhdistetty ohjeviesti (versiolle 1.0.18 hallinnassa muokattu) korvataan kerran uudella
  // oletusohjeella, jossa auton lisäys tapahtuu yhdistettäessä.
  // Versio 1.0.20: ohjeviestiin tuli kappale auton kartoituksesta. Hallinnassa muokattu teksti, jossa kappaletta ei ole,
  // siirretään kerran talteen (betaViestitAiemmat) ja tilalle tulee uusi oletus. Myöhemmin muokatut tekstit säilyvät.
  const KARTOITUSKAPPALE = { fi: /Kartoita auto/, en: /Map the car/, sv: /Kartlägg bilen/ };
  function paivitaOletusviestit() {
    const a = asetukset();
    let oli = false, muutos = false;
    if (!(a.betaViestitVersio >= 19)) {
      a.betaViestitVersio = 19; muutos = true;
      if (a.betaViestit && Object.keys(a.betaViestit).length) { a.betaViestitAiemmat = a.betaViestit; a.betaViestit = {}; oli = true; }
    }
    if (a.betaViestitVersio < 20) {
      a.betaViestitVersio = 20; muutos = true;
      const omat = { ...(a.betaViestit || {}) }, talteen = {};
      for (const k of Object.keys(omat)) {
        if (!KARTOITUSKAPPALE[k] || !KARTOITUSKAPPALE[k].test(String((omat[k] || {}).teksti || ''))) { talteen[k] = omat[k]; delete omat[k]; }
      }
      if (Object.keys(talteen).length) { a.betaViestitAiemmat = { ...(a.betaViestitAiemmat || {}), ...talteen }; oli = true; }
      a.betaViestit = omat;
    }
    if (muutos) varasto.tallenna('asetukset');
    return oli;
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

  // Oma tai yhteinen viesti valituille testaajille. Jokainen saa oman viestinsä omalla kielellään (kukaan ei näe toisten
  // osoitteita). Lähetys estetään, jos jonkun vastaanottajan kielellä ei ole tekstiä. Yhteiseen viestiin ei oteta
  // lopettaneita; yksittäinen viesti voidaan lähettää kenelle tahansa (esimerkiksi vahvistus tietojen poistosta).
  function tarkistaViestit(viestit, kielet) {
    const v = {};
    for (const k of kielet) {
      const x = (viestit || {})[k] || {};
      const otsikko = yksiRivi(puhdista(x.otsikko, 150)).trim(), teksti = puhdista(x.teksti, 5000).replace(/\r\n?/g, '\n').trim();
      if (!otsikko || !teksti) throw new Virhe(`Viestistä puuttuu ${KIELINIMET[k]} otsikko tai teksti, ja vastaanottajissa on ${KIELINIMET[k]} kielen valinneita.`);
      v[k] = { otsikko, teksti };
    }
    return v;
  }
  function vastaanottajat(idt) {
    const lista = (Array.isArray(idt) ? idt : []).slice(0, ENINTAAN).map(String);
    if (!lista.length) throw new Virhe('Valitse vähintään yksi testaaja.');
    const yksi = lista.length === 1;
    return lista.map(id => ({ id, x: hae(id) })).filter(({ x }) => yksi || x.tila !== 'lopettanut');
  }
  function viestinEsikatselu(idt) {
    const r = vastaanottajat(idt);
    const kielittain = {};
    for (const { x } of r) kielittain[x.kieli || 'fi'] = (kielittain[x.kieli || 'fi'] || 0) + 1;
    return { vastaanottajia: r.length, kielittain };
  }
  async function lahetaViesti(body) {
    if (!postitus || !postitus.kaytossa()) throw new Virhe('Sähköpostia ei ole asetettu. Aseta se kohdassa Sivusto ja ehdot → Sähköposti.', 409);
    const linkki = asetukset().betaLinkki || '';
    if (body.testi === true) {
      // Testiviesti omaan osoitteeseen jokaisella kielellä, jolla tekstiä on
      const kielet = KIELET.filter(k => body.viestit && body.viestit[k] && String(body.viestit[k].teksti || '').trim());
      if (!kielet.length) throw new Virhe('Kirjoita viesti ennen testilähetystä.');
      const v = tarkistaViestit(body.viestit, kielet);
      const esim = { nimi: 'Testi' };
      for (const k of kielet) await postitus.omaanOsoitteeseen('[Testi] ' + tayta(v[k].otsikko, esim, linkki), tayta(v[k].teksti, esim, linkki));
      return { testi: kielet.length };
    }
    const r = vastaanottajat(body.idt);
    if (!r.length) throw new Virhe('Valituista testaajista kaikki ovat lopettaneet, joten viestiä ei lähetetä.', 409);
    const v = tarkistaViestit(body.viestit, [...new Set(r.map(({ x }) => x.kieli || 'fi'))]);
    if (Object.values(v).some(m => /\{linkki\}/.test(m.teksti)) && !linkki) throw new Virhe('Tekstissä on {linkki}, mutta liittymislinkkiä ei ole tallennettu.', 409);
    let lahetetty = 0;
    const virheet = [];
    for (const { id, x } of r) {
      const m = v[x.kieli || 'fi'];
      try {
        await postitus.omaViesti(x.sahkoposti, tayta(m.otsikko, x, linkki), tayta(m.teksti, x, linkki));
        if (kaikki()[id] === x) { x.viimeisinViesti = aikaleima(); x.viimeisinOtsikko = m.otsikko; }
        lahetetty++;
      } catch (e) { virheet.push(`${x.sahkoposti}: ${e.message}`); }
    }
    tallenna();
    return { lahetetty, virheet };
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

  return { ilmoittaudu, lisaaKasin, siirraViesteista, lista, maarat, googleTilit, merkitseKopioiduiksi, muokkaa, poista, paataTestaus, viestipohjat, tallennaViestipohja, laheta, lahetaViesti, viestinEsikatselu, paivitaOletusviestit, tarkistaLinkki, osoitteella, poistaOsoitteella, siivoa };
}

module.exports = { luoTestaajat, googleTiliTekstista, VIESTIT, POHJAT, VIRHEET, BETA_AIHE };
