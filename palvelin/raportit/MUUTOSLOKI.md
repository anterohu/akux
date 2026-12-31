# AKVERI – muutosloki (sisäinen)

Yksityiskohtainen muutosloki ylläpitoa varten. Tämä on sisäinen asiakirja, joka näkyy vain akveri.fi:n hallinnan Latauksissa. Verkkosivuilla on lyhyt yleiskuvaus muutoksista.

## 1.0.20 (31.12.2026)

- **MG Marvel R 70 kWh (2021–2025) kokeellisena:** beta-testaajan kartoituksen perusteella. Akunhallinta 7E5, samat kyselyt ja skaalaukset kuin MG ZS EV:llä, 12 lohkoa. Testattu kartoituksen oikeilla vastauksilla.
- **Kaikki data kehitykseen:** jokaisessa kokemuksessa aika (minuutti) ja auton pseudonyymi tunniste (tiiviste valmistenumerosta); palvelin liittää riviin sovelluksen tilin. Väylän kartoitus tallentuu. Tunnistus kirjaa lukulaitteen virheen, yhteystavan ja nimen, kun lukulaite ei avaa yhteyttä, ja käyttäjä saa oikean viestin. Kartoituksen vastaukset tallentuvat 512 tavuun asti (aiemmin 64).
- **Keskeytyneet mittaukset ja avoimet testiluvat:** mittauksen alku, tauko ja jatko kirjataan kehitykseen heti, vaikka mittaus ei koskaan valmistuisi. Jos sovellus suljettiin kesken mittauksen, se peruu seuraavalla käynnistyksellä maksuttoman ja testitilin luvan (maksullisen perumisaikana, muuten lähtee automaattinen hyvityspyyntö ylläpidolle) ja lähettää keskeytyksen tiedot. Kirjaus myös, kun mittaus ei käynnisty, testilupaa ei saada, akunhallinnan kuntolukema on jumissa, jatko estetään, auto on väärä tai kesken jäänyt mittaus hylätään. Keskeytyneen mittauksen tiedosto lähtee samalla ehdolla kuin valmiin (beta, testitili tai suostumus); aiemmin vain beta-luvalla.
- **Korjaus kehitysdataan:** kun auto ei vastannut, Hyundain, Kian ja muiden kyselyihin perustuvien merkkien rivillä näkyivät Teslan viestit ja valitun mallin kennomäärä autosta luettuna. Nyt rivillä ovat alustan omat kyselyt, autosta luetut kennot vain, jos auto lähetti niitä, sekä valitun mallin merkki ja malli.
- **Ilmoitukset keskeytyksestä:** sovellus kertoo, että keskeytyneen mittauksen testilupa perutaan tai krediiteistä lähetetään hyvityspyyntö ja että keskeytyksen tiedot lähetetään kehitykseen. Suostumusteksti ja tietosuojaseloste kattavat nyt myös keskeytyneet mittaukset sekä mittauksen aloituksen, tauon ja jatkon (fi/en/sv).
- **Merkkikohtaiset tekstit:** analyysin tekstit puhuivat Teslan akunhallinnasta myös muiden merkkien raporteissa. Nyt teksti käyttää auton omaa merkkiä. Lisäksi pika-ajotestin puuttuneet käännökset on lisätty ja ruotsin genetiivi korjattu (MG:s, BYD:s).
- **Kaikki merkit samanarvoisina:** Tunnista auto automaattisesti tunnistaa nyt myös Teslan (kuuntelee ensin, lähettääkö auto akun tiedot itse, eikä lähetä autolle mitään), ja Tesla on Auto-luettelossa merkkinä muiden joukossa aakkosjärjestyksessä.
- **Hallinta:** Tilit-näkymässä viimeisin käyttöpäivä, versio, käyttökerrat ja autojen määrä. Kehitys-näkymässä viimeisimmät käyttökerrat. Beta-testaajan lisäys käsin. Ohjeviestissä kappale auton kartoituksesta (fi/en/sv); muokattu vanha teksti siirretään kerran talteen.
- **Yrityksen tiedot näkyvät myös ilman JavaScriptiä:** palvelin kirjoittaa nimen, Y-tunnuksen, osoitteen ja sähköpostin sivuihin ennen lähettämistä. Aiemmin hakukoneet ja tarkastustyökalut näkivät oletustekstin [yrityksen nimi].
- **Tietosuojaseloste ja sovelluksen tekstit** päivitetty: käyttökerrat liitetään tiliin, aikaan ja auton tunnisteeseen (fi/en/sv). Ehtojen voimassaolopäivä päivitetään julkaisupäivään.

