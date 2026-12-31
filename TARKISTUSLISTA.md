# AKVERI – mallien erityispiirteet ja tarkistuslista

Jokainen uusi merkki, malli, akku ja vuosimalli käydään läpi tämän listan mukaan ennen kuin se tulee sovellukseen. Lista kokoaa kehityksen aikana opitun: jokainen kohta on joko löytynyt oikeasta autosta, simuloinnista tai lähteistä. Tila: **OK** = toteutettu ja testattu, **Auto** = vaatii mittauksen oikealla autolla, **Avoin** = tekemättä.

Päivitetty versiossa 1.0.17. Versio 1.0.19 (30.12.): uudet Hyundai-, Kia- ja Genesis-mallit sekä Stellantis e-CMP kokeellisina, ja kohta E (käänteinen tarkistuslista).

**Uutta autoa tai merkkiä lisättäessä aloitetaan kohdasta E**, ja sen jälkeen käydään läpi kohta A.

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
- Uudet mallit kehityshaarassa uudet-mallit (kokeellinen, kyselyryhmä egmp, kuusi kennosivua):
  - Kona Electric 2023– 65,4 kWh (96 kennoa) ja 48,4 kWh: **OK** tallennetuista vastauksista (OBDb). Sivut 4–6 vastaavat nollia → suodatetaan. **Auto**
  - Kia EV3 81,4 kWh (93 kennoa, 32+32+29), EV9 99,8 kWh (152), Ioniq 9 110,3 kWh (168): kennomäärä tallennetuista vastauksista. **Auto**
  - Ioniq 9: kennon 168 jälkeen ylimääräinen tavu 0x81 (2,58 V) → suodatetaan kennomäärän perusteella. **OK** (testi)
  - EV3 58,3, EV4, EV5, EV9 76,1, PV5 51,5/71,2, Kona 48,4, Inster 42/49, Genesis G80: kennomäärää ei tiedetä varmasti → luetaan autosta ja tarkistetaan akun jännitteestä; täytetavut ja poikkeavat arvot suodatetaan (yli 0,5 V muiden keskiarvosta). **Auto**
  - Genesis GV60, Electrified GV70: E-GMP, 192 kennoa. **Auto**
  - Virta + = purku (EV3, Kona SX2, Ioniq 9 tallennetuissa vastauksissa). **OK**
  - 0105-sivun tavut 28–29 × 2 Wh = jäljellä oleva energia uusissa malleissa: havaittu, ei käytetä ennen oikeaa mittausta. **Avoin**
  - PV5:n LFP-versio (43,3 kWh) mainittu lähteissä, ei mallipohjaa. **Avoin**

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
- Marvel R 70 kWh (2021–2025) kokeellisena 1.0.20: beta-testaajan kartoitus (30.12.2026, Marvel R 2022 Performance AWD, vLinker FS Bluetooth) osoitti, että akunhallinta 7E5 vastaa samoihin kyselyihin samoilla skaalauksilla kuin MG ZS EV (OVMS): jännite 364,75 V, virta 2,7 A, varaustila 61,5 % (näyttö 67 %), kennojen ääriarvot 3,813/3,791 V, lämpötila 4,5 °C, kuntoarvio 93,5 %. Testaajan lisätiedot 31.12.: Euroopassa varustetasot Luxury ja Performance, molemmissa sama 70 kWh NMC-akku; testiauto vuosimalli 2022, käyttöönotto 5/2023, Ruotsin markkina, 53 700 km (akunhallinnan kunto 93,5 % sopii tähän). 12 lohkoa (B001–B029, B0A3–B0CB), lohkojen ääriarvot täsmäävät akunhallinnan omiin 1 mV:n tarkkuudella; jännite / kennojännite ≈ 96 sarjakennoa. B0DB–B0DE toistivat samaa arvoa (ei lohkoja). **OK** (oikea data), **Auto** (mittaus, mittarilukema 7E3 22E101 ja näytön varaustilan alue varmistetaan toisella kartoituksella tai mittauksella)
- MG4 2025– ja muut uudet. **Avoin**

