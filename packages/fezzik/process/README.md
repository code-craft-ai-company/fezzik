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
- `remote.RemoteSettings`: `most` processes (12), above which tabs of one site share one, and never two sites; `mostRuled` (8): more for pages under the
  rules of a sandbox, which never share; when all are taken, a further one shows an error page; `share`: see "Tabs that share a process"; `spare`: one stands ready;
  `memory`: what a page process may hold; `home`: the user's home folder when it is not the system's; `limits`: see below; `hosts`, `hostHint`: the hosts that may be asked, as `HostList.add` of `fezzik.net` takes them. **Without them none is asked**; `setHosts` changes them.
- `local.LocalEngine(engine)`: the same interfaces over `fezzik.engine` in this process.
- `port`: the interfaces `PageEngine`, `EmbeddedPage` and `EngineMaker`. `evaluateText` and `searchText` answer through a function.
- `network_pool.PoolFetcher(system, settings, most)`: requests in up to `most` network processes. `fetching.DirectFetcher()`: in the browser process, which waits
  for each.
- Web sockets and bodies that come in parts are streams (`lines`, `page_lines`): the page reads them while the server sends, and a server waits when
  the page does not read. They need a fetcher that `offersStreams`, as `PoolFetcher` does.
- `RemoteSettings.loup` (off), `loupMemory`, `mostLoups` (8 at a time): Loup in pages. The browser starts `fezzik-loup`, the file beside its own program, for each page process whose pages have a script
  in Loup, and gives that process the connection (`MessageEmbedder.loup()`). It ends the program when the page's process ends or gives it up, and when it holds too much
  memory, which does not count for the page's process; one process gets 20 at most. On Linux alone so far.
- `linux.LinuxProcesses(keepOutput)`, `macos.MacProcesses(keepOutput)`, `windows.WindowsProcesses()`: the `ProcessSystem`. The last two refuse to start any (Not yet).

## What a page process is not believed

**This is the design. Nobody outside the project has reviewed it yet (`specs/browser`, tasks.md br.55).** The browser has it switched on for Linux and off for macOS and
Windows, where it has not run.

The browser process fixes the site of a process before it hears of a page, for good; one without a site never gets a document from the web. It holds which
documents each page has, from the answers that it delivered itself. By that it checks:

- cookies: only of the process's own site, and never the `HttpOnly` ones for a script; `Set-Cookie` never reaches a page;
- storage: partition, origin and top site are the browser's own; a key of another origin ends the process; each origin has a limit on disk. Frames in
  a file or in a page without an origin keep their things in the page's process, and have no place here. The empty page of a tab that a script opened has
  the storage of the document that opened it;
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
- shared connections and cached answers: a request goes by the origin of the page in the tab (`Request.topKey`), which has to be one that the browser
  delivered. A page without an origin names itself; the browser puts its own number for that process and tab before the name, so it is nobody else's;
- redirects: of the way that servers send a request on, the page's process hears origins only, for its policy; the address of a sheet after it is made up (`moved`); of a redirect that nobody follows it
  hears neither address nor headers. An address has at most 64 KB, the headers of a request 256 KB;
- the application's own scheme: a process gets what `Embedder.serve` answers for addresses of its own origin, and otherwise only an answer that
  allows it by `Access-Control-Allow-Origin`. This goes for scripts, styles, pictures and frames alike;
- addresses: whatever a page names is parsed first and handed on written out in full; what is no address, `view-source:` and paths of Windows are refused;
- the address of the tab: the one that the browser delivered, or a change of it within the origin. A name and a password in it are never shown;
- trust (`PageOptions.trustedOrigins`), permissions and the clipboard: by the origin of the tab. A page with trusted origins has a process for its one origin.
  A process that has shown a frame of another site, or of another origin when it is for one, has none of them any more, and gets no further page.
  Permissions and the clipboard are for a process that has only ever had documents of one origin: a frame of a sub-domain ends them. A tab that goes
  to another origin of its site gets a new process for that, as long as there are fewer than `most` and it is alone in its own;
