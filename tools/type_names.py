#!/usr/bin/env python3
"""type_names.py: names every class, struct, enum and interface that stands in more than one module. Exit 1 if there is one that APART does not allow.

A native build finds what to release in a struct by the type's name alone, so two types of one name can free each other's lists too early
(docs/loup-findings/same_type_name.lphc).
"""
import collections
import pathlib
import re
import sys

# Names that may stand twice, with their modules: no program holds more than one of these.
APART = {"SystemEntropy": {"packages/fezzik/net/host_posix.lphc", "packages/fezzik/net/host_windows.lphc"}}
# A text over several lines may hold a program in another language, whose classes are not types of Loup.
TEXT = re.compile(r'"""[\s\S]*?"""')
ROOT = pathlib.Path(__file__).resolve().parent.parent
seen = collections.defaultdict(set)
for top in ("packages", "app/src"):
    for f in (ROOT / top).rglob("*.lphc"):
        if "tests" in f.parts or "tools" in f.parts or any(p.startswith(".") for p in f.relative_to(ROOT).parts):
            continue
        for kind, name in re.findall(r"^(?:pub )?(?:final |abstract |shared )*(class|struct|enum|interface) (\w+)", TEXT.sub("", f.read_text()), re.M):
            seen[name].add((str(f.relative_to(ROOT)), kind))
bad = {n: s for n, s in seen.items() if len(s) > 1 and not {f for f, _ in s} <= APART.get(n, set())}
for n, s in sorted(bad.items()):
    print(n + ": " + ", ".join("%s (%s)" % x for x in sorted(s)))
sys.exit(1 if bad else 0)
