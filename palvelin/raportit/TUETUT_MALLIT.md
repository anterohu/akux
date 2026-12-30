# AKVERI – tuetut mallit ja rajoitukset

Versio 1.0.20. Raportti on koottu suoraan ohjelman mallipohjista ja alustojen tiedoista, joten se vastaa ohjelman todellista tukea. Tämä on sisäinen raportti, jota ei julkaista sivustolla.

**Tuki:** *varmistettu* = toiminta todennettu oikeilla autoilla. *Kokeellinen* = tuki perustuu lähteisiin ja simulointiin; mittaukset merkitään raporttiin ja tarkistussivulle kokeelliseksi, kunnes oikeita mittauksia on riittävästi. **Kennot:** *autosta* = kennomäärä luetaan autosta, koska luotettavaa lähdettä ei ole; määrä tarkistetaan myös akun jännitteestä.

Mallipohjia yhteensä 121: varmistettuja 13, kokeellisia 108.

## 1. Mallit merkeittäin

### Tesla

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Cybertruck 123 kWh (2023–) | 2023–2027 | 123 kWh akku | NMC | autosta | kokeellinen |
| Model 3 Long Range / Performance 78,8 kWh (2021–2023, Shanghai) | 2021–2023 | 78,8 kWh akku | NMC | 96 | varmistettu |
| Model 3 Long Range / Performance 80,5 kWh (2019–2020) | 2019–2020 | 80,5 kWh akku | NCA | 96 | varmistettu |
| Model 3 Long Range / Performance 82 kWh (2021–2023, Fremont) | 2021–2023 | 82 kWh akku | NCA | 96 | varmistettu |
| Model 3 Long Range / Performance 82 kWh (2024–) | 2024–2027 | 82 kWh akku | NMC | 96 | kokeellinen |
| Model 3 Long Range 80,5 kWh (2017–2018) | 2017–2018 | 80,5 kWh akku | NCA | 96 | varmistettu |
| Model 3 Mid Range 62 kWh (2018–2019) | 2018–2019 | 62 kWh akku | NCA | 96 | varmistettu |
| Model 3 RWD LFP 60 kWh (2022–2023) | 2022–2023 | 60 kWh akku | LFP | 106 | varmistettu |
| Model 3 RWD LFP 60 kWh (2024–) | 2024–2027 | 60 kWh akku | LFP | 106 | kokeellinen |
| Model 3 Standard Range Plus 55 kWh (2019–2020) | 2019–2020 | 55 kWh akku | NCA | 96 | varmistettu |
| Model 3 Standard Range Plus LFP 55 kWh (2020–2021, Shanghai) | 2020–2021 | 55 kWh akku | LFP | 106 | varmistettu |
| Model S / Model X 100 kWh -akku (2017–2021) | 2017–2021 | 100 kWh akku | NCA | 96 | kokeellinen |
| Model S / Model X 75 kWh -akku (2016–2019) | 2016–2019 | 75 kWh akku | NCA | 96 | kokeellinen |
| Model S / Model X 90 kWh -akku (2015–2017) | 2015–2017 | 90 kWh akku | NCA | 96 | kokeellinen |
| Model S / Model X Long Range ja Plaid 99 kWh (2021–) | 2021–2027 | 99 kWh akku | NCA | 96 | kokeellinen |
| Model S 60 kWh -akku (2012–2015) | 2012–2015 | 60 kWh akku | NCA | 84 | kokeellinen |
| Model S 70 kWh -akku (2015–2016) | 2015–2016 | 70 kWh akku | NCA | 84 / 96 | kokeellinen |
| Model S 85 kWh -akku (2012–2016) | 2012–2016 | 85 kWh akku | NCA | 96 | kokeellinen |
| Model Y AWD 4680-kennoilla 67,5 kWh (2022–2024, Austin) | 2022–2024 | 67,5 kWh akku | NMC | autosta | kokeellinen |
| Model Y Long Range / Performance 78,8 kWh (2021–) | 2021–2026 | 78,8 kWh akku | NMC | 96 | varmistettu |
| Model Y Long Range / Performance 81 kWh (2020–2024, Fremont) | 2020–2024 | 81 kWh akku | NCA | 96 | varmistettu |
| Model Y Long Range / Performance 84 kWh (2025–) | 2025–2027 | 84 kWh akku | NMC | 96 | kokeellinen |
| Model Y RWD / Standard LFP 62,5 kWh (2025–) | 2025–2027 | 62,5 kWh akku | LFP | 106 | kokeellinen |
| Model Y RWD LFP 60 kWh (2023–2024, Berliini) | 2023–2024 | 60 kWh akku | LFP | autosta | varmistettu |
| Model Y RWD LFP 62,5 kWh (2022–2024, Shanghai) | 2022–2024 | 62,5 kWh akku | LFP | 106 | varmistettu |