## 1.0.19

- **Uudet mallit kokeellisina:** Hyundai Kona Electric 2023– (48,4 ja 65,4 kWh), Ioniq 9 (110,3), Inster (42 ja 49), Kia EV3 ja EV4 (58,3 ja 81,4), EV5 (81,4), EV9 (76,1 ja 99,8), PV5 (51,5 ja 71,2), Genesis GV60, Electrified GV70 ja G80. Kyselyt samat kuin E-GMP:ssä; kennomäärät tallennetuista oikeista vastauksista tai autosta. Haamutavu (Ioniq 9) ja nollasivut (Kona 2023–) suodatetaan.
- **Stellantis e-CMP:** Peugeot, Opel, Citroën ja DS (50 ja 54 kWh). Akunhallinta 6B4/694, kaikki kennot yhdellä vastauksella 1 mV:n tarkkuudella, virran suunta opitaan varaustilasta, kunto voi olla yli 100 % (raportissa enintään 100 %). Akun koko kennomäärästä ja vuosimallista.
- **BYD e-Platform 3.0:** Atto 2, Atto 3 (myös EVO), Dolphin, Dolphin Surf, Seal, Seal U, Sealion 7. Akunhallinta 7E7/7EF, pieni tavujärjestys, kennot lohkoittain, kennomäärä jännitteestä levossa. Pikatarkastus, pika-ajo ja itsepurkaus estetty.
- **Bluetooth LE -lukulaitteet** Androidissa 12:sta alkaen (Veepeak BLE/BLE+, OBDLink CX, Lelink², iCar Pro BLE). Samat laatuvaatimukset kuin muilla.
- **Auton lisäys yhdistettäessä:** tallentamaton auto täytetään autosta luetuilla tiedoilla, ja mittaukseen pääsee heti.
- **Estettyjen testien selitys** testilistassa.
- **Yhteyskokemus** myös silloin, kun mittausta ei aloiteta; auto ja yhteystapa (USB, Bluetooth, Bluetooth LE) samassa rivissä. Lukijan laiteosoite poistetaan kehitystiedostosta.
- **Auton kartoitus** tukemattomille autoille: vain lukukyselyt (22, 01, 09 02), sallittujen lista, enintään 6 min ja kaksi ohjainlaitetta, käyttäjän antamat auton tiedot.
- **Akun koon tarkistus:** valmistenumeron vuosimalli rajaa saman kennomäärän akut; kennomäärältään tuntemattomat saman merkin akut tarjotaan vaihtoehtoina eikä mallia vaihdeta yksin kennomäärän perusteella.
- **Raportti:** lohkoittaiset kennoarvot yleistetty MG:stä kaikille lohkoittain ilmoittaville alustoille; uusien merkkien genetiivit.
- **Hallinta:** beta-testaajien rivilista, valinnat, suodatus, valittujen Play-vienti, odottavat testaajat, oma ja yhteinen viesti omalla kielellä, valmiit pohjat, testiviesti itselle; uusi oletusohjeviesti (1.0.18:n väliaikainen teksti tallessa). Tuetut mallit -raportti, tarkastusraportti ja tämä muutosloki Latauksissa.

## 1.0.18

