# fezzik.js

JavaScript: the language and its built-ins, without a DOM. It is run by an interpreter; there is no JIT.

## Front end

| Module | Public API |
|---|---|
| `fezzik.js.ast` | `Ast`: the tree, nodes as numbers in parallel lists. Every kind's fields are in the comments of `ast.lphc` |
| `fezzik.js.lexer` | `Lexer`: tokens, driven by the parser |
| `fezzik.js.parser` | `parseScript(source: string, strict: bool): Result[Ast, ParseProblem]` |
| | `parseModule(source: string): Result[Ast, ParseProblem]` |
| | `parseFunctionBody(kind: int, parameters: string, body: string): Result[Ast, ParseProblem]`: for `Function`; kind is the FN_ASYNC and FN_GENERATOR bits; the script holds one expression statement, the N_FUNCTION, whose name is `anonymous` |
| | `parseEval(source: string, where: EvalPlace): Result[Ast, ParseProblem]`: for `eval`; `EvalPlace {strict, newTarget, superProperty, superCall, arguments_}` say what the code around allows |
| | `struct ParseProblem {message, line, column}`: throw a SyntaxError with it |
| `fezzik.js.scope` | `analyze(ast: Ast): Result[Scopes, ParseProblem]` for a script, a module or `Function`: run it after EVERY parse, for it also finds names declared twice and unknown private names |
| | `analyzeEval(ast: Ast, strict: bool, privateNames: list[string]): Result[Scopes, ParseProblem]` |
| `fezzik.js.regexp_compile` | `compileRegExp(pattern: string, flags: string): Result[RegExpProgram, string]`; the program has `groupCount` (without group 0) and `groupNames: list[(string, int)]` |
| | `compileRegExpUnits(pattern: list[int], flags: string)`: the same for a pattern in UTF-16 code units, which can have lone surrogates; `unitsOf(s: string): list[int]` |
| `fezzik.js.regexp_run` | `runRegExp(p: RegExpProgram, units: list[int], start: int, stepLimit: int): RegExpResult`; `RegExpResult {status, groups}`: status is REGEXP_NO_MATCH, REGEXP_MATCH or REGEXP_LIMIT, groups has start and end of each group, -1 for one that took no part. It searches on from `start`, or with the flag `y` matches only there |

How a compiler uses `Scopes` stands at the top of `scope.lphc`.

Trees and patterns that nest too deep are errors (500 levels for source, 200 groups for a pattern). The step limit of `runRegExp` counts single operations: 10^8 of them
take a few seconds in a native build.

Not yet in the front end: `using` declarations; decorators; `import defer` and `import source`; the seven properties of strings of the flag `v`
(`\p{RGI_Emoji}` and the like: a syntax error); lone surrogates in the source text itself (a Loup string cannot hold them; escapes work).

Sources of the front end: ECMAScript 2025 with Annex B. `regexp_unicode_data.lphc` is made by `tooling/gen_unicode.py` from the Unicode Character Database 17.0
(Unicode License V3).

## Embedding

`fezzik.js.engine`. The engine keeps nothing global and knows no DOM; all it asks of the outside goes through `JsHost`.

A value is an `int`. `fezzik.js.value` has the tests (`isObj`, `isStr`, `isNum`, `isNullish`, …), the constants (`UNDEF`, `NULL`, `TRUE`, `FALSE`; `HOLE` means
"none" and is never given to a script) and `ofInt`, `ofFloat`, `ofBool`, `numOf`. Strings and objects are made and read by the engine.

| | |
|---|---|
| `JsEngine(host: JsHost, limits: JsLimits)` | `JsLimits {heapWords, steps, stack, nesting}`, all with defaults; `QuietHost()` is a host for tests |
| `newRealm(): int`, `newRealmWith(globalClass, payload)` | a global object with all built-ins, or one of a host class; `globalOf(realm)`, `setGlobalThis(realm, o)`, `enterRealm(realm)` |
| `evalScript(realm, source, name): JsResult` | `JsResult {ok, value, message, stack, stopped}` |
| `evalScriptAt(realm, source, name, line)` | the same for a source that begins at a line of its file; a failed `JsResult` has `source`, `line` and `column` of the error too |
| `evalModule(realm, url, source: Option[string]): JsResult` | the value is a promise for the namespace; `provideModule(url, source)` when the host said `ModuleSource.Later` |
| `callFunction(f, this, args): JsResult`, `constructObject(f, args)` | |
| `attempt_(realm, f: fn(): int): JsResult` | runs Loup code that uses the throwing functions below |
| `addCallJob(f, argument)` | a microtask, as `queueMicrotask` makes |
| `newArrayBuffer(bytes)`, `newTypedArray(type, bytes)`, `bytesOf(v): Option[bytes]`, `writeBytes(v, bytes): int`, `detachBuffer(v)` | the types are the E_ constants of `exotics.lphc` |
| `outsideBuffer(bytes: ByteStore, size): int` | an ArrayBuffer over bytes that stay outside of the heap; both sides see what the other writes. When they move or grow, `detachBuffer` |
| `problemOf(source, isModule): Option[string]` | why a source does not parse; nothing runs |
| `closeRealm(realm)` | nothing of a realm is used from outside any more: it goes once no other realm reaches it |
| `collectNow()`, `collectSoon()`, `dispose()` | garbage collection outside of scripts; at the running script's next call; the end of the engine, with all its memory |
| `parseJsonText(text): int`, `jsonOf(v): Option[string]`, `inspectValue(v): string` | the last as `console.log` shows it |
| `setZoneName(name)` | the IANA name of the zone that `JsHost.zoneOffset` tells of; "UTC" at first |
| `runJobs()` | promise jobs, unhandled rejections, and, outside of all scripts, garbage collection |
| `root(v): Root` | keeps v alive: `value()`, `set_(v)`, `release()`; or `addTracer(f)` with `mark(v)` |
| `promiseState(p): (int, int)`, `newPromise()`, `resolvePromise(p, v)`, `rejectPromise(p, v)`, `whenSettled(p, f)` | states 0 pending, 1 fulfilled, 2 rejected |
| `hostFunction(name, length, f): int`, `defineFunction(o, name, length, f)`, `defineAccessorOn(o, name, get, set)` | `f(engine, this, args: list[int]): int` |
| `HostClass(engine, name, parent)` | `method`, `getter`, `setter`, `staticMethod`, `constant`, `symbolMethod(engine.sIterator, …)`; fields `construct`, `length`, `access: HostAccess` (indexed and named), `overrides`, `trace`, `finalizer`, `hidden` |
| `defineClass(c): int`, `showClass(c)` | the second puts the constructor on the current realm's global object |
| `newHostObject(class, payload)`, `newHostObjectFor(class, payload, newTarget)` | payload: any int; `payload(v, class)` reads it or throws "Illegal invocation"; `isInstance(v, class)` |

