#!/usr/bin/env python3
"""gen_brotli_data.py <c/common of google/brotli>: writes ../brotli_data.lphc, the static dictionary, transforms and context tables."""
import os
import re
import sys

src = sys.argv[1]
def read(name):
    with open(os.path.join(src, name)) as f:
        return f.read()

def quoted(data):
    """An expression for the bytes: a text, for a native build turns a large bytes literal into one store per byte. What a text cannot
    hold or show stands in it as a blank, and in the list after it as place, byte, place, byte."""
    out, patches = [], []
    i = 0
    while i < len(data):
        for n in (1, 2, 3, 4):
            try:
                c = data[i:i + n].decode("utf-8")
            except UnicodeDecodeError:
                continue
            if len(c) == 1 and len(data[i:i + n]) == n:
                break
        else:
            out.append(" ")
            patches += [i, data[i]]
            i += 1
            continue
        if c in '"\\':
            out.append("\\" + c)
        elif c == "\n":
            out.append("\\n")
        elif c == "\t":
            out.append("\\t")
        elif not c.isprintable():
            for k in range(n):
                out.append(" ")
                patches += [i + k, data[i + k]]
        else:
            out.append(c)
        i += n
    return 'bytesOfText("%s", %s)' % ("".join(out), patches)

body = read("dictionary_inc.h")
words = bytes(int(x) for x in re.findall(r"\d+", body[body.index("{"):]))
assert len(words) == 122784
bits = [0, 0, 0, 0, 10, 10, 11, 11, 10, 10, 10, 10, 10, 9, 9, 8, 7, 7, 8, 7, 7, 6, 6, 5, 5]

t = read("transform.c")
strings = t[t.index("kPrefixSuffix[217]"):t.index("static const BROTLI_MODEL(\"small\") uint16_t")]
strings = re.sub(r"/\*.*?\*/", "", strings)
packed = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', strings)).encode().decode("unicode_escape").encode("latin-1") + b"\0"
fixes = []
i = 0
while i < len(packed):
    fixes.append(packed[i + 1:i + 1 + packed[i]])
    i += 1 + packed[i]
assert len(fixes) == 50 and fixes[49] == b""
names = {"IDENTITY": 0, "UPPERCASE_FIRST": 10, "UPPERCASE_ALL": 11}
for k in range(1, 10):
    names["OMIT_LAST_%d" % k] = k
    names["OMIT_FIRST_%d" % k] = 11 + k
rows = re.findall(r"(\d+), BROTLI_TRANSFORM_(\w+), (\d+)", t)
assert len(rows) == 121

ctx = read("context.c")
ctx = re.sub(r"/\*.*?\*/", "", ctx[ctx.index("[2048]") + 6:], flags=re.S)
table = [int(x) for x in re.findall(r"\d+", ctx)][:2048]

out = ["""@mode(host.native)

# Made by tooling/gen_brotli_data.py from google/brotli 1.2.1 (c/common), the data of RFC 7932's appendices.
# Copyright (c) 2009, 2010, 2013-2016 by the Brotli Authors; MIT licence, see README.md.

func bytesOfText(text: string, patches: list[int]): bytes {
    var out: list[int] = [];
    let n = text.byteLength();
    var i = 0;
    while (i < n) {
        out.push(text.byteAt(i));
        i = i + 1;
    }
    i = 0;
    while (i < patches.len()) {
        out[patches[i]] = patches[i + 1];
        i = i + 2;
    }
    return bytesFromInts(out);
}

## The dictionary's words of one length (4 .. 24), one after the other.
pub func brotliWords(length: int): bytes {
    match (length) {"""]
at = 0
for length in range(4, 25):
    n = length << bits[length]
    out.append("        %d => {\n            return %s;\n        }," % (length, quoted(words[at:at + n])))
    at += n
assert at == len(words)
out.append("""        _ => {
            return b"";
        },
    }
}

## How many words of each length there are, as a power of 2.
pub func brotliWordBits(): list[int] {
    return %s;
}
""" % bits)
out.append("## What stands before and after a transformed word.\npub func brotliAffixes(): list[bytes] {\n    return [%s];\n}\n" %
           ", ".join(quoted(f) for f in fixes))
flat = [int(a) * 65536 + names[b] * 256 + int(c) for a, b, c in rows]
def numbers(xs):
    lines, line = [], ""
    for x in xs:
        if len(line) + len(str(x)) > 120:
            lines.append(line.rstrip())
            line = ""
        line += str(x) + ", "
    lines.append(line.rstrip(" ,"))
    return "\n        ".join(lines)
out.append("## The 121 transforms: prefix * 65536 + kind * 256 + suffix. A kind of 1 .. 9 cuts so many bytes at the end, 10 makes the first\n"
           "## character upper case, 11 all of them, 12 .. 20 cut 1 .. 9 bytes at the start.\n"
           "pub func brotliTransforms(): list[int] {\n    return [\n        %s];\n}\n" % numbers(flat))
out.append("## For the four context modes 512 numbers each: the last byte's part, then that of the byte before.\n"
           "pub func brotliContexts(): list[int] {\n    return [\n        %s];\n}" % numbers(table))
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "brotli_data.lphc"), "w") as f:
    f.write("\n".join(out) + "\n")
