/* ==========================================================================
   TXT.MAG · núcleo (ES module) — espelho fiel de src/txt_mag/*.py
   Formato MAG1 · HMAC-SHA256 · PBKDF2 600k · AES-256-GCM via WebCrypto
   Roda no navegador e no Node ≥ 20 (testes: tests/web_vectors.test.mjs).
   Nada aqui toca o DOM nem a rede.
   ========================================================================== */

const subtle = globalThis.crypto.subtle;
const enc = new TextEncoder();

export const MAG_ALPHABET = ['\u200B', '\u200C', '\u200D', '\u2060'];
const SYM = new Map(MAG_ALPHABET.map((c, i) => [c, i]));
const RUN_RE = /[\u200B\u200C\u200D\u2060]+/g;

const MAGIC = [0x4d, 0x47]; // "MG"
const VERSION = 1;
const FLAG_KEYED = 0x01;
const FLAG_ENCRYPTED = 0x02;
const DOMAIN = enc.encode('TXT.MAG/1');
export const PBKDF2_ITERATIONS = 600000;
const SALT_LEN = 16, IV_LEN = 12, TAG_LEN = 16;
export const MAX_MESSAGE = 1024;
export const MIN_PASSPHRASE = 8;

export class MagError extends Error {}

/* ----------------------------------------------------------- Raio-X Unicode */
export const INVISIBLE_RANGES = [
  [0x0000, 0x0008, 'control'], [0x000B, 0x000C, 'control'], [0x000E, 0x001F, 'control'],
  [0x007F, 0x009F, 'control'], [0x00AD, 0x00AD, 'format'], [0x034F, 0x034F, 'format'],
  [0x061C, 0x061C, 'bidi'], [0x115F, 0x1160, 'filler'], [0x17B4, 0x17B5, 'filler'],
  [0x180B, 0x180F, 'format'], [0x200B, 0x200D, 'zero-width'], [0x200E, 0x200F, 'bidi'],
  [0x202A, 0x202E, 'bidi'], [0x2060, 0x2064, 'zero-width'], [0x2066, 0x2069, 'bidi'],
  [0x206A, 0x206F, 'format'], [0x3164, 0x3164, 'filler'], [0xFE00, 0xFE0F, 'variation-selector'],
  [0xFEFF, 0xFEFF, 'zero-width'], [0xFFA0, 0xFFA0, 'filler'], [0xFFF9, 0xFFFB, 'format'],
  [0x1BCA0, 0x1BCA3, 'format'], [0x1D173, 0x1D17A, 'format'], [0xE0000, 0xE007F, 'tag'],
  [0xE0100, 0xE01EF, 'variation-selector'],
];

const NAMES = {
  0x00AD: 'SOFT HYPHEN', 0x034F: 'COMBINING GRAPHEME JOINER', 0x061C: 'ARABIC LETTER MARK',
  0x115F: 'HANGUL CHOSEONG FILLER', 0x1160: 'HANGUL JUNGSEONG FILLER', 0x180E: 'MONGOLIAN VOWEL SEPARATOR',
  0x200B: 'ZERO WIDTH SPACE', 0x200C: 'ZERO WIDTH NON-JOINER', 0x200D: 'ZERO WIDTH JOINER',
  0x200E: 'LEFT-TO-RIGHT MARK', 0x200F: 'RIGHT-TO-LEFT MARK', 0x202A: 'LEFT-TO-RIGHT EMBEDDING',
  0x202B: 'RIGHT-TO-LEFT EMBEDDING', 0x202C: 'POP DIRECTIONAL FORMATTING', 0x202D: 'LEFT-TO-RIGHT OVERRIDE',
  0x202E: 'RIGHT-TO-LEFT OVERRIDE', 0x2060: 'WORD JOINER', 0x2061: 'FUNCTION APPLICATION',
  0x2062: 'INVISIBLE TIMES', 0x2063: 'INVISIBLE SEPARATOR', 0x2064: 'INVISIBLE PLUS',
  0x2066: 'LEFT-TO-RIGHT ISOLATE', 0x2067: 'RIGHT-TO-LEFT ISOLATE', 0x2068: 'FIRST STRONG ISOLATE',
  0x2069: 'POP DIRECTIONAL ISOLATE', 0x3164: 'HANGUL FILLER', 0xFEFF: 'ZERO WIDTH NO-BREAK SPACE (BOM)',
  0xFFA0: 'HALFWIDTH HANGUL FILLER',
};

