# 🚀 Releases · TXT.MAG

> **Estrutura primeiro. Código seguro sempre.**
> Este arquivo reúne as **notas da versão atual**, o **histórico resumido** e o **roteiro para publicar uma nova versão** sem esquecer nenhum passo.
> O detalhe técnico de cada mudança fica no [`CHANGELOG.md`](CHANGELOG.md).

---

## 📦 Versão atual · `1.0.4` · 08/12/2026

| | |
| :--- | :--- |
| **Web** | [txt-mag.gerivan.me](https://txt-mag.gerivan.me/) · PWA offline · cache `txtmag-v1.0.3` |
| **CLI** | `pip install "txt-mag[crypto] @ git+https://github.com/gerivanc/TXT.MAG.git"` |
| **Python** | 3.10 ou mais novo (CI: 3.10 · 3.12 · 3.13 · 3.14 · 3.15) |
| **Formato** | `MAG1` (inalterado desde 1.0.0, então marcas antigas continuam válidas) |
| **Releases** | [github.com/gerivanc/TXT.MAG/releases](https://github.com/gerivanc/TXT.MAG/releases) · tags `v1.0.0`–`v1.0.4` |
| **CI** | [![CI](https://github.com/gerivanc/TXT.MAG/actions/workflows/ci.yml/badge.svg)](https://github.com/gerivanc/TXT.MAG/actions/workflows/ci.yml) |

### O que mudou

- 🛠️ **CI estável de novo.** O `ubuntu-latest` virou Ubuntu 26.04, que não tem Python 3.8, e o job da matriz falhava em todo commit. A matriz agora é 3.10–3.15, e o CI #11 passou com 7 jobs verdes.
- 📐 **Requisito mínimo:** `requires-python >= 3.10`.
- 🔄 **Ações do GitHub atualizadas** pelo Dependabot: `checkout` 7, `setup-python` 7, `setup-node` 7.

### Compatibilidade

- Nenhuma mudança no formato `MAG1`: textos assinados em qualquer versão 1.0.x continuam verificáveis, na Web e na CLI.
- Python 3.8 e 3.9 deixaram de ser suportados: o pacote agora exige 3.10+. A versão `1.0.3` ainda declarava `>=3.8`, mas o CI não conseguia mais testá-la nessas versões.

---

## 🗂️ Histórico resumido

| Versão | Data | Destaque |
| :--- | :--- | :--- |
| **1.0.4** | 08/12/2026 | CI com Python 3.10–3.15 (Ubuntu 26.04) e ações do GitHub na v7 |
| **1.0.3** | 08/12/2026 | Celular rodava `app.js` antigo do cache; Service Worker em rede primeiro |
| **1.0.2** | 08/12/2026 | Botões **✕ Limpar** e **📋 Colar** em todas as abas do Laboratório |
| **1.0.1** | 08/12/2026 | Terminal responsivo no mobile, banner de instalação do PWA e capturas no manifest |
| **1.0.0** | 07/12/2026 | Lançamento: formato MAG1, Raio-X de Unicode, CLI + Web PWA |

Cada versão tem tag e página de [Release](https://github.com/gerivanc/TXT.MAG/releases). Os links de comparação ficam no final do [`CHANGELOG.md`](CHANGELOG.md).

---

## 🧭 Como publicar uma nova versão

Exemplo para a versão `X.Y.Z`. Siga na ordem.

### 1. Número da versão (6 lugares)

| Arquivo | O que trocar |
| :--- | :--- |
| `pyproject.toml` | `version = "X.Y.Z"` |
| `src/txt_mag/__init__.py` | `__version__ = "X.Y.Z"` |
| `package.json` | `"version": "X.Y.Z"` |
| `README.md` | selo `Changelog-X.Y.Z` |
| `docs/index.html` | rodapé `<span id="ver">X.Y.Z</span>` |
| `CHANGELOG.md` | nova seção `## [X.Y.Z] - AAAA-MM-DD` e o link de comparação no fim |

### 2. Se mudou algo na Web (`docs/`)

O PWA guarda arquivos no celular. Sem estes dois passos, o usuário pode continuar vendo a versão antiga:

- `docs/sw.js`: `const VERSION = 'txtmag-vX.Y.Z';`
- `docs/index.html` e `docs/assets/js/app.js`: trocar todos os `?v=` para `?v=X.Y.Z`

> Mudança só de documentação, CI ou CLI **não** precisa mexer no Service Worker.

### 3. Se mudou o formato MAG1 ou o Raio-X

- Alterações em `src/txt_mag/` precisam ser espelhadas em `docs/assets/js/mag-core.js`.
- Regenerar os vetores compartilhados: `python scripts/gen_vectors.py`
- Formato novo exige **nova versão do formato** (ex.: `MAG2`) e leitura do formato antigo.

### 4. Testar localmente

```bash
python -m pytest                                   # CLI Python
npm test                                           # paridade JavaScript ↔ Python
txt-mag scan -r --quiet src docs tests scripts .github README.md CHANGELOG.md RELEASE.md SECURITY.md   # Raio-X do próprio repo
```

### 5. Publicar

```bash
git add -A
git commit -m "release: vX.Y.Z"
git push origin main
```

- Conferir **Actions → CI** (todos os jobs verdes) e **pages-build-deployment** (site publicado).
- Abrir [txt-mag.gerivan.me](https://txt-mag.gerivan.me/) e confirmar a versão no rodapé.

### 6. Release no GitHub (opcional, recomendado)

1. **Releases → Draft a new release**
2. **Choose a tag** → `vX.Y.Z` → *Create new tag on publish*, alvo `main`
3. Título `TXT.MAG vX.Y.Z` e, como descrição, o trecho da versão no `CHANGELOG.md`
4. **Publish release**

Depois, acrescente no fim do `CHANGELOG.md` a linha `[X.Y.Z]: https://github.com/gerivanc/TXT.MAG/compare/vA.B.C...vX.Y.Z` e atualize a linha `[Não lançado]` para `compare/vX.Y.Z...HEAD`.

### 7. Divulgação

Se a versão traz novidade visível, atualizar o card do TXT.MAG em:

- [gerivanc/gerivanc](https://github.com/gerivanc/gerivanc), que gera o site [gerivan.me](https://gerivan.me/) e os READMEs EN/PT
- [structura01/structura](https://github.com/structura01/structura), com o site e o README do ecossistema

---

## 🛡️ Checklist de segurança antes de publicar

- [ ] Nenhum dado do usuário passa por `innerHTML`. Usar sempre `textContent` e `createElement`.
- [ ] A CSP de `docs/index.html` continua sem `unsafe-inline` e sem `unsafe-eval`.
- [ ] Nenhuma requisição a terceiros: nada de CDN, analytics ou fontes externas.
- [ ] Senha nunca aceita como argumento de linha de comando.
- [ ] O Raio-X do próprio repositório passa (`txt-mag scan`).
- [ ] O `SECURITY.md` continua descrevendo corretamente o que a marca prova e o que não prova.

---

<div align="center">

“Estrutura é o que fica quando o hype vai embora.”

🛰️ **STRUCTURA** · satélite de [@gerivanc](https://github.com/gerivanc) · 2026 · [MIT](LICENSE.md)

</div>
