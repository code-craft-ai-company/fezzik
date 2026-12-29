# fezzik.svg

SVG, inline in HTML and as an image: from a tree (`loup.html.tree`) to a display list (`fezzik.base.display`). No host access, no scripts;
nothing is loaded.

- `fezzik.svg.render`: `renderSvg(tree: HtmlTree, root: int, ctx: SvgContext): list[DisplayItem]`. The picture is `ctx.width()` x
  `ctx.height()` CSS px with its corner at (0, 0): put a `PushTransform` around it. The root's own opacity, transform, clip, mask and
  filter are left to the page's layout.
- `fezzik.svg.context`: the interface `SvgContext` (the style of a node, elements by id, fonts, pictures by URL, size, device px per CSS px,
  language). `PlainSvgContext(tree, fonts, width, height)` implements it from the tree itself: presentation attributes, `style`, and after
  `addTreeSheets()` the `<style>` elements. `styleFromPage(ComputedStyle)` in `fezzik.svg.style` turns the page's style into an `SvgStyle`,
  for `setOuterStyle`.
- `fezzik.svg.image`: `parseSvgImage(data: bytes): Result[SvgImage, string]`. `SvgImage` has `width`, `height`, `ratio` (0.0 for none) and
  `items(width, height, scale, fonts)`; `dataUrls()` are pictures that the caller may decode and give to `setPicture`.
- `fezzik.svg.hit`: `svgElementAt(tree, root, ctx, x, y): int` (-1 for none), `svgBoundingBox(tree, node, ctx): Box` (getBBox),
  `svgMatrix(tree, node, ctx): Matrix` (getCTM).
- `fezzik.svg.path_data`: `parsePathData(d: string): Path`, `parsePoints`, `parseNumbers`, `parseTransformList`, `parseViewBox`,
  `parseAspectRatio`, `fitViewBox`.
- `fezzik.svg.geometry`: `Box`, the paths of basic shapes, `pathBounds`, and `PathWalk` (getTotalLength, getPointAtLength).
- `fezzik.svg.filter`: filter primitives as functions on `Bitmap`, and `runFilter` for a chain of them.

How it goes: `render` walks the tree into a scene (`scene`: paths, glyphs, pictures and groups in px of the root), with `reader`, `text`,
`gradients` and `effects`; `lower` turns the scene into display items. A `<filter>` and a clip of several paths become a bitmap (`raster`).

Bounds: `<use>`, patterns, markers and measuring may add 20000 elements to those of the tree; elements 192 deep and references 32 deep;
cycles draw nothing. The surfaces that a bitmap has open at once, for filters, opacity, masks and clips in each other, have 64 million px in all,
with the pictures that a filter's steps make on their way; beyond that a filtered group is left out, others are drawn without the effect.

## Not yet

Animation; foreignObject; feImage, feTile, feTurbulence, feDisplacementMap, feConvolveMatrix and lighting (feImage and feTurbulence are
empty, the others pass their input on); gradients in linearRGB; CSS basic shapes in `clip-path`; CSS `mask` layers; the properties
`translate`, `rotate`, `scale` and `offset`; vertical text; SVG 2's text wrapping; references into other documents and `<view>`; stroke
bounds in getBBox; `<use>` matches selectors where the original stands and not as a shadow tree.

## Sources

Ladybird's `Libraries/LibWeb/Rust/src/svg` and `Libraries/LibWeb/SVG` (BSD-2-Clause, `LICENSES/ladybird.txt`), SVG 2, CSS Masking 1,
Filter Effects 1.
