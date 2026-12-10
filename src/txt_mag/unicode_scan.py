"""
TXT.MAG · Raio-X de Unicode
---------------------------
Detecta, decodifica e remove caracteres invisíveis ou perigosos:

* largura zero (ZWSP, ZWNJ, ZWJ, WJ, BOM...)
* controles bidirecionais (Trojan Source · CVE-2021-42574)
* Unicode Tags U+E0000–E007F ("ASCII smuggling" / prompt injection oculto)
* seletores de variação (emoji smuggling)
* controles C0/C1, soft hyphen, preenchedores Hangul e afins
* homóglifos: palavras que misturam alfabetos (latino + cirílico/grego)

IMPORTANTE: esta tabela é espelhada em docs/assets/js/mag-core.js.
Qualquer alteração aqui deve ser replicada lá (os vetores de teste
em tests/vectors.json garantem a paridade).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# (início, fim, categoria) — intervalos inclusivos
INVISIBLE_RANGES: Tuple[Tuple[int, int, str], ...] = (
    (0x0000, 0x0008, "control"),
    (0x000B, 0x000C, "control"),
    (0x000E, 0x001F, "control"),
    (0x007F, 0x009F, "control"),
    (0x00AD, 0x00AD, "format"),
    (0x034F, 0x034F, "format"),
    (0x061C, 0x061C, "bidi"),
    (0x115F, 0x1160, "filler"),
    (0x17B4, 0x17B5, "filler"),
    (0x180B, 0x180F, "format"),
    (0x200B, 0x200D, "zero-width"),
    (0x200E, 0x200F, "bidi"),
    (0x202A, 0x202E, "bidi"),
    (0x2060, 0x2064, "zero-width"),
    (0x2066, 0x2069, "bidi"),
    (0x206A, 0x206F, "format"),
    (0x3164, 0x3164, "filler"),
    (0xFE00, 0xFE0F, "variation-selector"),
    (0xFEFF, 0xFEFF, "zero-width"),
    (0xFFA0, 0xFFA0, "filler"),
    (0xFFF9, 0xFFFB, "format"),
    (0x1BCA0, 0x1BCA3, "format"),
    (0x1D173, 0x1D17A, "format"),
    (0xE0000, 0xE007F, "tag"),
    (0xE0100, 0xE01EF, "variation-selector"),
)

NAMES: Dict[int, str] = {
    0x00AD: "SOFT HYPHEN",
    0x034F: "COMBINING GRAPHEME JOINER",
    0x061C: "ARABIC LETTER MARK",
    0x115F: "HANGUL CHOSEONG FILLER",
    0x1160: "HANGUL JUNGSEONG FILLER",
    0x180E: "MONGOLIAN VOWEL SEPARATOR",
    0x200B: "ZERO WIDTH SPACE",
    0x200C: "ZERO WIDTH NON-JOINER",
    0x200D: "ZERO WIDTH JOINER",
    0x200E: "LEFT-TO-RIGHT MARK",
    0x200F: "RIGHT-TO-LEFT MARK",
    0x202A: "LEFT-TO-RIGHT EMBEDDING",
    0x202B: "RIGHT-TO-LEFT EMBEDDING",
    0x202C: "POP DIRECTIONAL FORMATTING",
    0x202D: "LEFT-TO-RIGHT OVERRIDE",
    0x202E: "RIGHT-TO-LEFT OVERRIDE",
    0x2060: "WORD JOINER",
    0x2061: "FUNCTION APPLICATION",
    0x2062: "INVISIBLE TIMES",
    0x2063: "INVISIBLE SEPARATOR",
    0x2064: "INVISIBLE PLUS",
    0x2066: "LEFT-TO-RIGHT ISOLATE",
    0x2067: "RIGHT-TO-LEFT ISOLATE",
    0x2068: "FIRST STRONG ISOLATE",
    0x2069: "POP DIRECTIONAL ISOLATE",
    0x3164: "HANGUL FILLER",
    0xFEFF: "ZERO WIDTH NO-BREAK SPACE (BOM)",
    0xFFA0: "HALFWIDTH HANGUL FILLER",
}

# Alfabeto do payload TXT.MAG (2 bits por caractere) — ver core.py
MAG_ALPHABET = ("\u200B", "\u200C", "\u200D", "\u2060")

# Mapa mínimo de confusíveis (cirílico/grego -> latino), aplicado SOMENTE
# dentro de palavras com mistura de alfabetos — texto russo/grego legítimo
# permanece intacto.
CONFUSABLES: Dict[str, str] = {
    # cirílico minúsculo
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c",
    "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "ԁ": "d", "ӏ": "l", "ԛ": "q", "ԝ": "w", "ѡ": "w",
    "һ": "h", "в": "b",
    # cirílico maiúsculo
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M",
    "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T",
    "Х": "X", "У": "Y", "І": "I", "Ј": "J", "Ѕ": "S",
    # grego
    "ο": "o", "ν": "v", "ρ": "p", "ι": "i", "κ": "k",
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H",
    "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O",
    "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
}

_SCRIPTS = ("LATIN", "CYRILLIC", "GREEK", "ARMENIAN")
_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def category_of(cp: int) -> Optional[str]:
    """Retorna a categoria do code point se ele for invisível/perigoso."""
    for lo, hi, cat in INVISIBLE_RANGES:
        if lo <= cp <= hi:
            return cat
    return None


def is_invisible(ch: str) -> bool:
    return category_of(ord(ch)) is not None


def char_name(cp: int) -> str:
    if cp in NAMES:
        return NAMES[cp]
    if 0xE0000 <= cp <= 0xE007F:
        inner = cp - 0xE0000
        if 0x20 <= inner <= 0x7E:
            return "TAG '%s'" % chr(inner)
        return "TAG U+%04X" % cp
    if 0xFE00 <= cp <= 0xFE0F:
        return "VARIATION SELECTOR-%d" % (cp - 0xFE00 + 1)
    if 0xE0100 <= cp <= 0xE01EF:
        return "VARIATION SELECTOR-%d" % (cp - 0xE0100 + 17)
    cat = category_of(cp)
    if cat == "control":
        return "CONTROL U+%04X" % cp
    return "U+%04X" % cp


def _is_emoji(ch: str) -> bool:
    """Aproximação de Extended_Pictographic (stdlib não expõe a propriedade)."""
    cp = ord(ch)
    return (
        0x1F000 <= cp <= 0x1FAFF
        or 0x2600 <= cp <= 0x27BF
        or 0x2300 <= cp <= 0x23FF
        or 0x2B00 <= cp <= 0x2BFF
        or cp in (0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139, 0x3030, 0x303D)
    )


def _is_keycap_base(ch: str) -> bool:
    return ch in "0123456789#*"


def emoji_benign(text: str) -> set:
    """Índices de ZWJ/VS15/VS16 que fazem parte legítima de emojis
    (👨‍👩‍👧, ❤️, 1️⃣). Decisão feita pelos vizinhos no texto ORIGINAL."""
    keep = set()
    n = len(text)
    for i, ch in enumerate(text):
        cp = ord(ch)
        prev = text[i - 1] if i > 0 else ""
        nxt = text[i + 1] if i + 1 < n else ""
        if cp == 0x200D and prev and nxt and (_is_emoji(prev) or prev == "\uFE0F") and _is_emoji(nxt):
            keep.add(i)
        elif cp in (0xFE0E, 0xFE0F) and prev and (_is_emoji(prev) or _is_keycap_base(prev)):
            keep.add(i)
    return keep


def remove_invisible(text: str, emoji_safe: bool = False) -> Tuple[str, int]:
    """Remove caracteres invisíveis. Com emoji_safe=True preserva ZWJ entre
    emojis e VS15/VS16 após emoji/keycap (👨‍👩‍👧, ❤️, 1️⃣)."""
    keep = emoji_benign(text) if emoji_safe else set()
    out: List[str] = []
    removed = 0
    for i, ch in enumerate(text):
        if category_of(ord(ch)) is None or i in keep:
            out.append(ch)
        else:
            removed += 1
    return "".join(out), removed


def canonical(text: str) -> str:
    """Forma canônica do texto VISÍVEL usada no hash de integridade.
    NFC -> quebras de linha LF -> remove todos os invisíveis -> rstrip."""
    t = unicodedata.normalize("NFC", text)
    t = t.replace("\r\n", "\n").replace("\r", "\n")
    t, _ = remove_invisible(t, emoji_safe=False)
    return t.rstrip(" \t\n")


def _script_of(ch: str) -> Optional[str]:
    try:
        name = unicodedata.name(ch)
    except ValueError:
        return None
    for s in _SCRIPTS:
        if name.startswith(s + " "):
            return s
    return None


@dataclass
class Homoglyph:
    word: str
    index: int
    scripts: List[str]
    suggestion: str


def find_homoglyphs(text: str) -> List[Homoglyph]:
    """Palavras que misturam alfabetos (ex.: 'p\u0430ypal' com 'а' cirílico)."""
    found: List[Homoglyph] = []
    for m in _WORD_RE.finditer(text):
        word = m.group(0)
        scripts = []
        for ch in word:
            s = _script_of(ch)
            if s and s not in scripts:
                scripts.append(s)
        if len(scripts) > 1 and "LATIN" in scripts:
            fixed = "".join(CONFUSABLES.get(ch, ch) for ch in word)
            found.append(Homoglyph(word, m.start(), scripts, fixed))
    return found


def fix_homoglyphs(text: str) -> Tuple[str, int]:
    changed = 0
    parts: List[str] = []
    last = 0
    for h in find_homoglyphs(text):
        parts.append(text[last:h.index])
        parts.append(h.suggestion)
        changed += sum(1 for a, b in zip(h.word, h.suggestion) if a != b)
        last = h.index + len(h.word)
    parts.append(text[last:])
    return "".join(parts), changed


@dataclass
class Finding:
    index: int          # posição (code point) no texto
    codepoint: int
    name: str
    category: str


@dataclass
class HiddenMessage:
    kind: str           # "tags" | "variation-selectors"
    index: int
    length: int
    text: str


@dataclass
class ScanReport:
    findings: List[Finding] = field(default_factory=list)
    hidden: List[HiddenMessage] = field(default_factory=list)
    homoglyphs: List[Homoglyph] = field(default_factory=list)
    counts: Dict[str, int] = field(default_factory=dict)
    # Índices de U+FFFD (REPLACEMENT CHARACTER): não é invisível nem malicioso,
    # mas indica perda de dados numa conversão anterior (ex.: emoji de PDF sem
    # ToUnicode). Só informa: não altera `clean` nem o código de saída.
    lossy: List[int] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.findings)

    @property
    def clean(self) -> bool:
        return not self.findings and not self.homoglyphs

    @property
    def trojan_source(self) -> bool:
        return any(f.codepoint in (0x202A, 0x202B, 0x202D, 0x202E, 0x2066, 0x2067, 0x2068)
                   for f in self.findings)


def _decode_tag_run(run: str) -> str:
    chars = []
    for ch in run:
        inner = ord(ch) - 0xE0000
        chars.append(chr(inner) if 0x20 <= inner <= 0x7E else "�")
    return "".join(chars)


def _vs_to_byte(cp: int) -> Optional[int]:
    if 0xFE00 <= cp <= 0xFE0F:
        return cp - 0xFE00
    if 0xE0100 <= cp <= 0xE01EF:
        return cp - 0xE0100 + 16
    return None


def scan(text: str, strict: bool = False) -> ScanReport:
    """strict=False ignora ZWJ/VS legítimos de emojis (mesma regra do sanitize)."""
    rep = ScanReport()
    benign = set() if strict else emoji_benign(text)
    for i, ch in enumerate(text):
        cp = ord(ch)
        cat = category_of(cp)
        if cat is None or i in benign:
            continue
        rep.findings.append(Finding(i, cp, char_name(cp), cat))
        rep.counts[cat] = rep.counts.get(cat, 0) + 1

    # Mensagens escondidas em Unicode Tags (ASCII smuggling)
    for m in re.finditer("[\U000E0000-\U000E007F]+", text):
        rep.hidden.append(HiddenMessage("tags", m.start(), len(m.group(0)), _decode_tag_run(m.group(0))))

    # Mensagens escondidas em seletores de variação (>= 2 seguidos)
    for m in re.finditer("[\uFE00-\uFE0F\U000E0100-\U000E01EF]{2,}", text):
        data = bytes(b for b in (_vs_to_byte(ord(c)) for c in m.group(0)) if b is not None)
        rep.hidden.append(HiddenMessage("variation-selectors", m.start(), len(m.group(0)),
                                        data.decode("utf-8", errors="replace")))

    rep.homoglyphs = find_homoglyphs(text)
    rep.lossy = [i for i, ch in enumerate(text) if ch == "\uFFFD"]
    return rep


def sanitize(text: str, strict: bool = False, homoglyphs: bool = False) -> Tuple[str, int, int]:
    """Retorna (texto_limpo, invisíveis_removidos, homóglifos_corrigidos)."""
    clean, removed = remove_invisible(text, emoji_safe=not strict)
    fixed = 0
    if homoglyphs:
        clean, fixed = fix_homoglyphs(clean)
    return clean, removed, fixed
