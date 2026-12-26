'use strict';
// Zip-arkistojen luku ja kirjoitus ilman ulkoisia kirjastoja (Node.js zlib).
// Luku: AKVERIn mittaustiedostot (pakkaamaton tai deflate). Kirjoitus: virtana vastaukseen, jotta suurikaan
// arkisto ei vie palvelimen muistia (jokainen tiedosto luetaan muistiin vain yksi kerrallaan).
const zlib = require('zlib');

const CRC = (() => { const t = new Int32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c; } return t; })();
function crc32(buf) { if (zlib.crc32) return zlib.crc32(buf) >>> 0; let c = -1; for (const b of buf) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ -1) >>> 0; }

const ENINTAAN_PURETTU = 200 * 1024 * 1024;   // yksittäisen puretun tiedoston enimmäiskoko (pakkauspommi)

/** Lukee zip-arkiston tiedostot: { nimi: Buffer }. Vain annetut nimet (tai kaikki), jos nimet puuttuu. */
function lue(data, nimet) {
  const halutut = nimet ? new Set(nimet) : null;
  let eocd = -1;
  for (let i = data.length - 22; i >= Math.max(0, data.length - 65557); i--) if (data.readUInt32LE(i) === 0x06054b50) { eocd = i; break; }
  if (eocd < 0) throw new Error('Tiedosto ei ole zip-arkisto.');
  const maara = data.readUInt16LE(eocd + 10);
  let p = data.readUInt32LE(eocd + 16);
  const out = {};
  for (let k = 0; k < maara; k++) {
    if (p + 46 > data.length || data.readUInt32LE(p) !== 0x02014b50) throw new Error('Zip-arkiston hakemisto on virheellinen.');
    const tapa = data.readUInt16LE(p + 10), pakattuKoko = data.readUInt32LE(p + 20), koko = data.readUInt32LE(p + 24);
    const nPit = data.readUInt16LE(p + 28), lisa = data.readUInt16LE(p + 30), kommentti = data.readUInt16LE(p + 32);
    const siirto = data.readUInt32LE(p + 42);
    const nimi = data.slice(p + 46, p + 46 + nPit).toString('utf8');
    p += 46 + nPit + lisa + kommentti;
    if (halutut && !halutut.has(nimi)) continue;
    if (siirto + 30 > data.length || data.readUInt32LE(siirto) !== 0x04034b50) throw new Error('Zip-arkiston tiedosto on virheellinen.');
    const alku = siirto + 30 + data.readUInt16LE(siirto + 26) + data.readUInt16LE(siirto + 28);
    const raaka = data.slice(alku, alku + pakattuKoko);
    if (koko > ENINTAAN_PURETTU) throw new Error('Zip-arkiston tiedosto on liian suuri.');
    if (tapa === 0) out[nimi] = raaka;
    else if (tapa === 8) out[nimi] = zlib.inflateRawSync(raaka, { maxOutputLength: ENINTAAN_PURETTU });
    else throw new Error('Zip-arkiston pakkaustapaa ei tueta.');
  }
  return out;
}

/** Zip-arkisto virtana: lisaa(nimi, data, pakkaa) ja lopeta(). Odottaa vastaanottajaa (drain), jos puskuri täyttyy. */
class ZipVirta {
  constructor(kohde) { this.kohde = kohde; this.keskus = []; this.siirto = 0; this.maara = 0; }
  async _kirjoita(buf) {
    this.siirto += buf.length;
    if (!this.kohde.write(buf)) await new Promise(r => this.kohde.once('drain', r));
  }
  async lisaa(nimi, data, pakkaa = true) {
    const n = Buffer.from(nimi, 'utf8');
    const tapa = pakkaa ? 8 : 0;
    const sisalto = pakkaa ? zlib.deflateRawSync(data, { level: 6 }) : data;
    const crc = crc32(data);
    const dosPvm = ((new Date().getUTCFullYear() - 1980) << 9) | ((new Date().getUTCMonth() + 1) << 5) | new Date().getUTCDate();
    const lh = Buffer.alloc(30);
    lh.writeUInt32LE(0x04034b50, 0); lh.writeUInt16LE(20, 4); lh.writeUInt16LE(0x0800, 6); lh.writeUInt16LE(tapa, 8);
    lh.writeUInt16LE(0, 10); lh.writeUInt16LE(dosPvm, 12); lh.writeUInt32LE(crc, 14);
    lh.writeUInt32LE(sisalto.length, 18); lh.writeUInt32LE(data.length, 22); lh.writeUInt16LE(n.length, 26); lh.writeUInt16LE(0, 28);
    const ch = Buffer.alloc(46);
    ch.writeUInt32LE(0x02014b50, 0); ch.writeUInt16LE(20, 4); ch.writeUInt16LE(20, 6); ch.writeUInt16LE(0x0800, 8); ch.writeUInt16LE(tapa, 10);
    ch.writeUInt16LE(0, 12); ch.writeUInt16LE(dosPvm, 14); ch.writeUInt32LE(crc, 16); ch.writeUInt32LE(sisalto.length, 20);
    ch.writeUInt32LE(data.length, 24); ch.writeUInt16LE(n.length, 28); ch.writeUInt32LE((0o100644 << 16) >>> 0, 38); ch.writeUInt32LE(this.siirto, 42);
    this.keskus.push(ch, n);
    this.maara++;
    await this._kirjoita(lh); await this._kirjoita(n); await this._kirjoita(sisalto);
  }
  async lopeta() {
    const kk = Buffer.concat(this.keskus);
    const eocd = Buffer.alloc(22);
    eocd.writeUInt32LE(0x06054b50, 0); eocd.writeUInt16LE(this.maara, 8); eocd.writeUInt16LE(this.maara, 10);
    eocd.writeUInt32LE(kk.length, 12); eocd.writeUInt32LE(this.siirto, 16);
    await this._kirjoita(kk); await this._kirjoita(eocd);
    this.kohde.end();
  }
}

module.exports = { lue, ZipVirta, crc32 };
