# AKVERI – mallien erityispiirteet ja tarkistuslista

Jokainen uusi merkki, malli, akku ja vuosimalli käydään läpi tämän listan mukaan ennen kuin se tulee sovellukseen. Lista kokoaa kehityksen aikana opitun: jokainen kohta on joko löytynyt oikeasta autosta, simuloinnista tai lähteistä. Tila: **OK** = toteutettu ja testattu, **Auto** = vaatii mittauksen oikealla autolla, **Avoin** = tekemättä.

Päivitetty versiossa 1.0.17.

---

## A. Jokaiselle mallille tarkistettavat asiat

| # | Asia | Miksi | Missä |
|---|---|---|---|
| A1 | Liitin ja välikaapeli (OBD jalkatilassa vai huoltoliitin) | Tesla: jalkatilan OBD-liitännässä ei ole akun tietoja ("väärä liitin") | alustamoduulin OHJE, etusivu |
| A2 | Akunhallinnan osoite, vastausosoite, 11- tai 29-bittinen väylä | MEB: yhdyskäytävä 710 on 11-bittinen 29-bittisellä väylällä | alustamoduuli (BMS, RX, PROTOKOLLA) |
| A3 | Kyselyt ja skaalaukset lähteestä, ei arvaamalla | arvatut arvot johtavat väärään tulokseen | alustamoduulin docstring, lähteet |
| A4 | Kennomäärä jokaisesta akkuvaihtoehdosta, ja sen tunnistus autosta | väärä akun koko valittuna (Kona-asetukset Ioniqissa, ID.7 valittuna 77 kWh) | profiles.json, app.mallitarkistus |
| A5 | Brutto- ja nettokapasiteetti lähteestä | kunto lasketaan bruttokapasiteetista | profiles.json viite_kwh, netto_kwh |
| A6 | Kemia (NMC, NCA, LFP, LMO) | LFP:n tasainen lepojännite: varaustilaa ei voi päätellä jännitteestä, kennoero on ominaisuus | profiles.json kemia |
| A7 | Kennojännitteiden tarkkuus (1 mV vai 20 mV) ja lukutapa (kenno, sivu, lohko) | Hyundai 20 mV: itsepurkaustesti ei mahdollinen; MG lohkoittain | RESOLUUTIO_MV, ITSEPURKAUS_OK, EI_TESTIT |
| A8 | Elinkaaren energialaskurit | Leaf ja MG ilman laskureita: tauko kapasiteettimittauksessa hylkää tuloksen | ELINKAARILASKURIT, varoitus taukoa painettaessa |
| A9 | Akunhallinnan kuntoarvion luotettavuus | Hyundai, Kia ja MG: arvio jumissa 100 %:ssa vuosia | SOH_JUMISSA_YLI, pikatarkastuksen esto |
| A10 | Varaustila: akunhallinnan vai näytön, ja sen käyttöalue | MG:n näyttöalue, MEB:n 0,4 %:n porras, ID.7:n heittely | alustamoduuli, varaustila.py |
| A11 | Vastaako auto sammutettuna, ja nukahtaminen | muut kuin Tesla vastaavat vain päällä; lepojakson lopussa auto käynnistetään | OHJE, PolledSource.hiljainen_s |
| A12 | 12 V:n akun kuormitus pitkissä mittauksissa | jatkuvat kyselyt voivat pitää ohjainlaitteet hereillä | PolledSource: yksi kysely minuutissa, kun auto ei vastaa |
| A13 | Valmistenumeron valmistajatunnus (WMI) ja vuosimerkki | ID. Buzz (WV1/WV2), eurooppalainen Leaf (ei vuosimerkkiä) | vin.py |
| A14 | Mittarilukema autosta | jos ei saada, kysytään mittauksen lopussa | alustamoduuli, recorder |
| A15 | Virran suunta | Leaf: suunta varmistetaan varaustilan muutoksesta | alustamoduuli |
| A16 | Ohjelmistopäivitysten muutokset | MY2027 ID.7:n varaustila poikkeaa vanhoilla kyselyillä | varaustilan tarkistus, kokemukset |
| A17 | Murtohälytin tai muu auton reaktio lukulaitteeseen | MG: hälytin voi laueta lukittuna | ohje |
| A18 | Markkina-alueen erot (EU, US, Kiina) | eri akut eri markkinoilla | profiles.json, mallitarkistus |
| A19 | Lukulaitteen sopivuus (CAN FD, 29-bittinen, monikehyksiset vastaukset) | halvat kopiot eivät läpäise laatuseulaa | laatu.py, sovittimet.py |
| A20 | Simulaattoritapaus ja testit kaikille mittaustyypeille | regressiot | simulator.py, tests |
| A21 | Tekstit kolmella kielellä, ei Tesla-tekstejä muille merkeille | käyttäjäpalaute | docs.py, kielet |
| A22 | Kokeellinen tila, kunnes oikeita mittauksia on riittävästi | luotettavuus | profiles.json tuki, hallinta |

