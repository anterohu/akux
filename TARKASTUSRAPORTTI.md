# AKVERI – tarkastusraportti

**Versio:** 1.0.20 (kehityshaara) · **Päivitetty:** 30.12.2026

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
- **Automaattitestit.** Mittausohjelmalla on 43 testitiedostoa ja palvelimella 50 testiä. Ne ajetaan jokaisessa julkaisussa.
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
| Hyundai, Kia | Ioniq Electric 28 kWh, Kona Electric, e-Niro, Niro EV (2022–), e-Soul, Ioniq 5, Ioniq 6, EV6 (kaikki akut 53–84 kWh) | Kokeellinen | Ei vielä oikeita mittauksia. |
| Volkswagen-konserni (MEB) | ID.3, ID.4, ID.5, ID.7, ID. Buzz, Enyaq, Elroq, Q4 e-tron, Born, Tavascan (45, 52, 58, 59, 77, 79 ja 86 kWh sekä Elroqin LFP-akku) | Kokeellinen | ID.4:llä yhteys ja pikatarkastus, ei vielä kapasiteetin mittauksia. ID.7:llä ja uusilla akuilla ei vielä oikeita mittauksia. |
| Nissan | Leaf 24, 30, 40 ja 62 kWh | Kokeellinen | Ei vielä oikeita mittauksia. |
| MG | MG4, MG5, MG ZS EV | Kokeellinen | Ei vielä oikeita mittauksia. |
| Nissan | Ariya 63 ja 87 kWh | Kokeellinen | Uusi alusta (1.0.17). Kyselyt avoimesta, oikeasta autosta varmistetusta aineistosta. Ei vielä oikeita mittauksia. |
| Hyundai, Kia, Genesis | Kona Electric 2023–, Ioniq 9, Inster, EV3, EV4, EV5, EV9, PV5, GV60, Electrified GV70 ja G80 | Kokeellinen | Kyselyt samat kuin E-GMP:ssä; kennomäärät EV3 81, EV9 100, Kona 65 ja Ioniq 9 tallennetuista oikeista vastauksista (OBDb), muut luetaan autosta ja tarkistetaan jännitteestä. Ei vielä oikeita mittauksia. |
| BYD | Atto 2, Atto 3 (myös EVO), Dolphin, Dolphin Surf, Seal, Seal U, Sealion 7 (Blade, LFP) | Kokeellinen | Kyselyt oikeista Atto 3 -autoista tallennetuista vastauksista (OBDb, 2022–2025); muiden mallien kyselyt varmistetaan ensimmäisistä mittauksista. Pikatarkastus, pika-ajo ja itsepurkaus estetty. |
| BMW, Volvo, Polestar, Ford, Toyota, Renault ym. | i4, XC40/C40, Polestar 2, Mach-E, bZ4X, Zoe ym. | Ei tuettu | Aineisto olemassa (OBDb), toteutetaan myöhemmässä versiossa. Autolle voi tehdä kartoituksen kehitystä varten. |
| Stellantis | Peugeot e-208/e-2008, Opel Corsa-e/Mokka-e, Citroën ë-C4/ë-C4 X, DS 3 E-Tense (50 ja 54 kWh) | Kokeellinen | Skaalaukset tallennetuista oikeista vastauksista (OBDb e-208, WiCAN Mokka-e), virran etumerkki opitaan autosta. Väylän nastat varmistettava oikealla autolla. |

---

## 2 002. Uudet mallit ja Tuetut mallit -raportti (1.0.19)

**Mallipohjat.** 26 uutta kokeellista mallipohjaa (yhteensä 107): Hyundai Kona Electric 2023– (48,4 ja 65,4 kWh), Ioniq 9 (110,3), Inster (42 ja 49), Kia EV3 ja EV4 (58,3 ja 81,4), EV5 (81,4), EV9 (76,1 ja 99,8), PV5 (51,5 ja 71,2), Genesis GV60 (77,4 ja 84), Electrified GV70 (77,4) ja Electrified G80 (87,2) sekä Stellantis e-CMP neljällä merkillä (50 ja 54 kWh).

**Löydökset tallennetuista vastauksista.** Kona 2023– vastaa kaikkiin kuuteen kennosivuun, ja sivut 4–6 ovat nollia; Ioniq 9 lähettää kennon 168 jälkeen ylimääräisen tavun (2,58 V). Kun kennomäärä ei ole tiedossa, muista yli 0,5 V poikkeava arvo hylätään. Uudet mallit ilmoittavat kuntoarvion 100 %, joten pikatarkastus pysyy estettynä.

**Korjattu.** Viiden mallipohjan akun lyhyt nimi oli väärä (Niro EV, Ioniq 5 ja 6 sekä EV6 63 kWh, Ioniq 6 84 kWh). Virhe näkyi vain mallivalinnan tekstissä, ei laskennassa.

**Tuetut mallit ja rajoitukset -raportti.** tools/tuetut_mallit.py kokoaa mallipohjista ja alustamoduuleista raportin (palvelin/raportit/TUETUT_MALLIT.md): mallit merkeittäin, lukutapa, tarkkuus, sallitut ja estetyt testit syineen, itsepurkauksen vähimmäiskesto ja yleiset rajoitukset. Raportti ja tämä tarkastusraportti ovat palvelinpaketissa ja näkyvät akveri.fi:n hallinnan Latauksissa vain kirjautuneelle. Testi varmistaa, että raportti on ajan tasalla.

**Käänteinen tarkistuslista.** TARKISTUSLISTA.md:n kohta E kokoaa kaiken opitun uuden auton lisäämistä varten sekä varautumisen tilanteisiin, joita ei ole vielä tullut vastaan.

## 2 003. Versio 1.0.19

**BYD.** Uusi alusta (byd.py) 13 mallipohjalla. Akunhallinta ilmoittaa kennot lohkoittain, joten MG:lle tehdyt lohkokohtaiset ratkaisut (raportin kennosivut, poikkeavien kennojen tekstit, kennomäärän päättely jännitteestä) yleistettiin kaikille lohkoittaisille alustoille. Automaattinen tunnistus tulkitsee BYD:n viimeisenä ja vain, jos valmistenumero ei kerro muuta merkkiä, koska osoite 7E7 on käytössä muillakin merkeillä. Täysi testisarja simuloituna: kapasiteettimittaus −0,0 %, ajotesti −0,7 %, kuormitus ja pikalataus.