- windows and choices: one window, and one choice (files, a list, a date, a colour), for each press of a button or a key that the browser itself saw,
  within 5 s;
- downloads: a page may start one by itself after the user went somewhere, and then one for each such press. A process has 16 places for files that are not
  filled yet, which are free again when it ends;
- redirects: a page has 10 s to say whether a request may follow one, else it ends. When all network processes are taken, a request that stands still loses its
  place to another site: after 1 s when it waits for the page, after 10 s when it waits for the server;
- dialogs: the browser counts them. After `stopDialogs` none comes, and no other question or list, until the user, not the page, takes the tab to another address;
- the places where an origin keeps IndexedDB and caches: one process at a time has each (`ClaimPlace`), and no other reads or writes there until it gives it
  back, has no document of the origin any more, or ends. When the user clears a partition, the owner hears of it before it may write again;
- questions: 8 of a page wait at a time. That a script does not end, the browser says in its own words. Each is answered once, under a number of the browser's;
- the steps of a page's own part of the history: the page names them by numbers that rise, 1000 at most, and the browser keeps the address of each. It goes over
  those that a frame made by itself when the user goes back or forward, and gives up the ones that the engine gave up;
- the history: 500 entries, and all of the page that is there; the oldest go. While the user is on the way to another address, the page cannot send the tab elsewhere; of what the page itself wants one navigation is on
  its way at a time;
- the clipboard: one copy shortly after input in the page that is shown, and one paste shortly after the key for it. For a menu call `paste(text)`;
- the accessibility tree (`EmbeddedPage.access`), only of the page that a window shows and only while a reader is there: the browser asks for what is new and
  answers the reader from its own copy at once. It builds that from the root, each node once, under its own numbers, at most 50 000 of them and 1000 deep,
  with 16 MB of text; the place of the page and whether it has the keyboard it knows itself. What came it puts in in two steps and rests four times as long after each, for
  all windows together. What a reader does goes back by the node's number and counts as an act of the user (`page_access`, `access_mirror`);
- 12 requests at a time, beside the script; a document waits for its answer alone. What the engine gives up is given up in the browser process, too. Where a
  server sends a request on, the page's policy is asked: a script that runs for 10 s without looking at its network loses that request;
- what it takes: answers go through the socket in pieces, and a process that does not read gets no more of them. 256 MB may lie in the browser for one process
  and 512 MB for all, a request's body has at most 64 MB (as much under way for a process, 128 MB for all), an answer 128 MB, and 16 streams are open for all
  pages of a site (`RemoteSettings.limits`). An answer that does not fit beside those that the page has not read yet fails. One that asks on without reading
  is ended, and so is one that holds more memory than `RemoteSettings.memory` (4 GB, with what is swapped out and the tables of its pages); the browser looks
  once a second, and twenty times when a process is at half of that or grows fast, and on Linux the system gives it no more than half as much again, or just
  that where `/proc` hides other processes; a network process may hold `NetSettings.memory` (1 GB). 256 requests of a process may be under way. When all hold
  too much together, the largest process of the site that holds most goes. Of shared memory a page gets its pictures, which are used again at other sizes, and
  at most 256 MB of fonts, the same for all: a page process reads them there and has no copy.

A process that breaks a rule of the messages, dies, or says nothing for 30 s ends alone. Its tabs show an error page with a link to reload, at most three times a
minute by themselves. A network process has no files, and works for the servers of one
site only, so it never has the cookies of another; what it says of cookies counts for the host that it was sent to. Where an answer comes from the browser
knows by itself: a network process that names another address ends, and so does one that makes another request of a redirect.

`Embedder.readFile` and `readFileFor` run in the browser process: use `Files.read` and `Files.readFor` of `fezzik.files`, which open plain files only, up to a size.

## Tabs that share a process

Tabs of one origin and partition share a process, so that they have one IndexedDB. By origin and not by site, because permissions and the clipboard belong to
a process that has only ever had documents of one origin: tabs of two origins of a site would take them from each other. A process takes no further tab

