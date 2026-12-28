'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { arvioi, luoSeuranta, vertaa } = require('../lib/paivitykset');

const LUETTELO = [
  { version: 'v24.1.0', lts: false, security: false },
  { version: 'v22.12.1', lts: 'Jod', security: true },
  { version: 'v22.12.0', lts: 'Jod', security: false },
  { version: 'v22.11.0', lts: 'Jod', security: false },
  { version: 'v20.18.1', lts: 'Iron', security: true },
  { version: 'v18.20.5', lts: 'Hydrogen', security: false },
];

test('Node.js-päivitysten arviointi', () => {
  assert.ok(vertaa('v22.12.1', 'v22.12.0') > 0);
  assert.strictEqual(vertaa('22.1.0', 'v22.1.0'), 0);
  const a = arvioi(LUETTELO, 'v22.11.0');
  assert.deepStrictEqual(a, { nykyinen: 'v22.11.0', uusin: 'v22.12.1', turva: true, tukiPaattynyt: false });
  assert.strictEqual(arvioi(LUETTELO, 'v22.12.1'), null, 'uusin versio: ei ilmoitusta');
  const b = arvioi([...LUETTELO, { version: 'v22.12.2', lts: 'Jod', security: false }], 'v22.12.1');
  assert.strictEqual(b, null, 'uudempi versio ilman tietoturvakorjausta: ei ilmoitusta');
  const c = arvioi(LUETTELO, 'v18.20.5');
  assert.strictEqual(c.tukiPaattynyt, true, 'kaksi uudempaa LTS-pääversiota: tuki päättynyt');
  assert.strictEqual(arvioi(LUETTELO, 'v23.0.0').tukiPaattynyt, true, 'pariton pääversio');
  assert.strictEqual(arvioi('roskaa', 'v22.1.0'), null);
});

test('Node.js-seuranta kirjaa tapahtuman enintään kerran viikossa', async () => {
  let aika = Date.parse('2026-12-28T10:00:00Z');
  const kirjatut = [];
  const s = luoSeuranta({ valvonta: { kirjaa: (t, x) => kirjatut.push([t, x]) }, nyt: () => aika, haku: async () => LUETTELO, nykyinen: 'v22.11.0' });
  await s.tarkista();
  await s.tarkista();
  assert.strictEqual(kirjatut.length, 1);
  assert.strictEqual(kirjatut[0][0], 'node_paivitys');
  assert.match(kirjatut[0][1].lisatieto, /v22\.12\.1/);
  aika += 8 * 86400000;
  await s.tarkista();
  assert.strictEqual(kirjatut.length, 2);
  assert.strictEqual(s.tila().tulos.uusin, 'v22.12.1');
  const ok = luoSeuranta({ valvonta: { kirjaa: () => assert.fail('ei saa kirjata') }, haku: async () => LUETTELO, nykyinen: 'v22.12.1' });
  assert.strictEqual(await ok.tarkista(), null);
  const virhe = luoSeuranta({ valvonta: { kirjaa: () => {} }, haku: async () => { throw new Error('verkko'); } });
  await assert.rejects(virhe.tarkista(), /verkko/);
});