**Löydökset tässä vaiheessa.**
- e-CMP: täyden akun energia (jäljellä / varaustila) jäi oikeasta autosta tallennetussa aineistossa selvästi kuntoarviota pienemmäksi. Arvoa ei käytetä akun koon tunnistukseen, vaan koko ratkaistaan kennomäärästä ja vuosimallista.
- 88-kennoinen uusi Kona 48,4 kWh vaihtui väärin valittuna Ioniq Electric 38,3 kWh:ksi. Valmistenumeron vuosimalli rajaa nyt saman kennomäärän akut.
- Uusien merkkien genetiivit puuttuivat raporttiteksteistä (Genesis, Peugeot, Opel, Citroën, DS, BYD).

**Lukulaitteet.** Bluetooth LE -lukulaitteet (Veepeak OBDCheck BLE ja BLE+, OBDLink CX, Lelink², Vgate iCar Pro BLE-tilassa) Androidissa 12:sta alkaen. Haku ei käytä sijaintia. Kotlin-osa käännetään vasta CI:ssä, ja toiminta oikealla lukijalla varmistuu testaajien mittauksista.

**Sovellus.** Tallentamaton auto lisätään yhdistettäessä autosta luetuilla tiedoilla (valmistenumero, merkki, malli, akku), ja mittaukseen pääsee heti. Estetyt testit näkyvät testilistassa syineen. Yhteydestä, jossa mittausta ei aloitettu, tallennetaan anonyymi yhteyskokemus (tietosuojaseloste päivitetty; hallinta huomauttaa, jos muokatusta selosteesta puuttuu kohta).

**Auton kartoitus.** Autolle, jota ei vielä tueta, voi tehdä kartoituksen. Kartoitus lähettää vain lukukyselyjä (palvelu 22, OBD 01 ja 09 02). Jokainen komento tarkistetaan sallittujen listaa vasten ennen lähettämistä, eikä kirjoittavia, nollaavia tai istuntoa vaihtavia palveluja voi lähettää. Kesto on rajattu kuuteen minuuttiin ja kahteen ohjainlaitteeseen. Tunnistetiedot (F18x/F19x) eivät tallennu, ja näytteistä poistetaan valmistenumero. Käyttäjä voi lisätä auton tiedot. Kartoitus on testattu simuloidulla väylällä, ei vielä oikealla autolla.

**Kehitysaineisto.** Jokaisessa kokemuksessa on auto (merkki, malli, vuosimalli, valmistenumeron alku) ja lukulaitteen yhteystapa (USB, Bluetooth, Bluetooth LE). Hallinnan lukijataulukko näyttää ne yhdessä. Bluetooth-lukijan laiteosoite poistetaan kehitystiedostosta.

Uusi oletusohjeviesti korvaa kerran version 1.0.18 väliaikaisen ohjeen; aiempi teksti jää talteen.

**Sovelluksen suojaus.** Julkaisuversion Android-koodi sekoitetaan ja käyttämätön koodi poistetaan (R8). AKVERIn oma koodi ja Pythonin silta säilytetään nimineen, joten toiminta ei muutu. Pythonin mittauskoodi toimitetaan käännettynä (.pyc), ei luettavana lähdekoodina. Käyttöehdoissa kielletään takaisinmallinnus, purkaminen ja kopioiminen. Koonti varmistuu CI:n Android-käännöksessä.

**Hallinta: beta-testaajat.** Tiivis rivilista, valinnat ja suodatus, valittujen Google-tilit Play Consoleen (merkintä muistetaan ja voidaan poistaa), odottavat testaajat (ei viedä Play Consoleen), oma viesti kenelle tahansa ja yhteinen viesti valituille, jokaiselle omalla kielellä, valmiit pohjat kolmella kielellä, testiviesti itselle ja vastaanottajat kielittäin. Lähetys estetään, jos jonkun vastaanottajan kielellä ei ole tekstiä. Uusi oletusohjeviesti korvaa kerran version 1.0.18 väliaikaisen ohjeen; aiempi teksti jää tallteen.

---

## 2 004. Versio 1.0.20 (kehityshaara)

**Ensimmäinen beta-testaajan kartoitus.** MG Marvel R 2022 (70 kWh, Performance AWD) kartoitettiin 1.0.19:llä Vgate vLinker FS -lukijalla Bluetoothin kautta. Kaikki 145 lähetettyä kyselyä olivat lukukyselyjä, ja akunhallinta (7E5) vastasi samoihin kyselyihin samoilla skaalauksilla kuin MG ZS EV. Lohkojen ääriarvot täsmäävät akunhallinnan omiin korkeimpaan ja matalimpaan kennojännitteeseen 1 mV:n tarkkuudella, ja akun jännitteen suhde kennojännitteeseen vastaa 96 sarjakennoa. Marvel R lisättiin kokeellisena omalla kyselyryhmällä (12 lohkoa). Testi käyttää kartoituksen vastauksia sellaisinaan. Mittaus, mittarilukema ja näytön varaustilan alue varmistuvat oikealla autolla.

**Löydökset kehitysaineistosta.**
- 1.0.18-testaajien viisi epäonnistunutta automaattista tunnistusta eivät sisältäneet yhtään kyselyä eikä lukulaitteen tietoja: lukulaite ei avannut yhteyttä, mutta syyksi kirjattiin "Autoa ei tunnistettu" ja käyttäjälle näytettiin sama viesti. Nyt tunnistus kirjaa lukulaitteen virheen, yhteystavan ja nimen (Bluetooth-laiteosoite poistettuna), ja käyttäjälle kerrotaan, ettei lukulaitteeseen saatu yhteyttä.
- Kartoituksen pitkät vastaukset (400 tavua) katkesivat 64 tavuun. Näytteet tallentuvat nyt 512 tavuun asti sekä sovelluksessa että palvelimella.
- Väylän kartoituksen tulos näkyi vain näytöllä. Se tallentuu nyt kehitysaineistoon.
- Palvelimelle jäi avoimia testilupia, joista ei tullut tietoja. Syy: kun sovellus suljettiin kesken mittauksen, käynnistys merkitsi mittauksen keskeytyneeksi, mutta ei perunut lupaa eikä lähettänyt mitään. Saman ketjun puutteet korjattiin kerralla: mittauksen alku, tauko ja jatko kirjataan, ja kaikki estot ja keskeytystavat tuottavat kokemusrivin. Keskeytyneen mittauksen tiedosto lähtee samalla ehdolla kuin valmiin. Jatkettavaksi jätettyä mittausta ei peruta.
- Kun Hyundai, Kia tai muu kyselyihin perustuva auto ei vastannut, kokemusrivillä näkyivät Teslan viestit ja valitun mallin kennomäärä autosta luettuna. Korjattu kaikille 121 mallille; uusi testi löytää vanhasta koodista 282 virhettä ja uudesta ei yhtään.
- Analyysin tekstit puhuivat Teslan akunhallinnasta myös muiden merkkien raporteissa. Teksti käyttää nyt auton omaa merkkiä, ja käännökset tarkistetaan kaikille 15 merkille.

