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

Not yet in the front end: decorators; `import defer` and `import source`; lone surrogates in the source text itself (a Loup string cannot hold them; escapes work).

Sources of the front end: ECMAScript 2025 with Annex B. `regexp_unicode_data.lphc` is made by `tooling/gen_unicode.py` from the Unicode Character Database 17.0
(Unicode License V3).

## Embedding

`fezzik.js.engine`. The engine keeps nothing global and knows no DOM; all it asks of the outside goes through `JsHost`.

A value is an `int`. `fezzik.js.value` has the tests (`isObj`, `isStr`, `isNum`, `isNullish`, …), the constants (`UNDEF`, `NULL`, `TRUE`, `FALSE`; `HOLE` means
"none" and is never given to a script) and `ofInt`, `ofFloat`, `ofBool`, `numOf`. Strings and objects are made and read by the engine.

| | |
|---|---|
| `JsEngine(host: JsHost, limits: JsLimits)` | `JsLimits {heapWords, steps, stack, nesting}`, all with defaults; `QuietHost()` is a host for tests. Throws `JsStop` when the system has no memory for it, as `newRealm` may |
| `newRealm(): int`, `newRealmWith(globalClass, payload)` | a global object with all built-ins, or one of a host class; `globalOf(realm)`, `setGlobalThis(realm, o)`, `enterRealm(realm)` |
| `evalScript(realm, source, name): JsResult` | `JsResult {ok, value, message, stack, stopped}` |
| `evalScriptAt(realm, source, name, line)` | the same for a source that begins at a line of its file; a failed `JsResult` has `source`, `line` and `column`: where the error was made, or where a value that is no Error was thrown; line 0 when that is not known |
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
| `countWork(n)` | in a host function: n units of the embedder's own work, such as nodes looked at. They are steps, and `JsHost.interrupted` is asked every 4,096 units (`HOST_LOOK`) at the latest; throws `JsStop` when the script is to end, so call it where nothing is half done |
| `entries: int` | grows by one whenever scripts begin to run from outside; the same number in two calls of `interrupted` means the same stretch of work |
| `root(v): Root` | keeps v alive: `value()`, `set_(v)`, `release()`; or `addTracer(f)` with `mark(v)` |
| `promiseState(p): (int, int)`, `newPromise()`, `resolvePromise(p, v)`, `rejectPromise(p, v)`, `whenSettled(p, f)` | states 0 pending, 1 fulfilled, 2 rejected |
| `placeOfRejection(p): JsPlace` | the script, line and column that rejected a promise |
| `hostFunction(name, length, f): int`, `defineFunction(o, name, length, f)`, `defineAccessorOn(o, name, get, set)` | `f(engine, this, args: list[int]): int` |
| `HostClass(engine, name, parent)` | `method`, `getter`, `setter`, `staticMethod`, `constant`, `symbolMethod(engine.sIterator, …)`; fields `construct`, `length`, `access: HostAccess` (indexed and named), `overrides`, `trace`, `finalizer`, `hidden` |
| `defineClass(c): int`, `showClass(c)` | the second puts the constructor on the current realm's global object |
| `newHostObject(class, payload)`, `newHostObjectFor(class, payload, newTarget)` | payload: any int; `payload(v, class)` reads it or throws "Illegal invocation"; `isInstance(v, class)` |

These run in a host function or in `attempt_`; what a script throws passes through them as the Loup exception `JsThrow` (let it pass, or catch it and read and clear `thrown`):
`str(text)`, `text(v)` (of a string value), `toText(v)`, `toNum`, `toFloat`, `toInt32`, `toBool`, `newObject()`, `arrayOf(values)`, `push(array, v)`,
`listOf(iterable)`, `iterate(iterable, f)`, `key(name)`, `get(o, key)`, `put(o, key, v)`, `create(o, key, v)`, `ownKeys(o)`, `call(f, this, args)`, `isCallable(v)`,
`throwType(message)`, `throwRange(message)`, `throwError(I_…, message)`, `throwValue(v)`, `show(v)`. An index `i` as a key is `indexKey(i)`.

How long a value lives: everything made or returned since the last `runJobs()` that was called outside of all scripts is safe; when memory is
short, of what a call made only its answer once it has ended. What must live longer needs
a `Root`, a tracer, or to be reachable from the global object. A host function's values are safe until it returns; one that only a script or a table of yours had, and that
a script may drop meanwhile, needs `keepTemp(v)` first (what `get`, `call` and `ownKeys` answer has it, and so have the object and value of a setter, the function, `this` and
arguments of `call`, and both of `resolvePromise`). In a loop over a list of pairs the later pairs are yours to keep. A host object lives while a script or a tracer reaches it: mark the wrappers that must keep their identity.

