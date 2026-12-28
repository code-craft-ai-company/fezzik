const proxies = x => nest(x, p => new Proxy(p, {}));
{ const p = proxies({ a: 1 });
  ask('proxies', () => p.a, () => 'b' in p, () => Object.keys(p), () => Object.getOwnPropertyDescriptor(p, 'a'), () => { p.a = 2; }, () => delete p.a, () => Object.defineProperty(p, 'x', { value: 1 }),
    () => Object.getPrototypeOf(p), () => Object.setPrototypeOf(p, null), () => Object.isExtensible(p), () => Object.preventExtensions(p), () => p instanceof Array, () => structuredText(p)); }
{ const p = proxies([1, 2]); ask('proxies of an array', () => Array.isArray(p), () => JSON.stringify(p), () => [].concat(p), () => Object.prototype.toString.call(p)); }
{ const p = proxies(function () { return 1; }); ask('proxies of a function', () => typeof p, () => p(), () => new p(), () => Reflect.construct(Object, [], p), () => [1].map(p), () => p.bind()()); }
{ const p = nest({ a: 1 }, p => Object.create(new Proxy(p, {}))); ask('proxies as prototypes', () => p.a, () => p.zz, () => { p.a = 3; }, () => 'q' in p, () => { for (const k in p); }); }
{ const p = nest({ a: 1 }, p => Object.create(p)); ask('prototypes', () => p.a, () => p.zz, () => { p.a = 3; }, () => 'q' in p, () => { for (const k in p); }, () => p instanceof Array, () => Object.setPrototypeOf({}, p)); }
{ const p = nest(function () { return 1; }, p => Function.prototype.bind.call(p, null)); ask('bound', () => p(), () => new p(), () => ({}) instanceof p, () => [1].map(p), () => String(p), () => structuredText(p)); }
{ const C = nest(class { }, C => class extends C { }, 20000); ask('classes', () => new C(), () => C.name, () => C.zz, () => String(C)); }
{ const D = nest(class { }, D => class extends D { constructor() { super(); } }, 5000); ask('constructors', () => new D()); }
{ const A = nest(Array, A => class extends A { }, 5000); ask('arrays by classes', () => new A(3), () => A.from([1, 2]), () => A.of(1).map(x => x)); }
ask('getters', () => nest({ a: 1 }, q => ({ get a() { return q.a; } })).a, () => +nest({ valueOf: () => 1 }, q => ({ valueOf: () => +q })), () => JSON.stringify(nest(1, q => ({ toJSON: () => q }))));
function structuredText(x) { console.log(x); }
