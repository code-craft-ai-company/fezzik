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
  - `invokeResponse(id, status, text): bool`: the answer to `PageHost.fetch`. `invokeExport(id, text): string`: JavaScript calls Loup.
  - `releaseCallback(id)`: a listener is gone, a timer was cleared. `heldNodes()`: node numbers that must keep their meaning.
  - `addModule(path, source): bool`: a script with `data-path`, before those that import it. `close()`: the page is over.
- `web_host`: `WebPage`: Loup's `WebHost` over a `PageHost`. `GuestLimits(time, depth, nesting, cells)`: 10000 ms, 200 calls
  deep, 800 for nested text, 20 million values. See "Stack".
- `guard`, `wrap`: what a page's program may reach, and how its text is made ready.

Errors go once to `PageHost.reportError`, with the script's own lines and columns, and are in the `GuestResult`; the page goes on. `grants` are
Loup's permission names (`fs`, `net`, `proc`, `entropy`, …), none for a page of the web. A page may be entered again while a `PageHost` call runs.

How it works: a text in no file compiles in Loup only as a library, which drops the statements of the top level, so `wrap` puts each into a
function on its own line. Permissions do not cover every host function, so `guard` changes the compiled program: a host function that is not on
its list throws `CapabilityError`, `print` goes to the console, and loops and calls count steps. The interpreter keeps its web host, permissions
and function names in module variables: with two pages in one process the last one set would serve both, with its rights and its document. So
every entry sets them, and sets them again after each call to the page. That holds on one thread only.

Stack: a call of a page's function takes about 30 KB of the native stack in a build with `LOUP_NATIVE_CODEGEN_OPT=0`, so 200 fit in 8 MB. Text at
the limit of `nesting` crashed such a build with 64 MB and ran with 128 MB; that build gives itself 512 MB where it may. An -O2 build has smaller
frames and was not measured: give the thread that calls `runScript` 128 MB, or lower `nesting`.

Test: `tools/check` runs `tests/cases.lphc` on Stage0's interpreter (5 to 10 minutes, nearly all of it compiling Loup's compiler), `tools/check test`
the same from the test file (Stage0's test runner cannot run Loup's compiler itself: "unsupported instruction: FfiBoundaryCheck"), `tools/check build` a native program of the cases: 53 MB, built in 20 minutes on a busy machine without LTO and with the fast
code generator. It runs the 31 scripts of the cases in 2.3 s of processor time, compiling included, with 274 MB at most.

## Wanted in Loup (paths under loup/source/runtime/compiler)

- A web host, permissions and builtin names for each interpreter: `interp/interp.lphc:107`, `:26617`, `:26611` are module variables.
- Permission checks for `execShell`, `execReplace`, `exit`, `readLine`, `executablePath` (`interp.lphc:11077-11131`) and the environment
  (`:18277-18300`). Until then nothing but `guard` keeps a page from them.
- Limits set by the embedder: time, steps, call depth, memory. There is only a step count for each call (`:8071`, `:8369`, `:8437`, `:16647`);
  endless recursion overflows the native stack. A string that doubles itself is bounded by nothing, here neither.
- Freeing a session: `web_sessions_g` (`:26094`) only grows; this package holds its interpreters itself. Callbacks are never freed (`:19015`).
- After a failed callback `web_invoke_callback` (`:26122`) leaves the error set, which a script that is running then takes for its own.
- `println`, `print`, `printErr` and `runtime.ui().stdout` to a sink of the embedder's (`:11048-11136`, `:18438`).
- `compile_source_program` for an entry that keeps its statements (`pipeline/whole_program.loup:1732`, `:3282`), and modules from memory.
- A nesting limit in the parser and the checker: without `wrap`'s own count, a text of many brackets overflows the native stack.
- `exc_frame_names` (`interp.lphc:18128`) steps through the trace by two; its records are triples.
- Stage0: what a call may write is summed up by method NAME over the program (`loup-compiler/src/typecheck/enum_narrow.rs:2360`). A method called
  `enter` or `call` here broke narrowing in `typecheck/expr_checker.loup:13206`. So some names here are longer than they need to be.

## Not yet

- `await` at the top level of a script. `runtime.compile`, `runtime.debug`. `runtime.ui().stdout` with the grant `ui` writes to the process.
- A page's own modules need a `ModuleStore` that writes files; without one their import is an error.
- The helpers of ui.web for dragging and slots are written after loup-web.js and have no test. Nor has ui.web itself.
- Directives nested in a template are not counted by the limit for nested text.
- Threads and workers for a page's code: refused.

Sources: Loup's `source/testsites/loup-web.js` (what each host call means), `interp/host_web.loup`, `tools/loup_web_rt/main.loup`.
