# AKVERI-palvelin (akveri.fi)

Palvelin hoitaa neljä asiaa:

1. **Esittelysivusto** – etusivu, hinnat, käyttöehdot, tietosuojaseloste ja yhteystiedot. Asennustiedostoja ei jaeta sivustolla: sovellus ladataan vain Google Playsta.
   Sivut ovat suomeksi, englanniksi (/en) ja ruotsiksi (/sv). Etusivun tekstit ovat tiedostossa `etusivu.js` ja muiden sivujen tekstit tiedostossa `sivut.js`; muutoksen jälkeen aja `node etusivu.js` ja `node sivut.js`. Hallinnassa muokattu käyttöehtojen tai tietosuojaselosteen teksti näkyy suomenkielisellä sivulla; englannin- ja ruotsinkieliset versiot päivitetään `sivut.js`-tiedostoon.
2. **Raportin tarkistus** – `akveri.fi/v/<tunnus>`. Raportin QR-koodi avaa tämän sivun. Sivulla näkyvät palvelimelle rekisteröidyt tiedot, ja ostaja voi verrata auton valmistenumeroa.
3. **Krediittirajapinta sovellukselle** (`/api/v1/...`) – tilit, Google Play -ostojen tarkistus, testiluvat ja raporttien rekisteröinti.
4. **Omistajan hallinta** – `akveri.fi/hallinta`, salasana ja kaksivaiheinen tunnistus. Ei linkkiä julkisilta sivuilta.

Ei ulkoisia riippuvuuksia. Vaatii Node 22:n tai uudemman (testit ajetaan versioilla 22 ja 24).

## Krediittien logiikka

- Yksi krediitti = yksi mittaus ja sen raportti. Uudella tilillä ei ole krediittejä.
- Krediitit ostetaan sovelluksessa Google Playn kautta. Palvelin tarkistaa jokaisen oston Googlelta ennen kuin krediitit lisätään. Sama osto hyvittyy vain kerran ja vain sille tilille, jolle se tehtiin.
- Mittauksen alussa sovellus varaa testiluvan: krediitti veloitetaan ja testi saa tunnuksen (esim. `AK-7H2QK-M4XPC`). Ilman lupaa sovellus ei aloita mittausta oikeasta autosta.
- Mittauksen lopuksi sovellus rekisteröi raportin yhteenvedon. Vain rekisteröity raportti näkyy tarkistussivulla kelvollisena. Yksi lupa kelpaa yhteen mittaukseen (raakadatan tarkiste sidotaan lupaan).
- Jos mittaus keskeytyy perumisajan sisällä (oletus 60 min), sovellus perii luvan ja krediitti palautuu. Myöhemmin keskeytyneestä mittauksesta sovellus lähettää hyvityspyynnön, jonka käsittelet hallinnassa (Testit ja hyvitykset).
- Peruttu tai mitätöity lupa näkyy tarkistussivulla, joten sillä tehty raportti ei kelpaa.
- Google Playssa perutut tai hyvitetyt ostot tarkistetaan kahdesti vuorokaudessa, ja vastaavat krediitit vähennetään.
- Omat krediittisi (esim. Windows-versiota varten) lisäät hallinnassa omalle tilillesi. Ohjelmassa ei ole ohitusta, joka toimisi ilman krediittejä.

Kirjanpito (`kirjanpito.jsonl`) on vain lisäyksiä sisältävä tiedosto, jonka jokainen rivi on ketjutettu edelliseen tiivisteellä. Hallinta varoittaa, jos tiedostoa on muutettu palvelimen ulkopuolelta.

## Hallinnan käyttäjät

Ensimmäinen käyttäjä luodaan alkutunnuksella, jonka Hallintatyökalu näyttää AKVERI-näkymässä. Muut käyttäjät lisätään ja poistetaan Hallintatyökalun AKVERI-näkymästä: palvelimella ajetaan `yllapito.js`, joka luo kertakäyttöisen kutsulinkin (24 h). Kirjautuminen: sähköposti, salasana ja kaksivaiheisen tunnistuksen koodi. Poisto katkaisee kirjautumisen heti.

## Asiakkaat ja ongelmailmoitukset

Hallinnan **Asiakkaat**-näkymässä ovat yhteydenottolomakkeen viestit ja sovelluksen ongelmailmoitukset samassa listassa. Uudesta ilmoituksesta lähtee sähköposti, ja avoimet näkyvät Yleiskatsauksessa ja välilehden laskurissa. Vastaus lähtee sähköpostilla asiakkaan kielellä, ja valmiit vastaukset ovat tiedostossa `lib/vastauspohjat.js`. Mittaustiedostot, autojen kokemukset ja lukulaitteet ovat **Kehitys**-näkymässä.