**Käyttökertojen yhdistäminen.** Jokaisessa kokemuksessa on aika minuutin tarkkuudella ja auton pseudonyymi tunniste (SHA-256-tiiviste valmistenumerosta, 16 merkkiä), ja palvelin liittää riviin sovelluksen tilin. Näin saman auton ja saman laitteen käyttökerrat voidaan yhdistää. Aineisto on pseudonymisoitua: tietosuojaseloste (fi/en/sv) ja sovelluksen tekstit päivitettiin, eikä tekstissä enää sanota aineistoa anonyymiksi. Tiliin ei liity nimeä eikä sähköpostia. Ehtojen voimassaolopäivä päivitetään julkaisupäivään.

**Yrityksen tiedot sivuilla.** Beta-testaajan tekoälytarkastus näki sivuilla oletustekstit [yrityksen nimi] ja [Y-tunnus], koska yhteystiedot täytettiin vain selaimessa JavaScriptillä. Palvelin kirjoittaa ne nyt kaikkiin julkisiin sivuihin ennen lähettämistä, joten rekisterinpitäjän ja palveluntarjoajan tiedot näkyvät myös hakukoneille, Googlen tarkastajille ja työkaluille, jotka eivät aja JavaScriptiä.

**Hallinta.** Tilit-näkymässä on viimeisin käyttöpäivä, sovelluksen versio, käyttökerrat ja autojen määrä. Tieto päivittyy tunnistuksen yhteydessä vain, kun päivä tai versio muuttuu. Kehitys-näkymässä on viimeisimmät käyttökerrat. Beta-testaajan voi lisätä käsin. Ohjeviestiin tuli kappale auton kartoituksesta, ja hallinnassa muokattu vanha teksti siirretään kerran talteen.

---

## 2 001. Automaattisen tunnistuksen varmistus (1.0.18)

**Riski 1.0.17:ssä.** Saman merkin tukematon malli (esimerkiksi Kia PV5 tai MG Marvel R) voi vastata samaan akunhallinnan kyselyyn kuin tuettu malli. Jos kennomäärä sattuisi sopimaan, tunnistus olisi voinut valita väärän mallin.

**Korjaus.** Automaattisesti tunnistettu malli näytetään käyttäjälle, ja se on vahvistettava (Kyllä, oikea malli / Ei, valitsen itse) ennen kuin mittauksen voi aloittaa. Hylkäys katkaisee yhteyden. Jos alusta vastaa, mutta kennomäärä tai akun koko ei sovi yhteenkään tuettuun malliin, sovellus kertoo, ettei mallia vielä tueta, eikä mittausta voi aloittaa. Mallien nimet näytetään erillään käännettävästä tekstistä, koska nimessä voi olla piste (ID. Buzz). Käsin valittuun malliin ja Teslaan muutokset eivät vaikuta.

**Kehitysaineisto tukemattomista autoista.** Tunnistus kokeilee lisäksi Stellantis e-CMP:n akunhallinnan osoitetta (6B4) pelkällä lukukyselyllä. Jokaisesta vastanneesta kyselystä tallennetaan enintään 64 tavun näytevastaus. Valmistenumeroa ei tallenneta. Aineistolla voidaan rakentaa e-CMP:n, PV5:n ja Marvel R:n tuki varmistetuista tiedoista.

**Itsepurkaustesti, 1 mV:n portaat.** MEB-autoissa, Leafissa ja Ariyassa seisonta kestää vähintään 12 tuntia (asetus voi olla pidempi). Yksi porras on silloin noin 2 mV/vrk, mikä jää alle vuodon rajan (0,3 %/vrk, noin 2,7 mV/vrk). Yhden portaan muutosta ei tulkita vuodoksi. Simuloinnissa ID.7:n ja Ariyan pyöristyksestä johtuva virheellinen vuotohavainto poistui, ja Leafin ja ID.3:n todellinen vuoto havaitaan edelleen. Teslaa muutos ei koske, ja Hyundai/Kia- ja MG-autoissa testi on estetty.

**Jokaisen mallipohjan läpikäynti.** Versiossa 1.0.17 simuloitiin edustajamallit (21 autoa häiriömatriisissa ja 7 täydellä testisarjalla), ei jokaista mallipohjaa erikseen. Uusi testi `tests/test_kaikki_mallit.py` käy läpi jokaisen 81 mallipohjan:

- valmistenumero jokaisella vuosimallilla: merkki, vuosimalli ja malli ehdokkaiden joukossa
- arvojen luku oikein valitulla mallilla: kennoryhmät, varaustila ja valmistenumero, eikä malli vaihdu eikä mittausta estetä
- jokainen väärä saman merkin malli, johon auto vastaa samoilla kyselyillä: malli korjautuu oikeaksi, mittaus estetään oikean koon valintaan asti, tai tiedoilla erottamaton pari kirjataan
- Teslan jokainen mallipohja omalla alustallaan
- pikatarkastus jokaisella mallipohjalla (myös jokaisella Teslalla): kunto, kennoryhmien määrä, malli ja raportti (PDF) ilman virheellisiä arvoja.

Täysi testisarja (kaikki testityypit) ajettiin lisäksi jokaisella akkukemialla ja alustalla: Model 3 NCA, Model 3 NMC (uusi esittelyauto), Model 3 LFP, Model Y NMC, Model S (vanha arkkitehtuuri), Kona, Ioniq 38, EV6, MG4, MG ZS, Leaf, ID.3, ID.7 ja Ariya.

Testi ajetaan julkaisussa kolmena rinnakkaisena osana.

**Läpikäynnin löydökset ja korjaukset.**

