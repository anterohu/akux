# AKVERI – tarkastusraportti

**Versio:** 1.0.11 · **Päivitetty:** 27.12.2026

Raportti kertoo, mitä AKVERIsta on tarkastettu, mitä löytyi ja miten löydökset korjattiin, mitkä mallit on varmistettu oikeilla autoilla ja mitä rajoituksia sovelluksella on. Raportti päivitetään jokaisessa versiossa, ja se liitetään jokaiseen julkaisuun.

---

## 1. Laajuus ja menetelmä

Tarkastettiin AKVERIn kaikki osat:

| Osa | Sisältö |
|---|---|
| Mittausohjelma (Python) | yhteys sovittimeen, autojen tietojen luku merkeittäin, mittausten vaiheet, laskenta, raportti, tiedostot, varmuuskopiot |
| Käyttöliittymä | näkymät, ilmoitukset, käännökset (suomi, englanti, ruotsi) |
| Android-sovellus | USB- ja Bluetooth-yhteys, taustapalvelu, Google Play -ostot ja -päivitykset, tiedostojen tallennus |
| akveri.fi-palvelin | sovelluksen rajapinta, krediitit ja testiluvat, raporttien rekisteröinti, tarkistussivu, hallinta, valvonta |
| Sivusto | etusivu, tarkistussivu, menetelmäkuvaus, ehdot ja tietosuojaseloste kolmella kielellä |
| Julkaisuprosessi | automaattitestit, Windows-asennus, Android-paketti, julkaisu, käytettävyysvalvonta |

Tarkastustavat:

- **Koodin läpikäynti.** Tietoturvan ja raporttien luotettavuuden kannalta kriittiset osat käytiin läpi rivi riviltä: paikallinen palvelin ja sen tunnistus, testiluvat ja rekisteröinti, mittaustiedostojen tuonti, mittauksen päättäminen ja palvelimen rekisteröinti ja tarkistus. Muut osat tarkastettiin kohdennetusti (keskeneräiset kohdat, virheenkäsittely, käyttäjälle näkyvät tekstit) ja automaattitestein.
- **Automaattitestit.** Mittausohjelmalla on 39 testitiedostoa ja palvelimella 38 testiä. Ne ajetaan jokaisessa julkaisussa.
- **Simulointi.** Jokainen mittaustyyppi simuloidaan 16 automallilla kaikilla tuetuilla merkeillä ja akkukemioilla (NMC, NCA, LFP, LMO). Häiriömatriisi simuloi jokaisella mallilla kymmenen tilannetta: liian pieni lähtövaraus, kylmä akku, liian lyhyt ajo, yhteyskatkot, keskeytynyt lataus, lataus seisonnan aikana, väärä auto jatkettaessa, lepo ja ajo kapasiteettimittauksen aikana, tauko täydessä akkutestissä sekä lataus ja katkot ajotestissä. Jokaisessa tarkistetaan tulos tai hylkäys, raportin siisteys ja kunnon lähteen merkintä.
- **Oikeat autot.** Kehitysaineistoon on kertynyt mittauksia Tesla Model 3:sta (LFP), Hyundai Ioniq Electricistä ja Volkswagen ID.4:stä. Ne ajetaan uudelleen laskentaan muutosten jälkeen.

---

## 2. Mallien tuki

Mallin tuki on joko **varmistettu** tai **kokeellinen**. Varmistetulla mallilla on tehty mittauksia oikeilla autoilla. Kokeellinen malli on toteutettu julkaistujen tietojen ja simulointien perusteella. Kokeellisesta tuesta kerrotaan auton tiedoissa, mittausta aloitettaessa, raportissa ja tarkistussivulla.

Mallin voi merkitä varmistetuksi akveri.fi:n hallinnassa (Sovelluksen versiot → Oikeilla autoilla varmistetut mallit) ilman uutta sovellusversiota, kun mallilla on tehty riittävästi onnistuneita mittauksia.