---

## B. Merkit ja mallit

### Tesla (kuuntelu, ei kyselyjä)
- A1: Model 3/Y 2019–2020 20-pinninen, 2021–2024 26-pinninen, uudistetut omat kaapelit; Model S/X omat. **OK**
- A5: Model S/X 2012–2021 ei ilmoita alkuperäistä kapasiteettia, syötetään käsin. **OK**
- A6: LFP (Shanghai, Berliini BYD) ja NMC/NCA tunnistus VIN:stä ja kennomäärästä (106 LFP). **OK**
- Cybertruck ja 4680: kennomäärä ei tiedossa. **Avoin** (ei tuettu / kokeellinen).

### Hyundai ja Kia (hkmc)
- A9: kuntoarvio jumissa 100 %:ssa: pikatarkastus ja pika-ajotesti estetty, kunto mitataan. **OK**
- A7: 20 mV: itsepurkaustesti estetty. **OK**
- A4: Kona-asetukset Ioniq Electricissä → kennomäärä korjataan; E-GMP kaikki kuusi sivua kysytään (1.0.17). **OK**
- Kia Niro EV (SG2, 2022–): 96 kennoa, sama kyselyperhe kuin e-Niro. **Auto**
- Ioniq 5 / EV6 63 kWh (144), Ioniq 6 63/84 kWh. **Auto**
- Kona Electric 2. sukupolvi (2023–), Kia EV3, EV9, Inster, PV5 (E-GMP.S, 400 V): kyselyt ja kennomäärät ei varmoja. **Avoin**

### Nissan Leaf
- A8: ei energialaskureita. **OK**
- A15: virran suunta varmistetaan. **OK**
- A13: eurooppalaisessa VIN:ssä ei vuosimerkkiä. **OK**
- Uusi Leaf (2026–, eri alusta). **Avoin**
- Ariya (63/87 kWh, oma alusta): toteutettu 1.0.17 (herätyksen jälkeiset vastaukset hylätään, kuntoarvio ikälaskettu, ei energialaskureita, koko energiasta). **Auto**

### Volkswagen-konsernin MEB
- A2: 29-bittinen, yhdyskäytävä 11-bittinen. **OK**
- A4: kaikki 108 kennopaikkaa kysytään, kennomäärä 84/96/104/108 luetaan autosta, akun koko korjataan energiasisällön ja kuntoprosentin avulla. **OK**
- Akut 45, 52, 58, 59, 77, 79, 86 kWh ja Elroqin LFP. **OK** (luvut lähteistä), **Auto** (59, 79, 86, LFP)
- A13: ID. Buzz WV1/WV2. **OK**
- A16: MY2027 ID.7 varaustila. Varaustilan tarkistus pysäyttää. **Auto**
- Kuntoarvio 2250CE vain uudemmissa ohjelmistoissa, muuten energiasisältö 2AB2. **OK**

