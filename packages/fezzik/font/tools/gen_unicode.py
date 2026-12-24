#!/usr/bin/env python3
"""Writes ../unicode_data.lphc from the Unicode Character Database.

Usage: gen_unicode.py UCD_DIR, a directory with these files of https://www.unicode.org/Public/17.0.0/ucd/ (flat):
UnicodeData, LineBreak, Scripts, BidiBrackets, EastAsianWidth, ArabicShaping, BidiMirroring, IndicSyllabicCategory,
IndicPositionalCategory, DerivedCoreProperties, CompositionExclusions, GraphemeBreakProperty, WordBreakProperty,
emoji-data, DerivedBidiClass (.txt).

A character's property word is found in three steps: block number of cp / 128, value number in the block, the word.
Numbers are base 64, the digit d as the character 48 + d.
"""
import os, sys

SRC = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "unicode_data.lphc")
N = 0x110000

GC = "Cn Lu Ll Lt Lm Lo Mn Mc Me Nd Nl No Pc Pd Ps Pe Pi Pf Po Sm Sc Sk So Zs Zl Zp Cc Cf Cs Co".split()
LB = ("AL HL BK CR LF NL SP ZW WJ GL CM ZWJ BA HY HH BB B2 CB CL CP EX IN NS OP QU IS NU PO PR SY AP AK AS VF VI "
      "EB EM H2 H3 ID JL JV JT RI").split()
GB = "Other CR LF Control Extend ZWJ Regional_Indicator Prepend SpacingMark L V T LV LVT".split()
WB = ("Other CR LF Newline Extend ZWJ Format Regional_Indicator Katakana Hebrew_Letter ALetter Single_Quote Double_Quote "
      "MidNumLet MidLetter MidNum Numeric ExtendNumLet WSegSpace").split()
BC = "L R AL EN ES ET AN CS NSM BN B S WS ON LRE LRO RLE RLO PDF LRI RLI FSI PDI".split()
LONG_BC = {"Left_To_Right": "L", "Right_To_Left": "R", "Arabic_Letter": "AL", "European_Terminator": "ET"}
JT = "U L R D C T".split()
INCB = ["None", "Linker", "Consonant", "Extend"]
INSC = ("Other Bindu Visarga Avagraha Nukta Virama Pure_Killer Reordering_Killer Invisible_Stacker Vowel_Independent "
        "Vowel_Dependent Vowel Consonant_Placeholder Consonant Consonant_Dead Consonant_With_Stacker "
        "Consonant_Prefixed Consonant_Preceding_Repha Consonant_Initial_Postfixed Consonant_Succeeding_Repha "
        "Consonant_Subjoined Consonant_Medial Consonant_Final Consonant_Head_Letter Modifying_Letter Tone_Letter "
        "Tone_Mark Gemination_Mark Cantillation_Mark Register_Shifter Syllable_Modifier Consonant_Killer Non_Joiner "
        "Joiner Number_Joiner Number Brahmi_Joining_Number Consonant_Repha").split()
INPC = ("NA Right Left Visual_Order_Left Left_And_Right Top Bottom Top_And_Bottom Top_And_Right Top_And_Left "
        "Top_And_Left_And_Right Bottom_And_Right Bottom_And_Left Top_And_Bottom_And_Right Top_And_Bottom_And_Left "
        "Overstruck").split()

