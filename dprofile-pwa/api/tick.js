import { waitUntil } from '@vercel/functions';
import { EVENTS, FEST_DATE, allSubIds, readSub, writeSub, removeSub, send, mskNow, toMin, claimMinute, kick } from './_lib.js';

const END = 21 * 60;           // после 21:00 цепочка останавливается
export default async function handler(req, res) {
  const auth = req.headers.authorization || '';
  if (auth !== `Bearer ${process.env.CRON_SECRET}` && req.query?.key !== process.env.CRON_SECRET) return res.status(401).end();
  const { day, min } = mskNow();
  if (day !== FEST_DATE || min > END) return res.json({ skipped: day, min });
  if (!(await claimMinute(min))) return res.json({ dup: true, min });

  let pushed = 0, subs = 0;
  for (const id of await allSubIds()) {
    const s = await readSub(id); if (!s) continue; subs++;
    const due = s.picks.filter(p => !s.sent.includes(p)).map(p => ({ p, e: EVENTS[p], d: toMin(EVENTS[p].s) - min }))
      .filter(x => x.d <= s.lead && x.d >= -3).sort((a, b) => a.d - b.d);
    if (!due.length) continue;
    let gone = false;
    for (const x of due) {
      const r = await send(s.sub, { title: x.d > 0 ? `Через ${x.d} мин · ${x.e.s}` : `Начинается · ${x.e.s}`, body: `${x.e.t}\n${x.e.p}`, tag: x.p, url: '/#plan' });
      if (r === 'gone') { gone = true; break; }
      s.sent.push(x.p); pushed++;
    }
    if (gone) await removeSub(id); else await writeSub(id, s);
  }
  console.log(JSON.stringify({ tick: min, subs, pushed }));

  // следующий шаг цепочки — в начале следующей минуты
  const msToNext = 60000 - (Date.now() % 60000) + 1500;
  waitUntil(new Promise(r => setTimeout(r, msToNext)).then(() => kick(req.headers.host)));
  res.json({ ok: true, now: min, subs, pushed, next_in_ms: msToNext });
}
