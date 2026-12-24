#!/usr/bin/env python3
"""gen_webp_tables.py <src of the crate image-webp>: writes ../webp_tables.lphc, the tables of RFC 6386 and RFC 9649."""
import os
import re
import sys

def table(name, file, count):
    with open(os.path.join(sys.argv[1], file)) as f:
        text = f.read()
    text = text[re.search(r"const %s: [^=]*=" % name, text).end():]
    text = re.sub(r"//.*", "", text[:text.index("];")])
    out = [int(x) for x in re.findall(r"-?\d+", text)]
    assert len(out) == count, (name, len(out))
    return out

def numbers(xs):
    lines, line = [], ""
    for x in xs:
        if len(line) + len(str(x)) > 120:
            lines.append(line.rstrip())
            line = ""
        line += str(x) + ", "
    lines.append(line.rstrip(" ,"))
    return "\n        ".join(lines)

parts = ["@mode(host.native)\n\n# Made by tooling/gen_webp_tables.py: the tables of RFC 6386 (VP8) and RFC 9649 (lossless WebP), read from the crate\n"
         "# image-webp 0.2.4 (MIT or Apache-2.0)."]
def add(name, doc, xs):
    parts.append("## %s\npub func %s(): list[int] {\n    return [\n        %s];\n}" % (doc, name, numbers(xs)))
add("vp8ModeProbs", "Key frames' probabilities of the 4x4 modes: by the mode above, the mode to the left, 9 each.",
    table("KEYFRAME_BPRED_MODE_PROBS", "vp8.rs", 900))
add("vp8UpdateProbs", "How likely each coefficient probability is updated: by kind of block, band and context, 11 each.",
    table("COEFF_UPDATE_PROBS", "vp8.rs", 1056))
add("vp8CoefProbs", "The coefficient probabilities at the start, in the same order.", table("COEFF_PROBS", "vp8.rs", 1056))
add("vp8DcSteps", "Quantizer steps by index.", table("DC_QUANT", "vp8.rs", 128))
add("vp8AcSteps", "Quantizer steps by index.", table("AC_QUANT", "vp8.rs", 128))
near = table("DISTANCE_MAP", "lossless.rs", 240)
add("webpNear", "The 120 short distances: rows up * 32 + 8 + columns to the left.",
    [near[i + 1] * 32 + 8 + near[i] for i in range(0, 240, 2)])
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "webp_tables.lphc"), "w") as f:
    f.write("\n\n".join(parts) + "\n")
