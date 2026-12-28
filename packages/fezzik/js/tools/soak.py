#!/usr/bin/env python3
"""soak.py [--own] [--keep] [--valgrind] [rounds] [name part] — how much memory the engine takes when it runs the same scripts for long.

Builds tools/soak as one native program (--own: with Loup's own `loup`, as tools/native_test.py does) and prints for each kind of script
how much the memory of the process grew over the rounds (default 2000) that follow a warm-up. --valgrind runs it under valgrind and
prints what was lost for good by the innermost function of this package, and every wrong read or write.
"""
import collections
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def main():
    words = [a for a in sys.argv[1:] if not a.startswith("--")]
    own = "--own" in sys.argv
    loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
    work = pathlib.Path(os.environ.get("FEZZIK_SOAK", ROOT / "build/soak")) / ("own" if own else "bootstrap")
    exe = work / "run"
    if "--keep" not in sys.argv or not exe.exists():
        shutil.rmtree(work / "src", ignore_errors=True)
        shutil.copytree(HERE / "soak", work, dirs_exist_ok=True)
        env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
        env.setdefault("LOUP_NATIVE_LTO", "off")
        env.setdefault("LOUP_BUILD_ENTRY_ONLY", "1")
        if own:
            compiler = os.environ.get("LOUP_OWN", str(ROOT.parent / "loup-toolchain/bin/loup"))
            env["PATH"] = str(pathlib.Path(compiler).parent) + os.pathsep + env["PATH"]
            command = [compiler, "build", ".", "-o", str(exe)]
        else:
            command = [str(loup / "target/release/loup-bootstrap"), "build", "--target", "native", "--backend", "llvm", "-o", str(exe)]
        done = subprocess.run(command, cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if done.returncode != 0:
            sys.exit("\n".join(l[:700] for l in done.stdout.splitlines() if "error" in l or "failed" in l) + "\nThe soak did not build")
    (work / "rounds.txt").write_text((words[0] if words else "2000") + "\n" + (words[1] if len(words) > 1 else "") + "\n")
    if "--valgrind" not in sys.argv:
        # Each part in a process of its own: a later one would take the memory that earlier ones gave back, and hide what it loses.
        rounds, part = words[0] if words else "2000", words[1] if len(words) > 1 else ""
        (work / "rounds.txt").write_text("0\n?\n")
        names = subprocess.run([str(exe)], cwd=work, stdout=subprocess.PIPE, text=True).stdout.split("\n")
        worst = 0
        for name in (n for n in names if n and part in n):
            (work / "rounds.txt").write_text(rounds + "\n" + name + "\n")
            done = subprocess.run([str(exe)], cwd=work, stdout=subprocess.PIPE, text=True, errors="replace")
            print(done.stdout.replace("END\n", ""), end="", flush=True)
            if done.returncode != 0:
                print("%s: ended with %d" % (name, done.returncode))
                worst = 1
        sys.exit(worst)
    done = subprocess.run(["valgrind", "--leak-check=full", "--show-leak-kinds=definite", "--num-callers=30", "--error-limit=no",
                           "--main-stacksize=67108864", str(exe)],
                          cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    (work / "valgrind.txt").write_text(done.stdout)
    print("\n".join(l for l in done.stdout.splitlines() if not l.startswith("==")))
    lost, wrong = collections.Counter(), collections.Counter()
    runtime = re.compile(r"^(_*loup_|malloc|calloc|realloc|mem|main|\(below)")
    for block in re.split(r"\n==\d+== \n", done.stdout):
        frames = [f for f in re.findall(r"(?:at|by) 0x[0-9A-F]+: (.+?) \(", block)]
        named = [f for f in frames if not runtime.match(f)][:2]
        m = re.search(r"([\d,]+)(?: \([\d,]+ direct, [\d,]+ indirect\))? bytes in ([\d,]+) blocks are definitely lost", block)
        if m:
            lost[" < ".join(named) or "?"] += int(m.group(1).replace(",", ""))
        elif "Invalid " in block or "uninitialised" in block:
            wrong[re.search(r"== (.*(?:Invalid|uninit).*)", block).group(1) + " in " + " < ".join(named)] += 1
    print("Lost for good, by function:")
    for name, n in lost.most_common(40):
        print("%9d  %s" % (n, name))
    print("Wrong reads and writes: %d" % sum(wrong.values()))
    for name, n in wrong.most_common(20):
        print("%5d  %s" % (n, name))


main()