### Hyundai

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Hyundai Inster 42 kWh | 2024–2027 | 42,0 kWh | NMC | autosta | kokeellinen |
| Hyundai Inster 49 kWh | 2024–2027 | 49,0 kWh | NMC | autosta | kokeellinen |
| Hyundai Ioniq 5 58 kWh | 2021–2023 | 58,0 kWh | NMC | 144 | kokeellinen |
| Hyundai Ioniq 5 63 kWh | 2024–2027 | 63,0 kWh | NMC | 144 | kokeellinen |
| Hyundai Ioniq 5 72,6 kWh | 2021–2022 | 72,6 kWh | NMC | 180 | kokeellinen |
| Hyundai Ioniq 5 77,4 kWh | 2022–2024 | 77,4 kWh | NMC | 192 | kokeellinen |
| Hyundai Ioniq 5 84 kWh | 2024–2027 | 84,0 kWh | NMC | 192 | kokeellinen |
| Hyundai Ioniq 6 53 kWh | 2022–2024 | 53,0 kWh | NMC | 132 | kokeellinen |
| Hyundai Ioniq 6 63 kWh | 2025–2027 | 63,0 kWh | NMC | 144 | kokeellinen |
| Hyundai Ioniq 6 77,4 kWh | 2022–2024 | 77,4 kWh | NMC | 192 | kokeellinen |
| Hyundai Ioniq 6 84 kWh | 2025–2027 | 84,0 kWh | NMC | 192 | kokeellinen |
| Hyundai Ioniq 9 110,3 kWh | 2025–2027 | 110,3 kWh | NMC | 168 | kokeellinen |
| Hyundai Ioniq Electric 28 kWh | 2016–2019 | 28,0 kWh | NMC | 96 | kokeellinen |
| Hyundai Ioniq Electric 38,3 kWh | 2019–2022 | 38,3 kWh | NMC | 88 | varmistettu |
| Hyundai Kona Electric 39,2 kWh | 2018–2023 | 39,2 kWh | NMC | autosta | kokeellinen |
| Hyundai Kona Electric 48,4 kWh (2023–) | 2023–2027 | 48,4 kWh | NMC | autosta | kokeellinen |
| Hyundai Kona Electric 64 kWh | 2018–2023 | 64,0 kWh | NMC | 98 | kokeellinen |
| Hyundai Kona Electric 65,4 kWh (2023–) | 2023–2027 | 65,4 kWh | NMC | 96 | kokeellinen |

### Kia

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Kia EV3 58,3 kWh | 2024–2027 | 58,3 kWh | NMC | autosta | kokeellinen |
| Kia EV3 81,4 kWh | 2024–2027 | 81,4 kWh | NMC | 93 | kokeellinen |
| Kia EV4 58,3 kWh | 2025–2027 | 58,3 kWh | NMC | autosta | kokeellinen |
| Kia EV4 81,4 kWh | 2025–2027 | 81,4 kWh | NMC | autosta | kokeellinen |
| Kia EV5 81,4 kWh | 2025–2027 | 81,4 kWh | NMC | autosta | kokeellinen |
| Kia EV6 58 kWh | 2021–2024 | 58,0 kWh | NMC | 144 | kokeellinen |
| Kia EV6 63 kWh | 2024–2027 | 63,0 kWh | NMC | 144 | kokeellinen |
| Kia EV6 77,4 kWh | 2021–2024 | 77,4 kWh | NMC | 192 | kokeellinen |
| Kia EV6 84 kWh | 2024–2027 | 84,0 kWh | NMC | 192 | kokeellinen |
| Kia EV9 76,1 kWh | 2023–2027 | 76,1 kWh | NMC | autosta | kokeellinen |
| Kia EV9 99,8 kWh | 2023–2027 | 99,8 kWh | NMC | 152 | kokeellinen |
| Kia Niro EV 64,8 kWh (2022–) | 2022–2027 | 64,8 kWh | NMC | 96 | kokeellinen |
| Kia PV5 51,5 kWh | 2025–2027 | 51,5 kWh | NMC | autosta | kokeellinen |
| Kia PV5 71,2 kWh | 2025–2027 | 71,2 kWh | NMC | autosta | kokeellinen |
| Kia e-Niro 39,2 kWh | 2019–2022 | 39,2 kWh | NMC | autosta | kokeellinen |
| Kia e-Niro 64 kWh | 2018–2022 | 64,0 kWh | NMC | 98 | kokeellinen |
| Kia e-Soul 64 kWh | 2019–2022 | 64,0 kWh | NMC | 98 | kokeellinen |

