import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
const EVENTS = JSON.parse(readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '_events.json'), 'utf8'));
const t = (hm) => { const [h, m] = hm.split(':').map(Number); const u = h * 60 + m - 180; return '20261205T' + String(Math.floor(u / 60)).padStart(2, '0') + String(u % 60).padStart(2, '0') + '00Z'; };
const esc = s => String(s).replace(/\\/g, '\\\\').replace(/\n/g, '\\n').replace(/[,;]/g, m => '\\' + m);
export default function handler(req, res) {
  const ids = String(req.query.ids || '').split(',').filter(id => EVENTS[id]).slice(0, 80);
  const lead = [5, 10, 15].includes(+req.query.lead) ? +req.query.lead : 10;
  if (!ids.length) return res.status(400).send('no events');
  const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');
  const L = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//dpfa-plan//RU', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:Dprofile Fest 2026'];
  for (const id of ids) {
    const e = EVENTS[id];
    L.push('BEGIN:VEVENT', `UID:${id}@dpfa-plan`, `DTSTAMP:${stamp}`, `DTSTART:${t(e.s)}`, `DTEND:${t(e.e || e.s)}`,
      `SUMMARY:${esc(e.t)}`, `LOCATION:${esc(e.p + ', ЦДП, Покровка, 47, Москва')}`,
      `DESCRIPTION:${esc([e.v, e.sp].filter(Boolean).join('\n'))}`, `URL:https://dpfa-plan.vercel.app/#plan`,
      'BEGIN:VALARM', 'ACTION:DISPLAY', `DESCRIPTION:${esc(e.t)}`, `TRIGGER:-PT${lead}M`, 'END:VALARM', 'END:VEVENT');
  }
  L.push('END:VCALENDAR');
  res.setHeader('Content-Type', 'text/calendar; charset=utf-8');
  res.setHeader('Content-Disposition', `inline; filename="dprofile-fest.ics"`);
  res.setHeader('Cache-Control', 'no-store');
  res.send(L.join('\r\n'));
}
