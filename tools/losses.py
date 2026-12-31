#!/usr/bin/env python3
"""Finds the forms that a native build of Loup never frees, or crashes on; docs/port-guide.md says what to write instead.

1. `remove` or `pop` on a list or dict of structs or tuples with a text, list or object in them, and `remove` on a dict
   whose values are of an interface or a function type.
2. A closure made inside of a closure and given straight to a method.
3. A comprehension.
4. `return if (c) { None } else { Some(t) }`, either way round and with more arms, or an arm that hands on an option, where `t` is a text, list, dict, tuple, bytes or struct: a new one,
   an element, a field, a parameter or a local. Not a text that stands there itself, and not a number or an object.
5. A closure given straight to a method of an object that stands in an inherited field.
6. `f(p.items)`, a list, dict or bytes, as the last use of a `p` that came out of a `Result` or an enum.
7. In a class with a struct in a field `s` that holds a text, list or object: `self.s.x = …`, `self.s.x.push(…)`, `f(self.s.x)`
   and `o.m(self.s)` (loup#3360).
8. An extern with the name of a function of another file (then loup#2124 strikes), or of an extern of another file with another C symbol or other
   parameters. The bootstrap compiler calls the wrong one in every program that has both files (loup#4684). Loup's own files count too, those that Fezzik uses.
9. `let (a, b) = f();` where a part is a text, list, dict or bytes, and `return (g(), n);` where the function `g` makes a text (loup#2513);
   `return (if (c) { "a" } else { "b" }, n);`, also with `match`: then all that the function answers is lost, whichever `return` it comes from.
10. A function that answers an option of a text: `Some(if …)`, or `Some(t)` beside `return g(…);`, which hands on another's option, or beside
   `Some("…")`; and the slice of a list in `f(l.slice(…)).m()`.
11. `f(p.text)` with a text in a `p` that a `match` took out of an enum or a `Result`, when `f`, or what it calls, writes any field named `text`,
   or calls a function value (loup#4651, new in Loup's versions from 27 December on): then the whole enum stays. Also `f(text)` with a text that is
   itself what the `match` took out, when `f` or what gets it from `f` is a method of an interface or a function value; and `f(p)` when `f` does `g(p.text)`.
   A message that is itself a parameter (not a field of one) is freed, and not looked at for these two.
12. A function that answers a list of structs with a text, bytes or list in them, and does it with a field, or with a name for one:
   `let out = self.items; self.items = []; return out;`. Push them into a list of the function's own.
13. A text in a `var` that a closure writes with `nonlocal`. Push it into a list.
14. `return match …` whose arms are None and `Some(t)`, or an option of a function's, for the `t` of 4. Each arm returns for itself.
15. `var v: string? = None; … v = …;` and then `match (v)` or `v ?? …`. A text and a bool, or a function that answers the option.
16. A call `g(…)` that answers an option, or `Some([…])`, within an `if` with None that is the argument of a call or, for a text or struct, what `match` looks at or
   what `let v = ` without a type gets. A `let v: string? = ` takes a text; `let v = ` a struct or object.
17. `g(…) == Some(…)`, and `if (v != None) { return v; }`, for a text. A `match`, and `v.is_some()`.
18. A function that answers a tuple with a struct in it, or with a list, dict or option of structs, or with a list of tuples of numbers. A class or
   struct with these as fields.
19. A local `dict[K, S]` with a struct S, or a call that answers one, that is put into a field or anything else, given away, named again or used in a
   closure. Fill the dict where it stays, or return it from a function.
20. In a field that is a list or dict of structs: `self.l[i] = S(…)` and `clear()`; and `self.d[k] = l` where the dict holds lists of structs. A list of
   its own that then takes the field's place (`self.l = out;`), or a final class instead of the struct.
21. `match (f(…)) { Some(l) => … }` where `f` answers an option of a list, or `Ok(l)` of a `Result`: `for (x in l)`, `l[i]`, `l.slice(…)`, `l.join(…)` with that `l`.
   A name first: `let all = l;`. With structs or tuples in the list nothing helps: the function that answers it is named.
22. A function that answers a list or dict of structs, and not the same local on every way out: `return [];` or `return g(…);` beside `return out;`.

Of tests and tools only form 11 is looked for, in a second pass with the names of all files: one such place, in a test that never runs too, keeps all
messages of that type in the whole program.

usage: tools/losses.py [ROOT]; ends with 1 if there is any. LOUP_DIR is the Loup checkout. It reads the text alone: a dict that is a field is
looked for by its name in its own file and in those that import from it and declare no other of that name.
"""
import glob
import os
import re
import subprocess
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