| Merkki | Mallit | Tuki | Peruste |
|---|---|---|---|
| Tesla | Model 3 2017–2023, Model Y 2020–2024 (Fremont, Shanghai, Berliini) | Varmistettu | Oikeat mittaukset (Model 3 LFP): pikatarkastus, ajotesti, pika-ajotesti, pikalataustesti. Mallisarjat käyttävät samoja viestejä ja samaa liitintä. |
| Tesla | Model 3 2024– ja Model Y 2025– (uudistetut), Model Y 4680 | Kokeellinen | Liitin ja sen paikka poikkeavat, akku poikkeaa. Ei vielä oikeita mittauksia. |
| Tesla | Model S ja Model X | Kokeellinen | Ei oikeita mittauksia. Vuosien 2012–2021 autot eivät ilmoita alkuperäistä kapasiteettia. |
| Tesla | Cybertruck | Ei tuettu | – |
| Hyundai | Ioniq Electric 38,3 kWh | Varmistettu | Oikeat mittaukset: pikatarkastus, pika-ajotesti, ajotesti. |
| Hyundai, Kia | Ioniq Electric 28 kWh, Kona Electric, e-Niro, e-Soul, Ioniq 5, Ioniq 6, EV6 | Kokeellinen | Ei vielä oikeita mittauksia. |
| Volkswagen-konserni (MEB) | ID.3, ID.4, ID.5, Enyaq, Q4 e-tron, Born | Kokeellinen | ID.4:llä yhteys ja pikatarkastus, ei vielä kapasiteetin mittauksia. ID.7 ja 86 kWh:n akku eivät ole tuettuja. |
| Nissan | Leaf 24, 30, 40 ja 62 kWh | Kokeellinen | Ei vielä oikeita mittauksia. |
| MG | MG4, MG5, MG ZS EV | Kokeellinen | Ei vielä oikeita mittauksia. |

---

## 3. Löydökset ja korjaukset (1.0.11)

| # | Vakavuus | Löydös | Korjaus | Testi |
|---|---|---|---|---|
| 1 | Vakava | Rekisteröidyn raportin tiedot pystyi korvaamaan uudella rekisteröinnillä samalle mittaukselle. | Raportin tunnistetiedot (auto, valmistenumero, mittarilukema, ajat, suorittaja, mittaustyyppi) lukitaan ensimmäisessä rekisteröinnissä. Tuloksen voi päivittää vain uudemmalla AKVERI-versiolla, ja ensimmäinen tulos näkyy tarkistussivulla. | palvelin: testilupa, rekisteröinti ja julkinen tarkistus |
| 2 | Vakava | Jos tuloksen laskenta kaatui, tyhjä raportti rekisteröitiin ja krediitit kuluivat. | Laskennan virhe hylkää tuloksen: raporttia ei rekisteröidä, ja lupa perutaan tai hyvitetään. | test_uskottavuus |
| 3 | Keskitaso | Paikallisen ohjelman tiedostopalvelu salli polun web-kansion ulkopuolelle (vain jo tunnistetulle käyttäjälle). | Polku rajataan käyttöliittymän kansioon. | test_tietoturva |
| 4 | Keskitaso | Palvelin hyväksyi mitatun kunnon testistä, joka ei mittaa kuntoa, ja kunnon välillä 0–150 %. | Mitattu kunto vain kapasiteettimittauksesta, ajotestistä ja täydestä akkutestistä. Kunto 40–110 %. | palvelin |
| 5 | Keskitaso | Mallin kokeellisuus laskettiin, mutta sitä ei näytetty missään. | Mallin tuki näkyy sovelluksessa, raportissa, ohjeessa ja tarkistussivulla. | test_mallin_tuki |
| 6 | Keskitaso | Nissan Leafin ja MG:n kapasiteettimittauksen tauko latauksen aikana johti hylkäykseen ilman ennakkovaroitusta. | Tauko-painike varoittaa ennen tallennusta, ja asia on ohjeessa ja menetelmäkuvauksessa. | käyttöliittymä |
| 7 | Pieni | PDF-raportin muokattavuudesta ei kerrottu. | Raportin etusivulla, tarkistussivulla, ohjeessa ja menetelmäkuvauksessa kehotetaan vertaamaan lukuja tarkistussivuun. | – |
| 8 | Pieni | Mittaustiedoston avaamisen yhteydessä epäonnistunut uudelleenlaskenta ohitettiin hiljaa. | Syy kirjataan mittauksen tapahtumiin. | – |
| 9 | Pieni | Kolme testitiedostoa puuttui julkaisun automaattitesteistä, ja yksi niistä (vioittuneet viestit ajotestissä) oli jäänyt ajamatta lähtövarausvaatimuksen jälkeen. | Testi korjattiin, ja kaikki testitiedostot ajetaan nyt jokaisessa julkaisussa. Uusi testi varmistaa, ettei mikään testitiedosto jää jatkossa ajamatta. | test_ci_kattavuus |
| 10 | Keskitaso | Asetuksissa valinta Yksityinen käyttö vaihtui tallennettaessa takaisin Yritykseksi, jolloin raporttiin saattoi tulla aiemmin syötetyn yrityksen tiedot. | Lomakkeen valintanapeista luetaan vain valittu vaihtoehto. | selaintesti |
| 11 | Pieni | Raportin etusivun vastuunrajausteksti oli pitkillä kielillä liian lähellä alatunnistetta. | Allekirjoitusalue nostettiin ylemmäs. | visuaalinen tarkistus |