### Stellantis e-CMP (Peugeot, Opel, Citroën, DS)
- Kehityshaarassa uudet-mallit kokeellisena: osoitteet 6B4 → 694 (11-bittinen), jännite D815 /16, virta D816 (u32/64 − 1200, etumerkki opitaan varaustilasta kuten Leafissa), varaustila D410 /512, kunto D860 /16 (rajataan 100 %:iin), energia D865 /64, kennot D440 (120 paikkaa, 50 kWh: 108 kennoa, loput nollia), lämpötilat D817/D87D −40, mittarilukema D49C /1024. Lähteet: OBDb (Peugeot e-208, tallennetut vastaukset) ja WiCAN (Mokka-e). **OK** (simulointi), **Auto**
- 1 mV:n tarkkuus → itsepurkaustesti mahdollinen (12 h vähimmäisseisonta). Ei elinkaarilaskureita → tauko kapasiteettimittauksessa hylkää tuloksen. **OK**
- 54 kWh (2023–) kennomäärä ei tiedossa (luetaan autosta). Akunhallinnan väylän nastat (osa lähteistä mainitsee nastat 3 ja 8 jalkatilan liittimen vakionastojen 6 ja 14 sijaan) varmistetaan oikealla autolla. **Auto**

### BYD e-Platform 3.0 (Atto 2, Atto 3, Dolphin, Dolphin Surf, Seal, Seal U, Sealion 7)
- Kehityshaarassa kokeellisena. Lähde: OBDb BYD Atto 3, oikeista autoista tallennetut vastaukset 2022–2025. Akunhallinta 7E7 → 7EF (11-bittinen), arvot PIENESSÄ tavujärjestyksessä. **OK** (tallennetut vastaukset testissä), **Auto**
- Jännite 1 V:n tarkkuudella (0008), virta /10 − 500 A (+ = purku tallennetuissa vastauksissa, varmistetaan varaustilasta), varaustila 0,01 % (1FFC), kapasiteettiarvio Ah (1FFC) ja kapasiteetti Ah (1FFE), elinkaarilaskurit 1 Ah / 1 kWh, mittarilukema 01A6 (2025–). **OK**
- Kennot vain lohkoittain (lohkon matalin ja korkein, 6–13 lohkoa, määrä autosta) → itsepurkaus estetty, raportti lohkomuotoinen (sama kuin MG, yleistetty: polled.lohkoittain). **OK**
- Kuntoarvion merkitys varmistamatta → pikatarkastus ja pika-ajo estetty; kunto mitataan. **OK**
- LFP: varaustilaa ei jännitteestä; varaustilavahti ei käytössä. **OK**
- Kennomäärät valmistajan nimellisjännitteistä (3,2 V): Atto 3 60,48 = 126, Atto 3 EVO 74,8 = 156, Dolphin 44,9 = 104, Atto 2 64,8 = 112, Seal ja Sealion 7 82,5 = 172 (800 V), Seal U 71,8 = 132. Muut autosta. **OK** (lähteet), **Auto**
- Akun koko tarkistetaan autosta: sarjakennot akun jännitteestä ja lohkojen ääriarvojen keskiarvosta levossa (neljä samaa arviota). Saman kennomäärän eri mallit (Atto 2 45 / Dolphin 44,9, 104 kennoa) ja mallit, joiden kennomäärä luetaan autosta, tarjotaan vaihtoehtoina; vuosimalli rajaa. **OK** (simulointi), **Auto**
- Muiden mallien kuin Atto 3:n kyselyt oletetaan samoiksi (sama alusta). **Auto**
- Han ja Tang (vanhempi alusta) eivät ole mukana. **Avoin**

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
| Raportti mukautuu auton ominaisuuksiin: kennosivut vain kennojännitteitä ilmoittaville, lohkoittaiset arvot lohkoina (MG, BYD), estetyt testit selityksineen testilistassa | OK (kehityshaara) |
| Yhteyskokemus myös silloin, kun mittausta ei aloiteta tai auto ei vastaa | OK (kehityshaara) |
| Bluetooth LE -lukulaitteet Androidissa (Android 12+) | Kehityshaara, Kotlin-käännös ja oikea lukija varmistamatta |

---

## E. Käänteinen tarkistuslista: opitusta uuteen autoon

Uusi auto rakennetaan sen pohjalta, mitä on jo opittu. Jokainen kohta on tullut vastaan oikeassa autossa, simuloinnissa, lähteissä tai testeissä. Kohta käydään läpi jokaiselle merkille, mallille, akulle, kemialle, vuosimallille ja markkinalle ennen kuin malli lisätään, myös kokeellisena.

