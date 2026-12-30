#!/usr/bin/env node
// sivut.js — akveri.fi:n alasivut (raportin tarkistus, yhteystiedot, käyttöehdot, tietosuojaseloste) kolmella kielellä.
// Yläpalkki, kielivalinta ja alatunniste ovat samat kuin etusivulla (etusivu.js). Muuta tekstit tähän ja aja:
//   node sivut.js  → kirjoittaa sivusto/<sivu>.html, <sivu>-en.html ja <sivu>-sv.html.
// Testi varmistaa, että tiedostot vastaavat tätä lähdettä.
//
// Käyttöehdot ja tietosuojaseloste: hallinnassa muokattu teksti korvaa saman kielen oletustekstin. Editoriin
// esitäytetään voimassa oleva teksti (muokattavaTeksti), joten muokkaus alkaa aina ajantasaisesta versiosta.
'use strict';
const fs = require('fs');
const path = require('path');
const { KIELET, JARJESTYS, SIVUPOLUT, LOGO, e, valikkonappi } = require('./etusivu');

const YT = {
  nimi: '<span data-yt="nimi">[yrityksen nimi]</span>',
  yTunnus: '<span data-yt="yTunnus">[Y-tunnus]</span>',
  osoite: '<span data-yt="osoite">[osoite]</span>',
  posti: '<span data-yt="sahkoposti" data-yt-linkki="mailto">[sähköposti]</span>'
};

