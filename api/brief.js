// Vercel serverless function: POST /api/brief
// Receives a project brief from /brief and emails it to Levi through Resend (https://resend.com).
// No npm packages: uses the built-in fetch of the Node runtime.
//
// Environment variables (Vercel > Project > Settings > Environment Variables):
//   RESEND_API_KEY  required. From resend.com > API Keys.
//   BRIEF_TO        optional. Where briefs go. Default levimurombo@gmail.com.
//   BRIEF_FROM      optional. A sender on a domain verified in Resend, e.g. "Levi Murombo <briefs@levimurombo.space>".
//                   Without it, mail is sent from onboarding@resend.dev, which Resend only delivers to the
//                   address that owns the Resend account, and the client copy is skipped.

const TO = process.env.BRIEF_TO || 'levimurombo@gmail.com';
const FROM = process.env.BRIEF_FROM || 'Project briefs <onboarding@resend.dev>';
const MAX_FILES = 30;
const MAX_B64 = 4400000;
const OK_TYPES = /^(image\/(jpeg|png|gif|webp|svg\+xml)|application\/pdf)$/;

function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function clip(s, n) { s = String(s == null ? '' : s); return s.length > n ? s.slice(0, n) : s; }
function linkify(s) {
  return esc(s).replace(/https?:\/\/[^\s<]+/g, (u) => '<a href="' + u + '" style="color:#8a5b00">' + u + '</a>').replace(/\n/g, '<br>');
}
function safeName(n, i) {
  const base = clip(String(n || 'file'), 80).replace(/[^\w.\- ]+/g, '_').trim() || 'file';
  return String(i + 1).padStart(2, '0') + '-' + base;
}

function buildHtml(meta, sections, files) {
  const rows = sections.map((s) => {
    const items = s.items.map((it) =>
      '<tr><td style="padding:8px 14px 8px 0;vertical-align:top;color:#6b665d;font-size:13px;width:38%">' + esc(it.label) +
      '</td><td style="padding:8px 0;vertical-align:top;font-size:14px;color:#14110a">' + linkify(it.value) + '</td></tr>').join('');
    return '<h2 style="margin:28px 0 6px;font:700 13px/1.2 Arial,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#8a5b00">' + esc(s.title) +
      '</h2><table role="presentation" cellpadding="0" cellspacing="0" style="width:100%;border-top:1px solid #e3ddd1">' + (items || '<tr><td style="padding:8px 0;color:#6b665d;font-size:13px">Nothing added</td></tr>') + '</table>';
  }).join('');
  const fl = files.length
    ? '<h2 style="margin:28px 0 6px;font:700 13px/1.2 Arial,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:#8a5b00">Attached files (' + files.length + ')</h2><ol style="margin:0;padding-left:20px;font-size:13px;color:#14110a">' +
      files.map((f) => '<li style="margin:4px 0"><b>' + esc(f.filename) + '</b> <span style="color:#6b665d">· ' + esc(f.where) + (f.caption ? ' · "' + esc(f.caption) + '"' : '') + '</span></li>').join('') + '</ol>'
    : '';
  const wa = meta.whatsapp ? ' · <a href="https://wa.me/' + esc(meta.whatsapp.replace(/[^\d]/g, '')) + '" style="color:#8a5b00">WhatsApp ' + esc(meta.whatsapp) + '</a>' : '';
  return '<div style="background:#f5f1e8;padding:24px 12px"><div style="max-width:640px;margin:0 auto;background:#fff;border-radius:12px;padding:28px 28px 32px;font-family:Arial,sans-serif">' +
    '<div style="font:700 12px/1 Arial,sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#8a5b00">New project brief</div>' +
    '<h1 style="margin:10px 0 4px;font:800 28px/1.1 Arial,sans-serif;color:#14110a">' + esc(meta.brand || meta.name) + '</h1>' +
    '<p style="margin:0;font-size:14px;color:#14110a">' + esc(meta.types.join(' + ')) + ' · from ' + esc(meta.name) +
    ' · <a href="mailto:' + esc(meta.email) + '" style="color:#8a5b00">' + esc(meta.email) + '</a>' + wa + '</p>' +
    '<p style="margin:10px 0 0;font-size:12px;color:#6b665d">Hit reply to answer the client directly.</p>' +
    rows + fl + '</div></div>';
}
function buildText(meta, sections, files) {
  return 'NEW PROJECT BRIEF\n' + (meta.brand || meta.name) + ' · ' + meta.types.join(' + ') + '\nFrom ' + meta.name + ' <' + meta.email + '>' + (meta.whatsapp ? ' · WhatsApp ' + meta.whatsapp : '') + '\n\n' +
    sections.map((s) => '== ' + s.title.toUpperCase() + ' ==\n' + s.items.map((it) => it.label + ': ' + it.value).join('\n')).join('\n\n') +
    (files.length ? '\n\n== ATTACHED FILES ==\n' + files.map((f) => f.filename + ' (' + f.where + (f.caption ? ', "' + f.caption + '"' : '') + ')').join('\n') : '');
}

