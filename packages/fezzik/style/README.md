# fezzik.style

From style sheets and a document to `fezzik.base.style.ComputedStyle`: property values, the cascade, inheritance, the browser's own sheet.

## `fezzik.style.engine`

- `StyleEngine(environment: MediaEnvironment, rootFontSize: int, own: BrowserSheets? = None)` — `rootFontSize` in px, what `medium` is (16). It starts with the browser's own sheet, which it parses unless it is given `own`: make one `BrowserSheets()` for all documents of a process.
- `addSheet(sheet: StyleSheet)`, `removeSheet(sheet)`, `setSheets(list)`, `setEnvironment(environment)`, `setUserFontSize(px)`,
  `setBase(url)` (the document's address, for style attributes). A sheet whose `version` changes is seen by itself; quirks mode follows from the tree.
- `styleTree(tree: HtmlTree, m: MatchContext): StyleMap` — every element's style.
- `restyle(edits map, tree, m, node): list[int]` — again, for `node` and all in it, after a change of attributes, children or state; gives
  the nodes that now have another style. `map.setFlat(flat)` before it when the document has another `flatTree()`: nodes that are not in it
  have no style. A change that reaches siblings (`+`, `~`, `:nth-child`) wants the parent as `node`.
- `styleOne(tree, m, node, parent: ComputedStyle?): ComputedStyle` — one element, without a map.
- `pseudo(edits map, tree, m, node, name: string): ComputedStyle?` — any other pseudo-element (`placeholder`, `selection`, `backdrop`, ...).
- `setTreeSheets(list[TreeSheets]): list[int]` — the sheets of shadow trees by root; gives the roots whose rules are others now. Roots with the same
  sheet objects share an index. An element has the rules of its own tree, by `:host` those of the tree it is the host of, and by `::slotted()` those of the
  trees with a slot that it is in; of normal declarations the outermost tree's count most, of important ones the innermost's.
- `rules(): RuleIndex` — the document's font faces and the rest of `fezzik.css.rules`; `usesState`, `mentions` and `keyframes` ask all trees.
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
8 hard-light, 9 soft-light, 10 difference, 11 exclusion, 12 hue, 13 saturation, 14 color, 15 luminosity, 16 plus-darker,
17 plus-lighter (`BLEND_*` in `fezzik.base.display`). `unicodeBidi` is a `BIDI_*`.

How it works: a rule's declarations are read once (`cascade`, `values`); a value that needs nothing of the element is kept, one with `em`,
`currentcolor`, `var()` and so on is read again for each. Elements with the same parent style and the same rules share a style object.

## Not yet

- No field in `ComputedStyle`, so not understood: `perspective`, `scroll-snap-*` and `scroll-margin`, `will-change`, `contain`, SVG's `fill`
  and `stroke` (`fezzik.svg` reads those).
- 3-D transforms are laid flat.
- `min()`, `max()` and `clamp()` with percentages are kept as bounds of a `Len`, one below and one above; sums that need more than those
  take the viewport's width for the reference.
- Unknown counter styles, and those of `@counter-style`, become decimal. `mask-border` is not understood; `filter: url()` keeps only the reference.
- `ch` and `ex` are half the font size: the font is not asked. `cqw` and its fellows measure the viewport.
- `@property` types are not checked, `dir=auto` does not look at the text.
- `background-repeat`, `-clip`, `-origin` and `-size` without an image answer their initial values in the computed style.
- Transforms with different kinds of steps change at the half instead of as matrices.

## Sources

The CSS drafts (Values 4, Color 4 and 5, Cascade 5, Variables, Backgrounds 3, Grid 2, Easing 2, Web Animations), HTML's rendering section,
Ladybird's `Default.css`, `QuirksMode.css` and `LibWeb/CSS` (BSD-2-Clause, `LICENSES/ladybird.txt`).
