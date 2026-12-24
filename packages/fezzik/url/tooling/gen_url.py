#!/usr/bin/env python3
"""Writes the data modules of fezzik.url: python3 -I gen_url.py <directory with the sources>.

The sources: public_suffix_list.dat of https://publicsuffix.org/list/ ; IdnaMappingTable.txt of
https://www.unicode.org/Public/idna/latest/ ; UnicodeData.txt, CompositionExclusions.txt, DerivedJoiningType.txt and
DerivedBidiClass.txt of https://www.unicode.org/Public/UCD/latest/ucd/ (the last two in extracted/).
"""
import pathlib
import sys

SOURCE = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(__file__).resolve().parent.parent
HEAD = "@mode(host.native)\n\n# Written by tooling/gen_url.py: do not edit. "
LIMIT = 0x110000


def lines(name):
    for line in (SOURCE / name).read_text().splitlines():
        line = line.split("#")[0].strip()
        if line:
            yield [f.strip() for f in line.split(";")]


def span(text):
    a, _, b = text.partition("..")
    return range(int(a, 16), int(b or a, 16) + 1)


def digits(value, count=4):
    text = ""
    for i in reversed(range(count)):
        d = value >> (6 * i) & 63
        text += chr(d + 35 if d < 57 else d + 36)
    return text


def table(name, doc, numbers, per_row):
    """A function that answers rows of four-digit numbers."""
    out = [f"\n## {doc}\npub func {name}(): list[string] {{", "    return ["]
    for i in range(0, len(numbers), per_row):
        out.append('        "' + "".join(map(digits, numbers[i:i + per_row])) + '",')
    return "\n".join(out + ["    ];", "}", ""])


# ---- UTS 46
status = [("disallowed", None)] * LIMIT
for f in lines("IdnaMappingTable.txt"):
    target = tuple(int(c, 16) for c in f[2].split()) if len(f) > 2 and f[1] == "mapped" else None
    for c in span(f[0]):
        status[c] = ("valid" if f[1] == "deviation" else f[1], target)

VALID, DISALLOWED, IGNORED, DELTA, PAIRS, POOL = range(6)
pool, places, records = [], {}, []


def value(kind, v=0):
    return kind << 21 | v


c = 0x80
while c < LIMIT:
    kind, target = status[c]
    start = c
    if kind != "mapped":
        c += 1
        while c < LIMIT and status[c][0] == kind:
            c += 1
        records.append((start, value({"valid": VALID, "disallowed": DISALLOWED, "ignored": IGNORED}[kind])))
        # A single valid character between capitals belongs to a run of pairs.
        continue
    if len(target) == 1:
        d = target[0] - c
        end = c + 1
        while end < LIMIT and status[end][0] == "mapped" and status[end][1] == (end + d,):
            end += 1
        if d == 1 and end == c + 1:
            while status[end][0] == "valid" and status[end + 1] == ("mapped", (end + 2,)):
                end += 2
            if status[end][0] == "valid":
                end += 1
            records.append((start, value(PAIRS)))
        else:
            assert abs(d) < 1 << 20
            records.append((start, value(DELTA, d + (1 << 20))))
        c = end
        continue
    if target not in places:
        places[target] = len(pool)
        pool += target
    assert len(target) < 32 and places[target] < 1 << 16
    records.append((start, value(POOL, places[target] << 5 | len(target))))
    c += 1

# A valid run that starts just after a run of pairs, or goes on after another valid one, is merged.
merged = []
for r in records:
    if merged and r[1] == merged[-1][1] and r[1] >> 21 in (VALID, DISALLOWED, IGNORED):
        continue
    merged.append(r)

text = HEAD + ("From Unicode's IdnaMappingTable.txt (UTS 46).\n# Copyright Unicode, Inc.; the Unicode licence. "
               "Numbers have four digits, as fezzik.encoding.pack reads them.\n")