async function sendMail(key, msg) {
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
    body: JSON.stringify(msg),
  });
  if (!r.ok) {
    const t = await r.text().catch(() => '');
    throw new Error('resend ' + r.status + ' ' + t.slice(0, 300));
  }
  return r.json().catch(() => ({}));
}

module.exports = async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return res.status(405).json({ ok: false, error: 'method' });
  }
  let b = req.body;
  if (typeof b === 'string') { try { b = JSON.parse(b); } catch (e) { b = null; } }
  if (!b || typeof b !== 'object') return res.status(400).json({ ok: false, error: 'bad_body' });

  // Spam traps: hidden field filled, or submitted faster than a person could. Pretend success.
  if (b.hp || (typeof b.ms === 'number' && b.ms < 4000)) return res.status(200).json({ ok: true });

  const m = b.meta || {};
  const meta = {
    name: clip(m.name, 120).trim(),
    email: clip(m.email, 200).trim(),
    whatsapp: clip(m.whatsapp, 40).trim(),
    brand: clip(m.brand, 160).trim(),
    types: Array.isArray(m.types) ? m.types.map((t) => clip(t, 20)).slice(0, 5) : [],
  };
  if (!meta.name || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(meta.email) || !meta.types.length) {
    return res.status(400).json({ ok: false, error: 'missing_fields' });
  }

  const sections = (Array.isArray(b.sections) ? b.sections : []).slice(0, 12).map((s) => ({
    title: clip(s && s.title, 60),
    items: (Array.isArray(s && s.items) ? s.items : []).slice(0, 60).map((it) => ({ label: clip(it && it.label, 160), value: clip(it && it.value, 4000) })),
  }));

  const raw = Array.isArray(b.files) ? b.files.slice(0, MAX_FILES) : [];
  let total = 0;
  const files = [];
  for (let i = 0; i < raw.length; i++) {
    const f = raw[i] || {};
    if (typeof f.data !== 'string' || !OK_TYPES.test(String(f.type || ''))) continue;
    total += f.data.length;
    if (total > MAX_B64) return res.status(413).json({ ok: false, error: 'too_large' });
    files.push({
      filename: safeName(f.name, files.length),
      content: f.data,
      where: clip(f.section, 40) + ' / ' + clip(f.field, 80),
      caption: clip(f.caption, 200),
    });
  }

  const key = process.env.RESEND_API_KEY;
  if (!key) {
    console.error('brief: RESEND_API_KEY is not set');
    return res.status(500).json({ ok: false, error: 'not_configured' });
  }

  const subject = clip('New brief: ' + (meta.brand || meta.name) + ' (' + meta.types.join(' + ') + ')', 150);
  try {
    await sendMail(key, {
      from: FROM,
      to: [TO],
      reply_to: meta.email,
      subject,
      html: buildHtml(meta, sections, files),
      text: buildText(meta, sections, files),
      attachments: files.map((f) => ({ filename: f.filename, content: f.content })),
    });
  } catch (e) {
    console.error('brief: send failed', e && e.message);
    return res.status(502).json({ ok: false, error: 'send_failed' });
  }

  // Client copy only when a verified sender domain is configured.
  if (process.env.BRIEF_FROM) {
    const first = meta.name.split(/\s+/)[0];
    try {
      await sendMail(key, {
        from: FROM,
        to: [meta.email],
        reply_to: TO,
        subject: 'Your project brief for ' + (meta.brand || 'your project'),
        text: 'Hi ' + first + ',\n\nThank you for your brief. I have received it and will reply within one working day with questions, a plan and a quote.\n\nHere is a copy of what you sent:\n\n' +
          buildText(meta, sections, files) + '\n\nLevison Murombo\nlevimurombo.space · +263 773 766 393',
      });
    } catch (e) {
      console.error('brief: client copy failed', e && e.message);
    }
  }

  return res.status(200).json({ ok: true });
};
