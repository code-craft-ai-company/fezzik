# Design Document: Fezzik

## 1. What was checked, and what was not

Read on 2026-12-24 (Loup at `bea79377`): the reference's `vcpkg.json`, `Cargo.toml`, `LICENSE`, process document and directory listing, and Loup's
own tree. Not read: the reference's source. So the port map says what exists, not how hard it is. No Loup package named
here was built or run for this draft: "exists" means that the code is in the tree.

Two facts about the reference shape the plan:

- **Much of it is now Rust.** Its workspace has about 90 Rust members, among them parts of LibWeb, LibJS, LibGC, LibRegex,
  LibWasm, LibCrypto, LibHTTP, LibTextCodec, LibURL, LibImageDecoders and LibMediaCodecs. Where a part exists in Rust, port
  from the Rust: its ownership is closer to Loup's explicit-ownership work (loup#2302).
- **It changes daily.** The port follows the pinned commit. Moving the pin is its own task, with the differences read.

## 2. The layers

A package may import from its own layer and those below it, never from above.

| Layer | Contents | Packages |
|---|---|---|
| 8 Application | windows, tabs, address bar, history, bookmarks, downloads, settings, developer tools | `fezzik.app` |
| 7 Processes | launch, messages, shared memory, sandbox, permission broker | `fezzik.ipc`, `fezzik.sandbox`, `fezzik.process` |
| 6 Web engine | DOM, events, style, layout, painting, forms, fetch, storage, workers, canvas, bindings | `fezzik.css`, `fezzik.engine` |
| 5 Script | traced heap, JavaScript, regular expressions, WebAssembly | `fezzik.js`, `fezzik.js`, `fezzik.wasm` |
| 4 Graphics and text | paths, gradients, filters, compositing, shaping, font matching | `loup.gfx`, `loup.ui.paint`, `loup.ui.text`, `fezzik.font` |
| 3 Media | images, audio, video, containers | `fezzik.codec.<format>` |
| 2 Network and data | TLS, HTTP, DNS, cookies, cache, compression, database | `loup.crypto`, `net.http`, `fezzik.net`, `fezzik.compress`, loup-sqlite |
| 1 Foundation | Unicode and locale data, encodings, URLs, numbers, event loop, threads, SIMD | stdlib, `fezzik.unicode`, `fezzik.encoding`, `fezzik.url` |
| 0 Operating system | not ported (BR-5) | |

`docs/port-guide.md` has the packages as they are and the rules of the code. Engine modules are `@mode(host.dual)`, so that `loup test` runs them on the interpreter. Modules that need `native.simd`
or raw memory are `host.native`, each beside a plain version that is its oracle.

### 2.1 Which repository

| Code | Repository |
|---|---|
| New packages of the table above, the application, the conformance runner and its pass lists | this one |
| Growth of a package Loup already has: `loup.html`, `loup.xml`, `loup.ui`, `loup.gfx`, `loup.crypto`, `net.http`, the stdlib, the runtime | Loup, by its own specs and gates |
| Compiler and language defects or needs found here | issues in Loup |

A new package that other programs come to need may move to Loup later. The build names the Loup release it uses, so that a
change in Loup reaches Fezzik only when that version is moved on purpose. How a program outside Loup's tree depends on
`loup.ui`, `loup.gfx` and the rest is not checked yet (br.7).

## 3. The port map

**Port** = translate the reference's or the dependency's code. **Extend** = grow Loup's package. **Write** = from the
standard. **Generate** = tables from published data. **OS** = call the operating system. **Drop** = not needed.

### 3.1 The reference's own libraries

