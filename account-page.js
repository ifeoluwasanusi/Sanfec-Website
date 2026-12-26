/* Logic for /account */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var WA = '2349068087130';
  function msg(el, text, ok) { el.textContent = text || ''; el.className = 'msg' + (ok ? ' good' : ''); el.hidden = !text; }
  function busy(btn, on, label) { btn.disabled = on; if (label) btn.textContent = on ? 'Please wait…' : label; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  function show() {
    $('sf-off').hidden = SF.configured;
    $('sf-out').hidden = !SF.configured || !!SF.user;
    $('sf-in').hidden = !SF.user;
    if (SF.user) fill();
  }
  function fill() {
    var u = SF.user;
    $('hello').textContent = 'Hello, ' + String(u.name).split(' ')[0];
    $('p-name').value = u.name; $('p-phone').value = u.phone; $('p-addr').value = u.address || '';
    $('p-email').textContent = u.email;
    quoteList();
  }
  function quoteList() {
    var l = SF.quote(), ul = $('q-list');
    $('q-empty').hidden = l.length > 0; $('q-send').hidden = l.length === 0; ul.innerHTML = '';
    l.forEach(function (n, i) {
      var li = document.createElement('li');
      li.innerHTML = '<span>' + esc(n) + '</span><button type="button" class="lnk" data-i="' + i + '" aria-label="Remove ' + esc(n) + '">Remove</button>';
      ul.appendChild(li);
    });
  }
  window.addEventListener('sf:quote', function () { if (SF.user) quoteList(); });

  document.addEventListener('DOMContentLoaded', function () {
    SF.ready.then(show);

    // tabs
    var tabs = document.querySelectorAll('[data-tab]');
    tabs.forEach(function (t) {
      t.addEventListener('click', function () {
        tabs.forEach(function (x) { x.setAttribute('aria-pressed', x === t); });
        $('f-login').hidden = t.dataset.tab !== 'login'; $('f-reg').hidden = t.dataset.tab !== 'reg';
      });
    });

    $('f-reg').addEventListener('submit', function (e) {
      e.preventDefault(); var b = $('reg-btn'), m = $('reg-msg'); msg(m, '');
      busy(b, true, 'Create account');
      SF.api('register', { name: $('r-name').value, phone: $('r-phone').value, email: $('r-email').value, password: $('r-pass').value, consent: $('r-consent').checked }).then(function (r) {
        busy(b, false, 'Create account');
        if (r.ok) { SF.afterAuth(r.data.user); show(); } else msg(m, r.data.error || 'Could not create the account. Please try again.');
      });
    });
    $('f-login').addEventListener('submit', function (e) {
      e.preventDefault(); var b = $('login-btn'), m = $('login-msg'); msg(m, '');
      busy(b, true, 'Sign in');
      SF.api('login', { email: $('l-email').value, password: $('l-pass').value }).then(function (r) {
        busy(b, false, 'Sign in');
        if (r.ok) { SF.afterAuth(r.data.user); show(); } else msg(m, r.data.error || 'Could not sign in. Please try again.');
      });
    });
    $('forgot').addEventListener('click', function (e) {
      var em = $('l-email').value.trim();
      e.currentTarget.href = 'https://wa.me/' + WA + '?text=' + encodeURIComponent('Hello Sanfec, I forgot my password for my website account.' + (em ? '\nMy email: ' + em : ''));
    });

    $('f-prof').addEventListener('submit', function (e) {
      e.preventDefault(); var b = $('prof-btn'), m = $('prof-msg'); msg(m, '');
      busy(b, true, 'Save details');
      SF.api('profile', { name: $('p-name').value, phone: $('p-phone').value, address: $('p-addr').value }).then(function (r) {
        busy(b, false, 'Save details');
        if (r.ok) { SF.user = r.data.user; SF.render(); fill(); msg(m, 'Saved.', true); } else msg(m, r.data.error || 'Could not save. Please try again.');
      });
    });
    $('q-list').addEventListener('click', function (e) {
      var b = e.target.closest('button[data-i]'); if (!b) return;
      var l = SF.quote(); l.splice(+b.dataset.i, 1); SF.setQuote(l); quoteList();
    });
    $('q-send').addEventListener('click', function () {
      var u = SF.user, l = SF.quote();
      var t = 'Hello Sanfec, I would like a quote for:\n' + l.map(function (n, i) { return (i + 1) + '. ' + n; }).join('\n') + '\n\nName: ' + u.name + '\nPhone: ' + u.phone + (u.address ? '\nDelivery address: ' + u.address : '');
      window.open('https://wa.me/' + WA + '?text=' + encodeURIComponent(t), '_blank', 'noopener');
    });
    $('f-pass').addEventListener('submit', function (e) {
      e.preventDefault(); var b = $('pass-btn'), m = $('pass-msg'); msg(m, '');
      busy(b, true, 'Change password');
      SF.api('password', { currentPassword: $('c-old').value, newPassword: $('c-new').value }).then(function (r) {
        busy(b, false, 'Change password');
        if (r.ok) { $('c-old').value = ''; $('c-new').value = ''; msg(m, 'Your password has been changed.', true); } else msg(m, r.data.error || 'Could not change the password.');
      });
    });
    $('out-btn').addEventListener('click', function () {
      SF.api('logout', {}).then(function () { SF.user = null; SF.render(); show(); });
    });
    $('del-open').addEventListener('click', function () { $('del-box').hidden = false; $('del-open').hidden = true; });
    $('f-del').addEventListener('submit', function (e) {
      e.preventDefault(); var b = $('del-btn'), m = $('del-msg'); msg(m, '');
      busy(b, true, 'Yes, delete my account');
      SF.api('delete', { password: $('d-pass').value }).then(function (r) {
        busy(b, false, 'Yes, delete my account');
        if (r.ok) { SF.user = null; $('d-pass').value = ''; $('del-box').hidden = true; $('del-open').hidden = false; SF.render(); show(); }
        else msg(m, r.data.error || 'Could not delete the account.');
      });
    });
    document.querySelectorAll('[data-eye]').forEach(function (b) {
      b.addEventListener('click', function () { var i = $(b.dataset.eye); i.type = i.type === 'password' ? 'text' : 'password'; b.textContent = i.type === 'password' ? 'Show' : 'Hide'; });
    });
  });
})();
