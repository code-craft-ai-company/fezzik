# fezzik.paint

Turns a display list (`fezzik.base.display`) into pixels, on the CPU. No state outside its objects, no host access. The same input gives
the same pixels on every platform: only `+ - * /` and the square root of floats are used.

- `surface`: `Surface(width, height)`: premultiplied 0xAARRGGBB in `bitmap` (a `Bitmap`, shared, not copied). `clear(color)`,
  `fillRect(x, y, w, h, color)`, `pixel(x, y)`. Kernels for rows of pixels: `fillRow`, `blendSolid`, `blendCover`, …
- `raster`: `Raster`: `begin(x0, y0, x1, y1)`, `addPath(path, matrix)`, `addLine`, `finish(evenOdd)`, then `nextRow()` until false; a row is
  runs `[runStart, runEnd)` with the coverage `runCover` (0 to 255), or -1 where it varies: then it stands in `cover[x - left]`.
  `StrokeStyle`, `strokePath(path, style, tolerance)`: the outline as a path to fill with the non-zero rule.
- `painter`: `Painter(fonts)`; `paint(items, target, scale, scrollX, scrollY)` and `paintRegion(…, x, y, w, h)` for a dirty rectangle in
  device px. The scroll offset is in layout units and is rounded to a device px. Neither clears the target first.
  `forgetImages()`, `forgetGlyphs()` empty the caches.
- `canvas`: `Canvas2D(width, height, fonts)`: HTML canvas without a script language. `state` holds the attributes (`fill`, `stroke`, `line`,
  `alpha`, `op` from `opOf(name)`, `smooth`, shadow, font, text alignment). `save`, `restore`, `reset`, `resize`; transforms; path building,
  `addPath`; `fill`, `stroke`, `clip`, `fillRect`, `strokeRect`, `clearRect`, `fillPath`, `strokeOwnPath`, `clipOwnPath`; `isPointInPath`,
  `isPointInStroke`; `fillText`, `strokeText`, `measureText` (code points); `drawImage`, `getImageData`, `putImageData`. Styles:
  `colorStyle`, `linearStyle`, `radialStyle`, `conicStyle` (then `addStop`), `patternStyle`.
- `blend`: `OP_*` numbers and `composite`. `DisplayItem.PushLayer.blendMode` counts in the order of CSS `mix-blend-mode`: 0 normal,
  1 multiply, … 15 luminosity, 16 plus-darker, 17 plus-lighter.
- `filter`: `applyFilters`, `filterMargin`: CSS filter functions on a `Surface`.
- `device`, `shader`, `scale`, `blur`, `text`, `borders`, `trig`: what these stand on.

What a display list means here: rectangles snap to device px while the transform only scales and moves; a `PushTransform` matrix is in CSS px of
the page, its origin already in it; `BoxShadow.rect` is the border box, for `inset` the padding box, and its `radii` are that box's; `GlyphRun` offsets
are y up. A `Bitmap` that is not premultiplied is taken to be a decoded image that does not change: its scaled copies are kept.

Time: a page-like list at 1280x720 (cards with shadows, every border style, gradients, text, images, layers, a turned part) built natively with
`loup-bootstrap build --target native` takes about 17 ms of processor time a repaint, about 30 ms for the first with empty caches, on a busy
shared 4-core cloud machine. In the Stage0 interpreter it is seconds. Lists and canvas calls made of random hostile numbers were run natively
too: nothing fails; the worst canvas case, a dashed outline of 50000 dashes, takes seconds.

Text: the edges of dark glyphs are made stronger, so that thin strokes of small text do not look pale. Fonts with colour glyphs (layers or
pictures) are asked through `FontSource`; a text's shadow then has the glyphs' shape in one colour.

Layers: `PushFilter` runs `filter` over what is drawn in it, `PushMask` puts its content on the layer around it by a `MASK_*`,
`BackdropFilter` reads what the current layer has so far, not the ones below it. `FilterFunction.Reference` is left out here.

A canvas's shadow is made on a picture of the part of the canvas that the shape and its blur touch; one of more than 16 million px is not drawn.
An operation that changes what lies around the shape too (`copy`, `source-in` and the like) is done in strips of 2 million px.

Not yet: subpixel (LCD) text, colour spaces other than sRGB, drawing on
more than one core. In the canvas: shadow offsets are rounded to whole px, `letterSpacing`, `wordSpacing` and `direction` by text content (one
direction holds for a whole text), ink bounds in `measureText`. Blurs stop growing at a standard deviation of 150 px, dashes at 50000 a path.

Sources: CSS Backgrounds 3, CSS Images 3 and 4, Compositing and Blending 1, the HTML standard's canvas chapter, SVG 2 (strokes), Filter Effects 1
(the three boxes). `borders` follows Ladybird's `Libraries/LibWeb/Rust/src/painting/record/paint/border.rs` (BSD-2-Clause, `LICENSES/ladybird.txt`);
the rest is our own.
