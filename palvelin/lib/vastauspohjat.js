// vastauspohjat.js — valmiit vastaukset asiakkaiden viesteihin ja ongelmailmoituksiin (hallinta → Asiakkaat).
// Pohja lisätään vastauskenttään asiakkaan kielellä, ja sitä voi muokata ennen lähettämistä.
'use strict';

const TERVEHDYS = { fi: 'Hei {nimi},', en: 'Hi {nimi},', sv: 'Hej {nimi},' };
const TERVEHDYS_ILMAN = { fi: 'Hei,', en: 'Hello,', sv: 'Hej,' };
const LOPETUS = { fi: 'Terveisin\nAKVERI', en: 'Best regards,\nAKVERI', sv: 'Vänliga hälsningar\nAKVERI' };

const POHJAT = [
  { id: 'selvitys', nimi: 'Selvitämme asiaa', teksti: {
    fi: 'Kiitos viestistäsi. Selvitämme asiaa ja palaamme siihen mahdollisimman pian.',
    en: 'Thank you for your message. We are looking into the matter and will get back to you as soon as possible.',
    sv: 'Tack för ditt meddelande. Vi utreder saken och återkommer så snart som möjligt.' } },
  { id: 'lisatiedot', nimi: 'Pyydä lisätietoja', teksti: {
    fi: 'Kiitos viestistäsi. Tarvitsemme asian selvittämiseen vielä seuraavat tiedot:\n\n- auton merkki, malli ja vuosimalli\n- lukulaitteen merkki ja malli\n- puhelimen malli ja Android-versio\n- mitä teit ja mitä sovellus näytti\n\nNopeimmin saamme tiedot, kun lähetät ne sovelluksesta kohdasta Ilmoita ongelmasta ja liität mittaustiedoston mukaan.',
    en: 'Thank you for your message. To look into this, we need the following details:\n\n- the car\'s make, model and year\n- the make and model of the reader\n- your phone model and Android version\n- what you did and what the app showed\n\nThe quickest way is to send them from the app: choose Report a problem and attach the measurement file.',
    sv: 'Tack för ditt meddelande. För att utreda saken behöver vi följande uppgifter:\n\n- bilens märke, modell och årsmodell\n- läsarens märke och modell\n- telefonens modell och Android-version\n- vad du gjorde och vad appen visade\n\nSnabbast går det om du skickar uppgifterna från appen: välj Rapportera ett problem och bifoga mätfilen.' } },
  { id: 'korjattu', nimi: 'Korjattu uudessa versiossa', teksti: {
    fi: 'Kiitos ilmoituksestasi. Vika on korjattu AKVERIn uusimmassa versiossa. Päivitä sovellus Google Playsta ja yritä uudelleen. Kerro meille, jos ongelma toistuu.',
    en: 'Thank you for reporting this. The problem has been fixed in the latest version of AKVERI. Please update the app from Google Play and try again. Let us know if it happens again.',
    sv: 'Tack för din rapport. Felet har rättats i den senaste versionen av AKVERI. Uppdatera appen från Google Play och försök igen. Hör av dig om problemet återkommer.' } },
  { id: 'lukulaite', nimi: 'Lukulaite ei sovi', teksti: {
    fi: 'Kiitos viestistäsi. Lukulaitteesi ei välitä auton tietoja riittävän nopeasti tai luotettavasti, joten mittausta ei voi tehdä sillä. Varmistettu lukulaite on OBDLink EX. Tarkista ennen ostamista, että automallisi on tuettu ja että puhelimesi tukee USB-laitteita (OTG). Lukulaite hankitaan itse, emmekä vastaa sen hankinnasta tai korvaa hankintakuluja.',
    en: 'Thank you for your message. Your reader does not pass on the car\'s data quickly or reliably enough, so the test cannot be run with it. The verified reader is OBDLink EX. Before buying one, please check that your car model is supported and that your phone supports USB devices (OTG). You obtain the reader yourself, and we are not responsible for the purchase and do not refund its cost.',
    sv: 'Tack för ditt meddelande. Din läsare förmedlar inte bilens uppgifter tillräckligt snabbt eller tillförlitligt, så testet kan inte göras med den. Den verifierade läsaren är OBDLink EX. Kontrollera före köpet att din bilmodell stöds och att telefonen stöder USB-enheter (OTG). Du skaffar läsaren själv, och vi ansvarar inte för köpet och ersätter inte kostnaden.' } },
  { id: 'malli', nimi: 'Automallia ei tueta', teksti: {
    fi: 'Kiitos viestistäsi. AKVERI ei vielä tue automalliasi. Lisäämme malleja sitä mukaa, kun niiden tiedot on saatu luettua luotettavasti. Tuetut mallit näkyvät sovelluksessa autoa lisättäessä.',
    en: 'Thank you for your message. AKVERI does not support your car model yet. We add models as we are able to read their data reliably. The supported models are shown in the app when you add a car.',
    sv: 'Tack för ditt meddelande. AKVERI stöder ännu inte din bilmodell. Vi lägger till modeller i takt med att deras uppgifter kan läsas tillförlitligt. De modeller som stöds visas i appen när du lägger till en bil.' } },
  { id: 'poisto', nimi: 'Tiedot on poistettu', teksti: {
    fi: 'Olemme poistaneet pyynnöstäsi yhteydenottoihisi liittyvät tietosi palvelustamme.',
    en: 'As you requested, we have deleted the details related to your messages from our service.',
    sv: 'På din begäran har vi raderat de uppgifter som hör till dina meddelanden från vår tjänst.' } }
];

module.exports = { POHJAT, TERVEHDYS, TERVEHDYS_ILMAN, LOPETUS };
