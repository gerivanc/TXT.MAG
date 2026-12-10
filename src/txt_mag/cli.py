#!/usr/bin/env python3
"""
TXT.MAG · CLI
Esteganografia de largura zero autenticada + Raio-X/saneamento de Unicode.
Órbita: @gerivanc · STRUCTURA

Comandos:
  embed     insere a marca invisível (HMAC-SHA256, opcionalmente AES-256-GCM)
  verify    localiza e valida marcas (alias: extract)
  scan      Raio-X: lista invisíveis, bidi, tags, homóglifos (exit 1 se achar algo)
  sanitize  remove tudo que é invisível/perigoso
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from typing import List, Optional

from . import __version__
from .core import MagError, embed, verify
from .unicode_scan import scan, sanitize

ENV_PASS = "TXTMAG_PASSPHRASE"
EXIT_OK, EXIT_FOUND, EXIT_ERROR, EXIT_NEEDS_KEY = 0, 1, 2, 3


# ------------------------------------------------------------------ helpers
def _utf8_stdio() -> None:
    # Console do Windows (cp1252) não imprime ✅/🧹 sem isso.
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


# Assinaturas de formatos que NÃO são texto puro: o texto deles fica comprimido
# ou em estrutura própria, então o Raio-X veria só bytes do arquivo.
_BINARY_MAGIC = (
    (b"%PDF", "PDF"),
    (b"PK\x03\x04", "ZIP/DOCX/XLSX/ODT"),
    (b"\xd0\xcf\x11\xe0", "DOC/XLS antigo"),
    (b"\x89PNG", "imagem PNG"),
    (b"\xff\xd8\xff", "imagem JPEG"),
    (b"GIF8", "imagem GIF"),
    (b"\x1f\x8b", "arquivo GZIP"),
    (b"7z\xbc\xaf", "arquivo 7z"),
    (b"Rar!", "arquivo RAR"),
    (b"wOF2", "fonte WOFF2"),
    (b"wOFF", "fonte WOFF"),
    (b"OTTO", "fonte OpenType"),
)


def _binary_kind(raw: bytes) -> Optional[str]:
    for magic, kind in _BINARY_MAGIC:
        if raw.startswith(magic):
            return kind
    if raw[:12].startswith(b"RIFF") and raw[8:12] == b"WEBP":
        return "imagem WEBP"
    return None


def _binary_hint(kind: str) -> str:
    if kind == "PDF":
        return ("é um PDF: o texto fica comprimido dentro do arquivo. Extraia antes "
                "(ex.: pdftotext -enc UTF-8 arquivo.pdf saida.txt) e analise o .txt")
    return "é %s, não texto puro. Exporte/copie o texto para um .txt e analise esse arquivo" % kind


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, "rb") as fb:
        head = fb.read(16)
    kind = _binary_kind(head)
    if kind:
        raise MagError("%s %s" % (path, _binary_hint(kind)))
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def _write(path: str, text: str) -> None:
    if path == "-":
        sys.stdout.write(text)
        return
    tmp = path + ".txtmag.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)  # escrita atômica


def _passphrase(args, confirm: bool) -> Optional[str]:
    """Senha NUNCA por argumento de linha de comando (vaza no histórico/ps)."""
    if getattr(args, "no_key", False):
        return None
    if getattr(args, "pass_file", None):
        with open(args.pass_file, "r", encoding="utf-8") as f:
            return f.readline().rstrip("\r\n")
    env = os.environ.get(ENV_PASS)
    if env:
        return env
    if not sys.stdin.isatty() and getattr(args, "input", None) == "-":
        raise MagError("stdin em uso: use --pass-file ou a variável %s" % ENV_PASS)
    pw = getpass.getpass("🔑 Senha: ")
    if confirm and getpass.getpass("🔑 Confirme: ") != pw:
        raise MagError("as senhas não conferem")
    return pw or None


def _err(msg: str) -> None:
    print("✖ " + msg, file=sys.stderr)


def _visible(s: str) -> str:
    """Escapa controles para impressão segura no terminal (anti terminal-injection)."""
    out = []
    for ch in s:
        cp = ord(ch)
        if cp < 0x20 or 0x7F <= cp <= 0x9F or 0x202A <= cp <= 0x202E or 0x2066 <= cp <= 0x2069:
            out.append("\\u%04x" % cp)
        else:
            out.append(ch)
    return "".join(out)


# ----------------------------------------------------------------- commands
def cmd_embed(args) -> int:
    text = _read(args.input)
    pw = _passphrase(args, confirm=True)
    if pw is None and args.encrypt:
        raise MagError("--encrypt não combina com --no-key")
    rep = scan(text)
    others = [f for f in rep.findings if f.category != "zero-width"]
    if others:
        print("⚠ o texto de entrada já contém %d caractere(s) suspeito(s); "
              "considere `txt-mag sanitize` antes." % len(others), file=sys.stderr)
    out = embed(text, args.message, pw, encrypt=args.encrypt, position=args.position)
    _write(args.output, out)
    mode = "HMAC-SHA256 + AES-256-GCM" if args.encrypt else ("HMAC-SHA256" if pw else "SHA-256 (sem chave)")
    added = len(out) - len(text)
    if args.output != "-":
        print("✅ Marca invisível inserida em %s · %d caracteres de largura zero · modo %s"
              % (args.output, added, mode))
    if pw is None:
        print("ℹ modo sem chave: detecta alteração, mas NÃO prova autoria (qualquer um recria).",
              file=sys.stderr)
    return EXIT_OK


def cmd_verify(args) -> int:
    text = _read(args.input)
    pw = None
    if not args.no_key:
        pw = os.environ.get(ENV_PASS)
        if args.pass_file:
            pw = _passphrase(args, confirm=False)
        elif pw is None and args.ask_pass:
            pw = _passphrase(args, confirm=False)
    results = verify(text, pw)
    if args.json:
        print(json.dumps([r.__dict__ for r in results], ensure_ascii=False, indent=2))
    if not results:
        if not args.json:
            print("⚠ Nenhuma marca TXT.MAG encontrada.")
        return EXIT_FOUND
    code = EXIT_OK
    for r in results:
        if args.json:
            pass
        elif r.status == "valid":
            print("✅ Assinatura VÁLIDA%s: %s" % (" (cifrada)" if r.encrypted else "", _visible(r.message or "")))
        elif r.status == "integrity-ok":
            print("🟡 Íntegro (sem chave — não prova autoria): %s" % _visible(r.message or ""))
        elif r.status == "needs-key":
            shown = _visible(r.message) if r.message else "🔒 conteúdo cifrado"
            print("🔑 Marca assinada encontrada (%s). Use --ask-pass ou %s para validar." % (shown, ENV_PASS))
        else:
            print("❌ %s: %s" % (r.status.upper(), r.detail))
        if r.status == "needs-key" and code == EXIT_OK:
            code = EXIT_NEEDS_KEY
        elif not r.ok and r.status != "needs-key":
            code = EXIT_FOUND
    return code


def _iter_files(paths: List[str], recursive: bool):
    for p in paths:
        if os.path.isdir(p):
            if not recursive:
                _err("%s é diretório (use -r)" % p)
                continue
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", ".venv", "venv")]
                for f in files:
                    yield os.path.join(root, f)
        else:
            yield p


def cmd_scan(args) -> int:
    any_found = False
    report_json = []
    for path in _iter_files(args.paths, args.recursive):
        try:
            if path != "-":
                with open(path, "rb") as fb:
                    raw = fb.read()
                kind = _binary_kind(raw)
                if kind:
                    if path in args.paths:  # pedido explicitamente: explica; na varredura -r, ignora
                        _err("%s %s" % (path, _binary_hint(kind)))
                    continue
                head = raw[:8192]
                if head.count(b"\x00") > max(8, len(head) // 100):
                    continue  # binário (texto extraído de PDF pode ter alguns nulos: esse é analisado)
                text = raw.decode("utf-8")
            else:
                text = sys.stdin.read()
        except UnicodeDecodeError as exc:
            if path in args.paths:  # pedido explicitamente: explica; na varredura -r, ignora (binário)
                _err("%s não é UTF-8 válido (%s)" % (path, exc.reason))
            continue
        except OSError as exc:
            _err("%s: %s" % (path, exc))
            continue
        rep = scan(text, strict=args.strict)
        marks = verify(text) if rep.findings else []
        if args.json:
            report_json.append({
                "file": path, "clean": rep.clean, "counts": rep.counts,
                "trojan_source": rep.trojan_source,
                "hidden": [h.__dict__ for h in rep.hidden],
                "homoglyphs": [h.__dict__ for h in rep.homoglyphs],
                "txtmag": [m.__dict__ for m in marks],
                "findings": [f.__dict__ for f in rep.findings][: args.limit],
                "lossy": len(rep.lossy),
            })
        if rep.clean:
            if not args.json and not args.quiet:
                print("✔ %s · limpo%s" % (path, _lossy_note(text, rep.lossy, short=True)))
            continue
        any_found = True
        if args.json:
            continue
        summary = ", ".join("%s=%d" % kv for kv in sorted(rep.counts.items()))
        print("▣ %s · %d invisível(is) [%s]%s" % (
            path, rep.total, summary or "-", "  ⚠ TROJAN SOURCE (bidi)" if rep.trojan_source else ""))
        line_starts = [0] + [i + 1 for i, c in enumerate(text) if c == "\n"]
        runs = _group_runs(rep.findings)
        for run in runs[: args.limit]:
            f0 = run[0]
            ln = _line_of(line_starts, f0.index)
            col = f0.index - line_starts[ln - 1] + 1
            if len(run) == 1:
                print("   L%-5d col %-5d U+%04X   %-18s %s" % (ln, col, f0.codepoint, f0.category, f0.name))
            else:
                cats = sorted({f.category for f in run})
                print("   L%-5d col %-5d ×%-6d  %-18s sequência de %d invisíveis" % (
                    ln, col, len(run), "/".join(cats), len(run)))
        if len(runs) > args.limit:
            print("   … +%d trecho(s) (use --limit)" % (len(runs) - args.limit))
        for h in rep.hidden:
            print("   👁  mensagem oculta em %s (%d chars): \"%s\"" % (h.kind, h.length, _visible(h.text)))
        for m in marks:
            print("   🛰  marca TXT.MAG: %s%s" % (m.status, (" · " + _visible(m.message)) if m.message else ""))
        for h in rep.homoglyphs:
            print("   🎭 homóglifo: \"%s\" mistura %s → \"%s\"" % (h.word, "+".join(h.scripts), h.suggestion))
        if rep.lossy:
            print("   " + _lossy_note(text, rep.lossy).strip())
        nul = rep.counts.get("control", 0) and text.count("\x00")
        if nul:
            print("   ⚠ %d caractere(s) nulo(s) U+0000: comuns quando um emoji/símbolo do PDF "
                  "não tinha mapeamento de texto (glifo .notdef)" % nul)
    if args.json:
        print(json.dumps(report_json, ensure_ascii=False, indent=2))
    return EXIT_FOUND if any_found else EXIT_OK


def _lossy_note(text: str, lossy: List[int], short: bool = False) -> str:
    """Aviso de U+FFFD: perda de dados numa conversão anterior (não é invisível)."""
    if not lossy:
        return ""
    if short:
        return "  ⚠ %d × U+FFFD (perda na extração)" % len(lossy)
    ln = text.count("\n", 0, lossy[0]) + 1
    col = lossy[0] - (text.rfind("\n", 0, lossy[0]) + 1) + 1
    return ("   ⚠ perda na extração: %d × U+FFFD (caractere de substituição), o 1º em L%d col %d. "
            "O texto já chegou danificado (ex.: emoji de PDF sem mapeamento); "
            "volte à fonte original" % (len(lossy), ln, col))


def _group_runs(findings):
    runs = []
    for f in findings:
        if runs and runs[-1][-1].index + 1 == f.index:
            runs[-1].append(f)
        else:
            runs.append([f])
    return runs


def _line_of(starts: List[int], idx: int) -> int:
    lo, hi = 0, len(starts) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if starts[mid] <= idx:
            lo = mid
        else:
            hi = mid - 1
    return lo + 1


def cmd_sanitize(args) -> int:
    text = _read(args.input)
    clean, removed, fixed = sanitize(text, strict=args.strict, homoglyphs=args.homoglyphs)
    out = args.input if args.in_place else args.output
    if not out:
        raise MagError("informe -o/--output ou --in-place")
    _write(out, clean)
    lost = clean.count("\uFFFD")
    if lost:
        print("⚠ %d × U+FFFD permanecem: são perda de dados numa conversão anterior, "
              "não caracteres invisíveis, e não há como recuperá-los daqui." % lost, file=sys.stderr)
    msg = "🧹 %d caractere(s) invisível(is) removido(s)" % removed
    if args.homoglyphs:
        msg += " · %d homóglifo(s) corrigido(s)" % fixed
    print(msg + ". Texto purificado.", file=sys.stderr if out == "-" else sys.stdout)
    return EXIT_OK


# --------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="txt-mag",
        description="TXT.MAG — Texto Magnífico: autoria invisível verificável + Raio-X de Unicode.",
        epilog="Senha: prompt interativo, --pass-file ou variável %s (nunca por argumento)." % ENV_PASS,
    )
    p.add_argument("-V", "--version", action="version", version="txt-mag " + __version__)
    sub = p.add_subparsers(dest="command", metavar="COMANDO")

    e = sub.add_parser("embed", help="inserir marca invisível autenticada")
    e.add_argument("-i", "--input", required=True, help="arquivo de entrada ('-' = stdin)")
    e.add_argument("-o", "--output", required=True, help="arquivo de saída ('-' = stdout)")
    e.add_argument("-m", "--message", "--sig", required=True, help="assinatura/mensagem (ex.: gerivanc:doc-2026-8f3a)")
    e.add_argument("--encrypt", action="store_true", help="cifra a mensagem com AES-256-GCM (requer txt-mag[crypto])")
    e.add_argument("--no-key", action="store_true", help="sem senha: só integridade (não prova autoria)")
    e.add_argument("--pass-file", help="lê a senha da 1ª linha deste arquivo")
    e.add_argument("--position", choices=("word", "end"), default="word",
                   help="onde inserir: após o 1º espaço (padrão) ou no fim")
    e.set_defaults(func=cmd_embed)

    v = sub.add_parser("verify", aliases=["extract"], help="localizar e validar marcas")
    v.add_argument("-i", "--input", required=True, help="arquivo ('-' = stdin)")
    v.add_argument("-k", "--ask-pass", action="store_true", help="pedir a senha interativamente")
    v.add_argument("--pass-file", help="lê a senha da 1ª linha deste arquivo")
    v.add_argument("--no-key", action="store_true", help="ignorar senha do ambiente")
    v.add_argument("--json", action="store_true", help="saída JSON")
    v.set_defaults(func=cmd_verify)

    s = sub.add_parser("scan", help="Raio-X: listar invisíveis/bidi/tags/homóglifos (exit 1 se houver)")
    s.add_argument("paths", nargs="+", help="arquivos ou diretórios ('-' = stdin)")
    s.add_argument("-r", "--recursive", action="store_true", help="varrer diretórios")
    s.add_argument("--json", action="store_true", help="saída JSON")
    s.add_argument("-q", "--quiet", action="store_true", help="não listar arquivos limpos")
    s.add_argument("--limit", type=int, default=50, help="máx. de trechos listados por arquivo")
    s.add_argument("--strict", action="store_true", help="reportar também ZWJ/VS legítimos de emojis")
    s.set_defaults(func=cmd_scan)

    z = sub.add_parser("sanitize", help="remover caracteres invisíveis/perigosos")
    z.add_argument("-i", "--input", required=True, help="arquivo ('-' = stdin)")
    z.add_argument("-o", "--output", help="arquivo de saída ('-' = stdout)")
    z.add_argument("--in-place", action="store_true", help="sobrescrever o próprio arquivo")
    z.add_argument("--strict", action="store_true", help="remove até ZWJ/VS de emojis (👨‍👩‍👧 vira 👨👩👧)")
    z.add_argument("--homoglyphs", action="store_true", help="troca cirílico/grego por latino em palavras mistas")
    z.set_defaults(func=cmd_sanitize)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    _utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return EXIT_ERROR
    try:
        return args.func(args)
    except MagError as exc:
        _err(str(exc))
        return EXIT_ERROR
    except FileNotFoundError as exc:
        _err("arquivo não encontrado: %s" % exc.filename)
        return EXIT_ERROR
    except UnicodeDecodeError:
        _err("o arquivo não é UTF-8 válido (se veio do Windows, converta de Windows-1252 para UTF-8)")
        return EXIT_ERROR
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
