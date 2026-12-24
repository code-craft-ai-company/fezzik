#!/usr/bin/env python3
"""speed.py [--own] [--keep] [name part] — how fast the engine runs a set of small programs (speed/speed.js), about a second for each.

Builds tools/speed as one native program (--own: with Loup's own `loup`, as tools/native_test.py does) and prints the best time of each.
"""
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def main():
    words = [a for a in sys.argv[1:] if not a.startswith("--")]
    own = "--own" in sys.argv
    loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
    work = pathlib.Path(os.environ.get("FEZZIK_SPEED", ROOT / "build/speed")) / ("own" if own else "bootstrap")
    exe = work / "run"
    if "--keep" not in sys.argv or not exe.exists():
        shutil.rmtree(work / "src", ignore_errors=True)
        shutil.copytree(HERE / "speed", work, dirs_exist_ok=True)
        env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
        env.setdefault("LOUP_BUILD_ENTRY_ONLY", "1")
        if own:
            compiler = os.environ.get("LOUP_OWN", str(ROOT.parent / "loup-toolchain/bin/loup"))
            env["PATH"] = str(pathlib.Path(compiler).parent) + os.pathsep + env["PATH"]
            command = [compiler, "build", ".", "-o", str(exe)]
        else:
            command = [str(loup / "target/release/loup-bootstrap"), "build", "--target", "native", "--backend", "llvm", "-o", str(exe)]
        done = subprocess.run(command, cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if done.returncode != 0:
            sys.exit("\n".join(l[:700] for l in done.stdout.splitlines() if "error" in l or "failed" in l) + "\nThe program did not build")
    (work / "part.txt").write_text((words[0] if words else "") + "\n")
    sys.exit(subprocess.run([str(exe)], cwd=work).returncode)


main()
