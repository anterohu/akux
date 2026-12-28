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

// Ote virallisesta aikataulusta (github.com/nodejs/Release, schedule.json)
const AIKATAULU = { v18: { end: '2025-04-30' }, v22: { lts: '2024-10-29', end: '2027-04-30' }, v23: { end: '2025-06-01' }, v24: { lts: '2025-10-28', end: '2028-04-30' }, v26: { lts: '2026-10-28', end: '2029-04-30' } };
const T = Date.parse('2026-12-28T10:00:00Z');

test('Node.js-päivitysten arviointi: tuki virallisesta aikataulusta, ei LTS-versioiden määrästä', () => {
  assert.ok(vertaa('v22.12.1', 'v22.12.0') > 0);
  assert.strictEqual(vertaa('22.1.0', 'v22.1.0'), 0);
  assert.deepStrictEqual(arvioi(LUETTELO, 'v22.11.0', AIKATAULU, T), { nykyinen: 'v22.11.0', uusin: 'v22.12.1', turva: true, tuki: null });
  assert.strictEqual(arvioi(LUETTELO, 'v22.12.1', AIKATAULU, T), null, 'uusin versio: ei ilmoitusta');
  assert.strictEqual(arvioi([...LUETTELO, { version: 'v22.12.2', lts: 'Jod', security: false }], 'v22.12.1', AIKATAULU, T), null, 'uudempi versio ilman tietoturvakorjausta: ei ilmoitusta');
  // Väärä hälytys 28.12.2026: Node 24 ja 26 ovat LTS-versioita, mutta Node 22 on tuettu 30.4.2027 asti
  const uudet = [{ version: 'v26.4.0', lts: 'Lithium', security: false }, { version: 'v24.12.0', lts: 'Krypton', security: false }, { version: 'v22.24.0', lts: 'Jod', security: false }];
  assert.strictEqual(arvioi(uudet, 'v22.24.0', AIKATAULU, T), null);
  assert.deepStrictEqual(arvioi(uudet, 'v22.24.0', AIKATAULU, Date.parse('2027-02-15T00:00:00Z')).tuki, { paattyy: '2027-04-30', tila: 'paattymassa' });
  assert.strictEqual(arvioi(uudet, 'v22.24.0', AIKATAULU, Date.parse('2027-04-30T20:00:00Z')).tuki.tila, 'paattymassa', 'viimeinen päivä on vielä tuettu');
  assert.strictEqual(arvioi(uudet, 'v22.24.0', AIKATAULU, Date.parse('2027-05-01T00:00:00Z')).tuki.tila, 'paattynyt');
  assert.strictEqual(arvioi(LUETTELO, 'v18.20.5', AIKATAULU, T).tuki.tila, 'paattynyt');
  assert.strictEqual(arvioi(LUETTELO, 'v23.0.0', AIKATAULU, T).tuki.tila, 'paattynyt');
  assert.strictEqual(arvioi(LUETTELO, 'v18.20.5', null, T), null, 'ilman aikataulua ei hälytetä');
  assert.strictEqual(arvioi('roskaa', 'v22.1.0', AIKATAULU, T), null);
});

test('Node.js-seuranta: tietoturvakorjaus viikon välein, päättyvä tuki kuukauden välein, puuttuva aikataulu ei haittaa', async () => {
  let aika = T; const kirjatut = [];
  const luo = (lisa) => luoSeuranta({ valvonta: { kirjaa: (t, x) => kirjatut.push([t, x.lisatieto]) }, nyt: () => aika, haku: async () => LUETTELO, aikatauluHaku: async () => AIKATAULU, nykyinen: 'v22.11.0', ...lisa });
  const s = luo();
  await s.tarkista(); await s.tarkista();
  assert.strictEqual(kirjatut.length, 1); assert.strictEqual(kirjatut[0][0], 'node_paivitys'); assert.match(kirjatut[0][1], /v22\.12\.1/);
  aika += 8 * 86400000; await s.tarkista();
  assert.strictEqual(kirjatut.length, 2); assert.strictEqual(s.tila().tulos.uusin, 'v22.12.1');
  kirjatut.length = 0; aika = Date.parse('2027-02-15T00:00:00Z');
  const u = luo({ nykyinen: 'v22.12.1' });
  await u.tarkista(); aika += 8 * 86400000; await u.tarkista();
  assert.deepStrictEqual(kirjatut.map(x => x[0]), ['node_tuki']); assert.match(kirjatut[0][1], /päättyy 30\.4\.2027/);
  aika += 23 * 86400000; await u.tarkista(); assert.strictEqual(kirjatut.length, 2);
  aika = Date.parse('2027-05-02T00:00:00Z'); await u.tarkista();
  assert.deepStrictEqual([kirjatut[2][0], /tuki päättyi 30\.4\.2027/.test(kirjatut[2][1])], ['node_paivitys', true]);
  kirjatut.length = 0;
  const loki = console.error; console.error = () => {};
  try { assert.strictEqual(await luo({ nykyinen: 'v22.12.1', aikatauluHaku: async () => { throw new Error('verkko'); } }).tarkista(), null); } finally { console.error = loki; }
  assert.strictEqual(kirjatut.length, 0);
  await assert.rejects(luo({ haku: async () => { throw new Error('verkko'); } }).tarkista(), /verkko/);
});