- 96-kennoinen Ioniq Electric Kona 64 kWh -asetuksilla jäi odottamaan kahta kennoa, joita autossa ei ole. Nyt lisäkennot poistetaan, jos auto ei ilmoita niitä kahdella tilasivulla.
- 98-kennoinen Kona Ioniq-asetuksilla: kaksi kennoa jäi lukematta ja akun koko oli väärä. Nyt sovellus laskee sarjakennojen määrän akun jännitteestä ja kennojännitteiden keskiarvosta levossa. Todellisissa mittauksissa (Ioniq 38, ID.3 77 kWh, Model 3 LFP) laskettu määrä osui 0,4 kennon tarkkuudella oikeaan. Jos autossa on vähintään kaksi kennoa enemmän kuin luetaan, malli korjataan tai mittaus estetään. MG ilmoittaa vain lohkojen ääriarvot, joten MG:ssä tarkistusta ei tehdä.
- Auto, joka ei vastaa valitun mallin kaikkiin kennosivuihin, jäi odottamaan kennoja. Nyt puuttuvat sivut tulkitaan tyhjiksi, kun muut sivut on luettu moneen kertaan.
- Kona ja e-Niro 39 kWh: nimellisjännite 327 V vastaa 90 sarjakennoa. Kennomäärä luetaan autosta, ja se tarkistetaan akun jännitteestä.
- Valmistenumeron tunnukset WA1 (Audin maastoautot, Q4 e-tron) ja KM8 (Yhdysvalloissa myydyt Hyundain maastoautot) lisättiin.
- Itsepurkaustestin vähimmäiskesto on yhteinen sääntö kaikille merkeille: jos kennojännite ilmoitetaan 1 mV:n tai karkeammin portain, seisonta kestää vähintään 12 tuntia. Teslan tarkkuus on 0,1–0,3 mV, joten Teslalla vähimmäiskestoa ei ole.

**Akun koon valinta vaihtoehdoista.** Kun akun koko ei selviä autosta yksiselitteisesti, vaihtoehdot näytetään painikkeina, ja käyttäjä valitsee autonsa akun ilman yhteyden katkaisua. Vain tarjotut vaihtoehdot kelpaavat (palvelin tarkistaa), valinta päivittää tallennetun auton, eikä kysymystä toisteta, ellei kennomäärä myöhemmin ole ristiriidassa valinnan kanssa. Mallin vaihtuessa varaustilan vertailu alkaa alusta uuden akkukemian mukaan.

**Varovaisuus.** Jännitteestä laskettu kennomäärä ja akkukemian tarkistus ovat uusia. Niitä käytetään vain, jos jokin saman merkin malli sopii havaintoon. Muuten mittausta ei estetä niiden perusteella. Näin merkki, jolta ei vielä ole todellisia mittauksia (Leaf, Ariya), ei voi jäädä mittaamatta uuden tarkistuksen takia.

**Bluetooth.** Tunnistuksen jälkeen odotetaan sekunti ennen kuin mittauksen lukija avaa yhteyden uudelleen.

**Testit.** `tests/test_tunnistus.py`: tukematon alusta, tukematon malli tutulla alustalla, vahvistus ja hylkäys sekä epäselvä akun koko ilman mallien nimiä käännettävässä lauseessa.

**Huomioloki.** `TARKISTUSLISTA.md` sisältää nyt huomiolokin. Jokainen kehityksen aikainen huomio kirjataan sinne, ja siitä merkitään, mitä tehtiin, miten testattiin ja mistä samantyyppiset tapaukset haettiin.

---

## 2 000. Uudet mallit, akun koon tunnistus ja varaustilan tarkistus (1.0.17)

**Uudet mallit ja akut.** Lähteet: valmistajien tiedotteet ja tekniset tiedot (Volkswagen, Škoda, Kia) sekä EV Database. Jokainen luku on tarkistettu lähteestä, ja kaikki uudet mallit ovat kokeellisia.

| Akku | Brutto / netto | Kennoja sarjassa | Mallit |
|---|---|---|---|
| MEB 59 kWh (2024–) | 63 / 59 kWh | 108 | ID.3, ID.4, Elroq 60, Enyaq 60, Born 60 |
| MEB 79 kWh (2024–) | 84 / 79 kWh | 96 | ID.3 GTX, ID.4 GTX, ID.5 GTX, ID. Buzz, Elroq RS, Enyaq RS, Born VZ |
| MEB 86 kWh (2024–) | 91 / 86 kWh, 13 moduulia | 104 | ID.7 Pro S, ID.7 GTX, ID. Buzz pitkä |
| MEB LFP (2026–) | 61 / 58 kWh | luetaan autosta | Elroq 60 LFP |
| E-GMP 63 kWh | 63 kWh | 144 | Ioniq 5 (2024–), Ioniq 6 (2025–), EV6 (2024–) |
| E-GMP 84 kWh | 84 kWh | 192 | Ioniq 6 (2025–) |
| Kia Niro EV (SG2) | 64,8 kWh | 96 | Niro EV 2022– |

ID.7 Pro ja ID. Buzz käyttävät myös 77 kWh:n akkua (96 kennoa). Mallien vuosimallit ulottuvat 2027:ään. Lisätty ID. Buzzin valmistenumeroiden valmistajatunnukset (WV1, WV2).

**Akun koon tunnistus autosta.** MEB-autoista kysytään aina kaikki 108 kennopaikkaa ja E-GMP-autoista kaikki kuusi kennosivua. Näin auton todellinen kennomäärä selviää valitusta mallista riippumatta. Jos kennomäärä tai MEB-auton energiasisältö ei sovi valittuun akkuun, malli vaihdetaan auton mukaiseksi ennen mittausta ja tallennettu auto päivitetään. Saman kennomäärän akut erotetaan energiasisällön ja akunhallinnan kuntoprosentin avulla. Heikentynyttä 77 kWh:n akkua ei siis vaihdeta 52 kWh:n akuksi. Jos koko ei selviä yksiselitteisesti, mittausta ei aloiteta.

**Varaustilan tarkistus.** Kyselyihin vastaavilla merkeillä akunhallinnan varaustilaa verrataan vähintään 10 minuutin levon jälkeen kennojen lepojännitteestä saatavaan varaustilaan. Jos ero on yli 25 %-yksikköä kolmesti minuutin välein, mittausta ei aloiteta ja käynnissä oleva päätetään ilman tulosta, eikä mittauksesta veloiteta. Tarkistus suojaa ohjelmistopäivityksiltä, jotka muuttavat varaustilan ilmoittamistapaa. Esimerkiksi mallivuoden 2027 ID.7:stä on raportoitu tällainen muutos. LFP-akuissa ja Teslassa tarkistusta ei tehdä.

