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
  `memory`: what a page process may hold; `home`: the user's home folder when it is not the system's; `limits`: see below; `hosts`, `hostHint`: the hosts that may be asked, as `HostList.add` of `fezzik.net` takes them. **Without them none is asked**; `setHosts` changes them.
- `local.LocalEngine(engine)`: the same interfaces over `fezzik.engine` in this process.
- `port`: the interfaces `PageEngine`, `EmbeddedPage` and `EngineMaker`. `evaluate` and `find` answer through a function.
- `network_pool.PoolFetcher(system, settings, most)`: requests in up to `most` network processes. `fetching.DirectFetcher()`: in the browser process, which waits
  for each.
- Web sockets and bodies that come in parts are streams (`lines`, `page_lines`): the page reads them while the server sends, and a server waits when
  the page does not read. They need a fetcher that `offersStreams`, as `PoolFetcher` does.
- `linux.LinuxProcesses(keepOutput)`, `macos.MacProcesses(keepOutput)`, `windows.WindowsProcesses()`: the `ProcessSystem`.

## What a page process is not believed

**This is the design. It is unfinished and has not been reviewed to the end, so do not rely on it for isolation yet.** The browser keeps it switched off.

The browser process fixes the site of a process before it hears of a page, for good; one without a site never gets a document from the web. It holds which
documents each page has, from the answers that it delivered itself. By that it checks:

- cookies: only of the process's own site, and never the `HttpOnly` ones for a script; `Set-Cookie` never reaches a page;
- storage: partition, origin and top site are the browser's own; a key of another origin ends the process; each origin has a limit on disk;
- files: a process for files belongs to the one that the browser opened. It reads that and what lies beside it or below, nothing whose name begins with a
  dot, and only itself when it lies in the home folder, above it or in the root (`files.pages`). `Embedder.readFileFor` looks at the file behind the name,
  so no link leads out. A link to another file goes to a process of its own. Once such a page shows a frame of the web it reads no more files. Pages of
  the web open no files but those that the user chose for them;
- hosts: every request and every redirect is held against the list here, and again in the network process, which begins with an empty one. No message of
  a page changes it;
- requests: the origin and the page around it are put in by the browser; an answer that the page may not read arrives without its body; an answer
  for the tab from another site goes to another process. Only a GET for the address that the user named counts as the user's own, and one that a page of
  another site brought the user to does not, also when the user loads it again; what goes to a server without its consent has the methods and headers that
  Fetch allows for it;
- addresses: whatever a page names is parsed first and handed on written out in full; what is no address, `view-source:` and paths of Windows are refused;
- the address of the tab: the one that the browser delivered, or a change of it within the origin. A name and a password in it are never shown;
- trust (`PageOptions.trustedOrigins`), permissions and the clipboard: by the origin of the tab. A page with trusted origins has a process for its one origin.
  A process that has shown a frame of another site, or of another origin when it is for one, has none of them any more, and gets no further page;
- questions: 8 of a page wait at a time. Each is answered once, under a number of the browser's;
- the history: while the user is on the way to another address, the page cannot send the tab elsewhere; of what the page itself wants one navigation is on
  its way at a time;
- the clipboard: one copy shortly after input in the page that is shown, and one paste shortly after the key for it. For a menu call `paste(text)`;
- what it takes: answers go through the socket in pieces, and a process that does not read gets no more of them. 256 MB may lie in the browser for one process
  and 512 MB for all, a request's body has at most 32 MB (64 MB under way for a process, 128 MB for all), an answer 128 MB, and 16 streams are open for all
  pages of a site (`RemoteSettings.limits`). One that asks on without reading is ended, and so is one that holds more memory than
  `RemoteSettings.memory` (4 GB); a network process may hold `NetSettings.memory` (2 GB). Of shared memory a page gets its pictures, which are used again at other sizes, and at most 256 MB of fonts, the same for all.

A process that breaks a rule of the messages, dies, or says nothing for 30 s ends alone. Its tabs show an error page with a link to reload, at most three times a
minute by themselves. A network process has no files, and works for the servers of one
site only, so it never has the cookies of another; what it says of cookies counts for the host that it was sent to. Where an answer comes from the browser
knows by itself: a network process that names another address ends, and so does one that makes another request of a redirect.

`Embedder.readFile` and `readFileFor` run in the browser process: use `Files.read` and `Files.readFor` of `fezzik.files`, which open plain files only, up to a size.

## Checked

`tools/native_test.py --own process`: a small stand-in engine (`tests/stand_in.lphc`) in real sandboxed processes on Linux: load, click, scroll, sites and
history, a killed one, dialogs, the limits, memory, the network process, streams, the watcher, the list of hosts, and for each rule above a page that breaks it.
`tools/real`: `fezzik.engine` without JavaScript, in this process and in a sandboxed one. The pictures are equal pixel by pixel when the page is loaded, scrolled
and typed into. Build it through `tools/big_build` with `loup-bootstrap build --target native --backend llvm`; run it with `page.html`. **One check fails**:
`Page.caret()` of the engine answers None in a form field, sandboxed or not.
A frame of 1280 × 720 takes 11 to 16 ms longer than in one process: two copies of each pixel, one by one, until Loup has a bulk copy (loup#2291).

## Not yet

- macOS and Windows have only been type-checked. Windows polls every 4 ms.
- Frames get no processes of their own.
- An opener is lost when its window goes to another site; `location.replace` to another site adds an entry; scroll positions and form contents do not
  survive a change of process.
- 1.2 MB over a web socket and back take about 1 s: bytes are copied one by one (loup#2291).
- Audio, the accessibility tree and Loup's grants do not reach a sandboxed page.
- Two processes of one origin do not see each other's changes to an open IndexedDB.
- Uploads of a page beyond 32 MB, and what it stores or downloads by itself beyond 64 MB, fail. An embedder that looks at requests gets their bodies as
  `bytes`, which take eight times their size in a native build for that moment. https promises (HSTS) are forgotten when the browser ends. A network process keeps its HTTP cache to itself.

Sources: the HTML Standard (origins, sites, navigation), RFC 6265bis (cookies), Fetch (CORS, response tainting).