- once it has had a document or a frame of another origin, or a text of the embedder;
- when it, or the new tab, is under the rules of a sandbox;
- while it does not answer, or when it holds half of the memory that it may.

What it costs: a script that is busy in one tab holds up the others of its origin, they end together, and they have the memory of one process. The setting
`share` turns it off. Above `most` processes the tabs of one site share, but never one under the rules of a sandbox. A tab that goes on to another origin leaves the
others for a process of its own while there is room; a page and the windows that it opened stay together.

Where one origin still has two processes, one of them has the database; the other waits for it a short while and is told when it is free.

A page that nobody sees (`showing(false)`) paints nothing. Every process that has a part of it is told, and one that it goes on to later before anything else.

## Checked

`tools/native_test.py --own process`: a small stand-in engine (`tests/stand_in.lphc`) in real sandboxed processes on Linux: load, click, scroll, sites and
history, a killed one, a page behind another tab, dialogs, the limits, memory, the network process, streams, the watcher, the list of hosts, and for each rule above a page that breaks it.
`tools/real`: `fezzik.engine` without JavaScript, in this process and in a sandboxed one. The pictures are equal pixel by pixel when the page is loaded, scrolled
and typed into. Build it through `tools/big_build` with `loup-bootstrap build --target native --backend llvm`; run it with `page.html`. **One check fails**:
`Page.caret()` of the engine answers None in a form field, sandboxed or not.
A frame of 1280 × 720 takes 11 to 16 ms longer than in one process: two copies of each pixel, one by one, until Loup has a bulk copy (loup#2291).

## Not yet

- What a script of another site imports by a relative address after a redirect starts at the address that the page asked for, not at the last one.
- macOS and Windows have only been type-checked, so no helper starts there: `ProcessSystem.refusal()` says why, and `start` answers with it. A program asks it first
  and shows its pages in its own process then. To try them: `MacProcesses(keepOutput, isTrial = true)`, `WindowsProcesses(isTrial = true)`. Windows polls every 4 ms.
- Frames get no processes of their own.
- A file (`Content-Disposition: attachment`) from another origin of the same site goes to the process of the page that asked for it.
- `document.domain = ...` changes nothing and throws nothing.
- Messages between windows whose pages are in different processes (`postMessage`) have at most 5 MB and 200,000 values each; what would make more than 16 MB
  wait for a process is lost. `focus()` reaches only windows whose pages are in the same process, and a window
  elsewhere cannot send the frame that opened it to another address. Of `Cross-Origin-Opener-Policy`,
  redirects and `-Report-Only` are not looked at; `Cross-Origin-Embedder-Policy` does nothing.
  A window that a frame opens from a page with `same-origin` has no opener, also when the frame is of the same origin. A window that has parted
  from others may stay in one process with them.
- 1.2 MB over a web socket and back take about 1 s: bytes are copied one by one (loup#2291).
- `bufferedAmount` of a web socket there says only what the script sent since the last look, not what waits for the server; and a message of more than
  16 MB ends the socket when the network process does not take it at once.
- Sound (`Embedder.audio`) does not reach a sandboxed page, and `PageOptions.loupGrants` have no effect there.
- A reader gets the lines of a text exactly, and within a line places as if every letter were as wide as the others; after a scroll all places are
  told anew within some tenths of a second.
- Two processes of one origin cannot have its IndexedDB at the same time. Later the browser process is to own the databases, and page processes ask it.
- Uploads of a page beyond 64 MB fail, and so does one value beyond that in IndexedDB or a cache. A longer file that the page makes itself comes in
  parts (`Embedder.savePart`), a megabyte in one call and one or a few in a turn of the browser, and 2 GB for all that a process saves at a time. What
  the browser has whole it writes to its end when the tab closes; its own end waits up to ten seconds for that. When it ends abruptly, a `.part` file
  stays. With `DirectFetcher` the body of a request takes eight times its size in a native build for a moment. https promises (HSTS) are forgotten
  when the browser ends. A network process keeps its HTTP cache to itself.

Sources: the HTML Standard (origins, sites, navigation), RFC 6265bis (cookies), Fetch (CORS, response tainting).
