"""Käyttöohje. Sama sisältö näytetään ohjelman Ohjeet-sivulla ja ladattavana PDF:nä."""
from __future__ import annotations

# Alustakohtaiset osat: osan kolmas kenttä tai listan kohdan toinen kenttä on "pc" (tietokone) tai "android".
# Ilman merkintää osa näytetään kaikilla alustoilla.
PC, AND = "pc", "android"

OHJE = [
    {
        "id": "aloitus", "otsikko": "Aloitus",
        "osat": [
            ("p", "AKVERI lukee sähköauton ajoakun kunnon ja kapasiteetin suoraan auton akunhallinnasta ja kokoaa tiedot "
                  "raportiksi, jonka voi antaa ostajalle, asiakkaalle tai pitää itsellä. Kaikki mittausarvot ovat "
                  "auton akunhallinnan luovuttamia. AKVERI ei käytä omia antureitaan eikä muuta arvoja."),
            ("p", "<b>Tuetut autot</b>"),
            ("ul", [
                "<b>Tesla</b>: Model 3 ja Model Y kaikki vuosimallit ja akkutyypit sekä Model S ja Model X.",
                "<b>Hyundai, Kia ja Genesis</b>: Ioniq Electric, Kona Electric (myös 2023 alkaen), e-Niro, Niro EV, e-Soul, Ioniq 5, Ioniq 6, Ioniq 9, Inster, EV3, EV4, EV5, EV6, EV9, PV5 sekä Genesis GV60, Electrified GV70 ja Electrified G80.",
                "<b>Nissan</b>: Leaf 24, 30, 40 ja 62 kWh sekä Ariya 63 ja 87 kWh.",
                "<b>Volkswagen-konsernin MEB-alusta</b>: Volkswagen ID.3, ID.4, ID.5, ID.7 ja ID. Buzz, Škoda Enyaq ja Elroq, Audi Q4 e-tron sekä Cupra Born ja Tavascan.",
                "<b>MG</b>: MG4 Electric, MG5 Electric ja MG ZS EV.",
                "<b>Stellantiksen e-CMP-alusta</b>: Peugeot e-208 ja e-2008, Opel Corsa-e ja Mokka-e, Citroën ë-C4 ja ë-C4 X sekä DS 3 E-Tense.",
                "<b>BYD</b>: Atto 2, Atto 3, Dolphin, Dolphin Surf, Seal, Seal U ja Sealion 7.",
            ]),
            ("p", "Merkkien erot on koottu kohtaan <b>Automerkit</b>."),
            ("p", "<b>Mallien tuki:</b> Teslan Model 3 (2017–2023) ja Model Y (2020–2024) sekä Hyundai Ioniq Electric "
                  "38,3 kWh on varmistettu mittauksilla oikeilla autoilla. Muiden mallien tuki on kokeellinen: ne on "
                  "toteutettu julkaistujen tietojen ja simulointien perusteella, ja ne merkitään varmistetuiksi, kun "
                  "mittauksia oikeilla autoilla on kertynyt riittävästi. Mallin tuki näkyy auton tiedoissa ja mittausta "
                  "aloitettaessa, ja kokeellisesta tuesta kerrotaan raportissa ja tarkistussivulla."),
            ("ol", [
                "Avaa <b>Asetukset</b> ja valitse käyttötapa. Yksityisessä käytössä raporttiin tulee nimesi, yrityksellä yrityksen tiedot ja logo.",
                ("Kytke lukulaite auton diagnostiikkaliittimeen ja USB-kaapelilla tietokoneeseen. Bluetooth-lukulaite paritetaan ensin Windowsin Bluetooth-asetuksista.", PC),
                ("Kytke lukulaite auton diagnostiikkaliittimeen. USB-lukulaitteen (esimerkiksi OBDLink EX) kanssa tarvitaan OTG-sovitin. Bluetooth-lukulaite paritetaan ensin puhelimen Bluetooth-asetuksista.", AND),
                "Herätä auto ja paina <b>Yleiskuva</b>-sivulla <b>Yhdistä autoon</b>.",
                "Lisää auto. Ohjelma lukee valmistenumeron autosta ja tunnistaa mallin.",
                "Tee autolle pikatarkastus. Sen jälkeen voit tehdä kapasiteettimittauksen.",
            ]),
            ("note", "Ohjelma ainoastaan lukee tietoja. Se ei lähetä autolle mitään eikä muuta auton asetuksia."),
        ],
    },
    {
        "id": "yhdistaminen", "otsikko": "Yhdistäminen autoon",
        "osat": [
            ("p", "Akun tiedot luetaan auton OBD-liitännästä lukulaitteella. Useimmissa merkeissä lukulaite kytketään "
                  "suoraan kuljettajan jalkatilan OBD-liitäntään. Teslassa tarvitaan lisäksi mallille sopiva "
                  "OBD-välikaapeli (haaroituskaapeli). Auton sivun kohta <b>Kytkentä autoon</b> kertoo juuri sen auton liittimen."),
            ("ul", [
                "<b>Varmistettu lukulaite:</b> OBDLink EX (USB). Sillä on tehty mittauksia oikeilla autoilla, ja sitä suosittelemme.",
                "<b>Kokeelliset lukulaitteet:</b> muut OBDLink-mallit (MX+, LX, SX ja MX), Vgate vLinker -mallit (FS, MC, FD, MS ja BM), "
                "ELS27 sekä ELM327-yhteensopivat lukulaitteet. Ne käyttävät samoja komentoja, mutta niillä ei ole vielä tehty "
                "riittävästi mittauksia oikeilla autoilla. Kokeellisen lukulaitteen sopivuus ja kunto ovat käyttäjän vastuulla.",
                "<b>Hankinta:</b> lukulaite ja kaapelit hankitaan itse. Emme vastaa niiden toimivuudesta autosi, laitteesi tai "
                "sovelluksen kanssa emmekä korvaa hankintakuluja. Tarkista ennen hankintaa, että automallisi on tuettu.",
                "<b>Halvat ELM327-kopiot</b> eivät yleensä pysy Teslan väylän tahdissa, koska niissä ei ole STN-piirin suodatusta. "
                "Kopio voi myös ilmoittaa itsestään väärää tietoa. Kyselyihin vastaavissa merkeissä (Hyundai, Kia, Nissan, "
                "Volkswagen-konserni ja MG) ne toimivat paremmin, mutta laatu vaihtelee paljon.",
                "<b>Konnwei KW902:</b> liikkeellä on ollut viallinen erä, jossa CAN-väylän nastojen 6 ja 14 välillä on noin "
                "20 ohmin vastus. Sellainen lukulaite voi häiritä auton väylää. Älä käytä sitä.",
                "<b>Tiedonsiirron tarkistus:</b> AKVERI tunnistaa lukulaitteen sen omista vastauksista ja tarkistaa jokaisessa "
                "mittauksessa ennen aloitusta ja koko mittauksen ajan, että akun tiedot tulevat luotettavasti. Jos eivät tule, "
                "mittausta ei aloiteta, tai käynnissä oleva mittaus keskeytetään ennen kuin tulos vääristyy. Silloin tulosta ei "
                "tehdä, eikä mittauksesta veloiteta. Tarkistus tehdään kaikilla lukulaitteilla, myös varmistetuilla.",
                ("<b>Bluetooth:</b> kytke lukulaite autoon ja herätä auto. Paina tarvittaessa lukulaitteen painiketta ja muodosta "
                 "pari Windowsin Bluetooth-asetuksista. Sen jälkeen lukulaite näkyy AKVERIn listassa merkinnällä Bluetooth. "
                 "Listalla näkyvät vain lukulaitteet, eivät muut paritetut laitteet.", PC),
                ("<b>Bluetooth:</b> kytke lukulaite autoon ja herätä auto. Paina tarvittaessa lukulaitteen painiketta ja muodosta "
                 "pari puhelimen Bluetooth-asetuksista. Salli AKVERIlle lähellä olevien laitteiden käyttö, kun sovellus kysyy. "
                 "Listalla näkyvät vain lukulaitteet, eivät muut paritetut laitteet.", AND),
                ("<b>Bluetooth Low Energy:</b> Bluetooth Low Energy -lukulaitteita (esimerkiksi OBDLink CX, Veepeak OBDCheck "
                 "BLE ja BLE+ sekä Lelink²) ei pariteta puhelimen asetuksista. Kytke lukulaite autoon, herätä auto ja paina "
                 "Päivitä portit: AKVERI hakee lähellä olevat lukulaitteet, ja ne näkyvät listassa merkinnällä Bluetooth LE. "
                 "Salli AKVERIlle lähellä olevien laitteiden käyttö, kun sovellus kysyy. Toimii Android 12:sta alkaen. Jos "
                 "lukulaite on jo yhteydessä toiseen sovellukseen, sulje se ensin.", AND),
                "<b>Ei tueta:</b> Wi-Fi-lukulaitteet. Windowsissa Bluetooth Low Energy -lukulaitteet eivät toimi.",
                "<b>Tunnista auto automaattisesti:</b> jos et tiedä auton akun kokoa, valitse Auto-luettelosta Tunnista "
                "auto automaattisesti. AKVERI kokeilee tuettujen merkkien lukukyselyitä ja päättelee alustan, merkin ja "
                "akun koon autosta. Jos akun koko ei selviä yksiselitteisesti, AKVERI näyttää vaihtoehdot, ja mittauksen "
                "voi aloittaa, kun olet valinnut autosi akun. Tesla tunnistetaan samalla valinnalla: AKVERI kuuntelee ensin hetken, lähettääkö auto akun tiedot itse, ja kokeilee sitten muiden merkkien lukukyselyitä.",
                "<b>Kartoita auto:</b> jos autoasi ei vielä tueta, valitse yhdistämisen kohdasta Kartoita auto. AKVERI lähettää "
                "autolle vain lukukyselyjä, jotka eivät muuta auton asetuksia, ja selvittää, mitä tietoja auto ilmoittaa. "
                "Kartoitus kestää enintään kuusi minuuttia, ja auton on oltava käynnistettynä ja paikallaan. Lopuksi voit "
                "kertoa auton merkin, mallin ja akun koon. Tulokset lähetetään kehitykseen ilman valmistenumeroa, ja niiden avulla "
                "autosi tuki voidaan rakentaa.",
            ]),
            ("ol", [
                ("Kytke sovitin auton liitäntään ja tietokoneeseen.", PC),
                ("Kytke sovitin auton liitäntään. USB-sovitin kytketään puhelimeen OTG-sovittimella. Kun Android kysyy, saako AKVERI käyttää sovitinta, valitse <b>Salli</b>.", AND),
                "Herätä auto. Teslassa riittää oven avaaminen tai ilmastoinnin käynnistys auton sovelluksesta. Muissa merkeissä kytke auto päälle (READY) tai virta päälle. Sovitin saa virtaa vain, kun auto on hereillä.",
                "Valitse <b>Yleiskuva</b>-sivulla sovitin ja tarvittaessa auton malli ja paina <b>Yhdistä autoon</b>.",
                "Odota, että <b>Yhteystesti</b> näyttää kaikki tarvittavat tiedot vihreinä. Tämä kestää yleensä muutaman sekunnin.",
            ]),
            ("p", "Ensimmäisellä kytkentäkerralla Windows asentaa sovittimen ajurin itse, kun tietokone on verkossa. "
                  "Jos sovitin ei näy listassa, odota hetki ja paina <b>Päivitä portit</b>.", PC),
            ("p", "<b>Teslan diagnostiikkaliitin</b>"),
            ("ul", [
                "<b>Model 3 ja Model Y (2019–2024):</b> liitin on keskikonsolin takapäässä takamatkustajien puolella "
                "paneelin takana. Vuosien 2019–2020 autoissa se on 20-pinninen ja 2021 alkaen 26-pinninen. "
                "Vuodenvaihteen 2020–2021 autoissa laske pinnit tai hanki sarja, jossa on molemmat kaapelit.",
                "<b>Uudistettu Model 3 (2024–) ja Model Y (2025–):</b> liitin ja sen paikka poikkeavat. Varmista "
                "välikaapelin myyjältä, että kaapeli on tehty juuri tälle mallille.",
                "<b>Model S 2012–2021 ja Model X 2015–2021:</b> välikaapelin pitää tuoda voimalinjan CAN-väylä. "
                "Liitin on erilainen vuosien 2012–09/2015 Model S:ssä ja sitä uudemmissa.",
                "<b>Model S ja Model X 2021–04/2024:</b> sininen 20-napainen liitin kosketusnäytön alla langattoman "
                "latausalustan yläpuolella. Tarvitaan Model S/X:lle tehty välikaapeli.",
                "<b>Model S ja Model X 05/2024 alkaen:</b> sovitin kytketään suoraan kuljettajan jalkatilan OBD-liitäntään.",
            ]),
            ("note", "Teslan Model 3:n ja Model Y:n jalkatilassa on myös tavallisen näköinen OBD-liitäntä. Se välittää vain "
                     "muutaman tiedon, kuten nopeuden ja virtatilan, mutta ei akun tietoja. Yhteystesti ja väylän "
                     "kartoitus kertovat tämän suoraan."),
            ("note", "Välikaapeli kytketään kaapelin valmistajan ohjeen mukaan, eikä auton johtoja leikata tai muuteta. "
                     "Kytke ja irrota kaapeli auton ollessa pysäköitynä. Verhoilupaneelien irrotus ja kaapelin "
                     "kytkentä tehdään omalla vastuulla."),
        ],
    },
    {
        "id": "hyundai_kia", "otsikko": "Automerkit",
        "osat": [
            ("p", "Kaikkien merkkien mittaukset ja raportit tehdään samalla tavalla. Akunhallinnat kuitenkin ilmoittavat "
                  "eri tietoja eri tarkkuudella, ja se näkyy raportissa. Teslan akunhallinta lähettää tietonsa "
                  "väylälle itse. Muiden merkkien akunhallinta vastaa kyselyihin, joten AKVERI kysyy tiedot vuorotellen. "
                  "Kyselyt ovat pelkkiä lukupyyntöjä; ne eivät muuta auton asetuksia. Muissa kuin Teslassa auton malli "
                  "valitaan Yleiskuvan Yhdistä-kohdan Auto-luettelosta ennen yhdistämistä, koska valmistenumerosta ei "
                  "voi päätellä akun kokoa. AKVERI tarkistaa valitun akun koon autosta (kennomäärä, akun jännite, "
                  "energiasisältö ja akkukemia) ja korjaa sen tarvittaessa ennen mittausta. Jos akun koko ei selviä "
                  "autosta yksiselitteisesti, AKVERI näyttää vaihtoehdot Yhdistä-kohdassa. Valitse autosi akku, minkä "
                  "jälkeen mittauksen voi aloittaa."),
            ("p", "Muilla merkeillä kuin Teslalla AKVERI vertaa levossa akunhallinnan ilmoittamaa varaustilaa "
                  "kennojännitteisiin. Jos ne eivät sovi yhteen, auton ohjelmistoversio ilmoittaa varaustilan eri "
                  "tavalla kuin AKVERI tukee. Silloin mittausta ei aloiteta tai se päätetään ilman tulosta, eikä "
                  "mittauksesta veloiteta. Mittauksen tiedot lähetetään kehitykseen, jotta tuki voidaan korjata."),
            ("p", "Kun auto on sammutettu eikä vastaa, AKVERI kysyy tietoja vain kerran minuutissa. Näin auto pääsee "
                  "lepotilaan, eikä 12 V:n akku kulu pitkän lepojakson aikana. Kun auto käynnistetään, tiedot "
                  "luetaan taas normaalisti viimeistään minuutin kuluttua."),
            ("p", "<b>Tesla</b>"),
            ("ul", [
                "Akunhallinta ilmoittaa täyden akun energian, suojavaran ja akun elinkaaren energialaskurit. "
                "Kennoryhmien jännitteet 1 mV:n tarkkuudella.",
                "Vuosien 2012–2021 Model S ja 2015–2021 Model X eivät ilmoita akun alkuperäistä kapasiteettia. Syötä se "
                "auton tietoihin, niin kunto lasketaan siitä.",
            ]),
            ("p", "<b>Hyundai, Kia ja Genesis</b>"),
            ("ul", [
                "Tuetut mallit: Ioniq Electric 28 ja 38 kWh, Kona Electric 39 ja 64 kWh, Kia e-Niro 39 ja 64 kWh, "
                "Kia Niro EV 64,8 kWh (2022 alkaen), e-Soul 64 kWh sekä E-GMP-alustan Ioniq 5, Ioniq 6 ja Kia EV6 "
                "kaikilla akkuvaihtoehdoilla (53–84 kWh).",
                "Kokeellisesti tuetut uudet mallit: Kona Electric 48,4 ja 65,4 kWh (2023 alkaen), Ioniq 9 110,3 kWh, "
                "Inster 42 ja 49 kWh, Kia EV3 ja EV4 58,3 ja 81,4 kWh, EV5 81,4 kWh, EV9 76,1 ja 99,8 kWh, PV5 51,5 "
                "ja 71,2 kWh sekä Genesis GV60, Electrified GV70 ja Electrified G80. Mallien kennomäärä luetaan "
                "autosta, ja se tarkistetaan myös akun jännitteestä.",
                "Akunhallinta vastaa vain, kun auto on käynnistetty (READY tai virta päällä) tai latautuu. Kun mittaus "
                "pyytää lepojakson loppuarvoja, käynnistä auto hetkeksi.",
                "Akunhallinta ilmoittaa oman kuntoarvionsa (SOH) prosentteina, ei täyden akun energiaa. AKVERI laskee "
                "energia-arvion kuntoarviosta ja mallin alkuperäisestä kapasiteetista. Mitattu kapasiteetti "
                "(kapasiteettimittaus, ajotesti) on tästä riippumaton.",
                "Suojavaraa ei ilmoiteta, joten raportissa näytetään käytettävän energian sijaan akunhallinnan kuntoarvio.",
                "Kennojännitteet ilmoitetaan 20 mV:n tarkkuudella. Pienet jännite-erot eivät erotu, ja kennoluokituksen "
                "raja on suhteutettu tähän tarkkuuteen. Itsepurkaustestiä ei siksi voi tehdä.",
            ]),
            ("p", "<b>Nissan Leaf</b>"),
            ("ul", [
                "Akunhallinta ilmoittaa kennojännitteet 1 mV:n tarkkuudella, joten itsepurkaustesti on mahdollinen.",
                "Akunhallinta ilmoittaa jäljellä olevan kapasiteetin ampeeritunteina ja 40 ja 62 kWh:n akuissa myös "
                "kuntoprosenttina. 24 ja 30 kWh:n akuissa kunto lasketaan ampeeritunneista ja uuden akun "
                "ampeerituntimäärästä (likiarvo).",
                "Elinkaaren energialaskureita ei ole. Kapasiteettimittaus perustuu jännitteen ja virran mittaukseen.",
                "Kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana: ilman energialaskureita tauon aikaista "
                "latausta ei voi mitata, eikä raporttia tehdä. Anna latauksen jatkua mittauksen loppuun asti.",
                "Virran suunta varmistetaan varaustilan muutoksesta (noin 0,5 %-yksikköä ajoa tai latausta). Mittauksen "
                "lataus- tai ajovaihe alkaa, kun suunta on varmistunut.",
                "24 ja 30 kWh:n akkujen kennokemia (LMO-pohjainen) poikkeaa NMC-kennoista. Lepojännitteeseen perustuvat "
                "arviot ovat näissä likimääräisiä.",
            ]),
            ("p", "<b>Nissan Ariya</b>"),
            ("ul", [
                "Tuetut mallit: Ariya 63 ja 87 kWh (2022 alkaen), myös e-4ORCE.",
                "Akunhallinta ilmoittaa kaikkien 96 kennon jännitteet noin 1 mV:n tarkkuudella, joten itsepurkaustesti "
                "on mahdollinen.",
                "Akunhallinta vastaa myös auton ollessa sammutettuna. Auto herää jokaiseen kyselyyn, ja herätyksen "
                "jälkeiset ensimmäiset vastaukset voivat olla virheellisiä, joten AKVERI hylkää ne.",
                "Akunhallinnan kuntoarvio sisältää ikään perustuvan laskennan. Lähes 100 %:n lukemaa ei käytetä akun "
                "kuntona, vaan kunto mitataan kapasiteettimittauksella tai ajotestillä.",
                "Elinkaaren energialaskureita ei ole. Kapasiteettimittaus perustuu jännitteen ja virran mittaukseen, "
                "eikä mittausta voi tallentaa tauolle latauksen aikana.",
                "Akun koko (63 tai 87 kWh) tarkistetaan autosta jäljellä olevan energian ja varaustilan perusteella.",
            ]),
            ("p", "<b>Volkswagen-konsernin MEB (ID.3, ID.4, ID.5, ID.7, ID. Buzz, Enyaq, Elroq, Q4 e-tron, Born, Tavascan)</b>"),
            ("ul", [
                "Kennojännitteet 1 mV:n tarkkuudella. Kennot luetaan yksi kerrallaan, joten koko akun kennokierros "
                "kestää noin 10 sekuntia.",
                "Akunhallinta ilmoittaa varaustilan 0,4 %:n portain. Kapasiteettimittaus perustuu energian mittaukseen, "
                "joten porrastus vaikuttaa tulokseen vain vähän.",
                "Akunhallinnan kuntoarvio (SOH) on vain uudemmissa ohjelmistoversioissa. Muuten käytetään akun "
                "suurinta energiasisältöä.",
                "Kennomäärä (84, 96, 104 tai 108) luetaan autosta ensimmäisellä kennokierroksella.",
                "Akkukoot: 45, 52, 58, 59, 77, 79 ja 86 kWh (nettokapasiteetti). LFP-akussa (Škoda Elroq 60, "
                "2026 alkaen) varaustilaa ei voi päätellä lepojännitteestä, kuten muissakaan LFP-akuissa.",
            ]),
            ("p", "<b>MG (MG4 Electric, MG5 Electric, MG ZS EV ja MG Marvel R)</b>"),
            ("ul", [
                "Tuetut mallit: MG4 Electric 51, 64 ja 77 kWh, MG5 Electric 50,3 ja 61,1 kWh, MG ZS EV 44,5 kWh "
                "(2019–2021), 51 kWh ja 72,6 kWh (2022 alkaen) sekä MG Marvel R 70 kWh (2021–2025, kokeellinen). "
                "Muita MG-malleja (esimerkiksi MG S5) ei vielä tueta.",
                "Akunhallinta ilmoittaa kennojännitteet lohkoittain: kunkin lohkon matalimman ja korkeimman kennon "
                "jännitteen. Raportissa on lohkojen ääriarvot, ja jännite-ero on koko akun korkeimman ja matalimman "
                "kennon erotus.",
                "Itsepurkaustestiä ei voi tehdä, koska yksittäisten kennojen jännitteitä ei ilmoiteta.",
                "Elinkaaren energialaskureita ei ole. Kapasiteettimittaus perustuu jännitteen ja virran mittaukseen.",
                "Kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana: ilman energialaskureita tauon aikaista "
                "latausta ei voi mitata, eikä raporttia tehdä. Anna latauksen jatkua mittauksen loppuun asti.",
                "Omistajat ovat kertoneet, että murtohälytin voi laueta, jos auto lukitaan lukulaitteen ollessa "
                "yhteydessä autoon. Jätä auto mittauksen ajaksi lukitsematta turvalliseen paikkaan, tai katkaise "
                "lukulaitteen yhteys ennen lukitsemista ja yhdistä uudelleen lepojakson lopussa.",
            ]),
            ("p", "<b>Stellantis e-CMP (Peugeot, Opel, Citroën ja DS)</b>"),
            ("ul", [
                "Kokeellisesti tuetut mallit: Peugeot e-208 ja e-2008, Opel Corsa-e ja Mokka-e, Citroën ë-C4 ja "
                "ë-C4 X sekä DS 3 E-Tense, 50 kWh:n akku (2019–2023) ja 54 kWh:n akku (2023 alkaen).",
                "Akunhallinta ilmoittaa kaikki kennojännitteet yhdellä vastauksella 1 mV:n tarkkuudella, joten "
                "itsepurkaustesti on mahdollinen. Lukulaitteen on tuettava pitkiä vastauksia.",
                "Akunhallinnan kuntoarvio voi olla yli 100 %. Raportissa kunto on enintään 100 %.",
                "Elinkaaren energialaskureita ei ole. Kapasiteettimittaus perustuu jännitteen ja virran mittaukseen, "
                "eikä mittausta voi tallentaa tauolle latauksen aikana.",
                "Virran suunta varmistetaan varaustilan muutoksesta (noin 0,5 %-yksikköä ajoa tai latausta).",
                "Akun koko (50 tai 54 kWh) tarkistetaan autosta kennomäärän ja valmistenumeron vuosimallin perusteella.",
            ]),
            ("p", "<b>BYD (Atto 2, Atto 3, Dolphin, Dolphin Surf, Seal, Seal U ja Sealion 7)</b>"),
            ("ul", [
                "Kokeellisesti tuetut mallit: Atto 3 49,92 ja 60,48 kWh sekä Atto 3 EVO 74,8 kWh, Dolphin 44,9 ja 60,48 kWh, "
                "Dolphin Surf 30 ja 43,2 kWh, Atto 2 45,12 ja 64,8 kWh, Seal 82,56 kWh, Seal U 71,8 ja 87 kWh sekä "
                "Sealion 7 82,5 kWh. Kaikissa on BYD:n Blade-akku (LFP).",
                "Akunhallinta ilmoittaa kennojännitteet lohkoittain: kunkin lohkon matalimman ja korkeimman kennon "
                "jännitteen. Itsepurkaustestiä ei siksi voi tehdä.",
                "Akunhallinnan kapasiteettiarvion merkitystä ei ole vielä varmistettu, joten pikatarkastusta ja "
                "pika-ajotestiä ei tehdä. Akun kunto mitataan kapasiteettimittauksella tai ajotestillä.",
                "Kapasiteettimittausta ei voi tallentaa tauolle latauksen aikana. Anna latauksen jatkua mittauksen "
                "loppuun asti.",
                "LFP-akussa varaustilaa ei voi päätellä lepojännitteestä. Lataa akku täyteen ennen mittausta, jos "
                "mittausohje sitä pyytää.",
                "Valitse yhdistettäessä auton malli ja akun koko rekisteriotteen tai myyntitietojen mukaan.",
            ]),
            ("note", "Ajomäärään perustuva vertailu tehdään vain malleille, joista on riittävä vertailuaineisto. "
                     "Muilla malleilla raportissa ei ole tätä kohtaa."),
        ],
    },
    {
        "id": "krediitit", "otsikko": "Krediitit ja raportin tarkistus",
        "osat": [
            ("p", "Mittaukset maksetaan krediiteillä. Kunkin mittauksen hinta näkyy ennen aloitusta. Krediitit ostetaan "
                  "Android-sovelluksen <b>Krediitit</b>-sivulla Google Playn kautta. Krediitit veloitetaan, kun mittaus "
                  "aloitetaan.", PC),
            ("p", "Mittaukset maksetaan krediiteillä. Kunkin mittauksen hinta näkyy ennen aloitusta. Krediitit ostetaan "
                  "<b>Krediitit</b>-sivulla Google Playn kautta. Krediitit veloitetaan, kun mittaus aloitetaan.", AND),
            ("ul", [
                "<b>Raportin tunnus:</b> jokainen mittaus saa tunnuksen (esimerkiksi AK-7H2QK-M4XPC). Tunnus ja QR-koodi ovat "
                "raportin ensimmäisellä sivulla. QR-koodi avaa sivun akveri.fi/v/tunnus, jolla raportin vastaanottaja näkee "
                "rekisteröidyt tulokset ja voi verrata auton valmistenumeroa.",
                "<b>Aitous:</b> PDF-tiedostoa voi muokata, mutta tarkistussivun tietoja ei. Raportin vastaanottajan "
                "kannattaa aina verrata raportin lukuja tarkistussivuun. Rekisteröidyn raportin tunnistetietoja ei voi "
                "muuttaa, ja jos raportti lasketaan uudelleen uudemmalla versiolla, tarkistussivulla näkyy myös "
                "ensimmäinen tulos.",
                "<b>Rekisteröinti:</b> valmis mittaus rekisteröidään akveri.fi-palveluun automaattisesti, ja tulos näkyy heti "
                "rekisteröinnin jälkeen. Jos verkkoyhteyttä ei ole, rekisteröinti tehdään heti, kun yhteys palaa. Mittauksen "
                "aloittaminen vaatii verkkoyhteyden.",
                "<b>Järkevyystarkistus:</b> jos mittauksen tulos on mahdoton, esimerkiksi auton malli on valittu väärin, "
                "raporttia ei rekisteröidä ja krediitit palautetaan automaattisesti. Syy näkyy mittauksen sivulla.",
                "<b>Keskeytys:</b> jos mittaus keskeytyy heti alussa, sen krediitit palautuvat automaattisesti. "
                "Jos mittaus keskeytyy myöhemmin AKVERIsta johtuvasta syystä, lähetä mittauksen sivulta hyvityspyyntö.",
                "<b>Akun kunto ennen mittausta:</b> akun kunto ja kapasiteetti näkyvät mittauksen aikana ja raportissa, eivät "
                "yhteyden muodostamisen jälkeen ilman mittausta.",
                "<b>Uudelleenlaskenta:</b> kun AKVERI päivittyy, aiemman mittauksen voi laskea uudelleen ilman uutta krediittiä. "
                "Tarkistussivun tulos päivittyy samalla.",
            ]),
            ("p", "<b>Mitä tietoja akveri.fi-palveluun lähetetään</b>"),
            ("ul", [
                "Satunnainen tilitunnus, jolla krediitit pidetään tallessa. Tiliin ei liitetä nimeä, sähköpostia eikä puhelinnumeroa.",
                "Google Play -oston tunniste, jolla palvelu tarkistaa maksun Googlelta. Maksukortin tietoja AKVERI ei näe.",
                "Mittauksen yhteenveto: mittauksen tyyppi ja aika, auton merkki ja malli, valmistenumeron kolme ensimmäistä ja kuusi "
                "viimeistä merkkiä (koko numero vain tiivisteenä), mittarilukema, akun kunto ja kapasiteetti, mittauksen "
                "suorittaja, ohjelman versio ja raakadatan tarkiste.",
                "Hyvityspyynnössä kirjoittamasi kuvaus ja mittauksen tapahtumaloki.",
                "Anonyymi tilastorivi ohjelmiston kehittämiseen: merkki, malli, vuosimalli, akkutyyppi, mittaustyyppi, kuukausi, "
                "mittarilukema tuhansina kilometreinä ja tulokset. Rivillä ei ole tunnisteita, eikä sitä voi yhdistää raporttiin.",
            ]),
            ("p", "Rekisterikilpeä, auton omistajaa, lisätietoja, yrityksen tietoja, kuvia eikä mittausdataa lähetetä. Ne pysyvät "
                  "vain tällä laitteella ja mittaustiedostossa. Tarkemmin: akveri.fi/tietosuoja."),
            ("p", "<b>Tietosuoja</b>"),
            ("ul", [
                "<b>Lataa tietoni</b> (Krediitit): akveri.fi-palvelun kaikki tämän tilin tiedot yhtenä tiedostona.",
                "<b>Poista raportti palvelusta</b> (mittauksen sivu): raporttia ei voi sen jälkeen tarkistaa. Mittaus ja raportti "
                "säilyvät laitteella.",
                "<b>Poista tili</b> (Krediitit): tili ja sen krediitit poistuvat. Voit poistaa samalla rekisteröityjen raporttien "
                "tiedot. Krediittien kirjanpito säilyy kirjanpitolain edellyttämän ajan ilman muita tunnisteita.",
            ]),
            ("note", "Tili on tallennettu ohjelman tietoihin. Varmuuskopio sisältää tilin, joten kun palautat varmuuskopion uuteen "
                     "laitteeseen, krediitit siirtyvät mukana. Säilytä varmuuskopio huolellisesti."),
        ],
    },
    {
        "id": "autot", "otsikko": "Autot",
        "osat": [
            ("p", "Jokainen mitattava auto tallennetaan kerran. Ohjelma tunnistaa valmistenumerosta merkin, mallin, "
                  "vuosimallin ja valmistustehtaan ja valitsee niiden perusteella oikean mallipohjan. Jos valmistenumero "
                  "ei riitä akun koon tunnistamiseen, malli valitaan luettelosta."),
            ("p", "Ensimmäisessä mittauksessa ohjelma lukee akunhallinnasta akun tiedot, kuten kennoryhmien määrän ja "
                  "akun tyypin, ja tallentaa ne autolle. Jatkossa ohjelma käyttää näitä tietoja suoraan."),
            ("p", "Mittauksen voi aloittaa heti, kun yhteys toimii, vaikka auto ei olisi vielä lähettänyt valmistenumeroaan. "
                  "Valmistenumero tarkistetaan mittauksen aikana: jos se ei vastaa valittua autoa, mittaus keskeytetään, "
                  "eikä väärästä autosta tehdä raporttia."),
            ("ul", [
                "<b>Käyttöönottopäivä</b> tarvitaan akkutakuun voimassaolon laskemiseen. Sen löytää rekisteriotteesta.",
                "<b>Alkuperäinen kapasiteetti</b> kannattaa syöttää käsin vain, jos ohjelma pyytää sitä. Näin on mallissa, "
                "jonka akunhallinta ei ilmoita sitä itse.",
                "<b>Rekisterinumero</b> näkyy raportin etusivulla. Sitä ei voi lukea autosta, joten se syötetään käsin.",
                "Auton sivulla näkyvät kaikki sen mittaukset ja akun kunnon kehitys.",
            ]),
        ],
    },
    {
        "id": "pikatarkastus", "otsikko": "Pikatarkastus",
        "osat": [
            ("p", "Pikatarkastus kestää 1–3 minuuttia. Se lukee akunhallinnan arvion akun nykyisestä kunnosta ja "
                  "kapasiteetista, kennoryhmien jännitteet, lämpötilat ja auton ilmoittamat elinkaaritiedot. "
                  "Pikatarkastus sopii esimerkiksi kauppatilanteeseen."),
            ("ol", [
                "Valitse <b>Mittaus</b>-sivulla auto ja <b>Pikatarkastus</b>.",
                "Tarkista mittarilukema ja paina <b>Aloita mittaus</b>.",
                "Pidä auto paikallaan, kunnes raportti on valmis.",
            ]),
            ("note", "Jos auto on juuri ajettu tai ladattu, ohjelma odottaa ennen kennoryhmien vertailua, kunnes niiden jännitteet ovat tasaantuneet."),
        ],
    },
    {
        "id": "kapasiteetti", "otsikko": "Kapasiteettimittaus",
        "osat": [
            ("p", "Kapasiteettimittaus selvittää akun todellisen kapasiteetin. Akkuun latauksen aikana menevä energia "
                  "mitataan akun omasta jännitteestä ja virrasta koko latauksen ajan. Tulos ei riipu akunhallinnan "
                  "omasta arviosta, ja raportissa näkyy laskennan jokainen vaihe."),
            ("ol", [
                "<b>Aja akku tyhjäksi.</b> Paras tulos saadaan, kun lataus aloitetaan alle 10 %:n varauksesta. Raja voi olla enintään 15 %.",
                "<b>Huomioi lämpötila.</b> Vertailukelpoinen tulos saadaan, kun akku on 15–35 °C. Talvella mittaus tehdään lämpimässä tilassa tai heti ajon jälkeen.",
                "<b>Aloita mittaus.</b> Pysäköi auto latauspaikalle ja valitse <b>Mittaus</b>-sivulla <b>Kapasiteettimittaus</b>.",
                "<b>Lepo ennen latausta.</b> Akku lepää 30 minuuttia. Pidä auto hereillä, jotta sovitin saa virtaa. Ohjelma kertoo mittauksen aikana, miten se tehdään juuri tässä autossa.",
                "<b>Lataus.</b> Aseta latausrajaksi 100 % ja aloita tavallinen vaihtovirtalataus, enintään 11 kW. Ohjelma tunnistaa latauksen alun ja lopun itse.",
                "<b>Lepo latauksen jälkeen.</b> Älä käytä autoa 30 minuuttiin. Sen jälkeen ohjelma laskee tuloksen ja tekee raportin.",
            ]),
            ("ul", [
                "Pikalatausta ei käytetä, koska suuri virta lisää häviöitä ja lämpenemistä.",
                "Jos lataus keskeytyy, mittaus odottaa ja jatkuu, kun lataus jatkuu.",
                "Pidä auto hereillä tai latauksessa koko mittauksen ajan. Muissa merkeissä kuin Teslassa akunhallinta "
                "vastaa vain, kun auto on päällä (READY tai virta päällä) tai latautuu. Jos autosta ei saada tietoja "
                "viiteen minuuttiin, ohjelma lähettää ilmoituksen.",
                "Jos autosta ei saada hetkeen tietoja, katkon aikana akkuun mennyt energia täydennetään akunhallinnan tiedoista, ja asia merkitään raporttiin.",
                ("Ikkunan voi sulkea mittauksen ajaksi. Mittaus jatkuu taustalla, ja sen saa näkyviin avaamalla ohjelman uudelleen.", PC),
                ("Mittaus jatkuu taustalla, vaikka näyttö sammuu tai vaihdat toiseen sovellukseen.", AND),
            ]),
            ("note", "Kytke kannettava tietokone laturiin. Ohjelma estää tietokoneen lepotilan mittauksen aikana.", PC),
            ("note", "Mittaus kestää 8–14 tuntia, joten pidä puhelin laturissa koko ajan. Katso kohta <b>Puhelimen käyttö</b>.", AND),
        ],
    },
    {
        "id": "testit", "otsikko": "Mittaustyypit",
        "osat": [
            ("p", "AKVERIssa on kahdeksan mittausta. Ne on ryhmitelty sen mukaan, missä mittaus tehdään. "
                  "Akun kunto prosentteina saadaan kapasiteettimittauksesta, ajotestistä ja täydestä akkutestistä. "
                  "Muut mittaukset kertovat akusta asioita, joita kapasiteetti ei kerro. Mittaukset, joita auton "
                  "akunhallinnan tiedoilla ei voi tehdä, eivät ole valittavissa."),
            ("ul", [
                "<b>Pikatarkastus</b> (1–3 min): akunhallinnan kuntoarvio, kennoryhmien jännitteet, lämpötilat ja elinkaaritiedot.",
                "<b>Kapasiteettimittaus</b> (8–14 h): akun kapasiteetti mitattuna latauksen aikana.",
                "<b>Itsepurkaustesti</b> (yön yli): kennoryhmien jännitteiden muutos seisonnassa.",
                "<b>Täysi akkutesti</b> (1–2 päivää): kapasiteetti mitattuna sekä ajossa että latauksessa. Tarkin tulos.",
                "<b>Ajotesti</b> (yksi tai useampi ajokerta): kapasiteetti mitattuna tavallisessa ajossa.",
                "<b>Pika-ajotesti</b> (1–2 h): tarkistaa, vastaako akunhallinnan arvio ajossa mitattua.",
                "<b>Kuormitustesti</b> (noin 10 min): kennoryhmien sisäinen resistanssi kiihdytyksissä.",
                "<b>Pikalataustesti</b> (30–45 min): latausteho ja kennoryhmien tasaisuus pikalaturilla.",
            ]),
            ("note", "Raportti näyttää mitatun kunnon vain, kun mittaus täyttää tarkkuusvaatimuksen: kunnon epävarmuus "
                     "enintään ±3 %-yksikköä ja mittauksen laatu vähintään kohtalainen. Muuten raportti kertoo syyn, "
                     "ja kuntona näytetään auton akunhallinnan oma arvio."),
        ],
    },
    {
        "id": "ajotestit", "otsikko": "Ajotesti ja täysi akkutesti",
        "osat": [
            ("p", "Ajotestissä mitataan ajon aikana akusta otettu energia ja varaustilan muutos. Energia luetaan "
                  "akunhallinnan elinkaaren energialaskureista, tai jos autossa niitä ei ole, se lasketaan akun "
                  "jännitteestä ja virrasta. Varaustila luetaan levossa ennen ajoa ja sen jälkeen. Täydessä "
                  "akkutestissä ajoa seuraa lataus täyteen, ja tulos yhdistetään kahdesta riippumattomasta mittauksesta."),
            ("ol", [
                "<b>Lataa akku täyteen</b> edellisenä päivänä. Ajo aloitetaan vähintään 80 %:n varauksesta.",
                "<b>Aloita mittaus</b> pysäköitynä ja pidä auto hereillä, kunnes ohjelma ilmoittaa kennoryhmien jännitteiden tasaantuneen.",
                "<b>Aja tavalliseen tapaan.</b> Ajotestissä ajetaan enintään 10 %:n ja täydessä akkutestissä enintään 15 %:n varaukseen. Ohjelma ilmoittaa, kun tavoite on saavutettu.",
                "<b>Ajon voi jakaa useaan kertaan.</b> Kun pysäköit, valitse <b>Tallenna ja jatka myöhemmin</b> ja sulje ohjelma. Seuraavalla ajokerralla kytke sovitin ja valitse Mittaus-sivulla <b>Jatka mittausta</b>. Voit tarvittaessa ladata ajojen välissä, sillä lataus jätetään laskennan ulkopuolelle.",
                "<b>Pysäköi lopuksi</b> ja anna akun levätä. Täydessä akkutestissä aloita sen jälkeen lataus täyteen kuten kapasiteettimittauksessa.",
            ]),
            ("ul", [
                "Jos autoa ladataan ajojen välissä tai yhteys autoon katkeaa ajon aikana, mittaus jaetaan ajojaksoihin. Lataus ja mittaamaton ajo jätetään laskennan ulkopuolelle, ja mittaus jatkuu, kun varaustila ja energiatiedot on luettu uudelleen.",
                "Jos yhteys autoon katkeaa ajon aikana, ohjelma hälyttää heti. Tarkista silloin sovittimen ja johdon kiinnitys.",
                "Jos ajo jakautuu niin moneen osaan, ettei raportin tarkkuusvaatimusta voi enää saavuttaa, ohjelma päättää ajotestin heti ja kertoo syyn. Ajotestiä ei myöskään aloiteta, jos lähtövaraus on liian pieni tarkkaan tulokseen.",
                "Pika-ajotesti on lyhyt ajo, jolla tarkistetaan akunhallinnan arvio. Lyhyen ajon varaustilan muutos ei riitä tarkkaan kuntoprosenttiin, joten pika-ajotesti ei anna omaa kuntoa.",
            ]),
            ("note", "Älä käytä ohjelmaa ajon aikana. Aseta tietokone niin, ettei se liiku ajossa, ja noudata liikennesääntöjä.", PC),
            ("note", "Älä käytä sovellusta ajon aikana. Aseta puhelin telineeseen tai paikkaan, jossa se ei liiku ajossa, ja noudata liikennesääntöjä.", AND),
        ],
    },
    {
        "id": "muut_testit", "otsikko": "Kuormitus-, pikalataus- ja itsepurkaustesti",
        "osat": [
            ("p", "<b>Kuormitustesti.</b> Kun akusta otetaan suuri virta, kunkin kennoryhmän jännite laskee sen sisäisen "
                  "resistanssin mukaan. Tee turvallisessa paikassa kuusi reipasta kiihdytystä, esimerkiksi 30–80 km/h. "
                  "Ohjelma laskee kiihdytykset itse ja päättää mittauksen, kun pysäköit. Muita selvästi suurempi "
                  "resistanssi viittaa heikentyneeseen kennoryhmään tai liitokseen. Resistanssi riippuu voimakkaasti "
                  "lämpötilasta ja varaustilasta, joten testi aloitetaan vain vertailukelpoisissa olosuhteissa: varaus "
                  "40–80 %, akun lämpötila 10–30 °C ja kennojen lämpötilaero alle 2 °C. Jos ehto ei täyty, ohjelma "
                  "kertoo syyn. Kylmän akun voi lämmittää ajamalla tai esilämmittämällä auton."),
            ("p", "<b>Pikalataustesti.</b> Aloita alle 30 %:n varauksesta. Jos auto esilämmittää akun pikalatausta varten, "
                  "valitse pikalaturi auton navigaattorista. Anna latauksen jatkua vähintään 80 %:iin. Raporttiin tulee "
                  "latauskäyrä, huipputeho, latausaika 20 → 80 % ja kennoryhmien suurin jännite-ero latauksen aikana. "
                  "Latausteho riippuu myös laturista ja akun lämpötilasta."),
            ("p", "<b>Itsepurkaustesti.</b> Aloita illalla. Auto lepää 30 minuuttia, minkä jälkeen ohjelma lukee "
                  "kaikkien kennoryhmien jännitteet. Valitse <b>Tallenna ja jatka myöhemmin</b>, sulje ohjelma ja anna auton "
                  "seistä yön yli. Aamulla herätä auto, kytke sovitin ja valitse <b>Jatka mittausta</b>. Älä aja tai lataa autoa "
                  "seisonnan aikana. Testi vaatii, että akunhallinta ilmoittaa kennojännitteet 1 mV:n tarkkuudella. "
                  "Kun jännite ilmoitetaan 1 mV:n portain (Volkswagen-konsernin MEB-autot, Nissan Leaf ja Ariya), "
                  "seisonta kestää vähintään 12 tuntia, jotta todellinen vuoto erottuu mittaustarkkuuden aiheuttamasta "
                  "pyöristyksestä."),
            ("p", "<b>LFP-akut</b> (esimerkiksi osa Tesla Model 3- ja Model Y -malleista sekä MG4 ja MG ZS EV 51 kWh): "
                  "LFP-kennon lepojännite muuttuu keskimmäisillä varaustiloilla hyvin vähän. Tee itsepurkaustesti heti "
                  "täyteen latauksen jälkeen, yli 90 %:n varauksessa. Muuten raportti kertoo, ettei tulosta voitu mitata "
                  "luotettavasti."),
            ("note", "Itsepurkaustesti vertaa kennoryhmiä toisiinsa, joten auton oma kulutus ei vaikuta tulokseen. "
                     "Mittauksen havaitsemisraja näkyy raportissa. Mitä pidempi seisonta, sitä pienempi poikkeama havaitaan."),
        ],
    },
    {
        "id": "raportti", "otsikko": "Raportti ja tulosten tulkinta",
        "osat": [
            ("p", "Raportti on kaksiosainen. <b>Pääsivuilla</b> (yleensä 4–6 sivua) ovat akun kunto ja tärkeimmät "
                  "tunnusluvut, tulokset luokkineen, mittauksen tulos kaavioineen ja kennoryhmien jännitteet. Kaikkien "
                  "kennoryhmien jännitteet ovat lisäsivulla taulukkona. "
                  "<b>Teknisessä liitteessä</b> ovat mittauksen vaiheet, mittaustarkkuuden erittely, "
                  "akunhallinnan tiedot, menetelmäkuvaus ja sanasto."),
            ("ul", [
                "<b>Akun kunto (SOH)</b> on nykyinen kapasiteetti prosentteina alkuperäisestä. Luokat: vähintään 90 % on erinomainen, 80–90 % hyvä ja alle 80 % heikentynyt. Raportti vertaa kuntoa auton merkin akkutakuun rajaan, joka on yleensä 70 %.",
                "<b>Kennoryhmien jännite-ero</b> levossa: alle 15 mV erinomainen, alle 30 mV hyvä ja alle 50 mV tyydyttävä. Suurempi ero tai yksittäinen poikkeava ryhmä kannattaa tarkistaa.",
                "Raja-arvot perustuvat käytettyjen sähköautojen laajaan akkutestiaineistoon (tyypillinen ero noin 8 mV, yli 50 mV vaatii selvittelyä, yli 100 mV viittaa vikaan) sekä akkujärjestelmien täyden latauksen ohjearvoihin (enintään 30 mV hyväksyttävä, vähintään 50 mV vaatii tasauslatauksen).",
                "<b>Jyrkkä alue ja LFP-akku</b>: alle 20 %:n varauksessa kennojännite muuttuu jyrkästi, joten ero on luonnostaan suurempi. LFP-akun jännite on keskivarauksella lähes tasainen, mutta nousee täyden ja laskee tyhjän lähellä hyvin jyrkästi, joten LFP-akun ero on luonnostaan suurempi myös täyteen ladattuna. Se on akkukemian ominaisuus eikä vika. Näillä alueilla rajat ovat alle 50 mV hyvä ja alle 100 mV tyydyttävä. LFP-akun keskivarauksella pieni ero ei yksin todista tasapainoa, joten luokaksi annetaan enintään hyvä.",
                "<b>Mittaustarkkuus</b> (±) kertoo, kuinka paljon mitattu kapasiteetti voi poiketa todellisesta. Se pienenee, kun lataus aloitetaan matalasta varauksesta ja lepojaksot pidetään täysimittaisina.",
                "<b>Vertailu ajomäärään</b> kertoo, onko kapasiteetin alenema keskimääräinen, pienempi vai suurempi kuin samalla ajomäärällä yleensä. Se tehdään malleille, joista on riittävä vertailuaineisto.",
            ]),
            ("p", "Raportissa kerrotaan tietojen alkuperä: tiedot luetaan auton omasta akunhallintajärjestelmästä, "
                  "eikä AKVERI muuta niitä. Pikatarkastuksen kunto ja kapasiteetti ovat auton akunhallinnan ilmoittamia. "
                  "Kapasiteettimittauksessa ja ajotesteissä tulos perustuu auton omiin jännite- ja virtamittauksiin, "
                  "varaustilaan ja energialaskureihin. "
                  "Raportti kuvaa akun tilaa mittaushetkellä, eikä se ole valmistajan lausunto."),
            ("p", "Jokaisen raportin tiedot voidaan todentaa. Kaikki mittauksen aikana vastaanotetut viestit "
                  "tallennetaan muuttamattomina, ja raporttiin merkitään niiden tarkiste. Mittauksen sivulla "
                  "<b>Tarkista raakadata</b> varmistaa, ettei aineistoa ole muutettu."),
            ("ul", [
                "<b>Tulosten alkuperä</b> kerrotaan jokaisen raportin etusivulla: tulokset on luettu auton akunhallinnasta, ja AKVERI on laskenut ja varmentanut ne. Mittauksen suorittaja ei voi muuttaa tuloksia.",
                "<b>Mittauksen suorittaja</b> (nimi tai yritys) kirjoitetaan mittausta aloitettaessa. Se näkyy raportissa ja akveri.fi:n tarkistussivulla, eikä sitä voi muuttaa raportin rekisteröinnin jälkeen.",
                "<b>Vastuunrajaus</b> on etusivun alareunassa: raportti kuvaa akun tilaa mittaushetkellä, se ei ole takuu, ja ohjelmiston toimittaja ei vastaa mittauksen suorittamisesta eikä tuloksiin perustuvista päätöksistä.",
                "<b>Testin numero</b> ja sivunumero muodossa <b>Sivu 3/14</b> ovat jokaisen sivun alareunassa, joten irrallinen sivu yhdistyy oikeaan raporttiin ja puuttuva sivu huomataan. Raakadatan tarkiste on teknisessä liitteessä.",
            ]),
        ],
    },
    {
        "id": "android", "otsikko": "AKVERI Android-puhelimessa", "alusta": PC,
        "osat": [
            ("p", "Android-sovelluksella koko mittauksen voi tehdä pelkällä puhelimella tai tabletilla. Sovelluksessa "
                  "on samat toiminnot, mittaukset ja raportit kuin tietokoneohjelmassa. Krediitit ostetaan sovelluksessa."),
            ("ul", [
                "USB-sovitin (EX) kytketään puhelimeen OTG-sovittimella. Bluetooth-sovitin (MX+, LX) paritetaan puhelimen Bluetooth-asetuksista.",
                "Kapasiteettimittauksessa puhelimen on oltava laturissa koko mittauksen ajan.",
            ]),
        ],
    },
    {
        "id": "puhelin", "otsikko": "Puhelimen käyttö", "alusta": AND,
        "osat": [
            ("ol", [
                "<b>USB:</b> kytke lukulaite (suositus OBDLink EX) auton diagnostiikkaliittimeen ja OTG-sovittimella puhelimeen. Kun Android kysyy, saako AKVERI käyttää sovitinta, valitse <b>Salli</b>.",
                "<b>Bluetooth:</b> kytke lukulaite autoon ja muodosta pari puhelimen Bluetooth-asetuksista. Salli AKVERIlle lähellä olevien laitteiden käyttö, kun sovellus kysyy.",
                "Paina <b>Yleiskuva</b>-sivulla <b>Yhdistä autoon</b>.",
            ]),
            ("ul", [
                "Mittauksen aikana ilmoitusalueella näkyy merkintä <b>AKVERI mittaa</b>. Mittaus jatkuu, vaikka näyttö sammuu tai vaihdat toiseen sovellukseen.",
                "Kapasiteettimittaus kestää 8–14 tuntia, joten puhelimen on oltava laturissa. Bluetooth-sovittimen kanssa puhelimen voi pitää suoraan laturissa. Koska EX käyttää puhelimen USB-portin, tarvitaan sen kanssa OTG-sovitin, jossa on latausportti (USB-C-hubi, jossa lataus läpi eli PD).",
                "Raportit ja mittaustiedostot tallentuvat puhelimen <b>Lataukset/AKVERI</b>-kansioon, josta ne voi jakaa sähköpostilla tai viestillä.",
                "OTG-sovittimen pitää sopia puhelimen liitäntään (USB-C tai micro-USB). Jos puhelin ei tue USB-laitteita (OTG), käytä Bluetooth-sovitinta (MX+ tai LX).",
                "Pitkissä mittauksissa salli AKVERIn toimia taustalla: valitse puhelimen virransäästöasetuksista AKVERI ja Älä optimoi (tai Rajoittamaton). Muuten virransäästö voi pysäyttää mittauksen esimerkiksi yön aikana. AKVERI muistuttaa tästä mittausta aloitettaessa.",
            ]),
            ("note", "Kaikki OTG-sovittimet eivät välitä dataa ja latausvirtaa yhtä aikaa. Valitse OTG-tuettu sovitin, jossa on PD-latausportti. Jos EX ei näy, kokeile toista sovitinta tai kaapelia. Lyhyeen pikatarkastukseen riittää tavallinen OTG-sovitin."),
        ],
    },
    {
        "id": "laite_mittauksessa", "otsikko": "Laitteen käyttö mittauksen aikana",
        "osat": [
            ("p", "Mittaus jatkuu, vaikka näyttö sammuu tai laitetta käytetään muuhun. Pitkä mittaus pysähtyy vain, jos "
                  "AKVERI suljetaan, laitteen akku loppuu, laite menee lepotilaan tai käynnistyy uudelleen tai yhteys "
                  "lukulaitteeseen katkeaa pitkäksi aikaa."),
            ("ul", [
                ("Puhelinta voi käyttää muihin sovelluksiin mittauksen aikana. Älä sulje AKVERIa sovellusvalikosta pyyhkäisemällä "
                 "äläkä pakota sitä pysähtymään. Pidä puhelin laturissa pitkien mittausten ajan.", AND),
                ("AKVERI hälyttää äänellä ja ilmoituksella, jos puhelimen akku on mittauksen aikana alle 20 % eikä puhelin lataudu.", AND),
                ("Tietokonetta voi käyttää muuhun mittauksen aikana, ja näyttö saa sammua: AKVERI estää lepotilaan siirtymisen "
                 "mittauksen ajaksi. Älä sulje kannettavan kantta, jos tietokone on asetettu menemään lepotilaan kannen sulkeutuessa. "
                 "AKVERI kertoo asetuksesta mittausta aloitettaessa.", PC),
                ("Asenna odottavat Windows-päivitykset ennen pitkää mittausta, jotta tietokone ei käynnisty uudelleen kesken mittauksen. "
                 "Pidä kannettava verkkovirrassa. AKVERI hälyttää, jos akku on alle 20 % eikä tietokone lataudu.", PC),
                "<b>Bluetooth-lukulaite</b> pysyy yhteydessä, kun laite on muutaman metrin päässä autosta. Lukulaitteen "
                "omaa virransäästöä ei tarvitse kytkeä pois: yhtäjaksoinen tiedonsiirto pitää sen hereillä. Jos yhteys "
                "katkeaa, AKVERI yhdistää uudelleen, ja mittaus jatkuu, kun yhteys palaa.",
                ("<b>USB-lukulaite</b> varaa puhelimen USB-portin. Käytä OTG-sovitinta, jossa on latausportti (PD), jotta "
                 "puhelin latautuu mittauksen aikana.", AND),
            ]),
            ("note", "Jos AKVERI suljetaan kesken mittauksen, sovellus kertoo siitä seuraavan kerran avattaessa. Kapasiteettimittausta "
                     "ja muita jatkettavia mittauksia voi jatkaa samasta kohdasta Mittaus-sivulta, kun lukulaite kytketään samaan autoon."),
        ],
    },
    {
        "id": "yllapito", "otsikko": "Päivitys ja varmuuskopiot",
        "osat": [
            ("p", "<b>Päivitys:</b> uusi asennusohjelma ajetaan vanhan päälle. Autot, mittaukset, raportit, asetukset "
                  "ja krediitit säilyvät.", PC),
            ("p", "<b>Päivitys:</b> Google Play päivittää AKVERIn. Autot, mittaukset, raportit, asetukset ja krediitit "
                  "säilyvät.", AND),
            ("p", "<b>Mittaustiedostot:</b> jokainen valmis mittaus tallennetaan automaattisesti mittaustiedostona "
                  "(.akveri) ja PDF-raporttina kansioon Tiedostot/AKVERI/Mittaukset. Kansion voi vaihtaa Asetukset-sivulla. "
                  "Mittaustiedosto sisältää kaikki mittauksen tiedot ja raakadatan, ja sen voi avata millä tahansa "
                  "laitteella, jolle AKVERI on asennettu, kohdasta <b>Mittaukset → Avaa mittaustiedosto</b>.", PC),
            ("p", "<b>Mittaustiedostot:</b> jokainen valmis mittaus tallennetaan automaattisesti mittaustiedostona "
                  "(.akveri) ja PDF-raporttina puhelimen Lataukset/AKVERI-kansioon. Mittaustiedosto sisältää kaikki "
                  "mittauksen tiedot ja raakadatan, ja sen voi avata millä tahansa laitteella, jolle AKVERI on "
                  "asennettu, kohdasta <b>Mittaukset → Avaa mittaustiedosto</b>.", AND),
            ("p", "<b>Varmuuskopio:</b> ohjelma tekee varmuuskopion automaattisesti kerran viikossa ja säilyttää "
                  "viisi uusinta. Voit tehdä varmuuskopion myös itse <b>Asetukset</b>-sivulla ja tallentaa sen "
                  "esimerkiksi muistitikulle. Palautuksessa nykyiset tiedot siirretään ensin talteen, joten mitään ei menetetä.", PC),
            ("p", "<b>Varmuuskopio:</b> sovellus tekee varmuuskopion automaattisesti kerran viikossa ja säilyttää "
                  "viisi uusinta. Voit tehdä varmuuskopion myös itse <b>Asetukset</b>-sivulla ja jakaa sen esimerkiksi "
                  "omaan sähköpostiisi tai pilvitallennukseen. Palautuksessa nykyiset tiedot siirretään ensin talteen, "
                  "joten mitään ei menetetä.", AND),
            ("note", "Ota varmuuskopio ennen kuin poistat sovelluksen tai vaihdat puhelinta. Sovelluksen poistaminen poistaa "
                     "myös sen tiedot ja krediittitilin.", AND),
        ],
    },
    {
        "id": "ongelmat", "otsikko": "Ongelmatilanteet",
        "osat": [
            ("ul", [
                ("<b>Sovitinta ei löydy:</b> irrota ja kytke USB-kaapeli uudelleen ja paina Päivitä portit. Jos sovitin ei vieläkään näy, asenna FTDI:n VCP-ajuri valmistajan sivuilta (ftdichip.com).", PC),
                ("<b>Sovitinta ei löydy:</b> USB-sovittimessa irrota ja kytke OTG-sovitin uudelleen ja valitse Salli, kun Android kysyy lupaa. Bluetooth-sovittimessa tarkista, että sovitin on paritettu ja että AKVERIlla on lupa lähellä oleviin laitteisiin.", AND),
                "<b>Auto ei vastaa:</b> auto on lepotilassa. Teslassa herätä auto avaamalla ovi tai käynnistämällä ilmastointi. Muissa merkeissä kytke auto päälle (READY) tai virta päälle.",
                "<b>Akun tiedot puuttuvat yhteystestistä:</b> tarkista, että Auto-luettelosta on valittu oikea malli. Teslassa paina <b>Kartoita väylä</b>: jos liitännässä liikkuu vain muutama viesti, kuten nopeus ja virtatila, sovitin on kytketty jalkatilan liitäntään. Kytke se diagnostiikkaliittimeen välikaapelilla.",
                ("<b>Ohjelma ei käynnisty:</b> aja asennus uudelleen. Tiedot säilyvät.", PC),
                ("<b>Sovellus ei käynnisty:</b> sulje sovellus kokonaan ja avaa se uudelleen. Jos ongelma jatkuu, päivitä sovellus Google Playssa.", AND),
            ]),
        ],
    },
]

