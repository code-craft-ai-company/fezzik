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
