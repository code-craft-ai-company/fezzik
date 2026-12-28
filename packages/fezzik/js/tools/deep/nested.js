// Each of these goes down by itself, and at its lowest place a script begins it once more: what counts is the sum.
const often = (f, n) => { const go = d => { if (d > 0) f(() => go(d - 1)); }; go(n); };
const deepText = r('[', 1900) + '1' + r(']', 1900);
const again = {
  reviver: next => { let begun = false; JSON.parse(deepText, (k, v) => { if (!begun) { begun = true; next(); } return v; }); },
  flat: next => { const v = [0]; Object.defineProperty(v, 0, { get: next }); nest(v, a => [a], 990).flat(Infinity); },
  proxies: next => nest({ get a() { return next(); } }, p => new Proxy(p, {}), 990).a,
  setters: next => { nest({ set a(v) { next(); } }, p => new Proxy(p, {}), 990).a = 1; },
  classes: next => new (nest(class { constructor() { next(); } }, C => class extends C { }, 990))(),
  json: next => { const o = { toJSON: next }; JSON.stringify(nest(o, a => [a], 1900)); },
  bound: next => nest(next, f => Function.prototype.bind.call(f, null), 990)(),
};
function r(s, n) { return s.repeat(n); }
for (const [name, f] of Object.entries(again)) ask(name, ...[2, 5, 20, 60, 180].map(n => () => often(f, n)));
ask('one after the other', () => { for (let i = 0; i < 50; i++) for (const f of Object.values(again)) { try { often(f, 20); } catch (e) { if (!(e instanceof RangeError)) throw e; } } often(again.flat, 2); often(again.proxies, 2); });
// The chain is made from the lowest one, which takes the time of its length only.
{ class First { } const n = N, all = [First]; for (let i = 1; i < n; i++) all.push(class extends First { });
  for (let i = n - 1; i > 1; i--) Object.setPrototypeOf(all[i], all[i - 1]);
  ask('a long line of classes', ...[100, 2000, 10000, 50000, n - 1].map(i => () => new all[i]())); }
