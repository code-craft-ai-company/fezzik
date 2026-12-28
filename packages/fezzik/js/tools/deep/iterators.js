const start = () => [1, 2, 3].values();
function* through(x) { yield* x; }
function* closing(x) { try { yield 1; } finally { x?.return(); } }
for (const [name, f] of Object.entries({
  map: i => i.map(x => x), filter: i => i.filter(Boolean), take: i => i.take(5), takeNone: i => i.take(0), drop: i => i.drop(0), flatMap: i => i.flatMap(x => [x]),
  concat: i => Iterator.concat(i), zip: i => Iterator.zip([i]), from: q => Iterator.from({ next: () => q.next(), return: () => q.return(), __proto__: null }), generator: through,
})) ask(name, () => nest(start(), f).next(), () => nest(start(), f).return(), () => nest(start(), f).toArray(), () => nest(start(), f)[Symbol.dispose]());
ask('closing', () => { nest(null, x => { const g = closing(x); g.next(); return g; }).return(); });
ask('break', () => { for (const x of nest(null, q => ({ [Symbol.iterator]() { return this; }, next: () => ({ value: 1 }), return: () => q ? q.return() : {} }))) break; });
const inner = (C, use) => nest(new C(), s => { const t = new C(); use(t, s); return t; });
ask('dispose', () => inner(DisposableStack, (t, s) => t.use(s)).dispose(), () => inner(DisposableStack, (t, s) => t.defer(() => s.dispose())).dispose(),
  () => { const s = new DisposableStack(); for (let i = 0; i < N; i++) s.defer(() => { throw 1; }); try { s.dispose(); } catch { } },
  () => { inner(AsyncDisposableStack, (t, s) => t.use(s)).disposeAsync().catch(() => 0); runQueuedPromiseJobs(); });
