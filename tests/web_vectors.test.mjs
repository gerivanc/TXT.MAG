// Paridade Python ↔ JavaScript: `node --test tests/`
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as mag from '../docs/assets/js/mag-core.js';

const V = JSON.parse(readFileSync(new URL('./vectors.json', import.meta.url), 'utf8'));

test('payloads idênticos ao Python (bytes)', async () => {
  for (const c of V.embed) {
    const p = await mag.buildPayload(c.text, c.message, c.passphrase, c.encrypt, {
      salt: c.salt ? mag.fromHex(c.salt) : null,
      iv: c.iv ? mag.fromHex(c.iv) : null,
    });
    assert.equal(mag.toHex(p), c.payload_hex, c.message);
    assert.equal(mag.canonical(c.text), c.canonical);
  }
});

test('JS valida texto marcado pela CLI Python', async () => {
  const r = await mag.verify(V.marked.text, V.marked.passphrase);
  assert.equal(r.length, 1);
  assert.equal(r[0].status, 'valid');
  assert.equal(r[0].message, V.marked.message);
  const bad = await mag.verify(V.marked.text.replace('anual', 'mensal'), V.marked.passphrase);
  assert.equal(bad[0].status, 'invalid');
});

test('round-trip JS (com e sem cifra)', async () => {
  const t = 'Documento de teste.\nLinha 2';
  const a = await mag.embed(t, 'gerivanc', 'senha-forte-123');
  assert.equal((await mag.verify(a, 'senha-forte-123'))[0].status, 'valid');
  const b = await mag.embed(t, 'segredo', 'senha-forte-123', true);
  const rb = await mag.verify(b, 'senha-forte-123');
  assert.deepEqual([rb[0].status, rb[0].message], ['valid', 'segredo']);
  assert.equal((await mag.verify(b))[0].message, null);
});

test('Raio-X / saneamento idênticos ao Python', () => {
  for (const c of V.scan) {
    const r = mag.scan(c.text);
    assert.equal(r.total, c.total);
    assert.equal(mag.scan(c.text, true).total, c.total_strict);
    assert.deepEqual(r.counts, c.counts);
    assert.deepEqual(r.lossy, c.lossy);
    assert.deepEqual(r.hidden.map((h) => h.text), c.hidden);
    assert.deepEqual(r.homoglyphs.map((h) => h.word), c.homoglyphs);
    assert.deepEqual(r.homoglyphs.map((h) => h.suggestion), c.homoglyph_fix);
    assert.equal(mag.sanitize(c.text).text, c.sanitized);
    assert.equal(mag.sanitize(c.text, { strict: true }).text, c.sanitized_strict);
    assert.equal(mag.sanitize(c.text, { homoglyphs: true }).text, c.sanitized_homoglyphs);
    assert.equal(mag.canonical(c.text), c.canonical);
  }
});