SANASTO = [
    ("Brutto", "Akun koko energiasisältö, jonka akunhallinta ilmoittaa (täyden akun energia). Sisältää suojavaran."),
    ("Netto", "Käytettävissä oleva energia: brutto vähennettynä akunhallinnan suojavaralla."),
    ("Akun kunto (SOH)", "Akun nykyinen kapasiteetti prosentteina alkuperäisestä kapasiteetista."),
    ("Kapasiteetti", "Energiamäärä, jonka täysi akku sisältää, kilowattitunteina (kWh). Raportissa kapasiteetti on bruttoarvo."),
    ("Käytettävä energia", "Sama kuin nettokapasiteetti: kapasiteetti vähennettynä suojavaralla. Tämä energia on ajossa käytettävissä."),
    ("Suojavara", "Akunhallinnan varaama energia, jota ei anneta käyttöön. Se suojaa akkua syväpurkaukselta."),
    ("Kennoryhmä", "Rinnan kytkettyjen kennojen ryhmä tai yksittäinen kenno, merkistä riippuen. Sähköauton akussa on tavallisesti 84–192 sarjaan kytkettyä ryhmää."),
    ("Jännite-ero", "Suurimman ja pienimmän kennoryhmän jännitteen ero. Pieni ero kertoo tasaisesti varautuneesta akusta."),
    ("Lepojännite", "Kennon jännite, kun akusta ei ole hetkeen otettu eikä siihen ole ladattu virtaa."),
    ("Akunhallinta (BMS)", "Akun ohjausjärjestelmä, joka valvoo kennoja ja laskee akun varaustilan ja energian."),
    ("Varaustila", "Akun varaus prosentteina. Raportissa käytetään kennoryhmien keskiarvoa, joka sisältää suojavaran."),
    ("Sisäinen resistanssi", "Akun sisäinen vastus. Siinä syntyy latauksessa lämpöä, joka ei varastoidu akkuun."),
    ("Epävarmuus", "Arvio siitä, kuinka paljon mitattu tulos voi poiketa todellisesta arvosta."),
    ("Tarkiste", "Raakadatasta laskettu tunniste, jonka avulla voidaan todentaa, ettei aineistoa ole muutettu."),
    ("Elinkaaren energialaskurit", "Akunhallinnan laskurit, jotka kertovat akusta otetun ja siihen ladatun energian koko akun käyttöiän ajalta."),
    ("Itsepurkautuminen", "Kennoryhmän varauksen hidas väheneminen seisonnassa. Muita nopeampi itsepurkautuminen viittaa sisäiseen vuotoon."),
    ("Havaitsemisraja", "Pienin poikkeama, jonka mittaus pystyy luotettavasti erottamaan mittauskohinasta."),
]
SANASTO.sort(key=lambda x: x[0].lower())


