# fezzik.access

The accessibility tree, and the ways to the systems' screen readers. A tree holds the nodes of pages, of the browser's own controls and of any
application; the package needs no engine.

## The tree (`node`, `roles`, `tree`)

- `AccessTree(role, name)`: with ROLE_APPLICATION, and under its `root` one ROLE_WINDOW node for each window.
- `newId()`, `put(edits: node)`, `setChildren(id, ids)`, `settle()`, `remove(id)`: changing it. `put` compares and tells what changed.
- `AccessNode(id, role)`: name, value, text, `states` ST_*, `actions` ACT_*, numbers, caret and selection, `rect` in px of the window.
- `addOwner(AccessOwner)` / `dropOwner`: who carries out actions and knows places; `-1` as a node's owner: nobody.
- `setFocus(id)`, `announce(text, assertive)`, `takeEvents()`: EV_*. Offsets are code points everywhere.
- `node`, `placeOf`, `textPlaces`, `relationsOf`, `nodeAt`, `perform(id, AccessRequest)`: asking.

## A page (`page`, `source`)

- `PageSource`: what the engine answers: display, visibility, boxes, text rectangles, hit test, and doing things. `PlainSource(doc)` does without.
- `PageAccess(edits: tree, doc, forms, source)`; put `page.root` among the children of a window's node.
- `note(changes)`: the list that `Document.takeChanges` gave. `restyled(nodes)`, `restyledAll()`: styles that differ.
- `select(anchorNode, anchorAt, focusNode, focusAt)`, `place(x, y, w, h, scale)`, `setActive(on)`, `setFrame(iframe, root)`.
- `update()`: once for each frame, when styles are fresh. `close()`: the page goes.
- `idFor(node)`, `nodeFor(id)`.

## Reading help (`hyper`, `grid`, `dump`)

- `flatOf(tree, node)`: a node's text with U+FFFC for what is in it; `pieceAt` (word, sentence, line), `rangePlaces`, `pointAt`, `caretIn`, `selectionIn`.
- `Places(tree)`: `grid(table)` with rows, columns, spans and headings; `placeOf(node)`: which of how many.
- `dumpOf(tree, id)`, `eventLine`.

## The systems

- Linux, AT-SPI2 (`linux`, over `wire`, `bus`, `atspi`, `link`): `LinuxAccess(tree, name)`; `seek()`, then `link.isWanted` says whether a reader is
  there and `link.enable()` goes to it; `join(address)` goes to a bus directly. Wait for `descriptors()`, call `pump()` then and after `update`.
- macOS, NSAccessibility (`macos`): `MacAccess(tree, windowNode, nsView)`: `open`, `pump`, `refreshPlaces`, `close`. **Type-checked only, never run.**
- Windows, UI Automation (`windows`): `WindowsAccess(tree, windowNode, hwnd)`: the same four. **Type-checked only, never run.**

`tools/native` tries the Linux side on a bus of its own; its head says how.

## Not yet

- Text pattern of UI Automation; lines and text markers of NSAccessibility; both tell a text's places only as a whole.
- AT-SPI: GetMatchesFrom and To, GetBoundedRanges, SetTextSelections, key listeners; a registry that starts again later is not looked for.
- The compiler's runtime loses small lists (natively; what valgrind shows is mostly in what `takeChanges` and `takeEvents` give).
- Editing of `contenteditable` by a reader; image maps as children of their image; MathML and SVG text beyond names; `aria-errormessage` as text.

Sources: WAI-ARIA 1.2, accname 1.2, HTML-AAM, Core-AAM, SVG-AAM; Ladybird's `LibWeb/Rust/src/html` for roles and names; D-Bus and at-spi2-core.
