/* TXT.MAG · preferências de exibição (mesmas chaves do gerivan.me / STRUCTURA).
   Roda no <head> antes da primeira pintura. Guardado só neste navegador. */
(function () {
  var d = document.documentElement;
  var g = function (k) { try { return localStorage.getItem('gm-' + k); } catch (e) { return null; } };
  var mq = function (q) { return !!(window.matchMedia && window.matchMedia(q).matches); };
  var theme = g('theme'); if (theme !== 'light' && theme !== 'dark') theme = mq('(prefers-color-scheme: light)') ? 'light' : 'dark';
  var motion = g('motion'); if (motion !== 'on' && motion !== 'off') motion = mq('(prefers-reduced-motion: reduce)') ? 'off' : 'on';
  d.setAttribute('data-theme', theme); d.setAttribute('data-motion', motion);
  d.className = d.className.replace(/\bno-js\b/, 'js');
  if (theme === 'light') { var tc = document.querySelector('meta[name="theme-color"]'); if (tc) tc.setAttribute('content', '#eef5f8'); }
})();