### Genesis

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Genesis Electrified G80 87,2 kWh | 2022–2027 | 87,2 kWh | NMC | autosta | kokeellinen |
| Genesis Electrified GV70 77,4 kWh | 2022–2027 | 77,4 kWh | NMC | 192 | kokeellinen |
| Genesis GV60 77,4 kWh | 2022–2024 | 77,4 kWh | NMC | 192 | kokeellinen |
| Genesis GV60 84 kWh | 2025–2027 | 84,0 kWh | NMC | 192 | kokeellinen |

### Nissan

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Nissan Ariya 63 kWh | 2022–2027 | 63 kWh (brutto 66 kWh) | NMC | 96 | kokeellinen |
| Nissan Ariya 87 kWh | 2022–2027 | 87 kWh (brutto 91 kWh) | NMC | 96 | kokeellinen |
| Nissan Leaf 24 kWh (2011–2013) | 2011–2013 | 24,0 kWh | NMC | 96 | kokeellinen |
| Nissan Leaf 24 kWh (2013–2017) | 2013–2017 | 24,0 kWh | NMC | 96 | kokeellinen |
| Nissan Leaf 30 kWh (2016–2017) | 2016–2017 | 30,0 kWh | NMC | 96 | kokeellinen |
| Nissan Leaf 40 kWh (2018–) | 2018–2025 | 40,0 kWh | NMC | 96 | kokeellinen |
| Nissan Leaf e+ 62 kWh (2019–) | 2019–2025 | 62,0 kWh | NMC | 96 | kokeellinen |

### Volkswagen

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Volkswagen ID.3 / ID.4 / ID.5 / ID.7 / ID. Buzz 77 kWh | 2020–2027 | 77 kWh (brutto 82 kWh) | NMC | 96 | kokeellinen |
| Volkswagen ID.3 / ID.4 52 kWh | 2020–2027 | 52 kWh (brutto 55 kWh) | NMC | 96 | kokeellinen |
| Volkswagen ID.3 / ID.4 58 kWh (2020–2024) | 2020–2024 | 58 kWh (brutto 62 kWh) | NMC | 108 | kokeellinen |
| Volkswagen ID.3 / ID.4 59 kWh (2024–) | 2024–2027 | 59 kWh (brutto 63 kWh) | NMC | 108 | kokeellinen |
| Volkswagen ID.3 45 kWh | 2020–2023 | 45 kWh (brutto 48 kWh) | NMC | 84 | kokeellinen |
| Volkswagen ID.3 GTX / ID.4 GTX / ID.5 GTX / ID. Buzz 79 kWh (2024–) | 2024–2027 | 79 kWh (brutto 84 kWh) | NMC | 96 | kokeellinen |
| Volkswagen ID.7 / ID. Buzz 86 kWh | 2024–2027 | 86 kWh (brutto 91 kWh) | NMC | 104 | kokeellinen |

### Škoda

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Škoda Elroq 60 / Enyaq 60 (59 kWh, 2024–) | 2024–2027 | 59 kWh (brutto 63 kWh) | NMC | 108 | kokeellinen |
| Škoda Elroq 60 LFP (58 kWh, 2026–) | 2026–2027 | 58 kWh (brutto 61 kWh) | LFP | autosta | kokeellinen |
| Škoda Elroq RS / Enyaq RS (79 kWh, 2024–) | 2024–2027 | 79 kWh (brutto 84 kWh) | NMC | 96 | kokeellinen |
| Škoda Enyaq 50 / Elroq 50 (52 kWh) | 2021–2027 | 52 kWh (brutto 55 kWh) | NMC | 96 | kokeellinen |
| Škoda Enyaq 60 (58 kWh, 2021–2024) | 2021–2024 | 58 kWh (brutto 62 kWh) | NMC | 108 | kokeellinen |
| Škoda Enyaq 80 / 85 / 85x / Elroq 85 / 85x (77 kWh) | 2021–2027 | 77 kWh (brutto 82 kWh) | NMC | 96 | kokeellinen |

