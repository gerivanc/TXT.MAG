# Política de Segurança · TXT.MAG

## Versões suportadas

| Versão | Suporte |
| :--- | :---: |
| 1.0.x | ✅ |
| < 1.0 (protótipo) | ❌ |

## Como reportar uma vulnerabilidade

**Não abra issue pública.** Use o [aviso de segurança privado do GitHub](https://github.com/gerivanc/TXT.MAG/security/advisories/new).

Inclua versão, passos para reproduzir e o impacto esperado. A resposta inicial sai em até 7 dias.

---

## Modelo de ameaças

### O que a marca MAG1 garante

| Propriedade | Garantia | Condição |
| :--- | :--- | :--- |
| **Integridade** | Qualquer alteração no texto visível é detectada | Sempre (modo sem chave detecta, mas qualquer um recria) |
| **Procedência** | O texto foi marcado por alguém que conhece a senha | Modo com senha (HMAC) |
| **Anti-transplante** | Copiar a marca para outro texto invalida a verificação | Sempre (tag cobre o hash do texto) |
| **Sigilo da mensagem** | Só quem tem a senha lê a mensagem | `--encrypt` (AES-256-GCM) |

### O que ela NÃO garante

1. **Não-repúdio / autoria pública.** O HMAC é simétrico: quem verifica também pode assinar. Para provar autoria a terceiros é preciso criptografia assimétrica (Ed25519, previsto para o formato MAG2).
2. **Persistência.** A marca é frágil por design: saneadores, OCR, redigitação, normalizações agressivas e plataformas que removem caracteres de largura zero apagam a marca. **Ausência de marca não prova nada.**
3. **Força de senha.** PBKDF2 com 600k iterações encarece o ataque de dicionário, mas senhas fracas continuam fracas. Use 14 ou mais caracteres ou uma frase-senha.
4. **Confidencialidade do texto visível.** Só a *mensagem* é cifrada; o texto continua legível.
5. **Validade jurídica.** Não substitui ICP-Brasil, carimbo do tempo nem assinaturas qualificadas.

### Rastreamento

Caracteres de largura zero também são usados para **rastrear vazamentos** (uma marca diferente para cada destinatário). O Raio-X existe justamente para que qualquer pessoa possa ver e remover essas marcas. Use a assinatura apenas em textos de sua própria autoria.

---

## Especificação MAG1

Big-endian. Cada byte vira 4 caracteres, 2 bits cada, MSB primeiro: `U+200B=0`, `U+200C=1`, `U+200D=2`, `U+2060=3`.

| Offset | Tamanho | Campo |
| :--- | :--- | :--- |
| 0 | 2 | magic `MG` (`0x4D 0x47`) |
| 2 | 1 | versão `0x01` |
| 3 | 1 | flags: `0x01` KEYED, `0x02` ENCRYPTED (exige KEYED) |
| 4 | 16 | salt (se KEYED) |
| … | 12 | IV (se ENCRYPTED) |
| … | 2 | `len(corpo)` (uint16) |
| … | n | corpo: UTF-8 da mensagem (máx. 1024 B) ou `ciphertext ‖ tagGCM(16)` |
| … | 16 | tag |

```
canônico(t) = rstrip(" \t\n", remove_invisíveis(LF(NFC(t))))
th          = SHA-256(UTF-8(canônico(texto)))
km          = PBKDF2-HMAC-SHA256(UTF-8(NFC(senha)), salt, 600000, 64)
enc, mac    = km[0:32], km[32:64]
corpo       = AES-256-GCM(enc, iv, msg, aad = cabeçalho)          (se ENCRYPTED)
tag         = HMAC-SHA256(mac, "TXT.MAG/1" ‖ cabeçalho ‖ corpo ‖ th)[0:16]   (KEYED)
            = SHA-256("TXT.MAG/1" ‖ cabeçalho ‖ corpo ‖ th)[0:16]            (sem chave)
```

A comparação da tag usa tempo constante (`hmac.compare_digest` / XOR acumulado). Marcas truncadas ou malformadas são reportadas, nunca causam exceção. Ao reassinar, marcas antigas são removidas antes.

### Caracteres considerados invisíveis/perigosos

`U+0000–0008, 000B–000C, 000E–001F, 007F–009F` (controles) · `00AD` · `034F` · `061C` · `115F–1160` · `17B4–17B5` · `180B–180F` · `200B–200F` · `202A–202E` · `2060–2064` · `2066–206F` · `3164` · `FE00–FE0F` · `FEFF` · `FFA0` · `FFF9–FFFB` · `1BCA0–1BCA3` · `1D173–1D17A` · `E0000–E007F` (tags) · `E0100–E01EF`.

No modo padrão, `U+200D` entre emojis e `U+FE0E/FE0F` após emoji ou keycap são considerados legítimos. `--strict` remove tudo.

## Garantias da aplicação Web

- Sem backend, cookies, analytics, CDNs ou requisições a terceiros.
- CSP via `<meta>`: `default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'…`, sem `unsafe-inline` e sem `unsafe-eval`.
- Nenhum dado do usuário passa por `innerHTML`; a renderização usa só `textContent` e `createElement`.
- Senhas não são armazenadas; o `localStorage` guarda apenas a preferência de tema.
- O Service Worker cacheia só os arquivos do próprio site.
- Limitação do GitHub Pages: não dá para definir cabeçalhos HTTP (`frame-ancestors`, HSTS próprio). A CSP em `<meta>` cobre o restante.