### E1. Lähteet ennen koodia
- Kyselyt ja skaalaukset otetaan vain lähteistä: oikeista autoista tallennetut vastaukset (OBDb), avoimet ohjelmistot (WiCAN, evDash), valmistajan tiedot. Lähde ja lisenssi kirjataan moduulin alkuun. Ei arvauksia.
- Ulkopuolinen koodi luetaan vain tietona, sitä ei suoriteta eikä kopioida (GPL).
- Jos lähde perustuu yhteen autoon, merkitään, mitkä kohdat ovat varmoja ja mitkä opitaan autosta (esim. virran etumerkki).
- Tallennetut vastaukset puretaan omalla jäsentimellä ja verrataan: kennomäärä, täytetavut, virran suunta, kuntoarvio.

### E2. Akku ja mallipohja
- Jokainen akkuvaihtoehto omaksi mallipohjaksi: brutto- ja nettokapasiteetti, kemia, nimellisjännite, kennomäärä (sarjaan), vuosimallit, markkina.
- Kennomäärä tarkistetaan nimellisjännitteestä (NMC ≈ 3,65–3,7 V/kenno, LFP ≈ 3,2 V/kenno). Jos ei tiedossa, se jätetään tyhjäksi ja luetaan autosta. Ei arvata.
- Akun lyhyt nimi (akku_lyhyt) tarkistetaan generoidusta Tuetut mallit -raportista (huomioloki 29).
- Sama malli eri markkinoilla tai eri toimittajalla (CATL, LG, SK, Samsung) = eri kemia tai kennomäärä mahdollinen.
- Takuu ja kuntoraja (takuu-kenttä) merkin mukaan.

### E3. Väylä ja yhteys
- Akunhallinnan osoite, vastausosoite, 11- vai 29-bittinen, CAN vai CAN FD, nastat.
- Yhdyskäytävä (MEB 710) ja vastausosoitteen suodatus (ATCRA) sekä vuonohjaus (ATFCSH).
- Pitkät monikehyksiset vastaukset (e-CMP 240 tavua, E-GMP sivut): lukulaitteen laatuseula.
- Vastaako auto sammutettuna, herääkö se kyselyyn (Ariya), ja herätyksen jälkeiset roskavastaukset.
- 12 V:n akun suojaus: harvennetut kyselyt, kun auto ei vastaa.
- Lukulaitteen yhteystapa: USB, perinteinen Bluetooth (paritus) vai Bluetooth Low Energy (ei paritusta, Android 12+, sarjapalvelu vaihtelee valmistajittain). Testaajien lukulaitteet kirjataan ja jokainen tyyppi tarkistetaan.
- Valmistenumeron vuosimalli erottaa saman kennomäärän akut eri sukupolvista.

### E4. Jokainen arvo
- Jännite, virta (skaalaus, etumerkki, nollakohta), varaustila (akunhallinnan vai näytön, porras), kunto, energia, lämpötilat, mittarilukema, valmistenumero.
- Kuntoarvio: voiko olla yli 100 % (e-CMP), onko jumissa 100 %:ssa (Hyundai, Kia, MG, uudet E-GMP-mallit), onko ikälaskettu (Ariya). Pikatarkastuksen esto tarvittaessa.
- Energiakenttä: onko se kaikissa sukupolvissa ja ohjelmistoversioissa (MEB 2250CE vain uusissa).
- Elinkaaren energialaskurit: jos ei ole, tauko kapasiteettimittauksessa estetään.
- Kennojännitteiden tarkkuus (0,1–1 mV vai 20 mV) → itsepurkaustesti ja kennoluokituksen raja.
- Lukutapa: kenno kerrallaan (MEB), sivuittain (Hyundai), lohkoittain (MG), kerralla (e-CMP).

### E5. Kennosivut ja täytetavut
- Sivujen määrä ja kennoja sivulla. Puuttuva sivu (NRC tai ei vastausta) tulkitaan tyhjäksi vasta, kun muut sivut on luettu moneen kertaan.
- Täytetavut ja nollat sivun lopussa (Kona SX2 sivut 4–6, e-CMP 120 paikkaa).
- Haamutavu kennojen jälkeen (Ioniq 9: 0x81 = 2,58 V kennon 168 jälkeen) → arvo, joka poikkeaa yli 0,5 V muista, hylätään, kun kennomäärä ei ole tiedossa.
- Kennomäärän korjaus autosta, ja jännitteestä laskettu tarkistus. Ristiriita: käyttäjä valitsee vaihtoehdoista.

