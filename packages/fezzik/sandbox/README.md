# fezzik.sandbox

Shuts a helper process in, so that a hostile page that takes it over is meant to reach nothing. macOS and Windows have never run. Loup source only; needs no other package.

`fezzik.sandbox.profile` — `pageProfile()`, `decoderProfile()`, `networkProfile(readPaths, writePaths)`.

| Profile | May |
|---|---|
| page | use its memory, clocks, random numbers, and the channel it was started with; it can receive descriptors |
| decoder | the same, and it receives no descriptors through a message |
| network | also: internet sockets (TCP and UDP, never to listen; the options that Fezzik and the C library set), and the files that the profile names |

`fezzik.sandbox.linux`, `.macos`, `.windows`

- `enterSandbox(profile): Result[void, string]` — for the process that calls it, for good. **Err means: not safe, end.** It comes first in `main`: before any
  thread, before anything that others wrote is read. On Linux it closes every descriptor but 0 to 3.
- `enterSandboxAndReport(profile): Result[SandboxReport, string]` — the same; `enforced` and `missing` (second walls that this system lacks) in words.

`fezzik.sandbox.process_linux`, `.process_macos`

- `startSelf(arguments, channel, keepOutput): Result[int, string]` — starts this program again; `channel` becomes its descriptor 3
  (`CHANNEL_DESCRIPTOR`). On Linux its environment holds only the number of the process that started it, and `enterSandbox` ends a helper
  whose parent has gone, as the system does later; on macOS it is empty. Unless `keepOutput` it has no output: a terminal can be read
  through its output descriptor. Nor does it get anything else that is open. On Linux 5.11 and later this marks every descriptor of the calling process from 4 on as one that no program
  started by it gets; an application that means to hand one on to a program of its own has to give it a new mark after that.
- `helperEnd(pid, wait): int?`, `endHelper(pid)`.

On Windows `startSandboxed(profile, arguments, channel): Result[WindowsHelper, string]` starts and shuts in at once; `channelOf(arguments)`, `helperEnd`, `endHelper`,
`closeHelper`.

`fezzik.sandbox.memory` — memory by address, for the packages that call the system.

## What holds a process

| | Always, or Err | Where the system has it |
|---|---|---|
| Linux, x86-64 and arm64 | no new privileges; no capabilities; a system call filter that names what is allowed; not traceable; no core file; 1024 descriptors; 6 GB of memory (page; its starter sets less) or 4 GB (decoder), counted where it can be written, used or not, and what is written can neither be made read-only nor grow by `mremap`, with 320 GB or 8 GB of addresses; a page process has a main stack of 8 MB; for the network process Landlock | namespaces of its own (page, decoder); Landlock (page, decoder) |
| macOS | Seatbelt, nothing allowed by default; no limit on memory; a page process has a main stack of 8 MB | |
| Windows | an AppContainer of its own without capabilities, and without the rights that all apps have (page, decoder); nothing of the environment but `SystemRoot`; a job of one process, with 6 GB of memory (page; its starter sets less) or 4 GB (decoder); no child processes; a page process has a main stack of 8 MB, by the program's header | no new code; strict handle checks; no extensions; libraries of this machine only |

**Checked:** Linux x86-64, kernel 6.18, as root with and without capabilities. `tools/hostile` tries 49 things in each profile: files, sockets, processes, tracing,
devices, memory that runs. It first does those that are harmless without a sandbox, to show that they work there (as root). The refusals of the system
were tried too, with `strace` faults: without Landlock, filter, capabilities call or closed descriptors the answer is an error, as it should be.
arm64: the filter's rules by `tests/`, not on a machine. **macOS and Windows have never run**: they are type-checked, no more, and
`fezzik.process` starts no helper there.

    cd tools/hostile && loup-bootstrap build --target native -o hostile && ./hostile

## Not yet

- Threads in a helper. The filter refuses them.
- Linux: what files are called and how large they are can still be seen by the network process (Landlock does not hide it). Host names resolve
  by DNS over the network only: no local resolver over a Unix socket.
- macOS: a helper does not end with its parent, only with its channel, and one that computes looks at that late: a script after 5 s, a long step of the engine
  itself when it is over. Built for arm64 only.
- The network process may ask servers on this machine as well.
- Windows: files for the network process; keeping helpers from the window system (they are the same program, which links user32); a browser that itself
  runs in a job may be refused the desktop limits, and then no helper starts. While `startSandboxed` runs,
  no other thread may start a program that inherits handles. The program has to be where AppContainers may read it.
- A GPU profile.

## Sources

Written from the documentation of the systems. What each profile needs, and what to look out for, was compared with Ladybird's `Libraries/LibSandbox`
(BSD-2-Clause); no code was taken over.
