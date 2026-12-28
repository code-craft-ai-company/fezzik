// For the files beside this one: things nested N deep. Each question must end with an answer or an error that a script can catch; a file that dies
// is told of by tools/conformance.py.
globalThis.__TestResults__ = { s: {} };
globalThis.N = 100000;
globalThis.ask = (name, ...questions) => {
  questions.forEach((f, i) => {
    let e;
    try { f(); } catch (x) { e = x; }
    __TestResults__.s[name + ' ' + i] = { result: !e || e instanceof RangeError || e instanceof SyntaxError || e instanceof TypeError ? 'pass' : 'fail', details: String(e?.name) };
  });
};
globalThis.nest = (x, f, n = N) => { for (let i = 0; i < n; i++) x = f(x, i); return x; };
