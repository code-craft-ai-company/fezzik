# fezzik.font

Font files, matching, shaping, and the Unicode algorithms that text needs. Text is a `list[int]` of code points everywhere. Fonts are
hostile input: reads outside a file answer 0, and steps, depth and sizes are bounded.

## Fonts

- `fontset`: `FontSet(base: FontSource?)`, the `FontSource` of an application or, over another set, of a page.
  `add(file, family, weight, slant, ranges)` takes a font file (`""` and -1: as the file says), `addFace` a parsed one, `addEntry` a
  `FaceEntry` with ranges of weight and stretch that may load later, `setProvider(FontProvider)` a source of more families,
  `setGeneric(name, families)` what "serif" stands for. `version` counts up when layouts become stale. Beyond the interface: `faceOf`,
  `hasFamily`, `bitmap(font, glyph, ppem)`, the undecoded `picture` of a colour font. Made-up bold and oblique; font 0 of a
  set without fonts is a box.
- `disk`: what finding fonts needs of the disk; `disk_posix`, `disk_windows` and `disk_io` (interpreter) give it.
- `host_fonts`: `systemFonts(disk): FontSet` with the fonts of the machine, found and read lazily; `HostFonts(disk, dirs)`, the provider;
  `fontDirectories()`; `bundledFace()`, DejaVu Sans from `loup.ui.text.dejavu_data`, used when the machine has no fonts.
- `face`: `parseFont(data, index): Result[FontFace, string]` for TrueType, CFF, CFF2 and collections. `parseFontAt(FontBytes, index)`
  reads a file where it lies, such as in memory that several processes share. `FontFace` has metrics, names, `axes`,
  `withAxes(values)`, `glyphOf`, `advance`, `outline`, `colorLayers`, `paletteColor`, `bitmap`.
- `woff`: `unwrapWebFont(data): Result[bytes, string]` for WOFF and WOFF2; other files pass unchanged.
- `shape`: `Shaper(face).shape(text, rtl, features, language): ShapedText` in font units: GSUB, GPOS, GDEF, kerning, Arabic joining, the Indic
  scripts, Khmer, Myanmar and the Universal Shaping Engine. `readFeature(text)` reads `"liga=0"`.
- `otl` applies lookups, `plan` picks them, `indic`, `use`, `syllables` reorder; `sfnt`, `glyf`, `cff`, `variations` read tables.

## fezzik.font.unicode

- `lineBreaks(text: list[int]): list[int]`: for each index, may a line break AFTER it: 0 no, 1 yes, 2 must (UAX 14). The last index gets 2.
- `lineBreaksOf(text: list[int], rule: int): list[int]`: the same for `word-break`; rules are `LB_RULE_NORMAL`, `_BREAK_ALL`, `_KEEP_ALL`, `_ANYWHERE` (numbered as style's `BREAK_*`).
- `graphemeBreaks(text: list[int]): list[int]`, `wordBreaks(text: list[int]): list[int]`: 1 where a cluster or word ends after the index (UAX 29).
- `bidiLevels(text: list[int], baseRtl: bool): list[int]`: embedding levels (UAX 9, up to I2), one per character; paragraph separators end a paragraph.
- `bidiLineLevels(text: list[int], levels: list[int], start: int, end: int, baseRtl: bool): list[int]`: the levels of the line `[start, end)`, rule L1 applied.
- `bidiVisualOrder(levels: list[int]): list[int]`: rule L2: the k-th from the left is the item with this index. Items are characters or whole runs.
- `needsBidi(text: list[int]): bool`: false when every level would be 0 in a left-to-right paragraph.
- `firstStrongRtl(text: list[int]): int`: 1 right-to-left, 0 left-to-right, -1 no strong character (`dir=auto`, `unicode-bidi: plaintext`).
- `scriptOf(cp: int): int` (`SCRIPT_*`), `scriptRuns(text: list[int]): list[int]` (common and inherited characters take their neighbours' script),
  `scriptTag(script: int): string` (OpenType).
- `generalCategory(cp: int): int` (`GC_*`), `isLetter`, `isMark`, `isPunctuation`, `isSpaceSeparator`, `isDefaultIgnorable`, `isEmojiPresentation`,
  `isExtendedPictographic`, `isWide`, `combiningClass`, `joiningType`, `mirrorOf`, `decomposeOnce`, `composePair`.

`shapeIn` takes a language as HTML's `lang` has it; `fezzik.font.languages` has the OpenType tags of about 75. Runs of up to 1024
characters are kept, 500,000 characters in all, so that a second layout does not shape again.

## Not yet

- Shaping: HarfBuzz's vowel constraints (a dotted circle between certain vowels), `stch`, Arabic without GSUB, AAT `morx`/`kerx`, vertical text.
- COLR version 1, SVG glyphs. Text is painted with the first palette of a font only.
- Optical size is not set from the font size; `font-variation-settings`, `size-adjust` and metric overrides of `@font-face`.
- The system's own aliases (fontconfig, the Windows registry) are not read; `.pfb`, `.pcf` and `.dfont` files are skipped.

## Sources

- `unicode_data.lphc`, `syllable_data.lphc`: made by `tools/gen_unicode.py` and `tools/gen_syllables.py` from the Unicode Character Database
  (Unicode License v3) and HarfBuzz's syllable grammars.
- `shape`, `plan`, `otl`, `indic`, `use`, `syllables` follow HarfBuzz ("Old MIT" licence). The files, WOFF and matching follow the OpenType,
  WOFF, WOFF2 and CSS Fonts 4 specifications.
- `unicode` takes break and bidi rules from UAX 9, 14 and 29, with ideas from `loup.ui.text`.