---

## 4. Parannukset (1.0.11)

- **Päivitykset.** Pakollinen päivitys on ehdoton: liian vanhalla versiolla ohjelma lukittuu päivitykseen. Kesken olevan mittauksen saa viedä loppuun. Kun uudempi versio on saatavilla, sovellus kysyy avattaessa, päivitetäänkö (Päivitä / Myöhemmin). Android-sovellus saa tiedon uudesta versiosta suoraan Google Playsta.
- **Virransäästö.** Pitkissä mittauksissa puhelin muistuttaa vapauttamaan AKVERIn virransäästöstä, ja painike avaa asetukset.
- **Palaute tuloksesta.** Rekisteröidyn mittauksen jälkeen sovellus kysyy kerran, vastasiko tulos odotuksia. Myönteiset vastaukset auttavat varmistamaan mallien tuen.
- **Menetelmäkuvaus.** akveri.fi:hin lisättiin sivu, jolla kerrotaan mittausten periaatteet, tarkkuus, rajoitukset, raportin aitous, usein kysytyt kysymykset ja muutokset kolmella kielellä.
- **Käytettävyysvalvonta.** akveri.fi tarkistetaan automaattisesti puolen tunnin välein. Jos palvelu ei vastaa, GitHub lähettää ilmoituksen.
- **Ohje.** Lisättiin auton pitäminen hereillä mittauksen aikana, micro-USB- ja Bluetooth-vaihtoehdot sekä virransäästö.

---

## 5. Sovelluksen rajoitukset

- Tulokset perustuvat auton akunhallinnan luovuttamiin tietoihin. AKVERI ei käytä omia antureita.
- Akunhallinnan oma kuntoarvio voi poiketa todellisesta. Hyundain, Kian ja MG:n arvio voi jäädä vuosiksi lähes 100 %:iin, joten näillä merkeillä pikatarkastusta ei tehdä silloin. Tarkin kunto saadaan kapasiteettimittauksella tai täydellä akkutestillä.
- Muut merkit kuin Tesla vastaavat vain, kun auto on päällä tai latautuu. AKVERI ei herätä autoa itse, vaan ilmoittaa, jos autosta ei saada tietoja viiteen minuuttiin.
- Nissan Leaf ja MG eivät ilmoita elinkaaren energialaskureita: kapasiteettimittauksen latausta ei voi keskeyttää tauolle.
- MG:ssä itsepurkaustestiä ei voi tehdä, koska yksittäisten kennojen jännitteitä ei ilmoiteta.
- Tuetut sovittimet: OBDLink EX (USB), MX+ ja LX (Bluetooth). ELM327-sovittimia ja OBDLink CX:ää ei tueta.
- Uusien mittausten aloittaminen ja raportin rekisteröinti vaativat verkkoyhteyden.
- Puhelimen valmistajan virransäästö voi pysäyttää pitkän mittauksen, jos AKVERIa ei ole vapautettu siitä.
- PDF-tiedostoa voi muokata. Tarkistussivu on raportin luotettava lähde.

