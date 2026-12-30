#!/usr/bin/env python3
"""Writes ../js_tables.lphc and ../js_bindings.lphc from js_interfaces.txt: what every WebIDL interface needs and no one wants to write by hand.

  gen_js_bindings.py            write the files
  gen_js_bindings.py --check    fail when they are not what this would write

js_interfaces.txt, one declaration a line:

  enum NAME [?missing] [!invalid] : words         the keywords of an enumerated attribute, and what stands for no and for a bad value
  interface NAME [: PARENT] [flags]               flags: node (its objects are nodes; its children's too), exotic (indexed or named
                                                  properties: `getExotic` and its like in js_base), apart (not a node although its
                                                  parent is), global
  mixin NAME [host]                               `+ NAME` takes it in; its objects are nodes unless it says host
  tag NAMES                                       the HTML elements of the interface; svg NAMES: the SVG elements
  new(params) [= expression]                      the constructor; `new event(…)` and `new html()` are made in one place
  const NAME = number
  @ property attribute TYPE [=default]            reflects a content attribute. TYPE: str str? nstr bool int uint nonneg positive
                                                  span rowspan url, enum NAME, enum? NAME
  ro|rw TYPE name [= getter] [:= setter]          an attribute. own, ownrw: cannot be reconfigured. rep: assigning replaces it.
                                                  `put NAME` after the name: assigning goes on to that property of the value
  slot|rwslot TYPE name [= default]               a value kept in the object, and a member of an event's dictionary
  [static] TYPE name(params) [= expression]       a method
  on names                                        event handlers
  helper name(params): type                       a method in Loup that the expressions call
  iter [list|pairs]                               Symbol.iterator; with entries, keys, values and forEach

A parameter is `[opt] TYPE name [= default]`, or `TYPE... name`. Types: bool int uint big num anynum str str? nstr any obj (a dictionary) fn
and the interfaces, with `?` for null. In an expression `t` is the number of the node or of the object's data, `o` the object, `v` the value assigned,
SLOT_name a slot. Without an expression, js_*.lphc implements INTERFACE_name(t, …), INTERFACE_set_name(t, v), INTERFACE_new(…); objects that are
no nodes get `o` after `t`."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
PACKAGES = ENGINE.parent

LOUP_TYPE = {"bool": "bool", "bool?": "bool?", "int": "int", "uint": "int", "big": "int", "num": "float", "anynum": "float", "str": "string",
             "str?": "string?", "nstr": "string", "any": "int", "obj": "int", "fn": "int", "void": "void"}
# The methods on nodes that answer a text or null and change nothing: no reactions run after them, as nothing holds the string that they made.
READS = ("Node_lookupPrefix", "Node_lookupNamespaceURI", "Element_getAttributeNS")
SLOT_KIND = {"any": 0, "str": 1, "str?": 2, "bool": 3, "int": 4, "uint": 5, "num": 6, "anynum": 7}
REFLECT = {"str": 0, "str?": 1, "nstr": 2, "bool": 3, "int": 4, "uint": 5, "nonneg": 6, "positive": 7, "url": 8, "enum": 9, "enum?": 10,
           "span": 11, "rowspan": 12}


# Where the names in expressions come from.
MODULES = ["js.value", "media.player", "engine.js_tables", "engine.js_base", "engine.js_data_types", "engine.scripting", "dom.collections", "dom.document", "dom.events", "dom.ranges", "dom.selection", "dom.traverse", "dom.syntax", "dom.text", "dom.view", "engine.area", "base.path", "css.sheet", "paint.canvas",
           "url.form", "url.setters", "url.url"]

HEAD = """@mode(host.native)

# Made by tools/gen_js_bindings.py from tools/js_interfaces.txt: do not edit.
# Made from the IDL files of Ladybird (Libraries/LibWeb), Copyright (c) 2018-present, the Ladybird developers.
# BSD-2-Clause; see LICENSES/ladybird.txt.