# With TESTS this is the second pass, which the last lines start: over all files, for form 11 in tests and tools.
TESTS = "--tests" in sys.argv
files = {}
for part in ("packages/fezzik", "app/src") + (("app/tests",) if TESTS else ()):
    for f in sorted(glob.glob(f"{ROOT}/{part}/**/*.l*", recursive=True)):
        if f.endswith((".lphc", ".loup") + ((".lpscr",) if TESTS else ())) and (TESTS or "/tests/" not in f and "/tools/" not in f):
            files[f] = masked(open(f, encoding="utf-8").read())
if not files:
    sys.exit("no files in " + ROOT)
PLAIN = {"int", "float", "bool", "byte", "int32", "uint32", "int64", "uint64", "uint8", "float32"}
names, structs, all_structs = set(), set(), set()
for t in files.values():
    names |= {m[1] for m in re.finditer(r"^(?:pub )?interface (\w+)", t, re.M)}
    for m in re.finditer(r"^(?:pub )?struct (\w+)", t, re.M):
        all_structs.add(m[1])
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
# Of form 11.
handed = []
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
    for m in re.finditer(r"\bnonlocal ([\w, ]+);", t):
        for name in m[1].split(", "):
            said = re.findall(r'\bvar %s(: ?string\b| = "| = |:)' % name, t[:m.start()])
            if said and re.match(r': ?string| = "', said[-1]):
                found.append((f, t[:m.start()].count("\n") + 1, f"the text `{name}` is a `nonlocal`"))
    bodies = []
    for m in re.finditer(r"\bfunc ?\w*(?:\[[^\]]*\])?\(", t):
        x = end(t, m.end() - 1, "(", ")")
        g = re.match(r": (?:Option\[([^{};]*)\]|([^{};]*)\?|[^{};]*?) ?\{", t[x:])
        if g:
            bodies.append((x + g.end() - 1, end(t, x + g.end() - 1, "{", "}"), g[1] or g[2] or ""))
    for m in re.finditer(r"\breturn if ?\(", t):
        kind = max([b for b in bodies if b[0] < m.start() < b[1]], default=(0, 0, ""))[2]
        heavy = re.match(r"string$|bytes$|list\[|dict\[|\(", kind) or kind in all_structs
        x, more = end(t, m.start(), "(", ")"), True
        while heavy and more:
            after = end(t, x, "{", "}")
            some = t[x:after].strip(" {}\n")
            if some != "None" and re.sub(r"\s", "", some) not in ("Some()", 'Some("")'):
                found.append((f, t[:x].count("\n") + 1, f"`{' '.join(some.split())}` in an `if` that is a value"))
            more = re.match(r"\s*else(?: if ?(?=\())?", t[after:])
            if more:
                x = after + more.end()
                x = end(t, x, "(", ")") if t[x:x + 1] == "(" else x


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


options = {}
for t in files.values():
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        g = re.match(r"\s*: ?(?:(\w+)\?|Option\[(\w+)\])\s*[{;]", t[end(t, m.start(), "(", ")"):])
        if g:
            options.setdefault(m[1], []).append(g[1] or g[2])


def answers_heavy(call):
    """What option the function called last in `call` answers: "text", "struct", "object" or ""."""
    g = re.search(r"(\w+)$", called(call + "_", len(call.rstrip()) - 1)) if call.endswith(")") else None
    kinds = set(options.get(g[1], [])) if g and g[1] != "get" else set()
    return "text" if kinds & {"string", "bytes"} else "struct" if kinds & all_structs else "object" if kinds - PLAIN - {None} else ""


def block_end(t, x):
    d = 0
    while x < len(t) and d >= 0:
        d += (t[x] == "{") - (t[x] == "}")
        x += 1
    return x


