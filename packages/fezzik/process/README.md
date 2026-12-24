# fezzik.process

Pages in processes of their own. Each site (scheme and registrable domain) has its process, which enters the sandbox before it hears of any page; the
browser process keeps the cookies, the storage, the files, the history and the window. A process that ends gives all its memory back.
Another embedder can use it just as well: nothing here knows of the browser's window.

Needs `fezzik.engine` (interfaces; the engine itself only in `local`), `fezzik.ipc`, `fezzik.sandbox`, `fezzik.net`, `fezzik.storage`, `fezzik.font`.

## Use

A program starts itself again, so `main` first looks for a role:

- `page_role.runPageProcess(system, maker, arguments): int` when the arguments contain `ROLE_PAGE`. `maker` makes a `PageEngine` over the embedder it is given.
- `network_role.runNetworkProcess(system, connector, entropy, arguments): int` when they contain `ROLE_NETWORK`.

Then, in the browser process:

- `remote.RemoteEngine(system, embedder, fonts, fetcher, settings)`: a `PageEngine`. `pump()` handles what has come, `wait(ms)` waits for something, `running()`
  lists the processes, `setWatcher(watcher)` lets an event loop wake it instead of ticks.
- `remote.RemoteSettings`: `most` processes (12), above which tabs of one site share one, and never two sites; `spare`: one stands ready;
  `hosts`, `hostHint`: the hosts that may be asked, as `HostList.add` of `fezzik.net` takes them. **Without them none is asked**; `setHosts` changes them.
- `local.LocalEngine(engine)`: the same interfaces over `fezzik.engine` in this process.
- `port`: the interfaces `PageEngine`, `EmbeddedPage` and `EngineMaker`. `evaluate` and `find` answer through a function.
- `network_pool.PoolFetcher(system, settings, most)`: requests in up to `most` network processes. `fetching.DirectFetcher()`: in the browser process, which waits
  for each.
- `linux.LinuxProcesses(keepOutput)`, `macos.MacProcesses(keepOutput)`, `windows.WindowsProcesses()`: the `ProcessSystem`.

## What a page process is not believed

The browser process holds which documents each page has, from the answers that it delivered itself. By that it checks:

- cookies: only of the process's own site, and never the `HttpOnly` ones for a script; `Set-Cookie` never reaches a page;
- storage: partition, origin and top site are the browser's own; a key of another origin ends the process;
- files: only when the page's own document is a file, or the user chose them;
- hosts: every request and every redirect is held against the list here, and again in the network process, which begins with an empty one. No message of
  a page changes it;
- requests: the origin is put in by the browser; an answer that the page may not read arrives without its body;
- dialogs, permissions and messages to the embedder: with the origin that the browser knows.

A process that breaks a rule of the messages, dies, or says nothing for 30 s ends alone. Its tabs show an error page with a link to reload, at most three times a
minute by themselves. A network process has no files; what it says of cookies counts for the host that it was sent to.

## Checked

`tools/native_test.py --own process`: a small stand-in engine (`tests/stand_in.lphc`) in real sandboxed processes on Linux: load, click, scroll, sites and
history, a killed one, a hostile one, dialogs, the limit, memory, the network process, the watcher, the list of hosts.
`tools/real`: `fezzik.engine` without JavaScript, in this process and in a sandboxed one. The pictures are equal pixel by pixel when the page is loaded, scrolled
and typed into. Build it through `tools/big_build` with `loup-bootstrap build --target native --backend llvm`; run it with `page.html`. **One check fails**:
`Page.caret()` of the engine answers None in a form field, sandboxed or not.
A frame of 1280 × 720 takes 11 to 16 ms longer than in one process: two copies of each pixel, one by one, until Loup has a bulk copy (loup#2291).

## Not yet

- macOS and Windows have only been type-checked. Windows polls every 4 ms.
- Frames of another site run in the process of the page around them.
- An opener is lost when its window goes to another site; `location.replace` to another site adds an entry; scroll positions and form contents do not
  survive a change of process.
- Web sockets do not work in a sandboxed page, not even to a host on the list: there is no message for them.
- Audio, the accessibility tree and Loup's grants do not reach a sandboxed page.
- Two processes of one origin do not see each other's changes to an open IndexedDB.
- Bodies arrive whole, not as a stream. https promises (HSTS) are forgotten when the browser ends. A network process keeps its HTTP cache to itself.

Sources: the HTML Standard (origins, sites, navigation), RFC 6265bis (cookies), Fetch (CORS, response tainting).
