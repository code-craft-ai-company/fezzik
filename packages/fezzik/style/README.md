# fezzik.style

From style sheets and a document to `fezzik.base.style.ComputedStyle`: property values, the cascade, inheritance, the browser's own sheet.

## `fezzik.style.engine`

- `StyleEngine(environment: MediaEnvironment, rootFontSize: int)` — `rootFontSize` in px, what `medium` is (16). It starts with the browser's own sheet.
- `addSheet(sheet: StyleSheet)`, `removeSheet(sheet)`, `setSheets(list)`, `setEnvironment(environment)`, `setUserFontSize(px)`,
  `setBase(url)` (the document's address, for style attributes). A sheet whose `version` changes is seen by itself; quirks mode follows from the tree.
- `styleTree(tree: HtmlTree, m: MatchContext): StyleMap` — every element's style.
- `restyle(edits map, tree, m, node): list[int]` — again, for `node` and all in it, after a change of attributes, children or state; gives
  the nodes that now have another style. A change that reaches siblings (`+`, `~`, `:nth-child`) wants the parent as `node`.
- `styleOne(tree, m, node, parent: ComputedStyle?): ComputedStyle` — one element, without a map.
- `pseudo(edits map, tree, m, node, name: string): ComputedStyle?` — any other pseudo-element (`placeholder`, `selection`, `backdrop`, ...).
- `rules(): RuleIndex` — font faces, `usesState` and the rest of `fezzik.css.rules`.
- Container queries: when `asksContainers` is true after `styleTree`, layout calls `setContainerSizes({node: (width, height)})` with the
  content boxes in layout units and restyles. Until then no size is known and those rules do not apply.

`StyleMap`: `of(node): ComputedStyle` (a text's is its parent's), `before(node)`, `after(node)`, `marker(node)`: `ComputedStyle?`,
`extra(node): ExtraStyle` (`fezzik.style.extra`: what `ComputedStyle` has no field for: `appearance`, `user-select`, `caret-color`,
animations, transitions, ...), `idOf(node)`, the same number for nodes that share a style. Nobody but this package changes styles.

## The others

- `fezzik.style.declared`: `understands(d: Declaration): bool`; `KnownProperties`, the `SupportsCheck` for `fezzik.css.rules`.
- `fezzik.style.computed_text`: `computedText(style, property, extra): string` (getComputedStyle; "" for unknown), `computedNames()`.
  Used sizes (`width: auto` as px) are for whoever has the box. A declaration's text: `fezzik.css.sheet.declarationText`.
- `fezzik.style.keyframes`: `resolveKeyframes(edits engine, map, tree, m, node, name): list[Frame]`, `animationProgress(...)`,
  `sampleKeyframes(frames, base, progress, timing): ComputedStyle`; for transitions `mixStyles(a, b, t, names)`, `differs(a, b, property)`,
  `propsOf(names, rtl)`, `ease(timing, t)`. Property numbers are those of `fezzik.style.props`. Who runs the clock is not decided here.
- `fezzik.style.color`: `parseColorText(text: string): int?` (canvas, `<input type=color>`); `fezzik.style.texts`: `colorText(argb)`.
- `fezzik.style.ua`: `uaSheet(): string`, `quirksSheet(): string`.

`blendMode` counts as Compositing 1 lists them: 0 normal, 1 multiply, 2 screen, 3 overlay, 4 darken, 5 lighten, 6 color-dodge, 7 color-burn,
8 hard-light, 9 soft-light, 10 difference, 11 exclusion, 12 hue, 13 saturation, 14 color, 15 luminosity, 16 plus-lighter.
`unicodeBidi`: 0 normal, 1 embed, 2 isolate, 3 bidi-override, 4 isolate-override, 5 plaintext.

How it works: a rule's declarations are read once (`cascade`, `values`); a value that needs nothing of the element is kept, one with `em`,
`currentcolor`, `var()` and so on is read again for each. Elements with the same parent style and the same rules share a style object.

## Not yet

- No field in `ComputedStyle`, so not understood: `filter`, `backdrop-filter`, `clip-path`, `mask`, `perspective`, `writing-mode`,
  `border-image`, `line-clamp`, `scroll-*`, `will-change`, `contain`, SVG's `fill` and `stroke`.
- 3-D transforms are laid flat. `background-clip: text` gives the text the background's colour instead.
- `min()`, `max()` and `clamp()` with a percentage are exact for `width` and `height`; elsewhere the viewport's width stands for the reference.
- A gradient `to` a corner has a fixed angle, radial gradients have no size keywords. String markers and unknown counter styles
  become a disc and decimal; `lower-greek` and `@counter-style` too.
- `ch` and `ex` are half the font size: the font is not asked. `cqw` and its fellows measure the viewport.
- `@property` types are not checked, `dir=auto` does not look at the text, subgrid, `::first-line` and `::first-letter` only through `pseudo`.
- Transforms with different kinds of steps change at the half instead of as matrices.

## Sources

The CSS drafts (Values 4, Color 4 and 5, Cascade 5, Variables, Backgrounds 3, Grid 2, Easing 2, Web Animations), HTML's rendering section,
Ladybird's `Default.css`, `QuirksMode.css` and `LibWeb/CSS` (BSD-2-Clause, `LICENSES/ladybird.txt`).
