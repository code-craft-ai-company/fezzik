# Port guide

For everyone, person or agent, who writes code here. The plan is `specs/browser/`. Loup's rules are in the Loup checkout:
`skills/loup-programmer/SKILL.md` and its `references/` (read sections 3 and 6 before the first line of code), and
`source/packages/loup/html/` is a model of the style.

## What we build, and for whom

Two things stand on this code: the browser **Fezzik**, and later **a platform for desktop applications made of web pages, like
Electron**. So the engine is a library that other programs embed, and the browser is its first user. That gives rules:

1. **No state of its own.** No module-level `var`. What lasts lives in an object that the caller holds. Two engines, with
   different settings, work in one process.
2. **No host access by itself.** A package never opens a file, a socket or a window, reads a clock or draws a random number.
   It takes an interface (`FontSource`, a `Loader`, a `Clock`) from its caller. Only `fezzik.net`'s and `fezzik.font`'s
   modules named `host_*` and the application touch `runtime`.
3. **An embedder can step in** where Electron lets it: custom URL schemes, looking at and changing requests, scripts that run
   before the page's, objects handed from the host to the page, messages both ways, permission questions, dialogs, new windows,
   downloads. Leave a seam there; never decide it deep inside.
4. **No language is special.** Pages run JavaScript and, natively, Loup (`<script type="text/loup">`). So `dom` knows no script language: it
   works on node numbers and plain values, and calls listeners through an interface. `fezzik.js` knows nothing of the DOM. The bindings of each
   language stand in `engine`, on top of both.
5. **Untrusted input.** Pages are hostile. No input may crash, hang or exhaust memory: bound every loop, depth and allocation, and
   answer an error or the standard's recovery.

## Layout of the repository

