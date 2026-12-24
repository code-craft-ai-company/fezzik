// Writes intl_data.lphc: what Intl needs to know of each language, asked of the Intl of node (ICU, whose data is Unicode's CLDR).
// Usage: node packages/fezzik/js/tools/intl_data.mjs > packages/fezzik/js/intl_data.lphc
// A row for each locale; its fields are parted by "|", the items of a field by ";". A row that begins with "<de" has "=" for each field that is
// as in the row "de". The order of the fields is that of `locale` below and of the constants in intl_locale.lphc.
// In patterns: %E %e weekday long, short; %y %Y year, its last two digits; %B %b %L %l month long, short, standing alone long, short;
// %m %N month in digits, with a zero; %d %D day; %h %H hour; %M minute; %S second; %a before or after noon; %G era; %1 %2 date and time;
// %n number; %c currency; %p percent sign; %- minus sign.
const PARENT = {}, LOCALES = [];
for (const s of ('en en-GB en-AU en-CA en-IN en-IE en-NZ en-ZA de de-AT de-CH fr fr-BE fr-CA fr-CH es es-MX es-AR es-CL es-CO es-US pt pt-PT it it-CH nl nl-BE ' +
  'pl ru uk cs sk sv da nb fi hu ro bg hr el tr he ar ar-EG ar-SA ar-AE fa fa@gregory hi bn id vi th th@gregory ja ko zh zh-TW zh-HK').split(' ')) {
  LOCALES.push(s);
  const base = s.split(/[-@]/)[0];
  if (base !== s) PARENT[s] = s === 'zh-HK' ? 'zh-TW' : base;
}
const CURRENCIES = 'USD EUR GBP JPY CNY KRW INR BRL RUB TRY PLN CZK SEK NOK DKK HUF CHF CAD AUD MXN ILS THB VND UAH RON BGN IDR TWD HKD NZD ZAR SGD PHP'.split(' ');
const UTC = 'UTC';
const bad = (l, what) => { console.error(l, what); };
const find = (ps, t) => ps.find(p => p.type === t)?.value ?? '';
const DAY = 86400000;

