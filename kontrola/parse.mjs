import ICAL from 'ical.js';
import fs from 'fs';
const c = new ICAL.Component(ICAL.parse(fs.readFileSync(0, 'utf8')));
const o = {};
for (const e of c.getAllSubcomponents('vevent')) {
  const t = e.getFirstSubcomponent('valarm').getFirstProperty('trigger');
  const v = t.getFirstValue();
  o[e.getFirstPropertyValue('uid')] = `${t.type}:${v.toSeconds ? v.toSeconds() : v}`;
}
console.log(JSON.stringify(o));
