# fezzik.font

Font files, matching, shaping, and the Unicode algorithms that text needs. Text is a `list[int]` of code points everywhere.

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
