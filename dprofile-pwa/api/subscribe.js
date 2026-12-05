import { waitUntil } from '@vercel/functions';
import { EVENTS, readSub, writeSub, removeSub, send, body, kick } from './_lib.js';

const ID = /^[a-z0-9-]{16,64}$/;
export default async function handler(req, res) {
  try {
    const b = await body(req);
    if (!ID.test(String(b.id || ''))) return res.status(400).json({ error: 'bad id' });
    if (req.method === 'DELETE') { await removeSub(b.id); return res.json({ ok: true }); }
    if (req.method !== 'POST') return res.status(405).end();
    const sub = b.sub;
    if (!sub || typeof sub.endpoint !== 'string' || !sub.endpoint.startsWith('https://') || !sub.keys?.p256dh || !sub.keys?.auth)
      return res.status(400).json({ error: 'bad subscription' });
    const picks = (Array.isArray(b.picks) ? b.picks : []).filter(id => EVENTS[id]).slice(0, 80);
    const lead = [5, 10, 15].includes(b.lead) ? b.lead : 10;
    const prev = await readSub(b.id);
    const sent = (prev?.sent || []).filter(x => picks.includes(x));
    await writeSub(b.id, { sub: { endpoint: sub.endpoint, keys: { p256dh: sub.keys.p256dh, auth: sub.keys.auth } }, picks, lead, sent, updated: Date.now() });
    let test = null;
    if (b.test) test = await send(sub, { title: 'Уведомления включены', body: `Напомню за ${lead} мин до каждого события из «Моего плана».`, tag: 'test' });
    waitUntil(kick(req.headers.host));   // будим цепочку напоминаний, если она уснула
    res.json({ ok: true, picks: picks.length, test });
  } catch (e) { res.status(500).json({ error: 'server' }); }
}
