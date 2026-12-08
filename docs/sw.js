/* TXT.MAG · Service Worker — app shell offline sem servir código velho.
   - HTML, JS, CSS e manifest: REDE PRIMEIRO (revalidando com o servidor) e cache
     só como reserva offline. Assim a página nova nunca roda com um app.js antigo.
   - Fontes e imagens: cache primeiro (não mudam entre versões).
   - Na instalação, cada arquivo é buscado com cache:'reload' (ignora o cache HTTP
     do navegador, que no GitHub Pages dura 10 min e podia gravar a versão antiga).
   Não intercepta outras origens e não guarda dados do usuário. */
const VERSION = 'txtmag-v1.0.3';
const SHELL = [
  './',
  'index.html',
  '404.html',
  'manifest.webmanifest',
  'favicon.ico',
  'assets/css/txtmag.css',
  'assets/js/prefs.js',
  'assets/js/app.js',
  'assets/js/mag-core.js',
  'assets/icons/favicon.svg',
  'assets/icons/icon-192.png',
  'assets/icons/icon-512.png',
  'assets/icons/icon-maskable-512.png',
  'assets/icons/apple-touch-icon.png',
  'fonts/orbitron-latin-700-normal.woff2',
  'fonts/orbitron-latin-900-normal.woff2',
  'fonts/atkinson-hyperlegible-latin-400-normal.woff2',
  'fonts/atkinson-hyperlegible-latin-700-normal.woff2',
  'fonts/jetbrains-mono-latin-400-normal.woff2',
  'fonts/jetbrains-mono-latin-700-normal.woff2',
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(VERSION)
      .then((c) => c.addAll(SHELL.map((u) => new Request(u, { cache: 'reload' }))))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

const fromCache = (req) => caches.open(VERSION).then((c) => c.match(req, { ignoreSearch: true }));
const save = (key, res) => { if (res && res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(key, copy)); } return res; };
const isCode = (req, url) => req.mode === 'navigate' || ['document', 'script', 'style', 'manifest'].includes(req.destination) ||
  /\.(?:html|js|mjs|css|webmanifest)$/.test(url.pathname) || url.pathname.endsWith('/');

self.addEventListener('fetch', (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;

  if (isCode(req, url)) {
    const key = req.mode === 'navigate' ? 'index.html' : req;
    e.respondWith(
      // pedido de navegação não aceita RequestInit: busca pela URL
      fetch(req.mode === 'navigate' ? url.href : req, { cache: 'no-cache' })
        .then((res) => save(key, res))
        .catch(() => fromCache(key).then((hit) => hit || fromCache('index.html'))),
    );
    return;
  }
  e.respondWith(fromCache(req).then((hit) => hit || fetch(req).then((res) => save(req, res))));
});
