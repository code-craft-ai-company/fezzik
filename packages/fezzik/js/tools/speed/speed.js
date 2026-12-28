// The programs of ../speed.py. Each is run again and again for about a second, at least twice; the best time counts.
const part = globalThis.PART || '';
let slowest = 0;
function time(name, f) {
    if (!name.includes(part)) return;
    const begun = Date.now();
    let best = Infinity, runs = 0, answer;
    do {
        const t = Date.now();
        answer = f();
        best = Math.min(best, Date.now() - t);
        runs++;
    } while (runs < 2 || Date.now() - begun < 1000 && runs < 50);
    slowest = Math.max(slowest, Date.now() - begun);
    console.log(name.padEnd(14) + String(Math.round(best * 10) / 10).padStart(8) + ' ms  ' + String(runs).padStart(2) + ' runs  ' + answer);
}
function fib(n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }

time('fib 25', () => fib(25));
time('loop 1M', () => { let s = 0; for (let i = 0; i < 1000000; i++) s += i & 7; return s; });
time('float 1M', () => { let s = 0; for (let i = 0; i < 1000000; i++) s += i * 0.5; return s; });
time('props 300k', () => { const o = { a: 1, b: 2, c: 3 }; let s = 0; for (let i = 0; i < 300000; i++) { o.a = i; s += o.a + o.b + o.c; } return s; });
time('array 300k', () => { const a = []; for (let i = 0; i < 300000; i++) a.push(i); let s = 0; for (let i = 0; i < a.length; i++) s += a[i]; return s; });
time('methods 200k', () => {
    class P { constructor(x) { this.x = x; } add(y) { return new P(this.x + y); } }
    let p = new P(0);
    for (let i = 0; i < 200000; i++) p = p.add(1);
    return p.x;
});
time('strings 100k', () => { let s = ''; for (let i = 0; i < 100000; i++) s += i; let n = 0; for (let i = 0; i < s.length; i++) if (s.charCodeAt(i) == 49) n++; return n; });
time('closures', () => [...Array(100000).keys()].map(x => x * 2).filter(x => x % 3 == 0).reduce((a, b) => a + b, 0));
time('sort 50k', () => { const a = []; let x = 1; for (let i = 0; i < 50000; i++) { x = (x * 1103515245 + 12345) & 0x7fffffff; a.push(x); } a.sort((p, q) => p - q); return a[100]; });
time('map 100k', () => { const m = new Map(); for (let i = 0; i < 100000; i++) m.set('k' + i, i); let s = 0; for (const [k, v] of m) s += v; return s; });
time('regexp', () => 'the quick brown fox '.repeat(2000).replace(/(\w+) (\w+)/g, '$2 $1').length);
time('spread', () => { const f = (a, b, c) => a + b + c, v = [1, 2, 3]; let n = 0; for (let i = 0; i < 200000; i++) n += f(...v); return n; });
time('rest', () => { const f = (a, ...r) => a + r.length; let n = 0; for (let i = 0; i < 200000; i++) n += f(i, 1, 2, 3); return n; });
time('apply', () => { function f(a, b) { return a + b; } function g() { return f.apply(this, arguments); } let n = 0; for (let i = 0; i < 200000; i++) n += g(i, 1); return n; });
time('copies', () => { let n = 0; const v = Array.from({ length: 100 }, (_, i) => ({ i })); for (let i = 0; i < 10000; i++) n += [...v].length + Array.from(v).length; return n; });
time('json', () => { const o = []; for (let i = 0; i < 10000; i++) o.push({ id: i, name: 'n' + i, v: [1, 2, 3] }); return JSON.stringify(JSON.parse(JSON.stringify(o))).length; });
time('try 100k', () => { let n = 0; for (let i = 0; i < 100000; i++) try { if (i % 10 == 0) throw i; } catch (e) { n++; } return n; });
time('objects 300k', () => { let last; for (let i = 0; i < 300000; i++) last = { i, j: i + 1, k: [i] }; return last.j; });
time('generator', () => { function* g() { for (let i = 0; i < 100000; i++) yield i; } let s = 0; for (const x of g()) s += x; return s; });
time('destructure', () => { let s = 0; for (let i = 0; i < 100000; i++) { const { a, b: [c, d] } = { a: i, b: [1, 2] }; s += a + c + d; } return s; });
time('bytes 500k', () => { const b = new Uint8Array(500000); for (let i = 0; i < b.length; i++) b[i] = i; let s = 0; for (let i = 0; i < b.length; i++) s += b[i]; return s; });
time('split, join', () => { const t = 'alpha,beta;gamma '.repeat(3000); return t.split(',').map(x => x.trim().toUpperCase()).join('-').length; });
console.log('slowest program: ' + Math.round(slowest) + ' ms in all its runs');