for f, t in files.items():
    def at(x, what):
        found.append((f, t[:x].count("\n") + 1, what))
    heads = [(m.start(), end(t, m.end() - 1, "(", ")")) for m in re.finditer(r"\bfunc \w+(?:\[[^\]]*\])?\(", t)]
    kind_at = lambda x: next((re.sub(r"\?$|^Option\[|\]$", "", k[1].strip()) for a, b in reversed(heads) if a < x
                              for k in [re.match(r": ([^{};\n]*(?:\?|\]))\s*\{", t[b:])] if k), "")
    for m in re.finditer(r"\breturn match\b[^{]*\{", t):
        kind = kind_at(m.start())
        block = t[m.end():end(t, m.end() - 1, "{", "}") - 1]
        arms = [a.split("=>", 1)[1].strip() for a in parts(block) if "=>" in a]
        if "None" in arms and (re.match(r"string$|bytes$|list\[|dict\[|\(", kind) or kind in all_structs):
            if any(a != "None" and not a.startswith("if ") and not re.fullmatch(r"Some\(\s*\)", a) for a in arms):
                at(m.start(), "`return match` with an option that is made in an arm")
    for m in re.finditer(r"\bvar (\w+): (?:string\?|Option\[string\]) = None;", t):
        rest = t[m.end():block_end(t, m.end())]
        if re.search(r"\bmatch \(?%s\b|(?<![\w.])%s \?\?" % (m[1], m[1]), rest):
            at(m.start(), f"the `var` `{m[1]}`, an option of a text, is taken apart")
    for m in re.finditer(r"(\bmatch \(|\blet \w+ = |\w\((?:[^;{}]*, )?)if ?(?=\()", t):
        one = end(t, m.end(), "(", ")")
        if not re.match(r"\s*\{", t[one:]):
            continue
        two = end(t, one, "{", "}")
        three = re.match(r"\s*else\s*(?=\{)", t[two:])
        if three:
            arms = [t[one:two].strip(" {}\n"), t[two + three.end():end(t, two + three.end(), "{", "}")].strip(" {}\n")]
            other = next((a for a in arms if a != "None"), "") if "None" in arms else ""
            what = "text" if other.startswith("Some([") else answers_heavy(other)
            if what == "text" or what == "struct" and not m[1].startswith("let") or what == "object" and not m[1].startswith(("let", "match")):
                at(m.start(), "an `if` with None that hands on the option of a call")
    for m in re.finditer(r"\) [!=]= Some\(", t):
        if answers_heavy(t[t.rfind("\n", 0, m.start()) + 1:m.start() + 1]) == "text":
            at(m.start(), "the option that a call answers is compared with a `Some(…)`")
    for m in re.finditer(r"\bif \((\w+) != None\) \{\s*return \1;", t):
        if kind_at(m.start()) == "string":
            at(m.start(), f"`{m[1]} != None` and then `return {m[1]};`")


def optional(t, x, value):
    value = value.strip()
    if re.fullmatch(r"\w+", value):
        said = re.findall(r"\blet %s = ([^;]*);" % value, t[:x])
        return optional(t, 0, said[-1]) if said else []
    g = re.search(r"(\w+)$", value)
    if g:
        return [re.sub(r"\?$|^Option\[|\]$", "", own[g[1]]) for own in fields.values() if re.search(r"\?$|^Option", own.get(g[1]) or "")]
    g = re.search(r"(\w+)\.get\([^()]*\)$", value)
    if g:
        return [re.search(r", ?(.*)\]$", own[g[1]])[1] for own in fields.values() if (own.get(g[1]) or "").startswith("dict[") and re.search(r", ?(.*)\]$", own[g[1]])]
    depth = 0
    for j in range(len(value) - 1, -1, -1):
        depth += (value[j] == ")") - (value[j] == "(")
        if depth == 0:
            return options.get(re.search(r"\w*$", value[:j])[0], []) if value[-1] == ")" else []
    return []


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


# What each function writes, by the names of the fields, and what it calls; "*" when it calls a function value.
writes, calls = {}, {}
FUNCTION = r"\b(\w+): ?fn\(|\b(?:let|var) (\w+)(?: ?:[^=;\n]*)? = func ?\("
held = {n for own in fields.values() for n, kind in own.items() if (kind or "").startswith("fn(")}
for t in files.values():
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        rest = end(t, m.start(), "(", ")")
        g = re.compile(r"[^{};]*\{").match(t, rest)
        if g and m[1] != "constructor":
            text = t[g.end() - 1:end(t, g.end() - 1, "{", "}")]
            values = {a or b for a, b in re.findall(FUNCTION, t[m.start():rest] + text)}
            mine = set(re.findall(r"\b(\w+)\(", text))
            writes.setdefault(m[1], set()).update(re.findall(r"[\w\])]\.(\w+)(?:\[[^\]\n]*\])? *[+-]?=(?![=>])", text), ["*"] if mine & values else [])
            calls.setdefault(m[1], set()).update(mine)


