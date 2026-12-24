// node tools/locale_data.mjs > locale_data.lphc: what Intl.Locale knows of languages, scripts and regions, as ICU has it from the Unicode CLDR.
const canon = t => { try { return Intl.getCanonicalLocales(t)[0]; } catch { return ''; } };
const full = t => { try { const l = new Intl.Locale(t).maximize(); return [l.language, l.script, l.region]; } catch { return []; } };
const abc = [...'abcdefghijklmnopqrstuvwxyz'];
const two = abc.flatMap(a => abc.map(b => a + b)), three = two.flatMap(a => abc.map(b => a + b));
const names = k => { const d = new Intl.DisplayNames('en', { type: k, fallback: 'none' }); return c => { try { return d.of(c) !== undefined; } catch { return false; } }; };
const knownLanguage = names('language'), knownRegion = names('region'), knownScript = names('script');

// Old names: languages, then regions.
const aliases = [...two, ...three].filter(l => canon(l) && canon(l) !== l).map(l => l + '=' + canon(l));
const numbers = [...Array(1000).keys()].map(n => String(n).padStart(3, '0'));
const oldRegions = [...two.map(r => r.toUpperCase()), ...numbers].filter(r => canon('en-' + r) !== 'en-' + r).map(r => r + '=' + canon('en-' + r).slice(3));

const languages = [...two, ...three].filter(l => canon(l) === l && l !== 'und' && knownLanguage(l) && full(l)[1]);
const regions = [...two.map(r => r.toUpperCase()), ...numbers].filter(r => canon('en-' + r) === 'en-' + r && knownRegion(r));
const scripts = three.flatMap(a => abc.map(b => a[0].toUpperCase() + a.slice(1) + b)).filter(knownScript);

// By script: each language with its region.
const byScript = {};
for (const l of languages) { const [, s, r] = full(l); (byScript[s] ??= []).push(l + r); }
const own = Object.entries(byScript).map(([s, l]) => s + ':' + l.join(' '));
// What is spoken in a region, and written in a script. With a region or script of another than its own language: what follows.
const ofRegion = regions.map(r => [r, full('und-' + r)]).filter(([r, f]) => f[0] !== 'en' || f[1] !== 'Latn' || f[2] !== r).map(([r, f]) => r + '=' + f[0] + '-' + f[1] + (f[2] === r ? '' : '-' + f[2]));
const ofScript = scripts.map(s => [s, full('und-' + s)]).filter(([s, f]) => f[1] === s && (f[0] !== 'en' || f[2] !== 'US')).map(([s, f]) => s + '=' + f[0] + '-' + f[2]);
const more = [];
for (const l of languages) {
    const [, s, r] = full(l);
    for (const x of regions) { const f = full(l + '-' + x); if (f[1] !== s) more.push(l + '-' + x + '=' + f[1]); }
    for (const x of scripts) { const f = full(l + '-' + x); if (f[2] !== r) more.push(l + '-' + x + '=' + f[2]); }
}
const week = l => l.getWeekInfo ? l.getWeekInfo() : l.weekInfo, hours = l => l.getHourCycles ? l.getHourCycles() : l.hourCycles, text = l => l.getTextInfo ? l.getTextInfo() : l.textInfo;
const group = f => { const m = {}; for (const r of regions) { const v = f(r); if (v) (m[v] ??= []).push(r); } return Object.entries(m).map(([v, r]) => v + '=' + r.join(' ')).join(';'); };
const first = group(r => { const d = week(new Intl.Locale('und-' + r)).firstDay; return d === 1 ? '' : d; });
const rest = group(r => { const d = week(new Intl.Locale('und-' + r)).weekend.join(''); return d === '67' ? '' : d; });
// h23 regions that begin with twelve hours.
const twelve = regions.filter(r => hours(new Intl.Locale('und-' + r))[0] === 'h12').join(' ');
const rightToLeft = scripts.filter(s => text(new Intl.Locale('en-' + s)).direction === 'rtl').join(' ');

const rows = { aliases: aliases.join(' '), oldRegions: oldRegions.join(' '), own: own.join('|'), ofRegion: ofRegion.join(' '), ofScript: ofScript.join(' '), more: more.join(' '), first, rest, twelve, rightToLeft };
for (const [k, v] of Object.entries(rows)) console.error(k, v.length, v.slice(0, 150));
console.log(`@mode(host.native)

# Written by tools/locale_data.mjs: do not edit. From the Unicode CLDR ${process.versions.cldr} by way of ICU ${process.versions.icu}; see LICENSES/Unicode-3.0.txt.
`);
const say = { aliases: 'Old codes of languages and what they are now.', oldRegions: 'Old codes of regions; more than one when a country fell apart.', own: 'By script, each language with its region.', ofRegion: 'The language and script of a region where it is not English.', ofScript: 'The language and region of a script.', more: 'The script of a language in a region, or its region in a script, when it is not its own.', first: 'The first day of the week, by region; Monday for others.', rest: 'The days of the weekend, by region; Saturday and Sunday for others.', twelve: 'The regions that count twelve hours.', rightToLeft: 'The scripts that run from right to left.' };
for (const [k, v] of Object.entries(rows)) console.log(`## ${say[k]}\npub const ${k.replace(/[A-Z]/g, c => '_' + c).toUpperCase()}: string = "${v}";\n`);
