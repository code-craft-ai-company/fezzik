#!/usr/bin/env python3
"""Writes the *_tables.loup files from the arrays in the C sources of minimp3 (CC0), libopus and libvpx (BSD-3-Clause).

    gen_tables.py MINIMP3_DIR OPUS_DIR LIBVPX_DIR
"""
import re
import sys
import textwrap
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent


def numbers(path, name, defines=None):
    """All numbers of the C array `name`, in order, as text."""
    text = Path(path).read_text(errors="replace")
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    m = re.search(r"\b" + re.escape(name) + r"\s*(\[[^=;{]*\])\s*(__attribute__\S*)?\s*=\s*\{", text)
    if not m:
        sys.exit(f"{name} is not in {path}")
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    body = text[m.end():i - 1]
    for k, v in (defines or {}).items():
        body = re.sub(r"\b" + k + r"\b", str(v), body)
    body = re.sub(r"\b[A-Z][A-Z0-9_]*\(([^()]*)\)", r"\1", body)
    out = []
    for item in re.split(r"[,{}]", body):
        item = item.strip()
        if item:
            item = re.sub(r"(?<=[0-9.])[fFuUlL]+\b", "", item)
            out.append(eval(item, {}, {}))
    return out


def func(name, doc, values):
    kind = "float" if any(isinstance(v, float) for v in values) else "int"
    items = ", ".join(repr(float(v)) if kind == "float" else str(v) for v in values)
    body = "\n".join(textwrap.wrap(items, 124, initial_indent="        ", subsequent_indent="        ", break_on_hyphens=False))
    return f"## {doc}\npub func {name}(): list[{kind}] {{\n    return [\n{body}];\n}}\n"


def write(name, head, funcs):
    (OUT / name).write_text("@mode(host.dual)\n\n# " + head + " Made by tooling/gen_tables.py.\n\n" + "\n".join(funcs))
    print(name)


def mp3(d):
    h = Path(d) / "minimp3.h"
    write("mp3_tables.loup", "Tables of MPEG audio layer III, from minimp3 (CC0).", [
        func("mp3Long", "Widths of the scale factor bands of long blocks: 8 sample rates of 23.", numbers(h, "g_scf_long")),
        func("mp3Short", "The same of short blocks, three windows each: 8 of 40.", pad(h, "g_scf_short", 40)),
        func("mp3Mixed", "The same of mixed blocks: 8 of 40.", pad(h, "g_scf_mixed", 40)),
        func("mp3Codes", "The Huffman trees: a negative entry leads on, others are 256 * bits + 16 * y + x.", numbers(h, "tabs")),
        func("mp3CodeStart", "Where the tree of each of the 32 tables starts.", numbers(h, "tabindex")),
        func("mp3Window", "The synthesis window: 15 rows of 16.", numbers(h, "g_win")),
    ])


def pad(h, name, n):
    out, row = [], []
    for v in numbers(h, name):
        row.append(v)
        if v == 0:
            out += row + [0] * (n - len(row))
            row = []
    return out


if __name__ == "__main__":
    mp3(sys.argv[1])