const TEKSTIT = {
  tarkista: {
    fi: {
      otsikko: 'Raportin tarkistus – AKVERI', kuvaus: 'Tarkista AKVERI-akkuraportin aitous raportin tunnuksella.',
      sisalto: `<section class="leveys tulos">
  <h1>Raportin tarkistus</h1>
  <p class="selite">Tarkistus näyttää AKVERIn palvelimelle rekisteröidyt tiedot. Vertaa niitä raporttiin: jos luvut, auto tai päivämäärä poikkeavat, raporttia on muutettu.</p>
  <form class="rivi-lomake ei-tulosteeseen" id="tarkistuslomake"><label class="vh" for="tunnus">Raportin tunnus</label><input id="tunnus" name="tunnus" placeholder="AK-XXXXX-XXXXX" autocomplete="off" required><button class="nappi" type="submit">Tarkista</button></form>
  <div id="tulos" aria-live="polite"></div>
  <form class="kortti ei-tulosteeseen piilossa" id="vinlomake">
    <h2>Vertaa valmistenumeroa</h2>
    <p class="selite">Kirjoita auton koko valmistenumero (VIN, 17 merkkiä). Numeroa ei tallenneta: tarkistus kertoo vain, onko raportti tehty tästä autosta.</p>
    <div class="rivi-lomake"><label class="vh" for="vin">Valmistenumero</label><input id="vin" maxlength="17" autocomplete="off" spellcheck="false" required><button class="nappi" type="submit">Vertaa</button></div>
    <div class="ilmoitus" id="vintulos"></div>
  </form>
</section>`
    },
    en: {
      otsikko: 'Verify a report – AKVERI', kuvaus: 'Check that an AKVERI battery report is genuine using its report ID.',
      sisalto: `<section class="leveys tulos">
  <h1>Verify a report</h1>
  <p class="selite">The check shows the details registered on the AKVERI server. Compare them with the report: if the figures, the car or the date differ, the report has been altered.</p>
  <form class="rivi-lomake ei-tulosteeseen" id="tarkistuslomake"><label class="vh" for="tunnus">Report ID</label><input id="tunnus" name="tunnus" placeholder="AK-XXXXX-XXXXX" autocomplete="off" required><button class="nappi" type="submit">Verify</button></form>
  <div id="tulos" aria-live="polite"></div>
  <form class="kortti ei-tulosteeseen piilossa" id="vinlomake">
    <h2>Compare the VIN</h2>
    <p class="selite">Enter the car's full vehicle identification number (VIN, 17 characters). The number is not stored: the check only tells whether the report was made for this car.</p>
    <div class="rivi-lomake"><label class="vh" for="vin">VIN</label><input id="vin" maxlength="17" autocomplete="off" spellcheck="false" required><button class="nappi" type="submit">Compare</button></div>
    <div class="ilmoitus" id="vintulos"></div>
  </form>
</section>`
    },
    sv: {
      otsikko: 'Kontrollera en rapport – AKVERI', kuvaus: 'Kontrollera att en AKVERI-batterirapport är äkta med rapportens kod.',
      sisalto: `<section class="leveys tulos">
  <h1>Kontrollera en rapport</h1>
  <p class="selite">Kontrollen visar de uppgifter som registrerats på AKVERIs server. Jämför dem med rapporten: om siffrorna, bilen eller datumet avviker har rapporten ändrats.</p>
  <form class="rivi-lomake ei-tulosteeseen" id="tarkistuslomake"><label class="vh" for="tunnus">Rapportkod</label><input id="tunnus" name="tunnus" placeholder="AK-XXXXX-XXXXX" autocomplete="off" required><button class="nappi" type="submit">Kontrollera</button></form>
  <div id="tulos" aria-live="polite"></div>
  <form class="kortti ei-tulosteeseen piilossa" id="vinlomake">
    <h2>Jämför chassinumret</h2>
    <p class="selite">Ange bilens fullständiga chassinummer (VIN, 17 tecken). Numret sparas inte: kontrollen visar bara om rapporten gäller den här bilen.</p>
    <div class="rivi-lomake"><label class="vh" for="vin">Chassinummer</label><input id="vin" maxlength="17" autocomplete="off" spellcheck="false" required><button class="nappi" type="submit">Jämför</button></div>
    <div class="ilmoitus" id="vintulos"></div>
  </form>
</section>`
    }
  },

  yhteystiedot: {
    fi: {
      otsikko: 'Yhteystiedot – AKVERI', kuvaus: 'Ota yhteyttä AKVERIin.',
      sisalto: `<section class="leveys">
  <div class="proosa"><h1>Yhteystiedot</h1>
  <p><b data-yt="nimi">[yrityksen nimi]</b><br><span data-yt-rivi="yTunnus">Y-tunnus <span data-yt="yTunnus"></span><br></span><span data-yt="osoite"></span></p>
  <p><span data-yt-rivi="sahkoposti">Sähköposti: <span data-yt="sahkoposti" data-yt-linkki="mailto"></span><br></span><span data-yt-rivi="puhelin">Puhelin: <span data-yt="puhelin" data-yt-linkki="tel"></span></span></p>
  <p class="paivays" id="yt-tyhja">Yhteystiedot päivitetään pian.</p></div>
  <form class="kortti proosa" id="yhteyslomake" novalidate>
    <h2>Lähetä viesti</h2>
    <p class="selite" data-ei-beta>Jos asia koskee mittausta, kirjoita mukaan raportin tai testin tunnus. Vastaamme sähköpostilla.</p>
    <div class="piilossa" id="y-beta" role="note"><p class="selite"><b>Beta-testaus.</b> Testaaminen on ilmaista. Tarvitset Android-puhelimen (Android 10 tai uudempi), Google-tilin ja oman OBD-lukulaitteen. Saat liittymislinkin ja ohjeet sähköpostiisi.</p><p class="selite">Emme korvaa lukulaitteen hankintaa, vaikka se ei toimisi autosi tai AKVERIn kanssa. Jos sinulla ei vielä ole lukulaitetta, kysy meiltä ennen ostamista.</p></div>
    <label for="y-nimi">Nimi</label><input id="y-nimi" name="nimi" autocomplete="name" required maxlength="120">
    <label for="y-posti">Sähköposti</label><input id="y-posti" name="sahkoposti" type="email" autocomplete="email" required maxlength="160">
    <label for="y-aihe">Aihe</label><select id="y-aihe" name="aihe">AIHEET</select>
    <div data-ei-beta><label for="y-tunnus">Raportin tai testin tunnus (valinnainen)</label><input id="y-tunnus" name="testitunnus" maxlength="20" autocomplete="off"></div>
    <div class="piilossa" data-vain-beta>
      <label for="y-google">Google-tilin sähköpostiosoite (sama tili kuin puhelimen Google Playssa)</label><input id="y-google" name="googleTili" type="email" autocomplete="off" maxlength="160">
      <label for="y-auto">Auton merkki, malli ja vuosimalli</label><input id="y-auto" name="auto" autocomplete="off" maxlength="160">
      <label for="y-lukulaite">OBD-lukulaite (merkki ja malli, tai ”ei vielä”)</label><input id="y-lukulaite" name="lukulaite" autocomplete="off" maxlength="160">
      <label for="y-puhelin">Puhelimen malli (vapaaehtoinen)</label><input id="y-puhelin" name="puhelin" autocomplete="off" maxlength="120">
      <label for="y-maa">Maa (vapaaehtoinen)</label><input id="y-maa" name="maa" autocomplete="country-name" maxlength="80">
    </div>
    <label for="y-viesti"><span data-ei-beta>Viesti</span><span class="piilossa" data-vain-beta>Lisätietoja (vapaaehtoinen)</span></label><textarea id="y-viesti" name="viesti" required maxlength="3000"></textarea>
    <div class="vh" aria-hidden="true"><label for="y-www">Jätä tyhjäksi</label><input id="y-www" name="www" tabindex="-1" autocomplete="off"></div>
    <p class="selite piilossa" data-vain-beta><b>Osoitteesi käyttö.</b> Lisäämme ilmoittamasi Google-tilin sähköpostiosoitteen Google Play Consolen testaajaluetteloon, jotta voit asentaa beta-version. Osoite välittyy silloin Googlelle. Nimeäsi, auton tietoja tai viestiäsi emme lähetä Googlelle.</p>
    <label class="valinta"><input type="checkbox" id="y-suostumus"> <span data-ei-beta>Tietojani saa käyttää viestiin vastaamiseen <a href="TIETOSUOJA">tietosuojaselosteen</a> mukaisesti.</span><span class="piilossa" data-vain-beta>Olen lukenut yllä olevat tiedot ja <a href="TIETOSUOJA">tietosuojaselosteen</a>. Google-tilini osoitteen saa lisätä testaajaluetteloon, ja minulle saa lähettää testausta koskevia viestejä.</span></label>
    <p><button class="nappi" type="submit">Lähetä</button></p>
    <div class="ilmoitus" id="y-ilmoitus" role="status"></div>
  </form>
</section>`,
      aiheet: ['Kysymys', 'Mittaus tai raportti', 'Krediitit ja ostot', 'Yhteistyö', 'Tietosuoja', 'Beta-testaus']
    },
    en: {
      otsikko: 'Contact – AKVERI', kuvaus: 'Contact AKVERI.',
      sisalto: `<section class="leveys">
  <div class="proosa"><h1>Contact</h1>
  <p><b data-yt="nimi">[yrityksen nimi]</b><br><span data-yt-rivi="yTunnus">Business ID <span data-yt="yTunnus"></span><br></span><span data-yt="osoite"></span></p>
  <p><span data-yt-rivi="sahkoposti">Email: <span data-yt="sahkoposti" data-yt-linkki="mailto"></span><br></span><span data-yt-rivi="puhelin">Phone: <span data-yt="puhelin" data-yt-linkki="tel"></span></span></p>
  <p class="paivays" id="yt-tyhja">Contact details will be added soon.</p></div>
  <form class="kortti proosa" id="yhteyslomake" novalidate>
    <h2>Send a message</h2>
    <p class="selite" data-ei-beta>If your message concerns a test, please include the report or test ID. We reply by email.</p>
    <div class="piilossa" id="y-beta" role="note"><p class="selite"><b>Beta testing.</b> Testing is free. You need an Android phone (Android 10 or newer), a Google account and your own OBD reader. We will send the opt-in link and instructions to your email.</p><p class="selite">We do not refund the cost of the reader, even if it does not work with your car or with AKVERI. If you do not have a reader yet, please ask us before you buy one.</p></div>
    <label for="y-nimi">Name</label><input id="y-nimi" name="nimi" autocomplete="name" required maxlength="120">
    <label for="y-posti">Email</label><input id="y-posti" name="sahkoposti" type="email" autocomplete="email" required maxlength="160">
    <label for="y-aihe">Subject</label><select id="y-aihe" name="aihe">AIHEET</select>
    <div data-ei-beta><label for="y-tunnus">Report or test ID (optional)</label><input id="y-tunnus" name="testitunnus" maxlength="20" autocomplete="off"></div>
    <div class="piilossa" data-vain-beta>
      <label for="y-google">Email address of your Google account (the one used on your phone in Google Play)</label><input id="y-google" name="googleTili" type="email" autocomplete="off" maxlength="160">
      <label for="y-auto">Car make, model and year</label><input id="y-auto" name="auto" autocomplete="off" maxlength="160">
      <label for="y-lukulaite">OBD reader (make and model, or “not yet”)</label><input id="y-lukulaite" name="lukulaite" autocomplete="off" maxlength="160">
      <label for="y-puhelin">Phone model (optional)</label><input id="y-puhelin" name="puhelin" autocomplete="off" maxlength="120">
      <label for="y-maa">Country (optional)</label><input id="y-maa" name="maa" autocomplete="country-name" maxlength="80">
    </div>
    <label for="y-viesti"><span data-ei-beta>Message</span><span class="piilossa" data-vain-beta>Additional information (optional)</span></label><textarea id="y-viesti" name="viesti" required maxlength="3000"></textarea>
    <div class="vh" aria-hidden="true"><label for="y-www">Leave empty</label><input id="y-www" name="www" tabindex="-1" autocomplete="off"></div>
    <p class="selite piilossa" data-vain-beta><b>How your address is used.</b> We add the email address of your Google account to the tester list in Google Play Console so that you can install the beta version. This means that the address is passed on to Google. We do not send Google your name, your car's details or your message.</p>
    <label class="valinta"><input type="checkbox" id="y-suostumus"> <span data-ei-beta>My details may be used to reply to this message as described in the <a href="TIETOSUOJA">privacy policy</a>.</span><span class="piilossa" data-vain-beta>I have read the information above and the <a href="TIETOSUOJA">privacy policy</a>. My Google account address may be added to the tester list, and I may be sent messages about the testing.</span></label>
    <p><button class="nappi" type="submit">Send</button></p>
    <div class="ilmoitus" id="y-ilmoitus" role="status"></div>
  </form>
</section>`,
      aiheet: ['Question', 'Test or report', 'Credits and purchases', 'Partnership', 'Privacy', 'Beta testing']
    },
    sv: {
      otsikko: 'Kontakt – AKVERI', kuvaus: 'Kontakta AKVERI.',
      sisalto: `<section class="leveys">
  <div class="proosa"><h1>Kontakt</h1>
  <p><b data-yt="nimi">[yrityksen nimi]</b><br><span data-yt-rivi="yTunnus">FO-nummer <span data-yt="yTunnus"></span><br></span><span data-yt="osoite"></span></p>
  <p><span data-yt-rivi="sahkoposti">E-post: <span data-yt="sahkoposti" data-yt-linkki="mailto"></span><br></span><span data-yt-rivi="puhelin">Telefon: <span data-yt="puhelin" data-yt-linkki="tel"></span></span></p>
  <p class="paivays" id="yt-tyhja">Kontaktuppgifterna läggs till inom kort.</p></div>
  <form class="kortti proosa" id="yhteyslomake" novalidate>
    <h2>Skicka ett meddelande</h2>
    <p class="selite" data-ei-beta>Om ärendet gäller ett test, ange rapportens eller testets kod. Vi svarar per e-post.</p>
    <div class="piilossa" id="y-beta" role="note"><p class="selite"><b>Betatestning.</b> Testningen är gratis. Du behöver en Android-telefon (Android 10 eller nyare), ett Google-konto och en egen OBD-läsare. Vi skickar anslutningslänken och anvisningarna till din e-post.</p><p class="selite">Vi ersätter inte kostnaden för läsaren, även om den inte fungerar med din bil eller med AKVERI. Fråga oss innan du köper en läsare om du inte redan har en.</p></div>
    <label for="y-nimi">Namn</label><input id="y-nimi" name="nimi" autocomplete="name" required maxlength="120">
    <label for="y-posti">E-post</label><input id="y-posti" name="sahkoposti" type="email" autocomplete="email" required maxlength="160">
    <label for="y-aihe">Ämne</label><select id="y-aihe" name="aihe">AIHEET</select>
    <div data-ei-beta><label for="y-tunnus">Rapportens eller testets kod (frivilligt)</label><input id="y-tunnus" name="testitunnus" maxlength="20" autocomplete="off"></div>
    <div class="piilossa" data-vain-beta>
      <label for="y-google">Google-kontots e-postadress (samma konto som i telefonens Google Play)</label><input id="y-google" name="googleTili" type="email" autocomplete="off" maxlength="160">
      <label for="y-auto">Bilens märke, modell och årsmodell</label><input id="y-auto" name="auto" autocomplete="off" maxlength="160">
      <label for="y-lukulaite">OBD-läsare (märke och modell, eller ”inte ännu”)</label><input id="y-lukulaite" name="lukulaite" autocomplete="off" maxlength="160">
      <label for="y-puhelin">Telefonens modell (frivilligt)</label><input id="y-puhelin" name="puhelin" autocomplete="off" maxlength="120">
      <label for="y-maa">Land (frivilligt)</label><input id="y-maa" name="maa" autocomplete="country-name" maxlength="80">
    </div>
    <label for="y-viesti"><span data-ei-beta>Meddelande</span><span class="piilossa" data-vain-beta>Mer information (frivilligt)</span></label><textarea id="y-viesti" name="viesti" required maxlength="3000"></textarea>
    <div class="vh" aria-hidden="true"><label for="y-www">Lämna tomt</label><input id="y-www" name="www" tabindex="-1" autocomplete="off"></div>
    <p class="selite piilossa" data-vain-beta><b>Så används din adress.</b> Vi lägger till Google-kontots e-postadress i testarlistan i Google Play Console så att du kan installera betaversionen. Adressen lämnas då ut till Google. Vi skickar inte ditt namn, bilens uppgifter eller ditt meddelande till Google.</p>
    <label class="valinta"><input type="checkbox" id="y-suostumus"> <span data-ei-beta>Mina uppgifter får användas för att svara på meddelandet enligt <a href="TIETOSUOJA">dataskyddsbeskrivningen</a>.</span><span class="piilossa" data-vain-beta>Jag har läst informationen ovan och <a href="TIETOSUOJA">dataskyddsbeskrivningen</a>. Google-kontots adress får läggas till i testarlistan, och jag får kontaktas om testningen.</span></label>
    <p><button class="nappi" type="submit">Skicka</button></p>
    <div class="ilmoitus" id="y-ilmoitus" role="status"></div>
  </form>
</section>`,
      aiheet: ['Fråga', 'Test eller rapport', 'Krediter och köp', 'Samarbete', 'Dataskydd', 'Betatestning']
    }
  },

  menetelma: {
    fi: {
      otsikko: 'Menetelmä ja usein kysytyt – AKVERI', kuvaus: 'Näin AKVERI mittaa sähköauton ajoakun kunnon, kuinka tarkkoja tulokset ovat ja mitkä ovat mittausten rajoitukset.',
      sisalto: `<section class="leveys"><article class="proosa">
<h1>Näin AKVERI mittaa</h1>
<p>AKVERI lukee ajoakun tiedot auton akunhallinnasta diagnostiikkaliitännän kautta lukulaitteella ja laskee niistä akun kunnon ja kapasiteetin. Mittaus tehdään samoilla periaatteilla kuin alan vakiintuneissa akkutesteissä: akkuun ladattu tai siitä otettu energia mitataan akun omasta jännitteestä ja virrasta, ja tulosta verrataan akun alkuperäiseen kapasiteettiin. AKVERI ei käytä omia antureita eikä muuta auton ilmoittamia arvoja.</p>
<h2>Mittaukset</h2>
<ul>
<li><b>Kapasiteettimittaus</b> on tarkin mittaus. Akku ladataan lähes tyhjästä täyteen, ja energia mitataan koko latauksen ajan. Mittaus kestää yleensä 8–14 tuntia.</li>
<li><b>Täysi akkutesti</b> yhdistää ajon ja latauksen. Kaksi toisistaan riippumatonta tulosta verrataan keskenään.</li>
<li><b>Ajotesti</b> mittaa ajossa akusta otetun energian ja varaustilan muutoksen. Ajon voi jakaa useaan kertaan, ja välissä voi ladata.</li>
<li><b>Pikatarkastus</b> ja <b>pika-ajotesti</b> kertovat akunhallinnan oman kuntoarvion. Raportissa ja tarkistussivulla se merkitään aina akunhallinnan arvioksi, ei mitatuksi kunnoksi.</li>
<li><b>Kuormitustesti</b>, <b>pikalataustesti</b> ja <b>itsepurkaustesti</b> eivät anna kuntoprosenttia. Ne kertovat akun sisäisestä resistanssista, latauskäyrästä ja kennojen itsepurkautumisesta.</li>
</ul>
<h2>Tarkkuus</h2>
<p>Jokaiselle mitatulle tulokselle lasketaan epävarmuus, joka näkyy raportissa. Jos mittaus ei täytä tarkkuusvaatimusta, esimerkiksi ajo jää liian lyhyeksi tai yhteys autoon katkeaa niin, ettei katkon aikaista energiaa voida täydentää auton omista laskureista, raporttia ei tehdä. Mahdoton tulos, kuten väärin valitusta automallista johtuva, hylätään järkevyystarkistuksessa.</p>
<h2>Rajoitukset</h2>
<ul>
<li>Tulokset perustuvat auton akunhallinnan luovuttamiin mittaustietoihin.</li>
<li>Akunhallinnan oma kuntoarvio voi poiketa todellisesta kunnosta, ja joissakin merkeissä se jää vuosiksi lähes 100 %:iin. Tarkin kunto saadaan kapasiteettimittauksella tai täydellä akkutestillä.</li>
<li>Mallien tuki on joko varmistettu tai kokeellinen. Varmistetuilla malleilla on tehty mittauksia oikeilla autoilla. Kokeelliset mallit on toteutettu julkaistujen tietojen ja simulointien perusteella, ja kokeellisesta tuesta kerrotaan raportissa ja tarkistussivulla.</li>
<li>Akun lämpötila vaikuttaa tuloksiin. Vertailukelpoisin tulos saadaan, kun akku on 15–35 °C.</li>
<li>Raportti kuvaa akun tilaa mittaushetkellä. Se ei ole takuu akun tai auton kunnosta eikä niiden kestosta.</li>
</ul>
<h2>Raportin aitous</h2>
<p>Jokaisella raportilla on yksilöllinen tunnus ja QR-koodi, jotka avaavat raportin tarkistussivun. Tarkistussivun tiedot tallennetaan AKVERIn palvelimelle mittauksen päätyttyä. Raportin tunnistetiedot, kuten valmistenumero, mittarilukema ja mittausaika, lukitaan rekisteröinnissä. Jos raportti lasketaan myöhemmin uudelleen uudemmalla AKVERI-versiolla, tarkistussivulla näkyy myös ensimmäinen tulos. PDF-tiedostoa voi muokata, joten vertaa raportin lukuja aina tarkistussivuun.</p>
<h2>Usein kysytyt</h2>
<h3>Mikä mittaus kannattaa valita?</h3>
<p>Auton kauppaan tai kunnon todentamiseen kapasiteettimittaus tai täysi akkutesti. Ajotesti on hyvä, kun latauspaikkaa ei ole käytettävissä. Pikatarkastus sopii nopeaan tarkistukseen, mutta se kertoo vain akunhallinnan arvion.</p>
<h3>Tarvitaanko tietokone?</h3>
<p>Ei. Mittauksen voi tehdä Android-puhelimella ja lukulaitteella.</p>
<h3>Mitä lukulaitteita tuetaan?</h3>
<p>Varmistettu lukulaite on OBDLink EX (USB), ja sitä suosittelemme. Muut OBDLink-mallit (MX+, LX, SX, MX ja CX), Vgate vLinker -mallit, ELS27, ELM327-yhteensopivat lukulaitteet sekä Android-sovelluksessa Bluetooth LE -lukulaitteet (esimerkiksi Veepeak BLE) ovat kokeellisia, ja niiden käyttö on käyttäjän vastuulla. Kaikilla lukulaitteilla on samat tiedonsiirron vaatimukset. Halvat ELM327-kopiot eivät yleensä pysy Teslan tiedonsiirron tahdissa. Wi-Fi-lukulaitteita ei tueta.</p>
<h3>Miten heikko lukulaite huomataan?</h3>
<p>AKVERI tunnistaa lukulaitteen sen omista vastauksista ja tarkistaa jokaisessa mittauksessa ennen aloitusta ja koko mittauksen ajan, että akun tiedot tulevat luotettavasti. Heikolla tiedonsiirrolla mittausta ei aloiteta, ja jos tiedonsiirto heikkenee mittauksen aikana, mittaus keskeytetään ennen kuin tulos vääristyy. Silloin raporttia ei tehdä, eikä mittauksesta veloiteta. Raportissa ja tarkistussivulla kerrotaan, millä lukulaitteella mittaus tehtiin.</p>
<h3>Voiko mittauksen keskeyttää?</h3>
<p>Pitkät mittaukset voi tallentaa ja jatkaa myöhemmin. Autoissa, jotka eivät ilmoita elinkaaren energialaskureita (Nissan Leaf ja Ariya, MG, Peugeot, Opel, Citroën ja DS sekä BYD), kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana.</p>
<h3>Mitä tietoja tallennetaan?</h3>
<p>Rekisteröidyn raportin tiedot tallennetaan, jotta raportin voi tarkistaa. Kehitykseen tallennetaan anonyymia aineistoa ilman valmistenumeroa, rekisterinumeroa ja nimiä. Tarkemmat tiedot ovat <a href="TIETOSUOJA">tietosuojaselosteessa</a>.</p>
<h2>Muutokset</h2>
<ul>
<li><b>1.0.19:</b> Kokeellinen tuki uusille malleille: Hyundai Kona Electric (2023–), Ioniq 9 ja Inster, Kia EV3, EV4, EV5, EV9 ja PV5, Genesis GV60, Electrified GV70 ja Electrified G80, Peugeot e-208 ja e-2008, Opel Corsa-e ja Mokka-e, Citroën ë-C4 ja ë-C4 X, DS 3 E-Tense sekä BYD Atto 2, Atto 3, Dolphin, Dolphin Surf, Seal, Seal U ja Sealion 7. Android-sovellus tukee Bluetooth LE -lukulaitteita. Uusi auto tallennetaan yhdistettäessä autosta luetuilla tiedoilla, ja mittauksen voi aloittaa heti. Testilistassa kerrotaan, miksi jokin testi ei ole käytettävissä autollesi. Yhteydestä, jossa mittausta ei aloitettu, tallennetaan kehitykseen anonyymi yhteyskokemus. Autolle, jota ei vielä tueta, voi tehdä kartoituksen, joka lähettää autolle vain lukukyselyjä ja auttaa rakentamaan auton tuen.</li>
<li><b>1.0.18:</b> Automaattisesti tunnistettu auto vahvistetaan ennen mittausta, eikä tukematonta saman merkin mallia tulkita tuetuksi. Tunnistus tallentaa kehitykseen myös tukemattomien autojen vastaukset uusien mallien tukea varten. Itsepurkaustesti kestää MEB-autoissa, Leafissa ja Ariyassa vähintään 12 tuntia, jotta vuoto erottuu mittaustarkkuuden pyöristyksestä. Kaikki tuetut mallit, vuosimallit ja akkukoot on käyty läpi erikseen. Akun kennomäärä tarkistetaan nyt myös akun jännitteestä, joten väärin valittu akun koko korjautuu eikä mittaus jää odottamaan kennoja, joita autossa ei ole. Jos akun koko ei selviä autosta, valitset sen suoraan vaihtoehdoista.</li>
<li><b>1.0.17:</b> Tuki Volkswagen ID.7:lle ja ID. Buzzille (77, 79 ja 86 kWh), uusille MEB-akuille (59 ja 79 kWh), Škoda Elroqille, Cupra Tavascanille, Kia Niro EV:lle (2022–), Nissan Ariyalle sekä Ioniq 5:n, Ioniq 6:n ja EV6:n uusille akuille. Auton voi tunnistaa automaattisesti. Akun koko tarkistetaan autosta ja korjataan tarvittaessa ennen mittausta. Akunhallinnan varaustilaa verrataan kennojännitteisiin, eikä mittausta tehdä, jos ne eivät sovi yhteen. Kun auto on sammutettu, AKVERI kysyy tietoja vain kerran minuutissa, jotta 12 V:n akku ei kulu.</li>
<li><b>1.0.16:</b> Beta-testaajaksi voi ilmoittautua omalla lomakkeella, ja tietosuojaselosteessa kerrotaan testaajien tietojen käytöstä. Käyttöehdoissa ja ohjeessa kerrotaan lukulaitteen hankinnasta. Matkan yksiköksi voi valita mailit. Lukulaitteen kytkentäohjeet koskevat kaikkia puhelimen liitäntöjä.</li>
<li><b>1.0.14:</b> Beta-vaiheen raportit merkitään BETA-merkinnällä, ja beta-vaiheen mittauksista lähetetään kehitystiedosto ilman tunnistetietoja. Sovellus kertoo, jos mittaus pysähtyi sovelluksen sulkeutuessa, ja varoittaa, jos puhelin tai tietokone ei lataudu pitkän mittauksen aikana. Käyttöohjeeseen lisättiin osio laitteen käytöstä mittauksen aikana. Käyttöönottopäivä valitaan kalenterista, ja englanninkielisissä päiväyksissä kuukausi kirjoitetaan nimellä.</li>
<li><b>1.0.12:</b> Lukulaitteet tunnistetaan niiden omista vastauksista, ja muut kuin varmistetut lukulaitteet voi ottaa kokeellisesti käyttöön. Tiedonsiirron laatu tarkistetaan jokaisessa mittauksessa ennen aloitusta ja koko mittauksen ajan. Lukulaite näkyy raportissa ja tarkistussivulla. Sovellukseen valittava vaalea tai tumma tila.</li>
<li><b>1.0.11:</b> Rekisteröidyn raportin tunnistetiedot lukitaan, ja uudelleen lasketun raportin ensimmäinen tulos näkyy tarkistussivulla. Mallien tuki näytetään sovelluksessa, raportissa ja tarkistussivulla. Päivityskysely ja muistutus puhelimen virransäästöstä pitkissä mittauksissa. Yksityisen käytön valinta säilyy asetuksissa.</li>
<li><b>1.0.10:</b> Katkojen ja taukojen käsittely kapasiteettimittauksessa tarkentui, ja kahden ristiriitaisen tuloksen yhdistäminen tiukentui.</li>
<li><b>1.0.9:</b> Raportti ja tarkistussivu kertovat, onko kunto mitattu vai akunhallinnan arvio. Ajon jarrutus ei enää aloita latausvaihetta.</li>
</ul>
</article></section>`
    },
    en: {
      otsikko: 'Method and FAQ – AKVERI', kuvaus: 'How AKVERI measures the condition of an electric car’s traction battery, how accurate the results are and what the limitations are.',
      sisalto: `<section class="leveys"><article class="proosa">
<h1>How AKVERI measures</h1>
<p>AKVERI reads traction battery data from the car’s battery management system through the diagnostic port using an OBD reader and calculates the battery’s health and capacity from it. The measurement follows the same principles as established battery tests in the industry: the energy charged into or taken from the battery is measured from the battery’s own voltage and current, and the result is compared with the battery’s original capacity. AKVERI uses no sensors of its own and does not alter the values reported by the car.</p>
<h2>Tests</h2>
<ul>
<li><b>The capacity test</b> is the most accurate test. The battery is charged from nearly empty to full, and the energy is measured throughout the charge. The test usually takes 8–14 hours.</li>
<li><b>The full battery test</b> combines driving and charging. Two independent results are compared with each other.</li>
<li><b>The driving test</b> measures the energy taken from the battery while driving and the change in state of charge. The drive can be split into several parts, with charging in between.</li>
<li><b>The quick check</b> and <b>quick driving test</b> report the battery management system’s own health estimate. In the report and on the verification page it is always marked as an estimate, not as measured health.</li>
<li><b>The load test</b>, <b>fast charging test</b> and <b>self-discharge test</b> do not give a health percentage. They describe the battery’s internal resistance, charging curve and cell self-discharge.</li>
</ul>
<h2>Accuracy</h2>
<p>An uncertainty is calculated for every measured result and shown in the report. If a test does not meet the accuracy requirement, for example because the drive is too short or the connection to the car is lost so that the energy during the gap cannot be filled in from the car’s own counters, no report is made. An impossible result, such as one caused by selecting the wrong car model, is rejected by the plausibility check.</p>
<h2>Limitations</h2>
<ul>
<li>The results are based on measurement data provided by the car’s battery management system.</li>
<li>The battery management system’s own health estimate may differ from the actual health, and on some makes it stays close to 100% for years. The most accurate health is obtained with a capacity test or a full battery test.</li>
<li>Model support is either verified or experimental. Verified models have been tested on real cars. Experimental models have been implemented from published data and simulations, and experimental support is stated in the report and on the verification page.</li>
<li>Battery temperature affects the results. The most comparable result is obtained when the battery is at 15–35 °C.</li>
<li>The report describes the condition of the battery at the time of the test. It is not a guarantee of the condition or durability of the battery or the car.</li>
</ul>
<h2>Authenticity of the report</h2>
<p>Every report has a unique ID and QR code that open the report’s verification page. The details on the verification page are saved on the AKVERI server when the test ends. The identifying details of the report, such as the VIN, odometer reading and test time, are locked at registration. If the report is later recalculated with a newer AKVERI version, the verification page also shows the first result. A PDF file can be edited, so always compare the figures in the report with the verification page.</p>
<h2>Frequently asked questions</h2>
<h3>Which test should I choose?</h3>
<p>For a car sale or to verify battery health, a capacity test or a full battery test. The driving test is a good option when no charging point is available. The quick check is suitable for a quick look, but it only reports the battery management system’s estimate.</p>
<h3>Do I need a computer?</h3>
<p>No. The test can be carried out with an Android phone and an OBD reader.</p>
<h3>Which adapters are supported?</h3>
<p>The verified reader is the OBDLink EX (USB), and it is the one we recommend. Other OBDLink models (MX+, LX, SX, MX and CX), Vgate vLinker models, the ELS27, ELM327-compatible readers and, in the Android app, Bluetooth LE readers (for example Veepeak BLE) are experimental, and they are used at the user’s own responsibility. All readers must meet the same data transfer requirements. Low-cost ELM327 copies usually cannot keep up with a Tesla’s data traffic. Wi-Fi readers are not supported.</p>
<h3>How is a weak reader detected?</h3>
<p>AKVERI identifies the reader from its own responses and, in every test, checks before the start and throughout the test that the battery data comes through reliably. With weak data transfer the test is not started, and if the data transfer weakens during the test, the test is stopped before the result is distorted. In that case no report is made and the test is not charged. The report and the verification page show which reader was used.</p>
<h3>Can a test be paused?</h3>
<p>Long tests can be saved and continued later. On cars that do not report lifetime energy counters (Nissan Leaf and Ariya, MG, Peugeot, Opel, Citroën and DS, and BYD), a capacity test cannot be saved for a break during charging.</p>
<h3>What data is stored?</h3>
<p>The details of a registered report are stored so that the report can be verified. Anonymous data without the VIN, registration number or names is stored for development. Further information is in the <a href="TIETOSUOJA">privacy policy</a>.</p>
<h2>Changes</h2>
<ul>
<li><b>1.0.19:</b> Experimental support for new models: Hyundai Kona Electric (2023–), Ioniq 9 and Inster, Kia EV3, EV4, EV5, EV9 and PV5, Genesis GV60, Electrified GV70 and Electrified G80, Peugeot e-208 and e-2008, Opel Corsa-e and Mokka-e, Citroën ë-C4 and ë-C4 X, DS 3 E-Tense, and BYD Atto 2, Atto 3, Dolphin, Dolphin Surf, Seal, Seal U and Sealion 7. The Android app supports Bluetooth LE readers. A new car is saved when connecting, with the details read from the car, and the test can start right away. The test list explains why a test is not available for your car. For a connection in which no test was started, an anonymous connection record is stored for development. A car that is not supported yet can be mapped: the mapping sends the car only read requests and helps build support for the car.</li>
<li><b>1.0.18:</b> An automatically identified car is confirmed before the test, and an unsupported model of the same make is not taken for a supported one. The identification also stores the responses of unsupported cars for development, to add support for new models. The self-discharge test lasts at least 12 hours on MEB cars, the Leaf and the Ariya so that a leak can be told apart from rounding caused by the measurement resolution. Every supported model, model year and battery size has been checked separately. The number of cells is now also checked from the pack voltage, so a wrongly selected battery size is corrected and the measurement does not wait for cells the car does not have. If the battery size cannot be determined from the car, you select it directly from the options.</li>
<li><b>1.0.17:</b> Support for the Volkswagen ID.7 and ID. Buzz (77, 79 and 86 kWh), the new MEB batteries (59 and 79 kWh), Škoda Elroq, Cupra Tavascan, Kia Niro EV (2022–), Nissan Ariya and the new batteries of the Ioniq 5, Ioniq 6 and EV6. The car can be identified automatically. The battery size is checked from the car and corrected if needed before the test. The state of charge reported by the battery management system is compared with the cell voltages, and no test is done if they do not match. When the car is switched off, AKVERI requests data only once a minute so that the 12 V battery is not drained.</li>
<li><b>1.0.16:</b> Beta testers can sign up with their own form, and the privacy policy describes how their details are used. The terms and the guide explain that users obtain the reader themselves. Distances can be shown in miles. The instructions for connecting the reader cover all phone ports. Large numbers are displayed correctly in the English app.</li>
<li><b>1.0.14:</b> Reports made during the beta stage are marked BETA, and a development file without identifying details is sent from beta-stage measurements. The app tells you if a measurement stopped because the app was closed, and warns you if the phone or computer is not charging during a long measurement. The user guide has a new section on using the device during a measurement. The first registration date is picked from a calendar, and English dates show the month by name.</li>
<li><b>1.0.12:</b> OBD readers are identified from their own responses, and readers other than the verified one can be used on an experimental basis. The quality of the data transfer is checked in every test before the start and throughout the test. The reader is shown in the report and on the verification page. A selectable light or dark theme in the app.</li>
<li><b>1.0.11:</b> The identifying details of a registered report are locked, and the first result of a recalculated report is shown on the verification page. Model support is shown in the app, in the report and on the verification page. Update prompt and a reminder about the phone’s battery saver for long tests. The private use setting is now kept.</li>
<li><b>1.0.10:</b> More accurate handling of gaps and breaks in the capacity test, and stricter combining of two conflicting results.</li>
<li><b>1.0.9:</b> The report and the verification page state whether the health was measured or is the battery management system’s estimate. Braking while driving no longer starts the charging phase.</li>
</ul>
</article></section>`
    },
    sv: {
      otsikko: 'Metod och vanliga frågor – AKVERI', kuvaus: 'Så mäter AKVERI skicket på en elbils drivbatteri, hur noggranna resultaten är och vilka begränsningarna är.',
      sisalto: `<section class="leveys"><article class="proosa">
<h1>Så mäter AKVERI</h1>
<p>AKVERI läser drivbatteriets uppgifter från bilens batterihanteringssystem via diagnosuttaget med en OBD-läsare och beräknar batteriets hälsa och kapacitet utifrån dem. Mätningen följer samma principer som etablerade batteritester i branschen: energin som laddas in i eller tas ut ur batteriet mäts från batteriets egen spänning och ström, och resultatet jämförs med batteriets ursprungliga kapacitet. AKVERI använder inga egna sensorer och ändrar inte de värden som bilen rapporterar.</p>
<h2>Tester</h2>
<ul>
<li><b>Kapacitetstestet</b> är det noggrannaste testet. Batteriet laddas från nästan tomt till fullt, och energin mäts under hela laddningen. Testet tar vanligen 8–14 timmar.</li>
<li><b>Det fullständiga batteritestet</b> kombinerar körning och laddning. Två oberoende resultat jämförs med varandra.</li>
<li><b>Körtestet</b> mäter energin som tas ur batteriet under körning och förändringen i laddningsnivå. Körningen kan delas upp i flera delar, med laddning emellan.</li>
<li><b>Snabbkontrollen</b> och <b>det snabba körtestet</b> anger batterihanteringssystemets egen uppskattning av hälsan. I rapporten och på kontrollsidan markeras den alltid som en uppskattning, inte som uppmätt hälsa.</li>
<li><b>Belastningstestet</b>, <b>snabbladdningstestet</b> och <b>självurladdningstestet</b> ger ingen hälsoprocent. De beskriver batteriets inre resistans, laddningskurva och cellernas självurladdning.</li>
</ul>
<h2>Noggrannhet</h2>
<p>För varje uppmätt resultat beräknas en osäkerhet som visas i rapporten. Om ett test inte uppfyller noggrannhetskravet, till exempel för att körningen blir för kort eller förbindelsen till bilen bryts så att energin under avbrottet inte kan kompletteras från bilens egna räknare, görs ingen rapport. Ett omöjligt resultat, till exempel på grund av fel vald bilmodell, förkastas vid rimlighetskontrollen.</p>
<h2>Begränsningar</h2>
<ul>
<li>Resultaten baseras på mätdata från bilens batterihanteringssystem.</li>
<li>Batterihanteringssystemets egen uppskattning av hälsan kan avvika från den verkliga hälsan, och hos vissa märken ligger den nära 100 % i flera år. Den noggrannaste hälsan fås med ett kapacitetstest eller ett fullständigt batteritest.</li>
<li>Modellstödet är antingen verifierat eller experimentellt. Verifierade modeller har testats på riktiga bilar. Experimentella modeller har implementerats utifrån publicerade uppgifter och simuleringar, och experimentellt stöd anges i rapporten och på kontrollsidan.</li>
<li>Batteriets temperatur påverkar resultaten. Det mest jämförbara resultatet fås när batteriet håller 15–35 °C.</li>
<li>Rapporten beskriver batteriets skick vid testtillfället. Den är ingen garanti för batteriets eller bilens skick eller hållbarhet.</li>
</ul>
<h2>Rapportens äkthet</h2>
<p>Varje rapport har en unik kod och QR-kod som öppnar rapportens kontrollsida. Uppgifterna på kontrollsidan sparas på AKVERIs server när testet avslutas. Rapportens identifieringsuppgifter, såsom chassinummer, mätarställning och testtid, låses vid registreringen. Om rapporten senare räknas om med en nyare AKVERI-version visar kontrollsidan även det första resultatet. En PDF-fil kan redigeras, så jämför alltid siffrorna i rapporten med kontrollsidan.</p>
<h2>Vanliga frågor</h2>
<h3>Vilket test ska jag välja?</h3>
<p>Vid bilköp eller för att verifiera batteriets hälsa ett kapacitetstest eller ett fullständigt batteritest. Körtestet passar när ingen laddningsplats finns. Snabbkontrollen passar för en snabb koll, men den anger bara batterihanteringssystemets uppskattning.</p>
<h3>Behövs en dator?</h3>
<p>Nej. Testet kan utföras med en Android-telefon och en OBD-läsare.</p>
<h3>Vilka adaptrar stöds?</h3>
<p>Den verifierade läsaren är OBDLink EX (USB), och den rekommenderar vi. Andra OBDLink-modeller (MX+, LX, SX, MX och CX), Vgate vLinker-modeller, ELS27, ELM327-kompatibla läsare samt i Android-appen Bluetooth LE-läsare (till exempel Veepeak BLE) är experimentella och används på användarens eget ansvar. Alla läsare har samma krav på dataöverföringen. Billiga ELM327-kopior hinner oftast inte med en Teslas dataöverföring. Wi-Fi-läsare stöds inte.</p>
<h3>Hur upptäcks en svag läsare?</h3>
<p>AKVERI identifierar läsaren utifrån dess egna svar och kontrollerar vid varje test före starten och under hela testet att batteriuppgifterna kommer fram tillförlitligt. Vid svag dataöverföring startas testet inte, och om dataöverföringen försämras under testet avbryts testet innan resultatet förvrängs. Då görs ingen rapport och testet debiteras inte. I rapporten och på kontrollsidan anges vilken läsare som användes.</p>
<h3>Kan ett test pausas?</h3>
<p>Långa tester kan sparas och fortsättas senare. På bilar som inte rapporterar livstidsräknare för energi (Nissan Leaf och Ariya, MG, Peugeot, Opel, Citroën och DS samt BYD) kan ett kapacitetstest inte sparas för ett uppehåll under laddningen.</p>
<h3>Vilka uppgifter sparas?</h3>
<p>Uppgifterna i en registrerad rapport sparas så att rapporten kan kontrolleras. Anonyma data utan chassinummer, registreringsnummer och namn sparas för utvecklingen. Mer information finns i <a href="TIETOSUOJA">dataskyddsbeskrivningen</a>.</p>
<h2>Ändringar</h2>
<ul>
<li><b>1.0.19:</b> Experimentellt stöd för nya modeller: Hyundai Kona Electric (2023–), Ioniq 9 och Inster, Kia EV3, EV4, EV5, EV9 och PV5, Genesis GV60, Electrified GV70 och Electrified G80, Peugeot e-208 och e-2008, Opel Corsa-e och Mokka-e, Citroën ë-C4 och ë-C4 X, DS 3 E-Tense samt BYD Atto 2, Atto 3, Dolphin, Dolphin Surf, Seal, Seal U och Sealion 7. Android-appen stöder Bluetooth LE-läsare. En ny bil sparas vid anslutningen med uppgifterna som lästs från bilen, och testet kan startas direkt. Testlistan förklarar varför ett test inte är tillgängligt för din bil. För en anslutning där inget test startades sparas en anonym anslutningspost för utveckling. En bil som ännu inte stöds kan kartläggas: kartläggningen skickar bara läsförfrågningar till bilen och hjälper oss att bygga stöd för den.</li>
<li><b>1.0.18:</b> En automatiskt identifierad bil bekräftas före testet, och en modell av samma märke som inte stöds tolkas inte som en modell som stöds. Identifieringen sparar även svaren från bilar som inte stöds för utvecklingen, för att lägga till stöd för nya modeller. Självurladdningstestet varar minst 12 timmar i MEB-bilar, Leaf och Ariya, så att ett läckage kan skiljas från avrundning som beror på mätupplösningen. Alla modeller, årsmodeller och batteristorlekar som stöds har kontrollerats var för sig. Antalet celler kontrolleras nu även utifrån batterispänningen, så att en felaktigt vald batteristorlek rättas och mätningen inte väntar på celler som bilen inte har. Om batteristorleken inte kan fastställas från bilen väljer du den direkt bland alternativen.</li>
<li><b>1.0.17:</b> Stöd för Volkswagen ID.7 och ID. Buzz (77, 79 och 86 kWh), de nya MEB-batterierna (59 och 79 kWh), Škoda Elroq, Cupra Tavascan, Kia Niro EV (2022–), Nissan Ariya och de nya batterierna i Ioniq 5, Ioniq 6 och EV6. Bilen kan identifieras automatiskt. Batteristorleken kontrolleras från bilen och korrigeras vid behov före testet. Laddningsnivån som batterihanteringen rapporterar jämförs med cellspänningarna, och inget test görs om de inte stämmer överens. När bilen är avstängd frågar AKVERI efter data bara en gång i minuten, så att 12 V-batteriet inte laddas ur.</li>
<li><b>1.0.16:</b> Betatestare kan anmäla sig med ett eget formulär, och dataskyddsbeskrivningen berättar hur deras uppgifter används. I villkoren och anvisningarna framgår att användaren själv skaffar läsaren. Sträckor kan visas i engelska mil. Anvisningarna för anslutning av läsaren gäller alla telefonuttag.</li>
<li><b>1.0.14:</b> Rapporter från betafasen märks BETA, och från mätningar under betafasen skickas en utvecklingsfil utan identifierande uppgifter. Appen meddelar om en mätning stoppades för att appen stängdes, och varnar om telefonen eller datorn inte laddas under en lång mätning. Bruksanvisningen har ett nytt avsnitt om att använda enheten under en mätning. Datum för första registrering väljs i en kalender.</li>
<li><b>1.0.12:</b> OBD-läsare identifieras utifrån sina egna svar, och andra läsare än den verifierade kan användas experimentellt. Dataöverföringens kvalitet kontrolleras vid varje test före starten och under hela testet. Läsaren visas i rapporten och på kontrollsidan. Ett valbart ljust eller mörkt tema i appen.</li>
<li><b>1.0.11:</b> Identifieringsuppgifterna i en registrerad rapport låses, och det första resultatet för en omräknad rapport visas på kontrollsidan. Modellstödet visas i appen, i rapporten och på kontrollsidan. Uppdateringsfråga och en påminnelse om telefonens batterisparläge vid långa tester. Valet privat användning sparas nu.</li>
<li><b>1.0.10:</b> Noggrannare hantering av avbrott och uppehåll i kapacitetstestet och striktare sammanslagning av två motstridiga resultat.</li>
<li><b>1.0.9:</b> Rapporten och kontrollsidan anger om hälsan är uppmätt eller batterihanteringssystemets uppskattning. Inbromsning under körning startar inte längre laddningsfasen.</li>
</ul>
</article></section>`
    }
  },

  ehdot: {
    fi: {
      otsikko: 'Käyttöehdot – AKVERI', kuvaus: 'AKVERI-sovelluksen ja akveri.fi-palvelun käyttöehdot.', h1: 'Käyttöehdot',
      teksti: `<h2>1. Palveluntarjoaja</h2>
<p>Palvelun tarjoaa ${YT.nimi}<span data-yt-rivi="yTunnus"> (Y-tunnus ${YT.yTunnus})</span><span data-yt-rivi="osoite">, ${YT.osoite}</span>. Yhteydenotot: ${YT.posti}.</p>
<h2>2. Palvelun sisältö</h2>
<p>AKVERI on sovellus, joka lukee sähköauton ajoakun tietoja auton akunhallinnasta ja muodostaa niistä raportin. akveri.fi-palvelussa raportin aitouden voi tarkistaa raportin tunnuksella. Palveluntarjoaja kehittää palvelua jatkuvasti eikä takaa, että se toimii keskeytyksettä tai kaikissa automalleissa.</p>
<h2>3. Krediitit ja maksaminen</h2>
<ul>
<li>Mittaukset maksetaan krediiteillä, jotka ostetaan sovelluksessa Google Playn kautta. Maksun käsittelee Google, ja ostoon sovelletaan myös Google Playn ehtoja.</li>
<li>Mittauksen hinta krediitteinä riippuu mittaustyypistä, ja se näkyy sovelluksessa ennen mittauksen aloittamista. Hinta kattaa mittauksen ja sen raportin, ja krediitit veloitetaan mittauksen alussa.</li>
<li>Jos mittaus keskeytyy ennen raportin valmistumista, krediitit palautuvat automaattisesti, kun keskeytys tapahtuu sovelluksessa ilmoitetun ajan kuluessa mittauksen alusta. Myöhemmin AKVERIsta johtuvasta syystä keskeytyneen mittauksen krediitit palautetaan hyvityspyynnöstä.</li>
<li>Krediitit ovat tilikohtaisia eikä niitä vaihdeta rahaksi. Google Playssa peruttu tai hyvitetty osto vähentää vastaavat krediitit.</li>
</ul>
<h2>4. Raportin tarkistus</h2>
<p>Raportti rekisteröidään palveluun mittauksen päätyttyä. Tarkistussivulla näkyvät raportin tunnus, mittauksen tyyppi, auton merkki ja malli, valmistenumeron alku ja loppu, mittarilukema, mittauksen suorittaja, lukulaite ja keskeiset tulokset. Raportin voi mitätöidä, jos sen todetaan perustuvan virheelliseen mittaukseen tai jos sovellusta on käytetty näiden ehtojen vastaisesti.</p>
<h2>5. Tulosten luonne ja vastuunrajoitus</h2>
<p>Raportin tulokset luetaan auton akunhallinnasta, ja AKVERI laskee ja varmentaa ne; mittauksen suorittaja ei voi muuttaa tuloksia. Raportti kuvaa akun tilaa mittaushetkellä, ja sen tarkkuus on ilmoitettu raportissa. Raportti ei ole takuu akun tai ajoneuvon kunnosta eikä niiden kestosta. Palveluntarjoaja ei vastaa mittauksen suorittamisesta, auton käsittelystä mittauksen aikana eikä tuloksiin perustuvista päätöksistä. Vastuu rajoittuu kaikissa tapauksissa kyseisestä mittauksesta maksettuun hintaan, ellei pakottava lainsäädäntö muuta edellytä.</p>
<p><b>Lukulaite.</b> Mittaukseen tarvitaan auton diagnostiikkaliitäntään kytkettävä lukulaite, jonka käyttäjä hankkii itse. Lukulaitteen ja kaapeleiden hankinta on käyttäjän oma päätös ja kustannus. Palveluntarjoaja ei myy lukulaitteita eikä vastaa niiden hankinnasta tai korvaa hankintakuluja, vaikka lukulaite ei toimisi käyttäjän auton, puhelimen tai AKVERI-sovelluksen kanssa. Laitteen palautuksesta ja takuusta vastaa sen myyjä. Varmistetut lukulaitteet on lueteltu sovelluksen ohjeissa. Muut lukulaitteet ovat kokeellisia, ja niiden käyttö on käyttäjän vastuulla: palveluntarjoaja ei vastaa lukulaitteen sopivuudesta, kunnosta eikä lukulaitteen autolle tai muulle omaisuudelle aiheuttamista vahingoista. Halvat ja väärennetyt lukulaitteet voivat toimia virheellisesti tai häiritä auton tiedonsiirtoa. Sovellus tarkistaa jokaisessa mittauksessa ennen aloitusta ja koko mittauksen ajan, että tiedot tulevat autosta luotettavasti. Jos eivät tule, mittausta ei aloiteta, tai mittaus keskeytetään ennen kuin tulos vääristyy, eikä raporttia tehdä. Silloin krediittejä ei veloiteta, tai ne palautetaan.</p>
<p><b>Beta-vaiheen raportit.</b> Beta-vaiheessa tehdyt mittaukset ovat mittaajan omaan käyttöön. Niiden raporteissa ja tarkistussivulla on BETA-merkintä, eikä raporttia voi käyttää todistuksena auton akun kunnosta kaupassa tai muussa luovutuksessa. Beta-vaiheessa jokaisesta mittauksesta, myös keskeytyneestä, lähetetään mittaustiedosto ilman tunnistetietoja sovelluksen kehittämiseen tietosuojaselosteessa kuvatulla tavalla.</p>
<h2>6. Mittausaineisto ja auton omistajan lupa</h2>
<p>Sovellus tallentaa mittauksista anonyymia aineistoa ohjelmiston kehittämiseen <a href="TIETOSUOJA">tietosuojaselosteessa</a> kuvatulla tavalla. Mittaustiedostojen lähettäminen kehitykseen on vapaaehtoista ja perustuu erilliseen suostumukseen, jonka voi perua milloin tahansa. Jos mittaat muun kuin oman autosi, vastaat siitä, että sinulla on auton omistajan tai haltijan lupa mittaukseen ja tietojen tallentamiseen raporttiin. Ehdot hyväksytään sovelluksessa ennen käyttöä.</p>
<h2>7. Kielletty käyttö</h2>
<p>Sovellusta ei saa muokata, purkaa tai käyttää tavalla, jolla kierretään krediittien veloitus tai raportin tarkistus. Raportin tietojen muuttaminen on kielletty.</p>
<h2>8. Kuluttajan oikeudet</h2>
<p>Kuluttaja-asiakkaalla on kuluttajansuojalain mukaiset oikeudet. Digitaalisen sisällön toimitus alkaa heti oston jälkeen, kun asiakas on ostaessaan antanut siihen suostumuksensa.</p>
<h2>9. Ehtojen muuttaminen</h2>
<p>Ehtoja voidaan muuttaa. Voimassa oleva versio on aina tällä sivulla, ja sen päivämäärä näkyy otsikon alla.</p>
<h2>10. Sovellettava laki</h2>
<p>Ehtoihin sovelletaan Suomen lakia. Kuluttaja voi viedä riidan kuluttajariitalautakunnan käsiteltäväksi.</p>`
    },
    en: {
      otsikko: 'Terms of use – AKVERI', kuvaus: 'Terms of use for the AKVERI app and the akveri.fi service.', h1: 'Terms of use',
      huomio: 'This is a translation. If the language versions differ, the Finnish version applies.',
      teksti: `<h2>1. Service provider</h2>
<p>The service is provided by ${YT.nimi}<span data-yt-rivi="yTunnus"> (Business ID ${YT.yTunnus})</span><span data-yt-rivi="osoite">, ${YT.osoite}</span>. Contact: ${YT.posti}.</p>
<h2>2. The service</h2>
<p>AKVERI is an app that reads data on an electric car's traction battery from the car's battery management system and compiles it into a report. On akveri.fi, anyone can check that a report is genuine using its report ID. The service provider develops the service continuously and does not guarantee that it works without interruption or with every car model.</p>
<h2>3. Credits and payment</h2>
<ul>
<li>Tests are paid for with credits bought in the app through Google Play. Payments are processed by Google, and Google Play's terms also apply to purchases.</li>
<li>The price of a test in credits depends on the test type and is shown in the app before the test starts. The price covers the test and its report, and the credits are charged when the test starts.</li>
<li>If a test is interrupted before the report is ready, the credits are returned automatically when the interruption occurs within the time stated in the app from the start of the test. If a test is interrupted later for a reason attributable to AKVERI, the credits are returned on request.</li>
<li>Credits belong to the account and cannot be exchanged for money. A purchase cancelled or refunded on Google Play removes the corresponding credits.</li>
</ul>
<h2>4. Report verification</h2>
<p>A report is registered with the service when the test ends. The verification page shows the report ID, the test type, the car's make and model, the beginning and end of the VIN, the odometer reading, who carried out the test, the OBD reader and the main results. A report may be invalidated if it is found to be based on a faulty test or if the app has been used in breach of these terms.</p>
<h2>5. Nature of the results and limitation of liability</h2>
<p>The results in the report are read from the car's battery management system and calculated and verified by AKVERI; the person who carries out the test cannot change them. The report describes the condition of the battery at the time of the test, and its accuracy is stated in the report. The report is not a guarantee of the condition or durability of the battery or the vehicle. The service provider is not responsible for how the test is carried out, for the handling of the car during the test or for decisions based on the results. In all cases, liability is limited to the price paid for the test in question, unless mandatory law requires otherwise.</p>
<p><b>OBD reader.</b> A test requires an OBD reader connected to the car's diagnostic port, which the user obtains. Buying a reader and cables is the user's own decision and cost. The service provider does not sell readers, is not responsible for how the user obtains one and does not refund the cost, even if the reader does not work with the user's car or phone or with the AKVERI app. The seller of the device is responsible for returns and warranty. The verified readers are listed in the app's instructions. Other readers are experimental, and they are used at the user's own responsibility: the service provider is not responsible for the suitability or condition of the reader, or for any damage the reader causes to the car or other property. Low-cost and counterfeit readers may work incorrectly or interfere with the car's data traffic. In every test, the app checks before the start and throughout the test that data comes through from the car reliably. If it does not, the test is not started, or it is stopped before the result is distorted, and no report is made. In that case no credits are charged, or they are refunded.</p>
<p><b>Beta-stage reports.</b> Measurements made during the beta stage are for the tester's own use. Their reports and verification pages are marked BETA, and the report cannot be used as evidence of the battery's condition in a sale or any other handover. During the beta stage, a measurement file without identifying details is sent for developing the app from every measurement, also an interrupted one, as described in the privacy notice.</p>
<h2>6. Test data and the car owner's permission</h2>
<p>The app stores anonymous data from tests for developing the software as described in the <a href="TIETOSUOJA">privacy policy</a>. Sending measurement files for development is voluntary and based on separate consent, which can be withdrawn at any time. If you test a car other than your own, you are responsible for having the permission of the car's owner or keeper for the test and for storing the data in the report. The terms are accepted in the app before use.</p>
<h2>7. Prohibited use</h2>
<p>The app may not be modified, reverse engineered or used in a way that circumvents the charging of credits or the verification of reports. Altering the contents of a report is prohibited.</p>
<h2>8. Consumer rights</h2>
<p>Consumers have the rights provided by the Finnish Consumer Protection Act. Delivery of digital content begins immediately after purchase when the customer has given consent to this at the time of purchase.</p>
<h2>9. Changes to the terms</h2>
<p>These terms may be changed. The current version is always available on this page.</p>
<h2>10. Governing law</h2>
<p>These terms are governed by Finnish law. Consumers may refer a dispute to the Consumer Disputes Board in Finland.</p>`
    },
    sv: {
      otsikko: 'Användarvillkor – AKVERI', kuvaus: 'Användarvillkor för appen AKVERI och tjänsten akveri.fi.', h1: 'Användarvillkor',
      huomio: 'Detta är en översättning. Om språkversionerna skiljer sig åt gäller den finska versionen.',
      teksti: `<h2>1. Tjänsteleverantör</h2>
<p>Tjänsten tillhandahålls av ${YT.nimi}<span data-yt-rivi="yTunnus"> (FO-nummer ${YT.yTunnus})</span><span data-yt-rivi="osoite">, ${YT.osoite}</span>. Kontakt: ${YT.posti}.</p>
<h2>2. Tjänstens innehåll</h2>
<p>AKVERI är en app som läser uppgifter om elbilens drivbatteri från bilens batterihanteringssystem och sammanställer dem i en rapport. På akveri.fi kan vem som helst kontrollera att en rapport är äkta med rapportens kod. Tjänsteleverantören utvecklar tjänsten kontinuerligt och garanterar inte att den fungerar utan avbrott eller med alla bilmodeller.</p>
<h2>3. Krediter och betalning</h2>
<ul>
<li>Testerna betalas med krediter som köps i appen via Google Play. Betalningen hanteras av Google, och Google Plays villkor gäller också för köpet.</li>
<li>Priset för ett test i krediter beror på testtypen och visas i appen innan testet startas. Priset omfattar testet och dess rapport, och krediterna debiteras när testet startar.</li>
<li>Om ett test avbryts innan rapporten är klar återförs krediterna automatiskt, om avbrottet sker inom den tid från testets start som anges i appen. Om ett test avbryts senare av en orsak som beror på AKVERI återförs krediterna på begäran.</li>
<li>Krediterna hör till kontot och kan inte växlas till pengar. Ett köp som har annullerats eller återbetalats i Google Play drar av motsvarande krediter.</li>
</ul>
<h2>4. Kontroll av rapporter</h2>
<p>Rapporten registreras i tjänsten när testet har avslutats. På kontrollsidan visas rapportens kod, testtypen, bilens märke och modell, chassinumrets början och slut, mätarställningen, vem som utförde testet, OBD-läsaren och de viktigaste resultaten. En rapport kan ogiltigförklaras om den visar sig bygga på ett felaktigt test eller om appen har använts i strid med dessa villkor.</p>
<h2>5. Resultatens karaktär och ansvarsbegränsning</h2>
<p>Rapportens resultat läses från bilens batterihanteringssystem och beräknas och verifieras av AKVERI; den som utför testet kan inte ändra dem. Rapporten beskriver batteriets skick vid testtillfället, och dess noggrannhet anges i rapporten. Rapporten är ingen garanti för batteriets eller fordonets skick eller hållbarhet. Tjänsteleverantören ansvarar inte för hur testet utförs, för hanteringen av bilen under testet eller för beslut som grundar sig på resultaten. Ansvaret är i alla fall begränsat till det pris som betalats för testet i fråga, om inte tvingande lagstiftning kräver annat.</p>
<p><b>OBD-läsare.</b> Testet kräver en OBD-läsare som ansluts till bilens diagnosuttag och som användaren själv skaffar. Användaren beslutar själv om anskaffningen av läsare och kablar och står för kostnaden. Tjänsteleverantören säljer inte läsare, ansvarar inte för anskaffningen och ersätter inte kostnaden, även om läsaren inte fungerar med användarens bil eller telefon eller med appen AKVERI. Säljaren av enheten ansvarar för retur och garanti. De verifierade läsarna finns i appens anvisningar. Andra läsare är experimentella och används på användarens eget ansvar: tjänsteleverantören ansvarar inte för läsarens lämplighet eller skick eller för skador som läsaren orsakar bilen eller annan egendom. Billiga och förfalskade läsare kan fungera felaktigt eller störa bilens dataöverföring. Vid varje test kontrollerar appen före starten och under hela testet att uppgifterna kommer fram tillförlitligt från bilen. Om de inte gör det startas testet inte, eller så avbryts det innan resultatet förvrängs, och ingen rapport görs. Då debiteras inga krediter, eller så återbetalas de.</p>
<p><b>Rapporter under betafasen.</b> Mätningar som görs under betafasen är för mätarens eget bruk. Deras rapporter och kontrollsidor är märkta BETA, och rapporten kan inte användas som intyg på batteriets skick vid försäljning eller annan överlåtelse. Under betafasen skickas en mätfil utan identifierande uppgifter för utveckling av appen från varje mätning, även en avbruten, enligt integritetspolicyn.</p>
<h2>6. Mätdata och bilägarens tillstånd</h2>
<p>Appen sparar anonyma uppgifter från testerna för utveckling av programvaran på det sätt som beskrivs i <a href="TIETOSUOJA">dataskyddsbeskrivningen</a>. Att skicka mätfiler för utveckling är frivilligt och grundar sig på ett separat samtycke som kan återkallas när som helst. Om du testar någon annans bil än din egen ansvarar du för att du har tillstånd av bilens ägare eller innehavare till testet och till att uppgifterna sparas i rapporten. Villkoren godkänns i appen före användning.</p>
<h2>7. Förbjuden användning</h2>
<p>Appen får inte ändras, dekompileras eller användas på ett sätt som kringgår debiteringen av krediter eller kontrollen av rapporter. Det är förbjudet att ändra uppgifterna i en rapport.</p>
<h2>8. Konsumentens rättigheter</h2>
<p>Konsumenter har de rättigheter som följer av den finska konsumentskyddslagen. Leveransen av digitalt innehåll börjar direkt efter köpet, när kunden har gett sitt samtycke till det vid köpet.</p>
<h2>9. Ändringar av villkoren</h2>
<p>Villkoren kan ändras. Den gällande versionen finns alltid på den här sidan.</p>
<h2>10. Tillämplig lag</h2>
<p>På villkoren tillämpas finsk lag. Konsumenter kan föra en tvist till konsumenttvistenämnden i Finland.</p>`
    }
  },

  tietosuoja: {
    fi: {
      otsikko: 'Tietosuojaseloste – AKVERI', kuvaus: 'AKVERI-sovelluksen ja akveri.fi-palvelun tietosuojaseloste.', h1: 'Tietosuojaseloste',
      teksti: `<h2>Rekisterinpitäjä</h2>
<p>${YT.nimi}<span data-yt-rivi="yTunnus">, Y-tunnus ${YT.yTunnus}</span><span data-yt-rivi="osoite">, ${YT.osoite}</span>. Tietosuoja-asiat: ${YT.posti}.</p>
<h2>Mitä tietoja käsitellään</h2>
<ul>
<li><b>Sovelluksen tili:</b> satunnainen tilitunnus ja sen salaisen avaimen tiiviste. Tiliin ei liitetä nimeä, sähköpostia eikä puhelinnumeroa.</li>
<li><b>Ostot:</b> Google Playn tilausnumero, ostettu tuote ja ostoaika. Maksutiedot käsittelee Google, eikä niitä välitetä AKVERIlle.</li>
<li><b>Rekisteröidyt raportit:</b> raportin tunnus, mittauksen tyyppi ja aika, auton merkki ja malli, valmistenumeron kolme ensimmäistä ja kuusi viimeistä merkkiä, valmistenumeron tiiviste, mittarilukema, mittaustulokset, raakadatan tarkiste sekä mittauksen suorittajaksi ilmoitettu nimi tai yritys, joka näkyy myös tarkistussivulla. Rekisterikilpeä tai auton omistajaa ei tallenneta palveluun.</li>
<li><b>Yhteydenotot:</b> lomakkeella lähetetty nimi, sähköpostiosoite ja viesti. Viestistä lähtee ilmoitus palveluntarjoajan sähköpostiin.</li>
<li><b>Beta-testaajat:</b> ilmoittautumislomakkeella annettu nimi, sähköpostiosoite, Google-tilin sähköpostiosoite, auton ja lukulaitteen tiedot, puhelimen malli, maa ja lisätiedot sekä tieto siitä, milloin testaajalle on lähetetty ohjeet.</li>
<li><b>Tekniset lokit ja tietoturva:</b> IP-osoite käsitellään väliaikaisesti väärinkäytösten estämiseksi (pyyntöjen rajoitus). Jos pyynnöissä havaitaan väärinkäytökseen tai murtoyritykseen viittaavaa toimintaa, tapahtuma, IP-osoite ja mahdollinen sovelluksen tilitunnus tallennetaan tietoturvalokiin, ja osoite voidaan estää. Tietoturvaloki poistuu automaattisesti 90 päivän kuluttua.</li>
</ul>
<p>Sähköpostiosoitteesi tallennetaan vain, jos annat sen itse yhteydenottolomakkeella, beta-testaajaksi ilmoittautuessasi tai ongelmailmoituksessa. Sovelluksen käyttö ei vaadi sähköpostiosoitteen antamista AKVERIlle.</p>
<h2>Käsittelyn tarkoitus ja peruste</h2>
<p>Tietoja käsitellään palvelun toimittamiseksi (sopimus), krediittien kirjanpitoon (lakisääteinen velvoite ja sopimus), raporttien aitouden tarkistamiseksi (oikeutettu etu: raportin vastaanottajan mahdollisuus varmistaa raportin aitous), yhteydenottoihin ja ongelmailmoituksiin vastaamiseksi ja niiden perusteella ohjelmiston kehittämiseen (oikeutettu etu), palvelun tietoturvan varmistamiseksi ja väärinkäytösten estämiseksi (oikeutettu etu) sekä suostumuksella lähetettyjen mittaustiedostojen käyttämiseksi ohjelmiston kehittämiseen (suostumus). Selvästi koneellisten murtoyritysten lyhytaikaista automaattista estoa lukuun ottamatta tietojen perusteella ei tehdä automaattisia päätöksiä eikä profilointia.</p>
<h2>Säilytysaika</h2>
<p>Sovelluksen tili säilyy, kunnes poistat sen. Rekisteröity raportti säilytetään, jotta sen voi tarkistaa myös myöhemmin auton myynnin yhteydessä, kuitenkin enintään kymmenen vuotta. Krediittien kirjanpito säilytetään kirjanpitolain edellyttämän ajan. Yhteydenotot poistetaan puolen vuoden kuluttua asian käsittelystä, viimeistään kahden vuoden kuluttua.</p>
<h2>Ongelmailmoitukset</h2>
<p>Jos lähetät sovelluksesta ongelmailmoituksen, tallennamme kuvauksesi, sovelluksen version sekä auton merkin ja mallin. Sähköpostiosoite tallennetaan vain, jos annat sen, ja sitä käytetään vain ilmoitukseen vastaamiseen. Mittaustiedosto liitetään vain, jos valitset sen. Siinä on auton valmistenumero ja mittauksen tiedot. Samoin kuvakaappaus liitetään vain, jos valitset sen. Ilmoituksia ja liitteitä käytetään ongelman selvittämiseen ja ohjelmiston kehittämiseen. Ilmoitukset ja liitteet poistetaan 12 kuukauden kuluttua ja tilin poiston yhteydessä, ja voit pyytää niiden poistamista aiemmin.</p>
<h2 id="beta">Beta-testaajat</h2>
<p>Kun ilmoittaudut beta-testaajaksi, käytämme tietojasi testauksen järjestämiseen: lisäämme sinut testaajaksi, lähetämme liittymislinkin ja ohjeet sekä vastaamme kysymyksiisi. Käsittelyn peruste on sopimus testaamiseen osallistumisesta. Google-tilisi sähköpostiosoite lisätään Google Play Consolen testaajaluetteloon, koska beta-versiota ei voi muuten asentaa. Osoite välittyy silloin Googlelle, joka käsittelee sitä oman tietosuojakäytäntönsä mukaisesti, mahdollisesti myös EU:n ulkopuolella. Muita tietojasi emme lähetä Googlelle.</p>
<p>Poistamme osoitteesi testaajaluettelosta, kun lopetat testaamisen tai pyydät poistoa. Muut testaajan tiedot poistetaan puolen vuoden kuluttua siitä, kun lopetat testaamisen tai beta-testaus päättyy, ja viimeistään kahden vuoden kuluttua ilmoittautumisesta. Voit pyytää poistoa milloin tahansa.</p>
<h2>Anonyymi mittausaineisto</h2>
<p>Jokaisesta rekisteröidystä mittauksesta tallennetaan erikseen anonyymi aineisto ohjelmiston kehittämistä varten: auton merkki, malli ja vuosimalli, akkutyyppi, mittaustyyppi, mittauksen kuukausi, mittarilukema tuhannen kilometrin tarkkuudella, mittaustulokset sekä mittauksen aikasarja (aika mittauksen alusta, akun jännite, virta, varaus ja lämpötilat, kennoryhmien jännitteet ja mittauksen vaiheet). Aineistossa ei ole raportin tunnusta, tilitunnusta, valmistenumeroa, rekisterinumeroa, mittauksen suorittajaa eikä kellonaikaa, ja se tallennetaan satunnaisessa järjestyksessä erillään raporteista. Aineistoa ei voi yhdistää raporttiin, autoon tai henkilöön, joten se ei ole henkilötietoa eikä poistu tietojen poiston yhteydessä.</p>
<p>Lisäksi jokaisesta mittauksesta, myös keskeytetystä, sekä yhteydestä autoon, jossa mittausta ei aloitettu, tallennetaan anonyymisti, mihin tietoihin auto vastasi ja mihin ei, käytetty lukulaite, tiedonsiirron laatu ja kuinka moni viesti hylättiin virheellisenä. Valmistenumerosta tallennetaan vain 8 ensimmäistä merkkiä, jotka kertovat valmistajan ja mallin. Tietoa käytetään eri automallien yhteensopivuuden parantamiseen. Jos teet sovelluksessa auton kartoituksen, tallennetaan lisäksi ilman tunnisteita, miten auton ohjainlaitteet vastasivat lukukyselyihin, sekä antamasi auton merkki, malli, vuosimalli, akun koko, näytön varaustila ja lisätiedot.</p>
<h2 id="kehitys">Mittaustiedostot kehitykseen (suostumus)</h2>
<p>Jos annat sovelluksessa suostumuksen, rekisteröidyistä mittauksistasi lähetetään lisäksi mittaustiedosto ohjelmiston kehittämiseen. Tiedostossa on mittauksen koko data, myös auton akunhallinnan raa'at viestit, mutta siitä poistetaan valmistenumero, mittarilukema (pyöristetään tuhansiin kilometreihin), ohjainlaitteiden ja akun sarjanumerot, nimet, rekisterinumero, raportti ja kellonajat. Koska raakadatasta ei voida kaikissa automalleissa sulkea pois kaikkia mahdollisia tunnisteita, tiedostoja käsitellään henkilötietoina. Käsittelyn peruste on suostumuksesi. Suostumus on vapaaehtoinen eikä vaikuta sovelluksen käyttöön, ja voit perua sen milloin tahansa sovelluksen asetuksista. Peruminen poistaa jo lähetetyt tiedostot. Tiedostot poistetaan myös, kun poistat raportin tiedot tai tilisi, ja viimeistään 12 kuukauden kuluttua. Tiedostoja käytetään vain ohjelmiston kehittämiseen, eikä niitä luovuteta eteenpäin.</p>
<p><b>Beta-vaihe.</b> Beta-vaiheessa tehdyistä mittauksista lähetetään mittaustiedosto samassa muodossa ilman erillistä suostumusta, myös keskeytyneestä mittauksesta. Tiedoston lähettäminen on osa beta-testausta, johon osallistut käyttämällä sovellusta beta-vaiheessa, joten käsittelyn peruste on sopimus. Tiedostojen avulla korjataan vikoja ja varmistetaan automallien ja lukulaitteiden tuki. Beta-vaiheen tiedostot poistetaan, kun poistat raportin tiedot tai tilisi, ja viimeistään 12 kuukauden kuluttua. Jos et halua lähettää mittaustiedostoja, älä tee mittauksia beta-vaiheessa.</p>
<h2>Tietojen luovutus ja siirrot</h2>
<p>Tietoja ei myydä eikä luovuteta markkinointiin. Ostojen tarkistuksessa palvelu on yhteydessä Googlen rajapintaan. Beta-testaajan Google-tilin osoite välittyy Googlelle yllä kuvatulla tavalla. Palvelin sijaitsee EU:ssa. Palvelun tekniset toimittajat, kuten palvelimen ylläpitäjä, käsittelevät tietoja vain palveluntarjoajan lukuun.</p>
<h2>Evästeet ja seuranta</h2>
<p>Sivusto ei käytä seuranta- eikä mainosevästeitä eikä ulkopuolisia analytiikkapalveluita. Ylläpidon kirjautumisessa käytetään vain kirjautumisen edellyttämää välttämätöntä evästettä.</p>
<h2 id="poisto">Oikeutesi ja tietojen poisto</h2>
<p>Sinulla on oikeus saada pääsy tietoihisi, oikaista ne, pyytää niiden poistamista tai käsittelyn rajoittamista, saada ne siirrettäväksi sekä vastustaa käsittelyä. Sovelluksen Krediitit-näkymässä voit itse ladata tilisi tiedot, poistaa raportin tarkistuspalvelusta ja poistaa tilisi. Suostumuksen mittaustiedostojen lähettämiseen voit perua sovelluksen asetuksista. Pyynnön voit lähettää myös yhteystietosivun lomakkeella tai sähköpostilla. Kerro pyynnössä sovelluksen tilitunnus (sovelluksen Krediitit-sivulla) tai raportin tunnus. Tilin poiston jälkeen krediittien kirjanpito ja ostotiedot säilytetään kirjanpitolain edellyttämän ajan; niissä on vain satunnainen tilitunnus. Voit tehdä valituksen tietosuojavaltuutetulle (tietosuoja.fi).</p>`
    },
    en: {
      otsikko: 'Privacy policy – AKVERI', kuvaus: 'Privacy policy for the AKVERI app and the akveri.fi service.', h1: 'Privacy policy',
      huomio: 'This is a translation. If the language versions differ, the Finnish version applies.',
      teksti: `<h2>Controller</h2>
<p>${YT.nimi}<span data-yt-rivi="yTunnus">, Business ID ${YT.yTunnus}</span><span data-yt-rivi="osoite">, ${YT.osoite}</span>. Privacy matters: ${YT.posti}.</p>
<h2>What data is processed</h2>
<ul>
<li><b>App account:</b> a random account ID and a hash of its secret key. No name, email address or phone number is linked to the account.</li>
<li><b>Purchases:</b> the Google Play order number, the product purchased and the time of purchase. Payment details are processed by Google and are not passed on to AKVERI.</li>
<li><b>Registered reports:</b> the report ID, the test type and time, the car's make and model, the first three and last six characters of the VIN, a hash of the VIN, the odometer reading, the test results, a checksum of the raw data and the name or company given as having carried out the test, which is also shown on the verification page. The registration plate and the car's owner are not stored in the service.</li>
<li><b>Messages:</b> the name, email address and message sent with the contact form. A notification of the message is sent to the service provider's email.</li>
<li><b>Beta testers:</b> the name, email address, email address of the Google account, details of the car and the reader, phone model, country and additional information given on the sign-up form, and when instructions have been sent to the tester.</li>
<li><b>Technical logs and security:</b> IP addresses are processed temporarily to prevent misuse (rate limiting). If requests indicate misuse or an intrusion attempt, the event, the IP address and any app account ID are stored in a security log, and the address may be blocked. The security log is deleted automatically after 90 days.</li>
</ul>
<p>Your email address is stored only if you give it yourself on the contact form, when signing up as a beta tester or in a problem report. Using the app does not require giving your email address to AKVERI.</p>
<h2>Purpose and legal basis</h2>
<p>Data is processed to provide the service (contract), to keep records of credits (legal obligation and contract), to verify that reports are genuine (legitimate interest: the recipient of a report can confirm that it is genuine), to reply to messages and problem reports and to develop the software based on them (legitimate interest), to keep the service secure and prevent misuse (legitimate interest) and to use measurement files sent with consent for developing the software (consent). Apart from short automatic blocking of clearly automated intrusion attempts, no automated decisions or profiling are based on the data.</p>
<h2>Retention</h2>
<p>The app account is kept until you delete it. A registered report is kept so that it can also be verified later when the car is sold, but for no longer than ten years. Records of credits are kept for the period required by the Finnish Accounting Act. Messages are deleted six months after the matter has been dealt with, and at the latest after two years.</p>
<h2>Problem reports</h2>
<p>If you send a problem report from the app, we store your description, the app version and the car's make and model. The email address is stored only if you provide it, and it is used only to reply to the report. The measurement file is attached only if you choose so. It contains the car's VIN and the measurement data. Likewise, a screenshot is attached only if you choose so. Reports and attachments are used to investigate the problem and to develop the software. Reports and attachments are deleted after 12 months and when the account is deleted, and you can ask for earlier deletion.</p>
<h2 id="beta">Beta testers</h2>
<p>When you sign up as a beta tester, we use your details to organise the testing: we add you as a tester, send you the opt-in link and instructions, and reply to your questions. The legal basis is the contract on taking part in the testing. The email address of your Google account is added to the tester list in Google Play Console, because the beta version cannot be installed otherwise. The address is then passed on to Google, which processes it under its own privacy policy, possibly also outside the EU. We do not send any of your other details to Google.</p>
<p>We remove your address from the tester list when you stop testing or ask us to remove it. Your other tester details are deleted six months after you stop testing or the beta test ends, and at the latest two years after you signed up. You can ask for deletion at any time.</p>
<h2>Anonymous test data</h2>
<p>For each registered test, anonymous data is stored separately for developing the software: the car's make, model and model year, battery type, test type, the month of the test, the odometer reading rounded to the nearest thousand kilometres, the test results and the time series of the test (time from the start of the test, battery voltage, current, state of charge and temperatures, cell group voltages and the phases of the test). The data contains no report ID, account ID, VIN, registration plate, name of the person who carried out the test or clock time, and it is stored in random order separately from the reports. It cannot be linked to a report, a car or a person, so it is not personal data and is not removed when data is deleted.</p>
<p>In addition, for every measurement, including interrupted ones, and for every connection to a car in which no measurement was started, we store anonymously which data the car responded to and which it did not, the reader used, the quality of the data transfer and how many messages were rejected as faulty. Only the first 8 characters of the VIN are stored, which identify the manufacturer and model. The data is used to improve compatibility with different car models. If you map a car in the app, we also store, without identifiers, how the car's control units responded to read requests, together with the make, model, model year, battery size, displayed state of charge and additional information you give.</p>
<h2 id="kehitys">Measurement files for development (consent)</h2>
<p>If you give your consent in the app, the measurement file of your registered tests is also sent for developing the software. The file contains all the measurement data, including the raw messages from the car's battery management system, but the VIN, the odometer reading (rounded to thousands of kilometres), control unit and battery serial numbers, names, the registration plate, the report and clock times are removed. Because it cannot be ruled out for every car model that the raw data contains some other identifier, the files are treated as personal data. The legal basis is your consent. Consent is voluntary and does not affect the use of the app, and you can withdraw it at any time in the app's settings. Withdrawing consent deletes the files already sent. The files are also deleted when you delete the report data or your account, and at the latest after 12 months. The files are used only for developing the software and are not disclosed to anyone.</p>
<p><b>Beta stage.</b> For measurements made during the beta stage, the measurement file is sent in the same form without separate consent, also when the measurement was interrupted. Sending the file is part of the beta testing you take part in by using the app during the beta stage, so the legal basis is contract. The files are used to fix faults and to verify support for car models and OBD readers. Beta-stage files are deleted when you delete the report data or your account, and at the latest after 12 months. If you do not want to send measurement files, do not make measurements during the beta stage.</p>
<h2>Disclosure and transfers</h2>
<p>Data is not sold or disclosed for marketing. To verify purchases, the service connects to Google's interface. The Google account address of a beta tester is passed on to Google as described above. The server is located in the EU. Technical suppliers, such as the hosting provider, process data only on behalf of the service provider.</p>
<h2>Cookies and tracking</h2>
<p>The website does not use tracking or advertising cookies or third-party analytics. Only a strictly necessary cookie is used when the administrator signs in.</p>
<h2 id="poisto">Your rights and deletion of data</h2>
<p>You have the right to access your data, have it corrected, request its deletion or restriction of processing, receive it for transfer to another service, and object to processing. In the app's Credits view you can download your account data, remove a report from the verification service and delete your account yourself. You can withdraw your consent to sending measurement files in the app's settings. You can also send a request using the contact form or by email. Please include the app account ID (shown on the Credits page in the app) or the report ID. After an account is deleted, credit records and purchase details are kept for the period required by the Accounting Act; they contain only the random account ID. You may lodge a complaint with the Finnish Data Protection Ombudsman (tietosuoja.fi).</p>`
    },
    sv: {
      otsikko: 'Dataskyddsbeskrivning – AKVERI', kuvaus: 'Dataskyddsbeskrivning för appen AKVERI och tjänsten akveri.fi.', h1: 'Dataskyddsbeskrivning',
      huomio: 'Detta är en översättning. Om språkversionerna skiljer sig åt gäller den finska versionen.',
      teksti: `<h2>Personuppgiftsansvarig</h2>
<p>${YT.nimi}<span data-yt-rivi="yTunnus">, FO-nummer ${YT.yTunnus}</span><span data-yt-rivi="osoite">, ${YT.osoite}</span>. Dataskyddsfrågor: ${YT.posti}.</p>
<h2>Vilka uppgifter behandlas</h2>
<ul>
<li><b>Konto i appen:</b> ett slumpmässigt konto-id och en hash av dess hemliga nyckel. Inget namn, ingen e-postadress och inget telefonnummer kopplas till kontot.</li>
<li><b>Köp:</b> Google Plays ordernummer, den köpta produkten och tidpunkten för köpet. Betalningsuppgifterna hanteras av Google och lämnas inte ut till AKVERI.</li>
<li><b>Registrerade rapporter:</b> rapportens kod, testtyp och tidpunkt, bilens märke och modell, chassinumrets tre första och sex sista tecken, en hash av chassinumret, mätarställningen, testresultaten, en kontrollsumma för rådata samt det namn eller företag som angetts som utförare av testet, vilket också visas på kontrollsidan. Registreringsskylten och bilens ägare sparas inte i tjänsten.</li>
<li><b>Kontakter:</b> namn, e-postadress och meddelande som skickats via kontaktformuläret. En avisering om meddelandet skickas till tjänsteleverantörens e-post.</li>
<li><b>Betatestare:</b> namn, e-postadress, Google-kontots e-postadress, uppgifter om bilen och läsaren, telefonens modell, land och övrig information som angetts i anmälningsformuläret samt när anvisningar har skickats till testaren.</li>
<li><b>Tekniska loggar och säkerhet:</b> IP-adresser behandlas tillfälligt för att förhindra missbruk (begränsning av förfrågningar). Om förfrågningarna tyder på missbruk eller intrångsförsök sparas händelsen, IP-adressen och ett eventuellt konto-ID för appen i en säkerhetslogg, och adressen kan blockeras. Säkerhetsloggen raderas automatiskt efter 90 dagar.</li>
</ul>
<p>Din e-postadress sparas endast om du själv anger den i kontaktformuläret, när du anmäler dig som betatestare eller i en problemrapport. Du behöver inte ge AKVERI din e-postadress för att använda appen.</p>
<h2>Ändamål och rättslig grund</h2>
<p>Uppgifterna behandlas för att tillhandahålla tjänsten (avtal), för bokföringen av krediter (rättslig förpliktelse och avtal), för att kontrollera att rapporter är äkta (berättigat intresse: mottagaren av en rapport kan försäkra sig om att den är äkta), för att svara på kontakter och felanmälningar och utveckla programvaran utifrån dem (berättigat intresse), för att skydda tjänstens säkerhet och förhindra missbruk (berättigat intresse) och för att använda mätfiler som skickats med samtycke för utveckling av programvaran (samtycke). Med undantag för kortvarig automatisk blockering av uppenbart automatiserade intrångsförsök används uppgifterna inte för automatiserade beslut eller profilering.</p>
<h2>Lagringstid</h2>
<p>Appkontot sparas tills du raderar det. En registrerad rapport sparas så att den kan kontrolleras även senare när bilen säljs, dock högst tio år. Bokföringen av krediter sparas den tid som bokföringslagen kräver. Kontakter raderas ett halvår efter att ärendet har behandlats, senast efter två år.</p>
<h2>Problemrapporter</h2>
<p>Om du skickar en problemrapport från appen sparas din beskrivning, appversionen samt bilens märke och modell. E-postadressen sparas endast om du anger den, och den används bara för att svara på rapporten. Mätfilen bifogas endast om du väljer det. Den innehåller bilens chassinummer och mätuppgifterna. På samma sätt bifogas en skärmbild endast om du väljer det. Rapporter och bilagor används för att utreda problemet och för att utveckla programvaran. Rapporter och bilagor raderas efter 12 månader och när kontot raderas, och du kan begära att de raderas tidigare.</p>
<h2 id="beta">Betatestare</h2>
<p>När du anmäler dig som betatestare använder vi dina uppgifter för att ordna testningen: vi lägger till dig som testare, skickar anslutningslänken och anvisningarna och svarar på dina frågor. Den rättsliga grunden är avtalet om deltagande i testningen. Google-kontots e-postadress läggs till i testarlistan i Google Play Console, eftersom betaversionen inte kan installeras på annat sätt. Adressen lämnas då ut till Google, som behandlar den enligt sin egen integritetspolicy, eventuellt även utanför EU. Vi skickar inga andra uppgifter om dig till Google.</p>
<p>Vi tar bort din adress från testarlistan när du slutar testa eller ber oss ta bort den. Övriga testaruppgifter raderas ett halvår efter att du slutat testa eller betatestet avslutats, och senast två år efter anmälan. Du kan begära radering när som helst.</p>
<h2>Anonyma mätdata</h2>
<p>För varje registrerat test sparas separat anonyma uppgifter för utveckling av programvaran: bilens märke, modell och årsmodell, batterityp, testtyp, testmånad, mätarställning avrundad till närmaste tusen kilometer, testresultaten och testets tidsserie (tid från testets början, batteriets spänning, ström, laddningsnivå och temperaturer, cellgruppernas spänningar och testets faser). Uppgifterna innehåller ingen rapportkod, inget konto-id, inget chassinummer, ingen registreringsskylt, inte namnet på den som utfört testet och inget klockslag, och de sparas i slumpmässig ordning skilt från rapporterna. De kan inte kopplas till en rapport, en bil eller en person och är därför inte personuppgifter och raderas inte när uppgifter raderas.</p>
<p>Dessutom sparas anonymt för varje mätning, även avbrutna, och för varje anslutning till bilen där ingen mätning startades, vilka uppgifter bilen svarade på och vilka inte, den läsare som användes, dataöverföringens kvalitet och hur många meddelanden som avvisades som felaktiga. Av chassinumret sparas endast de 8 första tecknen, som anger tillverkare och modell. Uppgifterna används för att förbättra kompatibiliteten med olika bilmodeller. Om du kartlägger en bil i appen sparas dessutom utan identifierande uppgifter hur bilens styrenheter svarade på läsförfrågningar, samt bilens märke, modell, årsmodell, batteristorlek, laddningsnivå på displayen och ytterligare information som du anger.</p>
<h2 id="kehitys">Mätfiler för utveckling (samtycke)</h2>
<p>Om du ger ditt samtycke i appen skickas dessutom mätfilen från dina registrerade test för utveckling av programvaran. Filen innehåller alla mätuppgifter, även de råa meddelandena från bilens batterihanteringssystem, men chassinummer, mätarställning (avrundas till tusentals kilometer), styrenheternas och batteriets serienummer, namn, registreringsskylt, rapport och klockslag tas bort. Eftersom det inte för alla bilmodeller kan uteslutas att rådata innehåller någon annan identifierare behandlas filerna som personuppgifter. Den rättsliga grunden är ditt samtycke. Samtycket är frivilligt och påverkar inte användningen av appen, och du kan när som helst återkalla det i appens inställningar. Återkallelse raderar redan skickade filer. Filerna raderas också när du raderar rapportens uppgifter eller ditt konto, och senast efter 12 månader. Filerna används endast för utveckling av programvaran och lämnas inte ut till någon.</p>
<p><b>Betafasen.</b> För mätningar som görs under betafasen skickas mätfilen i samma form utan separat samtycke, även när mätningen avbröts. Att filen skickas är en del av den betatestning du deltar i genom att använda appen under betafasen, och den rättsliga grunden är därför avtal. Filerna används för att rätta fel och verifiera stödet för bilmodeller och OBD-läsare. Filer från betafasen raderas när du raderar rapportens uppgifter eller ditt konto, och senast efter 12 månader. Om du inte vill skicka mätfiler ska du inte göra mätningar under betafasen.</p>
<h2>Utlämnande och överföringar</h2>
<p>Uppgifterna säljs inte och lämnas inte ut för marknadsföring. Vid kontrollen av köp kommunicerar tjänsten med Googles gränssnitt. En betatestares Google-kontoadress lämnas ut till Google enligt beskrivningen ovan. Servern finns inom EU. Tjänstens tekniska leverantörer, såsom serverleverantören, behandlar uppgifterna endast för tjänsteleverantörens räkning.</p>
<h2>Kakor och spårning</h2>
<p>Webbplatsen använder inte spårnings- eller reklamkakor och inga utomstående analystjänster. Endast en nödvändig kaka används när administratören loggar in.</p>
<h2 id="poisto">Dina rättigheter och radering av uppgifter</h2>
<p>Du har rätt att få tillgång till dina uppgifter, få dem rättade, begära att de raderas eller att behandlingen begränsas, få dem överförda samt att invända mot behandlingen. I appens vy Krediter kan du själv ladda ner kontots uppgifter, ta bort en rapport från kontrolltjänsten och radera ditt konto. Samtycket till att skicka mätfiler kan du återkalla i appens inställningar. Du kan också skicka en begäran via kontaktformuläret eller per e-post. Ange appens konto-id (på sidan Krediter i appen) eller rapportens kod. När ett konto har raderats sparas bokföringen av krediter och köpuppgifterna den tid som bokföringslagen kräver; de innehåller endast det slumpmässiga konto-id:t. Du kan lämna in ett klagomål till dataombudsmannen (tietosuoja.fi).</p>`
    }
  }
};