# Script name, OpenType tag. Scripts not here get the number of Unknown, "DFLT"; the first four are special.
SCRIPTS = """Unknown DFLT|Common DFLT|Inherited DFLT|Latin latn|Greek grek|Cyrillic cyrl|Armenian armn|Hebrew hebr|Arabic arab
Syriac syrc|Thaana thaa|Nko nko |Samaritan samr|Mandaic mand|Devanagari dev2|Bengali bng2|Gurmukhi gur2|Gujarati gjr2
Oriya ory2|Tamil tml2|Telugu tel2|Kannada knd2|Malayalam mlm2|Sinhala sinh|Thai thai|Lao lao |Tibetan tibt|Myanmar mym2
Georgian geor|Hangul hang|Ethiopic ethi|Cherokee cher|Canadian_Aboriginal cans|Ogham ogam|Runic runr|Tagalog tglg
Hanunoo hano|Buhid buhd|Tagbanwa tagb|Khmer khmr|Mongolian mong|Limbu limb|Tai_Le tale|New_Tai_Lue talu|Buginese bugi
Tai_Tham lana|Balinese bali|Sundanese sund|Batak batk|Lepcha lepc|Ol_Chiki olck|Vedic DFLT|Braille brai|Coptic copt
Glagolitic glag|Tifinagh tfng|Han hani|Hiragana kana|Katakana kana|Bopomofo bopo|Yi yi  |Lisu lisu|Vai vai |Bamum bamu
Syloti_Nagri sylo|Phags_Pa phag|Saurashtra saur|Kayah_Li kali|Rejang rjng|Javanese java|Cham cham|Tai_Viet tavt
Meetei_Mayek mtei|Gothic goth|Old_Italic ital|Deseret dsrt|Shavian shaw|Osmanya osma|Osage osge|Adlam adlm|Chakma cakm
Brahmi brah|Kaithi kthi|Sharada shrd|Khojki khoj|Khudawadi sind|Grantha gran|Newa newa|Tirhuta tirh|Siddham sidd|Modi modi
Takri takr|Ahom ahom|Dogra dogr|Warang_Citi wara|Zanabazar_Square zanb|Soyombo soyo|Bhaiksuki bhks|Marchen marc
Masaram_Gondi gonm|Gunjala_Gondi gong|Makasar maka|Miao plrd|Tangut tang|Nushu nshu|Duployan dupl|Hanifi_Rohingya rohg
Mende_Kikakui mend|Cuneiform xsux|Egyptian_Hieroglyphs egyp|Linear_A lina|Linear_B linb|Cypriot cprt|Imperial_Aramaic armi
Phoenician phnx|Old_South_Arabian sarb|Avestan avst|Manichaean mani|Psalter_Pahlavi phlp|Old_Turkic orkh|Sogdian sogd
Nyiakeng_Puachue_Hmong hmnp|Wancho wcho|Pahawh_Hmong hmng|Mro mroo|Bassa_Vah bass|Medefaidrin medf|Dives_Akuru diak
Kawi kawi|Nandinagari nand|Tulu_Tigalari tutg|Khitan_Small_Script kits|Yezidi yezi|Old_Permic perm|Caucasian_Albanian aghb
Elbasan elba|Vithkuqi vith|Todhri todr|Garay gara|Ol_Onal onao|Sunuwar sunu|Toto toto|Nag_Mundari nagm|Gurung_Khema gukh
Kirat_Rai krai|Signwriting sgnw|Multani mult|Mahajani mahj|Pau_Cin_Hau pauc|Sora_Sompeng sora|Kharoshthi khar"""
SCRIPTS = [s.rsplit(" ", 1) if not s.endswith(" ") else [s.split(" ")[0], s[s.index(" ") + 1:]]
           for line in SCRIPTS.split("\n") for s in line.split("|")]


def lines(name, missing=False):
    for line in open(os.path.join(SRC, name + ".txt"), encoding="utf-8"):
        if missing and line.startswith("# @missing:"):
            line = line[11:]
        line = line.split("#")[0].strip()
        if line:
            yield [f.strip() for f in line.split(";")]


def span(s):
    a, _, b = s.partition("..")
    return range(int(a, 16), int(b or a, 16) + 1)


def table(name, index, default, column=1, skip=None):
    t = [default] * N
    for f in lines(name):
        if len(f) > column and f[column] in index:
            for c in span(f[0]):
                t[c] = index[f[column]]
    return t


def numbered(xs):
    return {x: i for i, x in enumerate(xs)}


