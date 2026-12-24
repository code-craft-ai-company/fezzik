# Found in Loup while porting

Faults of the pinned Loup (bootstrap compiler unless said otherwise), each worked around here. To be reduced to a small program and
filed there.

- `[*self.xs, y]` inside a method fails at run time: `self` is None.
- A comprehension whose range reads a field (`[0 for i in 0..self.n]`) crashes natively; on the interpreter `self` is None in a constructor.
- `if (c) { x } else { Radii() }`, a constructor call or an index in one branch, is typed `Any`.
- `[*a[0:n], *b[0:m]]`: E_OWN_UNKNOWN_TYPE natively.
- Native builds of the bootstrap compiler do not lower `net.tcp`, `text.toBytes`, `list.sort(cmp)` and `set[T]` (loup#962).
- Test threads overflow their 2 MB stack with a crash, not a `StackOverflowError`.
- `loup.crypto` is not constant-time, and has no SHA-1 (the WebSocket handshake needs it).
- Native, speed: passing a list field to a method of the same object, or `a.pixels` as a read argument beside another list as `edits`, copies the
  whole list on every call. Pass the object and index inside.
- Native: `list.reverse()` on a list of class objects does not build (E-BUILD-NATIVE).
- `self` captured in some closures is None at run time; `let me = self` first.
- Native builds reject `is_empty()` in many places; `length() == 0` works.
- `loup.ui` on macOS and Windows: one window, no IME, no native file dialogs, no sleep when idle.
- A native build turns a bytes or list literal into one store per element, which clang then takes minutes over (122 KB: 220 s).
- `list.reverse()` does not build natively for lists of numbers either.
- "May write" facts are merged by method name over the whole program, so a method can break narrowing in unrelated code.
- Natively missing: `.map` on a list literal, slices of `bytes`.
- Loup's permissions leave `execShell`, `exit` and the environment open to a script under `--deny-all`; only `fezzik.guest`'s own guard blocks them.

## Freed memory in native builds

Filed there already: loup#3597.

`bytesFromInts` is the identity in a native build, and two places forget to count the list that it hands on when the list is a field.
Shown under valgrind, bootstrap compiler, commit in `LOUP_COMMIT`:

```loup
func f(n: int): bytes {
    let b = Box(n);
    return bytesFromInts(b.out);                      # freed with b, then read
}
func g(n: int): Resp {
    let b = Box(n);
    return Resp(body = bytesFromInts(b.out));         # the same
}
```

`let r = bytesFromInts(b.out); return r;`, `Ok(bytesFromInts(b.out))` and a local list in place of the field are right. So: never
`bytesFromInts(x.field)` straight in a `return`, a constructor's argument or an assignment to a field; give it a name first.

Also met natively: `list + [classObject]` crashed; `==` on enums that hold `bytes` is false; `map`, `filter`, `any` on class fields do not build.

- A method named `finalize` counts as a destructor: the class becomes slow natively, and an error may be raised at exit. Use another name.
- Any use of `self` in a comprehension, range or element, loses it. An element that captures outer float locals fails natively with
  `E_OWN_UNKNOWN_TYPE`. Use a loop.

A list or bytes field is freed twice when `f(p.field)` is the last use of a `p` that came out of a `Result` or an enum (found by the author of
`fezzik.ipc`): `match (make()) { Ok(p) => { let n = count(p.items); return n; } … }`. Name the field first: `let items = p.items;`.

`f(g(x)?)` frees the unwrapped value before `f` runs, with both compilers (checked with valgrind on the bootstrap compiler's program). The output
can still look right. Write `let m = g(x)?; f(m)`. Shown by `docs/loup-findings/unwrapped_argument.loup`. No issue found in Loup's tracker.

`debug.assert`'s `expectEq` makes a native build describe every class in reach, and fails for some (loup#587). Use `expect(a == b)` in tests.

`list.push(self.f)` stores freed memory, with both compilers (checked with valgrind), when `f` is a struct field inherited from a class of another
module. Name it first: `let f = self.f; list.push(f);`. Shown by `docs/loup-findings/pushed_inherited_field.txt`.

Reported by the author of `fezzik.style`, not reproduced by a small program: on the bootstrap interpreter `x with (a = true, b = if …)` gave 0.

Natively, `runtime.entropy()` and `io.fs` handles need `loup build . --runtime libos` (Linux only; reported by the author of `fezzik.engine`), and
`system.env.get` has no implementation: use `runtime.env("NAME")`. macOS and Windows need entropy by `extern native` (getentropy, BCryptGenRandom).

Bytes leak natively, with both compilers, about eight bytes for each byte: `let m = bytesFromInts(list); return m;` loses the list, and so does
`Some(bytes)` or `Ok(bytes)` (200 values of 100 KB: 156 MB instead of 13). `return bytesFromInts(localList);` is clean. Measured with
`docs/loup-findings/bytes_in_option.loup` (W=direct, copied or some). This is loup#4078 (open). `fezzik.base.bytes` now uses the clean form. For large
values, hand out an object that holds the bytes, or a plain `bytes` with a flag beside it, if measuring shows that this is clean.

A call after `*` in a list, `[*f(x), y]`, takes its element type from any function of the name `f` in the program: with `list[int]` here and
`list[string]` in another module a native program of either compiler crashes. Name it first: `let a = f(x); [*a, y]`. Shown by
`docs/loup-findings/spread_call_same_name.txt` (three modules); expected 12237 and 7.

**`let x = self.f;` does not count the object when `f` is an inherited field** that holds a class object or an `Option` of one, with both compilers
(valgrind). The same for `var x = …`, for `Some(self.f)`, for an element of an inherited list or dict (`self.list[i]`, `self.dict[k]`), and for
`let x = o.f;` from outside. When `f` gets a new object while `x` is in use, by an inherited method, by one of the class's own or by a plain
assignment, `x` is freed memory; the output can still look right. Strings, structs and whole lists are counted, and so are fields that the class itself
declares. `docs/loup-findings/inherited_object_field.lphc`. An inherited field that holds an enum with an object in it fails in `self.g = self.f;`.
**Do not trust that handing the field straight on is right.** `[self.f]`, `E.V(l = self.f)` and `f(self.f)` are in small programs; but
`self.clip = ClipShape.Ellipse(…, x = self.posX, …)` in `fezzik.style` left `posX` freed, both compilers, and no small program of ours shows why. What
was right everywhere: a method of the class that declares `f`, and its answer with a name: `let x = self.fNow();`. (Without the name,
`E.V(l = self.fNow())` leaks.) So a struct that becomes a class can break a subclass elsewhere: `tools/soak/borrowed` lists the places that are surely
wrong, `--all` every use. Beside loup#4117, where the field holds a struct and is pushed onto a list: there a `let` first is right, here the `let` is
the fault. loup#2432 is near by title.

## Leaks in native builds, and the shapes that are clean

Found with the tests and a page loader of net, tls and compress; each measured under valgrind with both compilers, which agree. Fifty loads of
one page of 110 KB over https in one process, none from the cache, own compiler, peak memory: 194 MB before, 15 MB now (one load: 14.4 MB). In hot code:

- A list that a function is given is lost when that function, or one that it passes the list on to, takes a slice of it or adds to it with `+`,
  even on a branch that is not run. Reading it and pushing its values is clean (`fezzik.tls.wire.partOf`).
- `f(x.slice(a, b))` loses the slice: name it first. A slice made inside the arm of a `match` is lost even with a name: call a function there.
- `for (x in b.toList())`, `let l = b.toList();` and `f(b.toList())` lose the list. Loop over the bytes: `for (x in b) { … x as int … }`.
- `return Some(g(x));` loses a list or bytes; `let l = g(x); return Some(l);` is clean for a list and not for bytes. All of the above are shown by
  `docs/loup-findings/list_leaks.loup`. Related, not the same: loup#1108, loup#2629, loup#2578 (bytes are a `list[int]` that every step copies).
- Bytes in an Option or a Result (loup#4078): an object that holds them is clean, straight, in both, and through an interface:
  `Result[Held, string]` with `fezzik.compress.held.Held`. Used by the decompressors (`gunzipHeld` and so on), the connections and media.
  `Ok(h.data)` out of such an object is clean too; `Some(h.data)` is not.
- `let r: Result[…] = match k { "a" => f(x), … }; match r { … }` loses what is in it. `match` a function that returns from its branches.
- `var out = R(); match e { E.F(r) => { out = r; } … } return out;` loses the object; returning from the arm is clean. So does `r = h.after(r)`
  with a method that may give back what it got: write `let q = h.after(r);`. Shown by `docs/loup-findings/object_from_match.loup`.
- A method called through an interface loses its answer when that is a list, bytes, a struct, an enum, a tuple, a `Result` or `Option[bytes]`
  (loup#2161, loup#1477). Clean: numbers, strings, objects, and an `Option` of an object, a struct, a string or a list.
- With Loup's own compiler `option ?? makeStruct()` loses the struct (near loup#3622).
- Bytes set as an element of a list (`self.words[i] = b;`) are lost, and so is a struct set from another element (`rows[k] = rows[k - 1];`) and
  each part of `x.slice(0, i) + [r] + x.slice(j, n)`. Objects in lists are clean.
- `match d.decode(p) { Ok(b0) => { var b = b0; … } … }` loses the object; `Ok(b) => { … }` is clean. `let b = d.decode(p).unwrap();` in a loop
  loses it too.
- `return Ok(self.run(p));` loses the object when `run` is abstract; `let f = self.run(p); return Ok(f);` is clean.

From the page engine (`tools/soak`), by small programs. The issue numbers are the nearest by title; their programs were not compared.

- `f() == g()` on two new class objects loses both, with both compilers. `let a = f(); a == b` is clean.
- `match (call()) { "a" => … }` on a string answer loses the string, both compilers. Name it first.
- `return if (c) { out } else { [] };`, and `if (c) { return out; } return [];`, lose the local list `out` when it is not the answer, both compilers.
  Empty it and return it.
- Structs are lost out of an `if` or `match` used as a value (loup#2595), out of an enum's payload that a `match` arm returns, by `list.pop()`, by
  `l[i] = v`, and by a slice of a list of structs (loup#3526). The same with objects of a `final class` is clean. (Own compiler.)
- `let (a, b) = Maker(x).sizes(n);` loses what a method of an object without a name answers, when that is a tuple, struct, list or Option (near
  loup#4073). `let m = Maker(x); let (a, b) = m.sizes(n);` is clean. (Own compiler.)
- `let l = call().list;` loses the object that was answered, and its lists. Name the object first. (Own compiler.)

## More from net, tls, dom, svg and wasm

- `x!` on an `Option[bytes]` throws MatchError, both compilers; `x.unwrap()` works. `docs/loup-findings/unwrap_mark_on_bytes.loup`.
- `list.slice(a, b) == [1, 2]` is false, both compilers. Compare the elements. `docs/loup-findings/list_slice_equals_literal.loup`.
- A method of one's own named `toText`, called on a struct out of an Option, gives garbage with Loup's own compiler. Use another name.
  `docs/loup-findings/method_named_toText.loup`.
- `[*captured, x]` in methods that call each other: E_OWN_UNKNOWN_TYPE, both compilers; `push` works. `docs/loup-findings/spread_beside_capture.loup`.
- `(d.get(k) ?? {}).get(j)`: E_OWN_UNKNOWN_TYPE with Loup's own compiler. Use `containsKey` and an index.
- A list or dict of an interface makes the bootstrap compiler refuse the build when anything in the program is shown as text (loup#587). Hold each
  in an object of a final class.
- Two modules with a private module-level `let` of the same name: the bootstrap compiler mixes them up ("call method join on a managed receiver").
- `if (o == None) { a } else { o.unwrap() }` is typed `Any` by the bootstrap compiler. Use `match`.
- An `Option[string]` where `Any` is wanted, as in `expectEq`, does not build with the bootstrap compiler (loup#959).

Reported by the author of `fezzik.access`, not reduced to small programs: natively lists leak in `return self.f(out)`, in
`for x in d.get(k) ?? []` and in tuples of lists.

`--runtime libos` cannot build a window: it does not define the C functions that loup.ui's Linux backends use (malloc, mmap, memfd_create, poll,
sendmsg, …; found by the author of `fezzik.engine`). So Fezzik is built by the libc route, and uses neither `runtime.entropy()` nor `io.fs` handles.

Loup's tracker has over 200 open issues that mention leaks (2026-12-24); most are of values inside Option, Result, tuples, structs and closures. Look
there before reducing a new one. First measure here, valgrind on the native tests of the own compiler, bytes lost of bytes allocated: css 385 KB of
1.5 MB, dom 232 KB of 1.0 MB, net 124 KB of 1.4 MB, url 14 KB of 0.4 MB.

## From the engine and the app

- **Two types of one name in different modules, both private, mix up natively** (own compiler): with a struct `Step` that holds a list in one
  module and any class or struct `Step` in another, `for (g in self.groups) { for (s in g.steps) { … s.added … } }` gives the list in `s` back
  though the struct still has it. The next walk reads freed memory: wrong numbers or SIGSEGV. A local with a written type does not help; another name
  does. `docs/loup-findings/same_type_name.lphc` with `_a` and `_b`. So in Fezzik a type's name is used once in the whole program, those of
  loup.ui included.
- **A loop over a list of structs that hold lists frees those lists natively** (own compiler), when the body of the loop may write the field that holds
  the outer list: the loop then walks a copy, and the end of the copy releases what the elements still hold. "May write" goes by names over the whole
  program. A method called `render`, `toString`, `to_string`, `repr`, `hashCode` or `compareTo` anywhere is enough, since every `list.push` is taken to
  call them. `docs/loup-findings/loop_copy.lphc`: 9,000 invalid reads in valgrind, no output that shows it. A local for the list or an index does not
  help. So: elements that hold lists are classes, and no method with one of those names changes fields. To look for it in a small program: build with
  `LOUP_OWN_NO_ELIDE=1`, which copies in every such loop, and run in valgrind. `LOUP_MAYWRITE_DUMP_ALL=FILE` writes what each name may write.
- **A socket in a class field ends the program natively** (own compiler, libc): `self.stream.write(data)` with `stream: TcpSocket` counts references
  of the socket as if its value were an address, as soon as any class of the program has a method `write` that gives a field a new object. SIGSEGV.
  `docs/loup-findings/socket_field.lphc`. `let s = self.stream; s.write(data)` is right.
- **A program's only class of a name takes the place of the prelude's interface of that name** (bootstrap compiler; Loup's own does it right). A private
  `class Index` in one module, and a class in another that says `implements Index[int, int]`, which never imports it: "type 'Index' expects 0 type
  argument(s)" and E_OPERATOR_MISSING. `docs/loup-findings/prelude_interface_name.lphc` with `_a`. It fails at build time, never silently. So no type of
  Fezzik is called like an interface of the prelude (`Index`, `IndexSet`, …). No issue found (2026-12-24); near are loup#2587 (closed, an imported
  class `Result`) and loup#2585 (closed, types named like built-in ones). Not filed.
- Memory of loup-llvm: for the app without JavaScript (408 modules) it stays under 2.9 GB until the end and then takes 7.6 GB within ten seconds,
  while it writes the `.ll` of 274 MB. It looks like the whole text being joined in memory; written in pieces the build would need less than half.
- loup.ui on macOS and Windows refuses to run its loop inside a handler (`UiError.Reentrant`); only Linux can wait there, as `confirm()` needs.

## Looked up in Loup's tracker (2026-12-24, 1,203 open issues by text, closed ones by search)

Already filed: `bytesFromInts` of a list with another owner is loup#3597; `Ok(bytes)` leaks loup#4078; `map` and `filter` loup#3525; SHA-1
loup#3889; AES not constant-time loup#3479; interface answers that leak loup#2161 and loup#1477; an `if` typed `Any` is near loup#4080.
No issue found: `f(g(x)?)`; `f(p.field)` out of a Result; `list.push(self.f)` with an inherited struct field; `[*f(x), y]` beside a function of the
same name; two types of one name. Nearest to the last: loup#3200, loup#3317, loup#4091 (same cause, a type found by its bare name; other effects).
All five fail with both compilers of the pinned commit, but for the last, which fails with Loup's own only.

Filed on 2026-12-24 after the user's go-ahead: loup#4116 `f(g(x)?)` with an enum payload (new since 1.36.1), loup#4117 a struct field that an
inherited method replaces, loup#4118 `[*f(x), y]` in a recursive `f`, loup#4138 two types of one name. Not filed: `f(p.field)` out of a Result, which
the 1.36.2 branch (lead/train2b 17c8742d) already runs right with both compilers.
