#!/usr/bin/env python3
"""Writes messages.lphc and tests/samples.lphc from messages.txt, and the same of loup_messages.txt.

  tools/gen_messages.py           write them
  tools/gen_messages.py --check   end with 1 when they are not what the files give
"""

import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MOST_BODY = 16 * 1024 * 1024
HANDLES = ("shared", "picture", "channel")
source_name = ""


def fail(line, text):
    sys.exit(f"{source_name}:{line}: {text}")


def upper(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper()


def size(word, line):
    m = re.fullmatch(r"(\d+)([KM]?)", word)
    if not m:
        fail(line, f"{word} is no size")
    return int(m[1]) * {"": 1, "K": 1024, "M": 1024 * 1024}[m[2]]


class Type:
    """`least` and `most` bytes on the wire, `handles` at most; `loup` is its name in Loup, `sample` a value for the tests;
    `objects`: it is a class in Loup or holds one."""

    def __init__(self, kind, loup, least, most, sample, handles=0, objects=False, **more):
        self.kind, self.loup, self.least, self.most, self.sample, self.handles, self.objects = kind, loup, least, most, sample, handles, objects
        self.__dict__.update(more)


class Schema:
    def __init__(self, text):
        self.types, self.enums, self.structs, self.directions, self.connections, self.asks = {}, [], [], {}, [], {}
        self.names = set()
        self.read(text)

    def claim(self, name, line):
        if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", name) or name in self.names:
            fail(line, f"{name} is taken or no name")
        self.names.add(name)

    def int_type(self, low, high, line):
        if not -(2**53) < low <= high < 2**53:
            fail(line, "a range is empty or too large")
        span = high - low
        width = 1 if span < 2**8 else 2 if span < 2**16 else 4 if span < 2**32 else 8
        return Type("int", "int", width, width, str(high), low=low, high=high, width=width)

    def type(self, words, line):
        head, rest = words[0], words[1:]
        if head == "list":
            if len(rest) < 3 or rest[1] != "of":
                fail(line, "list MOST of TYPE")
            n, of = size(rest[0], line), self.type(rest[2:], line)
            if of.handles:
                fail(line, "a list cannot hold handles")
            return Type("list", f"list[{of.loup}]", 4, 4 + n * of.most, f"[{of.sample}]", 0, of.objects, of=of, count=n)
        if head == "maybe":
            of = self.type(rest, line)
            if of.kind == "maybe":
                fail(line, "maybe twice")
            return Type("maybe", of.loup + "?", 1, 1 + of.most, f"Some({of.sample})", of.handles, of.objects, of=of)
        count = {"bool": 0, "int": 2, "px": 0, "text": 1, "data": 1, "packed": 1, "shared": 1, "picture": 0, "channel": 0}.get(head, 0)
        if len(rest) != count:
            fail(line, f"{head} takes {count} words")
        if head == "bool":
            return Type("bool", "bool", 1, 1, "true")
        if head == "px":
            return Type("px", "float", 8, 8, "-1.5")
        if head == "int":
            return self.int_type(int(rest[0]), int(rest[1]), line)
        if head in ("text", "data"):
            n = size(rest[0], line)
            return Type(head, {"text": "string", "data": "bytes"}[head], 4, 4 + n, {"text": '"é"', "data": 'b"ab"'}[head], count=n)
        if head == "packed":
            n = size(rest[0], line)
            return Type("packed", "Packed", 4, 4 + n, 'packed(b"ab")', 0, True, count=n)
        if head == "shared":
            return Type("shared", "SharedBytes", 4, 4, "someBytes(source)", 1, count=size(rest[0], line))
        if head == "picture":
            return Type("picture", "SharedPicture", 4, 4, "somePicture(source)", 1)
        if head == "channel":
            return Type("channel", "Transport", 0, 0, "someChannel()", 1)
        if head not in self.types:
            fail(line, f"there is no type {head}")
        return self.types[head]

    def read(self, text):
        fields = None
        direction = None
        note = []
        for number, raw in enumerate(text.splitlines(), 1):
            line = raw.strip()
            if not line:
                note = []
                continue
            if line.startswith("#"):
                note.append(line.lstrip("# "))
                continue
            depth = len(raw) - len(raw.lstrip())
            words = line.split()
            if depth == 0:
                fields = None
                direction = None
                m = re.fullmatch(r"type (\w+) = (.+)", line)
                if m:
                    self.claim(m[1], number)
                    self.types[m[1]] = self.type(m[2].split(), number)
                elif m := re.fullmatch(r"enum (\w+): (.+)", line):
                    self.claim(m[1], number)
                    values = []
                    for part in m[2].split(","):
                        one = re.fullmatch(r"\s*(\w+) = (\d+)\s*", part) or fail(number, f"{part} is no value")
                        values.append((one[1], int(one[2])))
                    numbers = [v for _, v in values]
                    if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
                        fail(number, "the values of an enum have to follow each other")
                    self.enums.append((m[1], values))
                    self.types[m[1]] = self.int_type(numbers[0], numbers[-1], number)
                elif m := re.fullmatch(r"(struct|object) (\w+)", line):
                    self.claim(m[2], number)
                    fields = []
                    self.structs.append((m[2], fields, note, m[1] == "object"))
                    self.open = (m[2], number)
                    self.types[m[2]] = Type("struct", m[2], 0, 0, "", 0, m[1] == "object", fields=fields, name=m[2])
                elif m := re.fullmatch(r"connection (\w+): (\w+) -> (\w+)", line):
                    self.connections.append((m[1], m[2], m[3]))
                elif m := re.fullmatch(r"connection (\w+): (\w+) <-> (\w+)", line):
                    self.connections.append((None, m[2], m[3]))
                elif m := re.fullmatch(r"to (\w+)", line):
                    self.claim(m[1], number)
                    direction = self.directions[m[1]] = []
                else:
                    fail(number, "this is nothing that a message file has")
            elif ":" in line:
                if fields is None or depth != (8 if direction is not None else 4):
                    fail(number, "a field belongs to a struct or a message")
                name, words = line.split(":")[0], line.split(":", 1)[1].split()
                if not re.fullmatch(r"[a-z][A-Za-z0-9]*", name) or not words:
                    fail(number, "name: type")
                t = self.type(words, number)
                fields.append((name, t, note))
                if direction is None:
                    me = self.types[self.structs[-1][0]]
                    if t is me:
                        fail(number, "a struct cannot hold itself")
                    me.least += t.least
                    me.most += t.most
                    me.handles += t.handles
                    me.objects = me.objects or t.objects or t.handles > 0
                    me.sample = f"{me.name}({', '.join(f'{n} = {u.sample}' for n, u, _ in fields)})"
            else:
                m = re.fullmatch(r"(\w+)(?: asks (\w+))?", line)
                if direction is None or depth != 4 or not m:
                    fail(number, "a message stands under `to`")
                self.claim(m[1], number)
                fields = []
                direction.append((m[1], fields, note))
                if m[2]:
                    self.asks[m[1]] = (m[2], number)
            note = []
        for name, fields, _, _ in self.structs:
            if self.types[name].least < 1:
                fail(0, f"{name} is empty")
        for _, host, guest in self.connections:
            for here, there in ((host, guest), (guest, host)):
                if here not in self.directions:
                    fail(0, f"there is no direction {here}")
                for name, _, _ in self.directions[here]:
                    if name in self.asks and self.asks[name][0] not in [n for n, _, _ in self.directions[there]]:
                        fail(self.asks[name][1], "the answer has to be a message of the other direction")


def write_value(t, value, level, depth=0):
    pad = "    " * level
    if t.kind == "bool":
        return [f"{pad}w.flag({value});"]
    if t.kind == "int":
        return [f"{pad}w.number({value}, {t.low}, {t.high}, {t.width});"]
    if t.kind == "px":
        return [f"{pad}w.px({value});"]
    if t.kind in ("text", "data", "packed", "shared"):
        return [f"{pad}w.{'sharedBytes' if t.kind == 'shared' else t.kind}({value}, {t.count});"]
    if t.kind in ("picture", "channel"):
        return [f"{pad}w.{t.kind}({value});"]
    if t.kind == "struct":
        return [f"{pad}write{t.name}(edits: w, {value});"]
    one = f"e{depth}"
    if t.kind == "list":
        return [f"{pad}w.count({value}.length(), {t.count});", f"{pad}for ({one} in {value}) {{", *write_value(t.of, one, level + 1, depth + 1), pad + "}"]
    return [f"{pad}match ({value}) {{", f"{pad}    Some({one}) => {{", f"{pad}        w.flag(true);", *write_value(t.of, one, level + 2, depth + 1),
            f"{pad}    }}", f"{pad}    None => {{ w.flag(false); }}", pad + "}"]


def read_plain(t):
    if t.kind == "bool":
        return "r.flag()"
    if t.kind == "int":
        return f"r.number({t.low}, {t.high}, {t.width})"
    if t.kind == "px":
        return "r.px()"
    if t.kind in ("text", "data", "packed"):
        return f"r.{t.kind}({t.count})"
    if t.kind == "struct":
        return f"read{t.name}(edits: r)"
    return None


def read_value(t, name, level, depth=0):
    """Lines that leave the value in a variable `name`."""
    pad = "    " * level
    plain = read_plain(t)
    if plain:
        return [f"{pad}let {name} = {plain};"]
    one = f"e{depth}"
    if t.kind == "list":
        return [f"{pad}var {name}: {t.loup} = [];", f"{pad}for (i{depth} in 0..r.count({t.count})) {{", f'{pad}    if (r.fault != "") {{ break; }}',
                *read_value(t.of, one, level + 1, depth + 1), f"{pad}    {name}.push({one});", pad + "}"]
    if t.kind == "maybe" and t.of.handles:
        return [f"{pad}var {name}: {t.loup} = None;", f"{pad}if (r.flag()) {{ {name} = {read_handle(t.of)}; }}"]
    if t.kind == "maybe":
        return [f"{pad}var {name}: {t.loup} = None;", f"{pad}if (r.flag()) {{", *read_value(t.of, one, level + 1, depth + 1),
                f"{pad}    {name} = Some({one});", pad + "}"]
    return [f"{pad}let {name} = {read_handle(t)};"]


def read_handle(t):
    if t.kind not in HANDLES:
        sys.exit(f"a handle inside {t.kind} is not supported")
    return f"r.sharedBytes({t.count})" if t.kind == "shared" else f"r.{t.kind}()"


def comment(note, pad):
    return [f"{pad}## {n}" for n in note]


def declare(name, fields, note, is_object=False):
    # A struct cannot hold a class.
    out = [*comment(note, ""), f"pub {'class' if is_object or any(t.handles or t.objects for _, t, _ in fields) else 'struct'} {name} {{"]
    for n, t, more in fields:
        out += [*comment(more, "    "), f"    pub let {n}: {t.loup};"]
    return out + ["}", ""]


def writer(name, fields, in_option=False):
    out = [f"safe func write{name}(edits w: IpcWriter, m: {name}): void {{"]
    for n, t, _ in fields:
        # Those of a struct that stands in an option need a name: see the port guide on loup#4651.
        if t.kind == "text" and in_option:
            out += [f"    let {n}_ = m.{n};"] + write_value(t, n + "_", 1)
        else:
            out += write_value(t, "m." + n, 1)
    return out + ["}", ""]


def wrap(head, parts, tail, pad):
    if not parts:
        return [pad + head + tail]
    lines, line = [], pad + head
    for i, p in enumerate(parts):
        p += ", " if i + 1 < len(parts) else tail
        if len(line) + len(p.rstrip()) > 140:
            lines.append(line.rstrip())
            line = pad + "    "
        line += p
    return lines + [line]


def generate(s):
    out = ["@mode(host.native)", "", f"# Written by tools/gen_messages.py from {source_name}. Do not change it by hand.", "",
           "from fezzik.compress.packed import (Packed);", "from .endpoint import (Direction, Endpoint);", "from .shared import (SharedBytes, SharedPicture);",
           "from .transport import (Packet, Transport);", "from .wire import (IpcReader, IpcWriter);", ""]
    for name, values in s.enums:
        out += [f"pub const {upper(name)}_{upper(v)}: int = {n};" for v, n in values] + [""]
    every = [t for _, fields, _, _ in s.structs for _, t, _ in fields] + [t for ms in s.directions.values() for _, fields, _ in ms for _, t, _ in fields]
    in_options = {t.of.name for t in every if t.kind == "maybe" and t.of.kind == "struct"}
    for name, fields, note, is_object in s.structs:
        out += declare(name, fields, note, is_object) + writer(name, fields, name in in_options)
        out += [f"safe func read{name}(edits r: IpcReader): {name} {{"]
        for n, t, _ in fields:
            out += read_value(t, n + "_", 1)
        out += wrap(f"return {name}(", [f"{n} = {n}_" for n, _, _ in fields], ");", "    ") + ["}", ""]
    for direction, messages in s.directions.items():
        number = {m: i for i, (m, _, _) in enumerate(messages, 1)}
        for name, fields, note in messages:
            if name in s.asks:
                note = note + [f"Asks {s.asks[name][0]}."]
            out += declare(name, fields, note) + writer(name, fields)
        out += [f"pub enum {direction} {{"] + [f"    {m}(m: {m})," for m in number] + ["}", ""]
        out += [f"pub safe func encode{direction}(message: {direction}): Result[Packet, string] {{", "    let w = IpcWriter();", "    match (message) {"]
        for m, i in number.items():
            out += [f"        {direction}.{m}(m) => {{", f"            write{m}(edits: w, m);", f'            return w.done("{m}", {i});', "        }"]
        out += ["    }", "}", ""]
        # Of each message its own function: one with all of them would be long to compile.
        for m, fields, _ in messages:
            out += [f"safe func read{m}(edits r: IpcReader): Result[{direction}, string] {{"]
            for n, t, _ in fields:
                out += read_value(t, n + "_", 1)
            out += ["    let fault = r.done();", f'    if (fault != "") {{ return Err("{m}: " + fault); }}']
            if any(t.kind in HANDLES for _, t, _ in fields):
                out.append("    # Without a fault every handle is there: whatever gives None has set one.")
            made = [f"{n} = {n}_{'!' if t.kind in HANDLES else ''}" for n, t, _ in fields]
            out += wrap(f"let m = {m}(", made, ");", "    ") + [f"    return Ok({direction}.{m}(m));", "}", ""]
        out += [f"## Err says what is wrong with a packet; its handles are closed then.",
                f"pub safe func decode{direction}(p: Packet): Result[{direction}, string] {{", "    let r = IpcReader(p);", "    let k = p.kind;"]
        for m, i in number.items():
            out += [f"    if (k == {i}) {{ return read{m}(edits: r); }}"]
        out += ['    r.wrong("there is no such message");', "    return Err(r.done());", "}", ""]
        limits = [0] + [min(sum(t.most for _, t, _ in f), MOST_BODY) or 1 for _, f, _ in messages]
        others = next((guest if host == direction else host) for _, host, guest in s.connections if direction in (host, guest))
        there = {m: i for i, (m, _, _) in enumerate(s.directions[others], 1)}
        answers = {a for m, (a, _) in s.asks.items() if m in there}
        out += [f"pub func messagesOf{direction}(): Direction {{"]
        out += wrap("let names = [", ['""'] + [f'"{m}"' for m in number], "];", "    ")
        out += wrap("let limits = [", [str(x) for x in limits], "];", "    ")
        out += wrap("let handles = [", [str(x) for x in [0] + [sum(t.handles for _, t, _ in f) for _, f, _ in messages]], "];", "    ")
        out += wrap("let asks = [", ["0"] + [str(there[s.asks[m][0]]) if m in s.asks else "0" for m in number], "];", "    ")
        out += wrap("let answers = [", ["false"] + ["true" if m in answers else "false" for m in number], "];", "    ")
        out += ["    return Direction(names = names, limits = limits, handles = handles, asks = asks, answers = answers);", "}", ""]
    for name, host, guest in s.connections:
        if not name:
            continue
        for role, sends, gets in (("Host", host, guest), ("Guest", guest, host)):
            out += end(name, role, sends, gets)
    if any(not name for name, _, _ in s.connections):
        form = hashlib.sha256("\n".join(out).encode()).hexdigest()[:16]
        out += ["## Changes with everything above: ends in two programs that differ in it do not understand each other.", f'pub const {upper(Path(source_name).stem)}_FORM: string = "{form}";']
    return "\n".join(out).rstrip() + "\n"


def end(name, role, sends, gets):
    arrival = f"{gets}Arrival"
    waits = f"""
    ## Asks and waits for the answer, at most `ms`, -1 for ever. Other messages lie by for `receive`.
    pub safe modifier func askNow(m: {sends}, ms: int): Result[{gets}, string] {{
        match (encode{sends}(m)) {{
            Ok(p) => {{
                match (self.end_.askAndWait(p, ms)) {{
                    Ok(a) => {{
                        match (decode{gets}(a)) {{
                            Ok(message) => {{ return Ok(message); }}
                            Err(e) => {{
                                let fault = e;
                                self.end_.end(fault);
                                return Err(e);
                            }}
                        }}
                    }}
                    Err(e) => {{ return Err(e); }}
                }}
            }}
            Err(e) => {{ return Err(e); }}
        }}
    }}
""" if role == "Guest" else ""
    return f"""## A message with its id: of an ask, for `answer`; of an answer, the one that `ask` gave; else 0.
pub class {arrival} {{
    pub let id: int;
    ## Both sides number their asks, so an id alone does not tell.
    pub let isAnswer: bool;
    pub let message: {gets};

    # Without a constructor of its own a native build loses the message with all that is in it.
    pub func constructor(id: int, isAnswer: bool, message: {gets}) {{
        self.id = id;
        self.isAnswer = isAnswer;
        self.message = message;
    }}
}}

## The {role.lower()}'s end of a {name} connection. A message that is wrong ends the connection, and `ended()` then says why.
pub class {name}{role} {{
    let end_: Endpoint;

    pub func constructor(transport: Transport) {{
        self.end_ = Endpoint(transport, messagesOf{sends}(), messagesOf{gets}(), {"true" if role == "Guest" else "false"});
    }}

    ## "" while the connection lasts.
    pub func ended(): string {{ return self.end_.ended; }}
    pub safe modifier func close(): void {{ self.end_.end(""); }}

    ## Err: this message cannot be sent as it is, or the connection has ended.
    pub safe modifier func tell(m: {sends}): Result[void, string] {{
        match (encode{sends}(m)) {{
            Ok(p) => {{ return self.end_.tell(p); }}
            Err(e) => {{ return Err(e); }}
        }}
    }}

    ## Answers its id, which the answer will have.
    pub safe modifier func ask(m: {sends}): Result[int, string] {{
        match (encode{sends}(m)) {{
            Ok(p) => {{ return self.end_.ask(p); }}
            Err(e) => {{ return Err(e); }}
        }}
    }}

    pub safe modifier func answer(id: int, m: {sends}): Result[void, string] {{
        match (encode{sends}(m)) {{
            Ok(p) => {{ return self.end_.answer(id, p); }}
            Err(e) => {{ return Err(e); }}
        }}
    }}
{waits}
    ## The next message; None when there is none now, or no more.
    pub safe modifier func receive(): {arrival}? {{
        try {{
            match (self.end_.receive()) {{
                Some(p) => {{
                    match (decode{gets}(p)) {{
                        Ok(message) => {{ return Some({arrival}(p.id, p.isAnswer, message)); }}
                        Err(e) => {{
                            let fault = e;
                            self.end_.end(fault);
                            return None;
                        }}
                    }}
                }}
                None => {{ return None; }}
            }}
        }} catch (Exception as e) {{
            self.end_.end("a message could not be read: " + e.message);
            return None;
        }}
    }}

    ## Waits for a message, at most `ms`, -1 for ever, and sends what is still to be sent.
    pub safe modifier func wait(ms: int): bool {{ return self.end_.wait(ms); }}
}}
""".splitlines() + [""]


def samples(s):
    """A filled-in message of each kind, in lists by direction."""
    kinds = [n for n, *_ in s.structs]
    messages = [m for d in s.directions.values() for m, _, _ in d]
    out = ["@mode(host.native)", "", f"# Written by tools/gen_messages.py from {source_name}: one filled-in message of each kind, for the tests.", ""]
    out += wrap(f"from fezzik.ipc.{Path(source_name).stem} import (", sorted(kinds + messages + list(s.directions)), ");", "")
    out += ["from fezzik.compress.packed import (packed);", "from fezzik.ipc.local import (localPair);", "from fezzik.ipc.shared import (SharedBytes, SharedPicture, newPicture, shareBytes);",
            "from fezzik.ipc.transport import (MemorySource, Transport);", "",
            'func someBytes(source: MemorySource): SharedBytes { return shareBytes(source, b"abc")!; }',
            "func somePicture(source: MemorySource): SharedPicture { return newPicture(source, 3, 2)!; }",
            "func someChannel(): Transport {", "    let (a, b) = localPair();", "    return a;", "}", ""]
    for direction, messages in s.directions.items():
        out += [f"pub func samplesOf{direction}(source: MemorySource): list[{direction}] {{", f"    var out: list[{direction}] = [];"]
        for m, fields, _ in messages:
            out += wrap(f"out.push({direction}.{m}({m}(", [f"{n} = {t.sample}" for n, t, _ in fields], ")));", "    ")
        out += ["    return out;", "}", ""]
    return "\n".join(out).rstrip() + "\n"


def main():
    global source_name
    stale = False
    made = []
    for source_name, code, tests in (("messages.txt", "messages.lphc", "samples.lphc"), ("loup_messages.txt", "loup_messages.lphc", "loup_samples.lphc")):
        s = Schema((HERE / source_name).read_text())
        made += [(HERE / code, generate(s)), (HERE / "tests" / tests, samples(s))]
    for path, text in made:
        if sys.argv[1:] == ["--check"]:
            if not path.is_file() or path.read_text() != text:
                print(f"{path} is stale: run tools/gen_messages.py")
                stale = True
        else:
            path.write_text(text)
    sys.exit(1 if stale else 0)


if __name__ == "__main__":
    main()
