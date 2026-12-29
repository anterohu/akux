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
| Itsepurkaustestin 1 mV:n portaat: 8 tunnin testissä yksi porras on rajan suuruinen | Avoin, vaatii päätöksen (ehdotus 12 h 1 mV:n merkeille) |
| Lämpötila-anturien määrä ja kennolämpötilat raportissa (MEB 1EAE–) | Avoin (kartoitus kerää aineiston) |