text += table("mappingTable", "The start of a range from U+0080 on and what becomes of it (fezzik.url.idna tells the kinds).",
              [n for r in merged for n in r], 128)
text += table("mappingTargets", "What characters become that become several.", pool, 128)
(OUT / "idna_data.lphc").write_text(text)

# ---- normalisation and the validity rules
category, ccc, decomposition = {}, {}, {}
first = None
for line in (SOURCE / "UnicodeData.txt").read_text().splitlines():
    f = line.split(";")
    c = int(f[0], 16)
    if f[1].endswith("First>"):
        first = c
        continue
    for x in range(first if first is not None else c, c + 1):
        category[x] = f[2]
        ccc[x] = int(f[3])
    first = None
    if f[5] and not f[5].startswith("<"):
        decomposition[c] = [int(x, 16) for x in f[5].split()]
exclusions = {c for f in lines("CompositionExclusions.txt") for c in span(f[0])}

joining, bidi = {}, {}
for f in lines("DerivedJoiningType.txt"):
    for c in span(f[0]):
        joining[c] = f[1]
for f in lines("DerivedBidiClass.txt"):
    for c in span(f[0]):
        bidi[c] = f[1]
JOINING = {"U": 0, "L": 1, "R": 2, "D": 3, "T": 4, "C": 5}
BIDI = {k: i for i, k in enumerate(["L", "R", "AL", "EN", "ES", "CS", "ET", "AN", "ON", "BN", "NSM"])}


def properties(c):
    return (ccc.get(c, 0) | (category.get(c, "Cn")[0] == "M") << 8 | JOINING[joining.get(c, "U")] << 9
            | BIDI.get(bidi.get(c, "L"), 8) << 12)


records, before = [], None
for c in range(LIMIT):
    p = properties(c)
    # What UTS 46 disallows needs no properties.
    if c >= 0x80 and status[c][0] == "disallowed":
        continue
    if p != before:
        records += [c, p]
        before = p

pairs = []
for c in sorted(decomposition):
    d = decomposition[c]
    excluded = c in exclusions or len(d) == 1 or ccc[c] or ccc[d[0]]
    pairs += [c, d[0], (d[1] if len(d) > 1 else 0) | (1 << 23 if excluded else 0)]

text = HEAD + ("From the Unicode Character Database.\n# Copyright Unicode, Inc.; the Unicode licence. "
               "Numbers have four digits, as fezzik.encoding.pack reads them.\n")
text += table("propertyTable", "The start of a range, and: the combining class; from bit 8 whether a mark; from bit 9 the "
              "joining type\n## (U L R D T C); from bit 12 the bidirectional class (L R AL EN ES CS ET AN ON BN NSM).", records, 128)
text += table("decompositionTable", "A character and the two it is made of (the second may be 0); bit 23 of the second: "
              "they do not make it again.", pairs, 126)
(OUT / "unicode_data.lphc").write_text(text)

# ---- public suffixes
rules = set()
for line in (SOURCE / "public_suffix_list.dat").read_text().splitlines():
    rule = line.split()[0] if line.split() else ""
    if rule and not rule.startswith("//"):
        rules.add(".".join(p if p.isascii() else "xn--" + p.encode("punycode").decode() for p in rule.split(".")))
text = HEAD + ("From https://publicsuffix.org/list/\n# This file is subject to the terms of the Mozilla Public License, "
               "v. 2.0: https://mozilla.org/MPL/2.0/.\n\n## The rules in order, a space before and after each; a row for each part "
               "of the list.\npub func suffixRules(): list[string] {\n    return [\n")
row = " "
for rule in sorted(rules):
    row += rule + " "
    if len(row) > 1200:
        text += f'        "{row}",\n'
        row = " "
(OUT / "suffix_data.lphc").write_text(text + f'        "{row}",\n    ];\n}}\n')
print(len(merged), len(pool), len(records) // 2, len(pairs) // 3, len(rules))