| Reference | Plan | Into |
|---|---|---|
| LibWeb, LibWebCommon | Port, except its HTML parser | `fezzik.engine`, `fezzik.css` |
| LibWeb's HTML parser | Extend | `loup.html` (html.5 encoding, html.6 selectors, incremental input, scripting) |
| LibXML | Extend | `loup.xml` |
| LibJS, LibRegex | Port, without the JIT | `fezzik.js` |
| LibGC, LibAllocator | Write, after the prototype (§5) | `fezzik.js` |
| LibWasm | Extend or port: compare first with `loup:source/packages/wasm` (it has a decoder and an interpreter) | `fezzik.wasm` |
| LibGfx, LibCompositing | Extend | `loup.gfx`, `loup.ui.paint` |
| LibImageDecoders | Port | `fezzik.codec.*` |
| LibMedia, LibMediaCodecs, LibAudio | Port containers and playback; output through the UI's audio hosts | `fezzik.codec.*`, `fezzik.engine` |
| LibTextCodec, LibURL, LibUnicode | Port | `fezzik.encoding`, `fezzik.url`, `fezzik.unicode` |
| LibCrypto | Extend | `loup.crypto` |
| LibHTTP, LibRequests, LibFetch, LibWebSocket, LibDNS | Port cache and fetch logic; protocols per §3.3 | `fezzik.net` |
| LibCompress | Port or write | `fezzik.compress` |
| LibDatabase | Port, over loup-sqlite | `fezzik.process` |
| LibIPC, LibSandbox | Write; the reference's policies are the guide | `fezzik.ipc`, `fezzik.sandbox` |
| LibWebView, LibDevTools, LibSyntax, LibDiff | Port | `fezzik.app` |
| LibCore, LibThreading, LibFileSystem, LibMain, AK | Drop: the stdlib | |
| LibCamera, LibScreenCapture, LibWebRTC, LibGamepad, LibWakeLock | Not in the first version | |

### 3.2 Its third-party dependencies