### E6. Tunnistus
- Valmistenumeron valmistajatunnus (WMI) jokaiselle tehtaalle ja markkinalle, vuosimerkki (puuttuu joillain markkinoilla), mallikoodi.
- Alustan tunnistus kyselyillä (tunnistus.py): uusi alusta ei saa vastata toisen alustan kyselyyn väärin.
- Saman merkin tukematon malli ei saa tunnistua tuetuksi (huomioloki 10).
- Epäselvä akun koko → vaihtoehdot painikkeina.

### E7. Testit
- Mallipohjan testi jokaiselle profiilille (test_kaikki_mallit): valmistenumero joka vuosimallilla, luku, kennot, väärät valinnat, itsepurkauksen vähimmäiskesto.
- Simulaattori ja esittelyauto vähintään yhdelle mallille alustaa kohden, täysi testisarja (test_autot_ja_kemiat) ja häiriömatriisi.
- Moduulikohtainen testi tallennetuilla oikeilla vastauksilla, kun niitä on (test_ecmp, test_hkmc_uudet).
- Kaikki kemiat: NCA, NMC, LFP, LMO.
- CI:hin lisätään uudet testit (test_ci_kattavuus tarkistaa).

### E8. Tekstit ja raportit
- Ohje (docs.py) kolmella kielellä, ei kilpailijoiden nimiä, ei Tesla-tekstejä muille merkeille, Android-teksteissä ei tietokonetta.
- Tuetut mallit -raportti generoidaan (tools/tuetut_mallit.py) ja tarkistetaan rivi riviltä.
- Kokeellinen tila, kunnes oikeita mittauksia on kertynyt.

