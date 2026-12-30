#!/usr/bin/env python3
"""self_closures.py [ROOT]: `self` in a comprehension or a closure, tests included. Exit 1 if there is one.

The bootstrap compiler makes a closure of a comprehension, and `self` is None in a closure (loup#4263): a native build reads from address 0 and
ends at the first call. Write `let m = self;` before it. The text alone is read; a set comprehension `{x for …}` is not found.
"""
import pathlib
import re
import sys

PAIRS = {"(": ")", "[": "]", "{": "}"}
SELF = re.compile(r"(?<!\w)(?<!(?<!\.)\.)self\b")   # also `0..self.n`


def masked(t):
    """The same length, with comments and texts blanked, but not what a text with `i` before it computes."""
    def blank(m):
        if not m[0].startswith('i"'):
            return re.sub(r"[^\n]", " ", m[0])
        return re.sub(r"\{\$.*?\$\}|[^\n]", lambda p: "  " + p[0][2:-2] + "  " if len(p[0]) > 1 else " ", m[0], flags=re.S)
    return re.sub(r'"""[\s\S]*?"""|(?<!\w)i"(?:\\.|\{\$.*?\$\}|[^"\\])*"|"(?:\\.|[^"\\])*"|#[^\n]*', blank, t)


def end(t, a):
    """Behind the bracket that closes the one at a."""
    d = 0
    for j in range(a, len(t)):
        d += (t[j] == t[a]) - (t[j] == PAIRS[t[a]])
        if d == 0:
            return j + 1
    return len(t)


def around(t, x):
    """The bracket that is open at x, or -1."""
    d = 0
    for j in range(x - 1, -1, -1):
        d += (t[j] in ")]}") - (t[j] in "([{")
        if d < 0:
            return j
    return -1


def bare(t):
    """Without what stands in brackets."""
    d, out = 0, ""
    for c in t:
        d -= c in ")]}"
        out += c if d == 0 and c not in ")]}" else " "
        d += c in "([{"
    return out


def isComprehension(t, a, x):
    """Whether the `for` at x, directly in the bracket at a, belongs to a comprehension."""
    if t[a] != "{":
        return t[a] == "["
    before = bare(t[a + 1:x]).strip()
    return ";" not in before and re.search(r":\s*\S", before) and not re.match(r"(let|var|const|if|for|while|match|return|try|safe)\b", before)


def isInner(t, x):
    """Whether the named function at x stands in the body of another function."""
    a = around(t, x)
    if a < 0:
        return False
    head = t[max(t.rfind(c, 0, a) for c in ";{}") + 1:a]
    return not re.search(r"\b(class|interface|struct|enum|impl|extend)\b", head)


def places(t):
    for m in re.finditer(r"\bfor (?:\w+|\([\w, ]+\)|\((?:\w+|\([\w, ]+\)) in\b)", t):
        a = around(t, m.start())
        if a >= 0 and isComprehension(t, a, m.start()):
            yield a, t[a:end(t, a)], "a comprehension"
    for m in re.finditer(r"\bfunc\b\s*(?:(\w+)\s*(?:\[[^\]]*\])?)?\(", t):
        if m[1] and not isInner(t, m.start()):
            continue
        x = end(t, m.end() - 1)
        g = re.match(r"[^{;=]*(\{|=>)", t[x:])
        if g and g[1] == "{":
            yield m.start(), t[x + g.end() - 1:end(t, x + g.end() - 1)], "a closure"
        elif g:
            a = around(t, m.start())
            body = t[x:end(t, a) - 1 if a >= 0 else len(t)]
            stop = re.search(r"[;,]", bare(body))
            yield m.start(), body[:stop.start()] if stop else body, "a closure"


root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent)
found = 0
for part in ("packages", "app", "tools"):
    for f in sorted((root / part).rglob("*.l*")):
        if f.suffix in (".lphc", ".loup", ".lpscr") and not {"build", ".temp"} & set(f.relative_to(root).parts):
            t = masked(f.read_text(encoding="utf-8"))
            for x, text, what in places(t):
                if SELF.search(text):
                    found += 1
                    print(f"{f.relative_to(root)}:{t.count(chr(10), 0, x) + 1}: `self` in {what}")
sys.exit(1 if found else 0)
