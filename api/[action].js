// Customer accounts for sanfec.com
// One serverless function. Data lives in an Upstash Redis database connected through Vercel (Storage tab).
// Until that database is connected every action answers 503 { configured:false } and the website hides the account features.
const crypto = require('crypto');

const KV_URL = () => process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL;
const KV_TOKEN = () => process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN;
const configured = () => !!(KV_URL() && KV_TOKEN());
const SESSION_SECONDS = 60 * 60 * 24 * 30;

async function kv(cmd) {
  const r = await fetch(KV_URL(), {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + KV_TOKEN(), 'Content-Type': 'application/json' },
    body: JSON.stringify(cmd),
  });
  const j = await r.json();
  if (j.error) throw new Error(j.error);
  return j.result;
}

const scrypt = (pw, salt) => new Promise((res, rej) =>
  crypto.scrypt(pw, salt, 64, { N: 16384, r: 8, p: 1 }, (e, k) => (e ? rej(e) : res(k))));
async function hashPw(pw) {
  const salt = crypto.randomBytes(16);
  const k = await scrypt(pw, salt);
  return 'scrypt$' + salt.toString('base64') + '$' + k.toString('base64');
}
async function checkPw(pw, stored) {
  const [, s, h] = String(stored).split('$');
  const k = await scrypt(pw, Buffer.from(s, 'base64'));
  const hb = Buffer.from(h, 'base64');
  return k.length === hb.length && crypto.timingSafeEqual(k, hb);
}
let dummyHash;
const dummyCheck = async (pw) => { dummyHash = dummyHash || (await hashPw('not-a-real-password')); await checkPw(pw, dummyHash); };

const sha = (t) => crypto.createHash('sha256').update(t).digest('hex');
const clean = (v, max) => String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f]/g, ' ').trim().slice(0, max);
const isEmail = (e) => e.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(e);
const digits = (p) => String(p || '').replace(/\D/g, '');

function parseCookies(req) {
  const out = {};
  String(req.headers.cookie || '').split(';').forEach((c) => {
    const i = c.indexOf('=');
    if (i > 0) out[c.slice(0, i).trim()] = decodeURIComponent(c.slice(i + 1).trim());
  });
  return out;
}
const isLocal = (req) => /^(127\.0\.0\.1|localhost)/.test(String(req.headers.host || ''));
function setSession(req, res, token, maxAge) {
  const flags = 'Path=/; HttpOnly; SameSite=Lax; Max-Age=' + maxAge + (isLocal(req) ? '' : '; Secure');
  res.setHeader('Set-Cookie', 'sf_session=' + (token || '') + '; ' + flags);
}
const ip = (req) => String(req.headers['x-forwarded-for'] || '').split(',')[0].trim() || (req.socket && req.socket.remoteAddress) || '?';

async function limit(key, max, secs) {
  const n = await kv(['INCR', key]);
  if (n === 1) await kv(['EXPIRE', key, secs]);
  return n <= max;
}

const publicUser = (u) => ({ name: u.name, phone: u.phone, email: u.email, address: u.address || '', quote: u.quote || [] });
const getUser = async (email) => { const raw = await kv(['GET', 'user:' + email]); return raw ? JSON.parse(raw) : null; };
const putUser = (u) => kv(['SET', 'user:' + u.email, JSON.stringify(u)]);

async function currentUser(req) {
  const t = parseCookies(req).sf_session;
  if (!t) return null;
  const raw = await kv(['GET', 'sess:' + sha(t)]);
  if (!raw) return null;
  const s = JSON.parse(raw);
  const u = await getUser(s.e);
  if (!u || u.sv !== s.sv) return null;
  return u;
}
async function startSession(req, res, u) {
  const t = crypto.randomBytes(32).toString('base64url');
  await kv(['SET', 'sess:' + sha(t), JSON.stringify({ e: u.email, sv: u.sv }), 'EX', SESSION_SECONDS]);
  setSession(req, res, t, SESSION_SECONDS);
}