### E9. Skenaariot, joita ei ole vielä tullut vastaan (varaudutaan)
| Skenaario | Varautuminen |
|---|---|
| Ohjelmistopäivitys muuttaa skaalausta, sivujen määrää tai osoitetta | varaustilan ja jännitteen ristiintarkistus pysäyttää mittauksen; kokemukset kehitykseen |
| Akunhallinta vastaa NRC 0x78 (odota) pitkään tai NRC 0x22 tietyissä tiloissa (lataus, ajo) | kysely toistetaan, puuttuva sivu ei pysäytä mittausta |
| Kaksi akkupakettia tai rinnankytketyt moduulit (iso pakettiauto, 800 V jaettu kahteen 400 V:iin latauksessa) | kennomäärä jännitteestä ja akunhallinnalta, ristiriita käyttäjälle |
| Kennojännite ilmoitetaan eri resoluutiolla eri sivuilla | resoluutio moduulikohtainen, arvo tarkistetaan sallitulta alueelta |
| Virran etumerkki vaihtuu ohjelmistoversion mukaan | etumerkki opitaan varaustilan muutoksesta, kun lähde ei ole varma |
| Kuntoarvio yli 100 % tai laskee portaittain | rajataan 100 %:iin; jumissa olevaa ei käytetä kuntona |
| Varaustila näytön asteikolla (puskurit) | tarkistus kennojännitteestä, NMC; LFP:llä ei jännitteestä |
| Sinkki-, natriumioni- tai LMFP-kenno | ei tueta ennen kuin kemian lepojännitekäyrä on lähteistä |
| Auto herää ja nukahtaa kesken lepojakson, herätyksen roskavastaukset | ensimmäiset vastaukset hylätään, harvennus |
| Lukulaite katkaisee yli 8 kehyksen vastaukset | laatuseula, puuttuvat kennot → ei tulosta |
| Sama WMI ja mallikoodi useilla akuilla | akun koko autosta (energia, kennomäärä, jännite) |
| Diagnostiikkaliitin estetty (turvayhdyskäytävä, SGW) ajon aikana | ohje ja tunnistuksen virheilmoitus, mittaus ei ala |
| Murtohälytin, keskuslukitus tai lepotila reagoi lukulaitteeseen | merkkikohtainen ohje |
| Lämpötila-anturien määrä ja sijainti vaihtelee | vain akunhallinnan ilmoittamat lämpötilat |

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
| 15 | 29.12. | e-CMP: virran skaalaus ja etumerkki epävarmoja, väylä nastoissa 3 ja 8 | Lähteet | skaalaus tallennetuista vastauksista (OBDb), etumerkki opitaan autosta | test_ecmp | – | Kehityshaara uudet-mallit (kokeellinen) |
| 16 | 29.12. | MG Marvel R ja Kia PV5: ei julkisia kyselytietoja | Lähteet | PV5 kokeellisena E-GMP-kyselyillä (sama valmistajan kyselyperhe), kennomäärä autosta; Marvel R kokeellisena 1.0.20 beta-testaajan kartoituksen perusteella (rivi 47) | test_kaikki_mallit, test_marvel_r | – | PV5 1.0.19, Marvel R 1.0.20 |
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
| 28 | 30.12. | Merkeillä estetyt testit piilotetaan testilistasta ilman selitystä | Käyttäjä | testilistaan selitys piilotetuista testeistä (EI_TESTIT-tekstit) | Playwright-tarkistus (BYD) | kaikki alustat, joilla on estettyjä testejä | Kehityshaara (1.0.19) |
| 29 | 30.12. | Generoitu Tuetut mallit -raportti paljasti väärän akun lyhyen nimen viidessä mallipohjassa (Niro EV 64,8, Ioniq 5/6 ja EV6 63,0, Ioniq 6 84,0) | Oma (raportti) | korjattu | test_tuetut_mallit | kaikki 107 mallipohjaa | Kehityshaara |
| 30 | 30.12. | Ioniq 9:n kennosivulla haamutavu 0x81 (2,58 V) kennon 168 jälkeen | Lähde (OBDb) | kennomäärä mallipohjassa; tuntemattomalla kennomäärällä poikkeava arvo hylätään | test_hkmc_uudet | kaikki egmp-ryhmän mallit | Kehityshaara |
| 31 | 30.12. | Kona SX2 vastaa kaikkiin kuuteen sivuun, sivut 4–6 nollia | Lähde (OBDb) | nollat hylätään (sallittu alue 100–225) | test_hkmc_uudet | EV3 (29 kennoa sivulla 3), EV9, Ioniq 9 | Kehityshaara |
| 32 | 30.12. | Uudet Hyundai-, Kia- ja Genesis-mallit sekä e-CMP lisätty kokeellisina (26 mallipohjaa) | Käyttäjä | mallipohjat, valmistenumerot, e-CMP-moduuli, simulaattori, esittelyautot EV9, EV3 ja e-208 | test_kaikki_mallit, test_ecmp, test_kennokeruu, test_lepo_puuttuvat | kaikki merkit | Kehityshaara |
| 33 | 30.12. | Tuetut mallit ja rajoitukset -raportti hallinnan latauksiin palvelinpaketin kautta (ei verkkosivuille) | Käyttäjä | raportit-kansio, kirjautuminen vaaditaan | palvelin.test.js | tarkastusraportti samaan | Kehityshaara |
| 34 | 30.12. | Uudet E-GMP-mallit ilmoittavat kuntoarvion 100 % (tallennetut vastaukset) | Lähde (OBDb) | pikatarkastus estetty kuten muilla Hyundai- ja Kia-malleilla | test_kaikki_mallit | Genesis | Kehityshaara |
| 35 | 30.12. | Hallinnasta pitää voida lähettää oma viesti kenelle tahansa beta-testaajalle, vaikka keskustelu jatkuisi Gmailissa | Käyttäjä | oma viesti kortilta kenelle tahansa, yhteinen viesti valituille, pohjat fi/en/sv, testiviesti itselle | palvelin.test.js, Playwright | kaikki testaajan tilat (yhteisestä viestistä lopettaneet pois) | Kehityshaara (1.0.19) |
| 36 | 30.12. | Veepeak-lukija ei yhdisty (Ariya-testaaja; Car Scanner yhdistää). Sovellus tukee vain parittuja perinteisiä Bluetooth-lukijoita (SPP); Veepeak OBDCheck BLE/BLE+ on pelkkä Bluetooth Low Energy, jota ei voi parittaa puhelimen asetuksista. Myös ID.7-testaajalla BLE+ | Käyttäjä (ongelmailmoitus) | Android: BLE-haku (Android 12+, lupa ilman sijaintia), yhteys tunnettujen sarjapalvelujen (FFF0, FFE0, 18F0, E7810A71) tai ominaisuuksien perusteella, MTU 247, kirjoitus paloissa; ohje ja sivusto fi/en/sv | test_sovittimet (lista ja suodatus); Kotlin-käännös ja oikea lukija varmistamatta | kaikki BLE-lukijat (Veepeak BLE/BLE+, OBDLink CX, Lelink², Vgate iCar Pro BLE, vLinker BLE-tilassa); Windows ei tue | Kehityshaara (kokeellinen) |
| 37 | 30.12. | e-CMP: täyden akun energia (jäljellä / varaustila) jäi tallennetussa aineistossa selvästi kuntoarviota pienemmäksi → akun koon tunnistus olisi voinut erehtyä; 54 kWh valittuna kennomäärää ei käytetty tunnistukseen | test_kaikki_mallit | arvo vain kehitysaineistoon; koko kennomäärästä ja vuosimallista; kennomäärä asetetaan autosta | test_ecmp, test_kaikki_mallit | kaikki alustat, joissa energia lasketaan varaustilasta (Ariya: suhde bruttoon tunnettu) | Kehityshaara |
| 38 | 30.12. | 88-kennoinen uusi Kona 48,4 kWh väärin valittuna vaihtui Ioniq Electric 38,3:ksi (sama kennomäärä, eri vuosimallit) | test_kaikki_mallit | valmistenumeron vuosimalli rajaa ehdokkaat; jos mikään ei sovi, vuosimalliin sopivat autosta luettavat akut | test_kaikki_mallit | kaikki kyselymerkit, joissa sama kennomäärä eri sukupolvissa | Kehityshaara |
| 39 | 30.12. | BYD lisätty kokeellisena (13 mallipohjaa, kaikki Euroopassa myytävät e-Platform 3.0 -mallit ja akut) | Käyttäjä | byd.py, simulaattori, esittelyauto, tunnistus viimeisenä (7E7 on muidenkin merkkien osoite) | test_byd, test_autot_ja_kemiat atto3-60, test_kaikki_mallit | MG-kohtaiset lohkotarkistukset yleistetty kaikille lohkoittaisille alustoille (raportti, analyysi, kennomäärä jännitteestä) | Kehityshaara |
| 40 | 30.12. | Uusien merkkien genetiivit puuttuivat raporttiteksteistä (Genesis, Peugeot, Opel, Citroën, DS, BYD) | Oma | lisätty analyysiin ja käännöksiin | käännöstarkistus | kaikki merkit | Kehityshaara |
| 41 | 30.12. | Muut Suomessa yleiset merkit (Volvo XC40/C40, Polestar 2, Mach-E, bZ4X, Zoe, Megane, e-Up, EX30, EQA, i4): aineisto löytyy (OBDb) | Käyttäjä | muistiin, tehdään myöhemmin | – | – | Avoin |
| 42 | 30.12. | BYD:n väärin valittu akun koko ei korjautunut (kennot vain lohkoittain) | test_kaikki_mallit | kennomäärä jännitteestä ja lohkojen keskiarvosta levossa | test_kaikki_mallit (byd) | – | Kehityshaara |
| 43 | 30.12. | Kennomäärän perusteella malli olisi voinut vaihtua saman merkin toiseen malliin (Atto 2 → Dolphin), vaikka autosta luettavan kennomäärän malleja oli tarjolla | test_kaikki_mallit | kennomäärältään tuntemattomat saman merkin akut tarjotaan vaihtoehtoina | test_kaikki_mallit (kaikki vaarin_valittu) | kaikki kyselymerkit | Kehityshaara |
| 44 | 30.12. | Tuntemattoman auton aktiivinen kartoitus kehitystä varten (vain lukukyselyt: 22, 01, 09 02; sallittujen lista, aikaraja 6 min, kaksi ohjainlaitetta, tunnistetiedot eivät tallennu) ja käyttäjän antamat auton tiedot | Käyttäjä | kartoitus.py, sovellus, palvelin, tietosuojaseloste, ohje | test_kartoitus, palvelin.test.js | – | Kehityshaara (oikealla autolla testaamatta) |
| 45 | 30.12. | Kehitysaineistoon auto ja yhteystapa (USB, Bluetooth, Bluetooth LE) samaan riviin; lukijan laiteosoite poistetaan kehitystiedostosta | Käyttäjä | kokemukset, hallinnan lukijataulukko | test_sovittimet | kaikki kokemukset | Kehityshaara |
| 46 | 30.12. | Sovelluksen suojaus: Android-koodi sekoitetaan (R8), Python käännettynä (.pyc), käyttöehtoihin takaisinmallinnuksen kielto | Käyttäjä | proguard-rules.pro (oma koodi ja Python-silta säilytetään), build.gradle, ehdot fi/en/sv | CI:n Android-käännös (ei tässä ympäristössä) | – | 1.0.19 |
| 47 | 30.12. | MG Marvel R: ensimmäinen oikea data tuli beta-testaajan kartoituksesta | Kehitysnippu (kartoitus) | kyselyryhmä mg-marvel (7E5, 12 lohkoa), profiili mg-marvel-r-70, tunnistuksen ehdokkaaksi, ohje fi/en/sv, etusivun merkkilista | test_marvel_r (kartoituksen vastaukset sellaisinaan) | MG ZS EV / MG5 (sama osoite 7E5) | 1.0.20 |
| 48 | 30.12. | 1.0.18-testaajien viisi epäonnistunutta tunnistusta olivat tyhjiä: syy "Autoa ei tunnistettu", vaikka lukulaite ei avannut yhteyttä; ei lukulaitetta, yhteystapaa eikä aikaa | Kehitysnippu | tunnistus kirjaa lukulaitteen virheen, portin yhteystavan ja nimen (laiteosoite poistettuna); käyttäjälle oikea viesti "Lukulaitteeseen ei saatu yhteyttä" | test_kaikki_data | yhteyskokemus (myös lukulaite ilman yhteyttä), kartoitus | 1.0.20 |
| 49 | 30.12. | Kartoituksen pitkät vastaukset (400 tavua) katkesivat 64 tavuun | Kehitysnippu (Marvel R) | näytteet 512 tavuun asti sovelluksessa ja palvelimella, kokemuksen kokoraja 2 Mt | test_kaikki_data, palvelin.test.js | tunnistuksen näytteet | 1.0.20 |
| 50 | 30.12. | Kaikki data kehittäjälle: jokainen käyttökerta riviksi, rivit yhdistettävissä tiliin ja autoon | Käyttäjä | aika (minuutti), auton pseudonyymi tunniste (tiiviste valmistenumerosta), tili palvelimella; väylän kartoitus talteen; Tilit-näkymään viimeisin käyttö, versio ja käyttökerrat; Kehitys-näkymään viimeisimmät käyttökerrat; tietosuojaseloste ja sovelluksen tekstit fi/en/sv | test_kaikki_data, palvelin.test.js | kaikki kokemustyypit | 1.0.20 |
| 51 | 30.12. | Beta-testaajan lisäys käsin hallinnassa; ohjeviestiin kappale auton kartoituksesta (fi/en/sv), muokattu vanha teksti siirretään kerran talteen | Käyttäjä | testaajat.js, hallinta | palvelin.test.js | – | 1.0.20 |
| 52 | 31.12. | Testaajan tekoälytarkastus näki sivuilla [yrityksen nimi] ja [Y-tunnus]: yhteystiedot täytettiin vain selaimessa JavaScriptillä, joten hakukoneet, Googlen tarkastajat ja tekoälytyökalut näkivät oletustekstin. Rekisterinpitäjän ja palveluntarjoajan tiedot ovat lakisääteisiä | Beta-testaajan palaute | palvelin kirjoittaa yhteystiedot kaikkiin julkisiin sivuihin ennen lähettämistä (puuttuva tieto: oletusteksti jää ja rivi piilotetaan kuten selaimessa) | palvelin.test.js | kaikki julkiset sivut fi/en/sv | 1.0.20 |
| 53 | 31.12. | Tietosuojatarkistus: 1.0.20:n käyttökerrat (tili, auton tunniste, aika) eivät olleet mukana tilin tietojen viennissä eivätkä poistuneet tilin poistossa | Käyttäjän kysymys | vienti sisältää käyttökerrat; tilin poisto poistaa riveiltä tilin, auton tunnisteen, tarkan ajan ja kartoituksen vapaan tekstin (rivi jää nimettömäksi kehitysaineistoksi) | palvelin.test.js | sovelluksen Lataa tietoni ja Poista tili (sama toiminto) | 1.0.20 |
| 54 | 31.12. | Hallinnassa 4 avointa testilupaa, joista ei tullut tietoja: sovellus suljettiin kesken mittauksen, ja käynnistys merkitsi mittauksen keskeytyneeksi perumatta lupaa ja lähettämättä mitään. Keskeytyksistä ei muutenkaan tullut kokemusriviä, eikä mittauksen alkua kirjattu | Hallinnan yhteenveto | käynnistys peruu luvan ja lähettää kokemuksen ja tiedoston; alku, tauko ja jatko kirjataan; kirjaus myös käynnistyksen epäonnistumisesta, luvan puuttumisesta, jumissa olevasta kuntolukemasta, estetystä jatkosta, väärästä autosta ja hylätystä kesken jääneestä; keskeytyneen tiedosto samalla ehdolla kuin valmiin; hallinta näyttää yli vuorokauden avoinna olleet luvat | test_kaikki_data.py, palvelin.test.js | kaikki mittaustyypit ja keskeytystavat (käyttäjä, lukulaite, varaustila, väärä auto, sovelluksen sulkeminen) | 1.0.20 |
| 55 | 31.12. | Testaajan 1.0.19-yhteysrivillä Hyundai/Kia-alusta, 192 kennoryhmää "autosta" ja Teslan viestit, vaikka auto ei vastannut: tyhjä kyselytilasto tulkittiin Teslaksi, kennomäärä tuli valitusta mallista (Ioniq 5 / Ioniq 6 / EV6) ja malli ja merkki puuttuivat | Kehitysnippu | kyselyalustan kaikki kyselyt kirjataan myös ilman vastauksia; autosta luetuiksi kirjataan vain autosta saadut kennot; malli ja merkki valitusta mallista, kun auto ei vastaa | test_kaikki_data.py | kaikki kyselyalustat (hkmc, leaf, meb, mg, ariya, ecmp, byd) ja Tesla | 1.0.20 |
| 56 | 31.12. | Keskeytyksestä ei kerrottu käyttäjälle eikä ehdoissa: luvan peruminen, automaattinen hyvityspyyntö ja tietojen lähetys tapahtuivat ilman ilmoitusta; suostumusteksti puhui vain rekisteröidyistä mittauksista; palvelin hylkäsi beta-vaiheen jälkeen keskeytyneen mittauksen tiedoston | Käyttäjän kysymys | ilmoitus sovelluksessa (fi/en/sv); suostumusteksti ja tietosuojaseloste kattavat keskeytyneet sekä mittauksen aloituksen, tauon ja jatkon; palvelin ottaa keskeytyneen tiedoston vastaan, ja suostumuksen peruminen poistaa sen | test_kielet.py, palvelin.test.js | kaikki kielet ja keskeytystavat | 1.0.20 |
| 57 | 31.12. | Analyysin tekstit puhuivat Teslan akunhallinnasta myös muiden merkkien raporteissa (kapasiteetin yhteenveto, vertailu akunhallinnan arvioon, pika-ajotestin arvio); pika-ajotestin lause oli kääntämättä; kääntämätön teksti muutti MG:n muotoon MGn; ruotsissa lyhenteen genetiivi oli väärin (MGs) | Oma läpikäynti | tekstit auton oman merkin genetiivillä; puuttuvat käännökset; kääntämätön teksti palautuu sellaisenaan; ruotsissa MG:s, BYD:s, DS:s | test_merkkitekstit.py | kaikki 15 merkkiä, fi/en/sv | 1.0.20 |
| 58 | 31.12. | Tesla oli erikoisasemassa: oma valinta, ja automaattinen tunnistus koski vain muita merkkejä | Käyttäjä | automaattinen tunnistus kuuntelee ensin Teslan akkuviestit (vähintään kolme toistuvaa, ei lähetä mitään) ja kokeilee sitten muiden merkkien kyselyt; Tesla luettelossa merkkinä muiden joukossa; ohje fi/en/sv | test_tunnistus_kaikki_merkit.py | Model 3/Y/S/X (molemmat viestiarkkitehtuurit), muut merkit, hiljainen väylä | 1.0.20 |
