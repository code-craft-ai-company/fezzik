#!/usr/bin/env python3
"""Writes ../regexp_unicode_data.lphc from the Unicode Character Database.

gen_unicode.py <directory with UnicodeData.txt, CaseFolding.txt, DerivedCoreProperties.txt, Scripts.txt,
ScriptExtensions.txt, PropList.txt, PropertyValueAliases.txt, DerivedNormalizationProps.txt, emoji-data.txt>
"""
import collections, os, re, sys

D = sys.argv[1]
MAX = 0x110000

def rows(name):
    for line in open(os.path.join(D, name), encoding="utf-8"):
        line = line.split("#")[0].strip()
        if line:
            yield [f.strip() for f in line.split(";")]

def span(f):
    lo, _, hi = f.partition("..")
    return int(lo, 16), int(hi or lo, 16)

def digits(v):
    out = ""
    while True:
        d = v & 31
        v >>= 5
        c = d + (32 if v else 0) + 35
        out += chr(126 if c == 92 else c)
        if not v:
            return out

def encode(ranges):
    ranges = sorted(ranges)
    merged = []
    for lo, hi in ranges:
        if merged and lo <= merged[-1][1] + 1:
            merged[-1][1] = max(hi, merged[-1][1])
        else:
            merged.append([lo, hi])
    out, at = "", 0
    for lo, hi in merged:
        out += digits(lo - at) + digits(hi - lo)
        at = hi
    return out

gc = collections.defaultdict(list)
upper = {}
first = None
for r in rows("UnicodeData.txt"):
    cp = int(r[0], 16)
    if r[1].endswith("First>"):
        first = cp
        continue
    gc[r[2]].append((first if r[1].endswith("Last>") else cp, cp))
    first = None
    if r[12]:
        upper[cp] = int(r[12], 16)
assigned = sorted(x for v in gc.values() for x in v)
at = 0
for lo, hi in assigned:
    if lo > at:
        gc["Cn"].append((at, lo - 1))
    at = hi + 1
gc["Cn"].append((at, MAX - 1))

binary = collections.defaultdict(list)
WANTED = """ASCII ASCII_Hex_Digit Alphabetic Any Assigned Bidi_Control Bidi_Mirrored Case_Ignorable Cased
Changes_When_Casefolded Changes_When_Casemapped Changes_When_Lowercased Changes_When_NFKC_Casefolded Changes_When_Titlecased
Changes_When_Uppercased Dash Default_Ignorable_Code_Point Deprecated Diacritic Emoji Emoji_Component Emoji_Modifier
Emoji_Modifier_Base Emoji_Presentation Extended_Pictographic Extender Grapheme_Base Grapheme_Extend Hex_Digit
IDS_Binary_Operator IDS_Trinary_Operator ID_Continue ID_Start Ideographic Join_Control Logical_Order_Exception Lowercase Math
Noncharacter_Code_Point Pattern_Syntax Pattern_White_Space Quotation_Mark Radical Regional_Indicator Sentence_Terminal
Soft_Dotted Terminal_Punctuation Unified_Ideograph Uppercase Variation_Selector White_Space XID_Continue XID_Start""".split()
for f in ("DerivedCoreProperties.txt", "PropList.txt", "DerivedNormalizationProps.txt", "emoji-data.txt"):
    for r in rows(f):
        if len(r) == 2 and r[1] in WANTED:
            binary[r[1]].append(span(r[0]))
for r in rows("UnicodeData.txt"):
    if r[9] == "Y":
        binary["Bidi_Mirrored"].append((int(r[0], 16),) * 2)

aliases = {}      # script long name -> [names]
short = {}
gcNames = {}
for r in rows("PropertyValueAliases.txt"):
    if r[0] == "sc":
        aliases[r[2]] = sorted(set([r[1]] + r[2:]))
        short[r[1]] = r[2]
    if r[0] == "gc":
        gcNames[r[1]] = sorted(set(r[1:]))
script = collections.defaultdict(list)
for r in rows("Scripts.txt"):
    script[r[1]].append(span(r[0]))
scx = collections.defaultdict(list)
explicit = []
for r in rows("ScriptExtensions.txt"):
    explicit.append(span(r[0]))
    for s in r[1].split():
        scx[short[s]].append(span(r[0]))
special = set()
for lo, hi in explicit:
    special.update(range(lo, hi + 1))
def points(ranges):
    return {c for lo, hi in ranges for c in range(lo, hi + 1)}

fold = {}
for r in rows("CaseFolding.txt"):
    if r[1] in "CS":
        fold[int(r[0], 16)] = int(r[2], 16)
special_upper = {}
legacy = {}
# A character whose full upper case has more than one character is its own canonical form.
multi = set()
for r in rows("SpecialCasing.txt"):
    if len(r) == 5 and r[4] == "" and len(r[3].split()) > 1:
        multi.add(int(r[0], 16))
for cp, up in upper.items():
    if cp > 0xFFFF or cp in multi or (cp >= 128 and up < 128):
        continue
    legacy[cp] = up

def runs(m):
    """Runs of equal difference and step, as start (from the last start), count, step, difference (zigzag)."""
    out, at = "", 0
    keys = sorted(m)
    i = 0
    while i < len(keys):
        k = keys[i]
        delta = m[k] - k
        step = 1
        n = 1
        if i + 1 < len(keys) and m[keys[i + 1]] - keys[i + 1] == delta and keys[i + 1] - k <= 2:
            step = keys[i + 1] - k
            while i + n < len(keys) and keys[i + n] == k + n * step and m[keys[i + n]] - keys[i + n] == delta:
                n += 1
        out += digits(k - at) + digits(n) + digits(step) + digits(delta * 2 if delta >= 0 else -delta * 2 - 1)
        at = k
        i += n
    return out