## Beta-testaajat

1. Kytke haku päälle: Sivusto ja ehdot → Beta-testaajahaku yhteydenottolomakkeella. Linkit: `akveri.fi/yhteystiedot?aihe=beta`, `akveri.fi/en/contact?aihe=beta` ja `akveri.fi/sv/kontakt?aihe=beta`.
2. Beta-testaajat → **Kopioi uudet Google-tilit** ja liitä osoitteet Play Consolen testaajaluetteloon.
3. **Lähetä ohjeet**. Jokainen testaaja saa oman viestin omalla kielellään. Liittymislinkki tallennetaan kerran kohtaan Liittymislinkki ja viestin teksti.

Ennen versiota 1.0.16 viesteihin tulleet ilmoittautumiset siirretään näkymän yläreunan painikkeella. Niiltä testaajilta pyydetään ensin lupa osoitteen välittämiseen Googlelle (Pyydä lupa, Lupa saatu). Kun testaaja lopettaa, poista osoite myös Play Consolen luettelosta.

## Käytettävyysvalvonta

- **Ulkopuolinen valvonta (suositus):** luo jossakin valvontapalvelussa HTTP-valvonta osoitteelle `https://akveri.fi/api/v1/tila`, hakusana `"ok":true` ja väli 5 minuuttia. Vain ulkopuolinen palvelu ilmoittaa katkosta sen aikana.
- **GitHub (valvonta.yml):** tarkistaa sivuston ajastetusti, mutta GitHub jättää ruuhkassa ajoja väliin. Väli voi venyä tunteihin.
- **Palvelin itse:** kun palvelin käynnistyy yli viiden minuutin katkon jälkeen, katkon kesto kirjataan hallintaan (Tietoturva) ja siitä lähtee sähköposti.

## Palvelinkoneen päivitykset

- Käyttöjärjestelmän tietoturvapäivitykset asentuvat itsestään (`unattended-upgrades`). Hallintatyökalu ottaa ne käyttöön julkaisun ja palvelimen päivityksen yhteydessä. Konetta ei käynnistetä uudelleen automaattisesti: Tarkista tila kertoo, jos uudelleenkäynnistys tarvitaan.
- Node.js: palvelin tarkistaa vuorokausittain tietoturvakorjaukset ja tuen päättymisen Node.js:n virallisesta aikataulusta. Node 22:n tuki päättyy 30.4.2027. Ilmoitus tulee 90 päivää ennen. Node on yhteinen kaikille koneen palveluille, joten Vuoropiste ja AKVERI siirretään samalla kertaa.

## Tietosuoja ja säilytysajat

- Tilin tietojen poisto pyynnöstä: hallinta → Tilit ja krediitit → tili → Tilin tietojen poisto. Kirjanpito ja ostot säilyvät kirjanpitolain ajan (niissä on vain satunnainen tilitunnus).
- Raportin tietojen poisto: Testit ja hyvitykset → Poista tiedot. Tarkistussivu kertoo, että tiedot on poistettu.
- Sähköpostiosoitteella: hallinta → Tietosuoja hakee, lataa ja poistaa kerralla yhteydenotot, ongelmailmoitukset ja beta-testaajan tiedot.
- Automaattisesti kerran vuorokaudessa: käsitellyt yhteydenotot poistetaan puolen vuoden (viimeistään 2 vuoden), beta-testaajan tiedot puolen vuoden kuluttua lopettamisesta (viimeistään 2 vuoden), ongelmailmoitukset 12 kuukauden, hyvityspyyntöjen tekstit 2 vuoden ja raporttien tiedot 10 vuoden jälkeen.
- Palvelimelle ei kerry turhaa dataa: päivittäisiä varmuuskopioita säilytetään 30, palvelimella on vain nykyinen ja edellinen versio, ja Hallintatyökalun versiovarastossa 10 uusinta pakettia.

## Tietoturvan valvonta

Palvelin kirjaa väärinkäytökseen tai murtoyritykseen viittaavat tapahtumat ja lähettää niistä ilmoituksen hallinnan sähköpostiin (Sivusto ja ehdot → Sähköposti). Tapahtumat näkyvät hallinnassa välilehdellä Tietoturva, jossa osoitteita voi myös estää ja vapauttaa.

