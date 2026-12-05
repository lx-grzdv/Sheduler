import webpush from 'web-push';
import { put, get, del, list } from '@vercel/blob';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
export const EVENTS = JSON.parse(readFileSync(path.join(here, '_events.json'), 'utf8'));
export const FEST_DATE = '2026-12-05';

webpush.setVapidDetails('https://dpfa-plan.vercel.app', process.env.VAPID_PUBLIC_KEY, process.env.VAPID_PRIVATE_KEY);
export { webpush };

const key = id => `subs/${id}.json`;
export async function readSub(id) {
  const r = await get(key(id), { access: 'private', useCache: false });
  if (!r || r.statusCode !== 200) return null;
  return JSON.parse(await new Response(r.stream).text());
}
export const writeSub = (id, data) => put(key(id), JSON.stringify(data), {
  access: 'private', addRandomSuffix: false, allowOverwrite: true, contentType: 'application/json', cacheControlMaxAge: 60 });
export const removeSub = id => del(key(id));
export async function allSubIds() {
  const out = []; let cursor;
  do { const r = await list({ prefix: 'subs/', cursor, limit: 1000 }); r.blobs.forEach(b => out.push(b.pathname.slice(5, -5))); cursor = r.hasMore ? r.cursor : undefined; } while (cursor);
  return out;
}
export function mskNow() {
  const d = new Date(Date.now() + 3 * 3600e3);
  const day = d.toISOString().slice(0, 10);
  return { day, min: d.getUTCHours() * 60 + d.getUTCMinutes() };
}
export const toMin = t => { const [h, m] = t.split(':').map(Number); return h * 60 + m; };
export async function send(sub, payload) {
  try { await webpush.sendNotification(sub, JSON.stringify(payload), { TTL: 600, urgency: 'high' }); return 'ok'; }
  catch (e) { return (e.statusCode === 404 || e.statusCode === 410) ? 'gone' : 'error'; }
}
export async function body(req) {
  if (req.body && typeof req.body === 'object') return req.body;
  let s = ''; for await (const c of req) s += c; return s ? JSON.parse(s) : {};
}

/* цикл «раз в минуту»: блокировка по минуте, чтобы не плодить параллельные цепочки */
const LOCK = 'meta/loop.json';
export async function claimMinute(min) {
  try {
    const r = await get(LOCK, { access: 'private', useCache: false });
    if (r && r.statusCode === 200) {
      const cur = JSON.parse(await new Response(r.stream).text());
      if (cur.last >= min) return false;
      await put(LOCK, JSON.stringify({ last: min, at: Date.now() }), { access: 'private', addRandomSuffix: false, ifMatch: r.blob.etag, contentType: 'application/json' });
    } else {
      await put(LOCK, JSON.stringify({ last: min, at: Date.now() }), { access: 'private', addRandomSuffix: false, allowOverwrite: false, contentType: 'application/json' });
    }
    return true;
  } catch (e) { return false; }
}
export const kick = () => fetch(`https://dpfa-plan.vercel.app/api/tick?key=${encodeURIComponent(process.env.CRON_SECRET)}`, { signal: AbortSignal.timeout(8000) }).catch(() => {});