### MG (SAIC)
- A7: kennot lohkoittain, itsepurkaus estetty. **OK**
- A8: ei energialaskureita. **OK**
- A9: kuntoarvio jumissa 100 %:ssa. **OK**
- A17: murtohälytin. Ohjeessa (1.0.17). **OK**
- Marvel R (70 kWh), MG4 2025– ja muut uudet. **Avoin**

### Stellantis e-CMP (Peugeot, Opel, Citroën, DS)
- Valmisteltu kehityshaaraan (osoitteet 6B4/694, kaikki 108 kennoa yhdellä kyselyllä, kunto voi olla yli 100 %, ei energialaskureita). Virran skaalaus ja etumerkki epävarmoja, diagnostiikkaväylä nastoissa 3 ja 8. **Avoin** (ei toteuteta arvaamalla)

---

## C. Koko järjestelmän yhteiset asiat

| Asia | Tila |
|---|---|
| Väärä akun koko valittu → korjataan autosta tai mittausta ei aloiteta | OK (1.0.17) |
| Varaustila ei vastaa kennojännitteitä → ei tulosta, ei veloitusta | OK (1.0.17) |
| Auto sammutettu → harvennetut kyselyt (12 V) | OK (1.0.17) |
| Puhelimen akunsäästö, uudelleenkäynnistys, keskeytyneen mittauksen ilmoitus | OK (1.0.14) |
| Puhelimen akku alle 20 % ilman latausta → hälytys | OK (1.0.14) |
| Lukulaitteen laatuseula ennen mittausta ja sen aikana | OK (1.0.12) |
| Kahden auton vuorottelu: valmistenumero luetaan uudelleen katkon jälkeen | OK |
| Kylmä tai kuuma akku: lämpötila näkyy mittausolosuhteissa ohjeineen, ja suositusalueen ulkopuolinen lämpötila kerrotaan raportissa | OK |
| Latausaseman keskeyttämä lataus kapasiteettimittauksessa | OK (häiriömatriisi) |
| Automaattinen alustan, merkin ja akun koon tunnistus | OK (1.0.17) |
| Itsepurkaustestin 1 mV:n portaat: seisonta vähintään 12 h, yhden portaan muutos ei ole vuoto | OK (1.0.18) |
| Lämpötila-anturien määrä ja kennolämpötilat raportissa (MEB 1EAE–) | Avoin (kartoitus kerää aineiston) |

---

## D. Huomioloki

Jokainen kehityksen aikana tehty huomio kirjataan tähän heti: käyttäjän ilmoitus, testi, oikea auto tai oma löydös. Kohta suljetaan vasta, kun se on tehty ja testattu. Samantyyppiset tapaukset haetaan koko sovelluksesta, ja hakualue kirjataan.

