# fezzik.engine

Joins the parts into pages: loads, runs, lays out, paints and takes input. A library for whoever embeds pages: the browser in `app/`, later a
platform for desktop applications. It has no way to the host but the `Embedder` it is given.

    let engine = Engine(embedder);                      # HostEmbedder(random, disk, zone, network, files) is one for this machine: derive from it
    engine.addLanguage(language);                       # scripts: each language is a ScriptLanguage
    let page = engine.newPage(PageOptions());
    page.setView(800, 600, 1.0);
    page.navigate("file:///home/me/a.html");            # or loadHtml(text, baseUrl)
    page.settle(10000.0);                               # or call tick(now) when it asks for it
    page.paint(edits: surface, edits: work);            # PaintWork: what the surface lost, and then what was drawn

- `embed` (`Embedder`, `PageOptions`, `Question`, …): what the embedder decides and is told: files, schemes of its own, requests, navigation,
  windows, downloads, permissions, menus, title, console, messages. What it does not override is refused.
- `engine`, `page`: `Page` is also the shell's `PageView` (`resize`, `paint`, `mouse`, `wheel`, `key`, `text`, `focus`, `tick`, `cursor`, `caret`).
  Besides: `reload`, `stop`, `back`, `forward`, `find`, `selectedText`, `selectAll`, `paste`, `answer`, `pickOption`, `send`, `evaluate`, `close`.
- Questions: `Embedder.onAsk(question)` returns at once; `page.answer(question.id, values)` comes later. While `alert`, `confirm` or `prompt` is
  open the page paints, but its scripts, timers and input wait. A language takes part through `ScriptHost.ask`.
- Permissions: `onPermission` tells what was decided before; for None a page that asks becomes a `Question` (`ASK_PERMISSION`), which stops nothing.
  Downloads: `onDownload` gets the headers as sent and answers with a path, whose name it makes safe itself.
- `scripting`: between a document and a language: `ScriptHost`, `ScriptWorld`, `ScriptLanguage`. `guest_world`: `LoupLanguage`, Loup as a page
  language (needs Loup's `source/runtime` and `source/runtime/compiler` on LOUPPATH). `js_*`: JavaScript.
- `bridge`: only documents of `PageOptions.trustedOrigins` may `send` and `invoke` and hold `loupGrants`; asked anew for each document.
- `modules`: the imports in sight in a script, loaded before it runs.
- `clone`: structured clones as JSON text. `policy`: CSP, mixed content, referrer. `loading`: partitions, schemes, the gate for requests.
- `media`: players of `fezzik.media` for `audio` and `video`, and the bar of `controls`. Sound goes to `Embedder.audio()`.
- `access`: the page in a tree of `fezzik.access`, for screen readers: `page.setAccess(tree)`, `updateAccess(x, y)`. Without a tree it costs nothing.
- `HostEmbedder.hosts()`: the hosts that its sessions may ask, none unless overridden. `NetworkSession` holds to it at every hop.
- `streams`: web sockets and answers in parts, looked at every 25 ms by a timer of the document, ended with it.
- `js_indexed`, `js_indexed_state`, `js_indexed_keys`: IndexedDB for scripts over `fezzik.storage.indexed`; workers do not have it yet, and a `Blob` or `File` in a
  value is a DataCloneError.
- `zone`: `TimeZone` from the system's zone files (`zone_posix`) or Windows (`zone_windows`), for scripts and the embedder.
- For an embedder with several engines for one user: `storageArea`, `historyLength`, `onHistoryGo`; `page.historyAt()`.
- An exception in a page's work closes that page only (`Embedder.onFault`); it then says so, and `reload` begins anew. What the embedder's own
  methods throw goes on to the caller. A script of another page of the same site that called into the closed one ends too; its page stays.
- `content` (a document and its loading), `frame` (going from one to another, input), `rendering` (styles, layout, list, picture; each only when what
  it is made from changed), `controls`, `animations`, `pictures`, `decodings` (the pictures of all pages
  that are being decoded, 4 ms for each round of the pages), `storage`, `tasks`, `find`.

`tools/shot.lpscr PAGE OUT.png [--width N] [--height N] [--scale PERCENT] [--times]` makes a picture, without scripts; `tools/shot.lphc` is the same as a
native program, with JavaScript. Test: `tools/t engine`. Pages to look at: `tests/pages`.

## Not yet

- A module that a script asks for unseen (`import(…)`, an import map) and a synchronous request make the page wait. Outside Linux connections do so
  while they open.
- Layout runs whole, not for the part that changed.
- Hit tests and the selection by shadow trees, `adoptedStyleSheets` of theirs, `@font-face` and `@property` in them; steps of inner frames after a page went to another process; a repeated POST on reload; `beforeunload`.
- Drag and drop, smooth scrolling, touch, fullscreen, pointer lock; the insides of `canvas` belong to the bindings.
- A paste is lost when a `keydown` listener moves the focus into a frame. Shift+Insert pastes nothing.
- On macOS and Windows `confirm` and `prompt` count as declined, since the window's loop cannot run inside of itself there.
- Media are loaded whole, without range requests. `HostEmbedder` has no sound device. No reader but Linux's sees the tree yet.
- XHTML is read as HTML. `frame-src` of a frame that redirects itself, COEP, `Cross-Origin-Opener-Policy-Report-Only`.
- Windows that know each other (`windows`): scripts see one of another page as one of another origin, also when it has the same: `postMessage`, `location`,
  `close`, `focus`, `closed` and `opener` work, its document is out of reach.
  A message to a window of another engine may have 5 MB and 200,000 values.

Sources: the HTML, CSSOM View and CSP standards, and Ladybird's LibWeb for the order of steps (BSD-2-Clause).