**Kehitysaineisto.** MEB-autoilta kysytään harvoin kaksi kartoituskyselyä (kennolämpötila 1EAE ja energiasisältö 2AB8). Niiden vastaukset tallentuvat raakadataan ilman, että mittaajan tarvitsee tehdä mitään. Kokemuksiin tallennetaan varaustilan vertailu. Hallinnan Kehitys-näkymä näyttää mallikohtaisesti autosta luetun kennomäärän ja varaustilan eron levossa.

**Testit.** Uusi testitiedosto `tests/test_id7_ja_varaustila.py` sisältää 17 testiä. Se kattaa 86 kWh:n profiilin, kennomäärän tunnistuksen kaikkiin suuntiin (84, 96, 104 ja 108), mallin vaihdon kennomäärän ja energiasisällön perusteella, heikentyneen akun pitämisen ennallaan sekä varaustilan tarkistuksen kaikki ehdot. Simulaattoriin on lisätty ID.7 GTX 86 kWh, ja se on mukana kennokeruun ja lepovaiheen monimerkkitesteissä.

**Nissan Ariya (uusi alusta).** Akunhallinta 18DADBF1/18DAF1DB, 29-bittinen väylä, palvelu 22. Jännite, virta, varaustila, kuntoarvio, jäljellä oleva energia, kaikki 96 kennoa, lämpötilat ja mittarilukema. Lähde: open-ariya (oikeasta autosta varmistettu). Erityispiirteet on otettu huomioon. Auto herää jokaiseen kyselyyn, joten herätyksen jälkeiset ensimmäiset vastaukset hylätään. Kuntoarvio sisältää ikälaskennan, joten lähes 100 %:n arviota ei käytetä kuntona. Energialaskureita ei ole, joten tauko latauksessa hylkää tuloksen. Akun koko (63/87 kWh) tunnistetaan jäljellä olevasta energiasta ja varaustilasta. Simuloitu kaikilla mittaustyypeillä (pikatarkastus, kapasiteetti, ajotesti, pika-ajotesti, kuormitus, pikalataus, itsepurkaus). Testit: `tests/test_ariya.py`.

**Automaattinen tunnistus.** Auto-luettelon valinta "Tunnista auto automaattisesti" kokeilee tuettujen alustojen akunhallinnan lukukyselyt ja valmistenumeron. Alusta valitaan vastauksen ja merkki valmistenumeron perusteella. Akun koko päätellään autosta luetusta kennomäärästä ja energiasisällöstä. Jos vaihtoehtoja jää useita, mittausta ei aloiteta, ja käyttäjälle näytetään vaihtoehdot (esimerkiksi Kona Electric 39 ja 64 kWh, koska 39 kWh:n kennomäärää ei tiedetä). Tunnistuksen tulos tallennetaan kehitysaineistoon myös silloin, kun autoa ei tunnisteta. Siitä saadaan aineisto uusien mallien tukeen. Testit: `tests/test_tunnistus.py`.

**12 V:n akun suojaus.** Kun auto ei ole vastannut kolmeen minuuttiin, kyselyistä lähetetään vain yksi minuutissa. Aiemmin kyselyitä lähetettiin jatkuvasti, mikä olisi voinut pitää auton ohjainlaitteet hereillä koko pitkän lepojakson ajan. Uutta tarkistusta varten lisättiin testi.

**Löydös: itsepurkaustestin 1 mV:n portaat.** Yhden portaan muutos vastaa 8 tunnin testissä vuodon rajaa. Korjattu versiossa 1.0.18 (ks. 2 001).

**MG:n murtohälytin.** Omistajat ovat raportoineet, että hälytin voi laueta, jos auto lukitaan lukulaitteen ollessa yhteydessä. Ohjeessa kerrotaan tästä.

**Tarkistuslista.** `TARKISTUSLISTA.md` kokoaa kehityksen aikana opitut merkkien ja mallien erityispiirteet ja jokaiselle uudelle mallille tarkistettavat asiat tiloineen.

**Riski:** Valmistajien uusimpien ohjelmistoversioiden kyselyitä ei ole voitu varmistaa oikeilla autoilla. Riskiä hallitaan varaustilan tarkistuksella, akun koon tunnistuksella ja kehitysaineistolla. Uudet mallit pysyvät kokeellisina, kunnes niistä on onnistuneita mittauksia.

---

## 2 00. Beta-testaajat, asiakkaat ja kansainvälinen käyttö (1.0.16)

**Löydökset ja korjaukset**

| # | Vakavuus | Löydös | Korjaus | Testi |
|---|---|---|---|---|
| 1 | Keskitaso | Sovelluksen ongelmailmoituksesta ei lähtenyt omistajalle ilmoitusta, eikä se näkynyt Yleiskatsauksessa. Ilmoitukset olivat Tietosuoja-näkymässä, eikä niihin voinut vastata hallinnasta. | Asiakkaat-näkymä kokoaa viestit ja ongelmailmoitukset. Uudesta ilmoituksesta lähtee sähköposti ilman asiakkaan tietoja, ja vastaus lähetetään hallinnasta asiakkaan kielellä. | palvelin: asiakkaat |
| 2 | Keskitaso | Beta-ilmoittautujalle ei kerrottu, että Google-tilin osoite välittyy Googlelle, eikä tietosuojaseloste maininnut testaajien tietoja. | Lomakkeella, tietosuojaselosteessa ja viestissä kerrotaan välittämisestä. Osoitetta ei voi viedä Play Consoleen, ennen kuin testaaja on saanut tiedon. | palvelin: beta-testaajat |
| 3 | Keskitaso | Node.js-tarkistus antoi väärän hälytyksen: Node 22:n tuki pääteltiin päättyneeksi, koska kaksi uudempaa pitkäaikaistuettua versiota oli julkaistu. | Tuen päättyminen luetaan Node.js:n virallisesta aikataulusta. Päättyvästä tuesta ilmoitetaan 90 päivää ennen. Ilman aikataulua ei hälytetä. | paivitykset.test.js |
| 4 | Keskitaso | Käytettävyysvalvonta ajettiin puolen tunnin sijasta muutaman tunnin välein, koska GitHub jättää ajastettuja ajoja väliin. | Ajastuksia lisättiin, ja palvelin ilmoittaa itse yli viiden minuutin katkoista käynnistyttyään. Katkon aikana hälyttää vain ulkopuolinen valvonta (luku 7). | palvelin: palvelinkatko |
| 5 | Pieni | Englanninkielisessä käyttöliittymässä tuhaterotin muuttui desimaalipisteeksi (235,000 → 235.000). | Tuhannet erotetaan välilyönnillä kuten raportissa. | test_yksikot |
| 6 | Pieni | Varajulkaisun työnkulku (Julkaise valmis ajo) haki pakettia, jota ei enää tehdä. | Työnkulku käyttää samoja tiedostoja kuin tavallinen julkaisu. | – |
| 7 | Pieni | Kytkentäohjeissa oletettiin, että puhelimessa on USB-C-liitäntä. | Ohjeissa puhutaan OTG-sovittimesta, joka sopii puhelimen liitäntään. | test_yksikot |
| 8 | Pieni | Teslan levon ohjeessa pyydettiin pitämään auto hereillä, mutta ei kerrottu, mitä tehdä, jos auto nukahtaa. Muilla merkeillä ohje oli. | Teslan lepovaiheissa kerrotaan, miten auto herätetään. | test_kaannoskattavuus |

