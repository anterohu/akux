// sivusto.js — akveri.fi:n yhteiset toiminnot. Sama logiikka kuin vuoropiste.fi:ssä:
//   - [data-yt]-kentät täytetään yhteystiedoilla yhdestä lähteestä (hallinnan Asetukset). Jos tietoa ei ole asetettu,
//     oletusteksti hakasulkeissa jää näkyviin, jotta puute huomataan. [data-yt-rivi] piilotetaan, jos tieto puuttuu.
//   - Käyttöehdot ja tietosuojaseloste näytetään hallinnassa muokatulla tekstillä, jos sellainen on. Teksti piirretään
//     DOM-solmuina (ei HTML:nä): "## otsikko", tyhjä rivi erottaa kappaleet, "- " aloittaa luettelon ja {{nimi}},
//     {{yTunnus}}, {{osoite}}, {{sahkoposti}}, {{puhelin}} täytetään yhteystiedoista.
//   - Google Play -linkki, hinnasto ja yhteydenottolomake.
(function () {
  'use strict';
  function el(nimi, teksti) { var e = document.createElement(nimi); if (teksti) e.textContent = teksti; return e; }
  function hae(osoite) { return fetch(osoite, { credentials: 'same-origin' }).then(function (r) { return r.ok ? r.json() : {}; }); }

  function taytaYhteystiedot(yt) {
    var kentat = document.querySelectorAll('[data-yt]');
    for (var i = 0; i < kentat.length; i++) {
      var k = kentat[i], arvo = yt[k.getAttribute('data-yt')];
      if (typeof arvo !== 'string' || !arvo.trim()) continue;
      arvo = arvo.trim();
      var tyyppi = k.getAttribute('data-yt-linkki');
      k.textContent = '';
      if (tyyppi === 'mailto' || tyyppi === 'tel') {
        var a = el('a', arvo); a.href = tyyppi === 'tel' ? 'tel:' + arvo.replace(/[^+0-9]/g, '') : 'mailto:' + arvo; k.appendChild(a);
      } else k.textContent = arvo;
    }
    var rivit = document.querySelectorAll('[data-yt-rivi]');
    for (var j = 0; j < rivit.length; j++) {
      var x = yt[rivit[j].getAttribute('data-yt-rivi')];
      if (!(typeof x === 'string' && x.trim())) rivit[j].classList.add('piilossa');
    }
    var tyhja = document.getElementById('yt-tyhja');
    if (tyhja && Object.keys(yt).some(function (k) { return yt[k]; })) tyhja.classList.add('piilossa');
  }

  // Rivin muotoilu: {{yhteystieto}}, **lihavointi** ja [[yhteystieto|teksti]] (näkyy vain, jos yhteystieto on asetettu).
  // Kaikki teksti lisätään tekstisolmuina, joten muokattu teksti ei voi sisältää HTML:ää.
  function rivinSisalto(kohde, teksti) {
    var osat = teksti.split(/(\[\[[a-zA-Z]+\|(?:[^\]]|\](?!\]))*\]\]|\*\*[^*]+\*\*|\{\{[a-zA-Z]+\}\})/);
    for (var i = 0; i < osat.length; i++) {
      var m = /^\{\{([a-zA-Z]+)\}\}$/.exec(osat[i]);
      var r = /^\[\[([a-zA-Z]+)\|([\s\S]*)\]\]$/.exec(osat[i]);
      var b = /^\*\*([^*]+)\*\*$/.exec(osat[i]);
      if (m) { var s = el('span', '[' + m[1] + ']'); s.setAttribute('data-yt', m[1]); if (m[1] === 'sahkoposti') s.setAttribute('data-yt-linkki', 'mailto'); kohde.appendChild(s); }
      else if (r) { var rv = el('span'); rv.setAttribute('data-yt-rivi', r[1]); rivinSisalto(rv, r[2]); kohde.appendChild(rv); }
      else if (b) { var bb = el('b'); rivinSisalto(bb, b[1]); kohde.appendChild(bb); }
      else if (osat[i]) kohde.appendChild(document.createTextNode(osat[i]));
    }
  }
  function piirraAsiakirja(laatikko, teksti) {
    while (laatikko.firstChild) laatikko.removeChild(laatikko.firstChild);
    teksti.replace(/\r\n?/g, '\n').split(/\n{2,}/).forEach(function (lohko) {
      lohko = lohko.trim(); if (!lohko) return;
      var rivit = lohko.split('\n');
      if (/^## /.test(rivit[0])) {
        var h = el('h2'), ot = rivit[0].slice(3).trim(), tunniste = /\s*\{#([\w-]+)\}$/.exec(ot);
        if (tunniste) { h.id = tunniste[1]; ot = ot.slice(0, tunniste.index); }
        rivinSisalto(h, ot); laatikko.appendChild(h); rivit = rivit.slice(1); if (!rivit.length) return;
      }
      if (rivit.every(function (r) { return /^- /.test(r); })) {
        var ul = el('ul'); rivit.forEach(function (r) { var li = el('li'); rivinSisalto(li, r.slice(2)); ul.appendChild(li); }); laatikko.appendChild(ul);
      } else { var p = el('p'); rivinSisalto(p, rivit.join(' ')); laatikko.appendChild(p); }
    });
  }
  function paivamaara(iso) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return m ? (+m[3]) + '.' + (+m[2]) + '.' + m[1] : ''; }

  function asiakirja() {
    var art = document.querySelector('[data-asiakirja]');
    if (!art) return Promise.resolve();
    var laatikko = art.querySelector('.asiakirja-teksti');
    laatikko.classList.add('piilossa');
    var varmistus = setTimeout(function () { laatikko.classList.remove('piilossa'); }, 3000);
    var kieli = (document.documentElement.lang || 'fi').slice(0, 2);
    return hae('/api/sivusto/asiakirja/' + art.getAttribute('data-asiakirja') + '?kieli=' + encodeURIComponent(kieli)).then(function (d) {
      if (d && typeof d.teksti === 'string' && d.teksti.trim()) {
        piirraAsiakirja(laatikko, d.teksti);
        var v = document.getElementById('asiakirja-versio');
        var VOIMASSA = { fi: ['Voimassa ', ' alkaen.'], en: ['Effective from ', '.'], sv: ['Gäller från och med ', '.'] }[kieli] || ['Voimassa ', ' alkaen.'];
        if (v && d.versio) v.textContent = VOIMASSA[0] + paivamaara(d.versio) + VOIMASSA[1] + (v.getAttribute('data-huomio') ? ' ' + v.getAttribute('data-huomio') : '');
      }
    }).catch(function () { /* oletusteksti jää näkyviin */ }).then(function () { clearTimeout(varmistus); laatikko.classList.remove('piilossa'); });
  }

  // Sivun kielen tekstit (etusivu ja yhteydenottolomake suomeksi, englanniksi ja ruotsiksi).
  var KIELI = (document.documentElement.lang || 'fi').slice(0, 2);
  var TEKSTIT = {
    fi: { saatavilla: 'Saatavilla Google Playssa · Android 10 tai uudempi', taytaNimi: 'Täytä nimi ja viesti.', hyvaksy: 'Hyväksy tietojen käyttö viestiin vastaamiseen.', kiitos: 'Kiitos viestistä. Vastaamme sähköpostilla mahdollisimman pian.', kiitosBeta: 'Kiitos ilmoittautumisesta. Lähetämme liittymislinkin ja ohjeet sähköpostiisi, kun olemme lisänneet sinut testaajaksi. Tarkista myös roskapostikansio.', taytaBeta: 'Täytä nimi, sähköposti, Google-tilin osoite ja auton tiedot.', hyvaksyBeta: 'Vahvista, että olet lukenut tiedot osoitteesi käytöstä.',
      epaonnistui: 'Lähetys epäonnistui.', verkko: 'Lähetys epäonnistui. Tarkista verkkoyhteys ja yritä uudelleen.' },
    en: { saatavilla: 'Available on Google Play · Android 10 or newer', taytaNimi: 'Please fill in your name and message.', hyvaksy: 'Please accept the use of your details for replying to the message.', kiitos: 'Thank you for your message. We will reply by email as soon as possible.', kiitosBeta: 'Thank you for signing up. We will send the opt-in link and instructions to your email once we have added you as a tester. Please check your spam folder too.', taytaBeta: 'Please fill in your name, email, Google account address and car details.', hyvaksyBeta: 'Please confirm that you have read how your address is used.',
      epaonnistui: 'The message could not be sent. Please check your email address and try again later.', verkko: 'The message could not be sent. Check your network connection and try again.' },
    sv: { saatavilla: 'Finns på Google Play · Android 10 eller nyare', taytaNimi: 'Fyll i namn och meddelande.', hyvaksy: 'Godkänn att uppgifterna används för att svara på meddelandet.', kiitos: 'Tack för ditt meddelande. Vi svarar per e-post så snart som möjligt.', kiitosBeta: 'Tack för din anmälan. Vi skickar anslutningslänken och anvisningarna till din e-post när vi har lagt till dig som testare. Kontrollera även skräpposten.', taytaBeta: 'Fyll i namn, e-post, Google-kontots adress och bilens uppgifter.', hyvaksyBeta: 'Bekräfta att du har läst hur din adress används.',
      epaonnistui: 'Meddelandet kunde inte skickas. Kontrollera e-postadressen och försök igen senare.', verkko: 'Meddelandet kunde inte skickas. Kontrollera nätverksanslutningen och försök igen.' }
  };
  var T = TEKSTIT[KIELI] || TEKSTIT.fi;

  function etusivu(t) {
    // Google Play: kun hallinnassa on linkki, kaikki [data-play]-painikkeet vievät Google Playhin ja niiden alla
    // näkyy "Saatavilla Google Playssa · Android 10 tai uudempi". Ilman linkkiä sivu näyttää samalta, mutta painikkeet
    // vievät sivun lataus-osioon. Linkki asetetaan hallinnassa, kun sovellus on julkaistu.
    var saatavilla = !!t.playLinkki;
    var napit = document.querySelectorAll('[data-play]');
    for (var i = 0; i < napit.length; i++) if (saatavilla) { napit[i].href = t.playLinkki; napit[i].rel = 'noopener'; }
    var tilat = document.querySelectorAll('[data-play-tila]');
    for (var j = 0; j < tilat.length; j++) {
      tilat[j].hidden = !saatavilla;
      tilat[j].classList.toggle('saatavilla', saatavilla);
      var tx = tilat[j].querySelector('[data-play-teksti]');
      if (tx) tx.textContent = saatavilla ? T.saatavilla : '';
    }
    // Etusivun "Mittaa akku" -polku vie suoraan Google Playhin, kun linkki on asetettu; muuten lataus-osioon.
    var polut = document.querySelectorAll('[data-play-linkki]');
    for (var p = 0; p < polut.length; p++) if (saatavilla) { polut[p].href = t.playLinkki; polut[p].rel = 'noopener'; }
    var hinnasto = document.getElementById('hinnasto');
    if (hinnasto && t.hinnasto && KIELI === 'fi') hinnasto.textContent = t.hinnasto;
    var aika = document.getElementById('hyvitysaika');
    if (aika && t.hyvitysaikaMin) aika.textContent = String(t.hyvitysaikaMin);
  }

  // Puhelimen valikkopainike: avaa ja sulkee yläpalkin valikon. Linkin valinta sulkee valikon.
  function valikko() {
    var nappi = document.querySelector('.valikkonappi'), yla = nappi && nappi.closest('.yla');
    if (!yla) return;
    function aseta(auki) { yla.classList.toggle('auki', auki); nappi.setAttribute('aria-expanded', auki ? 'true' : 'false'); }
    nappi.addEventListener('click', function () { aseta(!yla.classList.contains('auki')); });
    var linkit = yla.querySelectorAll('.valikko a');
    for (var i = 0; i < linkit.length; i++) linkit[i].addEventListener('click', function () { aseta(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && yla.classList.contains('auki')) { aseta(false); nappi.focus(); } });
  }

  function yhteyslomake() {
    var f = document.getElementById('yhteyslomake');
    if (!f) return;
    var ilmo = document.getElementById('y-ilmoitus');
    function nayta(teksti, ok) { ilmo.textContent = teksti; ilmo.className = 'ilmoitus nakyy ' + (ok ? 'ok' : 'virhe'); }
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var nappi = f.querySelector('button[type=submit]');
      var data = { nimi: f.nimi.value, sahkoposti: f.sahkoposti.value, aihe: f.aihe.value, testitunnus: f.testitunnus.value, viesti: f.viesti.value, www: f.www.value, suostumus: document.getElementById('y-suostumus').checked, kieli: KIELI };
      var beta = onBeta(f);
      if (beta) {
        ['googleTili', 'auto', 'lukulaite', 'puhelin', 'maa'].forEach(function (k) { data[k] = f[k].value; });
        data.testitunnus = '';
        if (!data.nimi.trim() || !data.sahkoposti.trim() || !data.googleTili.trim() || !data.auto.trim()) return nayta(T.taytaBeta);
      } else if (!data.nimi.trim() || !data.viesti.trim()) return nayta(T.taytaNimi);
      if (!data.suostumus) return nayta(beta ? T.hyvaksyBeta : T.hyvaksy);
      nappi.disabled = true;
      fetch('/api/sivusto/viesti', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
        .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
        .then(function (x) { if (x.ok) { f.reset(); nayta(beta ? T.kiitosBeta : T.kiitos, true); } else nayta(KIELI === 'fi' || beta ? (x.d.virhe || T.epaonnistui) : T.epaonnistui); })
        .catch(function () { nayta(T.verkko); })
        .then(function () { nappi.disabled = false; });
    });
  }

  function onBeta(f) { var o = f.querySelector('option[data-beta]'); return !!o && !o.disabled && f.aihe.value === o.value; }
  // Beta-testaajahaku (hallinnasta päälle ja pois): aihe, ohje ja testaajan omat kentät lomakkeelle, ?aihe=beta valitsee aiheen valmiiksi
  function betaHaku(paalla) {
    var f = document.getElementById('yhteyslomake');
    if (!f) return;
    var opt = f.querySelector('option[data-beta]');
    var ohje = document.getElementById('y-beta');
    if (!opt || !ohje) return;
    if (!paalla) { opt.hidden = true; opt.disabled = true; ohje.classList.add('piilossa'); return; }
    opt.hidden = false; opt.disabled = false;
    var nayta = function () {
      var beta = onBeta(f);
      ohje.classList.toggle('piilossa', !beta);
      f.querySelectorAll('[data-vain-beta]').forEach(function (x) { x.classList.toggle('piilossa', !beta); });
      f.querySelectorAll('[data-ei-beta]').forEach(function (x) { x.classList.toggle('piilossa', beta); });
      // Suostumus annetaan aina näkyvissä olevaan tekstiin: aiheen vaihto poistaa valinnan.
      document.getElementById('y-suostumus').checked = false;
    };
    f.aihe.addEventListener('change', nayta);
    f.addEventListener('reset', function () { setTimeout(nayta, 0); });
    if (new URLSearchParams(location.search).get('aihe') === 'beta') f.aihe.value = opt.value;
    nayta();
  }

  document.addEventListener('DOMContentLoaded', function () {
    valikko();
    yhteyslomake();
    var tiedot = hae('/api/sivusto/tiedot').catch(function () { return {}; });
    Promise.all([tiedot, asiakirja()]).then(function (x) {
      var t = x[0] || {};
      taytaYhteystiedot(t.yhteystiedot || {});
      etusivu(t);
      betaHaku(!!t.betaHaku);
    });
  });
})();