const CONFUSABLES = {
  'а': 'a', 'е': 'e', 'о': 'o', 'р': 'p', 'с': 'c', 'у': 'y', 'х': 'x',
  'і': 'i', 'ј': 'j', 'ѕ': 's', 'ԁ': 'd', 'ӏ': 'l', 'ԛ': 'q', 'ԝ': 'w',
  'ѡ': 'w', 'һ': 'h', 'в': 'b',
  'А': 'A', 'В': 'B', 'Е': 'E', 'К': 'K', 'М': 'M', 'Н': 'H', 'О': 'O',
  'Р': 'P', 'С': 'C', 'Т': 'T', 'Х': 'X', 'У': 'Y', 'І': 'I', 'Ј': 'J',
  'Ѕ': 'S',
  'ο': 'o', 'ν': 'v', 'ρ': 'p', 'ι': 'i', 'κ': 'k',
  'Α': 'A', 'Β': 'B', 'Ε': 'E', 'Ζ': 'Z', 'Η': 'H', 'Ι': 'I', 'Κ': 'K',
  'Μ': 'M', 'Ν': 'N', 'Ο': 'O', 'Ρ': 'P', 'Τ': 'T', 'Υ': 'Y', 'Χ': 'X',
};

const SCRIPTS = [
  ['LATIN', /\p{Script=Latin}/u], ['CYRILLIC', /\p{Script=Cyrillic}/u],
  ['GREEK', /\p{Script=Greek}/u], ['ARMENIAN', /\p{Script=Armenian}/u],
];

export function categoryOf(cp) {
  for (const [lo, hi, cat] of INVISIBLE_RANGES) if (cp >= lo && cp <= hi) return cat;
  return null;
}

export function charName(cp) {
  if (NAMES[cp]) return NAMES[cp];
  if (cp >= 0xE0000 && cp <= 0xE007F) {
    const inner = cp - 0xE0000;
    return inner >= 0x20 && inner <= 0x7E ? `TAG '${String.fromCodePoint(inner)}'` : `TAG U+${hex(cp)}`;
  }
  if (cp >= 0xFE00 && cp <= 0xFE0F) return `VARIATION SELECTOR-${cp - 0xFE00 + 1}`;
  if (cp >= 0xE0100 && cp <= 0xE01EF) return `VARIATION SELECTOR-${cp - 0xE0100 + 17}`;
  if (categoryOf(cp) === 'control') return `CONTROL U+${hex(cp)}`;
  return `U+${hex(cp)}`;
}

export const hex = (cp) => cp.toString(16).toUpperCase().padStart(4, '0');

function isEmoji(cp) {
  return (cp >= 0x1F000 && cp <= 0x1FAFF) || (cp >= 0x2600 && cp <= 0x27BF) ||
    (cp >= 0x2300 && cp <= 0x23FF) || (cp >= 0x2B00 && cp <= 0x2BFF) ||
    [0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139, 0x3030, 0x303D].includes(cp);
}
const isKeycapBase = (cp) => (cp >= 0x30 && cp <= 0x39) || cp === 0x23 || cp === 0x2A;

/** Índices (em code points) de ZWJ/VS15/VS16 legítimos de emoji. */
export function emojiBenign(cps) {
  const keep = new Set();
  for (let i = 0; i < cps.length; i++) {
    const cp = cps[i], prev = i > 0 ? cps[i - 1] : null, next = i + 1 < cps.length ? cps[i + 1] : null;
    if (cp === 0x200D && prev !== null && next !== null && (isEmoji(prev) || prev === 0xFE0F) && isEmoji(next)) keep.add(i);
    else if ((cp === 0xFE0E || cp === 0xFE0F) && prev !== null && (isEmoji(prev) || isKeycapBase(prev))) keep.add(i);
  }
  return keep;
}

const toCps = (s) => Array.from(s, (c) => c.codePointAt(0));

export function removeInvisible(text, emojiSafe = false) {
  const cps = toCps(text);
  const keep = emojiSafe ? emojiBenign(cps) : new Set();
  let out = '', removed = 0;
  cps.forEach((cp, i) => {
    if (categoryOf(cp) === null || keep.has(i)) out += String.fromCodePoint(cp);
    else removed++;
  });
  return [out, removed];
}

export function canonical(text) {
  let t = text.normalize('NFC').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  t = removeInvisible(t, false)[0];
  return t.replace(/[ \t\n]+$/, '');
}