def may_write(name, field):
    """Whether the function, or one that it calls, writes a field of that name or calls a function value."""
    todo, seen = [name], {name}
    while todo:
        n = todo.pop()
        if n not in calls:
            if n in held:
                return True
            continue
        if {field, "*"} & writes[n]:
            return True
        todo += calls[n] - seen
        seen |= calls[n]
    return False


# The functions with their parameters, and the methods that an interface declares.
functions, open_ = {}, set()
for f, t in files.items():
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        rest = end(t, m.start(), "(", ")")
        g = re.compile(r"[^{};]*\{").match(t, rest)
        if g:
            functions.setdefault(m[1], []).append(([re.split(r" ?: ?", v)[:2] for v in parts(t[m.end():rest - 1])], t, g.end(), end(t, g.end() - 1, "{", "}")))
    for m in re.finditer(r"^(?:pub )?interface \w+", t, re.M):
        open_ |= set(re.findall(r"\bfunc (\w+)\(", t[m.end():end(t, m.end(), "{", "}")]))


def outside(t, x, to):
    """Whether the method `to`, called at x, may be one of an interface: the type of its object is one, or is not found."""
    of = to.split(".")
    if len(of) < 2 or of[-1] not in open_:
        return False
    said = re.findall(r"\b%s(?:: ?(\w+)|(?: ?=|: ?\w+ ?=) (?:\w+\.)?([A-Z]\w*)\()" % re.escape(of[-2]), t[:x] if of[0] != "self" else t)
    kind = next((a or b for a, b in reversed(said)), "")
    return of[-2] != "self" and (not kind or kind in names)


def harmless(t, x, to):
    """Whether the text at x keeps no message: `to` is a list's own `push`, or what checks in a test, or the text is the end of a new one."""
    of = to.split(".")
    return to == "expect" or t[:x].rstrip().endswith("+") or len(of) > 1 and of[-1] == "push" and bool(re.search(r"\b%s: ?list\[" % re.escape(of[-2]), t))


def runs_on(name, kind, t, a, b, seen=frozenset()):
    """The first call between a and b that gets the text `name`, or a text of the struct `name`, and hands it to what form 11 names."""
    for r in re.finditer(r"(?<![\w.])%s(?:\.((?:\w+\.)*\w+))?(?=\s*[,)])" % re.escape(name), t[a:b]):
        x, of = a + r.start(), kind
        for p in (r[1] or "").split(".") if r[1] else ():
            of = fields.get(of, {}).get(p) if of in structs else None
        to = called(t, x)
        by = to.split(".")[-1]
        if not by or by[:1].isupper() or harmless(t, x, to) or of != "string" and of not in structs:
            continue
        value = by in held or by not in functions and re.search(r"\b%s(: ?fn\(| = func ?\()" % by, t)
        if of == "string" and (seen and may_write(by, r[1].split(".")[-1]) or value if r[1] else value or outside(t, x, to)):
            return x, to, r[0]
        at = len(parts(t[t.rfind(to + "(", 0, x) + len(to) + 1:x] + "_")) - 1
        for own, u, c, d in functions.get(by, []):
            if (by, at) not in seen and at < len(own) and own[at][-1] == of and runs_on(own[at][0], of, u, c, d, seen | {(by, at)}):
                return x, to, r[0]
    return None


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
                    given.append((g[3], answered(t, m.start(), value, int(g[2] == "Err")), a, b, value))
                if g[2] == "Some":
                    given.append((g[3], sorted({k for k in optional(t, m.start(), value) if k in structs}), a, b, value))
                for of, all_ in payloads.get(g[2], []):
                    if g[1] in (None, of):
                        given += [(v.strip(), [p], a, b, value) for v, p in zip(g[3].split(","), all_)]
    matched = len(given)
    for m in re.finditer(r"\blet (\w+) = ([^;]*\.unwrap\(\));", t):
        given.append((m[1], answered(t, m.start(), m[2], 0), m.end(), end("{" + t[m.end():], 0, "{", "}") + m.end() - 1, ""))
    for m in re.finditer(r"([\w.]+\([^;{}()]*\)\.unwrap\(\))\.\w+(?=\s*[,)])", t):
        given.append((m[1], answered(t, m.start(), m[1], 0), m.start(), m.end() + 1, ""))
    for name, kinds, a, b, value in given[:matched]:
        head = t.rfind("func ", 0, a)
        while head > 0 and end(t, t.find("{", end(t, head, "(", ")")), "{", "}") < a:
            head = t.rfind("func ", 0, head)
        if re.search(r"[(,] ?%s: " % re.escape(value), t[head:end(t, head, "(", ")")]):
            continue
        for kind in kinds:
            # A second name for a struct is no cure.
            for own in [name] + (re.findall(r"\blet (\w+) = %s;" % re.escape(name), t[a:b]) if kind in structs else []):
                x = runs_on(own, kind, t, a, b)
                if x:
                    handed.append((f, t[:x[0]].count("\n") + 1, f"`{x[2]}` given to `{x[1]}`, " + ("where a text of it has no name of its own" if kind in structs else "a text without a name of its own")))
    for n, (name, kinds, a, b, _) in enumerate(given):
        for r in re.finditer(r"(?<![\w.])%s((?:\.\w+)+)(?=\s*[,)])" % re.escape(name), t[a:b]):
            x, to = a + r.start(), called(t, a + r.start())
            for kind in kinds:
                for p in r[1][1:].split("."):
                    while kind and p not in fields.get(kind, {}):
                        kind = fields.get(kind, {}).get("")
                    kind = fields[kind][p] if kind else None
                last, by = r[1].split(".")[-1], to.split(".")[-1]
                if kind in ("string", "string?") and by and not by[:1].isupper() and not harmless(t, x, to) and (n < matched or "." in name):
                    if may_write(by, last) or by not in calls and re.search(r"\b%s(: ?fn\(| = func ?\()" % by, t):
                        handed.append((f, t[:x].count("\n") + 1, f"the text `{name}{r[1]}` given to `{to}` without a name of its own"))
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