// Krediitit hyllyllä: sivujen versiot (<sivu>.hylly.html), joissa ei puhuta krediiteistä, ostoista eikä hinnoista.
// Muunnos tehdään tarkoilla korvauksilla: jos lähdeteksti muuttuu eikä kohta enää löydy, generointi pysähtyy.
const HYLLY = {
  ehdot: {
    fi: [['3. Krediitit ja maksaminen', null], [' Vastuu rajoittuu kaikissa tapauksissa kyseisestä mittauksesta maksettuun hintaan, ellei pakottava lainsäädäntö muuta edellytä.',
        ' Palveluntarjoaja ei vastaa välillisistä vahingoista, kuten ajoneuvokaupasta tai kaupan purkamisesta aiheutuvista menetyksistä. Muista vahingoista palveluntarjoaja vastaa vain, jos ne on aiheutettu tahallisesti tai törkeällä huolimattomuudella, ellei pakottava lainsäädäntö muuta edellytä.'],
      ['kierretään krediittien veloitus tai raportin tarkistus', 'kierretään raportin tarkistus'],
      [' Digitaalisen sisällön toimitus alkaa heti oston jälkeen, kun asiakas on ostaessaan antanut siihen suostumuksensa.', ''],
      [' Silloin krediittejä ei veloiteta, tai ne palautetaan.', '']],
    en: [['3. Credits and payment', null], [' In all cases, liability is limited to the price paid for the test in question, unless mandatory law requires otherwise.',
        ' The service provider is not liable for indirect damage, such as losses arising from a vehicle sale or the cancellation of a sale. The service provider is liable for other damage only if it was caused intentionally or through gross negligence, unless mandatory law requires otherwise.'],
      ['circumvents the charging of credits or the verification of reports', 'circumvents the verification of reports'],
      [' Delivery of digital content begins immediately after purchase when the customer has given consent to this at the time of purchase.', ''],
      [' In that case no credits are charged, or they are refunded.', '']],
    sv: [['3. Krediter och betalning', null], [' Ansvaret är i alla fall begränsat till det pris som betalats för testet i fråga, om inte tvingande lagstiftning kräver annat.',
        ' Tjänsteleverantören ansvarar inte för indirekta skador, såsom förluster till följd av ett fordonsköp eller hävning av köpet. För andra skador ansvarar tjänsteleverantören endast om de har orsakats uppsåtligen eller av grov oaktsamhet, om inte tvingande lagstiftning kräver annat.'],
      ['kringgår debiteringen av krediter eller kontrollen av rapporter', 'kringgår kontrollen av rapporter'],
      [' Leveransen av digitalt innehåll börjar direkt efter köpet, när kunden har gett sitt samtycke till det vid köpet.', ''],
      [' Då debiteras inga krediter, eller så återbetalas de.', '']]
  },
  tietosuoja: {
    fi: [[/<li><b>Ostot:<\/b>[^\n]*<\/li>\n/, ''], [', krediittien kirjanpitoon (lakisääteinen velvoite ja sopimus)', ''],
      [' Krediittien kirjanpito säilytetään kirjanpitolain edellyttämän ajan.', ''], [' Ostojen tarkistuksessa palvelu on yhteydessä Googlen rajapintaan.', ''],
      ['Sovelluksen Krediitit-näkymässä', 'Sovelluksen Tili-näkymässä'], ['(sovelluksen Krediitit-sivulla)', '(sovelluksen Tili-sivulla)'],
      [' Tilin poiston jälkeen krediittien kirjanpito ja ostotiedot säilytetään kirjanpitolain edellyttämän ajan; niissä on vain satunnainen tilitunnus.', '']],
    en: [[/<li><b>Purchases:<\/b>[^\n]*<\/li>\n/, ''], [', to keep records of credits (legal obligation and contract)', ''],
      [' Records of credits are kept for the period required by the Finnish Accounting Act.', ''], [' To verify purchases, the service connects to Google\'s interface.', ''],
      ["In the app's Credits view", "In the app's Account view"], ['(shown on the Credits page in the app)', '(shown on the Account page in the app)'],
      [' After an account is deleted, credit records and purchase details are kept for the period required by the Accounting Act; they contain only the random account ID.', '']],
    sv: [[/<li><b>Köp:<\/b>[^\n]*<\/li>\n/, ''], [', för bokföringen av krediter (rättslig förpliktelse och avtal)', ''],
      [' Bokföringen av krediter sparas den tid som bokföringslagen kräver.', ''], [' Vid kontrollen av köp kommunicerar tjänsten med Googles gränssnitt.', ''],
      ['I appens vy Krediter', 'I appens vy Konto'], ['(på sidan Krediter i appen)', '(på sidan Konto i appen)'],
      [' När ett konto har raderats sparas bokföringen av krediter och köpuppgifterna den tid som bokföringslagen kräver; de innehåller endast det slumpmässiga konto-id:t.', '']]
  }
};
function hyllyksi(nimi, kieli, teksti) {
  let x = teksti;
  for (const [mista, mihin] of (HYLLY[nimi] || {})[kieli] || []) {
    if (mihin === null) {
      // Koko numeroitu osio pois, ja seuraavien osioiden numerot pienenevät yhdellä.
      const re = new RegExp(`<h2>${mista.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}</h2>\\n[\\s\\S]*?(?=<h2>)`);
      if (!re.test(x)) throw new Error(`Hyllyversio: osiota "${mista}" ei löydy (${nimi}, ${kieli})`);
      const n = Number(mista.split('.')[0]);
      x = x.replace(re, '').replace(/<h2>(\d+)\./g, (m, k) => (Number(k) > n ? `<h2>${Number(k) - 1}.` : m));
      continue;
    }
    const ennen = x;
    x = typeof mista === 'string' ? x.split(mista).join(mihin) : x.replace(mista, mihin);
    if (x === ennen) throw new Error(`Hyllyversio: kohtaa "${String(mista).slice(0, 50)}" ei löydy (${nimi}, ${kieli})`);
  }
  return x;
}

