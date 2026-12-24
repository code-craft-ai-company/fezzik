# fezzik.layout

From the DOM tree and the computed styles to boxes, lines, the display list, and answers about places.

- `fezzik.layout.input`: what the caller gives. `StyleSource` (`of`, `before`, `after`, `marker`), `ReplacedSource` (`sizeOf(node): ReplacedSize?`,
  `image(node)`, `background(url)`), `ScrollOffset(node, x, y)`; node 0 is the viewport.
- `fezzik.layout.engine`:
  - `layoutDocument(tree: HtmlTree, styles: StyleSource, replaced: ReplacedSource, fonts: FontSource, viewportWidth: int, viewportHeight: int, deepest: int = 200): LayoutResult`.
    Boxes nest no deeper than `deepest` (a flex, grid, table or inline-block level counts three); deeper elements get no box, their text stays.
    The recursion needs stack: under the Stage0 interpreter 200 levels take 4 to 8 MB, more than a default thread has.
  - `LayoutResult.width`, `height`: the page's size, in layout units as everything here
  - `displayList(scrollOffsets: list[ScrollOffset]): list[DisplayItem]`. Places are the page's; the painter shifts by the viewport's own offset. What is
    `position: fixed` or sticky is already put where that offset wants it.
  - `hitTest(x, y): HitResult`: `node` (-1 for none), `textNode` and `offset` (code points; -1 for none). Page coordinates, with the offsets of the last `displayList` or `setScroll`.
  - `setScroll(scrollOffsets)`
  - `rectsOf(node): list[LuRect]`, `boundsOf(node): LuRect?`, `contentBox(node)`, `paddingBox(node)`, `borderBox(node)`: `LuRect?`
  - `scrollAreas(): list[ScrollArea]`: `node`, `port` (its padding box), `contentWidth`, `contentHeight`, `userX`, `userY` (whether the user may scroll that way)
  - `caretRect(node, offset): LuRect?`, `rangeRects(startNode, startOffset, endNode, endOffset): list[LuRect]`
  - `extentOf(node): (int, int)`: for scrollWidth and scrollHeight

`fezzik.layout.box`, `builder`, `text`, `floats`, `flow`, `columns`, `flex`, `grid`, `table`, `background` and `paint` are the parts behind it.

## Not yet

- Multi-column: a paragraph is not split over columns; whole blocks or lines move.
- `dir` and `unicode-bidi` isolation on inline boxes; `::first-line`, `::first-letter`; shapes of floats other than rectangles.
- Subgrid; absolutely positioned children placed by grid areas; spans are given to grid tracks one after the other, not all at once.
- `visibility: collapse` on rows; scrollbars neither take room nor are drawn.
- Blurred text shadows are drawn sharp and fainter: the display list has no blurred glyphs.
- Quirks mode beyond line height; justifying text without spaces.

## Sources

Ladybird, `Libraries/LibWeb/Layout`, `Libraries/LibWeb/Rust/src/layout` and `painting` (BSD-2-Clause; see `LICENSES/ladybird.txt`), and the CSS
specifications that the comments name.
