'use strict';
// Hallintatyökalun AKVERI-osa: akveri.fi:n Caddy-tiedostoon lisätään RSA-avain ja ISRG Root X1 -ketju (laajin yhteensopivuus).
// Skripti ajetaan bashilla tilapäiskansiossa, ja Caddyn tarkistus korvataan valeohjelmalla.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

function valmistele() {
  const t = fs.mkdtempSync(path.join(os.tmpdir(), 'akveri-varmenne-'));
  fs.mkdirSync(path.join(t, 'akveri')); fs.mkdirSync(path.join(t, 'bin'));
  fs.copyFileSync(path.join(__dirname, '..', '..', 'hallintatyokalu', 'akveri', 'vienti.js'), path.join(t, 'akveri', 'vienti.js'));
  fs.writeFileSync(path.join(t, 'ssh-ajaja.js'), "module.exports = { lainaa: s => \"'\" + String(s).replace(/'/g, \"'\\\\''\") + \"'\", tarkistaSshProfiili: x => x };");
  fs.writeFileSync(path.join(t, 'palvelinvienti.js'), 'module.exports = {};');
  fs.writeFileSync(path.join(t, 'arkisto.js'), 'module.exports = {};');
  fs.writeFileSync(path.join(t, 'bin', 'caddy'), '#!/bin/bash\n[ "${HYLKAA:-0}" = 1 ] && exit 1\nexit 0\n', { mode: 0o755 });
  const v = require(path.join(t, 'akveri', 'vienti.js'));
  fs.writeFileSync(path.join(t, 's.sh'), 'set -eu\n' + v.varmenneSkripti('akveri.fi').join('\n') + '\n');
  return { t, v };
}
function tiedostot(t, paa) {
  const d = path.join(t, 'etc', 'caddy', 'vuoro.d');
  fs.rmSync(path.join(t, 'etc'), { recursive: true, force: true });
  fs.mkdirSync(d, { recursive: true });
  fs.writeFileSync(path.join(t, 'etc', 'caddy', 'Caddyfile'), '');
  if (paa !== null) fs.writeFileSync(path.join(d, 'akveri.caddy'), paa);
  fs.writeFileSync(path.join(d, 'akveri-www.caddy'), 'www.akveri.fi {\n\tredir https://akveri.fi{uri} permanent\n}\n');
  fs.writeFileSync(path.join(d, 'vuoro-testi.caddy'), 'testi.vuoropiste.fi {\n\treverse_proxy 127.0.0.1:4001\n}\n');
  return d;
}
const aja = (t, env = {}) => execFileSync('bash', [path.join(t, 's.sh')], { env: { ...process.env, PATH: path.join(t, 'bin') + ':' + process.env.PATH, ETC: path.join(t, 'etc'), ...env }, stdio: ['ignore', 'pipe', 'pipe'] }).toString();

test('akveri.fi:n varmenne: RSA-avain ja ISRG Root X1 -ketju lisätään kerran, muut osoitteet ennallaan, virheessä palautus', () => {
  const { t, v } = valmistele();
  const PAA = 'akveri.fi {\n\treverse_proxy 127.0.0.1:3090\n}\n';
  let d = tiedostot(t, PAA);
  assert.match(aja(t), /VARMENNE=lisatty/);
  const uusi = fs.readFileSync(path.join(d, 'akveri.caddy'), 'utf8');
  assert.ok(uusi.startsWith('akveri.fi {\n\t' + v.VARMENNE_MERKKI + '\n\ttls {\n\t\tkey_type rsa2048\n\t\tissuer acme {\n\t\t\tpreferred_chains {\n\t\t\t\troot_common_name "ISRG Root X1"\n'), uusi);
  assert.ok(uusi.endsWith('\treverse_proxy 127.0.0.1:3090\n}\n'));
  assert.equal((uusi.match(/\{/g) || []).length, (uusi.match(/\}/g) || []).length, 'aaltosulkeet tasapainossa');
  assert.equal(fs.readFileSync(path.join(d, 'vuoro-testi.caddy'), 'utf8'), 'testi.vuoropiste.fi {\n\treverse_proxy 127.0.0.1:4001\n}\n', 'Vuoropisteen osoite ennallaan');
  assert.ok(!fs.readFileSync(path.join(d, 'akveri-www.caddy'), 'utf8').includes('tls'));
  // Toinen ajo ei lisää uudelleen
  assert.match(aja(t), /VARMENNE=valmis/);
  assert.equal((fs.readFileSync(path.join(d, 'akveri.caddy'), 'utf8').match(/key_type/g) || []).length, 1);
  assert.deepEqual(fs.readdirSync(d).sort(), ['akveri-www.caddy', 'akveri.caddy', 'vuoro-testi.caddy'], 'ei jääneitä tilapäistiedostoja');
  // Caddy hylkää: aiempi tiedosto palautetaan
  d = tiedostot(t, PAA);
  assert.match(aja(t, { HYLKAA: '1' }), /VARMENNE=palautettu/);
  assert.equal(fs.readFileSync(path.join(d, 'akveri.caddy'), 'utf8'), PAA);
  assert.deepEqual(fs.readdirSync(d).sort(), ['akveri-www.caddy', 'akveri.caddy', 'vuoro-testi.caddy']);
  // Oma tls-asetus säilyy koskemattomana
  const OMA = 'akveri.fi {\n\ttls internal\n\treverse_proxy x\n}\n';
  d = tiedostot(t, OMA);
  assert.match(aja(t), /VARMENNE=oma/);
  assert.equal(fs.readFileSync(path.join(d, 'akveri.caddy'), 'utf8'), OMA);
  // Osoitetta ei löydy (esim. ensimmäinen julkaisu ei ole vielä luonut tiedostoa): ei muutoksia eikä virhettä
  tiedostot(t, null);
  assert.match(aja(t), /VARMENNE=ei/);
  // Usean osoitteen rivi
  d = tiedostot(t, 'akveri.fi, www.akveri.fi {\n\treverse_proxy x\n}\n');
  assert.match(aja(t), /VARMENNE=lisatty/);
  assert.ok(fs.readFileSync(path.join(d, 'akveri.caddy'), 'utf8').includes('key_type rsa2048'));
  // Asetusskripti sisältää varmenteen vaiheen ennen www-ohjausta
  const s = v.asetusSkripti({ ajoKayttaja: 'akveri', palvelu: 'akveri', dbKansio: '/var/lib/akveri', domain: 'akveri.fi' }, '/tmp/a', '');
  assert.ok(s.indexOf('VARMENNE=ei') > 0 && s.indexOf('VARMENNE=ei') < s.indexOf('-www.caddy'));
  fs.rmSync(t, { recursive: true, force: true });
});