### Audi

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Audi Q4 35 e-tron (52 kWh) | 2021–2027 | 52 kWh (brutto 55 kWh) | NMC | 96 | kokeellinen |
| Audi Q4 40 / 45 / 50 e-tron (77 kWh) | 2021–2027 | 77 kWh (brutto 82 kWh) | NMC | 96 | kokeellinen |

### Cupra

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Cupra Born / Tavascan 77 kWh | 2021–2027 | 77 kWh (brutto 82 kWh) | NMC | 96 | kokeellinen |
| Cupra Born 45 kWh | 2021–2023 | 45 kWh (brutto 48 kWh) | NMC | 84 | kokeellinen |
| Cupra Born 58 kWh (2021–2024) | 2021–2024 | 58 kWh (brutto 62 kWh) | NMC | 108 | kokeellinen |
| Cupra Born 60 (59 kWh, 2024–) | 2024–2027 | 59 kWh (brutto 63 kWh) | NMC | 108 | kokeellinen |
| Cupra Born VZ 79 kWh (2024–) | 2024–2027 | 79 kWh (brutto 84 kWh) | NMC | 96 | kokeellinen |

### MG

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| MG Marvel R 70 kWh | 2021–2025 | 70 kWh | NMC | autosta | kokeellinen |
| MG ZS EV 44,5 kWh | 2019–2021 | 44,5 kWh | NMC | autosta | kokeellinen |
| MG ZS EV 51 kWh | 2022–2025 | 51 kWh | LFP | autosta | kokeellinen |
| MG ZS EV Long Range 72,6 kWh | 2022–2025 | 72,6 kWh | NMC | autosta | kokeellinen |
| MG4 Electric 51 kWh | 2022–2025 | 51 kWh | LFP | autosta | kokeellinen |
| MG4 Electric 64 kWh | 2022–2025 | 64 kWh | NMC | 104 | kokeellinen |
| MG4 Electric 77 kWh | 2023–2025 | 77 kWh | NMC | 104 | kokeellinen |
| MG5 Electric 50,3 kWh | 2021–2024 | 50,3 kWh | NMC | autosta | kokeellinen |
| MG5 Electric 61,1 kWh | 2021–2024 | 61,1 kWh | NMC | autosta | kokeellinen |

### Peugeot

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Peugeot e-208 / e-2008 50 kWh | 2019–2023 | 50 kWh (käytettävissä 46 kWh) | NMC | 108 | kokeellinen |
| Peugeot e-208 / e-2008 54 kWh | 2023–2027 | 54 kWh (käytettävissä 51 kWh) | NMC | autosta | kokeellinen |

### Opel

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Opel Corsa-e / Mokka-e 50 kWh | 2019–2023 | 50 kWh (käytettävissä 46 kWh) | NMC | 108 | kokeellinen |
| Opel Corsa-e / Mokka-e 54 kWh | 2023–2027 | 54 kWh (käytettävissä 51 kWh) | NMC | autosta | kokeellinen |

### Citroën

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| Citroën ë-C4 / ë-C4 X 50 kWh | 2019–2023 | 50 kWh (käytettävissä 46 kWh) | NMC | 108 | kokeellinen |
| Citroën ë-C4 / ë-C4 X 54 kWh | 2023–2027 | 54 kWh (käytettävissä 51 kWh) | NMC | autosta | kokeellinen |

### DS

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| DS DS 3 E-Tense 50 kWh | 2019–2023 | 50 kWh (käytettävissä 46 kWh) | NMC | 108 | kokeellinen |
| DS DS 3 E-Tense 54 kWh | 2023–2027 | 54 kWh (käytettävissä 51 kWh) | NMC | autosta | kokeellinen |

### BYD

