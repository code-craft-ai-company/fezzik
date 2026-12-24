#!/usr/bin/env python3
"""Writes the data modules of fezzik.encoding: python3 -I gen_encoding.py <directory with indexes.json and encodings.json>.

The two files are those of https://encoding.spec.whatwg.org/ (indexes.json, encodings.json).
"""
import json
import pathlib
import sys

SOURCE = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(__file__).resolve().parent.parent
HEAD = ("@mode(host.native)\n\n# Written by tooling/gen_encoding.py: do not edit. From the WHATWG Encoding Standard's data "
        "(CC BY 4.0; in source code BSD-3-Clause).\n# A row holds characters of three digits each, as fezzik.encoding.pack reads them; 0 is none.\n")


def digits(value, count):
    text = ""
    for i in reversed(range(count)):
        d = value >> (6 * i) & 63
        text += chr(d + 35 if d < 57 else d + 36)
    return text


def rows(name, doc, index, width):
    out = [f"\n## {doc}\npub func {name}(): list[string] {{", "    return ["]
    for start in range(0, len(index), width):
        part = index[start:start + width]
        while part and part[-1] is None:
            part = part[:-1]
        out.append('        "' + "".join(digits(c or 0, 3) for c in part) + '",')
    return "\n".join(out + ["    ];", "}", ""])


indexes = json.loads((SOURCE / "indexes.json").read_text())
groups = json.loads((SOURCE / "encodings.json").read_text())

(OUT / "gbk_data.lphc").write_text(
    HEAD + rows("gbkIndex", "The index gb18030, a row for each lead byte from 0x81.", indexes["gb18030"], 190)
    + "\n## The index gb18030 ranges: pointer, character, …\npub func gb18030Ranges(): list[int] {\n    return ["
    + ", ".join(f"{p}, {c}" for p, c in indexes["gb18030-ranges"]) + "];\n}\n")
(OUT / "big5_data.lphc").write_text(
    HEAD + rows("big5Index", "The index Big5, a row for each lead byte from 0x81.", indexes["big5"], 157))
(OUT / "jis_data.lphc").write_text(
    HEAD + rows("jis0208Index", "The index jis0208, in rows of 94.", indexes["jis0208"], 94)
    + rows("jis0212Index", "The index jis0212, in rows of 94.", indexes["jis0212"], 94)
    + rows("halfKatakanaIndex", "The index ISO-2022-JP katakana.", indexes["iso-2022-jp-katakana"], 94))
(OUT / "euckr_data.lphc").write_text(
    HEAD + rows("eucKrIndex", "The index EUC-KR, a row for each lead byte from 0x81.", indexes["euc-kr"], 190))

names = [e for g in groups if "single-byte" in g["heading"] for e in g["encodings"]]
text = HEAD + "\n## The characters of the bytes from 0x80 on; \"\" for what is no single-byte encoding.\n"
text += "pub func singleByteIndex(encoding: string): string {\n    match (encoding) {\n"
for e in names:
    key = "iso-8859-8" if e["name"] == "ISO-8859-8-I" else e["name"].lower()
    text += f'        "{e["name"].lower()}" => {{\n            return "' + "".join(
        digits(c or 0, 3) for c in indexes[key]) + '";\n        }\n'
(OUT / "single_byte_data.lphc").write_text(text + '        _ => { return ""; }\n    }\n}\n')

text = HEAD.rsplit("#", 1)[0]
text += "\n## The encodings: a name and its labels, each with a space before and after it.\npub func encodingLabels(): list[(string, string)] {\n    return [\n"
for g in groups:
    for e in g["encodings"]:
        text += f'        ("{e["name"].lower()}", " {" ".join(e["labels"])} "),\n'
(OUT / "labels_data.lphc").write_text(text + "    ];\n}\n")
