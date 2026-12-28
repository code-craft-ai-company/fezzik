{ const a = nest([], a => [a]);
  ask('arrays', () => String(a), () => a.toLocaleString(), () => a.flat(Infinity), () => JSON.stringify(a), () => console.log(a), () => a == 1, () => new Date(a), () => new Intl.NumberFormat(a), () => [a, a].sort(), () => ({})[a], () => new Uint8Array(a), () => `${a}`); }
{ const a = nest({}, a => ({ a })); ask('objects', () => JSON.stringify(a), () => JSON.stringify(a, null, 2), () => JSON.stringify(a, (k, v) => v), () => console.log(a), () => console.table(a)); }
{ const s = nest('ab', s => s + 'c'), t = nest('ab', t => 'c' + t), q = nest('ab', (q, i) => i & 1 ? q + 'c' : 'd' + q);
  ask('texts', () => s.charAt(5), () => t.charAt(5), () => q === s, () => ({})[q], () => q < t, () => q.localeCompare(t), () => JSON.stringify(q + t), () => /c/.test(q + t)); }
ask('json', ...['['.repeat(N) + ']'.repeat(N), '{"a":'.repeat(N) + '1' + '}'.repeat(N)].flatMap(t => [() => JSON.parse(t), () => JSON.parse(t, (k, v) => v), () => JSON.rawJSON(t)]));
ask('promises', () => { nest(Promise.resolve(1), p => p.then(x => x)); runQueuedPromiseJobs(); }, () => { nest(Promise.resolve(1), async p => await p); runQueuedPromiseJobs(); },
  () => { nest(Promise.resolve(1), p => Promise.all([p])); runQueuedPromiseJobs(); }, () => { nest(Promise.reject(1), p => Promise.race([p])).catch(() => 0); runQueuedPromiseJobs(); },
  () => { Promise.resolve(nest({ then: r => r(1) }, q => ({ then: r => r(q) }))); runQueuedPromiseJobs(); });
ask('errors', ...[e => new Error('b', { cause: e }), e => new AggregateError([e]), e => new SuppressedError(e, e)].map(f => () => console.log(nest(new Error('a'), f))));
ask('collections', () => console.log(nest(new Map(), m => new Map([[m, m]]))), () => console.log(nest(new Set(), s => new Set([s]))));
ask('collected', () => { nest(null, a => ({ a })); nest(() => 0, d => () => d); nest(null, b => new Proxy({ b }, {})); gc(); });
globalThis.again = null;
ask('itself', () => { const s = 'eval(s)'; eval(s); }, () => { (globalThis.again = () => new Function('return again()')())(); }, () => [1].map(function h() { return [1].map(h); }),
  () => { const o = { get a() { return Reflect.get(o, 'a'); } }; o.a; }, () => { const o = { toString() { return '' + o; } }; '' + o; }, () => 'a'.replace(/a/, function h() { return 'a'.replace(/a/, h); }),
  () => [2, 1].sort(function h() { [2, 1].sort(h); return 0; }), () => JSON.stringify({ toJSON() { return JSON.stringify(this); } }), () => { function T() { return Reflect.construct(T, []); } new T(); },
  () => { const p = new Proxy({}, { get: (t, k, r) => r[k] }); p.a; }, () => { const it = { [Symbol.iterator]() { return [...it]; } }; [...it]; },
  () => { const p = {}; Object.setPrototypeOf(p, new Proxy(p, {})); p.zz; }, () => { const c = []; c[0] = c; c.flat(Infinity); });