| Malli | Vuosimallit | Akku | Kemia | Sarjakennot | Tuki |
|---|---|---|---|---|---|
| BYD Atto 2 45,12 kWh | 2024–2027 | 45,12 kWh | LFP | autosta | kokeellinen |
| BYD Atto 2 64,8 kWh | 2025–2027 | 67 kWh (käytettävissä 64,8 kWh) | LFP | 112 | kokeellinen |
| BYD Atto 3 49,92 kWh | 2022–2025 | 49,92 kWh | LFP | autosta | kokeellinen |
| BYD Atto 3 60,48 kWh | 2022–2025 | 60,48 kWh | LFP | 126 | kokeellinen |
| BYD Atto 3 EVO 74,8 kWh | 2026–2027 | 74,8 kWh | LFP | 156 | kokeellinen |
| BYD Dolphin 44,9 kWh | 2023–2027 | 46 kWh (käytettävissä 44,9 kWh) | LFP | 104 | kokeellinen |
| BYD Dolphin 60,48 kWh | 2023–2027 | 60,48 kWh | LFP | autosta | kokeellinen |
| BYD Dolphin Surf 30 kWh | 2025–2027 | 30 kWh | LFP | autosta | kokeellinen |
| BYD Dolphin Surf 43,2 kWh | 2025–2027 | 43,2 kWh | LFP | autosta | kokeellinen |
| BYD Seal 82,56 kWh | 2023–2027 | 84 kWh (käytettävissä 82,56 kWh) | LFP | 172 | kokeellinen |
| BYD Seal U 71,8 kWh | 2024–2027 | 73 kWh (käytettävissä 71,8 kWh) | LFP | 132 | kokeellinen |
| BYD Seal U 87 kWh | 2024–2027 | 87 kWh | LFP | autosta | kokeellinen |
| BYD Sealion 7 82,5 kWh | 2025–2027 | 84 kWh (käytettävissä 82,5 kWh) | LFP | 172 | kokeellinen |

## 2. Alustat: lukutapa, testit ja rajoitukset

### Tesla (kaikki mallit)

- **Lukutapa:** akunhallinta lähettää tietonsa väylälle itse; AKVERI vain kuuntelee. Model 3 ja Y luetaan omalla välikaapelilla (20- tai 26-pinninen liitäntä), ei jalkatilan OBD-liitännästä.
- **Kennojännitteiden tarkkuus:** 0,1–0,3 mV. Kaikki testit ovat mahdollisia.
- **Erityistä:** Model S 2012–2021 ja Model X 2015–2021 eivät ilmoita alkuperäistä kapasiteettia (syötetään käsin). LFP-akun lepojännite on tasainen: varaustilaa ei päätellä jännitteestä, ja kennoerot täyden ja tyhjän akun lähellä ovat ominaisuus, eivät vika.

### Hyundai ja Kia

- **Merkit:** Genesis, Hyundai, Kia; mallipohjia 39.
- **Lukutapa:** kyselyt akunhallinnalle (auto vastaa vain käynnistettynä tai latauksessa). Akunhallinta ilmoittaa kennojännitteet 32 kennon ryhmissä 20 mV:n tarkkuudella ja lämpötilat moduuleittain.
- **Kennojännitteiden tarkkuus:** 20 mV.
- **Mahdolliset testit:** Ajotesti, Kuormitustesti, Kapasiteettimittaus, Täysi akkutesti, Pikalataustesti.
- **Ei tehdä – Pikatarkastus:** Pikatarkastusta ei tehdä Hyundaille eikä Kialle: akunhallinnan kuntoarvio pysyy usein 100 %:ssa, vaikka akku on jo kulunut. Akun kunto mitataan kapasiteettimittauksella.
- **Ei tehdä – Pika-ajotesti:** Pika-ajotestiä ei tehdä Hyundaille eikä Kialle: 20 %:n varauksen laskusta mitattu kapasiteetti ei ole raportin tarkkuusvaatimuksen mukainen, eikä akunhallinnan kuntoarviota voi käyttää vertailuun. Valitse ajotesti tai kapasiteettimittaus.
- **Ei tehdä – Itsepurkaustesti:** Itsepurkaustestiä ei tehdä Hyundaille eikä Kialle: akunhallinta ilmoittaa kennojännitteet 20 mV:n tarkkuudella, mutta itsepurkauksen havaitseminen vaatii alle 1 mV:n tarkkuuden.
- **Akunhallinnan kuntoarvio:** yli 99,5 %:n lukemaa ei käytetä kuntona (arvio voi pysyä 100 %:ssa vuosia); kunto mitataan.
- **Erityistä:** Kona-, e-Niro- ja e-Soul 64 kWh: kennot 97–98 tilakyselyssä. E-GMP:ssä ja uudemmissa malleissa kaikki kuusi kennosivua kysytään, ja kennomäärä luetaan autosta; viimeisen kennon jälkeen sivulla voi olla muuta tietoa, jota ei tulkita kennoksi.

