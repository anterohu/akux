// hallinta.js — akveri.fi/hallinta. Kaikki palvelimelta tuleva teksti piirretään textContentina (ei HTML:nä).
(function () {
  'use strict';
  var $ = function (s) { return document.querySelector(s); };
  var $$ = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };
  function el(nimi, teksti, luokka) { var e = document.createElement(nimi); if (teksti !== undefined && teksti !== null) e.textContent = String(teksti); if (luokka) e.className = luokka; return e; }
  function tyhjenna(e) { while (e.firstChild) e.removeChild(e.firstChild); return e; }
  var KOKEMUSTILAT = { valmis: 'valmis', hylatty: 'hylätty', keskeytetty: 'keskeytetty', estetty: 'estetty', yhteys: 'yhteys ilman mittausta', kartoitus: 'auton kartoitus', vaylakartoitus: 'väylän kartoitus', aloitettu: 'mittaus aloitettu', tauko: 'tauko (jatketaan myöhemmin)', jatkettu: 'mittaus jatkui' };
  function paiva(p) { var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(String(p || '')); return m ? Number(m[3]) + '.' + Number(m[2]) + '.' + m[1] : String(p || ''); }
  function aika(s) { if (!s) return ''; var d = new Date(s); return isNaN(d) ? '' : d.toLocaleDateString('fi-FI') + ' ' + d.toLocaleTimeString('fi-FI', { hour: '2-digit', minute: '2-digit' }); }
  function koko(n) { return n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' Mt' : Math.max(1, Math.round(n / 1024)) + ' kt'; }
  function tunnus(t) { return t ? t.slice(0, 2) + '-' + t.slice(2, 7) + '-' + t.slice(7) : ''; }
  var TILAT = { varattu: 'Kesken', valmis: 'Rekisteröity', peruttu: 'Peruttu', mitatoity: 'Mitätöity', poistettu: 'Tiedot poistettu' };

  function api(polku, valinnat) {
    valinnat = valinnat || {};
    var o = { method: valinnat.method || 'GET', credentials: 'same-origin', headers: { 'X-AKVERI-Hallinta': '1' } };
    if (valinnat.body !== undefined) { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(valinnat.body); }
    return fetch('/api/hallinta' + polku, o).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (r.status === 401 && polku !== '/kirjaudu') { naytaNakyma('kirjautuminen'); throw new Error('Kirjaudu sisään.'); }
        if (!r.ok) throw new Error(d.virhe || 'Pyyntö epäonnistui.');
        return d;
      });
    });
  }
  // Lomakkeet, jotka tallentavat ladatut arvot takaisin, eivät saa lähettää tyhjiä kenttiä, jos asetusten lataus epäonnistui.
  var asetuksetLadattu = false;
  function tallennaAsetukset(body) {
    if (!asetuksetLadattu) return Promise.reject(new Error('Asetuksia ei saatu ladattua, joten tallennus estettiin. Päivitä sivu ja yritä uudelleen.'));
    return api('/asetukset', { method: 'PUT', body: body });
  }
  function ilmoita(teksti, ok, kohde) {
    var i = kohde || $('#ilmoitus');
    i.textContent = teksti; i.className = 'ilmoitus nakyy ' + (ok ? 'ok' : 'virhe');
    if (ok) setTimeout(function () { if (i.textContent === teksti) i.className = 'ilmoitus'; }, 5000);
  }
  function virhe(kohde) { return function (e) { ilmoita(e.message, false, kohde); }; }

  function naytaNakyma(n) {
    var nayta = function () {
      ['alustus', 'kirjautuminen', 'hallinta'].forEach(function (x) { $('#nakyma-' + x).classList.toggle('piilossa', x !== n); });
      $('#ylavalikko').classList.toggle('piilossa', n !== 'hallinta');
    };
    if (n !== 'hallinta') return nayta();
    // Myynnin tila haetaan ennen näkymän avaamista, jotta oikeat välilehdet näkyvät heti.
    api('/tila').then(function (t) { asetaHylly(t.hylly); nayta(); valitse('yleiskatsaus'); }).catch(function (e) { nayta(); ilmoita(e.message, false); });
  }
  // Myynti hyllyllä (hallinnan asetus): hinnat, ostot, saldot ja kirjanpito piilotetaan koko hallinnasta.
  var HYLLY = false, hyvitysValinta = null;
  function asetaHylly(h) {
    HYLLY = !!h;
    document.body.classList.toggle('hylly', HYLLY);
    naytaAsiakirja();   // editorin oletusteksti myynnin tai hyllyn mukaan
    document.querySelectorAll('[data-hylly]').forEach(function (b) { b.textContent = b.getAttribute(HYLLY ? 'data-hylly' : 'data-myynti'); });
    // Valikon vaihtoehto poistetaan kokonaan (piilotettu vaihtoehto näkyisi osassa selaimia ja ruudunlukijoissa).
    var s = $('#testi-suodatin');
    if (!hyvitysValinta) hyvitysValinta = $('#suodatin-hyvitys');
    if (HYLLY && hyvitysValinta.parentNode) { if (s.value === 'hyvityspyynnot') s.value = ''; hyvitysValinta.remove(); }
    if (!HYLLY && !hyvitysValinta.parentNode) s.insertBefore(hyvitysValinta, s.options[1] || null);
  }
  function valitse(v) {
    document.querySelectorAll('#valilehdet button').forEach(function (b) { b.classList.toggle('valittu', b.getAttribute('data-v') === v); });
    document.querySelectorAll('[data-nakyma]').forEach(function (d) { d.classList.toggle('piilossa', d.getAttribute('data-nakyma') !== v); });
    $('#ilmoitus').className = 'ilmoitus';
    (LATAA[v] || function () {})();
  }

  // Anonyymin aineiston rivit malleittain: mittausten määrä ja kunnon vaihteluväli (eniten mittauksia ensin)
  // Kokemukset malleittain: lopputulokset ja kyselyt, joihin auto ei vastannut.
  function kokemusmallit(rivit) {
    var m = {};
    rivit.forEach(function (r) {
      var k = (r.merkki || '–') + '\u0000' + (r.malli || '–');
      var x = m[k] || (m[k] = { merkki: r.merkki || '–', malli: r.malli || '–', n: 0, tilat: {}, kunto: 0, odo: 0, vin: {}, puuttuu: {}, kennot: {}, soc: [] });
      x.n++; x.tilat[r.tila] = (x.tilat[r.tila] || 0) + 1;
      if (r.kennoryhmat_autosta) x.kennot[r.kennoryhmat_autosta + (r.kennoryhmat_mallissa && r.kennoryhmat_mallissa !== r.kennoryhmat_autosta ? ' (mallissa ' + r.kennoryhmat_mallissa + ')' : '')] = 1;
      if (r.varaustila && typeof r.varaustila.ero === 'number') x.soc.push(r.varaustila.ero);
      if (r.kunto_saatu) x.kunto++;
      if (r.mittarilukema_autosta) x.odo++;
      if (r.vin_alku) x.vin[r.vin_alku] = 1;
      Object.keys(r.kyselyt || {}).forEach(function (q) {
        var y = r.kyselyt[q];
        if (y && !y.vastauksia && y.ei_vastausta) x.puuttuu[q + (y.kielto !== null && y.kielto !== undefined ? ' (kielto ' + y.kielto.toString(16).toUpperCase() + ')' : '')] = 1;
      });
    });
    return Object.keys(m).sort().map(function (k) { return m[k]; });
  }

  var YHTEYS = { usb: 'USB', bluetooth: 'Bluetooth', ble: 'Bluetooth LE' };
  function sovitinkokemukset(rivit) {
    var m = {};
    rivit.forEach(function (r) {
      var k = (r.sovitin_malli || r.sovitin || '–') + '\u0000' + (r.yhteystapa || '') + '\u0000' + (r.alusta || '–') + '\u0000' + (r.merkki || '');
      var x = m[k] || (m[k] = { sovitin: r.sovitin_malli || r.sovitin || '–', tuki: r.sovitin_tuki || '', alusta: r.alusta || '–', yhteystapa: YHTEYS[r.yhteystapa] || '–', merkki: r.merkki || '–', n: 0, tilat: {}, estetty: 0, keskeytetty: 0, hz: [], ylivuodot: 0, roska: 0, rivit: 0 });
      x.n++; x.tilat[r.tila] = (x.tilat[r.tila] || 0) + 1;
      if (r.keskeytetty_sovitin) x.keskeytetty++;
      if (r.tila === 'estetty' && r.syy && /luotettavasti|tarkistetaan|Autosta ei tule/.test(r.syy)) x.estetty++;
      var l = r.laatu || {};
      if (typeof l.hv_hz === 'number') x.hz.push(l.hv_hz);
      x.ylivuodot += l.ylivuodot || 0; x.roska += l.roska || 0; x.rivit += l.rivit || 0;
    });
    return Object.keys(m).sort().map(function (k) { return m[k]; });
  }

  function mallit(rivit) {
    var m = {};
    rivit.forEach(function (r) {
      var k = (r.merkki || '–') + '\u0000' + (r.malli || '–');
      var x = m[k] || (m[k] = { merkki: r.merkki || '–', malli: r.malli || '–', n: 0, testi: 0, kunnot: [] });
      x.n++; if (r.testi) x.testi++;
      if (typeof r.kunto_pct === 'number') x.kunnot.push(r.kunto_pct);
    });
    return Object.keys(m).map(function (k) {
      var x = m[k], kk = x.kunnot, pyor = function (v) { return Math.round(v * 10) / 10; };
      return { merkki: x.merkki, malli: x.malli, n: x.n, testi: x.testi,
        ka: kk.length ? pyor(kk.reduce(function (a, b) { return a + b; }, 0) / kk.length) : null,
        min: kk.length ? pyor(Math.min.apply(null, kk)) : null, max: kk.length ? pyor(Math.max.apply(null, kk)) : null };
    }).sort(function (a, b) { return b.n - a.n || a.merkki.localeCompare(b.merkki) || a.malli.localeCompare(b.malli); });
  }

  // Sähköpostin lähetyspalvelut: valinta täyttää palvelimen ja portin (sama ohje akveri.fi:n ja vuoropiste.fi:n hallinnassa)
  var POSTIPALVELUT = {
    webhotelli: { tunniste: /\.hostingpalvelu\.fi$/, port: 465, secure: true, ohje: 'Palvelimen nimi on hosting-tilin tiedoissa, esimerkiksi mail36.hostingpalvelu.fi. Käyttäjätunnus on koko sähköpostiosoite ja salasana postilaatikon salasana. Portti 465 ja salattu yhteys ovat valmiina.' },
    gmail: { host: 'smtp.gmail.com', port: 587, secure: false, ohje: 'Käyttäjätunnus on Gmail-osoite ja salasana sovellussalasana (Google-tili → Turvallisuus → Sovellussalasanat; vaatii kaksivaiheisen kirjautumisen). Lähettäjänä on sama Gmail-osoite. Anna vastausosoitteeksi verkkotunnuksen osoite, niin asiakkaiden vastaukset tulevat sinne. Gmail lähettää enintään noin 500 viestiä vuorokaudessa.' },
    muu: { ohje: 'Täytä palvelin, portti ja tunnukset sähköpostipalvelusi ohjeen mukaan. Portti on yleensä 587 tai salatulla yhteydellä 465.' }
  };
  function postipalvelu(valinta, host, port, secure, ohje, asetaArvot) {
    var tunnista = function () {
      var h = (host.value || '').trim().toLowerCase();
      valinta.value = h ? (Object.keys(POSTIPALVELUT).filter(function (k) { var p = POSTIPALVELUT[k]; return p.host === h || (p.tunniste && p.tunniste.test(h)); })[0] || 'muu') : '';
      ohje.textContent = valinta.value ? POSTIPALVELUT[valinta.value].ohje : '';
    };
    valinta.addEventListener('change', function () {
      var p = POSTIPALVELUT[valinta.value];
      ohje.textContent = p ? p.ohje : '';
      if (p && asetaArvot) {
        if (p.host) host.value = p.host;
        else if (p.tunniste && POSTIPALVELUT.gmail.host === (host.value || '').trim().toLowerCase()) host.value = '';
        if (p.port) { port.value = p.port; secure.checked = p.secure; }
        if (!host.value) host.focus();
      }
    });
    host.addEventListener('change', tunnista);
    // Portti ja salaus pidetään yhteensopivina: 465 = salattu heti alusta, 587 ja 25 = STARTTLS.
    port.addEventListener('change', function () {
      var n = Number(port.value);
      if (n === 465) secure.checked = true; else if (n === 587 || n === 25) secure.checked = false;
    });
    return tunnista;
  }

  function taulu(taulukko, otsikot, rivit, luoRivi) {
    tyhjenna(taulukko);
    var thead = el('thead'), tr = el('tr');
    otsikot.forEach(function (o) { var th = el('th', o.replace(/^#/, '')); if (o[0] === '#') th.className = 'luku'; tr.appendChild(th); });
    thead.appendChild(tr); taulukko.appendChild(thead);
    var tbody = el('tbody');
    if (!rivit.length) { var t = el('tr'), td = el('td', 'Ei rivejä.'); td.colSpan = otsikot.length; t.appendChild(td); tbody.appendChild(t); }
    rivit.forEach(function (r) { tbody.appendChild(luoRivi(r)); });
    taulukko.appendChild(tbody);
  }
  function solu(tr, teksti, luokka) { var td = el('td', teksti, luokka); tr.appendChild(td); return td; }
  // Tiedosto selaimen latauksena (tietosuojapyynnön vienti, anonyymi mittausaineisto)
  function lataaTiedosto(nimi, sisalto, tyyppi) {
    var b = new Blob([sisalto], { type: tyyppi || 'application/json' }); var u = URL.createObjectURL(b);
    var a = document.createElement('a'); a.href = u; a.download = nimi; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(u); a.remove(); }, 1000);
  }
  function nappi(teksti, toiminto, luokka) { var b = el('button', teksti, 'nappi pieni ' + (luokka || 'toissijainen')); b.type = 'button'; b.addEventListener('click', toiminto); return b; }

  // Pieni lomake taulukon rivin alle (syy tai krediittimuutos)
  function rivilomake(tr, kentat, painike, laheta) {
    var vanha = tr.nextSibling && tr.nextSibling.classList && tr.nextSibling.classList.contains('rivilomake') ? tr.nextSibling : null;
    if (vanha) { vanha.remove(); return; }
    var lr = el('tr', null, 'rivilomake'), td = el('td'); td.colSpan = tr.children.length;
    var f = el('form', null, 'rivi-lomake');
    var syotteet = kentat.map(function (k) { var i = el('input'); i.placeholder = k.otsikko; i.setAttribute('aria-label', k.otsikko); if (k.tyyppi) i.type = k.tyyppi; i.required = true; f.appendChild(i); return i; });
    if (kentat.some(function (k) { return k.vahvistus; })) {
      var kv = kentat.filter(function (k) { return k.vahvistus; })[0];
      var lab = el('label', null, 'valinta'), cb = el('input'); cb.type = 'checkbox'; lab.appendChild(cb); lab.appendChild(el('span', kv.vahvistus)); f.appendChild(lab); syotteet.vahvistus = cb;
    }
    var b = el('button', painike, 'nappi pieni'); b.type = 'submit'; f.appendChild(b);
    f.addEventListener('submit', function (e) { e.preventDefault(); laheta(syotteet.map(function (s) { return s.value; }), syotteet.vahvistus ? syotteet.vahvistus.checked : undefined); });
    td.appendChild(f); lr.appendChild(td); tr.after(lr); syotteet[0] && syotteet[0].focus();
  }

  var MITTAUSNIMET = { pikatarkastus: 'Pikatarkastus', kapasiteetti: 'Kapasiteettimittaus', taysi: 'Täysi akkutesti', ajotesti: 'Ajotesti', pika_ajo: 'Pika-ajotesti', kuormitus: 'Kuormitustesti', pikalataus: 'Pikalataustesti', itsepurkaus: 'Itsepurkaustesti' };
  function piirraHinnat(h) {
    var r = $('#hintaruudukko'); r.textContent = '';
    Object.keys(MITTAUSNIMET).forEach(function (t) {
      var l = el('label', MITTAUSNIMET[t]); l.setAttribute('for', 'hinta-' + t);
      var i = el('input'); i.type = 'number'; i.min = '1'; i.max = '100'; i.step = '1'; i.id = 'hinta-' + t; i.value = (h && h[t]) || 1; i.setAttribute('data-hinta', t);
      var d = el('div'); d.appendChild(l); d.appendChild(i); r.appendChild(d);
    });
  }
  function luetutHinnat() { var h = {}; document.querySelectorAll('[data-hinta]').forEach(function (i) { h[i.getAttribute('data-hinta')] = Number(i.value); }); return h; }
  function naytaPosti(p) {
    $('#posti-tila').textContent = p ? ('Käytössä: ' + p.host + ':' + p.port + (p.salasanaAsetettu ? ', salasana tallennettu.' : '.')) : 'Sähköpostia ei ole asetettu. Ilmoituksia ei lähetetä, eikä viesteihin voi vastata täältä.';
    p = p || {};
    $('#po-host').value = p.host || ''; $('#po-port').value = p.port || 465; $('#po-secure').checked = p.host ? !!p.secure : true; $('#po-user').value = p.user || ''; $('#po-pass').value = '';
    if (window.__postiTunnista) window.__postiTunnista();
    $('#po-lahettaja').value = p.lahettaja || ''; $('#po-omat').value = p.lahettajaOmat || ''; $('#po-vastaus').value = p.vastausosoite || ''; $('#po-vastaanottaja').value = p.vastaanottaja || '';
  }
  var HUOLTO_KUVAUS = { pois: 'Huoltotila on pois päältä.', sivusto: 'Sivusto on huoltotilassa. Sovellus toimii normaalisti.', kaikki: 'Sivusto ja sovelluksen palvelu ovat huoltotilassa.' };
  function naytaHuolto(h) {
    h = h || { tila: 'pois', viesti: '' };
    $('#ht-tila').value = h.tila; $('#ht-viesti').value = h.viesti || '';
    var p = $('#huolto-nyt'); p.textContent = 'Nyt: ' + HUOLTO_KUVAUS[h.tila] + (h.muutettu ? ' Muutettu ' + aika(h.muutettu) + '.' : '');
    p.className = 'paivays' + (h.tila === 'pois' ? '' : ' huomio-teksti');
  }
  // ------------------------------------------------------------ laskurit ja tehtävät
  function asetaLaskuri(id, n) { var e = $('#' + id); e.textContent = n; e.hidden = !n; e.setAttribute('aria-label', n + ' odottaa'); }
  function asetaLaskurit(d) {
    asetaLaskuri('laskuri-asiakkaat', d.uudetViestit + d.uudetIlmoitukset);
    asetaLaskuri('laskuri-testaajat', d.beta.uusia + d.beta.viesteissa);
  }
  function paivitaLaskurit() { api('/yhteenveto').then(asetaLaskurit).catch(function () {}); }
  function tehtavat(d) {
    var t = [];
    if (!d.postiKaytossa) t.push(['Sähköpostia ei ole asetettu: ilmoituksia ei tule, eikä asiakkaille voi vastata.', 'asetukset']);
    if (d.uudetViestit) t.push(['Viestejä odottaa vastausta: ' + d.uudetViestit + '.', 'asiakkaat']);
    if (d.uudetIlmoitukset) t.push(['Ongelmailmoituksia odottaa käsittelyä: ' + d.uudetIlmoitukset + '.', 'asiakkaat']);
    if (d.beta.viesteissa) t.push(['Viesteissä on beta-ilmoittautumisia, jotka voi siirtää testaajiin: ' + d.beta.viesteissa + '.', 'testaajat']);
    if (d.beta.kopioimatta) t.push(['Beta-testaajia lisättävänä Play Consoleen: ' + d.beta.kopioimatta + '.', 'testaajat']);
    if (d.beta.ohjeOdottaa) t.push(['Beta-testaajia odottaa ohjeita: ' + d.beta.ohjeOdottaa + '.', 'testaajat']);
    (d.puuttuvatKohdat || []).forEach(function (p) {
      t.push([(p.tyyppi === 'ehdot' ? 'Muokatuista käyttöehdoista' : 'Muokatusta tietosuojaselosteesta') + ' (' + KIELINIMI[p.kieli] + ') puuttuu kohta: ' + p.kohta + '. Palauta oletusteksti tai lisää kohta omaan tekstiisi.', 'asetukset']);
    });
    return t;
  }
  // Leikepöytä: jos selain ei anna kopioida, teksti jää näkyviin valittuna.
  function kopioi(teksti, kentta) {
    if (kentta) { kentta.value = teksti; kentta.classList.remove('piilossa'); }
    if (navigator.clipboard && navigator.clipboard.writeText) return navigator.clipboard.writeText(teksti).then(function () { return true; }, function () { if (kentta) { kentta.focus(); kentta.select(); } return false; });
    if (kentta) { kentta.focus(); kentta.select(); }
    return Promise.resolve(false);
  }
  var KIELINIMI = { fi: 'suomi', en: 'englanti', sv: 'ruotsi' };

  // ------------------------------------------------------------ Asiakkaat: viestit ja ongelmailmoitukset
  var asiakasrivit = [], pohjat = null, postiOk = false;
  function haeAsiakkaat() {
    return api('/asiakkaat').then(function (d) {
      asiakasrivit = d.rivit; pohjat = d.vastauspohjat; postiOk = d.postiKaytossa;
      $('#as-ei-postia').classList.toggle('piilossa', postiOk);
      piirraAsiakkaat(); paivitaLaskurit();
    }).catch(virhe());
  }
  function vastauspohja(p, r) {
    var alku = r.nimi ? pohjat.TERVEHDYS[r.kieli].split('{nimi}').join(r.nimi) : pohjat.TERVEHDYS_ILMAN[r.kieli];
    return alku + '\n\n' + (p ? p.teksti[r.kieli] + '\n\n' : '\n\n') + pohjat.LOPETUS[r.kieli];
  }
  function piirraAsiakkaat() {
    var suodatin = $('#asiakas-suodatin').value, haku = $('#asiakas-haku').value.trim().toLowerCase();
    var rivit = asiakasrivit.filter(function (r) {
      if (haku) { if ([r.nimi, r.sahkoposti, r.teksti, r.auto, r.testitunnus].join(' ').toLowerCase().indexOf(haku) < 0) return false; }
      return suodatin === 'avoimet' ? !r.kasitelty : !suodatin || r.laji === suodatin;
    });
    var lista = tyhjenna($('#asiakaslista'));
    if (!rivit.length) lista.appendChild(el('p', suodatin === 'avoimet' && !haku ? 'Kaikki on käsitelty.' : 'Ei tuloksia.', 'paivays'));
    rivit.forEach(function (r) { lista.appendChild(asiakaskortti(r)); });
  }
  function asiakaskortti(r) {
    var viesti = r.laji === 'viesti', polku = (viesti ? '/viestit/' : '/palautteet/') + r.id;
    var k = el('article', null, 'kortti asiakas' + (r.kasitelty ? ' himmea' : ''));
    var o = el('div', null, 'asiakas-otsikko');
    o.appendChild(el('span', viesti ? r.aihe || 'Viesti' : 'Ongelmailmoitus', 'merkki ' + (viesti ? 'ok' : 'varoitus')));
    o.appendChild(el('b', r.nimi || r.sahkoposti || 'Nimetön'));
    o.appendChild(el('span', aika(r.aika), 'paivays'));
    k.appendChild(o);
    var tiedot = el('p', null, 'paivays');
    if (r.sahkoposti) { var a = el('a', r.sahkoposti); a.href = 'mailto:' + r.sahkoposti; tiedot.appendChild(a); } else tiedot.appendChild(document.createTextNode('Ei sähköpostiosoitetta'));
    var lisat = ['Kieli: ' + (KIELINIMI[r.kieli] || r.kieli)];
    if (r.testitunnus) lisat.push('Raportti: ' + tunnus(r.testitunnus));
    if (r.auto) lisat.push('Auto: ' + r.auto);
    if (r.mittaus) lisat.push('Mittaus: ' + r.mittaus);
    if (r.versio) lisat.push('Versio: ' + r.versio + (r.laite ? ', ' + r.laite : ''));
    tiedot.appendChild(document.createTextNode(' · ' + lisat.join(' · ')));
    k.appendChild(tiedot);
    k.appendChild(el('p', r.teksti, 'viestiteksti'));
    if (r.liite || r.kuva) {
      var l = el('p');
      if (r.liite) { var la = el('a', 'Mittaustiedosto'); la.href = '/api/hallinta/palautteet/' + r.id + '/liite'; l.appendChild(la); }
      if (r.liite && r.kuva) l.appendChild(document.createTextNode(' · '));
      if (r.kuva) { var ka = el('a', 'Kuvakaappaus'); ka.href = '/api/hallinta/palautteet/' + r.id + '/kuva'; l.appendChild(ka); }
      k.appendChild(l);
    }
    r.vastaukset.forEach(function (v) { var d = el('details'); d.appendChild(el('summary', 'Vastattu ' + aika(v.aika))); d.appendChild(el('p', v.teksti, 'viestiteksti')); k.appendChild(d); });
    var muut = r.sahkoposti ? asiakasrivit.filter(function (x) { return x !== r && x.sahkoposti.toLowerCase() === r.sahkoposti.toLowerCase(); }).length : 0;
    var t = el('div', null, 'toimintorivi'); k.appendChild(t);
    if (r.sahkoposti && postiOk) t.appendChild(nappi('Vastaa', function () { avaaVastaus(k, r, polku); }));
    if (muut) t.appendChild(nappi('Saman asiakkaan muut (' + muut + ')', function () { $('#asiakas-suodatin').value = ''; $('#asiakas-haku').value = r.sahkoposti; piirraAsiakkaat(); }));
    t.appendChild(nappi(r.kasitelty ? 'Avaa uudelleen' : 'Merkitse käsitellyksi', function () { api(polku + (viesti ? '' : '/kasitelty'), { method: 'POST', body: { kasitelty: !r.kasitelty } }).then(haeAsiakkaat).catch(virhe()); }));
    t.appendChild(nappi('Poista', function () { if (window.confirm(viesti ? 'Poistetaanko viesti pysyvästi?' : 'Poistetaanko ilmoitus ja sen liitteet pysyvästi?')) api(polku, { method: 'DELETE' }).then(haeAsiakkaat).catch(virhe()); }, 'vaara'));
    return k;
  }
  function avaaVastaus(k, r, polku) {
    if (k.querySelector('.vastaus')) { k.querySelector('.vastaus textarea').focus(); return; }
    var v = el('div', null, 'vastaus');
    var s = el('select'); s.setAttribute('aria-label', 'Valmis vastaus');
    s.appendChild(new Option('Valitse valmis vastaus tai kirjoita oma', ''));
    pohjat.POHJAT.forEach(function (p) { s.appendChild(new Option(p.nimi, p.id)); });
    var ta = el('textarea'); ta.rows = 10; ta.maxLength = 5000; ta.value = vastauspohja(null, r); ta.setAttribute('aria-label', 'Vastaus osoitteeseen ' + r.sahkoposti);
    var viimeksi = ta.value;
    s.addEventListener('change', function () {
      // Omaa tekstiä ei korvata kysymättä
      if (ta.value !== viimeksi && !window.confirm('Korvataanko kirjoittamasi teksti valmiilla vastauksella?')) return;
      ta.value = viimeksi = vastauspohja(pohjat.POHJAT.filter(function (p) { return p.id === s.value; })[0], r);
    });
    var laheta = nappi('Lähetä vastaus', function () {
      if (ta.value.trim() === vastauspohja(null, r).trim()) return ilmoita('Kirjoita vastaus ennen lähettämistä.', false);
      laheta.disabled = true;
      api(polku + '/vastaa', { method: 'POST', body: { teksti: ta.value } }).then(function () { ilmoita('Vastaus lähetetty osoitteeseen ' + r.sahkoposti + '.', true); haeAsiakkaat(); })
        .catch(function (e) { laheta.disabled = false; virhe()(e); });
    });
    v.appendChild(el('p', 'Vastauksen kieli: ' + (KIELINIMI[r.kieli] || r.kieli) + '.', 'paivays'));
    v.appendChild(s); v.appendChild(ta); v.appendChild(laheta); k.appendChild(v); ta.focus();
  }
  function alustaAsiakkaat() {
    $('#asiakashaku').addEventListener('submit', function (e) { e.preventDefault(); if ($('#asiakas-haku').value.trim() && $('#asiakas-suodatin').value === 'avoimet') $('#asiakas-suodatin').value = ''; piirraAsiakkaat(); });
    $('#asiakas-suodatin').addEventListener('change', piirraAsiakkaat);
    $('#palautehaku').addEventListener('submit', function (e) {
      e.preventDefault();
      api('/palautteet?tili=' + encodeURIComponent($('#palaute-tili').value.trim())).then(function (d) {
        taulu($('#palautetaulu'), ['Aika', 'Auto', 'Kuvaus', 'Sähköposti', 'Liitteet', ''], d.palautteet, function (p) {
          var tr = el('tr'); solu(tr, aika(p.aika)); solu(tr, [p.merkki, p.malli].filter(Boolean).join(' ') || '–');
          solu(tr, p.kuvaus).style.whiteSpace = 'pre-wrap'; solu(tr, p.sahkoposti || '–');
          solu(tr, [p.liite ? 'Mittaustiedosto' : '', p.kuva ? 'Kuvakaappaus' : ''].filter(Boolean).join(', ') || '–');
          solu(tr, '').appendChild(nappi('Poista', function () { if (window.confirm('Poistetaanko ilmoitus ja sen liitteet pysyvästi?')) api('/palautteet/' + p.id, { method: 'DELETE' }).then(function () { tr.remove(); paivitaLaskurit(); }).catch(virhe()); }, 'vaara'));
          return tr;
        });
      }).catch(virhe());
    });
  }

  // ------------------------------------------------------------ Beta-testaajat
  var bt = null, btMuokattu = false;
  var BT_TILA = { uusi: ['Uusi', 'varoitus'], odottaa: ['Odottaa', 'neutraali'], kutsuttu: ['Kutsuttu', 'ok'], lopettanut: ['Lopettanut', 'neutraali'] };
  var btValitut = {}, btAuki = {}, btViesti = null;
  function haeTestaajat() {
    return api('/testaajat').then(function (d) {
      bt = d; var m = d.maarat;
      $('#bt-siirto').classList.toggle('piilossa', !m.viesteissa);
      $('#bt-siirto-teksti').textContent = 'Viesteissä on aiempia beta-ilmoittautumisia: ' + m.viesteissa + '. Siirrossa Google-tili haetaan viestin tekstistä. Näille testaajille ei ole vielä kerrottu osoitteen välittämisestä Googlelle, joten pyydä heiltä ensin lupa.';
      $('#bt-tilanne').textContent = 'Uusia ' + m.uusia + ', odottavia ' + (m.odottamassa || 0) + ', kutsuttuja ' + m.kutsuttuja + ', lopettaneita ' + m.lopettaneita + '.' + (m.lupaPuuttuu ? ' Lupa puuttuu: ' + m.lupaPuuttuu + '.' : '');
      var ids = {}; d.testaajat.forEach(function (x) { ids[x.id] = true; });
      Object.keys(btValitut).forEach(function (id) { if (!ids[id]) delete btValitut[id]; });
      $('#bt-kopioi').textContent = 'Kopioi uudet Google-tilit (' + m.kopioimatta + ')'; $('#bt-kopioi').disabled = !m.kopioimatta;
      $('#bt-laheta').textContent = 'Lähetä ohjeet (' + m.ohjeOdottaa + ')'; $('#bt-laheta').disabled = !m.ohjeOdottaa;
      if (document.activeElement !== $('#bt-linkki')) $('#bt-linkki').value = d.linkki;
      if (!btMuokattu) naytaBetaviesti();   // kesken oleva muokkaus säilyy, kun lista päivittyy
      var ps = $('#bt-pohja');
      if (ps.options.length <= 2) Object.keys(d.pohjat || {}).forEach(function (k) { var o = el('option', d.pohjat[k].nimi); o.value = k; ps.appendChild(o); });
      piirraTestaajat(); paivitaLaskurit();
    }).catch(virhe());
  }
  function testaajanVaihe(x) {
    if (x.tila === 'lopettanut') return 'Lopetti ' + aika(x.lopetti) + '.';
    if (x.tila === 'odottaa') return 'Odottaa. Osoitetta ei viedä Play Consoleen ennen kuin palautat testaajan.' + (x.viimeisinViesti ? ' Viimeisin viesti ' + aika(x.viimeisinViesti) + '.' : '');
    if (x.kutsuttu) return 'Ohjeet lähetetty ' + aika(x.kutsuttu) + '.' + (x.kopioitu ? '' : ' Google-tili on muuttunut: lisää se Play Consoleen.');
    if (!x.googleTili) return 'Google-tilin osoite puuttuu. Pyydä se testaajalta ja lisää se tähän.';
    if (!x.googleTieto) return x.lupaPyydetty ? 'Lupa pyydetty ' + aika(x.lupaPyydetty) + '. Merkitse lupa saaduksi, kun testaaja on vastannut.' : 'Lupa osoitteen lisäämiseen puuttuu.';
    return x.kopioitu ? 'Odottaa ohjeita (vaihe 2).' : 'Lisättävä Play Consoleen (vaihe 1).';
  }
  function naytettavat() {
    var f = $('#bt-suodatin').value, q = $('#bt-haku').value.trim().toLowerCase();
    return bt.testaajat.filter(function (x) {
      if (f === 'aktiiviset' ? x.tila === 'lopettanut' : (f !== 'kaikki' && x.tila !== f)) return false;
      if (!q) return true;
      return [x.nimi, x.auto, x.lukulaite, x.sahkoposti, x.googleTili, x.maa, x.muistiinpano].join(' ').toLowerCase().indexOf(q) >= 0;
    });
  }
  function valitut() { return bt.testaajat.filter(function (x) { return btValitut[x.id]; }); }
  function paivitaValinnat() {
    var v = valitut(), n = naytettavat();
    $('#bt-valittu').textContent = v.length ? 'Valittuna ' + v.length + '.' : 'Ei valittuja.';
    $('#bt-kaikki').checked = n.length > 0 && n.every(function (x) { return btValitut[x.id]; });
    ['bt-viesti-valituille', 'bt-play-valitut', 'bt-odottamaan', 'bt-palauta'].forEach(function (id) { $('#' + id).disabled = !v.length; });
  }
  function piirraTestaajat() {
    var lista = tyhjenna($('#testaajalista'));
    if (!bt.testaajat.length) lista.appendChild(el('p', 'Testaajia ei ole vielä. Kun beta-testaajahaku on päällä (Sivusto ja ehdot), ilmoittautumiset tulevat tähän.', 'paivays'));
    else {
      var n = naytettavat();
      if (!n.length) lista.appendChild(el('p', 'Hakuehdoilla ei löytynyt testaajia.', 'paivays'));
      n.forEach(function (x) { lista.appendChild(testaajarivi(x)); });
    }
    paivitaValinnat();
  }
  function testaajarivi(x) {
    var r = el('div', null, 'bt-rivi' + (x.tila === 'lopettanut' ? ' himmea' : ''));
    var paa = el('div', null, 'bt-rivi-paa');
    var c = document.createElement('input'); c.type = 'checkbox'; c.checked = !!btValitut[x.id]; c.setAttribute('aria-label', 'Valitse ' + x.nimi);
    c.addEventListener('change', function () { if (c.checked) btValitut[x.id] = true; else delete btValitut[x.id]; paivitaValinnat(); });
    var nimi = el('button', x.nimi, 'linkki'); nimi.type = 'button'; nimi.setAttribute('aria-expanded', btAuki[x.id] ? 'true' : 'false');
    nimi.addEventListener('click', function () { if (btAuki[x.id]) delete btAuki[x.id]; else btAuki[x.id] = true; piirraTestaajat(); });
    paa.appendChild(c); paa.appendChild(nimi);
    paa.appendChild(el('span', x.auto || '–', 'bt-auto')); paa.appendChild(el('span', x.lukulaite || '–', 'bt-lukulaite'));
    var t = el('span', null); t.appendChild(el('span', BT_TILA[x.tila][0], 'merkki ' + BT_TILA[x.tila][1])); t.appendChild(document.createTextNode(' ' + (x.kieli || 'fi').toUpperCase()));
    paa.appendChild(t);
    r.appendChild(paa);
    if (btAuki[x.id]) r.appendChild(testaajakortti(x));
    return r;
  }
  function muutaValitut(body, ehto, teksti) {
    var v = valitut().filter(ehto);
    if (!v.length) return ilmoita('Valituista yksikään ei sovi tähän toimintoon.', false);
    v.reduce(function (p, x) { return p.then(function () { return api('/testaajat/' + x.id, { method: 'POST', body: body }); }); }, Promise.resolve())
      .then(function () { ilmoita(teksti + ': ' + v.length + '.', true); return haeTestaajat(); }).catch(virhe());
  }

  // ---------------- Viesti valituille (oma tai yhteinen)
  function avaaViesti(idt) {
    btViesti = { idt: idt };
    $('#bt-viestikortti').classList.remove('piilossa');
    $('#bt-pohja').value = '';
    var kielet = tyhjenna($('#bt-viesti-kielet'));
    ['fi', 'en', 'sv'].forEach(function (k) {
      var f = el('fieldset'); f.dataset.kieli = k;
      f.appendChild(el('legend', { fi: 'Suomi', en: 'Englanti', sv: 'Ruotsi' }[k]));
      var o = document.createElement('input'); o.maxLength = 150; o.className = 'bt-v-otsikko'; o.setAttribute('aria-label', 'Otsikko ' + KIELINIMI[k]); o.placeholder = 'Otsikko';
      var t = document.createElement('textarea'); t.rows = 10; t.maxLength = 5000; t.className = 'bt-v-teksti'; t.setAttribute('aria-label', 'Teksti ' + KIELINIMI[k]);
      f.appendChild(o); f.appendChild(t); kielet.appendChild(f);
    });
    $('#bt-viesti-eteneminen').textContent = '';
    api('/testaajat/esikatselu', { method: 'POST', body: { idt: idt } }).then(function (d) {
      btViesti.kielittain = d.kielittain;
      var osat = Object.keys(d.kielittain).map(function (k) { return KIELINIMI[k] + ' ' + d.kielittain[k]; });
      $('#bt-viesti-vastaanottajat').textContent = 'Vastaanottajia ' + d.vastaanottajia + (osat.length ? ' (' + osat.join(', ') + ')' : '') + '.' + (d.vastaanottajia < idt.length ? ' Lopettaneet jätetään pois yhteisestä viestistä.' : '');
      $$('#bt-viesti-kielet fieldset').forEach(function (f) { f.classList.toggle('himmea', !d.kielittain[f.dataset.kieli]); });
      $('#bt-viesti-laheta').textContent = 'Lähetä (' + d.vastaanottajia + ')'; $('#bt-viesti-laheta').disabled = !d.vastaanottajia;
    }).catch(virhe());
    $('#bt-viestikortti').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  function viestiKentat() {
    var v = {};
    $$('#bt-viesti-kielet fieldset').forEach(function (f) { v[f.dataset.kieli] = { otsikko: f.querySelector('.bt-v-otsikko').value, teksti: f.querySelector('.bt-v-teksti').value }; });
    return v;
  }
  function taytaPohja(avain) {
    $$('#bt-viesti-kielet fieldset').forEach(function (f) {
      var k = f.dataset.kieli, p = avain === 'ohje' ? bt.viestipohjat[k] : (avain ? bt.pohjat[avain][k] : { otsikko: '', teksti: '' });
      f.querySelector('.bt-v-otsikko').value = p.otsikko; f.querySelector('.bt-v-teksti').value = p.teksti;
    });
  }
  function lahetaViesti(testi) {
    if (!btViesti) return;
    if (!bt.postiKaytossa) return ilmoita('Sähköpostia ei ole asetettu. Aseta se kohdassa Sivusto ja ehdot → Sähköposti.', false);
    var body = { idt: btViesti.idt, viestit: viestiKentat(), testi: !!testi };
    if (!testi && !window.confirm('Lähetetäänkö viesti ' + $('#bt-viesti-laheta').textContent.replace(/\D/g, '') + ' testaajalle?')) return;
    var e = $('#bt-viesti-eteneminen'); e.textContent = 'Lähetetään…';
    api('/testaajat/viesti', { method: 'POST', body: body }).then(function (d) {
      if (testi) { e.textContent = 'Testiviesti lähetetty omaan osoitteeseesi (' + d.testi + ' kieltä).'; return; }
      e.textContent = 'Lähetetty ' + d.lahetetty + '.' + (d.virheet.length ? ' Ei lähtenyt: ' + d.virheet.join(' ') : '');
      ilmoita(d.virheet.length ? 'Osa viesteistä ei lähtenyt: ' + d.virheet.length + '.' : 'Viesti lähetetty: ' + d.lahetetty + '.', !d.virheet.length);
      haeTestaajat();
    }).catch(function (v) { e.textContent = ''; virhe()(v); });
  }
  function testaajakortti(x) {
    var k = el('article', null, 'kortti asiakas' + (x.tila === 'lopettanut' ? ' himmea' : ''));
    var o = el('div', null, 'asiakas-otsikko');
    o.appendChild(el('span', BT_TILA[x.tila][0], 'merkki ' + BT_TILA[x.tila][1])); o.appendChild(el('b', x.nimi)); o.appendChild(el('span', aika(x.aika), 'paivays'));
    k.appendChild(o);
    k.appendChild(el('p', testaajanVaihe(x), x.tila !== 'lopettanut' && (!x.googleTili || !x.googleTieto) ? 'huomio-teksti' : ''));
    var dl = el('dl', null, 'tiedot');
    [['Sähköposti', x.sahkoposti], ['Google-tili', x.googleTili], ['Auto', x.auto], ['Lukulaite', x.lukulaite], ['Puhelin', x.puhelin], ['Maa ja kieli', [x.maa, KIELINIMI[x.kieli]].filter(Boolean).join(', ')], ['Viesti', x.viesti], ['Muistiinpano', x.muistiinpano]]
      .forEach(function (r) { if (r[1]) { dl.appendChild(el('dt', r[0])); dl.appendChild(el('dd', r[1])); } });
    k.appendChild(dl);
    var r = el('div', null, 'toimintorivi'); k.appendChild(r);
    var muuta = function (body) { return api('/testaajat/' + x.id, { method: 'POST', body: body }).then(haeTestaajat).catch(virhe()); };
    var laheta = function (tyyppi, teksti) { lahetaTestaajalle(x, tyyppi).then(function () { ilmoita(teksti + ' lähetetty osoitteeseen ' + x.sahkoposti + '.', true); haeTestaajat(); }).catch(virhe()); };
    if (x.tila !== 'lopettanut') {
      if (!x.googleTieto) {
        r.appendChild(nappi(x.lupaPyydetty ? 'Pyydä lupa uudelleen' : 'Pyydä lupa', function () { laheta('lupa', 'Lupapyyntö'); }));
        r.appendChild(nappi('Lupa saatu', function () { muuta({ googleTieto: true }); }));
      }
      if (x.kutsuttu && x.kopioitu) r.appendChild(nappi('Lähetä ohjeet uudelleen', function () { if (window.confirm('Lähetetäänkö ohjeet uudelleen osoitteeseen ' + x.sahkoposti + '?')) laheta('ohje', 'Ohjeet'); }));
      r.appendChild(nappi(x.googleTili ? 'Muuta Google-tiliä' : 'Lisää Google-tili', function () { var g = window.prompt('Google-tilin sähköpostiosoite', x.googleTili); if (g !== null && g.trim() && g.trim().toLowerCase() !== x.googleTili) muuta({ googleTili: g }); }));
    }
    r.appendChild(nappi('Oma viesti', function () { avaaViesti([x.id]); }));
    var ks = document.createElement('select'); ks.className = 'pieni'; ks.setAttribute('aria-label', 'Testaajan kieli');
    ['fi', 'en', 'sv'].forEach(function (k) { var o = el('option', 'Kieli: ' + KIELINIMI[k]); o.value = k; if ((x.kieli || 'fi') === k) o.selected = true; ks.appendChild(o); });
    ks.addEventListener('change', function () { muuta({ kieli: ks.value }); });
    r.appendChild(ks);
    if (x.tila === 'uusi') r.appendChild(nappi('Siirrä odottamaan', function () { muuta({ tila: 'odottaa' }); }));
    if (x.tila === 'odottaa') r.appendChild(nappi('Palauta uusiksi', function () { muuta({ tila: 'uusi' }); }));
    if (x.kopioitu && x.tila !== 'lopettanut') r.appendChild(nappi('Poista Play-merkintä', function () { if (window.confirm('Merkitäänkö, ettei osoitetta ' + x.googleTili + ' ole lisätty Play Consoleen? Se tulee silloin uudelleen kopioitavaksi.')) muuta({ kopioitu: false }); }));
    r.appendChild(nappi('Muistiinpano', function () { var m = window.prompt('Muistiinpano (näkyy vain hallinnassa)', x.muistiinpano); if (m !== null) muuta({ muistiinpano: m }); }));
    r.appendChild(nappi(x.tila === 'lopettanut' ? 'Palauta testaajaksi' : 'Merkitse lopettaneeksi', function () {
      muuta({ tila: x.tila === 'lopettanut' ? 'uusi' : 'lopettanut' }).then(function () { if (x.tila !== 'lopettanut' && x.kopioitu) ilmoita('Poista osoite ' + x.googleTili + ' myös Play Consolen testaajaluettelosta.', false); });
    }));
    r.appendChild(nappi('Poista', function () {
      if (!window.confirm('Poistetaanko testaajan ' + x.nimi + ' tiedot pysyvästi?')) return;
      api('/testaajat/' + x.id, { method: 'DELETE' }).then(haeTestaajat).then(function () { if (x.kopioitu) ilmoita('Tiedot poistettu. Poista osoite ' + x.googleTili + ' myös Play Consolen testaajaluettelosta.', false); }).catch(virhe());
    }, 'vaara'));
    return k;
  }
  function lahetaTestaajalle(x, tyyppi) { return api('/testaajat/' + x.id + '/laheta', { method: 'POST', body: { tyyppi: tyyppi } }); }
  // Viestit lähetetään yksi kerrallaan: eteneminen näkyy, ja yhden osoitteen virhe ei pysäytä muita.
  function lahetaOhjeet() {
    var jono = bt.testaajat.filter(function (x) { return x.tila === 'uusi' && x.kopioitu; });
    if (!jono.length) return;
    if (!bt.postiKaytossa) return ilmoita('Sähköpostia ei ole asetettu. Aseta se kohdassa Sivusto ja ehdot → Sähköposti.', false);
    if (!bt.linkki) { $('#bt-linkki').closest('details').open = true; $('#bt-linkki').focus(); return ilmoita('Tallenna ensin Google Playn liittymislinkki.', false); }
    if (!window.confirm('Lähetetäänkö ohjeet ' + jono.length + ' testaajalle? Varmista, että olet tallentanut osoitteet Play Consoleen. Muuten linkki ei toimi.')) return;
    var b = $('#bt-laheta'), e = $('#bt-eteneminen'), ok = 0, virheet = [];
    b.disabled = true;
    jono.reduce(function (p, x, i) {
      return p.then(function () { e.textContent = 'Lähetetään ' + (i + 1) + '/' + jono.length + '…'; return lahetaTestaajalle(x, 'ohje').then(function () { ok++; }, function (v) { virheet.push(v.message); }); });
    }, Promise.resolve()).then(function () {
      e.textContent = 'Lähetetty ' + ok + '/' + jono.length + '.' + (virheet.length ? ' ' + virheet.join(' ') : '');
      ilmoita(virheet.length ? 'Osa viesteistä ei lähtenyt: ' + virheet.length + '. Voit yrittää uudelleen.' : 'Ohjeet lähetetty: ' + ok + '.', !virheet.length);
      haeTestaajat();
    });
  }
  function naytaBetaviesti() {
    btMuokattu = false;
    var p = bt.viestipohjat[$('#bt-kieli').value];
    $('#bt-otsikko').value = p.otsikko; $('#bt-teksti').value = p.teksti;
    $('#bt-viesti-tila').textContent = p.oma ? 'Käytössä on muokkaamasi teksti.' : 'Käytössä on oletusteksti.';
  }
  function tallennaBetaviesti(body) {
    body.kieli = $('#bt-kieli').value;
    api('/testaajat/viestipohja', { method: 'PUT', body: body }).then(function (d) { bt.viestipohjat = d.viestipohjat; naytaBetaviesti(); ilmoita('Viesti tallennettu.', true); }).catch(virhe());
  }
  function alustaTestaajat() {
    $('#bt-kasin-lomake').addEventListener('submit', function (e) {
      e.preventDefault();
      var arvo = function (id) { return $(id).value.trim(); };
      api('/testaajat', { method: 'POST', body: { nimi: arvo('#btk-nimi'), sahkoposti: arvo('#btk-sahkoposti'), googleTili: arvo('#btk-google'), auto: arvo('#btk-auto'),
        lukulaite: arvo('#btk-lukulaite'), maa: arvo('#btk-maa'), kieli: $('#btk-kieli').value, muistiinpano: arvo('#btk-muistiinpano') } }).then(function (d) {
        ilmoita('Testaaja ' + d.nimi + ' lisätty. Lisää Google-tili Play Consoleen ja lähetä ohjeet.', true);
        $('#bt-kasin-lomake').reset(); haeTestaajat();
      }).catch(virhe());
    });
    $('#bt-siirra').addEventListener('click', function () { api('/testaajat/siirra', { method: 'POST' }).then(function (d) { ilmoita('Ilmoittautumisia siirretty: ' + d.siirretty + '.', true); haeTestaajat(); }).catch(virhe()); });
    $('#bt-kopioi').addEventListener('click', function () {
      api('/testaajat/google?vain=uudet').then(function (d) {
        return kopioi(d.tilit.map(function (x) { return x.googleTili; }).join(', '), $('#bt-osoitteet')).then(function (ok) {
          ilmoita(ok ? 'Osoitteet kopioitu leikepöydälle: ' + d.tilit.length + '. Liitä ne Play Consoleen ja tallenna luettelo.' : 'Selain ei sallinut kopiointia. Kopioi osoitteet kentästä.', ok);
          return api('/testaajat/kopioitu', { method: 'POST', body: { idt: d.tilit.map(function (x) { return x.id; }) } });
        });
      }).then(haeTestaajat).catch(virhe());
    });
    $('#bt-laheta').addEventListener('click', lahetaOhjeet);
    $('#bt-suodatin').addEventListener('change', piirraTestaajat);
    $('#bt-haku').addEventListener('input', piirraTestaajat);
    $('#bt-kaikki').addEventListener('change', function () {
      var on = $('#bt-kaikki').checked;
      naytettavat().forEach(function (x) { if (on) btValitut[x.id] = true; else delete btValitut[x.id]; });
      piirraTestaajat();
    });
    $('#bt-viesti-valituille').addEventListener('click', function () { var v = valitut(); if (v.length) avaaViesti(v.map(function (x) { return x.id; })); });
    $('#bt-odottamaan').addEventListener('click', function () { muutaValitut({ tila: 'odottaa' }, function (x) { return x.tila === 'uusi'; }, 'Siirretty odottamaan'); });
    $('#bt-palauta').addEventListener('click', function () { muutaValitut({ tila: 'uusi' }, function (x) { return x.tila === 'odottaa'; }, 'Palautettu uusiksi'); });
    $('#bt-play-valitut').addEventListener('click', function () {
      var idt = valitut().map(function (x) { return x.id; });
      api('/testaajat/google?idt=' + encodeURIComponent(idt.join(','))).then(function (d) {
        if (!d.tilit.length) return ilmoita('Valituista ei ole vietäviä Google-tilejä (odottavat, lopettaneet ja luvattomat jäävät pois).', false);
        return kopioi(d.tilit.map(function (x) { return x.googleTili; }).join(', '), $('#bt-osoitteet')).then(function (ok) {
          if (!window.confirm((ok ? 'Osoitteet kopioitu leikepöydälle: ' + d.tilit.length + '.' : 'Selain ei sallinut kopiointia. Kopioi osoitteet kentästä.') + ' Liitä ne Play Consoleen ja tallenna luettelo. Merkitäänkö ne lisätyiksi?')) return;
          return api('/testaajat/kopioitu', { method: 'POST', body: { idt: d.tilit.map(function (x) { return x.id; }) } }).then(function () { ilmoita('Merkitty lisätyiksi Play Consoleen: ' + d.tilit.length + '.', true); });
        });
      }).then(haeTestaajat).catch(virhe());
    });
    $('#bt-pohja').addEventListener('change', function () { taytaPohja($('#bt-pohja').value); });
    $('#bt-viesti-laheta').addEventListener('click', function () { lahetaViesti(false); });
    $('#bt-viesti-testi').addEventListener('click', function () { lahetaViesti(true); });
    $('#bt-viesti-sulje').addEventListener('click', function () { btViesti = null; $('#bt-viestikortti').classList.add('piilossa'); });
    $('#bt-csv').addEventListener('click', function () {
      api('/testaajat/google').then(function (d) {
        if (!d.tilit.length) return ilmoita('Vietäviä osoitteita ei ole.', false);
        // Play Console ei hyväksy UTF-8-tiedostoa, jonka alussa on tavujärjestysmerkki.
        lataaTiedosto('akveri-testaajat.csv', d.tilit.map(function (x) { return x.googleTili; }).join('\n') + '\n', 'text/csv');
        return api('/testaajat/kopioitu', { method: 'POST', body: { idt: d.tilit.map(function (x) { return x.id; }) } }).then(haeTestaajat);
      }).catch(virhe());
    });
    $('#bt-posti').addEventListener('click', function () {
      var o = bt.testaajat.filter(function (x) { return x.tila !== 'lopettanut'; }).map(function (x) { return x.sahkoposti; });
      if (!o.length) return ilmoita('Testaajia ei ole.', false);
      kopioi(o.join(', '), $('#bt-osoitteet')).then(function (ok) { ilmoita(ok ? 'Sähköpostiosoitteet kopioitu: ' + o.length + '. Liitä ne piilokopiokenttään.' : 'Selain ei sallinut kopiointia. Kopioi osoitteet kentästä.', ok); });
    });
    $('#bt-paata').addEventListener('click', function () { if (window.confirm('Merkitäänkö kaikki testaajat lopettaneiksi? Tiedot poistuvat puolen vuoden kuluttua. Poista osoitteet myös Play Consolen luettelosta.')) api('/testaajat/paata', { method: 'POST' }).then(function (d) { ilmoita('Lopettaneiksi merkitty: ' + d.lopetettu + '.', true); haeTestaajat(); }).catch(virhe()); });
    $('#bt-linkkilomake').addEventListener('submit', function (e) { e.preventDefault(); api('/asetukset', { method: 'PUT', body: { betaLinkki: $('#bt-linkki').value.trim() } }).then(function (a) { bt.linkki = a.betaLinkki; ilmoita('Liittymislinkki tallennettu.', true); }).catch(virhe()); });
    $('#bt-kieli').addEventListener('change', naytaBetaviesti);
    ['bt-otsikko', 'bt-teksti'].forEach(function (id) { $('#' + id).addEventListener('input', function () { btMuokattu = true; }); });
    $('#bt-viestilomake').addEventListener('submit', function (e) { e.preventDefault(); tallennaBetaviesti({ otsikko: $('#bt-otsikko').value, teksti: $('#bt-teksti').value }); });
    $('#bt-oletus').addEventListener('click', function () { if (window.confirm('Palautetaanko oletusteksti? Muokkaamasi teksti poistetaan.')) tallennaBetaviesti({ oletus: true }); });
  }
  var LATAA = {
    tietoturva: function () {
      var s = $('#tt-suodatin').value;
      api('/tietoturva' + (s === 'avoimet' ? '?avoimet=1' : s ? '?taso=' + s : '')).then(function (d) {
        $('#tt-ilmoitukset').checked = d.asetukset.ilmoitukset; $('#tt-autoesto').checked = d.asetukset.autoesto;
        $('#tt-omaip').textContent = 'Oma osoitteesi nyt: ' + d.omaIp + '. Omaa osoitetta ei voi estää.';
        taulu($('#estotaulu'), ['IP-osoite', 'Estetty', 'Päättyy', 'Syy', ''], d.estot, function (e) {
          var tr = el('tr'); solu(tr, e.ip); solu(tr, aika(e.lisatty)); solu(tr, e.asti ? aika(e.asti) : 'Pysyvä'); solu(tr, e.syy || '–');
          var t = el('td'); t.appendChild(nappi('Poista esto', function () { api('/tietoturva/esto', { method: 'DELETE', body: { ip: e.ip } }).then(LATAA.tietoturva).catch(virhe()); })); tr.appendChild(t);
          return tr;
        });
        taulu($('#tapahtumataulu'), ['Viimeksi', 'Taso', 'Tapahtuma', '#Määrä', 'IP-osoite', 'Tili', 'Lisätieto', ''], d.rivit, function (r) {
          var tr = el('tr'); if (r.kasitelty) tr.className = 'himmea';
          solu(tr, aika(r.viimeksi));
          var tt = el('td'); tt.appendChild(el('span', r.taso === 'vakava' ? 'Vakava' : 'Huomio', 'merkki ' + (r.taso === 'vakava' ? 'virhe' : 'varoitus'))); tr.appendChild(tt);
          var n = el('td'); n.appendChild(el('b', r.nimi)); n.appendChild(el('br')); n.appendChild(el('span', r.ohje, 'paivays'));
          if (r.estetty) { n.appendChild(el('br')); n.appendChild(el('span', 'Osoite estettiin automaattisesti.', 'huomio-teksti')); }
          if (r.ilmoitettu) { n.appendChild(el('br')); n.appendChild(el('span', 'Ilmoitettu sähköpostiin.', 'paivays')); }
          tr.appendChild(n);
          solu(tr, String(r.maara), 'luku'); solu(tr, r.ip || '–'); solu(tr, r.tili || r.kayttaja || '–');
          var l = el('td'); l.style.whiteSpace = 'pre-wrap'; l.textContent = [r.polku, r.lisatieto].filter(Boolean).join('\n') || '–'; tr.appendChild(l);
          var t = el('td');
          t.appendChild(nappi(r.kasitelty ? 'Avaa' : 'Käsitelty', function () { api('/tietoturva/' + r.id, { method: 'POST', body: { kasitelty: !r.kasitelty } }).then(LATAA.tietoturva).catch(virhe()); }));
          if (r.ip && r.ip !== d.omaIp && !d.estot.some(function (e) { return e.ip === r.ip; })) {
            t.appendChild(document.createTextNode(' '));
            t.appendChild(nappi('Estä 24 h', function () { api('/tietoturva/esto', { method: 'POST', body: { ip: r.ip, kesto: '24h', syy: r.nimi } }).then(function () { ilmoita('Osoite ' + r.ip + ' estettiin 24 tunniksi.', true); LATAA.tietoturva(); }).catch(virhe()); }, 'vaara'));
          }
          tr.appendChild(t);
          return tr;
        });
      }).catch(virhe());
    },
    asiakkaat: haeAsiakkaat,
    testaajat: haeTestaajat,
    tietosuoja: function () { tyhjenna($('#palautetaulu')); },
    kehitys: function () {
      api('/kokemukset').then(function (d) {
        $('#kokemus-maara').textContent = 'Käyttökertoja ' + d.rivit.length + '.';
        var TILA = KOKEMUSTILAT;
        // Viimeisimmät käyttökerrat (rivit, joilla on aika; uusin ensin)
        var ajalliset = d.rivit.filter(function (r) { return r.aika; }).sort(function (a, b) { return String(b.aika).localeCompare(String(a.aika)); }).slice(0, 50);
        taulu($('#kayttotaulu'), ['Aika', 'Mitä', 'Auto', 'Lukulaite', 'Tili', 'Lisätieto'], ajalliset, function (r) {
          var tr = el('tr'); solu(tr, aika(String(r.aika).replace('Z', ':00Z')));
          solu(tr, (TILA[r.tila] || r.tila) + (r.mittaustyyppi && r.mittaustyyppi !== r.tila ? ' · ' + r.mittaustyyppi : '') + ' · ' + (r.versio || ''));
          solu(tr, [r.merkki, r.malli, r.vuosimalli].filter(Boolean).join(' ') || (r.vin_alku || '–'));
          solu(tr, [r.sovitin || r.sovitin_malli, YHTEYS[r.yhteystapa]].filter(Boolean).join(' · ') || '–');
          solu(tr, r.tili || '–', 'tunnus');
          solu(tr, r.syy || (r.tila === 'kartoitus' ? Object.keys(r.kyselyt || {}).length + ' kyselyä' : r.tila === 'vaylakartoitus' ? (r.vayla || []).length + ' viestityyppiä' : '') || '–');
          return tr;
        });
        taulu($('#kokemustaulu'), ['Merkki', 'Malli', 'Valmistenumeron alku', '#Käyttökertoja', 'Lopputulokset', '#Kunto saatu', '#Mittarilukema autosta', 'Kennoryhmiä autossa', 'Varaustilan ero levossa', 'Ei vastausta'], kokemusmallit(d.rivit), function (m) {
          var tr = el('tr'); solu(tr, m.merkki); solu(tr, m.malli); solu(tr, Object.keys(m.vin).join(', ') || '–');
          solu(tr, String(m.n), 'luku');
          solu(tr, Object.keys(m.tilat).map(function (t) { return (TILA[t] || t) + ' ' + m.tilat[t]; }).join(', '));
          solu(tr, m.kunto + '/' + m.n, 'luku'); solu(tr, m.odo + '/' + m.n, 'luku');
          solu(tr, Object.keys(m.kennot).join(', ') || '–');
          // Akunhallinnan ja kennojännitteistä päätellyn varaustilan ero (%-yksikköä): suurin poikkeama ensin
          var se = m.soc.slice().sort(function (a, b) { return Math.abs(b) - Math.abs(a); });
          solu(tr, se.length ? se.slice(0, 3).map(function (v) { return (v > 0 ? '+' : '') + String(Math.round(v * 10) / 10).replace('.', ','); }).join(', ') + ' %-yks.' : '–');
          solu(tr, Object.keys(m.puuttuu).join(', ') || '–');
          return tr;
        });
      }).catch(virhe());
      api('/kokemukset').then(function (d) {
        var TILA2 = KOKEMUSTILAT;
        taulu($('#sovitintaulu'), ['Lukulaite', 'Yhteys', 'Tuki', 'Alusta', 'Merkki', '#Käyttökertoja', 'Lopputulokset', '#Laatuseula esti', '#Keskeytetty sovittimen takia', '#Virtatiedot Hz (pienin)', '#Ylivuodot', 'Rikkinäiset rivit'], sovitinkokemukset(d.rivit), function (m) {
          var tr = el('tr'); solu(tr, m.sovitin); solu(tr, m.yhteystapa); solu(tr, m.tuki || '–'); solu(tr, m.alusta); solu(tr, m.merkki);
          solu(tr, String(m.n), 'luku');
          solu(tr, Object.keys(m.tilat).map(function (t) { return (TILA2[t] || t) + ' ' + m.tilat[t]; }).join(', '));
          solu(tr, String(m.estetty), 'luku'); solu(tr, String(m.keskeytetty), 'luku');
          solu(tr, m.hz.length ? String(Math.min.apply(null, m.hz)).replace('.', ',') : '–', 'luku');
          solu(tr, String(m.ylivuodot), 'luku');
          solu(tr, m.rivit ? (Math.round(1000 * m.roska / m.rivit) / 10).toString().replace('.', ',') + ' %' : '–');
          return tr;
        });
      }).catch(virhe());
      api('/kayrat').then(function (d) { $('#kayra-maara').textContent = 'Käyriä ' + d.rivit.length + '.'; }).catch(virhe());
      api('/kehitystiedostot').then(function (d) {
        taulu($('#kehitystaulu'), ['Aika', 'Merkki', 'Malli', 'Mittaus', 'Versio', '#Koko kt', ''], d.rivit, function (r) {
          var tr = el('tr'); solu(tr, (r.aika || '').slice(0, 16).replace('T', ' ')); solu(tr, r.merkki || '–'); solu(tr, r.malli || '–');
          solu(tr, (r.mittaustyyppi || '–') + (r.testi ? ' (testi)' : r.beta ? ' (beta)' : '') + (r.keskeytynyt ? ', keskeytynyt' + (r.syy ? ': ' + r.syy : '') : '')); solu(tr, r.versio || '–'); solu(tr, String(Math.round((r.koko || 0) / 1024)), 'luku');
          var l = el('td'); var a = el('a', 'Lataa'); a.href = '/api/hallinta/kehitystiedostot/' + r.id; a.setAttribute('download', 'kehitys-' + r.id + '.akveri'); l.appendChild(a); tr.appendChild(l);
          return tr;
        });
      }).catch(virhe());
      api('/tilasto').then(function (d) {
        $('#tilasto-maara').textContent = 'Rivejä ' + d.rivit.length + '.';
        taulu($('#mallitaulu'), ['Merkki', 'Malli', '#Mittauksia', '#Kunto keskim. %', '#Pienin %', '#Suurin %', '#Testitileiltä'], mallit(d.rivit), function (m) {
          var tr = el('tr'); solu(tr, m.merkki); solu(tr, m.malli);
          [m.n, m.ka, m.min, m.max, m.testi].forEach(function (x) { solu(tr, x === null ? '–' : String(x).replace('.', ','), 'luku'); });
          return tr;
        });
      }).catch(virhe());
    },
    yleiskatsaus: function () {
      api('/yhteenveto').then(function (d) {
        asetaHylly(d.hylly); asetaLaskurit(d);
        var k = tyhjenna($('#tunnusluvut'));
        (HYLLY ? [['Tilejä', d.tilit], ['Mittauksia 30 pv', d.testit30], ['Rekisteröityjä raportteja 30 pv', d.raportit30], ['Avoimia testilupia', d.avoimetLuvat], ['Asiakkaita odottaa vastausta', d.uudetViestit + d.uudetIlmoitukset], ['Uusia beta-testaajia', d.beta.uusia]]
          : [['Tilejä', d.tilit], ['Krediittejä tileillä', d.krediititTileilla], ['Mittauksia 30 pv', d.testit30], ['Rekisteröityjä raportteja 30 pv', d.raportit30],
         ['Avoimia testilupia', d.avoimetLuvat], ['Avoimia hyvityspyyntöjä', d.hyvityspyynnot], ['Ostoja 30 pv', d.ostot30], ['Asiakkaita odottaa vastausta', d.uudetViestit + d.uudetIlmoitukset], ['Uusia beta-testaajia', d.beta.uusia]])
          .forEach(function (x) { var c = el('div', null, 'kortti'); c.appendChild(el('b', x[1])); c.appendChild(el('span', x[0])); k.appendChild(c); });
        var h = tyhjenna($('#huomiot'));
        h.appendChild(el('h2', 'Tila'));
        var ul = el('ul', null, 'lista');
        if (d.vanhatAvoimetLuvat) ul.appendChild(el('li', 'Avoimista testiluvista ' + d.vanhatAvoimetLuvat + ' on ollut avoinna yli vuorokauden. Mittaus on jäänyt kesken. Versiosta 1.0.20 alkaen sovellus peruu tällaisen luvan ja lähettää keskeytyksen tiedot kehitykseen, kun se käynnistetään seuraavan kerran.'));
        tehtavat(d).forEach(function (x) { var li = el('li', x[0] + ' ', 'huomio-teksti'); li.appendChild(nappi('Avaa', function () { valitse(x[1]); })); ul.appendChild(li); });
        if (!HYLLY) ul.appendChild(el('li', d.googleKaytossa ? 'Google Play -ostojen tarkistus on käytössä.' : 'Google Play -ostojen tarkistus EI ole käytössä' + (d.googleVirhe ? ': ' + d.googleVirhe : '. Lisää palvelutilin avain ja sovelluksen paketti Hallintatyökalun AKVERI-välilehdellä.')));
        if (!HYLLY) ul.appendChild(el('li', d.kirjanpitoEhja ? 'Krediittien kirjanpito on eheä (' + d.kirjanpitoRiveja + ' riviä).' : 'VAROITUS: krediittien kirjanpidon tarkisteketju ei täsmää. Kirjanpitoa on muutettu palvelimen ulkopuolelta. Selvitä syy ennen kuin jatkat.'));
        else if (!d.kirjanpitoEhja) ul.appendChild(el('li', 'VAROITUS: palvelimen tietojen tarkisteketju ei täsmää. Tietoja on muutettu palvelimen ulkopuolelta. Selvitä syy ennen kuin jatkat.'));
        ul.appendChild(el('li', d.viimeisinVarmuuskopio ? 'Viimeisin varmuuskopio: ' + d.viimeisinVarmuuskopio : 'Varmuuskopiota ei ole vielä otettu.'));
        ul.appendChild(el('li', d.esittelyKaikille ? 'Esittelytila on kaikkien sovellusten käytössä (Sivusto ja ehdot → Lataus ja myynti).' : 'Esittelytila on vain testitilien käytössä. Ota Esittelytila kaikille -valinta käyttöön ennen Google Playn tarkastusta.'));
        if (d.testitilit && d.testitilit.length) ul.appendChild(el('li', 'Testitilejä käytössä: ' + d.testitilit.join(', ') + (HYLLY ? '. Niiden mittaukset näkyvät tarkistussivulla testimittauksina.' : '. Niiden mittaukset eivät kuluta krediittejä ja näkyvät tarkistussivulla testimittauksina.') + ' Testimittauksia 30 pv: ' + d.testimittaukset30 + '.'));
        if (d.tietoturva) ul.appendChild(el('li', d.tietoturva.vakavat ? 'VAROITUS: käsittelemättömiä vakavia tietoturvatapahtumia ' + d.tietoturva.vakavat + '. Katso Tietoturva-välilehti.'
          : 'Tietoturva: ei käsittelemättömiä vakavia tapahtumia' + (d.tietoturva.kasittelemattomat ? ' (huomioita ' + d.tietoturva.kasittelemattomat + ')' : '') + (d.tietoturva.estot ? ', estettyjä osoitteita ' + d.tietoturva.estot : '') + '.'));
        ul.appendChild(el('li', 'Palvelimen versio: ' + (d.versio || 'tuntematon')));
        h.appendChild(ul);
      }).catch(virhe());
    },
    tilit: function () { haeTilit(''); },
    testit: function () { haeTestit(); },
    ostot: function () {
      api('/ostot').then(function (d) {
        taulu($('#ostotaulu'), ['Aika', 'Tili', 'Tuote', '#Krediitit', 'Tilaus', 'Tila'], d.ostot, function (o) {
          var tr = el('tr'); solu(tr, aika(o.aika)); solu(tr, o.tili, 'tunnus'); solu(tr, o.tuote + (o.testiosto ? ' (testiosto)' : '')); solu(tr, o.krediitit, 'luku'); solu(tr, o.tilaus, 'tunnus'); solu(tr, o.tila === 'peruttu' ? 'Peruttu Google Playssa' : 'Hyvitetty tilille'); return tr;
        });
      }).catch(virhe());
    },
    asetukset: function () {
      asetuksetLadattu = false;
      api('/asetukset').then(function (a) {
        asetuksetLadattu = true;
        var y = a.yhteystiedot || {};
        $('#yt-nimi').value = y.nimi || ''; $('#yt-ytunnus').value = y.yTunnus || ''; $('#yt-osoite').value = y.osoite || ''; $('#yt-sahkoposti').value = y.sahkoposti || ''; $('#yt-puhelin').value = y.puhelin || '';
        $('#as-play').value = a.playLinkki || ''; $('#as-hinnasto').value = a.hinnasto || ''; $('#as-hyvitysaika').value = a.hyvitysaikaMin; $('#as-myynti').checked = !a.maksuton; $('#as-esittely').checked = !!a.esittelyKaikille; $('#as-beta').checked = !!a.betaHaku; $('#as-betavaihe').checked = a.betaVaihe !== false; $('#as-myyntikoe').checked = !!a.myyntiTestitileille; asetaHylly(a.maksuton);
        piirraTuotteet(a.tuotteet); piirraHinnat(a.hinnat);
        $('#ve-min').value = a.vahimmaisversio || ''; $('#ve-uusin').value = a.uusinVersio || ''; $('#ve-mallit').value = (a.varmistetutMallit || []).join(', '); $('#ve-sovittimet').value = (a.varmistetutSovittimet || []).join(', ');
        asiakirjat = a.asiakirjat || {}; if (a.oletusasiakirjat) oletusasiakirjat = a.oletusasiakirjat; naytaAsiakirja();
        naytaHuolto(a.huoltotila); naytaPosti(a.posti);
      }).catch(virhe());
    },
    lataukset: function () {
      api('/lataukset').then(function (d) {
        taulu($('#lataustaulu'), ['Tiedosto', '#Koko', 'Päivitetty', ''], d.lataukset, function (l) {
          var tr = el('tr'); solu(tr, l.raportti ? l.nimi + ' (sisäinen raportti, palvelinpaketista)' : l.nimi); solu(tr, koko(l.koko), 'luku'); solu(tr, aika(l.muokattu));
          var a = el('a', 'Lataa', 'nappi pieni'); a.href = '/api/hallinta/lataukset/' + encodeURIComponent(l.nimi); a.setAttribute('download', l.nimi); solu(tr, '').appendChild(a); return tr;
        });
      }).catch(virhe());
    },
    kirjanpito: function () {
      if (!$('#kp-alku').value) {
        var nyt = new Date(), v = nyt.getFullYear();
        $('#kp-alku').value = v + '-01'; $('#kp-loppu').value = v + '-' + String(nyt.getMonth() + 1).padStart(2, '0');
      }
      kirjanpitoraportti();
      api('/kirjanpito').then(function (d) {
        $('#kirjanpitotila').textContent = d.ehja ? 'Tarkisteketju on eheä. Kirjanpitoa ei voi muokata, korjaukset tehdään uusina riveinä.' : 'VAROITUS: tarkisteketju ei täsmää.';
        taulu($('#kirjanpitotaulu'), ['Aika', 'Tili', '#Muutos', 'Syy', 'Viite', 'Selite', 'Tekijä'], d.rivit, kirjanpitorivi);
      }).catch(virhe());
    },
    tunnus: function () {
      api('/kayttajat').then(function (d) {
        var rivit = d.kayttajat.map(function (k) { return { nimi: k.nimi, posti: k.sahkoposti, tila: 'Käytössä', aika: k.viimeksiKirjautunut ? 'Kirjautunut ' + aika(k.viimeksiKirjautunut) : 'Ei vielä kirjautunut' }; })
          .concat(d.kutsut.map(function (k) { return { nimi: k.nimi, posti: k.sahkoposti, tila: 'Kutsuttu', aika: 'Kutsu voimassa ' + aika(k.vanhenee) + ' asti' }; }));
        taulu($('#kayttajataulu'), ['Nimi', 'Sähköposti', 'Tila', ''], rivit, function (r) { var tr = el('tr'); solu(tr, r.nimi); solu(tr, r.posti); solu(tr, r.tila); solu(tr, r.aika); return tr; });
      }).catch(virhe());
    }
  };
  function kirjanpitoraportti() {
    var alku = $('#kp-alku').value, loppu = $('#kp-loppu').value;
    var q = '?alku=' + encodeURIComponent(alku) + '&loppu=' + encodeURIComponent(loppu);
    $('#kp-yhteenveto').href = '/api/hallinta/kirjanpito/yhteenveto.csv' + q;
    $('#kp-tapahtumat').href = '/api/hallinta/kirjanpito/tapahtumat.csv' + q;
    api('/kirjanpito/raportti' + q).then(function (d) {
      var e = function (n) { return n.toFixed(2).replace('.', ',') + ' €'; };
      taulu($('#kp-taulu'), ['Kuukausi', '#Ostoja', '#Ostetut krediitit', '#Myynti (arvio)', '#Google perui', '#Käytetyt', '#Palautetut', '#Hyvitetyt', '#Käyttämättä kauden lopussa', '#Testiostot'],
        d.kuukaudet.concat([Object.assign({ kuukausi: 'Yhteensä', perututOstoKrediitit: '' }, d.yhteensa)]), function (x) {
          var tr = el('tr'); if (x.kuukausi === 'Yhteensä') tr.style.fontWeight = '600';
          solu(tr, x.kuukausi); solu(tr, String(x.ostoja), 'luku'); solu(tr, String(x.ostetutKrediitit), 'luku');
          solu(tr, d.hinnatAsetettu ? e(x.arvioEur) : '–', 'luku'); solu(tr, String(x.perututOstot), 'luku'); solu(tr, String(x.kaytetyt), 'luku');
          solu(tr, String(x.palautetut), 'luku'); solu(tr, String(x.hyvitykset), 'luku'); solu(tr, String(x.saldoKaudenLopussa), 'luku'); solu(tr, String(x.testiostoja), 'luku');
          return tr;
        });
      $('#kp-huom').textContent = (d.hinnatAsetettu ? '' : 'Euroarvio puuttuu: aseta tuotteiden hinnat kohdassa Sivusto ja ehdot → Lataus ja hinnat → Tuotteet. ') + (d.ehja ? '' : 'VAROITUS: kirjanpidon tarkisteketju ei täsmää.');
    }).catch(virhe());
  }
  function kirjanpitorivi(r) {
    var tr = el('tr'); solu(tr, aika(r.aika)); solu(tr, r.tili, 'tunnus'); solu(tr, (r.muutos > 0 ? '+' : '') + r.muutos, 'luku'); solu(tr, r.syy); solu(tr, r.viite && /^AK/.test(r.viite) ? tunnus(r.viite) : r.viite, 'tunnus'); solu(tr, r.selite); solu(tr, r.tekija === 'omistaja' ? 'Ylläpito' : 'Järjestelmä'); return tr;
  }

  function haeTilit(haku) {
    api('/tilit?haku=' + encodeURIComponent(haku)).then(function (d) {
      taulu($('#tilitaulu'), HYLLY ? ['Tili', 'Viimeksi käytetty', 'Muistiinpano', 'Tila ja käyttö', ''] : ['Tili', 'Viimeksi käytetty', '#Saldo', 'Muistiinpano', 'Tila ja käyttö', ''], d.tilit, function (t) {
        var tr = el('tr'); solu(tr, t.id, 'tunnus'); solu(tr, t.nahty ? paiva(t.nahty) : 'luotu ' + aika(t.luotu)); if (!HYLLY) solu(tr, t.saldo, 'luku'); solu(tr, t.muistiinpano);
        solu(tr, (t.suljettu ? 'Suljettu' : 'Käytössä') + (t.testitili ? ' · testitili' : '') + (t.versio ? ' · versio ' + t.versio : '') +
          ' · ' + (t.kayttokerrat || 0) + (t.kayttokerrat === 1 ? ' käyttökerta' : ' käyttökertaa') + (t.autot ? ', ' + t.autot + (t.autot === 1 ? ' auto' : ' autoa') : ''));
        solu(tr, '').appendChild(nappi('Avaa', function () { avaaTili(t.id); })); return tr;
      });
    }).catch(virhe());
  }
  function avaaTili(id) {
    api('/tilit/' + id).then(function (d) {
      var k = tyhjenna($('#tilitiedot')); k.classList.remove('piilossa');
      k.appendChild(el('h2', 'Tili ' + d.tili.id));
      k.appendChild(el('p', (HYLLY ? 'Luotu ' : 'Saldo ' + d.tili.saldo + ' krediittiä · luotu ') + aika(d.tili.luotu) + (d.tili.suljettu ? ' · SULJETTU' : '') + (d.tili.testitili ? ' · TESTITILI' : '')));
      var tt = el('div', null, 'kortti');
      tt.appendChild(el('h3', 'Testitili'));
      tt.appendChild(el('p', HYLLY ? 'Tarkistussivu ja raportti merkitsevät testitilin mittaukset testimittauksiksi, joten niitä ei voi käyttää todistuksena. Käytä testitiliä omaan testaukseen.' : 'Testitilin mittaukset eivät kuluta krediittejä. Tarkistussivu ja raportti merkitsevät ne testimittauksiksi, joten niitä ei voi käyttää todistuksena. Käytä omaan testaukseen ennen krediittien käyttöönottoa. Oikeisiin raportteihin lisää omalle tilille krediittejä.'));
      tt.appendChild(nappi(d.tili.testitili ? 'Poista testitila' : 'Merkitse testitiliksi', function () {
        api('/tilit/' + id + '/tila', { method: 'POST', body: { testitili: !d.tili.testitili } }).then(function () { ilmoita(d.tili.testitili ? 'Testitila poistettu.' : 'Tili on nyt testitili.', true); avaaTili(id); haeTilit(''); }).catch(virhe());
      }, d.tili.testitili ? 'vaara' : 'toissijainen'));
      k.appendChild(tt);
      var f = el('form', null, 'rivi-lomake');
      var m = el('input'); m.type = 'number'; m.placeholder = 'Muutos (esim. 5 tai -1)'; m.setAttribute('aria-label', 'Krediittimuutos'); m.required = true;
      var s = el('input'); s.placeholder = 'Syy (näkyy kirjanpidossa)'; s.setAttribute('aria-label', 'Syy'); s.required = true;
      var b = el('button', 'Kirjaa', 'nappi'); b.type = 'submit';
      f.appendChild(m); f.appendChild(s); f.appendChild(b);
      f.addEventListener('submit', function (e) { e.preventDefault(); api('/tilit/' + id + '/krediitit', { method: 'POST', body: { muutos: Number(m.value), selite: s.value } }).then(function () { ilmoita('Krediitit kirjattu.', true); avaaTili(id); haeTilit($('#tili-haku').value); }).catch(virhe()); });
      if (!HYLLY) { k.appendChild(el('h3', 'Krediittien lisäys tai vähennys')); k.appendChild(f); }
      var f2 = el('form', null, 'rivi-lomake'); var mm = el('input'); mm.value = d.tili.muistiinpano; mm.placeholder = 'Muistiinpano (esim. oma tili)'; mm.setAttribute('aria-label', 'Muistiinpano');
      var b2 = el('button', 'Tallenna muistiinpano', 'nappi toissijainen'); b2.type = 'submit'; f2.appendChild(mm); f2.appendChild(b2);
      f2.addEventListener('submit', function (e) { e.preventDefault(); api('/tilit/' + id + '/tila', { method: 'POST', body: { muistiinpano: mm.value } }).then(function () { ilmoita('Tallennettu.', true); haeTilit(''); }).catch(virhe()); });
      k.appendChild(el('h3', 'Muistiinpano')); k.appendChild(f2);
      k.appendChild(el('p')).appendChild(nappi(d.tili.suljettu ? 'Avaa tili uudelleen' : 'Sulje tili', function () {
        if (d.tili.suljettu || window.confirm('Suljetaanko tili? Sovellus ei voi sen jälkeen aloittaa mittauksia tällä tilillä.')) api('/tilit/' + id + '/tila', { method: 'POST', body: { suljettu: !d.tili.suljettu } }).then(function () { avaaTili(id); }).catch(virhe());
      }, d.tili.suljettu ? 'toissijainen' : 'vaara'));
      var pt = el('div', null, 'kortti');
      pt.appendChild(el('h3', 'Tietosuoja: tilin tiedot ja poisto'));
      pt.appendChild(el('p', 'Oikeus saada pääsy tietoihin: lataa tilin kaikki tiedot yhtenä tiedostona ja lähetä se pyytäjälle.'));
      pt.appendChild(el('p')).appendChild(nappi('Lataa tilin tiedot', function () {
        api('/tilit/' + id + '/tiedot').then(function (x) { lataaTiedosto('akveri-tili-' + id + '.json', JSON.stringify(x, null, 2)); }).catch(virhe());
      }));
      pt.appendChild(el('p', (HYLLY ? 'Poisto: tili lakkaa toimimasta ja sen tunnistetiedot poistetaan. Avoimet testiluvat perutaan. ' : 'Poisto: tili lakkaa toimimasta ja sen tunnistetiedot poistetaan. Avoimet testiluvat perutaan ja hyvityspyyntöjen tekstit poistetaan. Krediittien kirjanpito ja ostot säilytetään kirjanpitolain edellyttämän ajan (niissä on vain satunnainen tilitunnus). ') + 'Rekisteröidyt raportit säilyvät tarkistusta varten, ellei niitä valita poistettaviksi. Anonyymi mittausaineisto ei sisällä tunnisteita, joten se ei muutu. Poistoa ei voi perua.'));
      var pf = el('form', null, 'rivi-lomake'); var pv = el('input'); pv.placeholder = 'Kirjoita tilitunnus vahvistukseksi'; pv.setAttribute('aria-label', 'Vahvistus');
      var pr = el('label', null, 'valinta'); var prc = el('input'); prc.type = 'checkbox'; pr.appendChild(prc); pr.appendChild(el('span', ' Poista myös tilin raporttien tiedot tarkistuspalvelusta'));
      var pb = el('button', 'Poista tilin tiedot', 'nappi vaara'); pb.type = 'submit'; pf.appendChild(pv); pf.appendChild(pb);
      pf.addEventListener('submit', function (e) { e.preventDefault(); api('/tilit/' + id, { method: 'DELETE', body: { vahvista: pv.value.trim(), raportit: prc.checked } }).then(function (x) { ilmoita('Tilin tiedot poistettu' + (x.raportteja ? ' (raportteja ' + x.raportteja + ').' : '.'), true); $('#tilitiedot').classList.add('piilossa'); haeTilit(''); }).catch(virhe()); });
      pt.appendChild(el('p')).appendChild(pr); pt.appendChild(pf); k.appendChild(pt);
      var t1 = el('table'); var w1 = el('div', null, 'taulukko'); w1.appendChild(t1);
      if (!HYLLY) { k.appendChild(el('h3', 'Kirjanpito')); k.appendChild(w1); }
      taulu(t1, ['Aika', 'Tili', '#Muutos', 'Syy', 'Viite', 'Selite', 'Tekijä'], d.kirjanpito, kirjanpitorivi);
      k.appendChild(el('h3', 'Testit'));
      var t2 = el('table'); var w2 = el('div', null, 'taulukko'); w2.appendChild(t2); k.appendChild(w2);
      piirraTestit(t2, d.testit);
      k.scrollIntoView({ behavior: 'smooth' });
    }).catch(virhe());
  }

  function haeTestit() {
    api('/testit?haku=' + encodeURIComponent($('#testi-haku').value) + '&suodatin=' + encodeURIComponent($('#testi-suodatin').value)).then(function (d) { piirraTestit($('#testitaulu'), d.testit); }).catch(virhe());
  }
  function piirraTestit(taulukko, testit) {
    var paivita = function () { if (taulukko.id === 'testitaulu') haeTestit(); else if (testit[0]) avaaTili(testit[0].tili); };
    taulu(taulukko, HYLLY ? ['Tunnus', 'Tili', 'Aloitettu', 'Tila', 'Auto ja tulos', ''] : ['Tunnus', 'Tili', 'Aloitettu', 'Tila', 'Auto ja tulos', 'Hyvityspyyntö', ''], testit, function (t) {
      var tr = el('tr'); var a = el('a', tunnus(t.tunnus), 'tunnus'); a.href = '/v/' + t.tunnus; a.target = '_blank'; a.rel = 'noopener'; solu(tr, '').appendChild(a);
      solu(tr, t.tili, 'tunnus'); solu(tr, aika(t.varattu)); solu(tr, (TILAT[t.tila] || t.tila) + (t.hyvitetty && !HYLLY ? ' (hyvitetty)' : '') + (t.testi ? ' · testi' : ''));
      var r = t.raportti; solu(tr, r ? [r.merkki, r.malli, r.kuntoPct != null ? r.kuntoPct + ' %' : '', r.kapasiteettiKwh ? r.kapasiteettiKwh + ' kWh' : ''].filter(Boolean).join(' · ') : '');
      var hp = HYLLY ? null : t.hyvityspyynto; var hs = HYLLY ? null : solu(tr, hp ? hp.tila + ' ' + aika(hp.aika) + (hp.syy ? ': ' + hp.syy : '') : ''); if (hp && hp.tiedot) { hs.appendChild(el('br')); hs.appendChild(el('small', hp.tiedot)); }
      var tt = solu(tr, ''); var rr = el('div', null, 'toimintorivi'); tt.appendChild(rr);
      if (!HYLLY && !t.hyvitetty && !t.testi && !t.maksuton && t.tila !== 'peruttu') rr.appendChild(nappi('Hyvitä', function () {
        rivilomake(tr, [{ otsikko: 'Hyvityksen syy' }].concat(t.tila === 'valmis' ? [{ vahvistus: 'Raportti mitätöidään' }] : []), 'Hyvitä krediitti', function (arvot, mitatoi) {
          api('/testit/' + t.tunnus + '/hyvita', { method: 'POST', body: { selite: arvot[0], mitatoi: mitatoi === true } }).then(function () { ilmoita('Krediitti palautettu tilille.', true); paivita(); }).catch(virhe());
        });
      }));
      if (t.tila === 'valmis') rr.appendChild(nappi('Mitätöi', function () {
        rivilomake(tr, [{ otsikko: 'Mitätöinnin syy (näkyy tarkistussivulla)' }], 'Mitätöi raportti', function (arvot) {
          api('/testit/' + t.tunnus + '/mitatoi', { method: 'POST', body: { syy: arvot[0] } }).then(function () { ilmoita('Raportti mitätöity.', true); paivita(); }).catch(virhe());
        });
      }, 'vaara'));
      if (t.raportti && t.raportti.suorittaja) rr.appendChild(nappi('Poista suorittajan nimi', function () {
        if (!window.confirm('Poistetaanko suorittajan nimi (' + t.raportti.suorittaja + ') tarkistussivulta? Raportti pysyy muuten tarkistettavana.')) return;
        api('/testit/' + t.tunnus + '/poista-suorittaja', { method: 'POST' }).then(function () { ilmoita('Suorittajan nimi poistettu.', true); paivita(); }).catch(virhe());
      }));
      if (t.raportti) rr.appendChild(nappi('Poista tiedot', function () {
        rivilomake(tr, [{ otsikko: 'Poiston syy (esim. rekisteröidyn pyyntö)' }], 'Poista raportin tiedot', function (arvot) {
          if (!window.confirm('Poistetaanko raportin tiedot pysyvästi? Tarkistussivu näyttää sen jälkeen, että tiedot on poistettu.')) return;
          api('/testit/' + t.tunnus + '/poista-tiedot', { method: 'POST', body: { syy: arvot[0] } }).then(function () { ilmoita('Raportin tiedot poistettu.', true); paivita(); }).catch(virhe());
        });
      }, 'vaara'));
      if (hp && hp.tila === 'avoin') rr.appendChild(nappi('Hylkää pyyntö', function () {
        rivilomake(tr, [{ otsikko: 'Perustelu' }], 'Hylkää', function (arvot) { api('/testit/' + t.tunnus + '/hylkaa-pyynto', { method: 'POST', body: { selite: arvot[0] } }).then(function () { ilmoita('Hyvityspyyntö hylätty.', true); paivita(); }).catch(virhe()); });
      }));
      return tr;
    });
  }

  var tuotteet = [];
  function piirraTuotteet(lista) {
    tuotteet = (lista || []).map(function (t) { return { tuote: t.tuote, krediitit: t.krediitit, hinta: t.hinta }; });
    taulu($('#tuotetaulu'), ['Tuotetunnus (Play Console)', '#Krediittejä', '#Hinta € (kirjanpidon arvio)', ''], tuotteet, function (t) {
      var tr = el('tr');
      var i1 = el('input'); i1.value = t.tuote; i1.setAttribute('aria-label', 'Tuotetunnus'); i1.addEventListener('input', function () { t.tuote = i1.value.trim(); }); solu(tr, '').appendChild(i1);
      var i2 = el('input'); i2.type = 'number'; i2.min = 1; i2.value = t.krediitit; i2.setAttribute('aria-label', 'Krediittejä'); i2.addEventListener('input', function () { t.krediitit = Number(i2.value); }); solu(tr, '', 'luku').appendChild(i2);
      var i3 = el('input'); i3.inputMode = 'decimal'; i3.placeholder = '19,90'; i3.value = t.hinta !== undefined && t.hinta !== null ? String(t.hinta).replace('.', ',') : ''; i3.setAttribute('aria-label', 'Hinta euroina'); i3.addEventListener('input', function () { t.hinta = i3.value.trim(); }); solu(tr, '', 'luku').appendChild(i3);
      solu(tr, '').appendChild(nappi('Poista', function () { tuotteet.splice(tuotteet.indexOf(t), 1); piirraTuotteet(tuotteet); }));
      return tr;
    });
  }
  var asiakirjat = {}, oletusasiakirjat = {};
  // Editorissa näkyy aina voimassa oleva teksti: muokattu teksti tai, jos sitä ei ole, ohjelman oletusteksti.
  function oletusAsiakirja() { var o = (oletusasiakirjat[$('#ak-tyyppi').value] || {})[$('#ak-kieli').value]; return o ? (HYLLY ? o.hylly : o.myynti) : ''; }
  function naytaAsiakirja() {
    var a = (asiakirjat[$('#ak-tyyppi').value] || {})[$('#ak-kieli').value];
    $('#ak-teksti').value = a && a.teksti || oletusAsiakirja();
    $('#ak-tila').textContent = a && a.teksti ? 'Sivulla näkyy tämä muokattu teksti.' : 'Sivulla näkyy ohjelman oletusteksti. Muokkaa ja tallenna, jos haluat muuttaa sitä.';
  }

  var kutsuTunnus = '';
  function alusta() {
    document.querySelectorAll('#valilehdet button').forEach(function (b) { b.addEventListener('click', function () { valitse(b.getAttribute('data-v')); }); });
    alustaAsiakkaat(); alustaTestaajat();
    // Tietosuoja: yhteydenotot sähköpostiosoitteella ja anonyymi mittausaineisto
    var tsOsoite = '';
    $('#tietosuoja-viestit').addEventListener('submit', function (e) {
      e.preventDefault(); tsOsoite = $('#ts-posti').value.trim();
      api('/tietosuoja/viestit?sahkoposti=' + encodeURIComponent(tsOsoite)).then(function (d) {
        var n = d.viestit.length + d.ongelmailmoitukset.length + d.testaajat.length;
        $('#ts-tulos').textContent = n ? 'Osoitteella ' + tsOsoite + ' löytyi: yhteydenottoja ' + d.viestit.length + ', ongelmailmoituksia ' + d.ongelmailmoitukset.length + ', beta-testaajan tietoja ' + d.testaajat.length + '.' : 'Tällä osoitteella ei ole tietoja.';
        $('#ts-toiminnot').classList.toggle('piilossa', !n);
      }).catch(virhe());
    });
    $('#ts-lataa').addEventListener('click', function () {
      api('/tietosuoja/viestit?sahkoposti=' + encodeURIComponent(tsOsoite)).then(function (d) { lataaTiedosto('akveri-tiedot.json', JSON.stringify(d, null, 2)); }).catch(virhe());
    });
    $('#ts-poista').addEventListener('click', function () {
      if (!window.confirm('Poistetaanko kaikki osoitteen ' + tsOsoite + ' tiedot pysyvästi (yhteydenotot, ongelmailmoitukset ja beta-testaajan tiedot)?')) return;
      api('/tietosuoja/viestit?sahkoposti=' + encodeURIComponent(tsOsoite), { method: 'DELETE' }).then(function (d) {
        ilmoita('Tietoja poistettu: ' + d.poistettu + '.' + (d.googleTilit.length ? ' Poista myös Play Consolen testaajaluettelosta: ' + d.googleTilit.join(', ') + '.' : ''), !d.googleTilit.length); $('#ts-tulos').textContent = ''; $('#ts-toiminnot').classList.add('piilossa');
      }).catch(virhe());
    });
    $('#kokemus-lataa').addEventListener('click', function () {
      api('/kokemukset').then(function (d) {
        lataaTiedosto('akveri-kokemukset-' + new Date().toISOString().slice(0, 10) + '.json', JSON.stringify(d.rivit, null, 1), 'application/json');
      }).catch(virhe());
    });
    $('#kayra-lataa').addEventListener('click', function () {
      api('/kayrat').then(function (d) {
        lataaTiedosto('akveri-mittauskayrat-' + new Date().toISOString().slice(0, 10) + '.json', JSON.stringify(d.rivit), 'application/json');
      }).catch(virhe());
    });
    $('#tilasto-lataa').addEventListener('click', function () {
      api('/tilasto').then(function (d) {
        var sarakkeet = []; d.rivit.forEach(function (r) { Object.keys(r).forEach(function (k) { if (sarakkeet.indexOf(k) < 0) sarakkeet.push(k); }); });
        var q = function (v) { v = v === null || v === undefined ? '' : String(v); return /[";\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
        var csv = [sarakkeet.join(';')].concat(d.rivit.map(function (r) { return sarakkeet.map(function (k) { return q(r[k]); }).join(';'); })).join('\n');
        lataaTiedosto('akveri-mittausaineisto.csv', '\ufeff' + csv, 'text/csv');
      }).catch(virhe());
    });
    $('#ulos').addEventListener('click', function () { api('/ulos', { method: 'POST' }).then(function () { naytaNakyma('kirjautuminen'); }); });
    $('#kirjautumislomake').addEventListener('submit', function (e) {
      e.preventDefault();
      api('/kirjaudu', { method: 'POST', body: { sahkoposti: $('#k-posti').value.trim(), salasana: $('#k-salasana').value, koodi: $('#k-koodi').value.trim() } })
        .then(function () { $('#k-salasana').value = ''; $('#k-koodi').value = ''; naytaNakyma('hallinta'); }).catch(virhe($('#kirjautumisilmoitus')));
    });
    $('#alustuslomake').addEventListener('submit', function (e) {
      e.preventDefault();
      if ($('#a-salasana').value !== $('#a-salasana2').value) return ilmoita('Salasanat eivät täsmää.', false, $('#alustusilmoitus'));
      var runko = kutsuTunnus ? { kutsu: kutsuTunnus, salasana: $('#a-salasana').value } : { alkutunnus: $('#a-alkutunnus').value.trim(), nimi: $('#a-nimi').value, sahkoposti: $('#a-posti').value, salasana: $('#a-salasana').value };
      api('/alusta', { method: 'POST', body: runko }).then(function (d) {
        $('#alustuslomake').classList.add('piilossa'); $('#alustusvahvistus').classList.remove('piilossa');
        $('#a-avain').textContent = d.salaisuus;
        $('#a-qr').innerHTML = window.QR.qrMatrixToSvg(d.otpauth, { level: 'M', moduleSize: 4, label: 'QR-koodi todennussovellukseen' });
        $('#alustusilmoitus').className = 'ilmoitus';
      }).catch(virhe($('#alustusilmoitus')));
    });
    $('#alustusvahvistus').addEventListener('submit', function (e) {
      e.preventDefault();
      api('/alusta/vahvista', { method: 'POST', body: kutsuTunnus ? { kutsu: kutsuTunnus, koodi: $('#a-koodi').value.trim() } : { alkutunnus: $('#a-alkutunnus').value.trim(), koodi: $('#a-koodi').value.trim() } })
        .then(function () { ilmoita('Tunnus on luotu. Kirjaudu sisään.', true, $('#kirjautumisilmoitus')); naytaNakyma('kirjautuminen'); }).catch(virhe($('#alustusilmoitus')));
    });
    $('#tilihaku').addEventListener('submit', function (e) { e.preventDefault(); haeTilit($('#tili-haku').value); });
    $('#tt-suodatin').addEventListener('change', function () { LATAA.tietoturva(); });
    $('#tt-kaikki').addEventListener('click', function () { api('/tietoturva/kasitelty', { method: 'POST' }).then(function (d) { ilmoita('Käsitellyiksi merkittiin ' + d.merkitty + ' tapahtumaa.', true); LATAA.tietoturva(); }).catch(virhe()); });
    ['tt-ilmoitukset', 'tt-autoesto'].forEach(function (id) {
      $('#' + id).addEventListener('change', function () {
        api('/tietoturva/asetukset', { method: 'PUT', body: { ilmoitukset: $('#tt-ilmoitukset').checked, autoesto: $('#tt-autoesto').checked } }).then(function () { ilmoita('Tietoturva-asetukset tallennettu.', true); }).catch(virhe());
      });
    });
    $('#kp-lomake').addEventListener('submit', function (e) { e.preventDefault(); kirjanpitoraportti(); });
    ['kp-alku', 'kp-loppu'].forEach(function (id) { $('#' + id).addEventListener('change', function () { if ($('#kp-alku').value && $('#kp-loppu').value) kirjanpitoraportti(); }); });
    $('#estolomake').addEventListener('submit', function (e) {
      e.preventDefault();
      api('/tietoturva/esto', { method: 'POST', body: { ip: $('#tt-ip').value.trim(), kesto: $('#tt-kesto').value, syy: $('#tt-syy').value } })
        .then(function () { ilmoita('Osoite ' + $('#tt-ip').value.trim() + ' estettiin.', true); $('#tt-ip').value = ''; $('#tt-syy').value = ''; LATAA.tietoturva(); }).catch(virhe());
    });
    $('#testihaku').addEventListener('submit', function (e) { e.preventDefault(); haeTestit(); });
    $('#perutut').addEventListener('click', function () { api('/perutut-ostot', { method: 'POST' }).then(function (d) { ilmoita(d.vahennetty ? 'Perutuista ostoista vähennettiin krediittejä: ' + d.vahennetty + ' ostoa.' : 'Uusia perumisia ei ole.', true); LATAA.ostot(); }).catch(virhe()); });
    $('#ytlomake').addEventListener('submit', function (e) {
      e.preventDefault();
      tallennaAsetukset({ yhteystiedot: { nimi: $('#yt-nimi').value, yTunnus: $('#yt-ytunnus').value, osoite: $('#yt-osoite').value, sahkoposti: $('#yt-sahkoposti').value, puhelin: $('#yt-puhelin').value } })
        .then(function () { ilmoita('Yhteystiedot tallennettu.', true); }).catch(virhe());
    });
    $('#lisaa-tuote').addEventListener('click', function () { tuotteet.push({ tuote: '', krediitit: 1 }); piirraTuotteet(tuotteet); });
    $('#myyntilomake').addEventListener('submit', function (e) {
      e.preventDefault();
      tallennaAsetukset({ playLinkki: $('#as-play').value.trim(), hinnasto: $('#as-hinnasto').value, hyvitysaikaMin: Number($('#as-hyvitysaika').value), maksuton: !$('#as-myynti').checked, esittelyKaikille: $('#as-esittely').checked, betaHaku: $('#as-beta').checked, betaVaihe: $('#as-betavaihe').checked, myyntiTestitileille: $('#as-myyntikoe').checked, tuotteet: tuotteet, hinnat: luetutHinnat() })
        .then(function (a) { piirraTuotteet(a.tuotteet); piirraHinnat(a.hinnat); asetaHylly(a.maksuton); $('#as-myynti').checked = !a.maksuton; ilmoita('Tallennettu.', true); }).catch(virhe());
    });
    $('#versiolomake').addEventListener('submit', function (e) {
      e.preventDefault();
      tallennaAsetukset({ vahimmaisversio: $('#ve-min').value.trim(), uusinVersio: $('#ve-uusin').value.trim(), varmistetutMallit: $('#ve-mallit').value, varmistetutSovittimet: $('#ve-sovittimet').value })
        .then(function () { ilmoita('Versiot tallennettu.', true); }).catch(virhe());
    });
    window.__postiTunnista = postipalvelu($('#po-palvelu'), $('#po-host'), $('#po-port'), $('#po-secure'), $('#po-palvelu-ohje'), true);
    $('#postilomake').addEventListener('submit', function (e) {
      e.preventDefault();
      tallennaAsetukset({ posti: { host: $('#po-host').value.trim(), port: Number($('#po-port').value), secure: $('#po-secure').checked, user: $('#po-user').value.trim(), pass: $('#po-pass').value, lahettaja: $('#po-lahettaja').value.trim(), lahettajaOmat: $('#po-omat').value.trim(), vastausosoite: $('#po-vastaus').value.trim(), vastaanottaja: $('#po-vastaanottaja').value.trim() } })
        .then(function (a) { naytaPosti(a.posti); ilmoita('Sähköpostiasetukset tallennettu.', true); }).catch(virhe());
    });
    $('#po-testi').addEventListener('click', function () { api('/posti/testi', { method: 'POST' }).then(function () { ilmoita('Testiviesti lähetetty ilmoitusten osoitteeseen.', true); }).catch(virhe()); });
    $('#huoltolomake').addEventListener('submit', function (e) {
      e.preventDefault();
      api('/asetukset', { method: 'PUT', body: { huoltotila: { tila: $('#ht-tila').value, viesti: $('#ht-viesti').value } } })
        .then(function (a) { naytaHuolto(a.huoltotila); ilmoita(a.huoltotila.tila === 'pois' ? 'Huoltotila on pois päältä.' : 'Huoltotila on päällä.', true); }).catch(virhe());
    });
    $('#ak-tyyppi').addEventListener('change', naytaAsiakirja);
    $('#ak-kieli').addEventListener('change', naytaAsiakirja);
    $('#ak-oletus').addEventListener('click', function () {
      if (!confirm('Palautetaanko ohjelman oletusteksti? Muokattu teksti poistetaan.')) return;
      api('/asetukset', { method: 'PUT', body: { asiakirja: { tyyppi: $('#ak-tyyppi').value, kieli: $('#ak-kieli').value, teksti: '' } } })
        .then(function (a) { asiakirjat = a.asiakirjat; naytaAsiakirja(); ilmoita('Sivulla näkyy ohjelman oletusteksti.', true); }).catch(virhe());
    });
    $('#asiakirjalomake').addEventListener('submit', function (e) {
      e.preventDefault();
      // Muuttamaton oletusteksti ei tallennu muokatuksi: ohjelman päivitykset oletustekstiin tulevat silloin voimaan.
      var teksti = $('#ak-teksti').value;
      var oletus = teksti.replace(/\r\n?/g, '\n').trim() === oletusAsiakirja().trim();
      tallennaAsetukset({ asiakirja: { tyyppi: $('#ak-tyyppi').value, kieli: $('#ak-kieli').value, teksti: oletus ? '' : teksti } })
        .then(function (a) { asiakirjat = a.asiakirjat; naytaAsiakirja(); ilmoita(!oletus && teksti.trim() ? 'Asiakirja tallennettu ja julkaistu.' : 'Sivulla näkyy ohjelman oletusteksti.', true); }).catch(virhe());
    });
    $('#salasanalomake').addEventListener('submit', function (e) {
      e.preventDefault();
      api('/salasana', { method: 'POST', body: { nykyinen: $('#s-nykyinen').value, uusi: $('#s-uusi').value } }).then(function (d) { ilmoita(d.viesti, true, $('#kirjautumisilmoitus')); naytaNakyma('kirjautuminen'); }).catch(virhe());
    });
    $('#varmuuskopio').addEventListener('click', function () { api('/varmuuskopio', { method: 'POST' }).then(function (d) { ilmoita(d.nimi ? 'Varmuuskopio otettu: ' + d.nimi : 'Varmuuskopio on jo otettu tällä sekunnilla.', true); }).catch(virhe()); });

    var kutsu = (/[#&]kutsu=([A-Za-z0-9_-]{43})/.exec(location.hash) || [])[1] || '';
    if (kutsu) {
      history.replaceState(null, '', '/hallinta'); // kutsutunnus ei jää osoiteriville eikä selaimen historiaan
      naytaNakyma('alustus');
      $('#a-ensimmainen').classList.add('piilossa');
      $('#a-otsikko').textContent = 'Hallinnan kutsu';
      api('/kutsu', { method: 'POST', body: { kutsu: kutsu } }).then(function (k) {
        $('#a-ohje').textContent = 'Tervetuloa, ' + k.nimi + '. Luo salasana tunnukselle ' + k.sahkoposti + ' ja ota käyttöön kaksivaiheinen tunnistus todennussovelluksella.';
      }).catch(function (e) { $('#a-ohje').textContent = e.message; $('#alustuslomake').classList.add('piilossa'); });
      kutsuTunnus = kutsu;
      return;
    }
    api('/tila').then(function (t) {
      if (t.kirjautunut) naytaNakyma('hallinta');
      else if (t.alustettu) naytaNakyma('kirjautuminen');
      else {
        naytaNakyma('alustus');
        if (!t.alkutunnusAsetettu) ilmoita('Palvelimelle ei ole asetettu alkutunnusta. Aja AKVERIn julkaisu Hallintatyökalussa.', false, $('#alustusilmoitus'));
      }
    }).catch(function (e) { document.body.textContent = e.message; });
  }
  // Istunto päättyy palvelimella, kun hallintaa ei ole käytetty 30 minuuttiin. Sivu kirjautuu silloin itse ulos.
  // Kun käyttäjä kirjoittaa tai selaa (esim. muokkaa pitkää tekstiä), istuntoa pidetään yllä viiden minuutin välein.
  var TOIMETON_MS = 30 * 60000, toiminta = Date.now(), pidetty = Date.now();
  ['keydown', 'pointerdown', 'input', 'scroll', 'wheel'].forEach(function (t) {
    document.addEventListener(t, function () { toiminta = Date.now(); }, { passive: true, capture: true });
  });
  setInterval(function () {
    if ($('#nakyma-hallinta').classList.contains('piilossa')) return;
    var nyt = Date.now();
    if (nyt - toiminta > TOIMETON_MS) {
      api('/ulos', { method: 'POST' }).catch(function () {}).then(function () {
        naytaNakyma('kirjautuminen');
        ilmoita('Sinut kirjattiin ulos, koska hallintaa ei käytetty 30 minuuttiin.', false, $('#kirjautumisilmoitus'));
      });
    } else if (nyt - toiminta < 5 * 60000 && nyt - pidetty > 5 * 60000) {
      pidetty = nyt;
      api('/tila').catch(function () {});
    }
  }, 60000);
  document.addEventListener('DOMContentLoaded', alusta);
})();