## How it is made

| Modules | |
|---|---|
| `value`, `heap`, `strings`, `bigint`, `objects`, `exotics` | values, the collector, UTF-16 strings with ropes and atoms, shapes and properties, proxies, array and typed array elements |
| `bytecode`, `compiler`, `machine`, `interp`, `modules` | register code, made from the tree when a function first runs; frames, calls, coroutines and jobs; the loop with inline caches; scripts, `eval` and modules |
| `temporal_math`, `temporal_text`, `temporal`, `temporal_span` | Temporal: days and rounding, its texts, its objects and options, differences and sums |
| `builtins*`, `normalize*`, `engine` | the built-in objects; Unicode normalisation and collation; the public API |

A value is one int (NaN-boxing): the bits of a double, or, in the range of the negative NaNs, a small integer or a tag and an address; so values need no allocation, equal
numbers have equal bits, and the common tests are comparisons of ints. Loup counts references and never frees a cycle, so cells
name each other by address in one row of words (`words.lphc`; `rows.lphc` asks the system for its memory as it grows), which a mark and sweep collector clears; a cell costs its words and no allocation of Loup's. Registers and
frames are rows too: a call allocates nothing. Compiled code, the trees and scopes behind it and a closed realm go with the collector as well.

No method of these classes may be called `finalize`: Loup takes that for a destructor, and then guards every read of a list, which made the engine ten times slower.

Functions called `<method>In(vm, …)` do nothing but call the method. Natively a method that a class inherits loses its text, list, tuple, struct or Option, given or answered,
when it is called on a variable whose own class has subclasses; a plain function whose parameter has the class that declares the method does not. So: call `textIn(vm, v)` for
`vm.text(v)`; answer an object of a class where an abstract method would answer a list or text;
name a list before giving it on or walking through it when an `if` answers it; write `s.split("%1").join(t)` for `s.replace("%1", t)` when `t` was
built at run time, and give such a text to no `split`; no tuples with texts or lists in them; and
no `throw e;` in an `if` of a `catch`.

Limits: `JsLimits`; compiled code and the trees behind it, 16 bytes for each word of `heapWords`, at least 64 MB and at most 1 GB, which a script meets as a
RangeError; 2000 levels of JSON, 1500 of an expression, 500 MB of source at once.

Steps (`JsLimits.steps`, after which `JsHost` is asked) are calls and turns of loops; built-in functions, regular expressions, the collector and long texts and
numbers count their work as steps too (`Heap.work`, `Heap.spend`). An embedder counts its own, such as nodes looked at, with `countWork(n)`. So any function of the engine that reads a text or a number may end in `JsStop`.

Intl knows the languages of `intl_data.lphc` (en, de, fr, es, it, pt, nl, sv, da, nb, fi, pl, cs, sk, hu, ro, bg, hr, el, tr, ru, uk, he, ar, fa, hi, bn, th, vi, id, ja, ko,
zh), all others get English; the time zones of the IANA database; collation by letters, accents and case with the languages' own letters.

## Tools

| | |
|---|---|
| `tools/conformance.py` | LibJS's own test files, natively, in one process |
| `tools/test262.py` | the ECMAScript conformance tests, natively |
| `tools/conformance.py packages/fezzik/js/tools/deep` | things nested 100,000 deep: each must end with an answer or an error, and none with the process on a stack of 8 MB |
| `tools/speed.py` | how long small programs take |
| `tools/held.py` | runs the tests of a package, or one of the two above, with a heap that collects at almost every safe point and tells of values that nobody held, and of cells of another kind than asked for (`CHECK_HELD` in `heap.lphc`); `held.py nomemory` lets every allocation of many pieces of work fail in turn: every change of built-ins or bindings should pass it |
| `tools/soak.py` | what memory grows by over many rounds, each part in a process of its own; `--valgrind` for losses and wrong reads |
| `tools/intl_data.mjs`, `locale_data.mjs`, `emoji_data.mjs`, `zone_data.py` | make the modules of those names |

## Results

Built with Loup 7a73127f8 for x86-64 Linux, on 31 December 2026; the speed is that of commit e8d37e3.

LibJS's tests (1,533 files; a file passes when all its tests do; "words": only the text of an error's message differs, which counts as passed):

| passed | words | failed | died |
|---:|---:|---:|---:|
| 862 | 490 | 181 | 0 |

Most failures are in Intl (29 files), Temporal (23), RegExp (11), TypedArray (10) and SharedArrayBuffer (7), and 25 in the top folder. 21 want a
SharedArrayBuffer, 24 LibJS's InternalError, about 20 use functions that only LibJS's own test program has, and 10 DisplayNames or DurationFormat.