gc = [0] * N
ccc = [0] * N
decomposed = {}
first = None
for f in lines("UnicodeData"):
    c = int(f[0], 16)
    if f[1].endswith("First>"):
        first = c
        continue
    for k in range(first if first is not None else c, c + 1):
        gc[k] = GC.index(f[2])
        ccc[k] = int(f[3])
    first = None
    if f[5] and not f[5].startswith("<"):
        decomposed[c] = [int(x, 16) for x in f[5].split()]

raw_lb = ["XX"] * N
for f in lines("LineBreak", True):
    for c in span(f[0]):
        raw_lb[c] = f[1]
script_index = {n: i for i, (n, _) in enumerate(SCRIPTS)}
script = [0] * N
unlisted = set()
for f in lines("Scripts"):
    if f[1] not in script_index:
        unlisted.add(f[1])
    for c in span(f[0]):
        script[c] = script_index.get(f[1], 0)
eaw = ["N"] * N
for f in lines("EastAsianWidth"):
    for c in span(f[0]):
        eaw[c] = f[1]
bidi = [0] * N
for only_missing in (True, False):
    for line in open(os.path.join(SRC, "DerivedBidiClass.txt"), encoding="utf-8"):
        is_missing = line.startswith("# @missing:")
        if is_missing != only_missing:
            continue
        line = (line[11:] if is_missing else line).split("#")[0].strip()
        if line:
            r, v = [x.strip() for x in line.split(";")]
            for c in span(r):
                bidi[c] = BC.index(LONG_BC.get(v, v))
gb = table("GraphemeBreakProperty", numbered(GB), 0)
wb = table("WordBreakProperty", numbered(WB), 0)
pict = table("emoji-data", {"Extended_Pictographic": 1}, 0)
pres = table("emoji-data", {"Emoji_Presentation": 1}, 0)
ignorable = table("DerivedCoreProperties", {"Default_Ignorable_Code_Point": 1}, 0)
incb = [0] * N
for f in lines("DerivedCoreProperties"):
    if f[1] == "InCB":
        for c in span(f[0]):
            incb[c] = INCB.index(f[2])
insc = table("IndicSyllabicCategory", numbered(INSC), 0)
inpc = table("IndicPositionalCategory", numbered(INPC), 0)
joining = [None] * N
for f in lines("ArabicShaping"):
    joining[int(f[0], 16)] = JT.index(f[2])

words = [0] * N
for c in range(N):
    g = GC[gc[c]]
    l = raw_lb[c]
    if l in ("AI", "SG", "XX"):
        l = "AL"
    elif l == "SA":
        l = "CM" if g in ("Mn", "Mc") else "AL"
    elif l == "CJ":
        l = "NS"
    j = joining[c]
    if j is None:
        j = 5 if g in ("Mn", "Me", "Cf") else 0
    words[c] = (gc[c] | script[c] << 5 | LB.index(l) << 13 | (eaw[c] in "FWH") << 19 | gb[c] << 20 | wb[c] << 24
                | pict[c] << 29 | incb[c] << 30 | bidi[c] << 32 | j << 37 | ccc[c] << 40 | ignorable[c] << 48
                | pres[c] << 49 | (eaw[c] in "FW") << 50 | insc[c] << 51 | inpc[c] << 57)


def digits(v, n):
    s = ""
    for _ in range(n):
        s = chr(48 + (v & 63)) + s
        v >>= 6
    assert v == 0
    return s


def literal(s):
    return '"' + s.replace("\\", "\\\\") + '"'


values = {}
blocks = {}
stage1 = []


def block(b):
    key = tuple(values.setdefault(w, len(values)) for w in words[b * 128:b * 128 + 128])
    return blocks.setdefault(key, len(blocks))


# Blocks 0 .. 1599 (to U+31FFF), then 32 of U+E0000 .. U+E0FFF, unassigned, private use.
for b in list(range(1600)) + list(range(0xE0000 >> 7, 0xE1000 >> 7)) + [0x40000 >> 7, 0xF0000 >> 7]:
    stage1.append(block(b))
assert len(values) <= 4096 and len(blocks) <= 4096
out = []