def loup_files():
    """The files of the Loup packages and of Loup's library that Fezzik's files import, and those that these import."""
    top = next((d for d in (os.environ.get("LOUP_DIR"), f"{ROOT}/deps/loup", f"{ROOT}/../loup", "/home/user/loup") if d and os.path.isdir(f"{d}/source/stdloup")), None)
    if not top:
        print("no Loup checkout (LOUP_DIR): names in its packages are not looked at", file=sys.stderr)
        return {}
    out, todo = {}, [(f, t) for f, t in files.items()]
    while todo:
        f, t = todo.pop()
        for dots, name in re.findall(r"^(?:pub )?from (\.*)([\w.]+) import", t, re.M):
            if dots:
                if f in files:
                    continue
                at = [os.path.join(os.path.dirname(f), *[".."] * (len(dots) - 1), *name.split("."))]
            else:
                at = [f"{top}/source/packages/" + name.replace(".", "/"), f"{top}/source/stdloup/" + name.replace(".", "_")]
            for g in (os.path.normpath(p + e) for p in at for e in (".lphc", ".loup", ".lpfree")):
                if g not in out and os.path.isfile(g):
                    out[g] = masked(open(g, encoding="utf-8").read())
                    todo.append((g, out[g]))
    return out


def system(f):
    return next((s for s, word in (("linux", "linux"), ("linux", "wayland"), ("linux", "x11"), ("macos", "macos"), ("macos", "cocoa"), ("windows", "win"))
                 if word in f[len(ROOT):] or word in "/".join(f.split("/")[-2:])), "")


externs, functions = {}, {}
theirs = loup_files()
for f, t in list(files.items()) + list(theirs.items()):
    plain = open(f, encoding="utf-8").read()
    for m in re.finditer(r"^(.*?)\bfunc (\w+)\(", t, re.M):
        if m[1][:1].isspace():
            continue
        line = t[:m.start()].count("\n") + 1
        if "extern" not in m[1]:
            functions.setdefault(m[2], []).append((f, line))
            continue
        close = end(t, m.start(2), "(", ")")
        kinds = re.sub(r"\w+: ?", "", t[m.end():close - 1]) + re.match(r"[^;]*", t[close:])[0]
        symbol = re.search(r'@symbol\("(\w+)"\)[^;]*$', plain[:m.start(2)])
        externs.setdefault(m[2], []).append((f, line, symbol[1] if symbol else m[2], kinds))