function scriptsOf(word) {
  const found = [];
  for (const ch of word) {
    for (const [name, re] of SCRIPTS) {
      if (re.test(ch)) { if (!found.includes(name)) found.push(name); break; }
    }
  }
  return found;
}

export function findHomoglyphs(text) {
  const out = [];
  const cps = toCps(text);
  // índices em code points, como no Python
  const s = cps.map((c) => String.fromCodePoint(c));
  let i = 0;
  while (i < s.length) {
    if (!/\p{L}/u.test(s[i])) { i++; continue; }
    let j = i;
    while (j < s.length && /\p{L}/u.test(s[j])) j++;
    const word = s.slice(i, j).join('');
    const scripts = scriptsOf(word);
    if (scripts.length > 1 && scripts.includes('LATIN')) {
      out.push({ word, index: i, scripts, suggestion: Array.from(word, (c) => CONFUSABLES[c] || c).join('') });
    }
    i = j;
  }
  return out;
}

export function fixHomoglyphs(text) {
  let changed = 0;
  const fixed = text.replace(/\p{L}+/gu, (w) => {
    const sc = scriptsOf(w);
    if (sc.length > 1 && sc.includes('LATIN')) {
      const f = Array.from(w, (c) => CONFUSABLES[c] || c).join('');
      const a = Array.from(w), b = Array.from(f);
      a.forEach((c, k) => { if (c !== b[k]) changed++; });
      return f;
    }
    return w;
  });
  return [fixed, changed];
}

function vsToByte(cp) {
  if (cp >= 0xFE00 && cp <= 0xFE0F) return cp - 0xFE00;
  if (cp >= 0xE0100 && cp <= 0xE01EF) return cp - 0xE0100 + 16;
  return null;
}

/** Raio-X completo. Índices em code points. */
export function scan(text, strict = false) {
  const cps = toCps(text);
  const benign = strict ? new Set() : emojiBenign(cps);
  const findings = [], counts = {};
  cps.forEach((cp, i) => {
    const cat = categoryOf(cp);
    if (cat === null || benign.has(i)) return;
    findings.push({ index: i, codepoint: cp, name: charName(cp), category: cat });
    counts[cat] = (counts[cat] || 0) + 1;
  });

  const hidden = [];
  const chars = cps.map((c) => String.fromCodePoint(c));
  // runs de tags e de VS, com índice em code points
  const runs = (pred, min) => {
    const res = [];
    let i = 0;
    while (i < cps.length) {
      if (!pred(cps[i])) { i++; continue; }
      let j = i;
      while (j < cps.length && pred(cps[j])) j++;
      if (j - i >= min) res.push([i, j]);
      i = j;
    }
    return res;
  };
  for (const [a, b] of runs((c) => c >= 0xE0000 && c <= 0xE007F, 1)) {
    const t = cps.slice(a, b).map((c) => { const x = c - 0xE0000; return x >= 0x20 && x <= 0x7E ? String.fromCharCode(x) : '�'; }).join('');
    hidden.push({ kind: 'tags', index: a, length: b - a, text: t });
  }
  for (const [a, b] of runs((c) => vsToByte(c) !== null, 2)) {
    const bytes = new Uint8Array(cps.slice(a, b).map(vsToByte));
    hidden.push({ kind: 'variation-selectors', index: a, length: b - a, text: new TextDecoder('utf-8').decode(bytes) });
  }
  hidden.sort((x, y) => x.index - y.index);

  const homoglyphs = findHomoglyphs(text);
  const trojanSource = findings.some((f) => [0x202A, 0x202B, 0x202D, 0x202E, 0x2066, 0x2067, 0x2068].includes(f.codepoint));
  // U+FFFD: perda de dados numa conversão anterior. Só informa (não altera `clean`).
  const lossy = [];
  cps.forEach((cp, i) => { if (cp === 0xFFFD) lossy.push(i); });
  return {
    findings, counts, hidden, homoglyphs, trojanSource, chars, lossy,
    total: findings.length, clean: findings.length === 0 && homoglyphs.length === 0,
  };
}

export function sanitize(text, { strict = false, homoglyphs = false } = {}) {
  let [clean, removed] = removeInvisible(text, !strict);
  let fixed = 0;
  if (homoglyphs) [clean, fixed] = fixHomoglyphs(clean);
  return { text: clean, removed, fixed };
}

/* ------------------------------------------------------------- codificação */
export function bytesToZwc(data) {
  let s = '';
  for (const b of data) s += MAG_ALPHABET[(b >> 6) & 3] + MAG_ALPHABET[(b >> 4) & 3] + MAG_ALPHABET[(b >> 2) & 3] + MAG_ALPHABET[b & 3];
  return s;
}

