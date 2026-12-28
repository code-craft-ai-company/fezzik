#!/usr/bin/env python3
"""Finds three forms that a native build of Loup never frees, or crashes on; docs/port-guide.md says what to write instead.

1. `remove` or `pop` on a list or dict of structs or tuples with a text, list or object in them, and `remove` on a dict
   whose values are of an interface or a function type.
2. A closure made inside of a closure and given straight to a method.
3. A comprehension.

usage: tools/losses.py [ROOT]; ends with 1 if there is any. It reads the text alone: a dict that is a field is
looked for by its name in its own file and in those that import from it and declare no other of that name.
"""
import glob
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def masked(t):
    """The same length, with comments and texts blanked."""
    o, i = list(t), 0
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
        else:
            i += 1
            continue
        for k in range(i, j):
            if o[k] != "\n":
                o[k] = " "
        i = j
    return "".join(o)


def end(t, start, a, b):
    d = 0
    for j in range(t.index(a, start), len(t)):
        d += (t[j] == a) - (t[j] == b)
        if d == 0:
            return j + 1
    return len(t)


def called(t, x):
    """What is called with the argument at x, if anything."""
    d = 0
    for j in range(x - 1, -1, -1):
        if t[j] in ")]":
            d += 1
        elif t[j] in "([":
            if d == 0:
                return re.search(r"[\w.]*$", t[:j])[0] if t[j] == "(" else ""
            d -= 1
        elif t[j] in ";{}" and d == 0:
            return ""
    return ""


files = {}
for part in ("packages/fezzik", "app/src"):
    for f in sorted(glob.glob(f"{ROOT}/{part}/**/*.l*", recursive=True)):
        if f.endswith((".lphc", ".loup")) and "/tests/" not in f and "/tools/" not in f:
            files[f] = masked(open(f, encoding="utf-8").read())
PLAIN = {"int", "float", "bool", "byte", "int32", "uint32", "int64", "uint64", "uint8", "float32"}
names, structs = set(), set()
for t in files.values():
    names |= {m[1] for m in re.finditer(r"^(?:pub )?interface (\w+)", t, re.M)}
    for m in re.finditer(r"^(?:pub )?struct (\w+)", t, re.M):
        if set(re.findall(r":\s*(\w+)", t[m.end():end(t, m.end(), "{", "}")])) - PLAIN:
            structs.add(m[1])


def module(f):
    return re.sub(r"\.\w+$", "", os.path.basename(f))


found = []
for f, t in files.items():
    for m in re.finditer(r"\b(?:var|let|edits|shares) (\w+): (list\[|dict\[\w+, )", t):
        kind = re.match(r"\w+|\(", t[m.end():])
        if not kind or not (kind[0] == "(" or kind[0] in structs or (m[2] != "list[" and (kind[0] == "fn" or kind[0] in names))):
            continue
        if kind[0] == "(" and not set(re.findall(r"\w+", t[m.end():end(t, m.end(), "(", ")")])) - PLAIN:
            continue
        for g, u in files.items():
            if g != f and (re.search(r"\b%s:" % m[1], u) or not re.search(r"^from [\w.]*\b%s import" % module(f), u, re.M)):
                continue
            for r in re.finditer(r"(?<![\w])((?:[\w]+\.)*)%s\.(remove|pop)\(" % m[1], u):
                found.append((g, u[:r.start()].count("\n") + 1, f"{r[2]} on `{m[1]}`, {m[2][:4]} of {'tuples' if kind[0] == '(' else 'functions' if kind[0] == 'fn' else kind[0]}"))
    for m in re.finditer(r"\bfor ?\(", t):
        before = t[:m.start()].rstrip()[-1:]
        if before and before not in ";{}>":
            found.append((f, t[:m.start()].count("\n") + 1, "a comprehension"))
    seen = set()
    for m in re.finditer(r"\bfunc ?\(", t):
        body = t.index("{", end(t, m.start(), "(", ")"))
        for r in re.finditer(r"\bfunc ?\(", t[body:end(t, body, "{", "}")]):
            x = body + r.start()
            if x not in seen and "." in called(t, x):
                found.append((f, t[:x].count("\n") + 1, f"a closure in a closure, given to `{called(t, x)}`"))
            seen.add(x)
for f, line, what in sorted(set(found)):
    print(f"{os.path.relpath(f, ROOT)}:{line}: {what}")
sys.exit(1 if found else 0)