| Dependency | Plan | Notes |
|---|---|---|
| skia | Extend `loup.gfx` and `loup.ui.paint` | Porting all of it would duplicate both |
| harfbuzz | Port the shaping | `loup.ui.text` has Tier-A shaping only: pair kerning and simple ligatures |
| freetype | Extend `loup.ui.text` | Has `glyf` outlines. Needs CFF/CFF2, variable and colour fonts, WOFF/WOFF2 |
| fontconfig | Port matching on Linux; OS elsewhere | §6 |
| icu | Generate tables, write the algorithms | Segmentation and bidi exist. Needs normalisation, collation, IDNA, dates, numbers, plurals |
| openssl | Extend `loup.crypto` | §3.3 |
| curl, nghttp2 | Write | §3.3 |
| HTTP/3 (through curl) | Write QUIC and HTTP/3 | Phase 6. Datagram sockets exist in the runtime (loup#3132) |
| brotli, zlib, zstd | Port decoders | An inflate exists in `loup.ui.paint`; move it to `fezzik.compress` |
| libpsl | Generate | The public suffix list |
| libjpeg-turbo, libwebp, libpng, wuffs | Port decoders | PNG exists in `loup.ui.paint` |
| libavif, dav1d, libyuv | Port | The AV1 decoder is the largest single codec |
| ffmpeg | Drop | LGPL/GPL (Requirement 1.5). Containers from the reference |
| vpx, opus | Port | VP9 and Opus. Vorbis and WAV decoders exist in `loup.game.audio` |
| sqlite3 | Use loup-sqlite | Already a project of its own; ask it for its state first |
| angle | Write a GLSL ES translator over `loup.gfx` | Phase 6, for WebGL |
| simdutf, fast-float, zmij | Write with `native.simd` where a measurement asks for it | |
| vulkan, vulkan-headers, vulkan-memory-allocator | Exists in `loup.gfx` | |
| qtbase, qtpositioning, qtsvg, sdl3 | Drop: `loup.ui` | |
| dbus | Exists in `loup.ui.backend.dbus` | |
| pdfjs | Not a port | It is JavaScript |
| llvm-libc, cpptrace, libdwarf, libedit, dirent, sparkle | Drop | Toolchain or development aids; updates are the packager's |

Every dependency's licence is read and recorded before its port begins. This table names only what is known to matter.

### 3.3 Work that another program already owns

The Loup Web Server (`loup:specs/4-packages-6-loup-web-server`) plans these for its own use. The browser depends on them and does not
plan them again. None is ticked today.

| Need | Owner's task | What the browser adds |
|---|---|---|
| TLS 1.3 client | v21.httpd.50, .52, .53, .54 | OS root certificates, revocation policy, Encrypted Client Hello later |
| Constant-time evidence | v21.httpd.55 | the same measurement on macOS and Windows |
| HTTP/1.1 and HTTP/2 engines | v21.httpd.81, .82, .83 | the HTTP/2 client role |
| gzip | v21.httpd.70 | Brotli and Zstandard decoders |
| DNS | v21.httpd.73 | HTTPS records; the OS resolver's settings |
| Async sockets | v21.httpd.25 | macOS and Windows, if that program stays on Linux and Helios |

`loup:specs/3-stdlib-3-net-tls` and `loup:specs/4-packages-6-loup-http` are ticked as done, but `loup.http` is marked by its own file as
not implemented, and no TLS engine is in the tree. Do not build on either without checking.

## 4. Feature folders to come

Each is written under `specs/` when its phase starts, as `requirements.md`, `design.md` and `tasks.md`: `loup-url-encoding`, `loup-unicode`, `loup-css`, `loup-shaping`,
`loup-browser-layout`, `loup-codec-images`, `loup-net-client`, `loup-gcheap`, `loup-js`, `loup-browser-dom`, `loup-ipc-sandbox`,
`loup-codec-media`, `loup-wasm`, `loup-browser-app`.

## 5. Memory: the first question to answer

Loup's `local class` is reference counted, and core §1-8.1.1 leaves breaking cycles to the program. A web page is full of
cycles: a node's parent and children, a listener that closes over its element, a prototype and its constructor. `weak`
fields cannot solve this, because it is the page's script that makes the cycles.

**Proposed:** the engine has its own traced heap. DOM and script objects are cells in it. Loup code names a cell by a typed
handle, not by a class reference, so the counts never see a cycle. Marking starts at explicit roots (the stack of
the running script, live documents, pending tasks), and each cell type lists the handles it holds.

| Option | For | Against |
|---|---|---|
| A. Handles into typed stores, in ordinary Loup | memory-safe; runs on the interpreter; a stale handle is caught by a generation check | an indirection on each access |
| B. Raw cells through `native.mem` | fastest | an engine bug becomes a memory-safety bug; no interpreter tests |
| C. A traced class strategy in the language | best to write | a language change; must follow loup#2302 and loup#2685 |

Recommendation: A, with the prototype (br.1) measuring it against B. If A is too slow, take the numbers to the maintainer as
the case for C. Do not fall to B for DOM objects: they are what an attacker reaches.

Layout and style trees are different. They are rebuilt per pass and have clear owners, so they suit an arena (loup#2685) and
do not go in the traced heap.

## 6. The platform modules

| Need | Linux | macOS | Windows | In the tree today |
|---|---|---|---|---|
| Window, input | Wayland | AppKit | Win32 | all three |
| GPU | Vulkan | Metal | Vulkan | all three, in `loup.gfx` |
| Audio out | PipeWire, ALSA | AudioQueue | WASAPI | Linux and macOS; not Windows |
| Accessibility | AT-SPI | NSAccessibility | UI Automation | Linux; macOS started; not Windows |
| Font discovery | configuration files | CoreText | DirectWrite | no |
| Root certificates | the distribution's bundle | Keychain | certificate store | not checked |
| Socket readiness | epoll | kqueue | IOCP | async TCP exists; per-platform state not checked |
| Message transport | Unix sockets | Unix sockets | named pipes | no `fezzik.ipc` |
| Shared memory across processes | memfd | POSIX shared memory | sections | not checked |
| Sandbox | namespaces, seccomp, Landlock | Seatbelt | restricted tokens, job objects, AppContainer | no |
| Video decoding | VA-API | VideoToolbox | Media Foundation | no; optional |

- **Windows needs COM** for WASAPI, UI Automation, DirectWrite and Media Foundation.
  `loup:specs/4-packages-6-loup-ui-backend/tasks.md`
  says the first two wait on native function-pointer calls (loup#1644). That issue is closed and shipped in 1.36.0, so
  the way may be open. br.3 proves it with one real call.
- **Builds are native:** hosted code generation is for the build's own platform (compilation §3-2.1), so each platform needs its
  own build machine.
- `loup.ui.text` has no system font fallback in v1 by ruling (M7, M17). The browser needs it, so it goes in a layer of the
  browser's or the ruling is widened. That is a question for the UI program.

## 7. Processes

| Process | Count | May touch | Sandbox |
|---|---|---|---|
| Browser | 1 | windows, files the user picked, settings, history | none |
| Network | 1 | sockets, cookies, cache | no windows; only its own directories |
| Renderer | one per site | nothing directly | strictest |
| GPU | 1 | the GPU driver | GPU device only |
| Decoder | as needed | nothing directly | strictest |

This is the reference's shape with fewer kinds of process. Until phase 5 the same modules run in one process
over an in-memory transport, so message handling is tested from the start. Messages are declared once, and their encoders and
validators are generated. Large data (pixels, bodies) goes through shared memory that the receiver copies or maps read-only.

### 7.1 Storage and several renderers

A renderer reads and writes its databases (IndexedDB) through the browser process, but works out transactions itself. So one renderer at a time has the
databases of an origin; another one waits a few seconds and then gets an error. Pages of one origin share a renderer where they can, which makes that rare.

Later the browser process is to own the databases, and renderers ask it. Then there are no exceptions, and pages of one origin in two renderers see each
other's transactions and version changes. It takes about 25 operations and their events as messages, checks of everything that a renderer sends, and a
binding that waits for answers which it has at once today (a new store, the names of the stores, whether a transaction is active). Rough estimate, not
measured: 800 to 1,200 lines.

## 7a. Two page languages

Loup's self-hosted interpreter (`loup:source/runtime/compiler/interp`) has a host layer for the web, `host_web.loup`, behind the modules
`web.dom`, `web.storage`, `web.js`, `web.components` and `ui.web`. The engine embeds that interpreter as a library and gives it a host over
`fezzik.dom`, where the Wasm runtime has one over the browser's JavaScript.

What has to be true in Loup for that, each to be checked and then asked for as an issue there: the interpreter can be imported as a
package, several of them can live in one process, the host layer can be given instead of built in, and a run can be stopped at a limit
of time or memory.

JavaScript and Loup meet at `fezzik.dom`, which works on node numbers and knows neither. Values cross between them as `web.js` defines.

## 8. Testing

- Packages: `loup test --strict <package>/tests`, on the interpreter, with standards' vectors as data.
- Pages: a headless runner renders with the software rasteriser and compares WPT reference pairs. It needs no window or GPU.
- Conformance: WPT and test262 at pinned commits, fetched by a script with a checked hash, not checked in.
- Platforms: layout dumps and software pixels compared by hash across the three platforms (Requirement 2.3).
- SIMD versions are compared with their plain versions on the same vectors.

## 9. Risks

| Risk | Answer |
|---|---|
| The traced heap is too slow or too awkward in Loup | br.1, before anything depends on it |
| Reference counting is too slow for layout and style | measure in phase 1; arenas (loup#2685) |
| The compiler has not met a program this large | compile time and memory are recorded at each phase's end; defects go to the issue list |
| The browser competes with release work and the memory-model track | work inside Loup is placed on Loup's roadmap by the maintainer |
| The reference moves away from the pin | port by standard and test, not by diff; move the pin deliberately |
| Security flaws in new parsers | Requirement 6.5's limit, fuzzing, bounds-checked code |
| Interpreted script is too slow for heavy sites | accepted for the first version (BR-7), measured in phase 4 |
