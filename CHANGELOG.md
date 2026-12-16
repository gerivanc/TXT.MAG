# Changelog

Todas as mudanças relevantes deste projeto são documentadas aqui.
Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) · Versionamento: [SemVer](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Corrigido
- Rodapé do site: a frase de efeito estava colada nas colunas (a regra `.foot p` anulava a margem). Agora fica centralizada, com respiro e uma linha divisória, como no DNAPass.

### Alterado
- Frase de efeito do rodapé (site, README e RELEASE) atualizada para a nova frase da órbita STRUCTURA: “Informação sem estrutura é apenas ruído. Nós damos órbita à informação.”

### Planejado
- Assinatura **Ed25519** (chave pública verificável por qualquer pessoa), com formato `MAG2`.
- Publicação no PyPI (`pip install txt-mag`).
- Transferência air-gapped por QR Code.

## [1.0.6] - 2026-12-09

### Adicionado
- **Raio-X · aviso de perda na extração (Web e CLI).** O relatório ganhou o campo `lossy` (posições de `U+FFFD`, o caractere de substituição). Ele **não** altera `clean` nem o código de saída da CLI: o `U+FFFD` é visível e não é malicioso, mas indica que algo se perdeu numa conversão anterior.
  - Caso real: um PDF de teste desenhava os emojis com a fonte DejaVuSans, que não tem esses glifos, e sem tabela ToUnicode. Os extratores devolviam `U+FFFD`, nulos ou nada no lugar dos 10 emojis, e o Raio-X dava ✔ LIMPO sem avisar.
  - Web: o `�` aparece com contorno laranja na visualização, o selo mostra `✔ LIMPO · ⚠ PERDA` e a lista traz a posição (linha · coluna) do primeiro.
  - CLI: `✔ arquivo · limpo  ⚠ N × U+FFFD (perda na extração)` e linha de aviso no relatório detalhado; `--json` inclui `"lossy"`.
- **Aviso de caracteres nulos (`U+0000`)**, típicos de emoji de PDF sem mapeamento (glifo `.notdef`).
- **Sanear avisa quando sobram `U+FFFD`**: são perda de dados, e o TXT.MAG não os apaga nem tenta adivinhar o original.

### Corrigido
- **Web · 📂 Abrir aceitava PDF e outros binários.** O arquivo era lido como texto e o Raio-X mostrava milhares de "invisíveis" que eram só bytes comprimidos. Agora a assinatura do arquivo é conferida (PDF, DOCX/XLSX/ODT/ZIP, DOC antigo, PNG, JPEG, GIF, WEBP, GZIP, 7z, RAR), com instrução de como extrair o texto, e a detecção de binário também considera caracteres de controle.
- **CLI · `scan`, `sanitize`, `embed` e `verify` com PDF/DOCX/imagens**: explicam o que fazer em vez de falhar com "não é UTF-8". Na varredura `-r`, esses arquivos continuam ignorados em silêncio.
- **CLI · `scan` ignorava texto extraído de PDF** que tivesse alguns bytes nulos. Agora só é tratado como binário quando mais de 1% dos bytes iniciais são nulos.

### Documentação
- README: nova seção **📄 Como verificar um documento (PDF, Word, página web, e-mail)**: selecionar tudo (`Ctrl+A`), copiar e colar no Raio-X, cuidados com leitores que descartam invisíveis, extração com `pdftotext` e o significado do aviso `⚠ PERDA`.

### Testes
- Vetores compartilhados regenerados com um caso de `U+FFFD` + nulo + emoji (`lossy` conferido no Python e no JavaScript), mais testes de CLI para PDF e perda na extração.

## [1.0.5] - 2026-12-09

### Adicionado
- **Web · abrir arquivo e arrastar-e-soltar.** Botão **📂 Abrir** em cada aba do Laboratório e suporte a soltar um arquivo direto no campo. A leitura é 100% local (File API), com limite de 5 MB. O BOM é preservado para o Raio-X detectá-lo, e UTF-8 inválido é lido como Windows-1252. Arquivos binários são recusados.
- **Web · "Onde estão" no Raio-X.** Cada trecho de invisíveis aparece com linha e coluna (`L3 · col 41 · ×28 tag`), no mesmo formato da CLI.
- **Web · atalho `Ctrl`/`⌘` + `Enter`** executa a ação da aba atual (Analisar, Assinar, Verificar, Purificar).
- **Web · Sanear → "Conferir no Raio-X →"** para comprovar que o texto purificado ficou limpo.

### Alterado
- Service Worker `txtmag-v1.0.5` e `?v=1.0.5` nos arquivos da Web, para o PWA receber o código novo.

## [1.0.4] - 2026-12-08

### Corrigido
- **CI falhando em todo commit (execuções #1 a #10).** O job "CLI · Python 3.8" quebrava no passo `actions/setup-python` com *"The version '3.8' with architecture 'x64' was not found for Ubuntu 26.04"*. O `ubuntu-latest` passou a ser o Ubuntu 26.04, que só tem Python 3.10 a 3.15 no [manifesto oficial](https://raw.githubusercontent.com/actions/python-versions/main/versions-manifest.json); o 3.8 saiu de suporte em out/2024. Por isso o CI falhava em qualquer commit, inclusive de documentação, embora os demais jobs passassem.
  - Matriz de testes: `3.8, 3.10, 3.12, 3.13` → **`3.10, 3.12, 3.13, 3.14, 3.15`**, com comentário no `ci.yml` apontando o manifesto para a próxima troca de runner.
  - Verificado: **CI #11 (`0da51fa`) concluído com sucesso.** Os 5 jobs da matriz Python, a paridade JS ↔ Python e o Raio-X do próprio repositório passaram, assim como o `pages-build-deployment` #8.

### Alterado
- Requisito mínimo do pacote: `requires-python >= 3.10` (antes `>= 3.8`), alinhado ao que o CI de fato testa. Selo do README: "Python 3.10+".
- Ações do GitHub atualizadas pelo Dependabot (PRs #1 a #3, mesclados): `actions/checkout` 4 → 7, `actions/setup-python` 5 → 7, `actions/setup-node` 4 → 7.
- Tags e [Releases](https://github.com/gerivanc/TXT.MAG/releases) `v1.0.0` a `v1.0.4` publicadas no GitHub; os links de comparação deste changelog usam as tags.

## [1.0.3] - 2026-12-08

### Corrigido
- **Botões Limpar/Colar sem efeito no celular.** O Service Worker servia o `app.js` antigo do cache (cache primeiro), enquanto o HTML vinha novo da rede. A página mostrava os botões, mas o script não sabia tratá-los. Além disso, a instalação do SW lia os arquivos pelo cache HTTP do navegador (10 min no GitHub Pages) e podia gravar a versão antiga já no cache novo.
  - HTML, JS, CSS e manifest agora são **rede primeiro** (`cache: 'no-cache'`), com o cache só como reserva offline. Fontes e imagens continuam cache primeiro.
  - A instalação do SW busca cada arquivo com `cache: 'reload'`.
  - Registro com `updateViaCache: 'none'` e `reg.update()` a cada visita. Quando uma versão nova assume o controle, a página recarrega uma única vez.
  - Os arquivos de CSS/JS passam a ter versão na URL (`?v=1.0.3`).

## [1.0.2] - 2026-12-08

### Adicionado
- **Laboratório HUD:** botões **✕ Limpar** e **📋 Colar** ao lado do campo principal de cada aba (Raio-X, Assinar, Verificar, Sanear).
  - *Limpar* apaga o texto e também zera senhas, resultados e telemetria daquela aba, para nada sensível ficar na tela.
  - *Colar* substitui o conteúdo pelo da área de transferência, preservando os caracteres invisíveis, e já dispara o Raio-X. O botão só aparece onde o navegador oferece a API, e o navegador pede permissão.

## [1.0.1] - 2026-12-08

### Corrigido
- **Mobile:** a seção "Terminal · CLI Python" cortava o texto à direita; em telas até 900px o terminal agora quebra linhas (`pre-wrap`) com fonte ajustada, e a saída do `scan` ficou mais compacta.
- **Mobile:** barra superior compacta em telas até 520px (indicador ONLINE oculto) para o botão ⤓ APP sempre caber.

### Adicionado
- **Banner de instalação do PWA no celular**:
  - Chrome/Edge/Samsung Internet: botão "Instalar" que abre o prompt nativo (`beforeinstallprompt`).
  - iPhone/iPad (Safari): instruções "Compartilhar → Adicionar à Tela de Início", porque o iOS não tem prompt automático.
  - Outros navegadores móveis, ou enquanto o Chrome ainda não liberou o prompt: instruções pelo menu ⋮.
  - "Agora não" adia o banner por 7 dias, e ele nunca aparece com o app já instalado (`display-mode: standalone`).
- Capturas de tela no `manifest.webmanifest` (`form_factor` narrow/wide) para a janela de instalação ampliada do Android.
- `mobile-web-app-capable`; Service Worker com cache `txtmag-v1.0.1`, para os celulares receberem o CSS novo.

## [1.0.0] - 2026-12-07

### Adicionado
- **Formato MAG1**: payload binário em 4 caracteres de largura zero (2 bits/char), com magic `MG` e versão.
- **Assinatura HMAC-SHA256 amarrada ao conteúdo**: a tag cobre o `SHA-256` do texto visível canônico, então alterar o texto ou transplantar a marca invalida a verificação.
- **PBKDF2-HMAC-SHA256** com 600.000 iterações e salt de 16 bytes; senha mínima de 8 caracteres.
- **Cifragem opcional AES-256-GCM** da mensagem (cabeçalho como AAD).
- **Raio-X** (`scan`): largura zero, BOM, bidi/Trojan Source, Unicode Tags (decodifica ASCII smuggling), seletores de variação (decodifica emoji smuggling), controles C0/C1, soft hyphen, fillers e homóglifos latino × cirílico/grego.
- **Saneamento** com preservação de emojis legítimos (ZWJ/VS16) e modo `--strict`; correção opcional de homóglifos.
- CLI com `embed`, `verify` (alias `extract`), `scan` (arquivos/diretórios, `--json`, exit codes para CI) e `sanitize` (`--in-place`, stdin/stdout).
- Senha lida por prompt, `--pass-file` ou `TXTMAG_PASSPHRASE`, nunca por argumento.
- **HUD Web (PWA)** com abas Raio-X/Assinar/Verificar/Sanear, demo "duas frases idênticas", Service Worker offline, instalação, tema claro/escuro e o design system Neon Chamfer.
- Favicons (SVG, ICO, PNG 32/192/512, maskable, apple-touch) e imagem Open Graph.
- Testes Python + vetores compartilhados com o núcleo JavaScript (paridade byte a byte).
- CI (Python 3.8–3.13, Node 22, dogfood do próprio Raio-X), Dependabot e hook de `pre-commit`.

### Segurança (em relação ao protótipo)
- A "assinatura" deixou de ser só Base64: era forjável, removível e transplantável.
- Corrigido um **XSS**: o payload decodificado era inserido via `innerHTML`.
- Script inline e `onclick` foram removidos; agora há CSP estrita.
- Saneamento ampliado de 4 caracteres para todas as classes de invisíveis/perigosos.
- O `CNAME` estava inválido (tinha uma `/` no final).
- Saída do terminal com controles escapados (anti terminal-injection).

[Não lançado]: https://github.com/gerivanc/TXT.MAG/compare/v1.0.6...HEAD
[1.0.6]: https://github.com/gerivanc/TXT.MAG/compare/v1.0.5...v1.0.6
[1.0.5]: https://github.com/gerivanc/TXT.MAG/compare/v1.0.4...v1.0.5
[1.0.4]: https://github.com/gerivanc/TXT.MAG/compare/v1.0.3...v1.0.4
[1.0.3]: https://github.com/gerivanc/TXT.MAG/compare/v1.0.2...v1.0.3
[1.0.2]: https://github.com/gerivanc/TXT.MAG/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/gerivanc/TXT.MAG/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/gerivanc/TXT.MAG/releases/tag/v1.0.0
