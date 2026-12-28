'use strict';
// Hallintatyökalun AKVERI-osa: palvelinkoneen automaattiset tietoturvapäivitykset. Skripti ajetaan bashilla tilapäiskansiossa,
// ja apt-get, dpkg-query ja systemctl korvataan valeohjelmilla.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

test('automaattiset tietoturvapäivitykset: asennus ja käyttöönotto, valmista ei muuteta, virhe ei keskeytä julkaisua', async () => {
  const t = fs.mkdtempSync(path.join(os.tmpdir(), 'akveri-paivitys-'));
  try {
    fs.mkdirSync(path.join(t, 'akveri')); fs.mkdirSync(path.join(t, 'bin'));
    fs.copyFileSync(path.join(__dirname, '..', '..', 'hallintatyokalu', 'akveri', 'vienti.js'), path.join(t, 'akveri', 'vienti.js'));
    fs.writeFileSync(path.join(t, 'ssh-ajaja.js'), "module.exports = { lainaa: s => \"'\" + s + \"'\", tarkistaSshProfiili: x => x };");
    fs.writeFileSync(path.join(t, 'palvelinvienti.js'), 'module.exports = {};'); fs.writeFileSync(path.join(t, 'arkisto.js'), 'module.exports = {};');
    const ohjelma = (n, s) => fs.writeFileSync(path.join(t, 'bin', n), '#!/bin/bash\n' + s + '\n', { mode: 0o755 });
    ohjelma('apt-get', 'echo "$*" >> "$T/apt.txt"; [ "${APTVIRHE:-0}" = 1 ] && exit 1; [ "$1" = install ] && touch "$T/asennettu"; exit 0');
    ohjelma('dpkg-query', '[ -f "$T/asennettu" ] && echo "install ok installed" || exit 1');
    ohjelma('systemctl', 'exit 0');
    const v = require(path.join(t, 'akveri', 'vienti.js'));
    fs.writeFileSync(path.join(t, 's.sh'), v.paivitysSkripti().join('\n') + '\n');
    const aja = (env = {}) => execFileSync('bash', [path.join(t, 's.sh')], { env: { ...process.env, T: t, PATH: path.join(t, 'bin') + ':' + process.env.PATH, VUORO_ETC: path.join(t, 'etc'), ...env }, stdio: ['ignore', 'pipe', 'pipe'] }).toString();
    const F = path.join(t, 'etc', 'apt', 'apt.conf.d', '20auto-upgrades');
    assert.match(aja({ APTVIRHE: '1' }), /AUTOPAIVITYS=virhe/); assert.ok(!fs.existsSync(F));
    assert.match(aja(), /AUTOPAIVITYS=otettu_kayttoon/);
    assert.equal(fs.readFileSync(F, 'utf8'), 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n');
    fs.rmSync(path.join(t, 'apt.txt'));
    assert.match(aja(), /AUTOPAIVITYS=valmis/); assert.ok(!fs.existsSync(path.join(t, 'apt.txt')), 'valmista ei asenneta uudelleen');
    fs.writeFileSync(F, 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "0";\n');
    assert.match(aja(), /AUTOPAIVITYS=otettu_kayttoon/); assert.match(fs.readFileSync(F, 'utf8'), /Unattended-Upgrade "1"/);
    assert.deepEqual(fs.readdirSync(path.dirname(F)), ['20auto-upgrades']);
  } finally { fs.rmSync(t, { recursive: true, force: true }); }
});