`packages/fezzik/<name>/` is the package `fezzik.<name>`. (Names under `loup.` are reserved for Loup's own packages.) Imports use the full
name: `from fezzik.base.units import (LU);`. The roots are `packages/` here and `source/packages/` of Loup, by `LOUPPATH`.
`app/` is the browser.

| Package | Contents |
|---|---|
| `base` | the shared types: layout units, colours, paths, bitmaps, glyph runs, the display list, `ComputedStyle` |
| `encoding`, `url` | the Encoding and URL standards |
| `compress`, `codec` | inflate, Brotli, Zstandard; images |
| `css` | tokens, parsing, selectors, media queries, style sheets |
| `style` | properties, values, the cascade, the browser's own style sheet; makes `ComputedStyle` |
| `font` | font files, matching, shaping, web fonts |
| `layout` | boxes, lines, flex, grid, tables; makes the display list |
| `paint` | the rasteriser; turns a display list into pixels |
| `js` | JavaScript |
| `tls`, `net` | TLS 1.3 client; HTTP, cookies, cache |
| `dom` | mutation, events, ranges, forms, observers; no script language in it |
| `engine` | the embedder's interface (engine, page, loader, bridge), the JavaScript bindings and the Loup bindings |
| `ipc`, `sandbox` | messages between the browser's processes; what shuts a helper process in |
| `guest` | Loup as a language of pages |
| `access` | the accessibility tree and its three system sides |
| `profile` | history, bookmarks, downloads, settings, site permissions, open pages; on `storage` |
| `files` | storage, locks and downloads in real files |

`base` is shared by all. Only the lead changes it; ask for a change in your report, or work around it.

## The document

The DOM tree is `loup.html.tree`'s `HtmlTree`: nodes are numbers and their fields stand in parallel lists. Packages take `(tree, node)`.
Other data about nodes stands in lists or dicts of your own, by node number.

## Code

- `@mode(host.native)` first in every module, and `.lphc` as its extension (see File names). Loup source only: no C, no FFI.
- Layout lengths are whole numbers, 64 to the px (`fezzik.base.units`). No result may depend on the platform.
- Speed matters: prefer parallel `list[int]`, `bytes` and integer constants to many small objects; collect parts in a list and join
  them; no quadratic loops over input. A list, dict or struct is a VALUE: assigning it or passing it on may copy. Keep big ones in a class
  and mutate them in place through `modifier` methods.
- A `finalize` does its work itself, or calls only methods whose names no other class of the program has: with a common name such as `release` the
  compiler counts references around calls everywhere, and JavaScript ran four to six times slower (`docs/loup-findings.md`).
- One statement per line. A comment says what the code cannot; no change history.
- No stubs that pretend: what is missing is left out, answers an error, or is ignored as the standard says for unknown input, and
  is listed under "Not yet" in the package's `README.md`.

## Memory

Loup's native compilers lose memory in some shapes of code, and what a frame loses it loses sixty times a second. In code that runs for each event,
frame or page, write the right-hand column. The full list, `docs/loup-findings.md`, is not kept in this repository.

| Leaks | Does not leak |
|---|---|
| a small `struct` in lists, enum payloads, `if` and `match` values (loup#2595, loup#3526) | a `final class` with `pub let` fields; `operator ==` through `Equatable` |
| `f(l.slice(a, b))`; `trim(part(l))`, where both take and give lists of objects | `let s = l.slice(a, b); f(s)` |
| `let (a, b) = Maker(x).sizes(n)` (near loup#4073) | `let m = Maker(x); let (a, b) = m.sizes(n)` |
| `call().list`, also a text or a dict, that is kept: `let l = …`, `return …`, `for (x in …)`, `Some(…)`. The whole object is lost. As an argument or compared it is clean | `let o = call(); let l = o.list` |
| `Some(call())` and `Ok(call())` of a list or bytes; with the bootstrap compiler also `let l = call(); return Some(l);` | the list made in the function itself: `for (x in call()) { out.push(x); } return Some(out);` |
| `for (l in d.values())` where the values are lists (bootstrap) | `for (k in d.keys()) { for (x in d[k]) { … } }` |
| `let v = if (c) { textOrNone() } else { other() }` (bootstrap) | a method that puts the text into a field and answers a bool |
| `match (word()) { "a" => … }` on a string | `let w = word(); match (w) { … }` |
| `return if (c) { None } else { Some(t) }`, either way round, where `t` is a text, list, dict, tuple, struct or bytes, or an arm that hands on such an option: `t` (loup#2595). Clean: objects, numbers | `if (c) { return None; } return Some(t);`; a list or tuple that a call makes goes into a local first |
| `var out = ""; f(func(): int { nonlocal out; out = g(); … });`: the text that `out` holds at the end. Clean: numbers, lists, objects | `let out: list[string] = []; … out.push(g());` |
| `return match x { A(c) => Some(c.t), _ => None }`, also with a new text or an option that a call answers | `match (x) { A(c) => { return Some(c.t); } _ => { return None; } }` |
| `var v: string? = None; … v = Some(t);`, and then `match (v)` or `v ?? ""`. Clean: `v` handed on or returned, a list, an object | a text and a bool, or a function that answers the option |
| `match (if (c) { None } else { g() })`, `f(if (c) { None } else { g() })`, `let v = if (c) { None } else { g() };`, where `g` answers an option of a text (the first two also of a struct, the second also of an object) | `let v: string? = if …` for a text, `let v = if …` for a struct or object, then `match (v)`, `f(v)` |
| `f(Some(l))` and `f(g())` with an option of a list or bytes, and `let v = if (c) { None } else { Some([…]) }`. Clean: `let v = g(); f(v)` | a name first for what `g` answers; no option where an empty list says the same |
| `g(x) == Some(t)` with an option of a text; `if (v != None) { return v; }` | `match (g(x))`; `if (v.is_some()) { return v; }` |
| `func f(): (list[S], int)` with a struct `S`, also `S` itself or a dict of them in the tuple, and `list[(int, int)]` in it. Clean: lists of texts, of objects, of tuples with a text | a class or struct with these fields |
| `var now: dict[int, S] = {}; …; self.known = now;` with a struct `S`, and any other use of `now` as a whole: given to a function, named again, in a closure. Clean: `now[k]`, `now.keys()`, `return now` | `self.known = {}; for (k in now.keys()) { self.known[k] = now[k]; }` |
| `self.l[i] = S(…)`, `self.l.clear()` and `self.d.clear()` in a field that is a list or dict of structs, `self.d[k] = l` over a list of them: the old ones | `self.l = out;` with a list filled for it, `self.d = {}`; or a final class instead of the struct |
| `match (f(x)) { Some(l) => { for (y in l) … } }`, also `Ok(l)`, `l[i]`, `l.slice(…)`, where `f` answers an option or `Result` of a list: the list. Clean: `l` returned, given on, put into a field | `Some(l) => { let all = l; for (y in all) … }`. With structs or tuples in the list all forms leak: a final class for them, or the list alone and a field that tells whether it holds |
| `f(p.items)`, `o.f(p.body)`, `C(p.items)`, a list, dict or bytes, where that is the last use of a `p` that came out of a `Result` or an enum (`unwrap()`, `Ok(p) =>`, `Err(p) =>`, `E.V(p) =>`), also `p.x.items` (bootstrap) | a name first: `let items = p.items; f(items);`. Clean: texts, tuples, objects, what comes out of an Option |
| a function that answers a list or dict of structs, with `return [];` or `return g();` on one way and `return out;` on another: the structs. Clean: lists of numbers, texts, objects | the same local on every way: `if (bad) { out = []; } return out;` |
| `return if (c) { out } else { [] }` | `if (not c) { out = []; } return out;` |
| `s.byteAt(i)`, `s.scalars()` where `s` is not a parameter or a field (bootstrap, loup#2187) | `byteIn(s, i)`, `scalarsIn(s)` of `fezzik.base.bytes` |
| `var s = piece; s = f(s)` and `x = self.c.f(x)` with texts and objects (bootstrap) | `let next = f(s);` |
| `remove` or `pop` on a list or dict of structs or tuples that hold a text, list or object: the value taken out | a list or dict of a `final class` |
| `remove` on a dict of an interface's values, or of functions (bootstrap) | a small `final class` in the dict that holds the value. `clear` and `d = {}` are clean |
| a closure made in a closure and given straight to a method, `func() { o.each(func(x) { … m … }); }`: all that `m` holds (bootstrap) | a name first: `let act = func(x) { … m … }; o.each(act);` |
| a closure given straight to a method of an object in an inherited field, `self.vm.run(func() { … })` where a parent class declares `vm`, or `let v = self.vm; v.run(func() { … })`: the closure and all that it holds (bootstrap) | a name first, as above |
| `l.close(code, m.reason)` in a `match` arm over an enum's payload `m`, where `close` sets a field that is called `reason` too: the payload of every such message (Loup's own) | `let why = m.reason; l.close(code, why);` |
| `[k for (k in l) if (c)]` and `{k: d[k] for (k in d.keys())}` where `l` or `d` is a parameter: the parameter (bootstrap). One that names `self` crashes at its first call (bootstrap, loup#4263), as `self` in a closure does: `let m = self;` before it; `tools/self_closures.py` finds them, in tests too | a loop |
| in a class with a struct in a field `s` that holds a text or a list: `self.s.list = l`, `f(self.s.text)`, `o.m(self.s)`, and with the bootstrap compiler `self.s.n = 1` and `self.s.list.push(x)`: that struct in every object of the class, whether the method runs or not (loup#3360) | `var s = self.s; s.list = l; self.s = s;`, `let t = self.s.text; f(t);`, `let s = self.s; o.m(s);` |
| `return Some(s)` of such a struct (loup#2167) | `let o = Some(s); return o;` |
| `let (a, b) = f();` where a part is a text, list, dict or bytes; `return (g(), n);` where `g` makes a text (bootstrap, loup#2513); `return (match …, n);` or `if` for a text or list: then all that the function answers, by its other `return`s too | `let t = f(); let a = t.0; let b = t.1;`; the text gets a name before the tuple. Clean: numbers, objects, `for ((a, b) in l)`, tuples that go into a list |
| in a function that answers `string?`: `Some(if (c) { "" } else { t })`; `Some(t)` on one way out and another function's option (`return g();`) or `Some("…")` on another | `var t = ""; if (c) { t = …; } return Some(t);`; the other function answers "" for none, or its option is taken apart by `match` |
| `f(l.slice(a, b)).m()` with a list `l`: the slice | `let x = f(l.slice(a, b)); x.m()` |
| a list, or an object that is kept, given to a method of an interface; a struct given to a method of an interface that may answer it | the other side makes the object and answers it, and the caller fills it (`CacheStorage.place`); what is large goes beside the struct (`NetworkSession.lendBody`) |
| `Some(func(…) { … })` with a function inside that writes a `nonlocal` of it: the write is lost, silently (bootstrap, loup#4685) | the function gets a name first: `let f = func(…) { … }; Some(f)` |
| `match (r) { Ok(x) => { var said = ""; f(func() { nonlocal said; … }); … } }`: a `var` that is declared in a `match` arm, and written by a closure: the write is lost, silently, interpreted and native (bootstrap, loup#4597; right from Loup 1.36.3 on). Nor does a closure that only reads it see what the arm sets it to later | `var said = "";` before the `match` |
| `self.o!` on a field that is an Option of such a struct (loup#2837); such a struct assigned to a `T?` field (loup#4680) | `match (self.o) { Some(s) => … }`; `self.o = Some(s);` |
| `f() == g()` on new objects | `let a = f(); a == b` |
| `for (x in d.get(k) ?? [])` where `k` is missing | `let l = d.get(k) ?? []; for (x in l) { … }` |
| `func g(): list[R] { return f(); }` with a struct R, also `let l = f(); return l;`: the structs in it | fill a list of your own from it and return that |
| a list parameter handed on to a method of an interface: `func f(c: Cb, l: list[R]) { c.call(l); }` | call `c.call` where the list was made |
| a function that calls an `extern` itself: the texts, lists and objects in it (bootstrap, loup#2124) | a function of its own around the `extern`, `func sys_close(fd: int32): int32 { return raw_close(fd); }`. No `extern` of any file may be called `sys_…`: in a program with both, the compiler calls the `extern` in place of the function of that name (loup#4684), and of two `extern`s of one name it takes one for both |
| a struct, list, dict, bytes, tuple or enum answered through an interface, also in an Option or a Result (loup#2161, loup#1477): each call | an object of a final class that holds it, or an `edits` list that the method fills. Texts are clean |

Loup counts references, so objects that hold each other stay for ever unless one lets go: a parent and its child, a list of listeners and a listener
that holds its owner. Who makes such a circle gives it a `close()` that cuts it (`Document`, `Events`, `Forms`, the observers), and whoever ends the
document calls them all. The callback that is running needs a name of its own when `close` replaces it: `let held = self.callbacks[i]; held.call();`.

Give a variable, parameter or field the type of the class that declares the method you call, or of the last class of the chain. A class in
between that only inherits the method and has a subclass of its own never frees the texts and lists that the call gets or answers; if you hold such
a type, call through a function whose parameter has the declaring class's type.

A text of a message gets a name before it is handed on: `M.End(m) => { let why = m.why; self.note(why); }`. With `self.note(m.why)` Loup's versions
from 27 December on never free the message, body and all, once `note` or anything that it calls writes a field named `why`, of whatever class, or calls
a function value, and also when that arm is never taken (loup#4651). It strikes messages that the function has made, got as an answer or read from
a field; a message that is itself the parameter is freed, one in a field of an object that came as a parameter is not. The same strikes the whole
struct (`M.Ask(q) => { self.ask(q); }` where `ask` does `f(q.name)`) and a message that is itself a text, when it goes to a method of an interface
or a function value. The first is cured in `ask`: `let name = q.name;` at its top, and so on in what gets `q` from it; the second by a name in the
arm. One such place, also in a test that never runs, keeps every message of that type in the whole program. `tools/losses.py` finds the places, in
tests too.

Names of methods matter as well: a text, bytes, list, dict, struct or tuple that is made for a call through an interface is not freed when a method of
the same name is called elsewhere that takes something else in that place (`write`, `send`, `load`), for a text also when it takes another number of
values. A text or a list that is answered is not freed when the other method answers a number, a bool or an object, a text also when it answers an
enum. An enum that holds something, `Result` above all, is not freed when the other answers anything but an enum, also nothing. For answers it is
enough that there is such a method, called or not. A parameter that is handed on, objects and `string?` that are given are freed, an enum too unless
the other method has no parameter in that place, and so is all that goes through a class. Give a method that takes or answers such a value often a name that no
other class has, as `keepValue` of `StorageBackend`, or call it in a small function that gets the value as its parameter, as `handArguments` does.
Give what `unwrap()` answers its type (`let d: SharedBytes = …`): without it every call on it counts as such a call. Both compilers do this, and the
loss grows with the size of the value.
`tools/same_names.py --all` lists such places; without `--all` it fails for the interfaces that were cured, and runs before each publication.

A `list?` that goes straight into a call, `count(found())`, is lost, whoever answers it: `let all = found(); count(all)`.

A closure that is kept uses no `bytes` of the function around it: compilers do not count it. Give it a `Held`, a `Packed` or a number.
`tools/byte_closures.py` finds such places.

When a closure calls a method on a local that it captures, give that local its type: `let s: string = "x" + str(n);`. Without it, if that is the last
one it captures, every enum that is given to a function value is lost, wherever in the program (bootstrap). A function value that is called often
takes the parts instead of a `Result`: `fn(bool, string)`, as `ReplyTo` in `engine/js_window.lphc` does.

With the bootstrap compiler a function that returns the list it got from `split` loses that list at each call. Push its items into a list of the
function's own and return that one, or call `split` where the items are used.

In a closure, give a `let` its type when it takes an element of a list by way of three or more fields and a list or dict of that element is used after
it: `let last: Frame = r.page.top.children[6]; last.children[0].hasPicture()`. Without `: Frame` the bootstrap compiler reads the list's own first
word as its element, and the program crashes.

**Never trade a leak for freed memory.** An inherited field `f` that holds an object, or an enum with one, is not always counted when it is taken as
`self.f`: give the class that declares `f` a method that returns it, and write `let x = self.fNow();`. `tools/soak/borrowed` finds the places that are
surely wrong, `--all` every use; `tools/losses.py` finds `remove`, `pop`, the closures, the comprehensions, the `Some(…)` in an `if`, the `f(p.items)`, the structs in fields, the externs with one name, the tuples, the options of texts and the slices of the table above; `tools/soak/kept` those of `call().list`, and `tools/soak/given` the interfaces that give lists. Tests pass over this; valgrind does not. Then measure:

    tools/soak/run [OPERATION...]        # what each time leaves behind
    tools/soak/run --engine ADDRESS...   # the same for loads in the real engine, with scripts
    tools/soak/sites OPERATION...        # which functions lost it, and invalid reads and writes (valgrind)
    tools/soak/growth APP                # what a finished application keeps for each round of new rows in a page

The two compilers do not lose the same: a sheet that cost 0.25 MB with Loup's own cost 4.9 MB with the bootstrap compiler. The application is built
with that one, so measure with `--bootstrap`.

## Porting

The reference is Ladybird at `be551dafe5b107d170a363701b37449495578306`, checked out at `/home/user/ladybirdbrowser/ladybird` in the
build container. Port from its Rust where there is Rust. Port the algorithm, not the text: leave out its FFI, its GC plumbing, its reference counting and its
IPC. The standards decide where it differs. A file that follows a file of the reference starts, after `@mode`, with

    # Ported from Ladybird (Libraries/LibURL/Rust/src/parser.rs), Copyright (c) 2018-present, the Ladybird developers.
    # BSD-2-Clause; see LICENSES/ladybird.txt.

Never copy from GPL or LGPL code. Name any other source, with its licence, in the package's `README.md`.

## Tests

What ships is compiled, so compile where possible (maintainer, 2026-12-24): a package is finished when it builds and passes natively.

    tools/native_test.py <package> [name part]    # the check that counts: the tests as one native program
    tools/native_test.py <package> [name part] --again    # runs the program of the last build once more, as for a test that fails now and then
    tools/native_test.py --own <package>          # the same with Loup's own compiler, which Fezzik ships with
    tools/native_test.py --libos <package>        # the same on Loup's own system layer; engine and app need it (Linux)
    tools/unpack_check.py [seed] [megabytes]      # after a change in compress: generated gzip, deflate, brotli and Zstandard bodies, every byte compared
    tools/t <package>                             # the interpreter: for a quick look, and to tell whose fault a failure is

Native traps that valgrind alone shows are at the end of `docs/loup-findings.md`: read them.

macOS and Windows are type-checked here and not run. On the first Mac, run the suites of `sandbox`, `ipc` and `process` before page processes are
switched on there, and `test_stack_of_a_page` first: the size of the main stack is a matter of the system.

What works on the interpreter and not natively is a fault of the compiler or of ours. Write it down in `docs/loup-findings.md` and go
round it. Never put a large bytes literal or list in the source: a native build turns it into one store per element. Use a text and
decode it at run time.

Few tests, for now: one `tests/<name>_test.lpscr` per package with the cases that show that the main path works. The large suites (WPT,
test262) come when the parts stand together.

## A change of `LOUP_COMMIT`

A new Loup is a new compiler, a new library and, for `guest`, a new part of the program. The suites of `process`, `js`, `engine` and the application do not
show all of that. Run as well:

- `packages/fezzik/guest/tools/check build`, all cases. `guest` compiles Loup's front end and interpreter in, and is the host of `web.dom`, `web.js`,
  `web.storage` and `web.components`. Read before that what changed in `source/testsites/loup-web.js`, in those modules and in `interface WebHost`:
  a call that the host does not know is no error of the build. `check` covers the package and not `engine/guest_world.lphc`.
- The native tests of every other package, not only of those four.
- `--own` (the compiler that Fezzik ships with) and `--libos`: the bootstrap compiler proves nothing about them.
- `js/tools/conformance.py`, and `js/tools/test262.py` against the counts of the last time: wrong code shows there first. `js/tools/speed.py` with LTO on.
- Memory: `tools/losses.py`, `tools/soak/run`, and valgrind on the application with a page that loads, sends and stores. A new compiler can free too
  early or not at all, and tests pass over both. Look also whether the ways round in the table under Memory are still needed.
- `process/tools/hostile` and `sandbox/tools/hostile`: they rest on the system calls that the runtime makes.
- The type check of the application for macOS and Windows.

## Each package's README.md

What it does, its public functions with one line each, "Not yet", and the sources. Under a page.

## File names

The extension states the mode (maintainer, 2026-12-24). Fezzik is a compiled product, so its modules, parsers and engine alike, are host-compiled:
`.lphc` with `@mode(host.native)`. `.loup` with `@mode(host.dual)` is only for a module that is meant to be used by scripts too; there is none now.
Tests are `.lpscr`; `tools/native_test.py` compiles them.

Every class, struct, enum and interface has a name of its own in the whole program; `tools/type_names.py` finds those that do not.
No field has the name of a field of a parent class; `tools/fields.py` finds those that do, and runs before each publication.
Every method of `Embedder` stands in `WatchedEmbedder` too; `tools/watched.py` finds those that do not.

## Building fast

Large builds (app, engine or js tests, soak) go through `tools/big_build COMMAND…`, which lets one run at a time: the last step of `loup-llvm` needs up to 7.7 GB.

A native build spends most of its time in link-time optimisation. While working, set `LOUP_NATIVE_LTO=off` (and `LOUP_NATIVE_CODEGEN_UNITS=2`);
measure speed only with it on. `LOUP_BUILD_ENTRY_ONLY=1` checks each module once and not again as an entry of its own.

`--separate` keeps an object for each module in `.loup-cache` of the project and compiles only what changed; the checks still read the whole
program each time. `tools/native_test.py` uses it. Without effect on Windows so far.
