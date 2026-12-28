#!/usr/bin/env python3
"""Finds eight forms that a native build of Loup never frees, or crashes on; docs/port-guide.md says what to write instead.

1. `remove` or `pop` on a list or dict of structs or tuples with a text, list or object in them, and `remove` on a dict
   whose values are of an interface or a function type.
2. A closure made inside of a closure and given straight to a method.
3. A comprehension.
4. `return if (c) { None } else { Some(t) }`, either way round, where `t` is a new text, or any list, dict, tuple or bytes.
5. A closure given straight to a method of an object that stands in an inherited field.
6. `f(p.items)`, a list, dict or bytes, as the last use of a `p` that came out of a `Result` or an enum.
7. In a class with a struct in a field `s` that holds a text, list or object: `self.s.x = …`, `self.s.x.push(…)`, `f(self.s.x)`
   and `o.m(self.s)` (loup#3360).
8. An extern with the name of a function of another file (then loup#2124 strikes). The bootstrap compiler calls the extern in place of that function in every
   program that has both files (loup#4684).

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


imports = {f: set(re.findall(r"^from (?:[\w.]*\.)?(\w+) import", t, re.M)) for f, t in files.items()}
classes = {}
for f, t in files.items():
    for m in re.finditer(r"^(?:pub )?(?:final |abstract )*class (\w+)(?: ?: ?(\w+))?", t, re.M):
        body = (t.index("{", m.end()), end(t, m.end(), "{", "}"))
        classes[f, m[1]] = (m[2], body, set(re.findall(r"^    (?:pub )?(?:let|var) (\w+)", t[slice(*body)], re.M)))
parents = {c: (up, own) for (_, c), (up, _, own) in classes.items()}

found = []
for (f, c), (up, body, own) in classes.items():
    old = set()
    while up in parents:
        old |= parents[up][1]
        up = parents[up][0]
    t = files[f][slice(*body)]
    short = {m[1] for m in re.finditer(r"\blet (\w+) = (?:\w+\.)+(\w+);", t) if m[2] in old - own}
    for m in re.finditer(r"\bfunc ?\(", t):
        to = called(t, m.start()).split(".")
        if len(to) > 2 and to[-2] in old - own or len(to) == 2 and to[0] in short:
            found.append((f, files[f][:body[0] + m.start()].count("\n") + 1, f"a closure given to `{'.'.join(to)}`, an inherited field"))
for f, t in files.items():
    for m in re.finditer(r"\b(?:var|let|edits|shares) (\w+): (list\[|dict\[\w+, )", t):
        kind = re.match(r"\w+|\(", t[m.end():])
        if not kind or not (kind[0] == "(" or kind[0] in structs or (m[2] != "list[" and (kind[0] == "fn" or kind[0] in names))):
            continue
        if kind[0] == "(" and not set(re.findall(r"\w+", t[m.end():end(t, m.end(), "(", ")")])) - PLAIN:
            continue
        for g, u in files.items():
            if g != f and (module(f) not in imports[g] or re.search(r"\b%s:" % m[1], u)):
                continue
            for r in re.finditer(r"(?<![\w])((?:[\w]+\.)*)%s\.(remove|pop)\(" % m[1], u):
                found.append((g, u[:r.start()].count("\n") + 1, f"{r[2]} on `{m[1]}`, {m[2][:4]} of {'tuples' if kind[0] == '(' else 'functions' if kind[0] == 'fn' else kind[0]}"))
    for m in re.finditer(r"\bfor ?\(", t):
        before = t[:m.start()].rstrip()[-1:]
        # Over the field of an object with a name, and without `self`, it is clean.
        over = re.search(r"\bin (.*)", t[m.start():t.find("\n", m.end())])
        rest = t[max(t.rfind("[", 0, m.start()), t.rfind("{", 0, m.start())):t.find("\n", m.end())]
        if before and before not in ";{}>" and not (over and re.match(r"\w+\.\w+\.(entries|keys|values)\(\)", over[1]) and "self" not in rest):
            found.append((f, t[:m.start()].count("\n") + 1, "a comprehension"))
    seen = set()
    for m in re.finditer(r"\bfunc ?\(", t):
        body = t.index("{", end(t, m.start(), "(", ")"))
        for r in re.finditer(r"\bfunc ?\(", t[body:end(t, body, "{", "}")]):
            x = body + r.start()
            if x not in seen and "." in called(t, x):
                found.append((f, t[:x].count("\n") + 1, f"a closure in a closure, given to `{called(t, x)}`"))
            seen.add(x)
    kind = ""
    for m in re.finditer(r"\): ([^{};\n]*)\? \{|\): [^{};\n]* \{|\breturn if ?\(", t):
        if m[0][0] == ")":
            kind = m[1] or ""
            continue
        first = end(t, m.start(), "(", ")")
        middle = end(t, first, "{", "}")
        one, two = t[first:middle].strip(" {}"), t[middle:end(t, middle, "{", "}")].replace("else", "", 1).strip(" {}")
        some = one if two == "None" else two if one == "None" else ""
        if some.startswith("Some(") and re.match(r"string$|bytes$|list\[|dict\[|\(", kind):
            if kind != "string" or some.endswith("))") or re.fullmatch(r"Some\(\w+\)", some):
                found.append((f, t[:m.start()].count("\n") + 1, f"`{some}` in an `if` that is a value"))


def parts(s):
    """What stands between the outer commas."""
    out, d = [""], 0
    for ch in s:
        d += (ch in "([{") - (ch in ")]}")
        if ch == "," and d == 0:
            out.append("")
        else:
            out[-1] += ch
    return [p.strip() for p in out if p.strip()]


fields, payloads, answers = {}, {}, {}
for t in files.values():
    for m in re.finditer(r"^(?:pub )?(?:final |abstract )*(?:class|struct) (\w+)(?: ?: ?(\w+))?[^{\n]*", t, re.M):
        own = fields.setdefault(m[1], {"": m[2]})
        text = t[m.end():end(t, m.end(), "{", "}")]
        for g in re.finditer((r"^    " if "\n" in text else r"[{;] *") + r"(?:pub )?(?:(?:let|var) )?(\w+): ([^=;{}\n]+)", text, re.M):
            own[g[1]] = g[2].strip(" ,")
    for m in re.finditer(r"^(?:pub )?enum (\w+)[^{\n]*", t, re.M):
        for v in parts(t[t.index("{", m.end()) + 1:end(t, m.end(), "{", "}") - 1]):
            g = re.match(r"(\w+)\((.*)\)$", v, re.S)
            if g:
                payloads.setdefault(g[1], []).append((m[1], [re.sub(r"^\w+: ?", "", p) for p in parts(g[2])]))
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        g = re.match(r"\s*: Result\[([^;{}\n]*)\]", t[end(t, m.start(), "(", ")"):])
        if g:
            answers.setdefault(m[1], []).append(parts(g[1]))


def answered(t, x, value, which):
    """The types that `value`, which stands at x, may have as a Result: which = 0 for Ok, 1 for Err."""
    value = re.sub(r"\.unwrap\(\)$", "", value.strip())
    if re.fullmatch(r"\w+", value):
        said = re.findall(r"\blet %s = ([^;]*);" % value, t[:x])
        return answered(t, 0, said[-1], which) if said else []
    depth = 0
    for j in range(len(value) - 1, -1, -1):
        depth += (value[j] == ")") - (value[j] == "(")
        if depth == 0:
            return [a[which] for a in answers.get(re.search(r"\w*$", value[:j])[0], []) if len(a) > which] if value[-1] == ")" else []
    return []


for f, t in files.items():
    given = []
    for m in re.finditer(r"\bmatch\b ?", t):
        o = t.find("{", end(t, m.start(), "(", ")") if t[m.end():m.end() + 1] == "(" else m.end())
        if o < 0:
            continue
        value, depth = t[m.end():o].strip(), 0
        value = value[1:-1] if value[:1] == "(" else value
        for g in re.finditer(r"[{}()\[\]]|\b(?:(\w+)\.)?(\w+)\(([\w, ]+)\)[^=;{}]*=>\s*", t[o:end(t, o, "{", "}")]):
            if g[2] is None:
                depth += (g[0] in "([{") - (g[0] in ")]}")
            elif depth == 1:
                a = o + g.end()
                b = end(t, a, "{", "}") if t[a] == "{" else a + len(re.match(r"[^\n]*", t[a:])[0])
                if g[2] in ("Ok", "Err"):
                    given.append((g[3], answered(t, m.start(), value, int(g[2] == "Err")), a, b))
                for of, all_ in payloads.get(g[2], []):
                    if g[1] in (None, of):
                        given += [(v.strip(), [p], a, b) for v, p in zip(g[3].split(","), all_)]
    for m in re.finditer(r"\blet (\w+) = ([^;]*\.unwrap\(\));", t):
        given.append((m[1], answered(t, m.start(), m[2], 0), m.end(), end("{" + t[m.end():], 0, "{", "}") + m.end() - 1))
    for m in re.finditer(r"([\w.]+\([^;{}()]*\)\.unwrap\(\))\.\w+(?=\s*[,)])", t):
        given.append((m[1], answered(t, m.start(), m[1], 0), m.start(), m.end() + 1))
    for name, kinds, a, b in given:
        for r in re.finditer(r"(?<![\w.])%s((?:\.\w+)+)(?=\s*[,)])" % re.escape(name), t[a:b]):
            x, to = a + r.start(), called(t, a + r.start())
            for kind in kinds:
                for p in r[1][1:].split("."):
                    while kind and p not in fields.get(kind, {}):
                        kind = fields.get(kind, {}).get("")
                    kind = fields[kind][p] if kind else None
                rest = t[a + r.end():min(b, end("{" + t[a + r.end():], 0, "{", "}") + a + r.end() - 1)]
                if kind and re.match(r"list\[|dict\[|bytes$", kind) and to not in ("", "if", "while", "match", "for", "Ok") and not re.search(r"(?<![\w.])%s\b" % re.escape(name), rest):
                    found.append((f, t[:x].count("\n") + 1, f"`{name}{r[1]}` given to `{to}` as the last use of `{name}`"))
for (f, c), entry in classes.items():
    a, b = entry[1]
    for m in re.finditer(r"^    (?:pub )?(?:let|var) (\w+): (\w+) *[;=]", files[f][a:b], re.M):
        s = r"\bself\.%s" % m[1]
        for form, what in ((s + r"\.\w+(\[[^\]]*\])? *=(?!=)", "written in place"), (s + r"\.\w+\.(push|insert|remove|pop|clear|extend)\(", "written in place"),
                           (r"(?<=[(,\[]) ?" + s + r"\.\w+(?= *[,)\]])", "a part of it given away without a name"),
                           (s + r"(?= *[,)])", "given to a method without a name")) if m[2] in structs else ():
            for r in re.finditer(form, files[f][a:b]):
                to = called(files[f], a + r.start())
                if to not in ("if", "while", "match") and (what[:5] != "given" or "." in to):
                    found.append((f, files[f][:a + r.start()].count("\n") + 1, f"the struct {m[2]} in the field `{m[1]}` {what}"))
externs, functions = {}, {}
for f, t in files.items():
    for m in re.finditer(r"^(.*?)\bfunc (\w+)\(", t, re.M):
        if not m[1][:1].isspace():
            (externs if "extern" in m[1] else functions).setdefault(m[2], []).append((f, t[:m.start()].count("\n") + 1))
for name in externs.keys() & functions.keys():
    for f, line in externs[name]:
        for other in sorted({os.path.relpath(g, ROOT) for g, _ in functions[name] if g != f}):
            found.append((f, line, f"the extern `{name}` would be called in place of the function of {other}"))
for f, line, what in sorted(set(found)):
    print(f"{os.path.relpath(f, ROOT)}:{line}: {what}")
sys.exit(1 if found else 0)
