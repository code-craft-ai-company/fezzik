# Implementation Tasks: Fezzik

**State:** under way on Linux; the boxes are not kept up to date yet. Rows that change a Loup package (such as br.11) are done in the Loup repository (design §2.1).

Each phase ends with something that runs. A phase's rows become a feature folder's own rows when that folder is written
(design §4). "On all three" means Linux, macOS and Windows.

## Phase 0 — Prove the risky parts

- [ ] br.1 The traced heap prototype (design §5): options A and B under one interface; a DOM-like tree with listeners and
  cycles; allocation rate, access cost, pause and peak memory recorded. Gate: every unreachable cycle is reclaimed, a stale
  handle is refused, and the numbers are with the maintainer for BR-6.
- [ ] br.2 Port one reference file of each kind (a Rust part of LibURL, a C++ part of LibWeb). Write the translation rules
  and the language gaps found. Gate: the ported code passes the matching WPT cases.
- [ ] br.3 Windows: one COM call through a vtable from Loup (DirectWrite's font list). Gate: runs on a Windows machine.
- [ ] br.4 Licence review of each source in design §3, with BR-8's patent question. Gate: a table in this folder.
- [ ] br.5 The headless page runner's skeleton, WPT fetched at a pinned commit, an empty pass list. Gate: runs on all three.
- [ ] br.6 Check the name Fezzik (BR-3): trademarks, domains, package names, existing software. Gate: the result is with the
  maintainer before the name is used in public.
- [ ] br.7 The project skeleton: the package layout, a pinned Loup release, `loup.ui` and `loup.html` used from outside Loup's
  tree, one build script. Gate: a window that shows a parsed page's title builds and runs on all three.

## Phase 1 — Static page viewer (Requirement 3)

Can start before br.1 is settled: nothing here uses the traced heap.

- [ ] br.10 `fezzik.encoding` and `fezzik.url`. Gate: WPT `encoding`, `url` data.
- [ ] br.11 `loup.html`: encoding sniffing (html.5) and selectors (html.6).
- [ ] br.12 `fezzik.css`: tokenizer, parser, values, selectors, cascade. Gate: WPT `css/css-syntax`, `css/selectors`,
  `css/css-cascade`.
- [ ] br.13 `fezzik.font` and the font formats (CFF, WOFF2, variable, colour). Gate: HarfBuzz's own shaping tests.
- [ ] br.14 Font discovery and fallback on all three.
- [ ] br.15 Layout: block and inline, then float and positioned, then flex, grid and table. Gate: the matching WPT areas.
- [ ] br.16 Painting: borders, backgrounds, gradients, clips, opacity, transforms, stacking.
- [ ] br.17 Images: JPEG, GIF, WebP, SVG. Gate: conformance files, and a fuzz target for each.
- [ ] br.18 The viewer: a window that opens local files, scrolls, selects text and follows links.
  Gate: on all three, and equal layout and pixel hashes (Requirement 2.3).

## Phase 2 — Live sites (Requirement 4)

Waits on the web server program's TLS, HTTP/2, gzip and DNS rows (design §3.3).

- [ ] br.20 Async sockets on all three.
- [ ] br.21 Root certificates from the operating system, on all three.
- [ ] br.22 The HTTP client: connection pool, HTTP/1.1, HTTP/2, redirects, proxies.
- [ ] br.23 Brotli and Zstandard decoders.
- [ ] br.24 Cookies, public suffix list, HTTP cache, HSTS, mixed content.
- [ ] br.25 The viewer opens listed `https:` sites (Requirement 6.5). Gate: a fixed set of test servers with good, expired,
  wrong-host and untrusted certificates.
- [ ] br.26 Prototype of each platform's sandbox: an empty process that can do nothing. Early, because it is the platform work
  most likely to change the design.

## Phase 3 — JavaScript (Requirement 5.1, 5.3, 5.4)

- [ ] br.30 `fezzik.js`'s heap from br.1's result.
- [ ] br.31 Parser and bytecode compiler. Gate: test262 syntax cases.
- [ ] br.32 Interpreter and core built-ins. Gate: test262 pass list.
- [ ] br.33 Regular expressions, Promises, generators, modules, typed arrays, Proxy.
- [ ] br.34 `Intl` and `Temporal`, on Unicode tables.
- [ ] br.35 Time and memory limits; a debugger interface.

## Phase 4 — Interactive pages (Requirement 5.2, 7.3)

- [ ] br.40 The Web IDL binding generator.
- [ ] br.41 DOM and events in the traced heap. Gate: WPT `dom`.
- [ ] br.42 The event loop, timers, script loading, navigation and history.
- [ ] br.43 Incremental style, layout and painting.
- [ ] br.44 Forms, editing, input methods, focus.
- [ ] br.45 `fetch`, CORS, Content Security Policy, web storage.
- [ ] br.46 Canvas 2D, animations, transitions, observers, shadow DOM, custom elements.
- [ ] br.47 Developer tools: DOM, styles, console, network.

## Phase 5 — Safe to use (Requirement 6, 7)

- [ ] br.50 `fezzik.ipc`: declared messages, generated validators, shared memory (done; not yet used by the engine; fuzzing beyond one changed byte is open). Gate: a fuzz target for every message.
- [ ] br.51 The process split of design §7.
- [ ] br.52 `fezzik.sandbox` on all three. Gate: a hostile renderer program that tries files, sockets, processes and devices,
  and fails at each.
- [ ] br.53 The application: tabs, address bar, history, bookmarks, downloads, permissions, settings.
- [ ] br.54 The accessibility tree on all three (`fezzik.access`: Linux tried; macOS and Windows never run; not yet joined to engine and shell).
- [ ] br.55 An outside security review. Then Requirement 6.5's host limit is lifted, platform by platform.
- [ ] br.56 Installable, signed packages and updates.
- [ ] br.57 Memory that does not grow with use, in spite of the known leaks of native Loup: `tools/soak` loads, relayouts, scrolls, runs scripts and
  closes pages again and again in one native process. Gate: after a warm-up, growth for each operation stays under the budget written there.
  A page process (br.51) gives everything back when its last page closes, so it comes before other work on the application.

## Phase 6 — The wider platform (Requirement 8)

- [ ] br.60 WASAPI output; Opus, FLAC and MP3; WebM, Ogg and MP4.
- [ ] br.61 VP9, then AV1 and AVIF; hardware decoding where it helps.
- [ ] br.62 WebAssembly. Gate: its specification tests.
- [ ] br.63 Workers, IndexedDB (over loup-sqlite), WebSocket, service workers.
- [ ] br.64 QUIC and HTTP/3.
- [ ] br.65 WebGL over `loup.gfx`.
- [ ] br.66 Decide on a JIT from phase 4's measurements (BR-7).
