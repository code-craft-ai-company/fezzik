const r = (s, n = N) => s.repeat(n), around = (a, x, b) => r(a) + x + r(b);
const code = {
  brackets: [around('[', '', ']'), around('(', '1', ')'), around('{', '', '}'), around('({a:', '1', '})'), around('`${', '1', '}`')],
  operators: ['1' + r('+1'), '1' + r('**1'), r('~') + '1', r('typeof ') + '1', r('a=') + '1', around('1?', '1', ':1'), r('1?1:') + '1', r('1,') + '1', r('1&&') + '1', r('null??') + '1'],
  calls: ['(()=>0)' + r('?.()'), 'x' + r('.a'), 'x' + r('[0]'), r('new ') + 'x', 'x' + r('``'), 'void 0' + r('?.a'), 'async()=>' + r('await ') + '1', 'function*g(){' + r('yield ') + '1}'],
  functions: [r('()=>') + '1', around('function f(){', '', '}'), around('(function(){', '', '})()'), around('(class{static{', '', '}})'), around('(class extends ', 'Object', '{})'), around('(a=', '1', ')=>1'), r('async ')],
  statements: [r('if(0)') + ';', r('if(0);else ') + ';', r('for(;0;)') + ';', around('do ', ';', 'while(0)'), r('with({})') + ';', around('try{', '', '}finally{}'), around('switch(0){case 0:', '', '}'), Array.from({ length: N }, (_, i) => 'l' + i + ':').join('') + ';'],
  patterns: ['var ' + around('[', 'a', ']') + '=[]', 'var ' + around('{a:', 'a', '}') + '={}', '[' + around('[', 'a', ']') + ']=[]', '(' + around('[', 'a', ']') + ')=>1', 'for(let ' + around('[', 'a', ']') + ' of []);'],
};
for (const [name, all] of Object.entries(code)) ask(name, ...all.map(s => () => { try { (0, eval)(s); } catch (e) { if (!(e instanceof ReferenceError)) throw e; } }));
ask('patterns of texts', ...[around('(', '', ')'), r('a|'), around('(?:a|', '', ')'), around('(?<=', '', ')')].map(s => () => new RegExp(s)), () => new RegExp(around('[', '', ']'), 'v'),
  () => new RegExp(r('a')).test(r('a')), () => /(?:a|b)*c/.test(r('ab')), () => /(?:(a)|b)*?c/.exec(r('ab')), () => /(?=(a+))\1b/.test(r('a', 5000)));
