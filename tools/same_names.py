#!/usr/bin/env python3
"""same_names.py [TREE] [--all]: calls through an interface that never free a value, because a method of another class has the same name.

A native build decides by the bare name of a method who frees what it is given and what it answers. A call loses the value when its receiver is an
interface, the value was made for the call, and another method of that name, which is called too, has something else in that place: nothing, a
number or an object where this one has a text, a list, a struct, or an enum in an answer. docs/port-guide.md, "Memory", says the same. The cure is a name
that nothing else has, or a small function between, which gets the value as a parameter.

Prints the methods of CURED that have such a namesake, whether or not a call loses by it now, and exits with 1 if there is one; with --all, also
the calls through all the others, which count for nothing. The text alone is read; a call whose receiver has a type that cannot be read is
printed. The packages of Loup itself are not looked at.
"""
import collections
import pathlib
import re
import sys

# Interfaces, or single methods of them, that much goes through: they were given names of their own and are to keep them.
CURED = {"Folder", "PartFile", "ScriptSocket", "SocketListener", "StreamListener", "StorageArea", "ScriptHost.baseUrl", "ScriptWorld.addHeld",
         "ScriptWorld.dropNodes", "ScriptHost.writeIntoPage", "ScriptHost.startKeyframes", "ScriptHost.navigateTo", "ScriptHost.sendToBridge",
         "ScriptHost.askBridge", "PageServices.askEmbedder", "MemorySource", "Transport.toHandle", "Handle.asMemory",
         "PatternMatcher", "WorkerLine", "WasmHostFunction", "PictureAddress", "FontSource", "SharedMemory",
         "Entropy", "CacheStorage", "EmbeddedPage.evaluateText", "EmbeddedPage.searchText", "EmbeddedPage.sendToPage"}
# Why these may stay as they are.
RARE = {
    "PartFile.finish": "once for a file, a short text",
    "SharedMemory.freeze": "answers nothing but a short text when it fails",
    "ScriptSocket.close": "once for a socket, a short text",
    "SocketListener.closed": "once for a socket, a short text",
    "SocketListener.opened": "once for a socket, a short text",
    "StreamListener.ended": "once for an answer, a short text",
    "ProcessSystem.enter": "once in the life of a process",
    "ProcessSystem.home": "once in the life of a process",
    "ProcessSystem.start": "once for a process that is started",
    "ScriptLanguage.newWorld": "once for a world of a document",
    "SettingsUpgrade.upgrade": "once for a profile",
}

TYPE = re.compile(r"^(?:pub |priv )?(?:final |abstract )*(class|interface|struct|enum)\s+(\w+)[^{]*\{")
FUNC = re.compile(r"\bfunc\s+(\w+)\s*(?:\[[^\]]*\])?\(")
ANSWER = re.compile(r"\s*:\s*((?:[^{;\[]|\[(?:[^\[\]]|\[[^\]]*\])*\])*)")
Method = collections.namedtuple("Method", "owner isInterface takes answers at")
STRUCTS = set()
# Those that hold something.
ENUMS = set()


def plain(kind):
    return kind[7:-1] + "?" if kind.startswith("Option[") else kind


def isHeap(kind):
    return kind in ("string", "bytes") or kind.startswith(("list[", "dict["))


def isCounted(kind):
    """What a call can lose of what it is given: not objects, functions and a text that may be missing; for enums see isEnum."""
    kind = plain(kind)
    return isHeap(kind.removesuffix("?")) and kind != "string?" or kind.startswith("(") or kind in STRUCTS


def isOther(mine, theirs):
    """Whether a parameter of the type `theirs` in this place loses one of the type `mine`."""
    if isHeap(theirs) or plain(theirs) == "string?" or theirs == mine:
        return False
    return isHeap(plain(mine).removesuffix("?")) or theirs in ("int", "bool", "float")


def isEnum(kind):
    return kind.startswith("Result[") or kind in ENUMS


def isOtherAnswer(mine, theirs):
    mine, theirs = plain(mine), plain(theirs)
    # A list that may be missing is lost only where it goes straight into a call, whoever answers it.
    if theirs == mine or mine.endswith("?"):
        return False
    if mine == "string":
        return theirs not in ("void", "string?")
    if isHeap(mine):
        return theirs not in ("void", "string?") and not isHeap(theirs) and not isEnum(theirs)
    # A struct or a tuple with something in it is lost under every name.
    return isEnum(mine) and not isEnum(theirs)