for name, all_ in externs.items():
    for f, line, symbol, kinds in all_:
        for other in sorted({g for g, _ in functions.get(name, []) if g != f and (f in files or g in files)}):
            found.append((f, line, f"the extern `{name}` would be called in place of the function of {os.path.relpath(other, ROOT)}"))
        for g, _, symbol2, kinds2 in all_:
            one, two = system(f), system(g)
            if g != f and f in files and (symbol, kinds) != (symbol2, kinds2) and not (one and two and one != two):
                found.append((f, line, f"the extern `{name}` is another one in {os.path.relpath(g, ROOT)}"))
tuples, texts = {}, set()
for t in files.values():
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        rest = t[end(t, m.start(), "(", ")"):]
        g = re.match(r"\s*: ?(?:Option\[|Result\[)?(?=\()", rest)
        if g:
            tuples.setdefault(m[1], []).append(rest[g.end():end(rest, g.end(), "(", ")")])
        elif re.match(r"\s*: ?string\s*\{", rest):
            texts.add(m[1])
for f, t in files.items():
    for m in re.finditer(r"\b(?:let|var) \((\w+(?:, \w+)+)\) = ([^;]*);", t):
        for name in re.findall(r"(\w+)\(", m[2]):
            if any(len(parts(k[1:-1])) == len(parts(m[1])) and re.search(r"\bstring\b|\bbytes\b|list\[|dict\[|set\[", k) for k in tuples.get(name, [])):
                found.append((f, t[:m.start()].count("\n") + 1, f"the answer of `{name}` taken apart at once"))
    for m in re.finditer(r"\breturn \(", t):
        close = end(t, m.start(), "(", ")")
        for p in parts(t[m.end():close - 1]) if t[close:close + 1] == ";" else ():
            g = re.match(r"(?:\w+\.)*(\w+)\(", p)
            if "," in t[m.end():close] and g and g[1] in texts and end(p, 0, "(", ")") == len(p):
                found.append((f, t[:m.start()].count("\n") + 1, f"a text of `{g[1]}` made in a tuple that is returned"))
        whole = parts(t[m.end():close - 1])
        heads = [h for h in re.finditer(r"\bfunc \w+\(", t[:m.start()])]
        kind = re.match(r"\s*: ?(\(.*?\)) ?\{", t[end(t, heads[-1].start(), "(", ")"):]) if heads and len(whole) > 1 else None
        for p, k in zip(whole, parts(kind[1][1:-1])) if kind else ():
            if re.match(r"\s*(if \(|match\b)", p) and re.search(r"\bstring\b|\bbytes\b|list\[|dict\[|set\[", k):
                found.append((f, t[:m.start()].count("\n") + 1, "an `if` or `match` in a tuple that is returned: every answer of the function loses its texts and lists"))
for f, t in files.items():
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        rest = end(t, m.start(), "(", ")")
        g = re.match(r"\s*: ?(?:string\?|Option\[string\]) ?(?=\{)", t[rest:])
        if not g:
            continue
        inside = t[rest + g.end():end(t, rest + g.end(), "{", "}")]
        for c in reversed(list(re.finditer(r"\bfunc ?\(", inside))):
            inside = inside[:c.start()] + inside[end(inside, inside.index("{", end(inside, c.start(), "(", ")")), "{", "}"):]
        said = [x.strip() for x in re.findall(r"\breturn ([^;]*);", inside)]
        own = [x for x in said if re.match(r"Some\((?!\s*\"\s*\"\))", x)]
        if any(x.startswith("Some(if ") for x in own):
            found.append((f, t[:m.start()].count("\n") + 1, f"`{m[1]}` answers `Some(if …)`"))
        if own and any(re.match(r"(?!Some\(|None$|if |match )[\w.]+(\(|$)|Some\(\s*\"", x) for x in said if x not in own):
            found.append((f, t[:m.start()].count("\n") + 1, f"`{m[1]}` answers a text of its own, and elsewhere another's option or a constant"))
    for m in re.finditer(r"\b\w+\((\w+)\.slice\(", t):
        close = end(t, m.start(), "(", ")")
        if end(t, m.end() - 1, "(", ")") == close - 1 and re.match(r"\.\w+\(", t[close:]) and re.search(r"\b%s(: list\[| = (utf8Bytes|bytesOf)\()" % re.escape(m[1]), t):
            found.append((f, t[:m.start()].count("\n") + 1, f"the slice of `{m[1]}` in a chain of calls"))
