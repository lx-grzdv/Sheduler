import { EVENTS, FEST_DATE, allSubIds, readSub, writeSub, removeSub, send, mskNow, toMin } from './_lib.js';

export default async function handler(req, res) {
  const auth = req.headers.authorization || '';
  if (auth !== `Bearer ${process.env.CRON_SECRET}` && req.query?.key !== process.env.CRON_SECRET) return res.status(401).end();
  const { day, min } = mskNow();
  if (day !== FEST_DATE) return res.json({ skipped: day });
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
  console.log(JSON.stringify({ tick: min, subs, pushed, cron: auth.startsWith('Bearer') }));
  res.json({ ok: true, now: min, subs, pushed });
}
