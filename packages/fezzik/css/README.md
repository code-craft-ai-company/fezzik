# fezzik.css

CSS without the meaning of its properties: tokens, sheets, selectors, media queries, and an index that finds the rules for an
element. It works on `loup.html.tree`'s `HtmlTree` and touches no host.

**`fezzik.css.tokens`** — `tokenize(text): list[Token]`, `tokensText(tokens)`, `Token {kind, text, number, isInteger, unit, isId}`
(`T_*`), `TokenStream(tokens)` with `peek peekAt next skipSpace take takeWord takeDelim block component seek atEnd`, and
`isWord isFunction isDelim splitCommas trimTokens lowerAscii sameWord identText stringText unicodeRanges`. The list is flat: a
function's arguments follow it up to its `T_RIGHT_PAREN`. Units are in lower case, names as written.

**`fezzik.css.sheet`** — `parseStyleSheet(text, baseUrl, origin): StyleSheet`, `parseDeclarationList(text)` for style attributes,
`Declaration {name, value, important}`, `CssRule` (`kind` is a `RULE_*`, which says what fields it uses), `parseRule`. For CSSOM:
`insertRule deleteRule insertRuleInto deleteRuleFrom setSelectorText setMedia setDisabled cssText`. Whoever loads an `@import`
gives it its sheet with `rule.setSheet(…)`, then calls `sheet.touch()`. Rules stand in each other 32 deep at most, in a text that is
read and by `insertRuleInto`.

**`fezzik.css.selector`** — `parseSelectorText(text): list[Selector]?`, `selector.specificity`, `selector.pseudo`,
`matches(sel, tree, node, context)`, `querySelector`, `querySelectorAll`, `Matcher(tree, context)` for many nodes, the interface
`MatchContext {hasState(tree, node, STATE_*), scopeRoot()}`, `attributeState` for the states that attributes give, and
`PlainContext`, which has no others. `matcher.setFlat(flat)`, `enter(root)`: the selectors asked then stand in the sheets of that shadow tree, where `:host` is its host.

**`fezzik.css.media`** — `parseMediaList(tokens)`, `mediaMatches(media, env)`, `MediaEnvironment`, `Condition` with
`evaluateCondition(c, leaves)`, `ContainerCheck(width, height, units)` for `@container`.

**`fezzik.css.rules`** — `RuleIndex(env, supports)`: `addSheet(sheet)` for each in order, `finish()`, then
`matching(tree, node, pseudo, context): list[MatchedRule]`, the weakest first, so that normal declarations can be applied in that
order; `pseudo` is "" or a name such as "before". For a pass over a document make one `Matcher` and call `matchingWith(matcher, node,
pseudo)`: much faster. `MatchedRule` has `rule sheet origin layer specificity proximity order containers`; ask
`containerMatches(rule, check)` for each of `containers` once the sizes are known. For important declarations origins and layers count
the other way round. Also `keyframes(name)`, `fontFaces`, `properties`, `counterStyles`, `hasPseudo(name)`,
`usesState(state)`, `mentions(key)` and `mediaChanged(env)`, which say whether styles have to be made again.

## Not yet

`::part()` (read, never matches), `:has()` of a host in its own tree, `:state()`, a pseudo-class after a pseudo-element, `||`,
`@page`, `@font-feature-values`, `@position-try`, `@function`, `style()` and `scroll-state()` in `@container` (unknown, so false);
`@starting-style` is kept in the sheet but not indexed.

## Sources

The CSS drafts (Syntax 3, Selectors 4, Nesting, Cascade 5 and 6, Media Queries 5, Conditional 5), Ladybird's `LibWeb/CSS` (BSD-2-Clause,
`LICENSES/ladybird.txt`).