# Myynti hyllyllä (hallinnan asetus): ohjeessa ei puhuta krediiteistä, ostoista eikä hyvityksistä. Kokonaiset tekstit
# korvataan tai jätetään pois (None), ja pidemmistä teksteistä korvataan osat. Testi varmistaa, että jokainen kohta löytyy.
HYLLY_OTSIKOT = {"Krediitit ja raportin tarkistus": "Raportin tarkistus"}
HYLLY_KOKONAISET = {
    "Mittaukset maksetaan krediiteillä. Kunkin mittauksen hinta näkyy ennen aloitusta. Krediitit ostetaan "
    "Android-sovelluksen <b>Krediitit</b>-sivulla Google Playn kautta. Krediitit veloitetaan, kun mittaus aloitetaan.": None,
    "Mittaukset maksetaan krediiteillä. Kunkin mittauksen hinta näkyy ennen aloitusta. Krediitit ostetaan "
    "<b>Krediitit</b>-sivulla Google Playn kautta. Krediitit veloitetaan, kun mittaus aloitetaan.": None,
    "<b>Järkevyystarkistus:</b> jos mittauksen tulos on mahdoton, esimerkiksi auton malli on valittu väärin, "
    "raporttia ei rekisteröidä ja krediitit palautetaan automaattisesti. Syy näkyy mittauksen sivulla.":
        "<b>Järkevyystarkistus:</b> jos mittauksen tulos on mahdoton, esimerkiksi auton malli on valittu väärin, "
        "raporttia ei rekisteröidä. Syy näkyy mittauksen sivulla.",
    "<b>Keskeytys:</b> jos mittaus keskeytyy heti alussa, sen krediitit palautuvat automaattisesti. "
    "Jos mittaus keskeytyy myöhemmin AKVERIsta johtuvasta syystä, lähetä mittauksen sivulta hyvityspyyntö.":
        "<b>Keskeytys:</b> keskeytetystä mittauksesta ei tehdä raporttia.",
    "<b>Uudelleenlaskenta:</b> kun AKVERI päivittyy, aiemman mittauksen voi laskea uudelleen ilman uutta krediittiä. "
    "Tarkistussivun tulos päivittyy samalla.":
        "<b>Uudelleenlaskenta:</b> kun AKVERI päivittyy, aiemman mittauksen voi laskea uudelleen. "
        "Tarkistussivun tulos päivittyy samalla.",
    "Satunnainen tilitunnus, jolla krediitit pidetään tallessa. Tiliin ei liitetä nimeä, sähköpostia eikä puhelinnumeroa.":
        "Satunnainen tilitunnus, joka yksilöi sovelluksen tilin. Tiliin ei liitetä nimeä, sähköpostia eikä puhelinnumeroa.",
    "Google Play -oston tunniste, jolla palvelu tarkistaa maksun Googlelta. Maksukortin tietoja AKVERI ei näe.": None,
    "Hyvityspyynnössä kirjoittamasi kuvaus ja mittauksen tapahtumaloki.": None,
    "<b>Lataa tietoni</b> (Krediitit): akveri.fi-palvelun kaikki tämän tilin tiedot yhtenä tiedostona.":
        "<b>Lataa tietoni</b> (Tili): akveri.fi-palvelun kaikki tämän tilin tiedot yhtenä tiedostona.",
    "<b>Poista tili</b> (Krediitit): tili ja sen krediitit poistuvat. Voit poistaa samalla rekisteröityjen raporttien "
    "tiedot. Krediittien kirjanpito säilyy kirjanpitolain edellyttämän ajan ilman muita tunnisteita.":
        "<b>Poista tili</b> (Tili): tili poistuu. Voit poistaa samalla rekisteröityjen raporttien tiedot.",
    "Tili on tallennettu ohjelman tietoihin. Varmuuskopio sisältää tilin, joten kun palautat varmuuskopion uuteen "
    "laitteeseen, krediitit siirtyvät mukana. Säilytä varmuuskopio huolellisesti.":
        "Tili on tallennettu ohjelman tietoihin. Varmuuskopio sisältää tilin, joten kun palautat varmuuskopion uuteen "
        "laitteeseen, tili siirtyy mukana. Säilytä varmuuskopio huolellisesti.",
}
HYLLY_OSAT = [
    (" Krediitit ostetaan sovelluksessa.", ""),
    ("Autot, mittaukset, raportit, asetukset ja krediitit säilyvät.", "Autot, mittaukset, raportit ja asetukset säilyvät."),
    ("Autot, mittaukset, raportit, asetukset "
     "ja krediitit säilyvät.", "Autot, mittaukset, raportit ja asetukset säilyvät."),
    ("myös sen tiedot ja krediittitilin.", "myös sen tiedot ja tilin."),
]