"""


HELPERS = []


class Interface:
    def __init__(self, name, parent, flags, mixin):
        self.name, self.parent, self.flags, self.mixin = name, parent, flags, mixin
        self.lines, self.children, self.tags, self.shapes = [], [], [], []
        self.slots = []


def fail(text):
    sys.exit("gen_js_bindings.py: " + text)


def read():
    enums, all_, now = {}, {}, None
    for number, raw in enumerate((HERE / "js_interfaces.txt").read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        head = line.split()
        if raw[0] != " ":
            if head[0] == "enum":
                missing = invalid = "-"
                rest = head[2:]
                while rest[0] != ":":
                    w = rest.pop(0)
                    if w[0] == "?":
                        missing = "=" + w[1:].strip('"')
                    elif w[0] == "!":
                        invalid = "=" + w[1:]
                enums[head[1]] = (len(enums), "|".join([missing, invalid] + rest[1:]))
                continue
            if head[0] == "helper":
                HELPERS.append(line[7:])
                continue
            if head[0] not in ("interface", "mixin"):
                fail(f"line {number}: {line}")
            rest = head[2:]
            parent = None
            if rest and rest[0] == ":":
                parent, rest = rest[1], rest[2:]
            now = all_[head[1]] = Interface(head[1], parent, rest, head[0] == "mixin")
        elif head[0] == "tag":
            now.tags += head[1:]
        elif head[0] == "svg" and now:
            now.shapes += head[1:]
        else:
            now.lines.append((number, line))
    return enums, all_


def split_params(text):
    out, depth, cur, quoted = [], 0, "", False
    for c in text:
        if c == '"':
            quoted = not quoted
        if c == "," and depth == 0 and not quoted:
            out.append(cur.strip())
            cur = ""
            continue
        depth += (c in "([") - (c in ")]")
        cur += c
    if cur.strip():
        out.append(cur.strip())
    return out


class Generator:
    def __init__(self):
        self.enums, self.all = read()
        self.interfaces = [i for i in self.all.values() if not i.mixin]
        self.mixins = [i for i in self.all.values() if i.mixin]
        self.number_interfaces()
        self.count_slots()
        self.arms = {}      # interface -> [(number, code)]
        self.abstract = []
        self.next = 0
        self.members = {}

    def number_interfaces(self):
        roots = []
        for i in self.interfaces:
            if i.parent and "apart" not in i.flags:
                self.all[i.parent].children.append(i)
            else:
                roots.append(i)
        self.order = []

        def visit(i, node):
            i.node = node or "node" in i.flags
            i.number = len(self.order)
            self.order.append(i)
            for c in i.children:
                visit(c, i.node)
            i.last = len(self.order) - 1
        for r in roots:
            visit(r, False)
        for m in self.mixins:
            m.node = "host" not in m.flags

    def count_slots(self):
        for i in self.order:
            if i.parent:
                i.slots = list(self.all[i.parent].slots)
            for number, line in i.lines:
                m = re.match(r"slot (\S+) (\w+)(?: = (.*))?$", line)
                if m:
                    i.slots.append((m[2], m[1], (m[3] or "").strip()))

    def slot(self, i, name):
        for k, s in enumerate(i.slots):
            if s[0] == name:
                return k
        fail(f"{i.name} has no slot {name}")

    def is_node(self, type_):
        i = self.all.get(type_.rstrip("?"))
        return i is not None and i.node

    def loup_type(self, type_):
        if type_ in LOUP_TYPE:
            return LOUP_TYPE[type_]
        if type_.rstrip("?") in self.all:
            return "int"
        fail(f"unknown type {type_}")

    def take(self, type_, x):
        """The expression that converts the value x."""
        known = {"bool": f"m.toBool({x})", "bool?": f"self.boolOrNone({x})", "int": f"m.toInt32({x})", "uint": f"m.toUint32({x})",
                 "big": f"m.toInt({x})", "num": f"self.finite({x})", "anynum": f"m.toFloat({x})", "str": f"m.toText({x})",
                 "str?": f"self.textOrNone({x})", "nstr": f"self.textOrEmpty({x})", "any": x, "obj": f"self.dictionary({x})",
                 "fn": f"self.function_({x})"}
        if type_ in known:
            return known[type_]
        name = type_.rstrip("?")
        null = "true" if type_.endswith("?") else "false"
        return f"self.{'nodeArgument' if self.is_node(name) else 'objectArgument'}({x}, IF_{name}, {null})"

    def read(self, name, type_, x):
        """The lines that make `name` of the value x. A native build never frees a text that an Option which a function answers has."""
        if type_ != "str?":
            return [f"let {name} = {self.take(type_, x)};"]
        return [f"let {name}Text = textOrNothingIn(self, {x});", f"var {name}: string? = None;",
                f"if (!isNullish({x})) {{ {name} = Some({name}Text); }}"]

    def give(self, type_, x):
        known = {"bool": f"ofBool({x})", "int": f"ofNum({x})", "uint": f"ofNum({x})", "big": f"ofNum({x})", "num": f"ofFloat({x})",
                 "anynum": f"ofFloat({x})", "str": f"m.str({x})", "str?": f"self.textOrNull({x})", "nstr": f"m.str({x})", "any": x}
        if type_ in known:
            return known[type_]
        return f"self.wrap({x})" if self.is_node(type_) else x

    def arm(self, i, lines):
        # Who takes null for the empty text names the text, `uriText`, and needs no option: a native build loses the text of `uri ?? ""`.
        for k in range(len(lines) - 1, -1, -1):
            v = re.match(r"var (\w+): string\? = None;", lines[k])
            if v and not any(re.search(rf"\b{v[1]}\b", x) for x in lines[k + 2:]):
                del lines[k:k + 2]
        n = self.next
        self.next += 1
        self.arms.setdefault(i.name, []).append((n, lines))
        return n

    def expression(self, i, text):
        """The expression with its slots' numbers."""
        return re.sub(r"\bSLOT_(\w+)", lambda m: f"SLOT_{m[1]}" if any(m[1].startswith(j.name + "_") for j in self.order)
                      else str(self.slot(i, m[1])), text)

    def answer(self, type_):
        """What a method in Loup answers, and how that is given: a native build loses the text of a `string?` that an overridden method answers, so
        it makes the script's value itself, a string or NULL."""
        return ("int", "any") if type_ == "str?" else (self.loup_type(type_), type_)

    def need(self, text):
        line = f"    pub abstract safe func {text};"
        if line not in self.abstract:
            self.abstract.append(line)

    def own_arguments(self, i):
        return ("t: int", "t") if i.node else ("t: int, o: int", "t, o")

    def attribute(self, i, number, line):
        m = re.match(r"(\w+) (\S+) (\w+)(?: put (\w+))?(?: = (.*?))?(?: := (.*))?$", line)
        if not m:
            fail(f"line {number}: {line}")
        how, type_, name, put, getter, setter = m.groups()
        declared, passed = self.own_arguments(i)
        type_given = type_
        if getter is None:
            answered, type_given = self.answer(type_)
            self.need(f"{i.name}_{name}({declared}): {answered}")
            getter = f"self.{i.name}_{name}({passed})"
        g = self.arm(i, [f"return {self.give(type_given, self.expression(i, getter))};"])
        s = -1
        if how in ("rw", "ownrw"):
            code = self.read("v", type_, "m.st[a]")
            if setter is None:
                self.need(f"{i.name}_set_{name}({declared}, v: {self.loup_type(type_)}): void")
                setter = f"self.{i.name}_set_{name}({passed}, v)"
            code.append(self.expression(i, setter) + ";")
            if i.node:
                code.append("self.host.runReactions();")
            s = self.arm(i, code + ["return UNDEF;"])
        flag = ("q" if how.startswith("own") else "p") + put if put else "u" if how.startswith("own") else "r" if how == "rep" else "-"
        return f"a {name} {g} {s} {flag}"

    def parameters(self, params):
        """Declarations for the abstract method, the names, the code that reads them, and how many a caller must give."""
        declared, names, code, needed = [], [], [], 0
        for k, p in enumerate(split_params(params)):
            m = re.match(r"(opt )?(\S+?)(\.\.\.)? (\w+)(?: = (.*))?$", p)
            if not m:
                fail(f"parameter {p}")
            opt, type_, rest, name, default = m.groups()
            x = f"m.st[a + {k}]" if k else "m.st[a]"
            if rest:
                loup = "list[string]" if type_ == "str" else "list[int]"
                code.append(f"let {name} = {'textsIn' if type_ == 'str' else 'valuesIn'}(self, a, n, {k});")
                declared.append(f"{name}: {loup}")
                names.append(name)
                continue
            loup = self.loup_type(type_)
            taken = self.take(type_, x)
            if default is not None:
                taken = f"if ({x} == UNDEF) {{ {default} }} else {{ {taken} }}"
                code.append(f"let {name}: {loup} = {taken};")
            else:
                if opt and type_ == "str?":
                    pass
                elif opt and type_ not in ("any", "bool?") and not type_.endswith("?"):
                    fail(f"an optional {type_} needs a default: {p}")
                if not opt:
                    needed = k + 1
                code += self.read(name, type_, x)
            declared.append(f"{name}: {loup}")
            names.append(name)
        return declared, names, code, needed

    def method(self, i, number, line):
        m = re.match(r"(static )?(\S+) (\w+)\((.*)$", line)
        if not m:
            fail(f"line {number}: {line}")
        static, type_, name, rest = m.groups()
        depth, end = 1, -1
        for k, c in enumerate(rest):
            depth += (c == "(") - (c == ")")
            if depth == 0:
                end = k
                break
        params, tail = rest[:end], rest[end + 1:].strip()
        declared, names, code, needed = self.parameters(params)
        reads = False
        if tail:
            call = self.expression(i, tail.lstrip("= "))
        else:
            own_declared, own_passed = self.own_arguments(i)
            d = ([] if static else [own_declared]) + declared
            p = ([] if static else [own_passed]) + names
            answered, given = self.answer(type_)
            reads = f"{i.name}_{name}" in READS
            if given != type_ and i.node and not static and not reads:
                fail(f"{i.name}.{name} answers str?: write its result as an expression, or name it in READS when it changes nothing")
            type_ = given
            self.need(f"{i.name}_{name}({', '.join(d)}): {answered}")
            call = f"self.{i.name}_{name}({', '.join(p)})"
        if needed:
            code.insert(0, f"if (n < {needed}) {{ return self.tooFew({needed}, n); }}")
        after = ["self.host.runReactions();"] if i.node and not static and not reads else []
        if type_ == "void":
            code += [call if call.startswith("if ") else call + ";"] + after + ["return UNDEF;"]
        elif after:
            code += [f"let result = {call};"] + after + [f"return {self.give(type_, 'result')};"]
        else:
            code += [f"return {self.give(type_, call)};"]
        return f"{'s' if static else 'm'} {name} {self.arm(i, code)} {needed}"

    def constructor(self, i, number, line):
        m = re.match(r"new ?(\w*)\((.*?)\)(?: = (.*))?$", line)
        kind, params, body = m.groups()
        if kind == "event":
            return self.arm(i, ["if (n < 1) { return self.tooFew(1, n); }",
                                f"return self.constructEvent(IF_{i.name}, m.toText(m.st[a]), self.dictionary(m.st[a + 1]));"]), 1
        if kind == "html":
            return self.arm(i, ["return self.constructElement();"]), 0
        # A default may hold parentheses.
        m = re.match(r"new\((.*)\)( = (.*))?$", line)
        if body is None:
            params = m[1]
        declared, names, code, needed = self.parameters(params)
        if body is None:
            self.need(f"{i.name}_new({', '.join(declared)}): int")
            body = f"self.{i.name}_new({', '.join(names)})"
        if needed:
            code.insert(0, f"if (n < {needed}) {{ return self.tooFew({needed}, n); }}")
        return self.arm(i, code + [f"return {body};"]), needed

    def reflect(self, number, line):
        m = re.match(r"@ (\w+) (\S+) (\S+)(?: (\w+))?(?: =(\S+))?$", line)
        if not m:
            fail(f"line {number}: {line}")
        name, attribute, type_, enum, default = m.groups()
        x = default or "0"
        if enum:
            x = str(self.enums[enum][0])
        return f"@ {name} {attribute} {REFLECT[type_]} {x}"

    def describe(self, i):
        out, new, length = [], -1, 0
        for number, line in i.lines:
            word = line.split()[0]
            if word == "+":
                out.append("+ " + line[2:].strip())
            elif word == "const":
                m = re.match(r"const (\w+) = (\d+)$", line)
                out.append(f"c {m[1]} {m[2]}")
            elif word == "@":
                out.append(self.reflect(number, line))
            elif word in ("ro", "rw", "own", "ownrw", "rep"):
                out.append(self.attribute(i, number, line))
            elif word in ("slot", "rwslot"):
                m = re.match(r"(?:rw)?slot (\S+) (\w+)", line)
                if not m[2].startswith("_"):
                    out.append(f"v {m[2]} {self.slot(i, m[2])} {SLOT_KIND[m[1]] if word == 'rwslot' else -1}")
            elif word == "on":
                out.append("h " + " ".join(line.split()[1:]))
            elif word == "iter":
                out.append("i " + (line.split() + ["values"])[1])
            elif word.startswith("new"):
                new, length = self.constructor(i, number, line)
            else:
                out.append(self.method(i, number, line))
        self.members[i.name] = out
        return new, length

    def flat(self, name):
        out = []
        for m in self.members[name]:
            out += self.flat(m[2:]) if m.startswith("+ ") else [m]
        return out

    def quoted(self, s):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'

    def write(self):
        tables, bindings = [], []
        for m in self.mixins:
            self.describe(m)
        news = {i.name: self.describe(i) for i in self.order}
        groups = [(name, arms) for name, arms in self.arms.items()]
        w = tables.append
        for i in self.order:
            w(f"pub const IF_{i.name}: int = {i.number};")
        w(f"pub const INTERFACES: int = {len(self.order)};\n")
        for i in self.order:
            inherited = len(self.all[i.parent].slots) if i.parent else 0
            for k, s in enumerate(i.slots):
                if k >= inherited:
                    w(f"pub const SLOT_{i.name}_{s[0]}: int = {k};")
        w("\n## Of an interface: name, parent (-1 for none), last descendant, flags (1 nodes, 2 exotic, 4 global), its constructor's number (-1: none)")
        w("## and length; then a line for each member.")
        w("pub func interfaceText(i: int): string {\n    match (i) {")
        for i in self.order:
            flags = (1 if i.node else 0) | (2 if "exotic" in i.flags else 0) | (4 if "global" in i.flags else 0)
            parent = self.all[i.parent].number if i.parent else -1
            new, length = news[i.name]
            text = "\n".join([f"{i.name} {parent} {i.last} {flags} {new} {length}"] + self.flat(i.name))
            w(f"        {i.number} => {{ return {self.quoted(text)}; }}")
        w("        _ => { return \"\"; }\n    }\n}\n")
        w("## The slots of an interface's objects: name, kind (0 any, 1 string, 2 string or null, 3 bool, 4 int, 5 unsigned, 6 finite, 7 float), default.")
        w("pub func slotsText(i: int): string {\n    match (i) {")
        for i in self.order:
            if i.slots:
                text = "\n".join(f"{n} {SLOT_KIND[t]} {d.strip(chr(34))}" for n, t, d in i.slots)
                w(f"        {i.number} => {{ return {self.quoted(text)}; }}")
        w("        _ => { return \"\"; }\n    }\n}\n")
        w("## For the class test of a value: the last interface that descends from this one.")
        w("pub func lastOf(i: int): int {\n    match (i) {")
        for i in self.order:
            if i.last != i.number:
                w(f"        {i.number} => {{ return {i.last}; }}")
        w("        _ => { return i; }\n    }\n}\n")
        w("pub func isExotic(i: int): bool {\n    match (i) {")
        for i in self.order:
            if "exotic" in i.flags:
                w(f"        {i.number} => {{ return true; }}")
        w("        _ => { return false; }\n    }\n}\n")
        w("## An enumerated attribute: what stands for a missing and for a wrong value (`=word`, or `-`), and the words.")
        w("pub func enumText(i: int): string {\n    match (i) {")
        for number, text in self.enums.values():
            w(f"        {number} => {{ return {self.quoted(text)}; }}")
        w("        _ => { return \"\"; }\n    }\n}\n")
        w("## The interface of an HTML element by its name.")
        w("pub func interfaceOfTag(name: string): int {\n    match (name) {")
        for i in self.order:
            for t in i.tags:
                w(f"        \"{t}\" => {{ return IF_{i.name}; }}")
        w("        _ => { return -1; }\n    }\n}\n")
        w("## The same for SVG elements.")
        w("pub func interfaceOfShape(name: string): int {\n    match (name) {")
        for i in self.order:
            for t in i.shapes:
                w(f"        \"{t}\" => {{ return IF_{i.name}; }}")
        w("        _ => { return IF_SVGElement; }\n    }\n}\n")
        w = bindings.append
        w("pub abstract class JsBindings : JsBase {")
        w("    pub func constructor(host: ScriptHost, limits: JsLimits) { super(host, limits); }")
        for h in HELPERS:
            w(f"    pub abstract safe func {h};")
        for a in self.abstract:
            w(a)
        w("")
        w("    ## Calls the member with a number: `t` is the number of the node or of the object's data, `o` the object; the n arguments are in st[a] …")
        w("    pub override safe func member(op: int, t: int, o: int, a: int, n: int): int {")

        def tree(lo, hi, indent):
            pad = "    " * indent
            if hi - lo == 1:
                w(f"{pad}return self.in{groups[lo][0]}(op, t, o, a, n);")
                return
            mid = (lo + hi) // 2
            w(f"{pad}if (op < {groups[mid][1][0][0]}) {{")
            tree(lo, mid, indent + 1)
            w(f"{pad}}}")
            tree(mid, hi, indent)
        # The numbers of one interface follow each other, for its members are described at one go.
        groups.sort(key=lambda g: g[1][0][0])
        tree(0, len(groups), 2)
        w("    }")
        for name, arms in groups:
            w(f"\n    safe func in{name}(op: int, t: int, o: int, a: int, n: int): int {{")
            w("        let m = self.vm;")
            w("        match (op) {")
            for number, code in arms:
                if len(code) == 1:
                    w(f"            {number} => {{ {code[0]} }}")
                else:
                    w(f"            {number} => {{")
                    for c in code:
                        w("                " + c)
                    w("            }")
            w("            _ => { return UNDEF; }\n        }\n    }")
        w("}")
        table_text, binding_text = "\n".join(tables) + "\n", "\n".join(bindings) + "\n"
        return {"js_tables.lphc": HEAD + table_text, "js_bindings.lphc": HEAD + self.imports(binding_text) + binding_text}

    def imports(self, body):
        """The lines that import what the expressions use, from the modules of the list."""
        used = set(re.findall(r"\b[A-Za-z_]\w*", re.sub(r'"(?:[^"\\]|\\.)*"', "", body)))
        out = []
        for name in MODULES:
            if name == "engine.js_tables":
                own = {f"IF_{i.name}" for i in self.order}
            else:
                text = (PACKAGES / (name.replace(".", "/") + ".lphc")).read_text()
                own = set(re.findall(r"^pub (?:safe |abstract |final )*(?:func|class|struct|enum|interface|const) (\w+)", text, re.M))
            names = sorted((used & own) - {n for _, ns in out for n in ns})
            if names:
                out.append((name, names))
        lines = []
        for name, names in out:
            text = f"from fezzik.{name} import ({', '.join(names)});"
            while len(text) > 150:
                cut = text.rindex(", ", 0, 150)
                lines.append(text[:cut + 1])
                text = "    " + text[cut + 2:]
            lines.append(text)
        return "\n".join(lines) + "\n\n"


def main():
    for name, text in Generator().write().items():
        path = ENGINE / name
        if "--check" in sys.argv:
            if not path.exists() or path.read_text() != text:
                fail(f"{name} is not up to date")
        else:
            path.write_text(text)
            print(f"{path}: {text.count(chr(10))} lines")


main()
