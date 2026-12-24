# fezzik.js

JavaScript.

## Front end

| Module | Public API |
|---|---|
| `fezzik.js.ast` | `Ast`: the tree, nodes as numbers in parallel lists. Every kind's fields are in the comments of `ast.loup` |
| `fezzik.js.lexer` | `Lexer`: tokens, driven by the parser |
| `fezzik.js.parser` | `parseScript(source: string, strict: bool): Result[Ast, ParseProblem]` |
| | `parseModule(source: string): Result[Ast, ParseProblem]` |
| | `parseFunctionBody(kind: int, parameters: string, body: string): Result[Ast, ParseProblem]`: for `Function`; kind is the FN_ASYNC and FN_GENERATOR bits; the script holds one expression statement, the N_FUNCTION, whose name is `anonymous` |
| | `parseEval(source: string, where: EvalPlace): Result[Ast, ParseProblem]`: for `eval`; `EvalPlace {strict, newTarget, superProperty, superCall, arguments_}` say what the code around allows |
| | `struct ParseProblem {message, line, column}`: throw a SyntaxError with it |
| `fezzik.js.scope` | `analyze(ast: Ast): Result[Scopes, ParseProblem]` for a script, a module or `Function`: run it after EVERY parse, for it also finds names declared twice and unknown private names |
| | `analyzeEval(ast: Ast, strict: bool, privateNames: list[string]): Result[Scopes, ParseProblem]` |
| `fezzik.js.regexp_compile` | `compileRegExp(pattern: string, flags: string): Result[RegExpProgram, string]`; the program has `groupCount` (without group 0) and `groupNames: list[(string, int)]` |
| | `compileRegExpUnits(pattern: list[int], flags: string)`: the same for a pattern in UTF-16 code units, which can have lone surrogates; `unitsOf(s: string): list[int]` |
| `fezzik.js.regexp_run` | `runRegExp(p: RegExpProgram, units: list[int], start: int, stepLimit: int): RegExpResult`; `RegExpResult {status, groups}`: status is REGEXP_NO_MATCH, REGEXP_MATCH or REGEXP_LIMIT, groups has start and end of each group, -1 for one that took no part. It searches on from `start`, or with the flag `y` matches only there |

How a compiler uses `Scopes` stands at the top of `scope.loup`.

Trees and patterns that nest too deep are errors (500 levels for source, 200 groups for a pattern). The step limit of `runRegExp` counts single operations: 10^8 of them
take a few seconds in a native build.

Not yet in the front end: `using` declarations; decorators; `import defer` and `import source`; the seven properties of strings of the flag `v`
(`\p{RGI_Emoji}` and the like: a syntax error); lone surrogates in the source text itself (a Loup string cannot hold them; escapes work).

Sources of the front end: ECMAScript 2025 with Annex B. `regexp_unicode_data.loup` is made by `tooling/gen_unicode.py` from the Unicode Character Database 17.0
(Unicode License V3).