// Oletustekstien voimaantulopäivä. Päivitä, kun käyttöehtojen tai tietosuojaselosteen sisältö muuttuu.
// Hallinnassa muokatulle tekstille näytetään sen tallennuspäivä (sivusto.js).
const VOIMASSA = { fi: 'Voimassa 29.12.2026 alkaen.', en: 'Effective from 29 December 2026.', sv: 'Gäller från och med den 29 december 2026.' };
const SIVUT = ['tarkista', 'yhteystiedot', 'menetelma', 'ehdot', 'tietosuoja'];
const TIEDOSTO = (sivu, kieli) => kieli === 'fi' ? `${sivu}.html` : `${sivu}-${kieli}.html`;

function sivu(nimi, kieli, hylly = false) {
  const k = KIELET[kieli], t = TEKSTIT[nimi][kieli];
  const kotipolku = k.polku === '/' ? '/' : k.polku;
  const ankkuri = (a) => (k.polku === '/' ? '/' : k.polku) + '#' + a;
  const kielet = JARJESTYS.map(x => x === kieli
    ? `<a href="${SIVUPOLUT[nimi][x]}" lang="${x}" aria-current="page">${x.toUpperCase()}</a>`
    : `<a href="${SIVUPOLUT[nimi][x]}" lang="${x}" hreflang="${x}">${x.toUpperCase()}</a>`).join('');
  let sisalto;
  if (t.sisalto) {
    sisalto = t.sisalto.replace(/TIETOSUOJA/g, SIVUPOLUT.tietosuoja[kieli])
      // Viimeinen aihe (Beta-testaus) on piilossa, kunnes beta-testaajahaku on hallinnassa päällä (sivusto.js)
      .replace('AIHEET', (t.aiheet || []).map((a, i) => (hylly && i === 2 ? '' : `<option value="${e(TEKSTIT.yhteystiedot.fi.aiheet[i])}"${i === 5 ? ' data-beta hidden disabled' : ''}>${e(a)}</option>`)).join(''));
  } else {
    // Käyttöehdot ja tietosuojaseloste: kunkin kielen teksti voidaan korvata hallinnassa muokatulla (data-asiakirja).
    sisalto = `<section class="leveys"><article class="proosa" data-asiakirja="${nimi}">
<h1>${e(t.h1)}</h1><p class="paivays" id="asiakirja-versio"${t.huomio ? ` data-huomio="${e(t.huomio)}"` : ''}>${e([VOIMASSA[kieli], t.huomio].filter(Boolean).join(' '))}</p>
<div class="asiakirja-teksti">
${(hylly ? hyllyksi(nimi, kieli, t.teksti) : t.teksti).replace('TIETOSUOJA', SIVUPOLUT.tietosuoja[kieli])}
</div></article></section>`;
  }
  return `<!doctype html>
<html lang="${kieli}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${e(t.otsikko)}</title>
<meta name="description" content="${e(t.kuvaus)}">
${JARJESTYS.map(x => `<link rel="alternate" hreflang="${x}" href="https://akveri.fi${SIVUPOLUT[nimi][x]}">`).join('\n')}
<link rel="icon" href="/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="/sivusto.css">
<script src="/sivusto.js" defer></script>${nimi === 'tarkista' ? '<script src="/tarkista.js" defer></script>' : ''}
</head>
<body data-sivu="${nimi}">
<div class="yla-tausta"><header class="leveys yla">
  <a class="logo" href="${kotipolku}" aria-label="${e(k.logo)}">${LOGO}<span>AKVERI</span></a>
  ${valikkonappi(k, kielet)}
  <nav class="valikko" id="paavalikko" aria-label="${e(k.paavalikko)}"><a href="${ankkuri('miten')}">${e(k.valikko[0])}</a>${hylly ? '' : `<a href="${ankkuri('hinta')}">${e(k.valikko[1])}</a>`}<a href="${SIVUPOLUT.tarkista[kieli]}">${e(k.valikko[2])}</a><a href="${SIVUPOLUT.yhteystiedot[kieli]}">${e(k.valikko[3])}</a><span class="kielet" role="group" aria-label="${e(k.kieliValikko)}">${kielet}</span><a class="nappi pieni" href="${ankkuri('lataa')}">${e(k.valikko[4])}</a></nav>
</header></div>
<main>

${sisalto}

</main>
<footer class="ala">
  <div class="leveys">
    <div><b data-yt="nimi">[yrityksen nimi]</b><span data-yt-rivi="yTunnus"> · ${e(k.ytunnus)} <span data-yt="yTunnus"></span></span><br><span data-yt="osoite"></span></div>
    <nav aria-label="${e(k.alatunniste)}"><a href="${SIVUPOLUT.ehdot[kieli]}">${e(k.ala[0])}</a><a href="${SIVUPOLUT.tietosuoja[kieli]}">${e(k.ala[1])}</a><a href="${SIVUPOLUT.yhteystiedot[kieli]}">${e(k.ala[2])}</a><a href="${SIVUPOLUT.tarkista[kieli]}">${e(k.valikko[2])}</a><a href="${SIVUPOLUT.menetelma[kieli]}">${e(k.menetelma)}</a></nav>
  </div>
</footer>
</body>
</html>
`;
}