def _hyllyksi(teksti: str) -> str | None:
    if teksti in HYLLY_KOKONAISET:
        return HYLLY_KOKONAISET[teksti]
    for mista, mihin in HYLLY_OSAT:
        teksti = teksti.replace(mista, mihin)
    return teksti


def _alusta(alusta: str | None) -> str:
    return AND if alusta == "android" else PC


def osiot(alusta: str | None = None, hylly: bool = False) -> list[dict]:
    """Ohjeen osiot alustalle suodatettuina: (laji, sisältö) ja listat merkkijonoina. hylly: myynti hyllyllä."""
    a = _alusta(alusta)
    out = []
    for sec in OHJE:
        if sec.get("alusta") not in (None, a):
            continue
        osat = []
        for osa in sec["osat"]:
            kind, body = osa[0], osa[1]
            if len(osa) > 2 and osa[2] != a:
                continue
            if isinstance(body, list):
                body = [x[0] if isinstance(x, tuple) else x for x in body
                        if not (isinstance(x, tuple) and x[1] != a)]
            if hylly:
                if isinstance(body, list):
                    body = [y for y in (_hyllyksi(x) for x in body) if y]
                else:
                    body = _hyllyksi(body)
                    if body is None:
                        continue
            osat.append((kind, body))
        otsikko = HYLLY_OTSIKOT.get(sec["otsikko"], sec["otsikko"]) if hylly else sec["otsikko"]
        out.append({"id": sec["id"], "otsikko": otsikko, "osat": osat})
    return out