| # | Pvm | Huomio | Lähde | Tehty | Testi | Samantyyppiset haettu | Tila |
|---|---|---|---|---|---|---|---|
| 1 | 29.12. | ID.7 ei tuettu (beta-ilmoittautuja) | Käyttäjä | 86 kWh -profiili, 104 kennoa | test_id7_ja_varaustila | kaikki MEB-akut ja -merkit, vuosimallit 2027 asti | OK 1.0.17 |
| 2 | 29.12. | Väärä akun koko valittuna ei näkynyt (MEB kysyi vain valitun määrän kennoja) | Oma | kaikki 108 kennoa, korjaus autosta | test_id7_ja_varaustila | E-GMP (kuusi sivua), Hyundai Kona-ryhmä (ei erotettavissa: 96/98) | OK 1.0.17 |
| 3 | 29.12. | MY2027 ID.7:n varaustila poikkeaa vanhoilla kyselyillä | Lähde (ABRP) | varaustilan tarkistus | test_id7_ja_varaustila | kaikki kyselymerkit (ei LFP, ei Tesla) | OK 1.0.17 |
| 4 | 29.12. | ID. Buzzin valmistenumero (WV1/WV2) ei tunnistunut | Oma | lisätty | test_valmistenumero | Tavascan (VSS), Elroq (TMB) tarkistettu | OK 1.0.17 |
| 5 | 29.12. | Sammutetulta autolta kysyttiin jatkuvasti (12 V:n akku) | Oma | yksi kysely minuutissa | test_kyselylukija | kaikki kyselymerkit (yhteinen lukija) | OK 1.0.17 |
| 6 | 29.12. | MG:n murtohälytin lukulaitteen kanssa | Lähde (omistajat) | ohje | – | muista merkeistä ei raportteja | OK 1.0.17 |
| 7 | 29.12. | Itsepurkaustesti: 1 mV:n porras ≈ raja 8 tunnin testissä | Simulointi | 1 mV:n merkeillä seisonta vähintään 12 h, yhden portaan muutosta ei tulkita vuodoksi | test_autot_ja_kemiat (ID.3, ID.7, Leaf, Ariya) | MEB, Leaf, Ariya (1 mV); Tesla parempi tarkkuus; Hyundai ja MG testi estetty | 1.0.18 |
| 8 | 29.12. | Ariyan ja ID.7:n täysi akkutesti ylitti simuloinnin aikarajan | Testi | aikaraja akun koon mukaan | test_autot_ja_kemiat | kaikki laskurittomat (Leaf, MG, Ariya) | OK 1.0.17 |
| 9 | 29.12. | Tavaramerkkikappaleen käännös katkesi "ID. Buzz" -nimen kohdalta | Oma | koko kappale avaimeksi | käännöstarkistus | kaikki tekstit, joissa ID. Buzz | OK 1.0.17 |
| 10 | 30.12. | Automaattinen tunnistus voi tulkita tukemattoman saman merkin mallin (PV5, Marvel R) tuetuksi | Käyttäjä + oma | vahvistus ennen mittausta, tukematon malli estetään | test_tunnistus | kaikki alustat | 1.0.18 |
| 11 | 30.12. | Vaihtoehtojen nimet ("ID. Buzz") katkaisivat käännettävän lauseen | Oma | nimet erillään | test_tunnistus | kaikki viestit, joissa mallin nimi | 1.0.18 |
| 12 | 30.12. | e-CMP-, PV5- ja Marvel R -autoista ei kertynyt kehitysaineistoa | Käyttäjä | e-CMP-kartoituskysely, näytevastaukset kehitykseen (ei valmistenumeroa) | test_tunnistus | – | 1.0.18 |
| 13 | 30.12. | Tunnistus (25 s) ei saa jäädyttää sovellusta | Oma | tila-kysely ei odota yhdistämistä, Bluetoothille tauko ennen uudelleenavausta | koodikatselmus | – | 1.0.18 |
| 14 | 29.12. | Hyundai Kona ja Kia e-Niro 39 kWh: kennomäärä ei mallipohjassa | Lähteet (327 V) | 90 sarjakennoa; luetaan autosta ja tarkistetaan akun jännitteestä | test_kaikki_mallit | Kona-ryhmä | OK (1.0.18) |
| 15 | 29.12. | e-CMP: virran skaalaus ja etumerkki epävarmoja, väylä nastoissa 3 ja 8 | Lähteet | ei toteutettu | – | – | Avoin, odottaa kartoitusaineistoa |
| 16 | 29.12. | MG Marvel R ja Kia PV5: ei julkisia kyselytietoja | Lähteet | mainittu tukemattomina | – | – | Avoin, odottaa kartoitusaineistoa |
| 17 | 30.12. | 1.0.17:ssä vain edustajamallit simuloitiin, ei jokaista 81 mallipohjaa | Käyttäjä | uusi testi jokaiselle mallipohjalle: valmistenumero joka vuosimallilla, luku, kennot, väärät valinnat; CI:hin | test_kaikki_mallit | kaikki merkit | 1.0.18 |
| 18 | 30.12. | 96-kennoinen Ioniq Electric Kona 64 -asetuksilla jäi odottamaan kahta kennoa, joita ei ole | test_kaikki_mallit | lisäkennot korjataan, jos auto ei ilmoita niitä kahdella tilasivulla | test_kaikki_mallit | Kona, e-Niro, e-Soul | 1.0.18 |
| 19 | 30.12. | 98-kennoinen Kona Ioniq-asetuksilla: kaksi kennoa jäi lukematta ja akun koko väärä | test_kaikki_mallit | kennomäärä akun jännitteestä (todellisissa Ioniq 38-, ID.3- ja Model 3 -mittauksissa 0,4 kennon tarkkuus) | test_kaikki_mallit | kaikki kyselymerkit paitsi MG | 1.0.18 |
| 20 | 30.12. | Auto, joka ei vastaa valitun mallin kaikkiin kennosivuihin, jäi odottamaan kennoja | test_kaikki_mallit | puuttuvat sivut tulkitaan tyhjiksi, kun muut sivut on luettu moneen kertaan | test_kaikki_mallit | Hyundai ja Kia | 1.0.18 |
| 21 | 30.12. | Valmistenumeron tunnukset WA1 (Audi Q4 e-tron) ja KM8 (Hyundai, Yhdysvallat) puuttuivat | Oma | lisätty | test_valmistenumero | Audi, Hyundai | 1.0.18 |
| 22 | 30.12. | Itsepurkaustestin vähimmäiskesto vain kolmessa moduulissa | Käyttäjä | yhteinen sääntö kaikille merkeille tarkkuuden mukaan (Tesla 0,1–0,3 mV: ei vähimmäiskestoa) | test_kaikki_mallit | kaikki merkit | 1.0.18 |
| 23 | 30.12. | Epäselvässä akun koossa käyttäjän piti katkaista yhteys ja valita auto uudelleen | Oma (käytettävyys) | vaihtoehdot painikkeina; vain tarjotut vaihtoehdot kelpaavat, valinta päivittää tallennetun auton | test_id7_ja_varaustila | kaikki kyselymerkit | 1.0.18 |
| 24 | 30.12. | Mallin vaihtuessa varaustilan vertailu jatkui vanhan akkukemian tiedoilla | Koodikatselmus | vertailu alkaa alusta mallin vaihtuessa | test_kaikki_mallit | kaikki kyselymerkit | 1.0.18 |
| 25 | 30.12. | Jännitteestä laskettu kennomäärä tai kemian ristiriita voisi estää mittauksen merkillä, jolta todellinen mittaus puuttuu (Leaf, Ariya) | Oma (riski) | havainto huomioidaan vain, jos jokin saman merkin malli sopii siihen; muuten mittausta ei estetä | test_kaikki_mallit | kaikki kyselymerkit | 1.0.18 |
| 26 | 30.12. | Model 3 NMC -akusta (LG, Shanghai) ei ollut esittelyautoa eikä täyttä testisarjaa | Käyttäjä | esittelyauto m3-nmc, täysi testisarja ja häiriömatriisi CI:ssä; pikatarkastus jokaisella Tesla-mallipohjalla | test_autot_ja_kemiat, test_kaikki_mallit | Tesla NCA/NMC/LFP | 1.0.18 |
| 27 | 30.12. | Krediittitestin tulos riippui testien ajojärjestyksestä (palvelimen osoite) | Oma | testin valepalvelin lukee polun osoitteesta riippumatta | yksikkötestit CI:n järjestyksessä | – | 1.0.18 |
| 28 | 30.12. | Merkeillä estetyt testit piilotetaan testilistasta ilman selitystä | Käyttäjä | seuraavaan versioon: testilistaan lyhyt selitys (auton lähettämä akunhallinnan tieto ei ole riittävän luotettava tähän testiin, kunto mitataan toisella testillä); syyt löytyvät jo EI_TESTIT-teksteistä | – | Hyundai/Kia, MG, Tesla LFP ym. | **Avoin, 1.0.19** |