def split(text):
    """What stands between the commas outside of brackets and texts."""
    out, depth, one, quoted, i = [], 0, "", False, 0
    while i < len(text):
        c = text[i]
        if quoted and c == "\\":
            one += text[i:i + 2]
            i += 2
            continue
        quoted ^= c == '"'
        if not quoted:
            depth += (c in "([{") - (c in ")]}")
        if c == "," and depth == 0 and not quoted:
            out.append(one.strip())
            one = ""
        else:
            one += c
        i += 1
    return out + [one.strip()] if one.strip() else out


def closing(text, a):
    """Behind the bracket that closes the one at a."""
    depth, quoted, i = 0, False, a
    while i < len(text):
        c = text[i]
        if c == "\\" and quoted:
            i += 1
        elif c == '"':
            quoted = not quoted
        elif not quoted:
            depth += (c in "([{") - (c in ")]}")
            if depth == 0:
                return i + 1
        i += 1
    return len(text)


def parameters(text):
    return [(p.split(":", 1)[0].split()[-1], p.split(":", 1)[1].split(" = ")[0].strip()) for p in split(text) if ":" in p]


class Source:
    """One file: its methods, and where its classes and functions begin."""
    def __init__(self, where, text):
        self.where, self.text = where, re.sub(r"(?m)^(\s*)#.*$", r"\1", text)
        self.starts, self.owners, self.methods = [], [], []
        owner = kind = None
        for m in re.finditer(r"(?m)^.*$", self.text):
            line = m[0]
            t = TYPE.match(line)
            if t:
                kind, owner = t[1], t[2]
                if kind == "struct":
                    STRUCTS.add(owner)
                elif kind == "enum" and "(" in self.text[m.end():self.text.find("\n}", m.end())]:
                    ENUMS.add(owner)
                self.owners.append((m.start(), owner))
            elif line.startswith("}"):
                owner = None
            if not (t or re.match(r"(?:    )?[a-z@]", line)):
                continue
            for f in FUNC.finditer(line):
                a = m.start() + f.end() - 1
                end = closing(self.text, a)
                takes = parameters(self.text[a + 1:end - 1])
                self.starts.append((m.start() + f.start(), dict(takes)))
                answer = ANSWER.match(self.text[end:end + 300])
                if owner:
                    self.methods.append((f[1], Method(owner, kind == "interface", [k for _, k in takes], answer[1].strip() if answer else "void",
                                                      f"{where}:{self.line(a)}")))

    def line(self, at):
        return self.text.count("\n", 0, at) + 1

    def before(self, table, at):
        return max((x for x in table if x[0] <= at), key=lambda x: x[0], default=(0, None))


def isMade(value, source, at):
    """Whether the value of an argument is one that the function around the call has made."""
    value = re.sub(r"^(?:edits )?(?:\w+: )?", "", value)
    if re.fullmatch(r'b?"(?:\\.|[^"\\])*"', value) or re.fullmatch(r"[\w.!]*\.[\w.!]*|[A-Z_\d]+", value):
        return False
    if not re.fullmatch(r"\w+", value):
        return True
    start = source.before(source.starts, at)[0]
    return bool(re.search(r"\b(?:let|var) (?:\([^)]*\b)?%s\b" % value, source.text[start:at]))


