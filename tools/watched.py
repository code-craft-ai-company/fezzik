#!/usr/bin/env python3
"""watched.py: names every method of `Embedder` that `WatchedEmbedder` does not pass on. Exit 1 if there is one.

A forgotten one would silently answer with the default of `Embedder` and never reach the application.
"""
import pathlib
import re
import sys

ENGINE = pathlib.Path(__file__).resolve().parent.parent / "packages/fezzik/engine"


def methods(file, name):
    """The class's methods, each with its text."""
    body = re.search(r"^pub class %s\b.*?^}" % name, (ENGINE / file).read_text(), re.M | re.S)[0]
    parts = re.split(r"^    (?=pub (?:\w+ )*func \w+\()", body, flags=re.M)[1:]
    return {re.search(r"func (\w+)", p)[1]: p for p in parts}


wanted = methods("embed.lphc", "Embedder")
there = methods("watched.lphc", "WatchedEmbedder")
bad = [n for n in wanted if n != "constructor" and not re.search(r"\b(self\.own|r)\.%s\(" % n, there.get(n, ""))]
for n in bad:
    print("WatchedEmbedder does not pass on " + n)
if len(wanted) < 40:
    bad.append("")
    print("only %d methods of Embedder found" % len(wanted))
sys.exit(1 if bad else 0)