### Nissan Leaf

- **Merkit:** Nissan; mallipohjia 5.
- **Lukutapa:** kyselyt akunhallinnalle (auto vastaa vain käynnistettynä tai latauksessa).
- **Kennojännitteiden tarkkuus:** 1 mV.
- **Mahdolliset testit:** Pikatarkastus, Pika-ajotesti, Ajotesti, Kuormitustesti, Kapasiteettimittaus, Täysi akkutesti, Pikalataustesti, Itsepurkaustesti.
- **Itsepurkaustesti:** seisonta vähintään 12 tuntia (1 mV:n portaat).
- **Ei elinkaaren energialaskureita:** kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana; tauko hylkää tuloksen.
- **Erityistä:** virran suunta päätellään varaustilan muutoksesta; eurooppalaisessa valmistenumerossa ei ole vuosimerkkiä.

### Volkswagen-konsernin MEB

- **Merkit:** Audi, Cupra, Volkswagen, Škoda; mallipohjia 20.
- **Lukutapa:** kyselyt akunhallinnalle (auto vastaa vain käynnistettynä tai latauksessa).
- **Kennojännitteiden tarkkuus:** 1 mV.
- **Mahdolliset testit:** Pikatarkastus, Pika-ajotesti, Ajotesti, Kuormitustesti, Kapasiteettimittaus, Täysi akkutesti, Pikalataustesti, Itsepurkaustesti.
- **Itsepurkaustesti:** seisonta vähintään 12 tuntia (1 mV:n portaat).
- **Erityistä:** 29-bittinen väylä, yhdyskäytävä 11-bittinen; kaikki 108 kennopaikkaa kysytään; akun koko korjataan kennomäärästä ja energiasisällöstä. Uudempien ohjelmistojen varaustilan poikkeama pysäyttää mittauksen.

### MG

- **Merkit:** MG; mallipohjia 9.
- **Lukutapa:** kyselyt akunhallinnalle (auto vastaa vain käynnistettynä tai latauksessa). Akunhallinta ilmoittaa kennojännitteet ja lämpötilat lohkoittain: kunkin lohkon matalimman ja korkeimman arvon.
- **Kennojännitteiden tarkkuus:** 1 mV.
- **Mahdolliset testit:** Pikatarkastus, Pika-ajotesti, Ajotesti, Kuormitustesti, Kapasiteettimittaus, Täysi akkutesti, Pikalataustesti.
- **Ei tehdä – Itsepurkaustesti:** Itsepurkaustestiä ei tehdä MG:lle: akunhallinta ilmoittaa kennojännitteet vain lohkoittain, joten yksittäisen kennon itsepurkausta ei voi erottaa.
- **Ei elinkaaren energialaskureita:** kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana; tauko hylkää tuloksen.
- **Akunhallinnan kuntoarvio:** yli 99,5 %:n lukemaa ei käytetä kuntona (arvio voi pysyä 100 %:ssa vuosia); kunto mitataan.
- **Erityistä:** kennot lohkoittain (matalin ja korkein); murtohälytin voi laueta lukulaitteen kanssa lukittuna.

### Nissan Ariya

- **Merkit:** Nissan; mallipohjia 2.
- **Lukutapa:** kyselyt akunhallinnalle (akunhallinta vastaa myös auton ollessa sammutettuna).
- **Kennojännitteiden tarkkuus:** 1 mV.
- **Mahdolliset testit:** Pikatarkastus, Pika-ajotesti, Ajotesti, Kuormitustesti, Kapasiteettimittaus, Täysi akkutesti, Pikalataustesti, Itsepurkaustesti.
- **Itsepurkaustesti:** seisonta vähintään 12 tuntia (1 mV:n portaat).
- **Ei elinkaaren energialaskureita:** kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana; tauko hylkää tuloksen.
- **Akunhallinnan kuntoarvio:** yli 99,5 %:n lukemaa ei käytetä kuntona (arvio voi pysyä 100 %:ssa vuosia); kunto mitataan.
- **Erityistä:** herätyksen jälkeiset ensimmäiset vastaukset hylätään; akun koko erotetaan energiasisällöstä (molemmissa 96 kennoa).