function body(req) {
  let b = req.body;
  if (typeof b === 'string') { try { b = JSON.parse(b); } catch (e) { b = {}; } }
  return b && typeof b === 'object' ? b : {};
}
const send = (res, status, data) => { res.status(status).json(data); };

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  const action = String((req.query && req.query.action) || '').toLowerCase();

  if (!configured()) return send(res, 503, { configured: false });

  try {
    // simple cross-site protection: a browser POST must come from this same site
    if (req.method !== 'GET') {
      const origin = req.headers.origin;
      if (origin) { let h = ''; try { h = new URL(origin).host; } catch (e) {} if (h !== req.headers.host) return send(res, 403, { error: 'Not allowed.' }); }
    }

    if (action === 'me' && req.method === 'GET') {
      const u = await currentUser(req);
      return send(res, 200, { configured: true, user: u ? publicUser(u) : null });
    }
    if (req.method !== 'POST') return send(res, 405, { error: 'Method not allowed.' });
    const b = body(req);

    if (action === 'register') {
      if (!(await limit('rl:reg:' + ip(req), 6, 3600))) return send(res, 429, { error: 'Too many attempts. Please try again later.' });
      const name = clean(b.name, 80), email = clean(b.email, 254).toLowerCase(), phone = clean(b.phone, 20), pw = String(b.password || '');
      if (name.length < 2) return send(res, 400, { error: 'Please enter your full name.' });
      if (!isEmail(email)) return send(res, 400, { error: 'Please enter a valid email address.' });
      if (digits(phone).length < 10 || digits(phone).length > 15) return send(res, 400, { error: 'Please enter a valid phone number.' });
      if (pw.length < 8 || pw.length > 128) return send(res, 400, { error: 'Your password must be 8 to 128 characters.' });
      if (b.consent !== true) return send(res, 400, { error: 'Please agree to the privacy notice to create an account.' });
      const u = { id: crypto.randomUUID(), name, email, phone, address: '', quote: [], hash: await hashPw(pw), sv: 1, created: new Date().toISOString() };
      const ok = await kv(['SET', 'user:' + email, JSON.stringify(u), 'NX']);
      if (!ok) return send(res, 409, { error: 'An account with this email already exists. Please sign in.' });
      await startSession(req, res, u);
      return send(res, 200, { configured: true, user: publicUser(u) });
    }

    if (action === 'login') {
      const email = clean(b.email, 254).toLowerCase(), pw = String(b.password || '');
      const okIp = await limit('rl:login:' + ip(req), 20, 900), okMail = await limit('rl:loginE:' + email, 10, 900);
      if (!okIp || !okMail) return send(res, 429, { error: 'Too many attempts. Please wait 15 minutes and try again.' });
      const u = isEmail(email) ? await getUser(email) : null;
      if (!u) { await dummyCheck(pw); return send(res, 401, { error: 'Wrong email or password.' }); }
      if (!(await checkPw(pw, u.hash))) return send(res, 401, { error: 'Wrong email or password.' });
      await startSession(req, res, u);
      return send(res, 200, { configured: true, user: publicUser(u) });
    }

    if (action === 'logout') {
      const t = parseCookies(req).sf_session;
      if (t) await kv(['DEL', 'sess:' + sha(t)]);
      setSession(req, res, '', 0);
      return send(res, 200, { ok: true });
    }

    if (action === 'staffreset') {
      const admin = process.env.ADMIN_TOKEN || '';
      if (!(await limit('rl:staff:' + ip(req), 10, 3600))) return send(res, 429, { error: 'Too many attempts.' });
      const given = String(b.token || '');
      const a = Buffer.from(sha(given)), c = Buffer.from(sha(admin));
      if (admin.length < 16 || !crypto.timingSafeEqual(a, c)) return send(res, 401, { error: 'Wrong admin code.' });
      const email = clean(b.email, 254).toLowerCase();
      const u = isEmail(email) ? await getUser(email) : null;
      if (!u) return send(res, 404, { error: 'No account with that email.' });
      const alphabet = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789';
      let temp = ''; for (let i = 0; i < 10; i++) temp += alphabet[crypto.randomInt(alphabet.length)];
      u.hash = await hashPw(temp); u.sv = (u.sv || 1) + 1;
      await putUser(u);
      return send(res, 200, { ok: true, temporaryPassword: temp });
    }

    // everything below needs a signed-in customer
    const u = await currentUser(req);
    if (!u) return send(res, 401, { error: 'Please sign in.' });

    if (action === 'profile') {
      const name = clean(b.name, 80), phone = clean(b.phone, 20), address = clean(b.address, 300);
      if (name.length < 2) return send(res, 400, { error: 'Please enter your full name.' });
      if (digits(phone).length < 10 || digits(phone).length > 15) return send(res, 400, { error: 'Please enter a valid phone number.' });
      u.name = name; u.phone = phone; u.address = address; await putUser(u);
      return send(res, 200, { configured: true, user: publicUser(u) });
    }
    if (action === 'quote') {
      const list = Array.isArray(b.quote) ? b.quote : [];
      const seen = new Set(); const out = [];
      for (const x of list) { const n = clean(x, 120); if (n && !seen.has(n)) { seen.add(n); out.push(n); } if (out.length >= 60) break; }
      u.quote = out; await putUser(u);
      return send(res, 200, { ok: true, quote: out });
    }
    if (action === 'password') {
      const pw = String(b.newPassword || '');
      if (!(await checkPw(String(b.currentPassword || ''), u.hash))) return send(res, 401, { error: 'Your current password is wrong.' });
      if (pw.length < 8 || pw.length > 128) return send(res, 400, { error: 'Your new password must be 8 to 128 characters.' });
      u.hash = await hashPw(pw); u.sv = (u.sv || 1) + 1; await putUser(u);
      await startSession(req, res, u);
      return send(res, 200, { ok: true });
    }
    if (action === 'delete') {
      if (!(await checkPw(String(b.password || ''), u.hash))) return send(res, 401, { error: 'Your password is wrong.' });
      await kv(['DEL', 'user:' + u.email]);
      setSession(req, res, '', 0);
      return send(res, 200, { ok: true });
    }
    return send(res, 404, { error: 'Unknown action.' });
  } catch (e) {
    console.error('account api error', e && e.message);
    return send(res, 500, { error: 'Something went wrong. Please try again.' });
  }
};