---

## 6. Jäännösriskit ja niiden hallinta

| Riski | Hallinta |
|---|---|
| Kokeellisen mallin tulos poikkeaa todellisesta. | Kokeellisuus kerrotaan kaikkialla. Järkevyystarkistus hylkää mahdottomat tulokset. Kehitysaineisto ja palaute tuloksesta paljastavat poikkeamat. Malli merkitään varmistetuksi vasta oikeiden mittausten jälkeen. |
| Valmistajan ohjelmistopäivitys muuttaa auton viestejä. | Autokohtaiset kokemukset (mihin tietoihin auto vastasi) kerätään palvelimelle jokaisesta mittauksesta. Puuttuvat tiedot estävät mittauksen aloituksen ennen krediitin veloitusta. |
| Tulokset laskee sovellus. Palvelin ei laske niitä raakadatasta. | Raportti on sidottu tiliin, testilupaan, mittaustyyppiin ja raakadatan tarkisteeseen. Palvelin tarkistaa tuloksen järkevyyden ja kunnon lähteen. Tunnistetiedot lukitaan, ja muutokset näkyvät tarkistussivulla. Epäilyttävä raportti voidaan mitätöidä hallinnasta, ja väärinkäytösvalvonta ilmoittaa ristiriidoista. |
| akveri.fi ei vastaa. | Käytettävyysvalvonta ja palvelimen automaattiset varmuuskopiot. Valmis mittaus rekisteröidään, kun yhteys palaa. |
| Ajastettu valvonta pysähtyy. | GitHub keskeyttää ajastetut ajot, jos repossa ei ole muutoksia 60 päivään. Ajon voi käynnistää uudelleen Actions-välilehdeltä. |

---

## 7. Avoimet toimet

- **Oikeiden autojen testaajat:** kokeellisille malleille mittauksia oikeilla autoilla, esimerkiksi sähköautoilijoiden yhdistysten kautta.
- **Julkaisut:** uusi versio julkaistaan Google Playssa vaiheittain, esimerkiksi ensin 20 %:lle käyttäjistä. Play Consolen Android vitals -näkymä käydään läpi jokaisen julkaisun jälkeen.
- **Kauppiastiedot:** kun AKVERI julkaistaan Y-tunnuksella, Google Play näyttää kauppiaan osoitteen ja puhelinnumeron julkisesti.
- **Juristi:** käyttöehdot ja vastuunrajaus tarkistetaan ennen maksullisen myynnin alkua.
- **Toistettavuus:** saman auton toistomittausten tulokset seurataan kehitysaineistosta.

---

## 8. Raportin ylläpito

Kun vika löytyy automaattitestistä, oikealla autolla tehdystä mittauksesta tai käyttäjän huomiosta, kaikki vastaavat tapaukset käydään läpi koko sovelluksessa ja korjataan samalla kertaa, ja niille lisätään testi.

Raportti päivitetään jokaisessa versiossa:

1. Versio ja päiväys.
2. Mallien tuki: hallinnassa varmistetuiksi merkityt mallit ja uudet mallit.
3. Uudet löydökset ja korjaukset sekä niiden testit.
4. Muuttuneet rajoitukset ja jäännösriskit.
5. Menetelmäkuvauksen muutosluettelo akveri.fi:ssä (palvelin/sivut.js).