out = []
def emit(names, data, one=False):
    out.append("        " + " => { return D; }\n        ".join(f'"{n}"' for n in names) + " => { return D; }\n")
    chunks = [data[i:i + 110] for i in range(0, len(data), 110)] or [""]
    lit = (" +\n                ").join(f'"{c}"' for c in chunks)
    out[-1] = out[-1].replace("D;", lit + ";")

def table(doc, name, entries):
    out.append(f"\n{doc}\npub func {name}(name: string): string {{\n    match (name) {{\n")
    for names, data in entries:
        emit(names[:1], data)
    out.append('        _ => { return ""; }\n    }\n}\n')

def canonical(doc, name, entries):
    out.append(f"\n{doc}\npub func {name}(name: string): string {{\n    match (name) {{\n")
    for names, _ in entries:
        for n in names[1:]:
            if n != names[0]:
                out.append(f'        "{n}" => {{ return "{names[0]}"; }}\n')
    out.append("        _ => { return name; }\n    }\n}\n")

# The short name first.
cats = [([k] + [n for n in gcNames[k] if n != k], encode(v)) for k, v in sorted(gc.items())]
canonical("## The short name of a general category.", "categoryName",
    [([k] + [n for n in v if n != k], "") for k, v in sorted(gcNames.items())])
table("## A general category by its short name, without the groups (L, LC, M, N, P, S, Z, C).", "categoryData", cats)
scripts = [([k] + [n for n in aliases[k] if n != k], encode(v)) for k, v in sorted(script.items())]
canonical("## The long name of a script.", "scriptName", scripts)
table("## A script by its long name.", "scriptData", scripts)
ext = []
for k, v in sorted(script.items()):
    want = (points(v) - special) | points(scx[k])
    if want != points(v):
        ext.append(([k], encode([(c, c) for c in want])))
table('## The Script_Extensions of a script, where they are not the same as the script; else "".', "scriptExtensionData", ext)
abbreviations = {"ASCII_Hex_Digit": "AHex", "Alphabetic": "Alpha", "Bidi_Control": "Bidi_C", "Bidi_Mirrored": "Bidi_M",
    "Case_Ignorable": "CI", "Changes_When_Casefolded": "CWCF", "Changes_When_Casemapped": "CWCM",
    "Changes_When_Lowercased": "CWL", "Changes_When_NFKC_Casefolded": "CWKCF", "Changes_When_Titlecased": "CWT",
    "Changes_When_Uppercased": "CWU", "Default_Ignorable_Code_Point": "DI", "Deprecated": "Dep", "Diacritic": "Dia",
    "Emoji_Component": "EComp", "Emoji_Modifier": "EMod", "Emoji_Modifier_Base": "EBase", "Emoji_Presentation": "EPres",
    "Extended_Pictographic": "ExtPict", "Extender": "Ext", "Grapheme_Base": "Gr_Base", "Grapheme_Extend": "Gr_Ext",
    "Hex_Digit": "Hex", "IDS_Binary_Operator": "IDSB", "IDS_Trinary_Operator": "IDST", "ID_Continue": "IDC", "ID_Start": "IDS",
    "Ideographic": "Ideo", "Join_Control": "Join_C", "Logical_Order_Exception": "LOE", "Lowercase": "Lower",
    "Noncharacter_Code_Point": "NChar", "Pattern_Syntax": "Pat_Syn", "Pattern_White_Space": "Pat_WS", "Quotation_Mark": "QMark",
    "Regional_Indicator": "RI", "Sentence_Terminal": "STerm", "Soft_Dotted": "SD", "Terminal_Punctuation": "Term",
    "Unified_Ideograph": "UIdeo", "Uppercase": "Upper", "Variation_Selector": "VS", "White_Space": "space",
    "XID_Continue": "XIDC", "XID_Start": "XIDS"}
binaries = [([k] + ([abbreviations[k]] if k in abbreviations else []), encode(v)) for k, v in sorted(binary.items())]
missing = [w for w in WANTED if w not in binary and w not in ("Any", "ASCII", "Assigned")]
assert not missing, missing
canonical("## The long name of a binary property.", "binaryName", binaries)
table("## A binary property by its long name, without Any, ASCII and Assigned.", "binaryData", binaries)
def constant(doc, name, data):
    chunks = [data[i:i + 110] for i in range(0, len(data), 110)]
    out.append(f"\n{doc}\npub func {name}(): string {{\n    return " + " +\n        ".join(f'"{c}"' for c in chunks) + ";\n}\n")
constant("## Simple case folding: runs of start, count, step, difference.", "foldingData", runs(fold))
constant("## The upper case that a pattern without `u` or `v` compares by: likewise.", "upperData", runs(legacy))

text = """@mode(host.native)

# Generated by tooling/gen_unicode.py from the Unicode Character Database 17.0; do not edit. Copyright (c) 1991-2025 Unicode, Inc.
# (Unicode License V3). `fezzik.js.regexp_unicode` reads it.
#
# A set is a string of numbers: the start of each range as its distance from the last end, then its end as its distance
# from the start. A number is written in digits of 5 bits, the lowest first, each as the character digit + 35, plus 32 when more follow, and `~`
# instead of a backslash.
""" + "".join(out)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "regexp_unicode_data.lphc"), "w").write(text)
