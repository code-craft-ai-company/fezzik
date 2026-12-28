// The handler that was left must not get what is thrown after it; each statement is asked with the n-th allocation failing.
const nop = () => 0, half = 'half'.repeat(2000), flat = (half + half).slice(0), rope = () => half + half;
const full = () => { const o = {}; for (let i = 0; i < 7; i++) o['p' + i] = i; return o; };
const places = {
  set: [full, (o, n) => { try { nop(); } catch (e) { return 'left'; } failAfter(n); o.p7 = 1; return 'ok'; }],
  strictEqual: [rope, (r, n) => { try { nop(); } catch (e) { return 'left'; } failAfter(n); return r === flat ? 'ok' : 'wrong'; }],
  strictNotEqual: [rope, (r, n) => { try { nop(); } catch (e) { return 'left'; } failAfter(n); return r !== flat ? 'wrong' : 'ok'; }],
  branch: [rope, (r, n) => { try { nop(); } catch (e) { return 'left'; } failAfter(n); if (r === flat) return 'ok'; return 'wrong'; }],
};
for (const [name, [make, act]] of Object.entries(places)) {
  const seen = {}; for (let i = 0; i < 50; i++) act(make(), 0);
  for (let n = 1; n < 8; n++) { const s = make(); let r; try { r = act(s, n); } catch (e) { r = 'threw ' + e.name; } failAfter(0); seen[r] = (seen[r] || 0) + 1; }
  report('handler ' + name, JSON.stringify(seen) === '{"threw RangeError":1,"ok":6}', JSON.stringify(seen));
}
// Requests of an async generator that waits: a request that found no memory is not in the queue, the others get their own answers.
{
  let thrown = 0, odd = [];
  for (let n = 1; n < 260; n++) {
    let go, seen = [], bad = 0; const gate = new Promise(r => go = r);
    async function* g() { let r = yield await gate; for (;;) r = yield r; }
    const it = g(), ps = []; it.next('first').then(() => 0); it.next('0');
    failAfter(n);
    for (let i = 1; i < 30; i++) { try { ps.push([i, it.next(i)]); } catch (e) { bad++; if (e.name !== 'RangeError') odd.push(n + ' ' + e); } }
    const left = failAfter(0); if (bad) thrown++;
    for (const [i, p] of ps) p.then(v => seen.push(v.value === i ? 1 : i + ' got ' + String(v.value)), e => seen.push(i + ' ' + e));
    go(9); runQueuedPromiseJobs();
    const wrong = seen.filter(x => x !== 1);
    if (seen.length !== ps.length) odd.push(n + ': ' + seen.length + ' of ' + ps.length + ' answered');
    if (wrong.length) odd.push(n + ': ' + wrong.slice(0, 3).join('; '));
    if (left > 0) break;
  }
  report('requests', thrown > 0 && odd.length === 0, thrown + ' without memory; ' + odd.slice(0, 5).join(' | '));
}
// What `return` answers when its value cannot be awaited: the generator may catch that and go on, with memory or without.
{
  const log = []; async function* g() { let n = 0; while (true) { try { const r = yield n; n = n + r; } catch (e) { log.push('c'); } } }
  const it = g(); it.next(1); it.next(1).then(v => log.push(v.value)); it.return(Promise.reject(1)).then(v => log.push('R' + v.value + v.done)); runQueuedPromiseJobs();
  report('return of a rejected promise', log.join() === '1,c,R1false', log.join());
}
// An await and what it leaves, with each allocation failing.
{
  let thrown = 0, odd = [];
  for (let n = 1; n < 100; n++) {
    const log = []; let e1 = '';
    async function f(k) { try { failAfter(n); await 0; log.push('after'); } catch (e) { log.push(e.name); } await 1; log.push('end'); return k; }
    let p; try { p = f(5); } catch (e) { e1 = e.name; } const left = failAfter(0);
    if (p) p.then(v => log.push(v), e => log.push('r' + e.name)); runQueuedPromiseJobs(); const s = e1 + log.join();
    if (s === 'RangeError,end,5') thrown++; else if (s !== 'after,end,5') odd.push(n + ': ' + s);
    if (left > 0) break;
  }
  report('await', thrown > 0 && odd.length === 0, thrown + ' without memory; ' + odd.join(' | '));
}