for f, t in files.items():
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        rest = end(t, m.start(), "(", ")")
        g = re.match(r"\s*: ?list\[(\w+)\] ?(?=\{)", t[rest:])
        if not g or g[1] not in structs or not any(re.match(r"string|bytes|list\[|dict\[|Option\[(string|bytes|list)", k or "") for k in fields.get(g[1], {}).values()):
            continue
        a = rest + g.end()
        b = end(t, a, "{", "}")
        for r in re.finditer(r"\breturn (\w+(?:\.\w+)*);", t[a:b]):
            if "." in r[1] or re.search(r"\b(?:let|var) %s(?:: [^=;]*)? = \w+(?:\.\w+)+;" % r[1], t[a:b]):
                found.append((f, t[:a + r.start()].count("\n") + 1, f"`{m[1]}` answers a list of structs that stands in a field"))


def boxed(kind):
    """The part of a tuple that stays: a struct, or what holds structs or tuples of numbers."""
    kind = re.sub(r"^Option\[(.*)\]$", r"\1", kind.strip().rstrip("?"))
    g = re.match(r"(?:list\[|dict\[\w+, )(.*)\]$", kind)
    inner = set(re.findall(r"\w+", g[1] if g else kind))
    return bool(inner & all_structs) or bool(g) and kind.startswith("list[(") and inner <= PLAIN


DICT = r"dict\[\w+, (\w+)\]"
dicts = {m[1] for t in files.values() for m in re.finditer(r"\bfunc (\w+)\([^{};]*\): %s \{" % DICT, t) if m[2] in all_structs}
for f, t in files.items():
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        rest = end(t, m.start(), "(", ")")
        g = re.match(r"\s*: ?(?:Option\[|Result\[)?(?=\()", t[rest:])
        if g and any(boxed(p) for p in parts(t[rest + g.end():end(t, rest + g.end(), "(", ")")][1:-1])):
            found.append((f, t[:m.start()].count("\n") + 1, f"`{m[1]}` answers a tuple with structs, or with a list of tuples of numbers"))
    for m in re.finditer(r"\b(?:let|var) (\w+)(?:: %s)? = ([^;]*);" % DICT, t):
        by = re.search(r"(\w+)$", called(m[3] + "_", len(m[3]) - 1)) if m[3].endswith(")") else None
        if not (m[2] in all_structs or by and by[1] in dicts):
            continue
        # A field is no local: four spaces in, and what began in the first column is no function.
        if re.search(r"\n    (?:pub )?$", t[:m.start()]) and not re.search(r"\bfunc\b", (re.findall(r"^\w.*", t[:m.start()], re.M) or [""])[-1]):
            continue
        rest = t[m.end():block_end(t, m.end())]
        for r in re.finditer(r"(?<![\w.])%s\b(?!\s*[\w\[.(:]| =)" % m[1], rest):
            if not re.search(r"\breturn $|\bin $", rest[:r.start()]):
                found.append((f, t[:m.end() + r.start()].count("\n") + 1, f"`{m[1]}`, a dict of structs, does not stay where it was filled"))
        for r in re.finditer(r"\bfunc ?\(", rest):
            body = rest.index("{", end(rest, r.start(), "(", ")"))
            if re.search(r"(?<![\w.])%s\b" % m[1], rest[body:end(rest, body, "{", "}")]):
                found.append((f, t[:m.end() + r.start()].count("\n") + 1, f"`{m[1]}`, a dict of structs, used in a closure"))
    for m in re.finditer(r"(?<!func )\b(%s)\(" % "|".join(sorted(dicts) or ["_none"]), t):
        close = end(t, m.start(), "(", ")")
        if re.match(r"\s*[,)]", t[close:]) and called(t, m.start()) not in ("", "if", "while", "match", "for"):
            found.append((f, t[:m.start()].count("\n") + 1, f"the dict of structs that `{m[1]}` answers, given away at once"))


def names_of_others(name, where, f):
    """`name` alone when the file `f` can mean another function of that name: it neither declares nor imports one of those in `where`."""
    t = files[f]
    if f in where or re.search(r"\bimport \([^)]*\b%s\b" % name, t):
        return set()
    kinds = {k for g in where for k in re.findall(r"\b(?:class|struct|interface) (\w+)", files[g])}
    return set() if re.search(r"\b(%s)\b" % "|".join(sorted(kinds) or ["_none"]), t) else {name}


