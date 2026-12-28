#!/usr/bin/env python3
"""conformance.py [--keep] [--failures] [directory] [name part] — runs LibJS's own test files with fezzik.js, in one native program.

The directory is Ladybird's Tests/LibJS/Runtime (default: ../ladybirdbrowser/ladybird beside this repository). Every file gets a realm of
its own, 20 million calls and turns of loops, and ten seconds. When the program dies, it is started again at the next file, and the file counts as dead.
A file whose only failures are other words in the message of the right error counts apart.
--keep uses the program of the last time; --failures prints each failed test. The compiler is $LOUP, as for tools/native_test.py.
"""
import collections
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def build(work, exe):
    loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
    compiler = os.environ.get("LOUP", str(loup / "target/release/loup-bootstrap"))
    env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
    env.setdefault("LOUP_NATIVE_LTO", "off")
    shutil.rmtree(work / "src", ignore_errors=True)
    shutil.copytree(HERE / "conformance", work, dirs_exist_ok=True)
    done = subprocess.run([compiler, "build", "--target", "native", "--backend", "llvm", "-o", str(exe)], cwd=work, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if done.returncode != 0:
        sys.exit("\n".join(l[:600] for l in done.stdout.splitlines() if "error" in l) + "\nThe runner did not build")


def main():
    words = [a for a in sys.argv[1:] if not a.startswith("--")]
    tests = pathlib.Path(words[0] if words else ROOT.parent / "ladybirdbrowser/ladybird/Tests/LibJS/Runtime").resolve()
    part = words[1] if len(words) > 1 else ""
    work = pathlib.Path(os.environ.get("FEZZIK_CONFORMANCE", ROOT / "build/conformance"))
    work.mkdir(parents=True, exist_ok=True)
    exe = work / "run"
    if "--keep" not in sys.argv or not exe.exists():
        build(work, exe)
    files = sorted(str(p.relative_to(tests)) for p in tests.rglob("*.js") if p.name != "test-common.js" and part in str(p.relative_to(tests)))
    left, log, dead = files, [], []
    while left:
        (work / "list.txt").write_text("\n".join([str(tests)] + left) + "\n")
        done = subprocess.run([str(exe)], cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        lines = done.stdout.splitlines()
        log += lines
        if lines and lines[-1] == "END":
            break
        begun = [l[6:] for l in lines if l.startswith("BEGIN ")]
        if not begun:
            sys.exit("The runner died at once:\n" + done.stdout[-2000:])
        dead.append(begun[-1])
        log.append("DEAD %s %d" % (begun[-1], done.returncode))
        left = left[left.index(begun[-1]) + 1:]
    (work / "log.txt").write_text("\n".join(log) + "\n")
    good = worded = bad = passed = failed = skipped = 0
    folders = collections.Counter()
    name, why = "", []
    for l in log:
        if l.startswith("BEGIN "):
            name, why = l[6:], []
        elif l.startswith("FAIL "):
            why.append(l)
        elif l.startswith("STALE "):
            print(l + " in " + name)    # see held.py
        elif l.startswith("FILE "):
            p, f, s = map(int, l.split()[-4:-1])
            passed, failed, skipped = passed + p, failed + f, skipped + s
            if f and all("expected error message to" in w for w in why):
                worded += 1
                if "--failures" in sys.argv:
                    print("WORDS " + name + "\n" + "\n".join("    " + w[:300] for w in why))
            elif f:
                bad += 1
                folders["/".join(name.split("/")[:2]) if "/" in name else "."] += 1
                print("FAIL %s: %d of %d" % (name, f, p + f))
                if "--failures" in sys.argv:
                    print("\n".join("    " + w[:300] for w in why))
            else:
                good += 1
    for d in dead:
        print("DEAD " + d)
    print("\nFiles with failures by folder: " + ", ".join("%s %d" % x for x in folders.most_common()))
    print("Files: %d passed, %d differ only in the words of messages, %d failed, %d died. Tests: %d passed, %d failed, %d skipped."
          % (good, worded, bad, len(dead), passed, failed, skipped))


main()
