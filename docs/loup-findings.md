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
`docs/loup-findings/bytes_in_option.loup` (W=direct, copied or some). Perhaps loup#3050. `fezzik.base.bytes` now uses the clean form. For large
values, hand out an object that holds the bytes, or a plain `bytes` with a flag beside it, if measuring shows that this is clean.

A call after `*` in a list, `[*f(x), y]`, takes its element type from any function of the name `f` in the program: with `list[int]` here and
`list[string]` in another module a native program of either compiler crashes. Name it first: `let a = f(x); [*a, y]`. Shown by
`docs/loup-findings/spread_call_same_name.txt` (three modules); expected 12237 and 7.