test262 (commit 3bdf15a6; a file passes when it does so in every mode that it asks for):

| Folder | passed | failed | left out | of those run |
|---|---:|---:|---:|---:|
| annexB | 1036 | 2 | 36 | 99.8 % |
| built-ins | 23138 | 23 | 847 | 99.9 % |
| harness | 119 | 0 | 0 | 100.0 % |
| intl402 | 1391 | 308 | 1737 | 81.9 % |
| language | 23402 | 17 | 568 | 99.9 % |
| staging | 1432 | 34 | 21 | 97.7 % |
| all | 50518 | 384 | 3209 | 99.2 % |

Of the 384 that fail, 153 want a calendar that is not there (chinese, dangi, hebrew, islamic and others), 43 are the rest of Temporal in intl402, 112 the
rest of intl402, 34 are in `staging`, and 42 are left for the language and its built-ins: `caller` and `arguments` of functions, `Script=Unknown` in regular
expressions, errors of another realm, and single cases.

Left out are files whose features are not there: calendars' months and eras (1,577), SharedArrayBuffer and what needs it (509), DurationFormat and
DisplayNames (170), and proposals that are not in the standard.

Speed of `tools/speed.py` in ms, the least of six runs in turns, optimised at link time; the first version was measured on another day:

| | first | before the last changes | now | | first | before the last changes | now |
|---|---:|---:|---:|---|---:|---:|---:|
| fib(25) | 124 | 32 | 28 | map | 281 | 179 | 173 |
| loop, a million turns | 163 | 46 | 38 | regexp | 80 | 8 | 7 |
| float | 195 | 51 | 45 | json | 117 | 95 | 97 |
| properties | 122 | 44 | 34 | try | 23 | 5 | 4 |
| arrays | 160 | 60 | 49 | objects | 197 | 104 | 100 |
| methods | 249 | 122 | 108 | generators | 98 | 47 | 49 |
| strings | 279 | 100 | 84 | destructuring | 132 | 83 | 79 |
| closures | 156 | 63 | 67 | typed arrays | 681 | 242 | 216 |
| sort | 321 | 133 | 136 | spread | – | 148 | 145 |
| apply | – | 284 | 142 | rest | – | 133 | 131 |

Scripts of real pages, the least of four runs in turns, before the last changes and now: a new realm 906 and 432 µs; loading Vue 27.7 and 25.0 ms, jQuery 17.7 and
17.5 ms; Vue compiles templates 48 and 43 ms, mounts 60 and 51 ms, updates 129 and 113 ms; jQuery on a small document 55 and 40 ms, its helpers 290 and 172 ms.

`tools/soak.py` repeats 23 small programs, each in a process of its own. Once they are warm, the resident memory of each grows by at most 212 KB in all over
3,000 rounds (fewer for whole realms and engines), and of the eight that grew most by at most 156 KB over four times as many: it levels off. Under
valgrind, 60 rounds of each, there are no wrong reads or writes, and 336 bytes are lost in all.

Of 245 deeply nested programs 244 end as they should; the last one, a regular expression that tries each start in 200,000 characters, is only slow (more than
ten seconds): a host that sets a limit of time stops it, 0.1 s after a limit of one second.

## Known

- When the system refuses the heap more memory, a script gets a RangeError, "Out of memory", which it can catch, as often as it lets go of
  what it had; one that keeps everything and goes on asking is stopped in the end. Loup's own lists and texts have no such answer: a process that is refused memory for one of them ends. An embedder that limits the memory of a process should give pages processes of their own.

## Not yet

- Proper tail calls; `caller` and `arguments` of functions.
- SharedArrayBuffer (Atomics work on plain buffers; nothing can wait), decorators.
- Temporal: calendars other than iso8601, gregory, buddhist, roc and japanese; offsets of zones finer than a minute, and before 1970; `toLocaleString` of a duration.
- Up to 1,000 proxies inside each other, 750 where a property is described (as by `Object.keys`) or defined, or 3,000 things that need less:
  nested arrays in JSON or `flat`, classes without a constructor. They have one sum, over all engines that call each other. A write to a data
  property passes each proxy twice, so some 420 of them are the most. What goes deeper gets a RangeError, "Maximum call stack size exceeded",
  which it can catch. Browsers have such a limit, too; theirs is higher.
- Intl has 60 locales (CLDR 48). No DisplayNames or DurationFormat; the full tables of the Unicode Collation Algorithm.

Sources of the runtime: written from ECMAScript 2025 and ECMA-402, not ported from LibJS. `normalize_data.lphc` is made by `tooling/gen_normalize.py` from the Unicode
Character Database (Unicode License V3).
