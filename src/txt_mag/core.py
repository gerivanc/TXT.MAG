"""
TXT.MAG · formato de marca invisível MAG1
-----------------------------------------
Layout binário (big-endian), codificado em 4 caracteres de largura zero
(2 bits por caractere, MSB primeiro):  U+200B=0  U+200C=1  U+200D=2  U+2060=3

    off  tam  campo
    0    2    magic  b"MG"
    2    1    versão 0x01
    3    1    flags  0x01=KEYED (HMAC)  0x02=ENCRYPTED (AES-256-GCM)
    4    16   salt                        (se KEYED)
    .    12   iv                          (se ENCRYPTED)
    .    2    len(body)
    .    n    body = mensagem UTF-8  |  ciphertext||tagGCM(16)
    .    16   tag

    chaves  = PBKDF2-HMAC-SHA256(senha NFC, salt, 600_000, 64 bytes)
              enc_key = [0:32]   mac_key = [32:64]
    tag     = HMAC-SHA256(mac_key, DOMAIN || header||body || SHA256(canon))[:16]   (KEYED)
            = SHA256(DOMAIN || header||body || SHA256(canon))[:16]                  (sem chave)
    AAD GCM = header (magic..len)

`canon` é o texto visível canônico (ver unicode_scan.canonical): a marca fica
amarrada ao conteúdo — alterar uma vírgula invalida a verificação, e copiar o
payload para outro texto também.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import struct
import unicodedata
from dataclasses import dataclass
from typing import List, Optional, Tuple

from .unicode_scan import MAG_ALPHABET, canonical

MAGIC = b"MG"
VERSION = 1
FLAG_KEYED = 0x01
FLAG_ENCRYPTED = 0x02
DOMAIN = b"TXT.MAG/1"
PBKDF2_ITERATIONS = 600_000
SALT_LEN = 16
IV_LEN = 12
TAG_LEN = 16
MAX_MESSAGE = 1024
MIN_PASSPHRASE = 8

_SYM_TO_VAL = {c: i for i, c in enumerate(MAG_ALPHABET)}
_RUN_RE = re.compile("[" + "".join(MAG_ALPHABET) + "]+")


class MagError(Exception):
    """Erro de uso ou de formato do TXT.MAG."""


# --------------------------------------------------------------- codificação
def bytes_to_zwc(data: bytes) -> str:
    out = []
    for b in data:
        out.append(MAG_ALPHABET[(b >> 6) & 3])
        out.append(MAG_ALPHABET[(b >> 4) & 3])
        out.append(MAG_ALPHABET[(b >> 2) & 3])
        out.append(MAG_ALPHABET[b & 3])
    return "".join(out)


def zwc_to_bytes(run: str) -> bytes:
    if len(run) % 4:
        raise MagError("sequência ZWC com tamanho inválido")
    vals = [_SYM_TO_VAL[c] for c in run]
    return bytes((vals[i] << 6) | (vals[i + 1] << 4) | (vals[i + 2] << 2) | vals[i + 3]
                 for i in range(0, len(vals), 4))


# ------------------------------------------------------------------- crypto
def derive_keys(passphrase: str, salt: bytes) -> Tuple[bytes, bytes]:
    pw = unicodedata.normalize("NFC", passphrase).encode("utf-8")
    km = hashlib.pbkdf2_hmac("sha256", pw, salt, PBKDF2_ITERATIONS, dklen=64)
    return km[:32], km[32:]


def _aesgcm():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore
    except ImportError as exc:  # pragma: no cover - depende do ambiente
        raise MagError(
            "criptografia AES-GCM requer o extra opcional: pip install \"txt-mag[crypto]\""
        ) from exc
    return AESGCM


def _text_hash(text: str) -> bytes:
    return hashlib.sha256(canonical(text).encode("utf-8")).digest()


def _compute_tag(signed: bytes, text_hash: bytes, mac_key: Optional[bytes]) -> bytes:
    msg = DOMAIN + signed + text_hash
    if mac_key is not None:
        return hmac.new(mac_key, msg, hashlib.sha256).digest()[:TAG_LEN]
    return hashlib.sha256(msg).digest()[:TAG_LEN]


# -------------------------------------------------------------------- build
def build_payload(text: str, message: str, passphrase: Optional[str] = None,
                  encrypt: bool = False, *, salt: Optional[bytes] = None,
                  iv: Optional[bytes] = None) -> bytes:
    msg = unicodedata.normalize("NFC", message).encode("utf-8")
    if not msg:
        raise MagError("a mensagem/assinatura não pode ser vazia")
    if len(msg) > MAX_MESSAGE:
        raise MagError("mensagem longa demais (máx. %d bytes)" % MAX_MESSAGE)
    if encrypt and not passphrase:
        raise MagError("--encrypt exige uma senha")
    if passphrase is not None and len(passphrase) < MIN_PASSPHRASE:
        raise MagError("senha curta demais (mínimo %d caracteres)" % MIN_PASSPHRASE)

    flags = 0
    header = bytearray(MAGIC + bytes([VERSION, 0]))
    mac_key = None
    body = msg
    if passphrase:
        flags |= FLAG_KEYED
        salt = salt if salt is not None else os.urandom(SALT_LEN)
        enc_key, mac_key = derive_keys(passphrase, salt)
        header += salt
        if encrypt:
            flags |= FLAG_ENCRYPTED
            iv = iv if iv is not None else os.urandom(IV_LEN)
            header += iv
    header[3] = flags
    clen = len(body) + (16 if flags & FLAG_ENCRYPTED else 0)
    header += struct.pack(">H", clen)
    if flags & FLAG_ENCRYPTED:
        body = _aesgcm()(enc_key).encrypt(iv, msg, bytes(header))
    signed = bytes(header) + body
    return signed + _compute_tag(signed, _text_hash(text), mac_key)


def strip_payloads(text: str) -> str:
    """Remove payloads MAG1 existentes (para re-assinar sem acumular)."""
    def repl(m: "re.Match[str]") -> str:
        return "" if _looks_like_payload(m.group(0)) else m.group(0)
    return _RUN_RE.sub(repl, text)


def _looks_like_payload(run: str) -> bool:
    if len(run) < 4 * 4 or len(run) % 4:
        return False
    head = zwc_to_bytes(run[:12])
    return head[:2] == MAGIC


def embed(text: str, message: str, passphrase: Optional[str] = None,
          encrypt: bool = False, position: str = "word") -> str:
    """Insere a marca invisível. position='word' (após o 1º espaço) ou 'end'."""
    base = strip_payloads(text)
    zwc = bytes_to_zwc(build_payload(base, message, passphrase, encrypt))
    if position == "end":
        return base + zwc
    m = re.search(r"\s", base)
    if not m:
        return base + zwc
    k = m.end()
    return base[:k] + zwc + base[k:]


# ------------------------------------------------------------------- verify
@dataclass
class Verification:
    index: int                 # posição (code point) do payload no texto
    length: int                # nº de caracteres invisíveis
    keyed: bool
    encrypted: bool
    status: str                # valid | integrity-ok | invalid | needs-key | malformed
    message: Optional[str]
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.status in ("valid", "integrity-ok")


def _parse(data: bytes):
    if len(data) < 4 or data[:2] != MAGIC:
        raise MagError("magic ausente")
    if data[2] != VERSION:
        raise MagError("versão %d não suportada" % data[2])
    flags = data[3]
    if flags & ~(FLAG_KEYED | FLAG_ENCRYPTED) or (flags & FLAG_ENCRYPTED and not flags & FLAG_KEYED):
        raise MagError("flags inválidas")
    off = 4
    salt = iv = None
    if flags & FLAG_KEYED:
        salt = data[off:off + SALT_LEN]; off += SALT_LEN
    if flags & FLAG_ENCRYPTED:
        iv = data[off:off + IV_LEN]; off += IV_LEN
    if len(data) < off + 2:
        raise MagError("payload truncado")
    (blen,) = struct.unpack(">H", data[off:off + 2]); off += 2
    header = data[:off]
    body = data[off:off + blen]
    tag = data[off + blen:off + blen + TAG_LEN]
    if len(body) != blen or len(tag) != TAG_LEN or len(data) != off + blen + TAG_LEN:
        raise MagError("payload truncado ou com sobra")
    return flags, salt, iv, header, body, tag


def verify(text: str, passphrase: Optional[str] = None) -> List[Verification]:
    results: List[Verification] = []
    th = _text_hash(text)
    for m in _RUN_RE.finditer(text):
        run = m.group(0)
        if not _looks_like_payload(run):
            continue
        base = dict(index=m.start(), length=len(run))
        try:
            flags, salt, iv, header, body, tag = _parse(zwc_to_bytes(run))
        except MagError as exc:
            results.append(Verification(**base, keyed=False, encrypted=False,
                                        status="malformed", message=None, detail=str(exc)))
            continue
        keyed = bool(flags & FLAG_KEYED)
        enc = bool(flags & FLAG_ENCRYPTED)
        signed = header + body

        if not keyed:
            good = hmac.compare_digest(_compute_tag(signed, th, None), tag)
            results.append(Verification(**base, keyed=False, encrypted=False,
                                        status="integrity-ok" if good else "invalid",
                                        message=body.decode("utf-8", "replace"),
                                        detail="" if good else "texto alterado após a marcação"))
            continue

        if not passphrase:
            results.append(Verification(**base, keyed=True, encrypted=enc, status="needs-key",
                                        message=None if enc else body.decode("utf-8", "replace"),
                                        detail="informe a senha para verificar"))
            continue

        enc_key, mac_key = derive_keys(passphrase, salt)
        if not hmac.compare_digest(_compute_tag(signed, th, mac_key), tag):
            results.append(Verification(**base, keyed=True, encrypted=enc, status="invalid",
                                        message=None,
                                        detail="senha incorreta OU texto alterado após a assinatura"))
            continue
        if enc:
            try:
                msg = _aesgcm()(enc_key).decrypt(iv, body, header).decode("utf-8")
            except MagError:
                raise
            except Exception:
                results.append(Verification(**base, keyed=True, encrypted=True, status="invalid",
                                            message=None, detail="falha na decifragem AES-GCM"))
                continue
        else:
            msg = body.decode("utf-8", "replace")
        results.append(Verification(**base, keyed=True, encrypted=enc, status="valid", message=msg))
    return results
