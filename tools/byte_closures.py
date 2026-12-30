#!/usr/bin/env python3
"""byte_closures.py [ROOT]: closures that use `bytes` of the function around them, a parameter or a local, and may be kept. Exit 1 if there is one.

Compilers do not count it. Give the closure an object (`Held`, `Packed`) or a number instead. A closure that goes only to a function of AT_ONCE,
which runs it before it returns, is no matter. The text alone is read: the type of a local is its own, or that of the functions and fields
with the name that it is made from, those of the same file first.
"""
import pathlib
import re
import sys

AT_ONCE = {"enter"}
MADE = {"bytesFromInts", "utf8"}


def masked(t):
    """The same length, with comments and texts blanked."""
    out, i = list(t), 0
    while i < len(t):
        if t.startswith('"""', i):
            j = t.index('"""', i + 3) + 3
        elif t[i] == '"':
            j = i + 1
            while t[j] != '"':
                j += 2 if t[j] == "\\" else 1
            j += 1
        elif t[i] == "#":
            j = t.find("\n", i)
            j = len(t) if j < 0 else j
            out[i] = " "
        else:
            i += 1
            continue
        for k in range(i + 1, j if t[i] == "#" else j - 1):
            if out[k] != "\n":
                out[k] = " "
        i = j
    return "".join(out)


def end(t, start, a, b):
    depth = 0
    for j in range(t.index(a, start), len(t)):
        depth += (t[j] == a) - (t[j] == b)
        if depth == 0:
            return j + 1
    return len(t)


def parameters(t, start):
    out, depth, one = {}, 0, ""
    close = end(t, start, "(", ")")
    for c in t[t.index("(", start) + 1:close - 1] + ",":
        depth += (c in "([") - (c in ")]")
        if c == "," and depth == 0:
            m = re.match(r"\s*(?:\w+ )?(\w+): (.*)", one, re.S)
            if m:
                out[m[1]] = m[2].split(" = ")[0].strip()
            one = ""
        else:
            one += c
    return out, close


class Types:
    def __init__(self, files):
        self.answers, self.fields, self.own = {}, {}, {}
        for t in files.values():
            for m in re.finditer(r"\bfunc (\w+)\(", t):
                g = re.match(r"\s*:\s*([\w\[\]?, ]+?)\s*[{;\n]", t[end(t, m.start(), "(", ")"):])
                for d in (self.answers, self.own.setdefault(t, {})):
                    d.setdefault(m[1], set()).add(g[1] if g else "void")
            for m in re.finditer(r"(?:let|var) (\w+): ([\w\[\]?, ]+?)\s*[;=\n]", t):
                self.fields.setdefault(m[1], set()).add(m[2])

    def of(self, t, value):
        value = value.strip()
        if value.startswith('b"'):
            return {"bytes"}
        m = re.fullmatch(r"(?:\w+(?:\([^()]*\))?\.)*(\w+)\(.*\)(?:!|\.unwrap\(\))?", value, re.S)
        if m:
            mine = self.own[t].get(m[1]) if value.startswith("self.%s(" % m[1]) else None
            return {"bytes"} if m[1] in MADE else mine or self.answers.get(m[1], set())
        m = re.fullmatch(r"(?:\w+\.)+(\w+)", value)
        if m:
            return self.fields.get(m[1], set())
        if value.startswith(("if", "match")):
            return set().union(*[self.of(t, x) for x in re.findall(r"(?:\{|=>)\s*([^{};,]+?)\s*(?:\}|,)", value)])
        return set()


def around(t, at, types):
    """The names that stand in the functions around `at`, with the types each may have, and where the innermost function begins."""
    out, inner = {}, 0
    for f in re.finditer(r"\bfunc(?: \w+)? ?(?:\[[^\]]*\])?\(", t[:at]):
        given, close = parameters(t, f.start())
        body = t.find("{", close)
        if body < 0 or ";" in t[close:body] or not body < at < end(t, body, "{", "}"):
            continue
        inner = body
        for name, kind in given.items():
            out[name] = {kind}
        for m in re.finditer(r"\b(?:let|var) (\w+)(?:: ([^=;]+?))? = ([^;]*);", t[body:at]):
            out[m[1]] = {m[2]} if m[2] else types.of(t, m[3])
        for m in re.finditer(r"\b(?:Some|Ok)\((\w+)\) =>", t[body:at]):
            from_ = re.match(r"match\s*\(?\s*([^{]*?)\)?\s*\{", t[t.rfind("match", 0, body + m.start()):])
            out[m[1]] = types.of(t, from_[1]) if from_ else set()
    return out, inner


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent)
    files = {}
    for p in sorted(root.glob("packages/fezzik/*/**/*.l*")) + sorted(root.glob("app/src/**/*.l*")):
        if p.suffix in (".lphc", ".loup") and not {"build", "tests", "tools"} & set(p.relative_to(root).parts):
            files[p] = masked(p.read_text(errors="replace"))
    types, bad = Types(files), 0
    for p, t in files.items():
        for m in re.finditer(r"\bfunc ?\(", t):
            own, close = parameters(t, m.start())
            if not re.match(r"\s*(:[^{=;]*)?\{", t[close:]):
                continue
            body = t[t.index("{", close):end(t, close, "{", "}")]
            names, inner = around(t, m.start(), types)
            named = re.search(r"\blet (\w+) = $", t[:m.start()])
            if named:
                rest = t[end(t, close, "{", "}"):end(t, inner, "{", "}")]
                uses = re.findall(r"(\w*)\(?\b%s\b" % named[1], rest)
                if uses and all(u in AT_ONCE for u in uses):
                    continue
            for name, kinds in names.items():
                if name in own or re.search(r"\b(?:let|var) %s\b" % name, body) or not any(re.search(r"\bbytes\b", k) for k in kinds):
                    continue
                if re.search(r"(?<![\w.])%s\b" % name, body):
                    bad += 1
                    print(f"{p.relative_to(root)}:{t[:m.start()].count(chr(10)) + 1}: `{name}`, which is `bytes`, in a closure")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