Automaattisesti tunnistettu auto vahvistetaan ennen mittausta, eikä tukematonta saman merkin mallia tulkita tuetuksi. Tunnistus tallentaa kehitykseen myös tukemattomien autojen vastaukset uusien mallien tukea varten. Itsepurkaustesti kestää MEB-autoissa, Leafissa ja Ariyassa vähintään 12 tuntia, jotta vuoto erottuu mittaustarkkuuden pyöristyksestä. Kaikki tuetut mallit, vuosimallit ja akkukoot on käyty läpi erikseen. Akun kennomäärä tarkistetaan nyt myös akun jännitteestä, joten väärin valittu akun koko korjautuu eikä mittaus jää odottamaan kennoja, joita autossa ei ole. Jos akun koko ei selviä autosta, valitset sen suoraan vaihtoehdoista.

## 1.0.17

Tuki Volkswagen ID.7:lle ja ID. Buzzille (77, 79 ja 86 kWh), uusille MEB-akuille (59 ja 79 kWh), Škoda Elroqille, Cupra Tavascanille, Kia Niro EV:lle (2022–), Nissan Ariyalle sekä Ioniq 5:n, Ioniq 6:n ja EV6:n uusille akuille. Auton voi tunnistaa automaattisesti. Akun koko tarkistetaan autosta ja korjataan tarvittaessa ennen mittausta. Akunhallinnan varaustilaa verrataan kennojännitteisiin, eikä mittausta tehdä, jos ne eivät sovi yhteen. Kun auto on sammutettu, AKVERI kysyy tietoja vain kerran minuutissa, jotta 12 V:n akku ei kulu.

## 1.0.16

Beta-testaajaksi voi ilmoittautua omalla lomakkeella, ja tietosuojaselosteessa kerrotaan testaajien tietojen käytöstä. Käyttöehdoissa ja ohjeessa kerrotaan lukulaitteen hankinnasta. Matkan yksiköksi voi valita mailit. Lukulaitteen kytkentäohjeet koskevat kaikkia puhelimen liitäntöjä.

## 1.0.14

Beta-vaiheen raportit merkitään BETA-merkinnällä, ja beta-vaiheen mittauksista lähetetään kehitystiedosto ilman tunnistetietoja. Sovellus kertoo, jos mittaus pysähtyi sovelluksen sulkeutuessa, ja varoittaa, jos puhelin tai tietokone ei lataudu pitkän mittauksen aikana. Käyttöohjeeseen lisättiin osio laitteen käytöstä mittauksen aikana. Käyttöönottopäivä valitaan kalenterista, ja englanninkielisissä päiväyksissä kuukausi kirjoitetaan nimellä.

## 1.0.12

Lukulaitteet tunnistetaan niiden omista vastauksista, ja muut kuin varmistetut lukulaitteet voi ottaa kokeellisesti käyttöön. Tiedonsiirron laatu tarkistetaan jokaisessa mittauksessa ennen aloitusta ja koko mittauksen ajan. Lukulaite näkyy raportissa ja tarkistussivulla. Sovellukseen valittava vaalea tai tumma tila.

## 1.0.11

Rekisteröidyn raportin tunnistetiedot lukitaan, ja uudelleen lasketun raportin ensimmäinen tulos näkyy tarkistussivulla. Mallien tuki näytetään sovelluksessa, raportissa ja tarkistussivulla. Päivityskysely ja muistutus puhelimen virransäästöstä pitkissä mittauksissa. Yksityisen käytön valinta säilyy asetuksissa.

## 1.0.10

Katkojen ja taukojen käsittely kapasiteettimittauksessa tarkentui, ja kahden ristiriitaisen tuloksen yhdistäminen tiukentui.

## 1.0.9

Raportti ja tarkistussivu kertovat, onko kunto mitattu vai akunhallinnan arvio. Ajon jarrutus ei enää aloita latausvaihetta.