function kaikki() {
  const t = [];
  for (const s of SIVUT) for (const k of JARJESTYS) t.push({ sivu: s, kieli: k, polku: SIVUPOLUT[s][k], tiedosto: TIEDOSTO(s, k), sisalto: sivu(s, k) });
  return t;
}
// Kaikki kirjoitettavat tiedostot: tavalliset ja hyllyversiot (krediitit hyllyllä)
function tiedostot() {
  return kaikki().flatMap(s => [s, { ...s, tiedosto: s.tiedosto.replace(/\.html$/, '.hylly.html'), sisalto: sivu(s.sivu, s.kieli, true), hylly: true }]);
}

// Reitit server.js:lle: osoite → tiedosto
function reitit() { return Object.fromEntries(kaikki().map(s => [s.polku, s.tiedosto])); }

// Hallinnan asiakirjaeditoriin esitäytettävä teksti: suomenkielinen oletusteksti editorin muotoilulla
// ("## otsikko", kappaleet, "- " luettelo, **lihavointi**, {{yhteystieto}} ja [[yhteystieto|teksti]], joka näkyy vain,
// jos yhteystieto on asetettu). Sama teksti piirretään sivulle täsmälleen kuten oletusteksti.
function muokattavaTeksti(nimi, hylly = false, kieli = 'fi') {
  const t = TEKSTIT[nimi][kieli];
  let x = hylly ? hyllyksi(nimi, kieli, t.teksti) : t.teksti;
  x = x.replace(/<span data-yt-rivi="(\w+)">([\s\S]*?)<\/span>(?=<span data-yt-rivi|[.,;:\s])/g, (m, k, sis) => `[[${k}|${sis}]]`);
  x = x.replace(/<span data-yt="(\w+)"[^>]*>[^<]*<\/span>/g, (m, k) => `{{${k}}}`);
  x = x.replace(/<a [^>]*>([^<]*)<\/a>/g, '$1').replace(/<b>([\s\S]*?)<\/b>/g, '**$1**');
  const lohkot = [];
  // Otsikon tunniste (sovelluksen linkit osioihin, esim. #kehitys) säilyy muodossa "## Otsikko {#tunniste}".
  const loydetyt = [];
  for (const m of x.matchAll(/<h2(?: id="([\w-]+)")?>([\s\S]*?)<\/h2>|<p>([\s\S]*?)<\/p>|<ul>([\s\S]*?)<\/ul>/g)) {
    loydetyt.push(m[0]);
    if (m[2] !== undefined) lohkot.push('## ' + m[2].trim() + (m[1] ? ` {#${m[1]}}` : ''));
    else if (m[3] !== undefined) lohkot.push(m[3].replace(/\s*\n\s*/g, ' ').trim());
    else lohkot.push([...m[4].matchAll(/<li>([\s\S]*?)<\/li>/g)].map(l => '- ' + l[1].replace(/\s*\n\s*/g, ' ').trim()).join('\n'));
  }
  // Kaikki teksti on muunnettu: jäljelle ei saa jäädä mitään (muuten osa tekstistä katoaisi editorista)
  let jaljella = x; for (const l of loydetyt) jaljella = jaljella.replace(l, '');
  if (jaljella.trim()) throw new Error(`Asiakirjan ${nimi} (${kieli}) oletustekstiä ei voitu muuntaa: ${jaljella.trim().slice(0, 80)}`);
  const teksti = lohkot.join('\n\n').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'");
  if (/<[a-z\/]/i.test(teksti)) throw new Error(`Asiakirjan ${nimi} oletustekstissä on muuntamatonta merkintää`);
  return teksti;
}

module.exports = { kaikki, tiedostot, reitit, TEKSTIT, muokattavaTeksti };

if (require.main === module) {
  for (const s of tiedostot()) fs.writeFileSync(path.join(__dirname, 'sivusto', s.tiedosto), s.sisalto);
  console.log('Alasivut kirjoitettu: ' + tiedostot().map(s => s.tiedosto).join(', '));
}