function locale(name) {
  const [l, forced] = name.split('@');
  const calendar = forced ?? (l === 'fa' ? 'persian' : l === 'th' ? 'buddhist' : 'gregory');
  const all = { timeZone: UTC, calendar, numberingSystem: 'latn' };
  const date = (o, d) => new Intl.DateTimeFormat(l, { ...all, ...o }).formatToParts(d);
  // The day `d` of month `m` in this calendar.
  const inside = new Intl.DateTimeFormat('en', { timeZone: UTC, calendar, numberingSystem: 'latn', month: 'numeric', day: 'numeric' });
  const at = (m, d) => {
    for (let t = Date.UTC(2024, 3, 1, 7, 8, 9); ; t += DAY) {
      const ps = inside.formatToParts(t);
      if (+find(ps, 'month') === m && +find(ps, 'day') === d) return new Date(t);
    }
  };
  const F = [];
  const put = a => {
    for (const s of a) if (/[|;"\\]/.test(s)) bad(l, 'a sign that parts: ' + s);
    F.push(a.join(';'));
  };
  const months = o => [...Array(12)].map((_, m) => find(date(o, at(m + 1, 15)), 'month'));
  const ML = months({ month: 'long', day: 'numeric' }), MS = months({ month: 'short', day: 'numeric' });
  // Greek has the standing form only before a year.
  const alone = months({ month: 'long' }), SL = '' + alone === '' + ML ? months({ month: 'long', year: 'numeric' }) : alone, SS = months({ month: 'short' });
  put(ML); put(MS);
  put('' + SL === '' + ML ? [] : SL); put('' + SS === '' + MS ? [] : SS); put(months({ month: 'narrow' }));
  const days = weekday => [...Array(7)].map((_, i) => find(date({ weekday }, new Date(Date.UTC(2024, 8, 1 + i))), 'weekday'));
  const WL = days('long'), WS = days('short');
  put(WL); put(WS); put(days('narrow'));
  put([1, 13].map(h => find(date({ hour: 'numeric', hour12: true }, new Date(Date.UTC(2024, 1, 1, h))), 'dayPeriod').replaceAll('\u202f', ' ')));
  put(['long', 'short'].flatMap(era => [-1000, 2024].map(y => {
    const d = new Date(Date.UTC(2024, 5, 1)); d.setUTCFullYear(y);
    return find(date({ year: 'numeric', era }, d), 'era');
  })));

  // A month below 10 whose names differ where they stand alone, if there is one.
  const apart = [...Array(9).keys()].reverse(), differ = m => (ML[m] !== SL[m]) + (MS[m] !== SS[m]);
  const Q = apart.reduce((best, m) => differ(m) > differ(best) ? m : best), D = at(Q + 1, 5), W = D.getUTCDay();
  const pattern = o => date(o, D).map(p => {
    const v = p.value;
    switch (p.type) {
      case 'weekday': if (v === WS[W] + '.') return '%e.'; if (v !== WL[W] && v !== WS[W]) bad(l, 'weekday ' + v); return v === WS[W] ? '%e' : '%E';
      case 'year': return v.length === 2 ? '%Y' : '%y';
      case 'day': return v === '05' ? '%D' : '%d';
      case 'month': {
        const i = ['0' + (Q + 1), String(Q + 1), ML[Q], MS[Q], SL[Q], SS[Q]].indexOf(v);
        if (i < 0) bad(l, 'month ' + v);
        return ['%N', '%m', '%B', '%b', '%L', '%l'][i];
      }
      case 'hour': return v.length === 2 ? '%H' : '%h';
      case 'minute': return '%M';
      case 'second': return '%S';
      case 'dayPeriod': return '%a';
      case 'era': return '%G';
      // As V8 has it: a plain space before AM, which pages take apart.
      default: return v.replaceAll('\u202f', ' ');
    }
  }).join('');
  const n = 'numeric', s = 'short', L = 'long', P = [];
  for (const dateStyle of ['full', L, 'medium', s]) P.push(pattern({ dateStyle }));
  for (const month of [n, s, L]) for (const o of [{}, { day: n }, { year: n }, { year: n, day: n }, { weekday: s, day: n }, { weekday: s, year: n, day: n }]) P.push(pattern({ month, ...o }));
  P.push(pattern({ weekday: s, day: n }), pattern({ day: n }), pattern({ year: n }));
  put(P);
  const T = [];
  for (const hour12 of [true, false]) for (const o of [{ hour: n }, { hour: n, minute: n }, { hour: n, minute: n, second: n }]) T.push(pattern({ ...o, ...(l === 'ko' && !hour12 && o.second ? { hour: '2-digit', minute: '2-digit', second: '2-digit' } : {}), hour12 }));
  if (!T[2].includes('%a')) T[2] = T[1].replace('%M', '%M:%S');
  put(T);
  const text = (o, d) => new Intl.DateTimeFormat(l, { ...all, ...o }).format(d);
  const glue = dateStyle => text({ dateStyle, timeStyle: s }, D).replace(text({ dateStyle }, D), '%1').replace(text({ timeStyle: s }, D), '%2');
  const zone = (timeZone, timeZoneName) => find(new Intl.DateTimeFormat(l, { ...all, timeZone, timeZoneName }).formatToParts(D), 'timeZoneName');
  put([glue(L), glue('medium'), glue(s), zone(UTC, 'long'), zone('Etc/GMT-3', 'shortOffset').match(/^(UTC|GMT)?/)[0] || 'GMT']);

  const own = new Intl.NumberFormat(l).resolvedOptions().numberingSystem;
  const symbols = numberingSystem => {
    const N = (o, v) => new Intl.NumberFormat(l, { numberingSystem, ...o }).formatToParts(v);
    const lakh = N({}, 12345678).filter(p => p.type === 'integer');
    return [find(N({}, 1.5), 'decimal'), find(N({}, 1234567.5), 'group'), find(N({}, -1), 'minusSign'), find(N({ signDisplay: 'always' }, 1), 'plusSign'),
      find(N({ style: 'percent' }, 1), 'percentSign'), find(N({ notation: 'scientific' }, 1), 'exponentSeparator'), find(N({}, NaN), 'nan'),
      find(N({}, 1234), 'group') ? '1' : '2', lakh.length === 4 ? '2' : '3'];
  };
  put(symbols('latn'));
  put(own === 'latn' ? [] : [own, ...symbols(own)]);
  // The marks around signs belong to the digits that the language uses.
  const N = (o, v) => new Intl.NumberFormat(l, { numberingSystem: own, ...o }).formatToParts(v);
  const digits = ['integer', 'group', 'decimal', 'fraction'];
  const shape = (ps, i = '%n') => ps.map(p => digits.includes(p.type) ? i : p.type === 'currency' ? '%c' : p.type === 'percentSign' ? '%p' : p.type === 'minusSign' ? '%-' : p.value)
    .join('').replace(/(%n)+/g, '%n');
  const currency = 'EUR', style = 'currency';
  put([shape(N({ style: 'percent' }, 0.5)), shape(N({ style, currency }, 5)), shape(N({ style, currency }, -5)),
    shape(N({ style, currency, currencySign: 'accounting' }, -5)), shape(N({}, -5)), shape(N({ style: 'percent' }, -0.5))]);
  put(CURRENCIES.map(c => find(N({ style, currency: c }, 1), 'currency')).map((x, i) => x === CURRENCIES[i] ? '' : x));

  // The forms of a word: a number for each plural category.
  const rules = new Intl.PluralRules(l), sample = {};
  for (let v = 0; v <= 200; v++) sample[rules.select(v)] ??= v;
  for (const v of [0.5, 1.5, 1000000]) sample[rules.select(v)] ??= v;
  const kinds = rules.resolvedOptions().pluralCategories.filter(c => sample[c] !== undefined);
  put(kinds);
  const one = a => a.every(x => x === a[0]) ? a[0] : a.join('~');
  // For 10^3 to 10^14: how many digits are shown, then the pattern in each plural category.
  for (const compactDisplay of [s, L]) {
    const out = [];
    for (let e = 3; e <= 14; e++) {
      const show = v => N({ notation: 'compact', compactDisplay }, v);
      const size = find(show(3 * Math.pow(10, e)), 'integer').length, least = Math.pow(10, size - 1);
      const forms = kinds.map(c => {
        const fits = k => rules.select(k) === c && shape(show(k * Math.pow(10, e) / least)).includes('%n');
        for (let k = least; k < 10 * least; k++) if (fits(k)) return shape(show(k * Math.pow(10, e) / least));
        return least === 1 && fits(1.5) ? shape(show(1.5 * Math.pow(10, e))) : null;
      });
      // The last form is that of exactly one, where it has no number.
      const exact = shape(show(Math.pow(10, e)));
      if (size === 1 && !exact.includes('%n')) forms.push(exact);
      const other = forms.findLast(x => x !== null);
      out.push(size + one(forms.map(x => x ?? other)));
    }
    put(out);
  }
  const list = (type, st) => {
    const f = new Intl.ListFormat(l, { type, style: st }), two = f.format(['\u0001', '\u0002']);
    const m = f.format(['\u0001', '\u0002', '\u0003', '\u0004']).match(/^\u0001(.*)\u0002(.*)\u0003(.*)\u0004$/s);
    if (!m || m[1] !== m[2]) bad(l, 'list');
    return [two.replace(/[\u0001\u0002]/g, ''), m[2], m[3]];
  };
  put(['conjunction', 'disjunction', 'unit'].flatMap(t => [L, s, 'narrow'].flatMap(st => list(t, st))));
  const UNITS = ['second', 'minute', 'hour', 'day', 'week', 'month', 'quarter', 'year'];
  const ago = st => UNITS.flatMap(u => [-1, 1].map(sign => {
    const f = new Intl.RelativeTimeFormat(l, { style: st, numberingSystem: 'latn' });
    return one(kinds.map(c => shape(f.formatToParts(sign * sample[c] || (sign < 0 ? -0 : 0), u))));
  }));
  const words = st => UNITS.flatMap(u => [-2, -1, 0, 1, 2].map(v => {
    const ps = new Intl.RelativeTimeFormat(l, { style: st, numeric: 'auto' }).formatToParts(v, u);
    return ps.length === 1 && ps[0].type === 'literal' ? ps[0].value : '';
  }));
  put(ago(L)); put(ago(s));
  const a = words(L), b = words(s);
  put(a); put('' + a === '' + b ? [] : b);
  put([calendar, new Intl.DateTimeFormat(l, { hour: n }).resolvedOptions().hourCycle, new Intl.DateTimeFormat(l, { hour: n, hour12: true }).resolvedOptions().hourCycle]);
  return F;
}

const rows = {};
const visible = s => s.replace(/[\u0080-\u00a0\u00ad\u061c\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff]/g, c => '\\u{' + c.codePointAt(0).toString(16).toUpperCase() + '}');
let out = `@mode(host.native)

# Written by tools/intl_data.mjs, which says how a row is read: do not edit. From Unicode's CLDR ${process.versions.cldr}, by way of ICU ${process.versions.icu}.
# Copyright © 2016-2025 Unicode, Inc. (Unicode License V3, LICENSES/Unicode-3.0.txt).

## What Intl knows of a locale, "" when it has no row.
pub func localeRow(name: string): string {
    match (name) {
`;
let size = 0;
for (const name of LOCALES) {
  const F = rows[name] = locale(name), p = PARENT[name];
  const row = p ? '<' + p + '|' + F.map((x, i) => x === rows[p][i] ? '=' : x).join('|') : F.join('|');
  size += Buffer.byteLength(row);
  out += `        "${name}" => { return "${visible(row)}"; }\n`;
}
out += `        _ => { return ""; }
    }
}
`;
console.error(LOCALES.length + ' locales, ' + size + ' bytes');
process.stdout.write(out);