export function zwcToBytes(run) {
  if (run.length % 4) throw new MagError('sequência ZWC com tamanho inválido');
  const out = new Uint8Array(run.length / 4);
  for (let i = 0; i < run.length; i += 4) {
    out[i / 4] = (SYM.get(run[i]) << 6) | (SYM.get(run[i + 1]) << 4) | (SYM.get(run[i + 2]) << 2) | SYM.get(run[i + 3]);
  }
  return out;
}

const concat = (...parts) => {
  const len = parts.reduce((n, p) => n + p.length, 0);
  const out = new Uint8Array(len);
  let o = 0;
  for (const p of parts) { out.set(p, o); o += p.length; }
  return out;
};

export const toHex = (u8) => Array.from(u8, (b) => b.toString(16).padStart(2, '0')).join('');
export const fromHex = (h) => new Uint8Array(h.match(/../g).map((x) => parseInt(x, 16)));

function timingSafeEqual(a, b) {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a[i] ^ b[i];
  return d === 0;
}

/* ------------------------------------------------------------------ crypto */
async function sha256(data) { return new Uint8Array(await subtle.digest('SHA-256', data)); }

export async function deriveKeys(passphrase, salt) {
  const base = await subtle.importKey('raw', enc.encode(passphrase.normalize('NFC')), 'PBKDF2', false, ['deriveBits']);
  const bits = new Uint8Array(await subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: PBKDF2_ITERATIONS }, base, 512));
  return { encKey: bits.slice(0, 32), macKey: bits.slice(32) };
}

async function textHash(text) { return sha256(enc.encode(canonical(text))); }

