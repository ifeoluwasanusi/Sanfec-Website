/* Sanfec: customer account helper, phone bottom bar, quote-list sync.
   Account features only appear once the account database is connected (see api/[action].js). */
(function () {
  if (window.SF) return;
  var Q = 'sanfec_quote';
  var SF = (window.SF = { user: null, configured: false, last: null });
  var lq = function () { try { var a = JSON.parse(localStorage.getItem(Q) || '[]'); return Array.isArray(a) ? a : []; } catch (e) { return []; } };
  var sq = function (l) { try { localStorage.setItem(Q, JSON.stringify(l)); } catch (e) {} };
  SF.quote = lq; SF.setQuote = function (l) { sq(l); window.dispatchEvent(new Event('sf:changed')); };

  SF.api = function (action, body) {
    var opt = { credentials: 'same-origin', method: body === undefined ? 'GET' : 'POST' };
    if (body !== undefined) { opt.headers = { 'Content-Type': 'application/json' }; opt.body = JSON.stringify(body); }
    return fetch('/api/' + action, opt).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) { return { ok: r.ok, status: r.status, data: d }; });
    }).catch(function () { return { ok: false, status: 0, data: {} }; });
  };

  function merge() {
    var s = (SF.user && SF.user.quote) || [], l = lq();
    var m = s.concat(l.filter(function (x) { return s.indexOf(x) < 0; }));
    var changed = m.length !== l.length || m.some(function (x, i) { return x !== l[i]; });
    if (changed) { sq(m); window.dispatchEvent(new Event('sf:quote')); }
    SF.last = JSON.stringify(s);
    if (JSON.stringify(m) !== SF.last) SF.push(true);
  }
  var timer;
  SF.push = function (now) {
    if (!SF.user) return;
    clearTimeout(timer);
    timer = setTimeout(function () {
      var s = JSON.stringify(lq()); if (s === SF.last) return;
      SF.api('quote', { quote: lq() }).then(function (r) { if (r.ok) SF.last = s; });
    }, now ? 50 : 700);
  };
  SF.load = function () {
    return SF.api('me').then(function (r) {
      if (r.status === 200 && r.data && r.data.configured) { SF.configured = true; SF.user = r.data.user || null; }
      else { SF.configured = false; SF.user = null; }
      if (SF.user) merge();
      SF.render();
      return SF;
    });
  };
  SF.afterAuth = function (user) { SF.configured = true; SF.user = user || null; if (SF.user) merge(); SF.render(); };

  var ICON = {
    home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    shop: '<path d="M5 8h14l-1 12H6z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
    quote: '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h7"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    chat: '<path d="M21 12a8 8 0 0 1-11.5 7.2L3 21l1.8-6.2A8 8 0 1 1 21 12z"/>'
  };
  var svg = function (k) { return '<svg viewBox="0 0 24 24" aria-hidden="true" stroke-linecap="round" stroke-linejoin="round">' + ICON[k] + '</svg>'; };

  var css = document.createElement('style');
  css.textContent =
    '.sfbn{display:none}.sfacc,.sfacc2{display:inline-flex;align-items:center;gap:6px;font-weight:600;font-size:.9rem;white-space:nowrap}' +
    '.sfacc svg,.sfacc2 svg{width:20px;height:20px;stroke:currentColor;fill:none;stroke-width:1.8}.sfacc:hover,.sfacc2:hover{color:#c24d00}' +
    '@media(max-width:699px){.sfacc{display:none}body.sfpad .sfacc2{display:none}body.sfpad{padding-bottom:72px}body.sfpad .wa{display:none!important}' +
    '.sfbn{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:40;background:#fff;border-top:1px solid #e6e6e6;padding:6px 2px calc(6px + env(safe-area-inset-bottom,0px))}' +
    '.sfbn a{flex:1;display:flex;flex-direction:column;align-items:center;gap:3px;font-size:.68rem;font-weight:600;color:#444;position:relative;padding:4px 0;text-decoration:none}' +
    '.sfbn svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:1.8}.sfbn a[aria-current=page]{color:#c24d00}' +
    '.sfbn b{position:absolute;top:-3px;left:calc(50% + 6px);background:#ff6400;color:#0b0b0b;border-radius:99px;font-size:.6rem;min-width:16px;height:16px;display:grid;place-items:center;padding:0 4px}}';
  document.head.appendChild(css);

  function render() {
    document.querySelectorAll('.sfacc,.sfacc2,.sfbn').forEach(function (e) { e.remove(); });
    var p = location.pathname.replace(/\/$/, '') || '/';
    var first = SF.user ? String(SF.user.name || '').split(' ')[0] : '';
    var label = SF.user ? 'Hi, ' + first : 'Account';
    if (SF.configured) {
      var q = document.querySelector('header .w > a.b');            // shop home page header
      if (q) q.insertAdjacentHTML('beforebegin', '<a class="sfacc" href="/account">' + svg('user') + label + '</a>');
      var pill = document.querySelector('header .w > .pill');        // product / category pages header
      if (pill) pill.insertAdjacentHTML('beforebegin', '<a class="sfacc2" href="/account" aria-label="Account">' + svg('user') + '</a>');
    }
    if (document.querySelector('.bar')) return;                        // product pages keep their own Order bar
    var nav = document.createElement('nav'); nav.className = 'sfbn'; nav.setAttribute('aria-label', 'Quick links');
    var n = lq().length;
    var items = [
      ['/', 'Home', 'home', p === '/'], ['/#shop', 'Shop', 'shop', false],
      ['/#quote', 'Quote' , 'quote', false]
    ];
    var html = items.map(function (i) {
      return '<a href="' + i[0] + '"' + (i[3] ? ' aria-current="page"' : '') + '>' + svg(i[2]) + i[1] + (i[2] === 'quote' && n ? '<b class="sfn">' + n + '</b>' : '') + '</a>';
    }).join('');
    if (SF.configured) html += '<a href="/account"' + (p === '/account' ? ' aria-current="page"' : '') + '>' + svg('user') + (SF.user ? first : 'Account') + '</a>';
    html += '<a href="https://wa.me/2349068087130?text=' + encodeURIComponent('Hello Sanfec, I would like to ask about a product.') + '" target="_blank" rel="noopener">' + svg('chat') + 'WhatsApp</a>';
    nav.innerHTML = html; document.body.appendChild(nav); document.body.classList.add('sfpad');
  }
  SF.render = render;

  function badge() {
    var n = lq().length;
    document.querySelectorAll('.sfn').forEach(function (b) { if (n) b.textContent = n; else b.remove(); });
    if (n && document.querySelector('.sfbn') && !document.querySelector('.sfn')) render();
  }
  window.addEventListener('sf:changed', function () { badge(); SF.push(); });
  window.addEventListener('storage', function (e) { if (e.key === Q) badge(); });

  SF.ready = new Promise(function (res) {
    var go = function () { SF.render(); SF.load().then(res, res); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
  });
})();