**Uutta**

- **Beta-testaajat:** oma lomake (Google-tili, auto, lukulaite, puhelin ja maa) kolmella kielellä, oma näkymä hallinnassa, Google-tilien vienti Play Consoleen ja ohjeviesti jokaiselle erikseen. Kutsutun testaajan tietoja ei voi muuttaa lomakkeelta. Lopettaneen tiedot poistuvat puolen vuoden kuluttua.
- **Tietosuoja:** haku, lataus ja poisto sähköpostiosoitteella kattavat yhteydenotot, ongelmailmoitukset ja beta-testaajan tiedot. Käyttöehtojen versio vaihtui (29.12.2026), joten sovellus pyytää hyväksymään ehdot uudelleen.
- **Lukulaitteen hankinta:** käyttöehdoissa, etusivulla, lomakkeella, käyttöohjeessa ja krediittien oston yhteydessä kerrotaan, ettei AKVERI vastaa lukulaitteen hankinnasta eikä korvaa sen kuluja.
- **Yksiköt:** matkan yksiköksi voi valita mailit. Tiedot lasketaan ja tallennetaan kilometreinä. Tarkistussivu näyttää englanniksi molemmat. Käsin syötetty mittarilukema muunnetaan kilometreiksi.
- **Ulkomaiset käyttäjät:** yritystunnuksen, rekisterinumeron, osoitteen ja puhelinnumeron muotoa ei rajata. Laite, jonka kieltä ohjelmassa ei ole, saa ensimmäiseksi englannin. Tämä oli kunnossa jo aiemmin, ja nyt sille on testi.
- **Palvelinkone:** käyttöjärjestelmän tietoturvapäivitykset otetaan käyttöön palvelimen päivityksen yhteydessä (paivitysskripti.test.js). Palvelimen testit ajetaan myös Node 24:llä.

**Rajoitus:** lämpötilat näytetään celsiusasteina kaikilla kielillä. Myynti, verot ja kuluttajansuoja muissa maissa selvitetään ennen myynnin avaamista.

## 2 0. Varmenteen yhteensopivuus (1.0.15, vain palvelin)

akveri.fi ei auennut kaikissa ympäristöissä, vaikka varmenne oli kunnossa (SSL Labs A+). Let's Encrypt myöntää ECDSA-avaimelle uuden sukupolven ketjun (YE1 → Root YE → ISRG Root X2 → ISRG Root X1), jota osa asiakasohjelmista ei hyväksy, esimerkiksi Messengerin sisäinen selain ja työpaikan verkko. Hallintatyökalu lisää nyt akveri.fi:n Caddy-asetuksiin RSA-avaimen ja ehdon, että ketju päättyy vakiintuneeseen ISRG Root X1 -juureen. Ehto pysyy voimassa myös tulevissa uusinnoissa, joten palvelin ei siirry uuteen juureen ennen kuin vanha ketju poistuu käytöstä. Asetus lisätään kerran, muiden osoitteiden asetuksiin ei kosketa, ja jos Caddyn tarkistus ei hyväksy muutosta, aiempi asetus palautetaan. Haavoittuvuustarkistukseen lisättiin perusteltu poikkeus Pillow-kirjaston aukolle CVE-2026-137940, joka ei koske AKVERIa, koska AKVERI ei käytä ImageMathia eikä avaa ulkopuolisia TIFF-kuvia. Testi: varmenne.test.js.

## 2 a. Beta-raportit, laitteen valvonta ja kansainvälisyys (1.0.14)