### Stellantis e-CMP

- **Merkit:** Citroën, DS, Opel, Peugeot; mallipohjia 8.
- **Lukutapa:** kyselyt akunhallinnalle (auto vastaa vain käynnistettynä tai latauksessa). Akunhallinta ilmoittaa kaikki kennojännitteet yhdellä vastauksella 1 mV:n tarkkuudella.
- **Kennojännitteiden tarkkuus:** 1 mV.
- **Mahdolliset testit:** Pikatarkastus, Pika-ajotesti, Ajotesti, Kuormitustesti, Kapasiteettimittaus, Täysi akkutesti, Pikalataustesti, Itsepurkaustesti.
- **Itsepurkaustesti:** seisonta vähintään 12 tuntia (1 mV:n portaat).
- **Ei elinkaaren energialaskureita:** kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana; tauko hylkää tuloksen.
- **Erityistä:** virran suunta päätellään varaustilan muutoksesta; kuntoarvio voi olla yli 100 % (raportissa enintään 100 %); kaikki kennot tulevat yhdellä pitkällä vastauksella, joten lukulaitteen on tuettava pitkiä vastauksia.

### BYD e-Platform 3.0

- **Merkit:** BYD; mallipohjia 13.
- **Lukutapa:** kyselyt akunhallinnalle (auto vastaa vain käynnistettynä tai latauksessa). Akunhallinta ilmoittaa kennojännitteet lohkoittain: kunkin lohkon matalimman ja korkeimman kennon jännitteen 1 mV:n tarkkuudella.
- **Kennojännitteiden tarkkuus:** 1 mV.
- **Mahdolliset testit:** Ajotesti, Kuormitustesti, Kapasiteettimittaus, Täysi akkutesti, Pikalataustesti.
- **Ei tehdä – Itsepurkaustesti:** Itsepurkaustestiä ei tehdä BYD:lle: akunhallinta ilmoittaa kennojännitteet vain lohkoittain, joten yksittäisen kennon itsepurkausta ei voi erottaa.
- **Ei tehdä – Pikatarkastus:** Pikatarkastusta ei tehdä BYD:lle: akunhallinnan kapasiteettiarvion merkitystä ei ole vielä varmistettu. Akun kunto mitataan kapasiteettimittauksella tai ajotestillä.
- **Ei tehdä – Pika-ajotesti:** Pika-ajotestiä ei tehdä BYD:lle: 20 %:n varauksen laskusta mitattu kapasiteetti ei ole raportin tarkkuusvaatimuksen mukainen, eikä akunhallinnan kapasiteettiarviota voi käyttää vertailuun. Valitse ajotesti tai kapasiteettimittaus.
- **Ei elinkaaren energialaskureita:** kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana; tauko hylkää tuloksen.
- **Erityistä:** arvot pienessä tavujärjestyksessä; jännite 1 V:n ja varaustila 0,01 %:n tarkkuudella; kennot lohkoittain (lohkojen määrä luetaan autosta); akunhallinnan kapasiteettiarvio (Ah) tallennetaan kehitysaineistoon, mutta sitä ei käytetä kuntona; virran suunta varmistetaan varaustilan muutoksesta. Muiden mallien kuin Atto 3:n kyselyt varmistetaan ensimmäisistä mittauksista. Akun koko valitaan käsin (ei tunnistusta autosta).

## 3. Kaikkia merkkejä koskevat rajoitukset ja suojaukset

- Väärin valittu akun koko korjataan autosta (kennomäärä, akun jännite, energiasisältö, akkukemia), tai mittausta ei aloiteta ennen kuin käyttäjä on valinnut autonsa akun vaihtoehdoista.
- Jos auton ilmoittama varaustila ei vastaa kennojännitteitä levossa, mittausta ei tehdä (ohjelmistoversio voi ilmoittaa varaustilan eri tavalla).
- Kun auto ei vastaa, sitä kysytään vain kerran minuutissa (12 V:n akun säästö).
- Lukulaitteen tiedonsiirto tarkistetaan ennen mittausta ja sen aikana; epävakaa yhteys keskeyttää mittauksen.
- PDF-raportin voi muokata; luotettava tieto on akveri.fi:n tarkistussivulla.
- Kokeellisten mallien mittaukset merkitään kokeellisiksi raporttiin ja tarkistussivulle.

