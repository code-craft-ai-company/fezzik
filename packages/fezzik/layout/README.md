# fezzik.layout

From the DOM tree and the computed styles to boxes, lines, the display list, and answers about places.

- `fezzik.layout.input`: what the caller gives. `StyleSource` (`of`, `before`, `after`, `marker`, and with default bodies `firstLine`, `firstLetter`), `ReplacedSource` (`sizeOf(node): ReplacedSize?`,
  `image(node)`, `background(url)`), `ScrollOffset(node, x, y)`; node 0 is the viewport.
- `fezzik.layout.engine`:
  - `layoutDocument(tree: HtmlTree, styles: StyleSource, replaced: ReplacedSource, fonts: FontSource, viewportWidth: int, viewportHeight: int, deepest: int = 200, flat: FlatTree? = None): LayoutResult`.
    Boxes nest no deeper than `deepest` (a flex, grid, table or inline-block level counts three); deeper elements get no box, their text stays.
    The recursion needs stack: under the Stage0 interpreter 200 levels take 4 to 8 MB, more than a default thread has.
  - `LayoutResult.width`, `height`: the page's size, in layout units as everything here
  - `displayList(scrollOffsets: list[ScrollOffset]): list[DisplayItem]`. Places are the page's; the painter shifts by the viewport's own offset. What is
    `position: fixed` or sticky is already put where that offset wants it.
  - `drawn(): DisplayList`: the same list as an object, scrolled as `setScroll` said; after `restyle` it stays, and only the stacking contexts that
    changed are made anew in it
  - `hitTest(x, y): HitResult`: `node` (-1 for none), `textNode` and `offset` (code points; -1 for none). Page coordinates, with the offsets of the last `displayList` or `setScroll`. `elementsAt(x, y): list[int]`: all elements there, the topmost first.
  - `setScroll(scrollOffsets)`
  - `restyle(nodes): list[LuRect]?`: takes over new transforms, opacity, shadows and colours of boxes without laying out again; what to draw again, or None when
    that does not do
  - `rectsOf(node): list[LuRect]`, `boundsOf(node): LuRect?`, `contentBox(node)`, `paddingBox(node)`, `borderBox(node)`: `LuRect?`
  - `scrollAreas(): list[ScrollArea]`: `node`, `port` (its padding box), `contentWidth`, `contentHeight`, `userX`, `userY` (whether the user may scroll that way)
  - `caretRect(node, offset): LuRect?`, `rangeRects(startNode, startOffset, endNode, endOffset): list[LuRect]`
  - `extentOf(node): (int, int)`: for scrollWidth and scrollHeight

`fezzik.layout.box`, `builder`, `text`, `floats`, `flow`, `columns`, `flex`, `grid`, `table`, `background` and `paint` are the parts behind it.

What the parts do that is not plain: columns are cut between lines, and a box that stands in several is painted in pieces; subgrids take their
parent's tracks and count in their sizes; vertical text is laid out as horizontal in a box that is painted with a quarter turn
(`fezzik.layout.turn`); `rectsOf` and `hitTest` answer in the page's own axes. In quirks mode percentage
heights look through auto ones and `body` fills the window. `Box.language` goes to the fonts with each text.

`tests/joined.lphc` puts parser, style, layout and paint together: `Joined(html, fonts, width, height).picture(...)`.

Speed, native, an article of 187 KB, 12,000 nodes and 56,000 px: style 0.05 s, layout 0.5 s (nearly all of it shaping) and 0.12 s when
the fonts still have the runs, display list 0.03 s, painting a window of 1000 x 700 0.005 s.

## Not yet

- Scroll bars are the embedder's: `scrollAreas()` says where; they take no room here.
- Columns: boxes with a formatting context of their own (tables, flex, grid) are not cut; no `break-before`, `column-span`, `column-rule`.
- Shapes of floats other than rectangles; hit tests do not look at `clip-path`.
- Spans are given to grid tracks one after the other, not all at once. Masonry.
- Vertical writing: `text-orientation`; `vertical-lr` puts its lines as `vertical-rl` does; a box that would need half a turn in another stays as that one.
- `::first-line` changes how the line looks, and breaks it at the new size, for one block, not through nested ones.
- Justifying text without spaces; hyphenation other than at soft hyphens.

## Sources

Ladybird, `Libraries/LibWeb/Layout`, `Libraries/LibWeb/Rust/src/layout` and `painting` (BSD-2-Clause; see `LICENSES/ladybird.txt`), and the CSS
specifications that the comments name.