- **Beta-vaihe:** hallinnassa on oma Beta-vaihe-valinta, joka on erillään myynnistä. Beta voi olla päällä myynnin kanssa tai ilman sitä, ja myynnin voi pitää pois päältä ilman betaa. Valinta on oletuksena päällä, ja muutos koskee heti uusia mittauksia ilman sovelluspäivitystä. Beta-vaiheen luvalla tehdyn mittauksen raporttiin tulee BETA-leima ja etusivulle maininta, että raportti on mittaajan omaan käyttöön eikä kelpaa todistukseksi kaupassa tai muussa luovutuksessa. Tarkistussivu näyttää saman merkinnän, joten leiman poistaminen PDF:stä ei muuta tarkistuksen tulosta. Merkintä kulkee mittaustiedoston ja osaraporttien mukana. Testitilien mittaukset ovat aina testimittauksia.
- **Beta-vaiheen kehitystiedostot:** jokaisesta beta-mittauksesta lähetetään kehitystiedosto ilman tunnistetietoja, myös keskeytyneestä mittauksesta, jolloin lukulaitteen tai auton ongelma nähdään tiedonsiirron laadusta, tapahtumista ja raakadatasta. Hallinta merkitsee keskeytyneet tiedostot keskeytyksen syyn kanssa. Lähettäminen on osa beta-testausta (peruste sopimus), ja siitä kerrotaan käyttöehdoissa, tietosuojaselosteessa, asetuksissa ja mittausta aloitettaessa. Suostumuksen peruminen ei poista beta-vaiheen tiedostoja, mutta raportin tietojen tai tilin poisto poistaa ne. Käyttöehtojen versio vaihtui (28.12.2026). Rajoitus: jos myynti on käytössä ja mittaus keskeytyy vasta perumisajan jälkeen, lupaa ei voi perua, eikä keskeytyneestä mittauksesta tule tiedostoa. Testit: test_laite.py, palvelin.test.js (beta-vaihe erillään myynnistä).
- **Keskeytynyt mittaus:** jos sovellus suljetaan kesken mittauksen (akunsäästö, uudelleenkäynnistys tai pakkosulku), Yleiskuva kertoo siitä seuraavalla avauskerralla, kertoo voiko mittausta jatkaa ja miten keskeytyksen voi jatkossa välttää. Ilmoitus näkyy, kunnes käyttäjä kuittaa sen.
- **Laitteen akku ja lataus:** ennen pitkää mittausta näytetään varoitus, jos puhelin tai kannettava ei lataudu. Windowsissa varoitetaan myös, jos kannettava on asetettu lepotilaan kannen sulkeutuessa (powercfg, luetaan kielestä riippumatta), ja muistutetaan odottavista Windows-päivityksistä. Mittauksen aikana hälytetään kerran äänellä ja ilmoituksella, jos laitteen akku on alle 20 % eikä laite lataudu. Android lukee tilan BatteryManagerista. Vanha Android-sovellus ilman siltaa ohittaa tarkistuksen.
- **Käyttöohje:** uusi osio Laitteen käyttö mittauksen aikana (muu käyttö, akunsäästö, kannen sulkeminen, päivitykset, Bluetooth-yhteys ja OTG-sovitin, jossa on latausportti).
- **Päivämäärät:** käyttöönottopäivä valitaan kalenterista. Raakadatan päiväys hyväksyy myös muodot pp/kk/vvvv ja pp-kk-vvvv, ja mahdottomat päiväykset (esim. 13/13/2021) hylätään. Englanninkielisessä raportissa ja sovelluksessa kuukausi kirjoitetaan nimellä (28 Dec 2026), jotta päivän ja kuukauden järjestys ei sekoitu. Ensimmäisen käynnistyksen kielivalinnassa laitteen kieli on ensimmäisenä.
- **Varmistettu myöhemmin:** jos kokeellisella mallilla tehty raportti lasketaan myöhemmin uudelleen versiolla, jossa malli on varmistettu, tarkistussivu kertoo, että alkuperäinen raportti tehtiin kokeellisella tuella ja tulos on varmistettu myöhemmin. Alkuperäinen tieto säilyy.
- **Tietoturvaseuranta:** Dependabot ehdottaa viikoittain päivityksiä Python-, Gradle- ja GitHub Actions -riippuvuuksiin. Viikoittainen haavoittuvuustarkistus (pip-audit, OSV) ajetaan julkaisun kirjastoille, ja löydös epäonnistuttaa ajon, jolloin GitHub lähettää omistajalle sähköpostin. akveri.fi tarkistaa vuorokausittain, onko palvelimen Node.js-versioon julkaistu tietoturvakorjaus tai onko version tuki päättynyt, ja ilmoittaa siitä hallinnan Tietoturva-näkymässä ja sähköpostilla enintään kerran viikossa. Testi: paivitykset.test.js.

## 2 b. Beta-testaajahaku (1.0.13, vain palvelin)

Yhteydenottolomakkeelle lisättiin aihe Beta-testaus ja ohje ilmoittautumiseen (Google-tili, auto ja lukulaite) kolmella kielellä. Haku kytketään päälle ja pois hallinnan Asetuksista. Kun haku on pois, aihe ja ohje eivät näy, eikä linkin ?aihe=beta-parametri tee mitään. Ilmoittautumiset tulevat Viestit-näkymään samoin kuin muut viestit, joten niihin pätevät samat roskapostisuojat ja pyyntörajat. Sovellukseen ei tullut muutoksia, joten Play-julkaisua ei tarvita. Testi: palvelin.test.js (beta-testaajahaku).

## 3. Lukulaitteet ja tiedonsiirron laatuseula (1.0.12)

**Tunnistus.** Lukulaite tunnistetaan sen omista vastauksista (ATI, AT@1, STI, STDI) ja siitä, hyväksyykö se STN-suodattimen. Bluetooth-nimi on vain vihje: jos nimi lupaa OBDLinkin mutta laite vastaa kuin ELM327, käyttäjää varoitetaan mahdollisesta väärennöksestä. Laitteet, jotka eivät vastaa ELM327- eikä STN-komentoihin, hylätään.

| Lukulaite | Perhe | Tuki |
|---|---|---|
| OBDLink EX (USB) | STN | Varmistettu (14 mittausta oikeilla autoilla) |
| OBDLink MX+, MX, LX (Bluetooth), SX (USB) | STN | Kokeellinen |
| Vgate vLinker FS, MC, FD, MS, BM | STN-yhteensopiva | Kokeellinen |
| Muu STN-yhteensopiva | STN | Kokeellinen |
| ELS27 | ELM | Kokeellinen |
| ELM327-yhteensopivat ja kopiot | ELM | Kokeellinen, varoitus |
| Pelkkä Bluetooth Low Energy (esim. OBDLink CX), Wi-Fi | – | Ei tueta |

Hallinnassa voi merkitä lukulaitteen varmistetuksi (Oikeilla autoilla varmistetut lukulaitteet), kun kehitysaineiston Lukulaitteet-taulukossa on riittävästi onnistuneita mittauksia. Muutos tulee voimaan ilman uutta versiota. Varmistetulla lukulaitteella ei näytetä vastuuhuomautusta. Kokeellisella näytetään vastuuhuomautus yhteyskortissa ja mittausta aloitettaessa, ja tuki kerrotaan raportissa ja tarkistussivulla.

**Bluetooth-lista.** Sovitinlistalla näkyvät vain lukulaitteiksi tunnistettavat nimet (OBD, ELM, ELS27, vLinker, Vgate, iCar, Veepeak, Konnwei, Viecar). Kuulokkeet, auto ja muut paritetut laitteet eivät näy. Android-sovelluksen USB-suodatin kattaa FTDI-, CH340-, CP210x- ja PL2303-piirit.

**Laatuseula.** Seula on käytössä kaikilla lukulaitteilla, myös varmistetuilla, jokaisessa mittauksessa:
- Mittausta ei aloiteta eikä jatketa, ellei tiedonsiirto ole kunnossa (akun virtatietojen taajuus ja aukot, pakolliset tiedot, puskurin ylivuodot, rikkinäiset rivit, kyselyiden onnistumisosuus). Krediittejä ei veloiteta.
- Mittauksen aikana sovittimesta johtuva heikkous, joka jatkuu 45 sekuntia, keskeyttää mittauksen. Tulosta ei hyväksytä (järkevyystarkistus), raporttia ei rekisteröidä, ja krediitit palautetaan.
- Auton lepo tai katko (ei tietoja lainkaan) ei keskeytä: sen hoitaa mittauksen oma katkojen käsittely.
- Kyselyihin vastaavilla merkeillä harvat vastaukset voivat johtua autosta. Ne estävät aloituksen mutta eivät keskeytä käynnissä olevaa mittausta, koska energialaskurit siltaavat aukot.

