// node tools/emoji_data.mjs > emoji_data.lphc: the sequences of emoji that Unicode recommends for general interchange, found by trying them all.
const cp = String.fromCodePoint, Z = '\u200d', V = '\ufe0f', TONES = ['🏻', '🏼', '🏽', '🏾', '🏿'];
const single = [];
for (let c = 0; c < 0x20000; c++) { const s = cp(c); if (/^\p{Emoji}$/u.test(s) && !/^[0-9#*]$|\p{Emoji_Modifier}|\p{RI}/u.test(s)) single.push(s); }
const is = /^\p{RGI_Emoji_ZWJ_Sequence}$/v, found = new Set(), put = (...p) => { const s = p.join(Z); if (is.test(s)) found.add(s); };
const toned = single.filter(e => /\p{Emoji_Modifier_Base}/u.test(e)).flatMap(e => TONES.map(t => e + t));
const plain = single.flatMap(e => [e, e + V]), all = [...plain, ...toned];
for (const a of all) for (const b of plain) put(a, b);
for (const a of toned) for (const b of toned) put(a, b);
for (const a of plain) for (const b of toned) put(a, b);
const parts = [...new Set([...found].flatMap(s => s.split(Z)))];
const people = ['👨', '👩', '🧑', '👦', '👧', '🧒'].flatMap(p => [p, ...TONES.map(t => p + t)]);
const between = [...new Set([...parts, '🐰', '🫯', '🤝', '💋', '❤️', ...people])];
for (const a of people) for (const b of between) for (const c of [...parts, ...people]) put(a, b, c);
for (const a of all) for (const b of ['♀️', '♂️']) for (const c of parts) put(a, b, c);
for (const a of people) for (const b of ['❤️', ...people]) for (const c of ['💋', ...people]) for (const d of people) put(a, b, c, d);
// With `*` for a tone: every one, two that differ, or two of any kind.
const forms = {};
for (const s of found) { let k = s; for (const t of TONES) k = k.replaceAll(t, '*'); (forms[k] ??= []).push(s); }
const groups = { 1: [], 5: [], 20: [], 25: [] };
for (const [k, v] of Object.entries(forms)) groups[v.length].push(k);
const RI = [...Array(26).keys()].map(i => cp(0x1f1e6 + i)), flags = [];
RI.forEach((a, i) => RI.forEach((b, k) => { if (/^\p{RGI_Emoji_Flag_Sequence}$/v.test(a + b)) flags.push(cp(65 + i) + cp(65 + k)); }));
const base = single.filter(e => /^\p{RGI_Emoji_Modifier_Sequence}$/v.test(e + TONES[0]));
const odd = single.filter(e => /\p{Emoji_Modifier_Base}/u.test(e) && !base.includes(e));
const v = single.filter(e => /^\p{Basic_Emoji}$/v.test(e + V)), v2 = single.filter(e => !/\p{Emoji_Presentation}/u.test(e));
console.error(found.size, 'joined;', Object.entries(groups).map(([n, g]) => n + ': ' + g.length).join(' '), flags.length, 'flags; bases', base.length, odd, 'selector', v.length, v2.length, v2.filter(e => !v.includes(e)),
    'alone', single.filter(e => /^\p{Basic_Emoji}$/v.test(e)).length, single.filter(e => /\p{Emoji_Presentation}/u.test(e)).length);
const text = s => [...s].map(c => c === Z ? '+' : c === V ? '' : c).join('');
// The selector U+FE0F stands after each character that is no emoji without it: it is left out here.
for (const g of Object.values(groups)) for (const k of g) for (const p of k.split(Z)) if (!p.includes('*') && p.includes(V) !== !/\p{Emoji_Presentation}/u.test([...p][0])) console.error('selector differs', k);
console.log(`@mode(host.native)

# Written by tools/emoji_data.mjs: do not edit. From the Unicode emoji data ${process.versions.unicode} by way of ICU ${process.versions.icu}; see LICENSES/Unicode-3.0.txt.

## The flags, two letters each.
pub const FLAGS: string = "${flags.join(' ')}";

## Joined emoji, \`+\` for the joiner; U+FE0F is left out after characters that need it.
pub const JOINED: string = "${groups[1].map(text).join(' ')}";
## The same where \`*\` is each of the five tones,
pub const TONED: string = "${groups[5].map(text).join(' ')}";
## where the two are different ones,
pub const TWO_TONES: string = "${groups[20].map(text).join(' ')}";
## and where they are any.
pub const ANY_TONES: string = "${groups[25].map(text).join(' ')}";`);