async function computeTag(signed, th, macKey) {
  const msg = concat(DOMAIN, signed, th);
  if (macKey) {
    const k = await subtle.importKey('raw', macKey, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
    return new Uint8Array(await subtle.sign('HMAC', k, msg)).slice(0, TAG_LEN);
  }
  return (await sha256(msg)).slice(0, TAG_LEN);
}

async function aesKey(raw, usage) { return subtle.importKey('raw', raw, 'AES-GCM', false, [usage]); }

export async function buildPayload(text, message, passphrase = null, encrypt = false, { salt = null, iv = null } = {}) {
  const msg = enc.encode(message.normalize('NFC'));
  if (!msg.length) throw new MagError('a mensagem/assinatura não pode ser vazia');
  if (msg.length > MAX_MESSAGE) throw new MagError(`mensagem longa demais (máx. ${MAX_MESSAGE} bytes)`);
  if (encrypt && !passphrase) throw new MagError('cifrar exige uma senha');
  if (passphrase && Array.from(passphrase).length < MIN_PASSPHRASE) throw new MagError(`senha curta demais (mínimo ${MIN_PASSPHRASE} caracteres)`);

  let flags = 0, macKey = null, encKey = null;
  const parts = [new Uint8Array([...MAGIC, VERSION, 0])];
  if (passphrase) {
    flags |= FLAG_KEYED;
    salt = salt || globalThis.crypto.getRandomValues(new Uint8Array(SALT_LEN));
    ({ encKey, macKey } = await deriveKeys(passphrase, salt));
    parts.push(salt);
    if (encrypt) {
      flags |= FLAG_ENCRYPTED;
      iv = iv || globalThis.crypto.getRandomValues(new Uint8Array(IV_LEN));
      parts.push(iv);
    }
  }
  parts[0][3] = flags;
  const clen = msg.length + (flags & FLAG_ENCRYPTED ? 16 : 0);
  parts.push(new Uint8Array([clen >> 8, clen & 0xff]));
  const header = concat(...parts);
  let body = msg;
  if (flags & FLAG_ENCRYPTED) {
    body = new Uint8Array(await subtle.encrypt({ name: 'AES-GCM', iv, additionalData: header, tagLength: 128 }, await aesKey(encKey, 'encrypt'), msg));
  }
  const signed = concat(header, body);
  return concat(signed, await computeTag(signed, await textHash(text), macKey));
}

function looksLikePayload(run) {
  if (run.length < 16 || run.length % 4) return false;
  const h = zwcToBytes(run.slice(0, 12));
  return h[0] === MAGIC[0] && h[1] === MAGIC[1];
}

export function stripPayloads(text) {
  return text.replace(RUN_RE, (r) => (looksLikePayload(r) ? '' : r));
}

export async function embed(text, message, passphrase = null, encrypt = false, position = 'word') {
  const base = stripPayloads(text);
  const zwc = bytesToZwc(await buildPayload(base, message, passphrase, encrypt));
  if (position === 'end') return base + zwc;
  const m = /\s/.exec(base);
  if (!m) return base + zwc;
  const k = m.index + m[0].length;
  return base.slice(0, k) + zwc + base.slice(k);
}

function parse(data) {
  if (data.length < 4 || data[0] !== MAGIC[0] || data[1] !== MAGIC[1]) throw new MagError('magic ausente');
  if (data[2] !== VERSION) throw new MagError(`versão ${data[2]} não suportada`);
  const flags = data[3];
  if ((flags & ~(FLAG_KEYED | FLAG_ENCRYPTED)) || ((flags & FLAG_ENCRYPTED) && !(flags & FLAG_KEYED))) throw new MagError('flags inválidas');
  let off = 4, salt = null, iv = null;
  if (flags & FLAG_KEYED) { salt = data.slice(off, off + SALT_LEN); off += SALT_LEN; }
  if (flags & FLAG_ENCRYPTED) { iv = data.slice(off, off + IV_LEN); off += IV_LEN; }
  if (data.length < off + 2) throw new MagError('payload truncado');
  const blen = (data[off] << 8) | data[off + 1]; off += 2;
  const header = data.slice(0, off), body = data.slice(off, off + blen), tag = data.slice(off + blen, off + blen + TAG_LEN);
  if (body.length !== blen || tag.length !== TAG_LEN || data.length !== off + blen + TAG_LEN) throw new MagError('payload truncado ou com sobra');
  return { flags, salt, iv, header, body, tag };
}

const dec = (u8) => new TextDecoder('utf-8').decode(u8);

/** Localiza e valida marcas. Índices em UNIDADES UTF-16 (para o DOM). */
export async function verify(text, passphrase = null) {
  const results = [];
  const th = await textHash(text);
  for (const m of text.matchAll(RUN_RE)) {
    const run = m[0];
    if (!looksLikePayload(run)) continue;
    const base = { index: m.index, length: run.length };
    let p;
    try { p = parse(zwcToBytes(run)); } catch (e) {
      results.push({ ...base, keyed: false, encrypted: false, status: 'malformed', message: null, detail: e.message });
      continue;
    }
    const keyed = !!(p.flags & FLAG_KEYED), encd = !!(p.flags & FLAG_ENCRYPTED);
    const signed = concat(p.header, p.body);
    if (!keyed) {
      const good = timingSafeEqual(await computeTag(signed, th, null), p.tag);
      results.push({ ...base, keyed, encrypted: false, status: good ? 'integrity-ok' : 'invalid', message: dec(p.body), detail: good ? '' : 'texto alterado após a marcação' });
      continue;
    }
    if (!passphrase) {
      results.push({ ...base, keyed, encrypted: encd, status: 'needs-key', message: encd ? null : dec(p.body), detail: 'informe a senha para verificar' });
      continue;
    }
    const { encKey, macKey } = await deriveKeys(passphrase, p.salt);
    if (!timingSafeEqual(await computeTag(signed, th, macKey), p.tag)) {
      results.push({ ...base, keyed, encrypted: encd, status: 'invalid', message: null, detail: 'senha incorreta OU texto alterado após a assinatura' });
      continue;
    }
    let msg;
    if (encd) {
      try {
        msg = dec(new Uint8Array(await subtle.decrypt({ name: 'AES-GCM', iv: p.iv, additionalData: p.header, tagLength: 128 }, await aesKey(encKey, 'decrypt'), p.body)));
      } catch {
        results.push({ ...base, keyed, encrypted: true, status: 'invalid', message: null, detail: 'falha na decifragem AES-GCM' });
        continue;
      }
    } else msg = dec(p.body);
    results.push({ ...base, keyed, encrypted: encd, status: 'valid', message: msg, detail: '' });
  }
  return results;
}

/** Intervalos [início, fim) em CODE POINTS das marcas MAG1 no texto (para o Raio-X). */
export function findMagRuns(text) {
  const cps = Array.from(text);
  const out = [];
  let i = 0;
  while (i < cps.length) {
    if (!SYM.has(cps[i])) { i++; continue; }
    let j = i;
    while (j < cps.length && SYM.has(cps[j])) j++;
    if (looksLikePayload(cps.slice(i, j).join(''))) out.push([i, j]);
    i = j;
  }
  return out;
}
