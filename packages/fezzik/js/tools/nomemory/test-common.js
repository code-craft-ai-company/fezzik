// For the files beside this one: each allocation of a piece of work fails in turn, and what the work left must still answer rightly.
// failAfter(n) lets the n-th allocation from now on fail, 0 none; it answers how many were left. It is there only in tools/held.py's copy.
globalThis.__TestResults__ = { s: {} };
globalThis.report = (name, good, text) => { __TestResults__.s[name] = { result: good ? 'pass' : 'fail', details: text }; };
globalThis.junk = () => { const a = []; for (let i = 0; i < 200; i++) a.push({ i, s: [i, 'x' + i], t: { u: i } }); return a.length; };

// `make` answers a state, `act` works on it, and `check` answers what is wrong with it afterwards, or ''. It fails too when nothing was thrown.
globalThis.sweep = (name, make, act, check) => {
  const most = 1000, odd = [];
  let n = 1, thrown = 0;
  for (; n < most; n++) {
    const s = make();
    let e = '';
    failAfter(n);
    try { act(s); } catch (x) { e = x; }
    const left = failAfter(0);
    if (e) thrown++;
    if (e && String(e) !== 'RangeError: Out of memory') odd.push(n + ' threw ' + e);
    gc(); junk();
    try { const c = check(s, e); if (c) odd.push(n + ': ' + c); } catch (x) { odd.push(n + ': the check threw ' + x); }
    if (left > 0) break;
  }
  report(name, thrown > 0 && n < most && odd.length === 0, n + ' runs, ' + thrown + ' without memory; ' + odd.slice(0, 6).join(' | '));
};