def main():
    args = [a for a in sys.argv[1:] if a != "--all"]
    tree = pathlib.Path(args[0] if args else pathlib.Path(__file__).resolve().parent.parent)
    sources = []
    for path in sorted(tree.glob("packages/fezzik/*/**/*.l*")) + sorted(tree.glob("app/src/**/*.l*")):
        where = path.relative_to(tree)
        if path.suffix in (".lphc", ".loup") and not {"build", "tests", "tools"} & set(where.parts):
            sources.append(Source(where, path.read_text(errors="replace")))
    methods, fields = collections.defaultdict(list), {}
    for s in sources:
        for name, m in s.methods:
            methods[name].append(m)
        for m in re.finditer(r"(?m)^    (?:pub |priv )?(?:let|var) (\w+): ([^=;\n]+)", s.text):
            fields[(s.before(s.owners, m.start())[1], m[1])] = m[2].strip()
    calls = collections.defaultdict(list)
    for s in sources:
        for m in re.finditer(r"\.(\w+)\(", s.text):
            if m[1] in methods:
                calls[m[1]].append((s, m.start(), split(s.text[m.end():closing(s.text, m.end() - 1) - 1])))

    def typeOf(s, path, at, deep=0):
        """The type of `self.a.b` or `x.a` at this place, or None."""
        first, *rest = path.replace("!", "").replace(".unwrap()", "").split(".")
        start, takes = s.before(s.starts, at)
        kind = s.before(s.owners, at)[1] if first == "self" else (takes or {}).get(first)
        if kind is None and first and deep < 4:
            names = list(re.finditer(r"\b(?:let|var) %s(?:: ([^=;]+?))? = ([^;]*)|\bSome\(%s\) =>" % (first, first), s.text[start:at]))
            if names:
                m = names[-1]
                begin = start + m.start()
                if m[1]:
                    kind = m[1]
                elif m[2] is None:
                    asked = list(re.finditer(r"\bmatch \(([\w.!]+)\) \{", s.text[start:begin]))
                    kind = typeOf(s, asked[-1][1], begin, deep + 1) if asked and s.text[start + asked[-1].end():begin].strip() == "" else None
                elif re.match(r"[A-Z]\w*\(", m[2]):
                    kind = m[2].split("(")[0]
                elif re.fullmatch(r"[\w.!]+(?:\.unwrap\(\))?", m[2]):
                    kind = typeOf(s, m[2], begin, deep + 1)
        for name in rest:
            kind = fields.get((plain(kind).removesuffix("?"), name)) if kind else None
        return plain(kind.strip()).removesuffix("?") if kind else None

    def receiver(s, at):
        r = re.search(r"(?:[\w.!]|\.unwrap\(\))*$", s.text[max(0, at - 80):at])[0]
        return typeOf(s, r, at) if re.match(r"\w", r) else None

    def mayBe(kind, owner):
        """A type that cannot be read, or this interface."""
        return kind is None or kind == owner

    there = {n for name, all_ in methods.items() for m in all_ if m.isInterface for n in (m.owner, f"{m.owner}.{name}")}
    others = 0
    bad = len(gone := sorted((CURED | set(RARE)) - there))
    for name in gone:
        print(f"{name} is in no interface: mend CURED or RARE")
    for name, all_ in sorted(methods.items()):
        counts = {len(a) for _, _, a in calls[name]}
        for m in all_:
            if not m.isInterface:
                continue
            full = f"{m.owner}.{name}"
            cured = (m.owner in CURED or full in CURED) and full not in RARE
            rest = [x for x in all_ if x.owner != m.owner and len(x.takes) in counts]
            lost = []
            for i, kind in enumerate(m.takes):
                far = [x for x in rest if len(x.takes) <= i or isOther(kind, x.takes[i]) or kind == "string" and len(x.takes) != len(m.takes)]
                if isEnum(kind):
                    far = [x for x in all_ if x.owner != m.owner and len(x.takes) <= i]
                if (isCounted(kind) or isEnum(kind)) and far:
                    lost.append((i, f"argument {i + 1}, {kind}", far))
            # Here it is enough that there is such a method, called or not.
            far = [x for x in all_ if x.owner != m.owner and isOtherAnswer(m.answers, x.answers)]
            if far:
                lost.append((-1, f"answer, {m.answers}", far))
            for i, what, far in lost:
                places = []
                for s, at, given in calls[name]:
                    on = receiver(s, at)
                    if len(given) == len(m.takes) and mayBe(on, m.owner) and (i < 0 or isMade(given[i], s, at)):
                        places.append(f"{s.where}:{s.line(at)}")
                bad += cured
                others += bool(places) and not cured
                if cured or places and "--all" in sys.argv:
                    print(f"{'' if cured else '(' + RARE.get(full, 'known') + ') '}{m.at}: {full}, {what}: " + ", ".join(f"{x.owner} {x.at}" for x in far[:3])
                          + (("; calls " + ", ".join(places[:6])) if places else ""))
    print(f"{bad} in the cured interfaces, {others} in others", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
