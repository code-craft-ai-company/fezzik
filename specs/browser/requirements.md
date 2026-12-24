# Requirements Document: Fezzik

**Status:** Draft 1, 2026-12-24. Specified / unimplemented. **Product name:** Fezzik (decision BR-3); "the browser" below.

## Introduction

A web browser for Linux, macOS and Windows whose engine, and the libraries under it, are Loup code. It is made by porting
[Ladybird](https://github.com/LadybirdBrowser/ladybird) subsystem by subsystem onto the packages Loup already has. Where
Loup has a base (HTML parsing, UI, graphics, fonts, crypto), that base is extended and Ladybird's part is not ported.

This folder is the program's umbrella: scope, layers, order and gates. A subsystem gets a feature folder of its own before
its code is written (design §4). The layers and the port map are in `design.md`, the order of work in `tasks.md`.

**References.** `loup:<path>` is a file in the Loup repository (`code-craft-ai-company/loup`), `loup#N` one of its issues,
`v21.httpd.N` a row of `loup:specs/4-packages-6-loup-web-server/tasks.md`, and `§V-N.M` a section of Loup's language volumes.

## Port reference

Ladybird commit `be551dafe5b107d170a363701b37449495578306` (2026-12-24), BSD 2-Clause. "The reference" below is that commit.
Its dependency list is its `vcpkg.json` (baseline `50148a28eff131ab790ec49383ac5d27ebb2ea59`).

Normative input is the standards themselves (WHATWG, W3C, ECMA-262, Unicode, IETF). Where the reference and a standard
differ, the standard decides, and the difference is written in the subsystem's `design.md`.

## Decisions

| # | Decision | By |
|---|---|---|
| BR-1 | The browser's dependencies are ported too, not linked | maintainer, 2026-12-24 |
| BR-2 | The platforms are Linux, macOS and Windows | maintainer, 2026-12-24 |
| BR-3 | The product is named **Fezzik** and its command is `fezzik`. Trademarks, domains and package names are not checked yet (br.6) | name: maintainer, 2026-12-24; the rest proposed |
| BR-4 | Ladybird is the port reference, at a pinned commit | proposed |
| BR-5 | "Everything" stops at the operating system: its libraries and GPU drivers are called, not ported | proposed |
| BR-6 | JavaScript and DOM objects live in a traced heap of the engine's own (design §5) | proposed, after the prototype |
| BR-7 | The first version interprets JavaScript and WebAssembly; no JIT | proposed |
| BR-8 | Open media formats only: AV1, VP9, Opus, Vorbis, FLAC, MP3; H.264, HEVC and AAC only through the OS's decoders | proposed; needs legal review |
| BR-9 | TLS 1.3 only, as the engine of `loup:specs/loup-crypto-packages-v0_1.md` §16 is; sites that offer only TLS 1.2 do not load | proposed; may need revisiting for real sites |
| BR-10 | Fezzik has its own repository, `code-craft-ai-company/fezzik` | maintainer, 2026-12-24 |
| BR-11 | What lives in which repository: design §2.1 | proposed |
| BR-12 | The engine is also the base of a later application platform like Electron (Requirement 10) | maintainer, 2026-12-24 |
| BR-15 | Loup is a page language beside JavaScript, run natively by the engine (Requirement 11); the later application platform has it too | maintainer, 2026-12-24 |
| BR-13 | Packages here are named `fezzik.*`: Loup reserves `loup.*` for its own (`E_PACKAGE_RESERVED_NAME`) | 2026-12-24 |
| BR-14 | Testing stays light until the port is far along; Requirement 9's suites come after | maintainer, 2026-12-24 |

## Glossary

- **Engine:** everything that turns bytes into a page: layers 1 to 6 of the design.
- **Renderer process:** a sandboxed process that runs the engine for the pages of one site.
- **Traced heap:** a heap whose unreachable cells are found by marking from roots, so cycles are freed.
- **WPT:** the web-platform-tests suite. **test262:** the ECMAScript conformance suite.
- **Pass list:** the checked-in list of WPT or test262 cases that pass. A gate fails when a listed case stops passing.

## Requirements

### Requirement 1 — Loup all the way to the operating system

**User Story:** As the maintainer, I want the browser and its dependencies in Loup, so that one language and one
toolchain cover the whole stack.

#### Acceptance Criteria
1. The shipped browser SHALL contain no third-party native library. It SHALL call only what the operating system or its
   GPU driver provides, and the toolchain's own runtime.
2. Each native library or framework that the browser calls SHALL be on a checked-in list, per platform, AND a gate SHALL
   fail WHEN a built binary links one that is not on it.
3. All host access SHALL go through the `runtime` root and its permissions.
4. A file ported from another project SHALL carry that project's copyright notice and licence, AND the package SHALL have
   a `LICENSE.md` naming the source and commit, as `loup:source/packages/loup/html/tests/LICENSE.md` does.
5. Code under a licence that restricts the licensing of Loup's own code (GPL, LGPL) SHALL NOT be ported.

### Requirement 2 — Three platforms, one engine

**User Story:** As a user, I want pages to look and behave the same on each platform.

#### Acceptance Criteria
1. The browser SHALL run on Linux (Wayland), macOS and Windows (x86_64).
2. Platform code SHALL be only in the backend modules of design §6. No engine module SHALL ask which platform it is on.
3. WHEN the same page, fonts, viewport and scale are given THEN layout and software-rendered pixels SHALL be identical on
   all three platforms.
4. Every engine package SHALL have tests that need no window, network or GPU.

### Requirement 3 — Static pages

**User Story:** As a reader, I want an HTML and CSS page to look as its author meant it.

#### Acceptance Criteria
1. WHEN a page's bytes arrive THEN the encoding SHALL be found by the HTML standard's sniffing algorithm and decoded per
   the Encoding standard.
2. URLs SHALL be parsed and resolved per the URL standard.
3. CSS SHALL be parsed per CSS Syntax 3, and the cascade SHALL cover origins, layers, specificity, inheritance, custom
   properties and media queries.
4. Layout SHALL cover block, inline, float, positioned, flex, grid and table formatting.
5. Text SHALL be shaped by the font's OpenType tables, with system fonts, web fonts, fallback and colour emoji.
6. PNG, JPEG, GIF, WebP and SVG images SHALL be shown. AVIF follows with the AV1 decoder (Requirement 8).
7. WHEN a page, style sheet, font or image is malformed THEN the result SHALL be the standard's error recovery or a
   missing resource, never a crash, a hang or a read outside the input.

### Requirement 4 — Live sites

**User Story:** As a user, I want to open sites on the internet safely.

#### Acceptance Criteria
1. The client SHALL speak HTTP/1.1 and HTTP/2 over TLS 1.3, and HTTP/3 in phase 6.
2. A certificate chain SHALL be checked against the operating system's trusted roots. WHEN the check fails THEN the page
   SHALL NOT load, AND the user SHALL be told why.
3. Redirects, cookies (with `SameSite`, `Secure`, `HttpOnly` and the public suffix list), the HTTP cache, content codings
   (gzip, Brotli, Zstandard), HSTS, mixed-content blocking and CORS SHALL follow their standards.
4. The browser SHALL send no telemetry, and SHALL make no request that a page or the user did not cause, except those
   listed in its settings (such as an update check).

### Requirement 5 — Script

**User Story:** As a user, I want interactive sites to work.

#### Acceptance Criteria
1. The JavaScript engine SHALL implement the ECMA-262 edition that its `design.md` names, in strict and sloppy modes.
2. The DOM, events, forms, timers, `fetch`, storage, workers and canvas 2D SHALL be exposed through bindings generated
   from the standards' Web IDL.
3. Objects that reference each other in a cycle, across JavaScript and the DOM, SHALL be reclaimed.
4. WHEN a script runs too long or uses too much memory THEN its page SHALL be stopped without harm to other pages.

### Requirement 6 — Isolation

**User Story:** As a user, I want a hostile page to be unable to reach my files or other sites.

#### Acceptance Criteria
1. The UI, the network, each site's pages, and image and media decoding SHALL run in separate processes.
2. A renderer process SHALL have no file system, network, device or window access of its own. It SHALL ask the browser
   process, which decides by the page's origin.
3. The restriction SHALL be enforced by the operating system (design §6) as well as by Loup's permissions.
4. A message from a renderer SHALL be treated as hostile input: malformed ones SHALL end that renderer.
5. UNTIL 1 to 4 hold on a platform THEN a build for that platform SHALL load only local files and hosts that the user
   listed, AND SHALL say so.

### Requirement 7 — The application

**User Story:** As a user, I want the browser I expect: tabs, an address bar, history, bookmarks, downloads and settings.

#### Acceptance Criteria
1. The application SHALL be built with `loup.ui`, and a page SHALL be a `WebView` leaf of
   `loup:specs/loup-ui-framework-spec.md` ("Foreign-content leaves").
2. The page's accessibility tree SHALL reach the platform's accessibility service.
3. Developer tools SHALL show the DOM, styles, console, network and script sources.
4. Each platform SHALL have an installable package, signed where the platform requires it.

### Requirement 8 — Media and the wider platform

**User Story:** As a user, I want video, audio and richer web applications.

#### Acceptance Criteria
1. `audio` and `video` SHALL play the formats of BR-8 in WebM, Ogg and MP4 containers.
2. WebAssembly, IndexedDB, WebSocket and WebGL SHALL work.

### Requirement 9 — Evidence

**User Story:** As the maintainer, I want progress measured by the web's own tests.

#### Acceptance Criteria
1. WPT and test262 SHALL be run at pinned commits, each with a pass list per area.
2. A pass list SHALL only grow. Removing a case SHALL need a written reason beside it.
3. Every parser and decoder of outside input SHALL have a fuzz target with a checked-in corpus.
4. Performance budgets SHALL be set from the first measurement of each phase, and not before. After that a regression
   past the budget SHALL fail the gate.

### Requirement 10 — A base for desktop applications

**User Story:** As the maker of a later platform like Electron, I want to embed the engine, so that desktop applications can be made of
web pages.

#### Acceptance Criteria
1. The engine SHALL be a library, `fezzik.engine`, AND the browser SHALL use nothing of the engine that the library does not offer.
2. The engine SHALL hold no global state: several engines and many pages SHALL work side by side in one process.
3. The engine SHALL reach files, network, clock, randomness and windows only through interfaces that the embedder gives it.
4. The embedder SHALL be able to serve URL schemes of its own, and to see, change, answer or refuse every request.
5. The embedder SHALL be able to run a script before a page's scripts, in a world of its own that the page cannot reach into, and to
   offer chosen objects from it to the page.
6. Messages SHALL go both ways between the embedder and a page as structured clones, AND SHALL say which page and origin sent them.
7. Permission questions, dialogs, new windows, navigation and downloads SHALL be asked of the embedder, AND SHALL be refused when
   it does not answer.
8. A page SHALL have no host access unless its embedder gave it, page by page.

### Requirement 11 — Loup in the page

**User Story:** As a Loup programmer, I want to write a page's code in Loup, so that I need no JavaScript and no Wasm runtime to load.

#### Acceptance Criteria
1. WHEN a page holds `<script type="text/loup">`, inline or with `src`, THEN the engine SHALL run it itself, as `@mode(web.scripted)`, in
   document order with the other scripts.
2. The modules `web.dom`, `web.storage`, `web.js`, `web.components` and `ui.web` SHALL work as they do on Loup's browser runtime
   (`loup:source/testsites/`), so that a page written for that runtime runs unchanged.
3. JavaScript and Loup SHALL see one DOM: a change or an event of one is seen by the other, AND a node is the same node to both.
4. Loup code in a page SHALL have the page's rights and no more: no `runtime` file system, network, process or environment.
5. The embedder of Requirement 10 SHALL be able to grant such rights to its own pages, by the names of Loup's permissions, page by page.
6. WHEN a Loup script does not parse, does not check or throws THEN the error SHALL go to the page's console with file, line and column,
   AND the page SHALL go on.

## Not included in the first version

X11; Windows on arm64; mobile; Helios (its backend can come later: nothing in the engine may prevent it); a JavaScript or
WebAssembly JIT; WebRTC; WebGPU; browser extensions; encrypted media (EME); account sync; printing. PDF viewing is not a port:
the reference uses pdf.js, which is JavaScript and could run on this engine once it is good enough.