def as_html(alusta: str | None = None, hylly: bool = False) -> list[dict]:
    out = []
    for sec in osiot(alusta, hylly):
        html = []
        for kind, body in sec["osat"]:
            if kind == "p":
                html.append(f"<p>{body}</p>")
            elif kind == "note":
                html.append(f'<div class="notice">{body}</div>')
            else:
                tag = "ol" if kind == "ol" else "ul"
                html.append(f"<{tag}>" + "".join(f"<li>{x}</li>" for x in body) + f"</{tag}>")
        out.append({"id": sec["id"], "otsikko": sec["otsikko"], "html": "".join(html)})
    out.append({"id": "sanasto", "otsikko": "Sanasto",
                "html": "<dl class='gloss'>" + "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in SANASTO) + "</dl>"})
    return out


def build_pdf(path, settings=None, alusta=None, hylly=False):
    from . import kielet  # noqa: PLC0415  ohje ohjelman kielellä

    def _P(text, *a, **kw):
        return Paragraph(kielet.t_html(text), *a, **kw)
    """Käyttöohje PDF-muodossa."""
    from reportlab.platypus import (KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate,
                                    Spacer, Table, TableStyle)
    from reportlab.lib.units import mm
    from reportlab.lib.pagesizes import A4
    from . import NIMI, VERSIO
    from .report import ST, LINE, PANEL, INK, MUTED  # rekisteröi myös fontit

    def footer(c, d):
        c.saveState()
        c.setFont("Inter", 7)
        c.setFillColor(MUTED)
        c.drawString(18 * mm, 10 * mm, f"{NIMI} {VERSIO} · " + kielet.t("Käyttöohje"))
        c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Sivu {d.page}")
        c.restoreState()

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm, title=f"{NIMI} – käyttöohje", author=NIMI)
    E = [_P(f"{NIMI}", ST["h1"]), _P("Käyttöohje", ST["sub"]), Spacer(1, 4 * mm),
         _P(f"Versio {VERSIO}", ST["small"]), Spacer(1, 8 * mm)]
    E.append(_P("Sisältö", ST["h3"]))
    OSIOT = osiot(alusta, hylly)
    for i, sec in enumerate(OSIOT, 1):
        E.append(_P(f"{i}. {sec['otsikko']}", ST["body"]))
    E.append(_P(f"{len(OSIOT) + 1}. Sanasto", ST["body"]))
    E.append(PageBreak())
    for i, sec in enumerate(OSIOT, 1):
        block = [_P(f"{i}. {sec['otsikko']}", ST["h2"])]
        for kind, body in sec["osat"]:
            if kind == "p":
                block.append(_P(body, ST["body"]))
                block.append(Spacer(1, 2 * mm))
            elif kind == "note":
                t = Table([[_P(body, ST["smallink"])]], colWidths=[A4[0] - 36 * mm])
                t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PANEL),
                                       ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                                       ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
                block += [t, Spacer(1, 2 * mm)]
            else:
                items = [ListItem(_P(x, ST["body"]), leftIndent=14) for x in body]
                block.append(ListFlowable(items, bulletType="1" if kind == "ol" else "bullet",
                                          start="1" if kind == "ol" else None, bulletFontName="Inter",
                                          bulletFormat="%s." if kind == "ol" else None,
                                          bulletFontSize=9, leftIndent=14,
                                          bulletColor=INK if kind == "ol" else MUTED))
                block.append(Spacer(1, 2 * mm))
        E.append(KeepTogether(block[:3]))
        E += block[3:]
        E.append(Spacer(1, 5 * mm))
    E.append(_P(f"{len(OSIOT) + 1}. Sanasto", ST["h2"]))
    rows = [[_P(a, ST["cellb"]), _P(b, ST["cell"])] for a, b in SANASTO]
    t = Table(rows, colWidths=[48 * mm, A4[0] - 36 * mm - 48 * mm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    E.append(t)
    doc.build(E, onFirstPage=footer, onLaterPages=footer)
    return path