def rows(name, text, size, doc):
    out.append(f"\n## {doc}\npub func {name}(k: int): string {{\n    match (k) {{")
    for i in range(0, len(text), size):
        out.append(f"        {i // size} => {{ return {literal(text[i:i + size])}; }}")
    out.append('        _ => { return ""; }\n    }\n}')


rows("unicodeStage1", "".join(digits(x, 2) for x in stage1), 4096, "The block number of each 128 characters, 2 digits.")
rows("unicodeStage2", "".join("".join(digits(v, 2) for v in b) for b in blocks), 2048,
     "The value numbers of 8 blocks, 2 digits each.")
rows("unicodeWords", "".join(digits(w, 11) for w in values), 64 * 11, "64 property words, 11 digits each.")

mirror = {int(a, 16): int(b, 16) for a, b in lines("BidiMirroring")}
out.append("\n## Characters and their mirror images, 3 + 3 digits, sorted.")
out.append("pub const UNICODE_MIRRORS: string = " + literal("".join(digits(a, 3) + digits(mirror[a], 3)
                                                                 for a in sorted(mirror))) + ";")
brackets = {}
for a, b, t in lines("BidiBrackets"):
    brackets[int(a, 16)] = (int(b, 16), 1 if t == "o" else 2)
out.append("\n## Paired brackets: the character, 3 digits, its pair, 3, and 1 (opens) or 2 (closes), sorted.")
out.append("pub const UNICODE_BRACKETS: string = " + literal("".join(
    digits(a, 3) + digits(brackets[a][0], 3) + digits(brackets[a][1], 1) for a in sorted(brackets))) + ";")

excluded = {int(f[0], 16) for f in lines("CompositionExclusions")}
rows("unicodeDecompositions", "".join(digits(c, 3) + digits(d[0], 3) + digits(d[1] if len(d) > 1 else 0, 3)
                                      for c, d in sorted(decomposed.items())), 128 * 9,
     "128 canonical decompositions, 3 + 3 + 3 digits (second 0: a singleton), sorted.")
pairs = sorted((d[0], d[1], c) for c, d in decomposed.items()
               if len(d) == 2 and c not in excluded and ccc[c] == 0 and ccc[d[0]] == 0)
rows("unicodeCompositions", "".join(digits(a, 3) + digits(b, 3) + digits(c, 3) for a, b, c in pairs), 128 * 9,
     "128 canonical compositions, 3 + 3 + 3 digits, sorted by the first two.")

head = ["@mode(host.native)", "",
        "# Written by tools/gen_unicode.py from the Unicode Character Database 17.0.0 (Unicode License v3): do not edit.",
        "# Numbers are base 64, the digit d as the character 48 + d.", "",
        f"pub const UNICODE_DECOMPOSITIONS: int = {len(decomposed)};",
        f"pub const UNICODE_COMPOSITIONS: int = {len(pairs)};", "",
        "# The property word: general category bits 0-4, script 5-12, line break class 13-18, East Asian F W H 19,",
        "# grapheme break 20-23, word break 24-28, Extended_Pictographic 29, InCB 30-31, bidi class 32-36, joining type",
        "# 37-39, combining class 40-47, default ignorable 48, emoji presentation 49, wide 50, Indic syllabic category",
        "# 51-56, Indic positional category 57-60.", ""]
for prefix, names in (("GC", GC), ("LB", LB), ("GB", GB), ("WB", WB), ("BC", BC), ("JOIN", JT), ("INSC", INSC),
                      ("INPC", INPC), ("SCRIPT", [n for n, _ in SCRIPTS])):
    for i, n in enumerate(names):
        out_name = f"{prefix}_{n.upper()}"
        head.append(f"pub const {out_name}: int = {i};")
    head.append("")
head.append("## OpenType script tags by script number, 4 characters each.")
head.append("pub const SCRIPT_TAGS: string = " + literal("".join(t for _, t in SCRIPTS)) + ";")
assert all(len(t) == 4 for _, t in SCRIPTS)
open(OUT, "w").write("\n".join(head + out) + "\n")
print(len(values), "values", len(blocks), "blocks; scripts without a number:", sorted(unlisted))