These run in a host function or in `attempt_`; what a script throws passes through them as the Loup exception `JsThrow` (let it pass, or catch it and read and clear `thrown`):
`str(text)`, `text(v)` (of a string value), `toText(v)`, `toNum`, `toFloat`, `toInt32`, `toBool`, `newObject()`, `arrayOf(values)`, `push(array, v)`,
`listOf(iterable)`, `iterate(iterable, f)`, `key(name)`, `get(o, key)`, `put(o, key, v)`, `create(o, key, v)`, `ownKeys(o)`, `call(f, this, args)`, `isCallable(v)`,
`throwType(message)`, `throwRange(message)`, `throwError(I_…, message)`, `throwValue(v)`, `show(v)`. An index `i` as a key is `indexKey(i)`.

How long a value lives: everything made or returned since the last `runJobs()` that was called outside of all scripts is safe. What must live longer needs
a `Root`, a tracer, or to be reachable from the global object. A host object lives while a script or a tracer reaches it: mark the wrappers that must keep their identity.

## How it is made

| Modules | |
|---|---|
| `value`, `heap`, `strings`, `bigint`, `objects`, `exotics` | values, the collector, UTF-16 strings with ropes and atoms, shapes and properties, proxies, array and typed array elements |
| `bytecode`, `compiler`, `machine`, `interp`, `modules` | register code, made from the tree when a function first runs; frames, calls, coroutines and jobs; the loop with inline caches; scripts, `eval` and modules |
| `builtins*`, `normalize*`, `engine` | the built-in objects; Unicode normalisation and collation; the public API |

A value is one int (NaN-boxing): the bits of a double, or, in the range of the negative NaNs, a small integer or a tag and an address; so values need no allocation, equal
numbers have equal bits, and the common tests are comparisons of ints. Loup counts references and never frees a cycle, so cells
name each other by address in one row of words (`words.lphc`), which a mark and sweep collector clears; a cell costs its words and no allocation of Loup's. Registers and
frames are rows too: a call allocates nothing. Compiled code, the trees and scopes behind it and a closed realm go with the collector as well.

No method of these classes may be called `finalize`: Loup takes that for a destructor, and then guards every read of a list, which made the engine ten times slower.

Functions called `<method>In(vm, …)` do nothing but call the method. Natively a method that a class inherits loses its text, list, tuple, struct or Option, given or answered,
when it is called on a variable whose own class has subclasses; a plain function whose parameter has the class that declares the method does not. So: call `textIn(vm, v)` for
`vm.text(v)`; answer an object of a class where an abstract method would answer a list or text; name a list before giving it on; no tuples with texts or lists in them; and
no `throw e;` in an `if` of a `catch`.

Limits: `JsLimits`, 2000 levels of JSON, 1500 of an expression, 500 MB of source at once.

## Not yet

- Proper tail calls.
- `Iterator.concat`, `zip` and `zipKeyed`; `JSON.rawJSON` and the source texts for the reviver of `JSON.parse`; `Math.sumPrecise`; `caller` and `arguments` of functions.
- SharedArrayBuffer (Atomics work on plain buffers; nothing can wait), Temporal, `using`, decorators.
- Intl knows English as written in the US, UTC and the host's own zone. No DisplayNames or DurationFormat. Collation is by letters, accents and case, without the tables of
  the Unicode Collation Algorithm.

Sources of the runtime: written from ECMAScript 2025 and ECMA-402, not ported from LibJS. `normalize_data.lphc` is made by `tooling/gen_normalize.py` from the Unicode
Character Database (Unicode License V3).
