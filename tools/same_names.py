#!/usr/bin/env python3
"""same_names.py [TREE] [--all]: methods of interfaces that share their name with a method of another class in a way that costs memory.

A native build decides by the bare name of a method who frees what it is given and what it answers. When a call goes through an interface and a class
that has nothing to do with it has a method of the same name with an object or a number where this one has a text, bytes, a list or a dict, nobody frees
it: every call loses it. docs/port-guide.md, "Memory", says the same. The cure is a name that nothing else has.

Prints the places in the interfaces of CURED and exits with 1 if there is one; with --all, those in all the others too, which count for nothing.
The packages of Loup itself are not looked at.
"""
import collections
import pathlib
import re
import sys

# Interfaces, or single methods of them, that much goes through: they were given names of their own and are to keep them.
CURED = {"Folder", "PartFile", "ScriptSocket", "SocketListener", "StorageArea", "ScriptHost.baseUrl", "CacheStorage.answersUnder", "ScriptWorld.addHeld",
         "ScriptWorld.dropNodes"}
# Their methods that are called once for a socket or a file, with a short text.
ONCE = {"PartFile.finish", "ScriptSocket.close", "SocketListener.closed", "SocketListener.opened"}

TYPE = re.compile(r"^(?:pub |priv )?(?:final |abstract )?(class|interface|struct|enum)\s+(\w+)[^{]*\{")
FUNC = re.compile(r"\bfunc\s+(\w+)\s*(?:\[[^\]]*\])?\(")
ANSWER = re.compile(r"\s*:\s*((?:[^{;\[]|\[(?:[^\[\]]|\[[^\]]*\])*\])*)")
Method = collections.namedtuple("Method", "owner isInterface takes answers at")


def isHeap(kind):
    return kind in ("string", "bytes") or kind.startswith(("list[", "dict["))


def isOther(kind):
    """An object or a number, also one that may be missing."""
    inner = kind[:-1] if kind.endswith("?") else kind[7:-1] if kind.startswith("Option[") else kind
    return inner != "void" and not isHeap(inner)


def parameters(text):
    out, depth, one = [], 0, ""
    for c in text:
        depth += (c in "([") - (c in ")]")
        if c == "," and depth == 0:
            out.append(one)
            one = ""
        else:
            one += c
    return [p.split(":", 1)[1].split(" = ")[0].strip() for p in out + [one] if ":" in p]


def methodsOf(tree):
    out = collections.defaultdict(list)
    for path in sorted(tree.glob("packages/fezzik/*/**/*.l*")) + sorted(tree.glob("app/src/**/*.l*")):
        where = path.relative_to(tree)
        if path.suffix not in (".lphc", ".loup") or {"build", "tests", "tools"} & set(where.parts):
            continue
        lines = path.read_text(errors="replace").split("\n")
        owner = kind = None
        for i, line in enumerate(lines):
            m = TYPE.match(line)
            if m:
                kind, owner = m[1], m[2]
            elif line.startswith("}"):
                owner = None
            if owner is None or not (m or re.match(r"    \S", line)):
                continue
            text = " ".join([line] + [x.strip() for x in lines[i + 1:i + 4]])
            for f in FUNC.finditer(line):
                end, depth = f.end(), 1
                while end < len(text) and depth:
                    depth += (text[end] in "([") - (text[end] in ")]")
                    end += 1
                answer = ANSWER.match(text[end:])
                out[f[1]].append(Method(owner, kind == "interface", parameters(text[f.end():end - 1]), answer[1].strip() if answer else "void", f"{where}:{i + 1}"))
    return out


def main():
    args = [a for a in sys.argv[1:] if a != "--all"]
    tree = pathlib.Path(args[0] if args else pathlib.Path(__file__).resolve().parent.parent)
    bad = others = 0
    for name, all_ in sorted(methodsOf(tree).items()):
        for m in all_:
            if not m.isInterface:
                continue
            found = []
            for (i, kind) in enumerate(m.takes):
                far = [x for x in all_ if x.owner != m.owner and (len(x.takes) <= i or isOther(x.takes[i]))]
                if isHeap(kind) and far:
                    found.append((f"argument {i + 1}, {kind}", far))
            far = [x for x in all_ if isOther(x.answers)]
            if isHeap(m.answers) and far:
                found.append((f"answer, {m.answers}", far))
            full = f"{m.owner}.{name}"
            cured = (m.owner in CURED or full in CURED) and full not in ONCE
            bad += len(found) if cured else 0
            others += 0 if cured else len(found)
            for (what, far) in found if cured or "--all" in sys.argv else []:
                print(f"{'' if cured else '(known) '}{m.at}: {full}, {what}: " + ", ".join(f"{x.owner} {x.at}" for x in far[:3]))
    print(f"{bad} in the cured interfaces, {others} in others", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
