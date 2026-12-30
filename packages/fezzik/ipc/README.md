# fezzik.ipc

Messages between Fezzik's processes, and pictures and bytes in memory that two of them see. The same code runs with both ends in one process. Needs
`fezzik.base` and, between processes, `fezzik.sandbox`.

`messages.txt` declares every message, with the bounds of every field; `loup_messages.txt` those between a page and the program that runs its Loup. `tools/gen_messages.py` makes `messages.lphc` (and `tests/samples.lphc`) from it;
`--check` tells whether they are stale. To add a message: write it there, run the script.

| Connection | Host | Guest | Messages |
|---|---|---|---|
| `Site` | the browser | the process of a site's pages (`SiteHost`, `SiteGuest`) | `ToPage`, `FromPage`: what `fezzik.engine.embed` and a page offer |
| `Worker` | the browser | a network process | `ToWorker`, `FromWorker`: one request at a time, with its cookies; each redirect is asked for |

A sandboxed process cannot make shared memory. Its bytes come in parts of up to 1 MB (`IpcPart`, `AnswerPart`) before the message that names their `length`.
The browser sends the bytes of its answers the same way (`Portion`, with the id of the ask): whether a page gives shared memory back nobody could tell.

`Packed` of `fezzik.compress.packed`: bytes that lie for a while, one byte of memory for each; `bytes` takes eight in a native build. `packed(data)`, `bytesOfPacked(p)`,
`partOfPacked(p, from_, count)`.

`fezzik.ipc.messages` — for each connection X the classes `XHost(transport)` and `XGuest(transport)`:

- `tell(message)`, `ask(message): Result[int, string]` (the id), `answer(id, message)`. Err: this message has a value out of bounds, or the connection has ended.
- `receive(): Arrival?` with `id` and `message`; never waits. `wait(ms): bool`. `ended(): string`, "" while it lasts. `close()`.
- `XGuest.askNow(message, ms)` waits for the answer; what else comes lies by. The host has no such call: a hostile guest could hold it up.

`fezzik.ipc.endpoint` — `Endpoint(transport, outgoing, incoming, mayWait)`, what those classes stand on. `askAndServe(packet, server)` is for two ends that call
each other like functions, as a page and a script do: while one waits for its answer its `Server` does what the other wants, in the order in which it comes, and
may ask in turn. Answers come in the opposite order of the asks. The 51st ask inside of others is refused and the connection lasts; `Server.goesOn`
says how long to wait, whatever else comes; it counts from the outermost ask. The 50 are for each connection: a program with several of them that lead to each other
needs a limit of its own for its stack. While an ask waits, any call of the other end runs in the middle of the caller: it holds what it needs, and looks
again afterwards whether what it worked on is still there.

**A wrong message ends its connection, never the browser.** Each length, number, enum, flag, text (UTF-8), handle and the end of the message is checked; so is that
an answer was asked for, once, by that id. Too long a message, and one with handles that
its kind does not bring, is refused at its head. The browser takes none at all from a helper. The owner sees `ended()` and ends the helper.
What a *right* message says is still a claim: that the page belongs to that process, that the origin is of its site. The browser checks that.

`fezzik.ipc.shared` — `newPicture(source, width, height)`: `SharedPicture` with `put` and `take` of a rectangle of a `Bitmap`; `shareBytes(source, data)`: `SharedBytes`,
which nobody can change any more. Whoever has one closes it. `take` copies, and makes pixels opaque, so nothing that the other side does meanwhile matters.

`fezzik.ipc.transport` — the interfaces: `Transport`, `SharedMemory`, `MemorySource`, `Handle`. `Transport.receive()` answers None when nothing is there and when
the connection has failed; `fault()` tells which, "" for the first. `unsent()`: the bytes that wait because the other end does not read. Their implementations:

- `local`: `localPair()`, `LocalMemorySource()`. `LocalTransport.whileWaiting(pump)` names who works while this end waits.
- `linux`: `socketPair()`, `linuxTransport(descriptor)`, `linuxPair()`, `LinuxMemorySource()`; `macos`: `socketPair()`, `macTransport`, `MacMemorySource`; over `posix`.
  `PosixTransport.descriptor()` is for an event loop.
- `windows`: `pipePair()`, `WindowsTransport(pipe, peer process)`, which makes a handle of its own for that process, `WindowsMemorySource()`.
  Shared memory is created with an access list of its own; `tools/windows` tries on a machine that a handle to read gives none to write.

Descriptors that are made or received here are not inherited by programs that this one starts. On macOS they are marked in a second call: until then no other
thread may start one.

## Checked

`tests/`: each message there and back, cut at every byte, lengthened, and changed at every byte in three ways; the order of asks and answers; the stream. Interpreted, and
native with both compilers (`tools/native_test.py`, `--own`). `tools/native`: each message, big bodies and wrong memory over real sockets and memfd on Linux.
Both are clean under valgrind. `tools/demo`: a browser, a sandboxed page process, 20 shared pictures of 1280 × 720 there
and back in about 0.2 s without LTO; and a page process that lies and is cut off. **The parts for macOS (arm64) and Windows have never run**: they are type-checked, no more,
and whoever uses them starts no helper there (`ProcessSystem.refusal` in `fezzik.process`).

## What a native Loup program can do today

`extern native "c" func` calls any C function of a linked library, on all three systems, from Loup source alone; `Volatile[uint8]` … at an address reads and writes
the system's structures; `addressOf` gives callbacks. So all of this works without C: starting itself again with chosen descriptors (`posix_spawn`,
`CreateProcessW`), sockets that carry descriptors, shared memory, `prctl`, seccomp, Landlock, `unshare`, `sandbox_init`, AppContainers.
`asm` and the freestanding libOS were not needed.

To ask of Loup (each has a way around here):

1. **A list or bytes field is freed twice** in a native build when `f(p.field)` is the last use of a `p` that came out of a `Result` or an enum:
   `match (make()) { Ok(p) => { let n = count(p.items); return n; } … }`. Ours: `let items = p.items; count(items)`. **It matters to users of this package**:
   name a message's list or bytes field before passing it on.
   So is what `?` unwraps as an argument: `encodeToPage(decodeToPage(p)?)` reads freed memory. `let m = decodeToPage(p)?; encodeToPage(m)` is right.
   And one `expectEq` keeps a program with `Packet` in it from building (loup#587); compare with `==` inside `expect`.
2. A bulk copy between an address and a `list[uint32]` or `bytes`; a loop over each pixel or byte does it now.
3. Variadic C functions: on arm64 macOS their arguments go on the stack, so `fcntl` and `shm_open` are declared with six numbers too many.
4. A destructor that costs nothing where there is none: descriptors and mappings are closed by hand.
5. `extern native` asks for no permission in the manifest. Loup code of a page must never be built natively into a program; interpreted it has no such calls.

## Not yet

- An end whose socket is full keeps up to 32 MB (`packed`: one byte of memory for each) and 32 handles, then the connection ends; there is no message for "slower" but `Consumed` of the network.
- Bridge messages and page texts are bounded to 8 MB (the bridge in the engine allows 64 MB).
- Windows: waiting on several connections; `wait` looks every millisecond.

## Sources

Our own design. Ladybird's `Libraries/LibIPC` and the `.ipc` files in `Services/` (BSD-2-Clause) were read for what has to be sent; no code was taken over.
