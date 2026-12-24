#!/usr/bin/env python3
"""native_test.py <package> [name part] — builds a package's tests as one native program and runs it.

A test file (tests/*_test.lpscr) is a script, which Loup's test runner always interprets. Here each becomes a module of a small
program whose main calls every test_* function (those whose name holds the name part) and catches what it throws. Exit 0: all passed;
1: a test failed; 2: the program did not build, or it died.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    pkg = sys.argv[1]
    part = sys.argv[2] if len(sys.argv) > 2 else ""
    loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
    compiler = os.environ.get("LOUP", str(loup / "target/release/loup-bootstrap"))
    tests = ROOT / "packages/fezzik" / pkg / "tests"
    work = ROOT / "build/native" / pkg
    src = work / "src"
    shutil.rmtree(src, ignore_errors=True)
    src.mkdir(parents=True)
    imports, calls = [], []
    for f in sorted(tests.iterdir()):
        if f.is_file() and f.name.endswith("_test.lpscr"):
            text = re.sub(r"@mode\(host\.scripted\)", "@mode(host.dual)", f.read_text(), count=1)
            module = f.name[: -len(".lpscr")]
            names = [n for n in re.findall(r"^(?:safe )?func (test_\w+)\(\)", text, re.M) if part in n]
            text = re.sub(r"^(safe )?func (test_\w+)\(\)", r"pub \1func \2()", text, flags=re.M)
            (src / (module + ".loup")).write_text(text)
            if names:
                imports.append("from %s import (%s);" % (module, ", ".join("%s as %s_%s" % (n, module, n) for n in names)))
                calls += [(module, n) for n in names]
        elif f.is_file() and f.suffix == ".loup":
            shutil.copy(f, src / f.name)
        elif f.is_dir() and f.name != "native":
            os.symlink(f, src / f.name)
    if not calls:
        sys.exit("no tests in %s" % tests)
    body = "\n".join(
        "    try {\n        %s_%s();\n        println(\"  ok    %s::%s\");\n    } catch (BaseException as e) {\n"
        "        println(\"  FAIL  %s::%s: \" + e.message);\n        failed = failed + 1;\n    }" % ((m, n) * 3) for m, n in calls)
    (src / "main.loup").write_text(
        "@mode(host.dual)\n\n%s\n\nsafe func main(): int {\n    var failed = 0;\n%s\n"
        "    println(\"Tests: %d total, \" + failed.to_string() + \" failed (native)\");\n"
        "    return if (failed == 0) { 0 } else { 1 };\n}\n" % ("\n".join(imports), body, len(calls)))
    (work / "tests.lppkg").write_text(
        'name = "fezzik-tests"\nversion = "0.1.0"\n[build]\nentry = "src/main.loup"\nmode = "host.dual"\ndelivery = "native"\n')
    env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
    env.setdefault("LOUP_NATIVE_LTO", "off")
    env.setdefault("LOUP_NATIVE_CODEGEN_UNITS", "2")
    env.setdefault("LOUP_BUILD_ENTRY_ONLY", "1")
    exe = work / "tests"
    exe.unlink(missing_ok=True)
    built = subprocess.run([compiler, "build", "--target", "native", "--backend", "llvm", "-o", str(exe)], cwd=work, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if built.returncode != 0 or not exe.exists():
        print(built.stdout[-4000:])
        print("Tests: %s did not build natively" % pkg)
        sys.exit(2)
    done = subprocess.run([str(exe)], cwd=ROOT)
    if done.returncode not in (0, 1):
        print("Tests: the native program of %s died with %d" % (pkg, done.returncode))
        sys.exit(2)
    sys.exit(done.returncode)


main()