**Rajat on tarkistettu oikeilla mittauksilla.** Seula ajettiin kaikkien saatavilla olevien oikeiden OBDLink EX -mittausten raakadatalle (Tesla Model 3 ja Hyundai Ioniq, mukana kaksi lähes neljän vuorokauden mittausta): seula ei olisi keskeyttänyt yhtäkään mittausta, ja aloitus olisi ollut sallittu yli 99 %:ssa ajasta. Teslan virtaviesti tuli EX:llä 3–5 kertaa sekunnissa, joten raja on 1 kertaa sekunnissa ja yksittäinen enintään noin 7 sekunnin aukko sallitaan.

**Testit.** Tunnistus 14 lukulaitetyypillä, Bluetooth-nimet, laatuseula ristiin kuudella alustalla (m3, sx, hkmc, leaf, meb, mg) ja seitsemällä lukulaiteprofiililla (varmistettu, hyvä kopio, harva, ylivuoto, rikkinäiset rivit, katkeileva, osittain vastaava), auton lepo, väylän kartoitus, aloituksen esto ilman krediittien varausta, mittauksen keskeytys ja raportin lukulaiterivi kolmella kielellä (tests/test_sovittimet.py). Sovittimen keskustelu ELM327-kopion ja vastaamattoman laitteen kanssa (tests/test_obdlink.py).

**Kehitysaineisto.** Jokaisesta oikean auton mittauksesta (myös estetystä ja keskeytetystä) tallennetaan lukulaitteen malli, tuki ja perhe, laatuseulan tila ja mittarit sekä estämisen tai keskeytyksen syy. Hallinnan Lukulaitteet-taulukko kokoaa ne lukulaitteittain ja merkeittäin.

## 3 b. Vaalea ja tumma tila (1.0.12)

Asetuksissa voi valita teeman: Järjestelmän mukaan, Vaalea tai Tumma. Löydös: Android-sovellus oli aina vaalea, koska WebView välittää sivulle tumman tilan vain sovelluksen teeman mukaan, ja teema oli aina vaalea. Korjattu: sovelluksella on tumma teema puhelimen tummaa tilaa varten, puhelin kertoo tilan sivulle myös sovelluksen ollessa auki, ja tila- ja navigointipalkki seuraavat valittua teemaa. Kaikki näkymät tarkistettiin automaattisesti kolmella kielellä, kahdella näytön leveydellä ja molemmissa tiloissa: tekstien kontrasti (WCAG AA) ja kääntämättömät tekstit. Vaalean tilan himmeän tekstin väriä tummennettiin, koska kontrasti jäi niukasti alle vaatimuksen.

## 3 c. Löydökset ja korjaukset (1.0.11)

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
- Varmistettu lukulaite on OBDLink EX. Muut lukulaitteet ovat kokeellisia, ja niiden käyttö on käyttäjän vastuulla. Pelkkää Bluetooth Low Energy -yhteyttä käyttäviä (esim. OBDLink CX) ja Wi-Fi-lukulaitteita ei tueta. Halvat ELM327-kopiot eivät yleensä läpäise laatuseulaa Teslassa.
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
| Heikko tai väärennetty lukulaite vääristää tuloksen. | Laatuseula jokaisessa mittauksessa ennen aloitusta ja koko mittauksen ajan. Heikolla datalla mittausta ei aloiteta, ja heikkenevä mittaus keskeytetään ennen tuloksen tekemistä. Lukulaite ja sen tuki näkyvät raportissa ja tarkistussivulla. |
| Kokeellinen lukulaite vahingoittaa autoa (esim. viallinen Konnwei KW902 -erä). | Käyttö on käyttäjän vastuulla (käyttöehdot ja vastuuhuomautus). Ohjeissa varoitetaan tunnetusta viallisesta erästä. AKVERI ei lähetä autolle muuta kuin lukukyselyitä. |
| akveri.fi ei vastaa. | Ajastettu käytettävyysvalvonta, palvelimen oma katkoilmoitus ja palvelimen automaattiset varmuuskopiot. Valmis mittaus rekisteröidään, kun yhteys palaa. |
| Ajastettu valvonta pysähtyy. | GitHub keskeyttää ajastetut ajot, jos repossa ei ole muutoksia 60 päivään. Ajon voi käynnistää uudelleen Actions-välilehdeltä. |

---

## 7. Avoimet toimet

- **Oikeiden autojen testaajat:** kokeellisille malleille mittauksia oikeilla autoilla, esimerkiksi sähköautoilijoiden yhdistysten kautta.
- **Julkaisut:** uusi versio julkaistaan Google Playssa vaiheittain, esimerkiksi ensin 20 %:lle käyttäjistä. Play Consolen Android vitals -näkymä käydään läpi jokaisen julkaisun jälkeen.
- **Kauppiastiedot:** kun AKVERI julkaistaan Y-tunnuksella, Google Play näyttää kauppiaan osoitteen ja puhelinnumeron julkisesti.
- **Juristi:** käyttöehdot, vastuunrajaus ja beta-vaiheen kehitystiedostojen käsittelyperuste (sopimus) tarkistetaan ennen maksullisen myynnin alkua.
- **Bluetooth-lukulaitteet oikealla autolla:** OBDLink MX+ tai LX mitataan oikeilla autoilla. Kun tuloksia on riittävästi, lukulaite merkitään hallinnassa varmistetuksi.
- **Käyttöehdot ja tietosuojaseloste:** jos tekstejä on muokattu hallinnassa, uudet kohdat lisätään niihin käsin. Hallinnan Yleiskatsaus kertoo, mistä teksteistä ne puuttuvat.
- **Ulkopuolinen valvonta:** akveri.fi:lle luodaan valvonta ulkopuoliseen palveluun (palvelin/README.md, Käytettävyysvalvonta), jotta katkosta tulee ilmoitus sen aikana.
- **Node.js:** palvelinkoneen Node 22 vaihdetaan uudempaan pitkäaikaistuettuun versioon ennen 30.4.2027. Vuoropiste ja AKVERI siirretään samalla kertaa.
- **Kirjastopäivitykset:** Androidin rakennustyökalujen, Google Play -ostokirjaston ja GitHub Actions -toimintojen isot versiovaihdot (Dependabot) testataan omassa haarassaan ennen käyttöönottoa.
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
