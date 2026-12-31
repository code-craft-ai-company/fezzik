# fezzik.guest

Loup as a page language: compiles a `<script type="text/loup">` of a page and runs it in Loup's own front end and interpreter, natively, over
what the page offers (`PageHost`). The modules web.dom, web.storage, web.js, web.components and ui.web work as on Loup's Wasm runtime. This
package knows neither `fezzik.dom` nor JavaScript, and touches no file, network or environment by itself.

- `host`: `interface PageHost`: the DOM by node numbers, events, storage, timers, fetch, JavaScript both ways, custom elements, console. The
  comments say what each call means. `interface ModuleStore`: where the page's importable modules may be written.
  `GuestError(kind, code, message, file, line, column, frames)`, `render()`; `GuestResult`: `ok`, `exitCode`, `errors`.
- `runtime`: `GuestRuntime(host, grants, limits = GuestLimits(), store = None)`, one for each page.
  - `runScript(source, name): GuestResult`: in document order; `name` is the URL that errors show.
  - `invokeCallback(id, argument): bool`: a listener (the event's number), a custom element (the node), a timer (-1).
  - `invokeResponse(id, status, text): bool`: the answer to `PageHost.startFetch`. `invokeExport(id, text): string`: JavaScript calls Loup.
  - `releaseCallback(id)`: a listener is gone, a timer was cleared. `addNodes(out)` adds the node numbers that must keep their meaning.
  - `addModule(path, source): bool`: a script with `data-path`, before those that import it. `closeGuest()`: the page is over.
- `host`: `interface Guest`, the calls of `GuestRuntime`, and `interface GuestHome`, which opens one for each document: `GuestsHere(places)` in this
  program, `LoupLine` for a program of its own.
- `page_end`: `LoupLine(transport, clock, build)`, the page's end of a `fezzik.ipc` connection to that program; `ended()`, `closeGuest()`. The page waits while Loup runs. It believes
  nothing: a node has to be one that it has named to Loup, and whatever does not belong to a call ends the line. Then the
  page hears once that Loup has ended, and goes on without. When no answer comes in the time of a script and 10 s, `PageHost.keepsWaiting` says whether to
  wait on. What the page does for Loup within one call has the same limit: afterwards it refuses. A script may have 1 MB. This module does not contain the interpreter.
- `refused`: `RefusedHome(why)`, for a program that shows its pages in its own process: no script runs, each gets the error `why`.
- `loup_end`: `LoupHome(transport, home, program, build)`, `serveAll()`: the other end. `program/` is the program, `fezzik-loup`: descriptor 3 is its connection. Both ends tell their `build` first, and different ones go no further. It
  always enters the sandbox of a page's process first, and it ends with its connection, also while a script computes.
- `web_host`: `WebPage`: Loup's `WebHost` over a `PageHost`. `GuestLimits(time, depth, nesting, cells)`: 10000 ms, 200 calls
  deep, 500 for nested text, 20 million values. See "Stack".
- `guard`, `wrap`: what a page's program may reach, and how its text is made ready.

Errors go once to `PageHost.reportFault`, with the script's own lines and columns, and are in the `GuestResult`; the page goes on. `grants` are
Loup's permission names (`fs`, `net`, `proc`, `entropy`, …), none for a page of the web. A page may be entered again while a `PageHost` call runs.

How it works: a text in no file compiles in Loup only as a library, which drops the statements of the top level, so `wrap` puts each into a
function on its own line. Permissions do not cover every host function, so `guard` changes the compiled program: a host function that is not on
its list throws `CapabilityError`, `print` goes to the console, and loops and calls count steps. The interpreter keeps its web host, permissions
and function names in module variables: with two pages in one process the last one set would serve both, with its rights and its document. So
every entry sets them, and sets them again after each call to the page. That holds on one thread only.

Stack: 200 calls of a page's functions take about 0.3 MB of the native stack in an -O2 build and 5.6 MB in one with `LOUP_NATIVE_CODEGEN_OPT=0`; what
a call is nested in within its statement does not count. Text nested up to `nesting` takes between 4 and 4.5 MB while it is compiled. While a script
waits for the user, other pages start again at nought. The engine lets two such waits stand in one another (`MOST_WAITS`); a third script that would
wait gets the answer that nobody gave, and calls of the embedder beyond that count with the script that makes them. So three times the calls of all
languages and one compilation can lie on one stack. With JavaScript below, whose calls at their limits took about 1.65 MB, that is 2 MB for each; for
that reason the text may be nested only half as deep for each script that waits. Reckoned, not measured: 6.5 MB without a wait, 6.2 MB with one and
7 MB with two. The main thread of Linux and macOS has 8 MB. A thread that is started on macOS has 512 KB unless it
asks for more, and there text at the limit ends the process: a worker with Loup has to ask for 8 MB, or to get a `GuestLimits` with smaller numbers. A
build with `LOUP_NATIVE_CODEGEN_OPT=0` needs `ulimit -s 524288`.

Test: `tests/line_test.lpscr` runs both ends of the line with a stand-in for Loup, in seconds; `tests/native/main.lphc --line` runs the cases over a line.
`tools/check` runs `tests/cases.lphc` on Stage0's interpreter (20 minutes or more: each compiles programs, and there the compiler is
interpreted), `tools/check test` two of them from the test file (Stage0's test runner cannot run Loup's compiler itself: "unsupported instruction: FfiBoundaryCheck"), `tools/check build` a native program of the cases: 53 MB, built in 20 minutes on a busy machine without LTO and with the fast
code generator. It runs the 31 scripts of the cases in 2.3 s of processor time, compiling included, with 274 MB at most.

`web.dom` asks its host for most things by a text through `web.js` ("loup:page listen …"); `WebPage.asked` answers. What it does not know it refuses, and
the script gets a ValueError with the reason.

## Not yet

- In a page: `engine/guest_world.lphc` does not build together with `js` with the present Loup (an error in Loup's own sources, by a name both have),
  and the application does not add the language.
- Of `web.dom`: listening on the window or with `capture`; `onLoad`, `activeElement`, `hasFocus`, `currentUrl`, `navigate`, the history, messages between
  frames, style sheets, form fields, the parts of a request beyond `fetch` and `fetchRequest`, headers and bytes of an answer; of an event
  `currentTarget` and `relatedTarget`; of an element `tag`, `parent`, `children`, `closest`, `matches`, `contains`, `connected`, `insertBefore`,
  the selection, the scroll position, `innerExtent`, `contentExtent` and the capture of a pointer.
- `await` at the top level of a script. `runtime.compile`, `runtime.debug`. `runtime.ui().stdout` with the grant `ui` writes to the process.
- A page's own modules need a `ModuleStore` that writes files; without one, and over a line, their import is an error.
- The helpers of ui.web for dragging and slots are written after loup-web.js and have no test. Nor has ui.web itself.
- Directives nested in a template are not counted by the limit for nested text.
- Threads and workers for a page's code: refused.

Sources: Loup's `source/testsites/loup-web.js` (what each host call means), `interp/host_web.loup`, `tools/loup_web_rt/main.loup`.