- Valvottavat asiat: väärät sovelluksen tunnukset, suljetun tilin käyttö, uudelleenkäytetyt tai vahvistamattomat ostot, raportin vaihto- ja väärennysyritykset, toistuvat hyvityspyynnöt ja peruutukset, jälkikäteen perutut ostot (saldo miinuksella), raporttitunnusten ja valmistenumeroiden arvailu, tuntemattomien osoitteiden haku, hallinnan kirjautumisyritykset, kirjautuminen uudesta osoitteesta, käyttöönotto- ja kutsuyritykset, liitteiden tallennustila sekä kirjanpidon muuttaminen palvelimen ulkopuolelta (tarkistus käynnistyksessä ja kolmen tunnin välein).
- Sama asia ilmoitetaan enintään kerran kuudessa tunnissa, ja ilmoituksia lähetetään enintään 30 vuorokaudessa.
- Selvästi koneelliset yritykset estetään automaattisesti tunniksi (voi kytkeä pois). IPv6-osoitteissa esto koskee liittymän /64-verkkoa.
- Tapahtumat poistuvat 90 päivän kuluttua. Tilin poisto poistaa myös tilin tapahtumat.
- Liitteiden (ongelmailmoitukset ja kehitystiedostot) enimmäiskoko yhteensä on 10 Gt (`AKVERI_LIITTEET_ENINTAAN_MT`).
- Jos olet estänyt itsesi, aja palvelimella `node yllapito.js vapauta-estot` (tai `vapauta-estot <IP-osoite>`). Muutos tulee voimaan heti ilman uudelleenkäynnistystä. `node yllapito.js estot` näyttää estot.

## Tiedot palvelimella

| Polku | Sisältö |
|---|---|
| `/opt/akveri` | Ohjelma (vaihdetaan päivityksessä, edellinen versio jää kansioon `/opt/akveri.edellinen`) |
| `/var/lib/akveri` | Tiedot: tilit, testit, ostot, viestit, beta-testaajat, asetukset, tietoturvatapahtumat, kirjanpito ja allekirjoitusavain |
| `/var/lib/akveri-paivittaiset` | Palvelimen omat päivittäiset varmuuskopiot (30 uusinta) |
| `/var/lib/akveri-lataukset` | Omat lataukset (esim. Windows-versio), vain hallinnasta kirjautuneena |
| `/var/lib/akveri-varmuuskopiot` | Hallintatyökalun ottamat varmuuskopiot (ennen jokaista päivitystä) |
| `/etc/akveri/akveri.env` | Asetukset (vain root ja `akveri`-käyttäjä) |
| `/etc/akveri/google-palvelutili.json` | Google Play -palvelutilin avain |

Palvelu ajetaan omalla järjestelmäkäyttäjällä `akveri` (ei kirjautumista). Vuoropisteen palvelut ja tiedot eivät näy sille, eikä AKVERI näy niille.

## Google Play -ostojen tarkistus

1. Play Consolessa: luo kertakäyttöiset tuotteet, joiden tunnukset ovat valmiina palvelimen oletuksissa: `akveri_krediitit_1` (1 krediitti), `akveri_krediitit_3`, `akveri_krediitit_10` ja `akveri_krediitit_30`. Aseta hinnat, esimerkiksi 9,90 €, 24,90 €, 69 € ja 179 €.
2. Google Cloudissa: luo palvelutili ja sille JSON-avain. Play Consolessa: Käyttäjät ja oikeudet → kutsu palvelutilin sähköpostiosoite ja anna oikeus "Talous- ja tilaustietojen tarkastelu" sekä "Tilausten ja tilausten hallinta".
3. Hallintatyökalun AKVERI-välilehdellä: lisää sovelluksen paketti (`fi.akveri.app`) ja palvelutilin avaintiedosto, ja paina Julkaise.
4. akveri.fi/hallinta → Sivusto ja ehdot: tarkista, että tuotetunnukset ja krediittimäärät vastaavat Play Consolea.

## Ympäristömuuttujat

Katso `server.js`:n alku. Hallintatyökalu kirjoittaa ne tiedostoon `/etc/akveri/akveri.env`.

## Kehitys

```
node palvelin/server.js                 # http://127.0.0.1:3200
node --test palvelin/testit/*.test.js   # testit
node palvelin/kokoa.js                  # palvelinpaketti palvelin/dist/akveri-palvelin-<versio>.zip
node palvelin/kokoa-oksa.js             # Hallintatyökalun paketti palvelin/dist/akveri-<versio>.zip (palvelinpaketti mukana)
```

Palvelimen versio (`package.json`) on aina sama kuin sovelluksen versio (`akveri/__init__.py`). `kokoa.js` ei tee pakettia, jos ne eroavat.