FIELD = re.compile(r"^    (?:pub )?(?:var|let) (\w+): ((?:list\[|dict\[\w+, )[^=;]*\])(?: = [^;]*)?;", re.M)
INNER = r"list\[(?:\w+|\([^()]*\))\]"
lists = {}
for f, t in files.items():
    for m in FIELD.finditer(t):
        g = re.match(r"(list|dict)\[(?:\w+, )?(.*)\]$", m[2])
        flat, nested = g[2] in all_structs, bool(re.match(INNER + "$", g[2])) and bool(set(re.findall(r"\w+", g[2])) & all_structs)
        if flat or nested:
            for r in re.finditer(r"\bself\.%s(\.clear\(\)|\[)" % m[1], t):
                if r[1] == "[" and (flat and g[1] == "dict" or not re.match(r" = ", t[end(t, r.end() - 1, "[", "]"):])):
                    continue
                found.append((f, t[:r.start()].count("\n") + 1, f"structs in the field `{m[1]}` replaced or cleared in place"))
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        rest = end(t, m.start(), "(", ")")
        g = re.match(r"\s*: ?(?:Option\[|Result\[)?((?:list)\[.*?\])(\?|\]|, )", t[rest:].split("{")[0].split("\n")[0] + "\n")
        if not g or g[2] != "?" and not re.match(r"\s*: ?(Option|Result)\[", t[rest:]):
            continue
        inner = g[1][5:-1]
        if inner in all_structs or inner.startswith("("):
            found.append((f, t[:m.start()].count("\n") + 1, f"`{m[1]}` answers an option or a Result of a list of structs or tuples"))
        else:
            lists.setdefault(m[1], set()).add(f)
for f, t in files.items():
    for m in re.finditer(r"\bmatch \(?((?:\w+\.)*)(\w+)\(", t):
        x = end(t, m.start(2), "(", ")")
        g = re.match(r"\)? \{", t[x:])
        if m[2] not in lists or not g or m[2] in names_of_others(m[2], lists[m[2]], f):
            continue
        body = t[x + g.end() - 1:end(t, x + g.end() - 1, "{", "}")]
        for a in re.finditer(r"\b(?:Some|Ok)\((\w+)\) => \{", body):
            arm = body[a.end():end(body, a.end() - 1, "{", "}")]
            r = re.search(r" in %s\)|(?<![\w.])%s(\[|\.(slice|join|enumerate)\()" % (a[1], a[1]), arm)
            if r and not re.search(r"\b(let|var) %s\b" % a[1], arm[:r.start()]):
                found.append((f, t[:x + g.end() - 1 + a.end() + r.start()].count("\n") + 1, f"the list `{a[1]}` out of the answer of `{m[2]}` used without a name of its own"))
for f, t in files.items():
    for m in re.finditer(r"\bfunc (\w+)\(", t):
        rest = end(t, m.start(), "(", ")")
        g = re.match(r"\s*: ?(?:list|dict)\[(?:\w+, )?(\w+)\] ?(?=\{)", t[rest:])
        if not g or g[1] not in all_structs:
            continue
        inside = t[rest + g.end():end(t, rest + g.end(), "{", "}")]
        for c in reversed(list(re.finditer(r"\bfunc ?\(", inside))):
            inside = inside[:c.start()] + inside[end(inside, inside.index("{", end(inside, c.start(), "(", ")")), "{", "}"):]
        if len({x.strip() for x in re.findall(r"\breturn ([^;]*);", inside)}) > 1:
            found.append((f, t[:m.start()].count("\n") + 1, f"`{m[1]}` answers a list or dict of structs, on some ways out another than on others"))
if TESTS:
    found = [x if "/tests/" in x[0] or "/tools/" in x[0] else x[:2] + (x[2] + " (in a program with the tests)",) for x in handed]
else:
    found += handed
for f, line, what in sorted(set(found)):
    print(f"{os.path.relpath(f, ROOT)}:{line}: {what}", flush=True)
second = 0 if TESTS else subprocess.run([sys.executable, __file__, ROOT, "--tests"]).returncode
sys.exit(1 if found or second else 0)
