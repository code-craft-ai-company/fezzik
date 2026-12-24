#!/usr/bin/env python3
"""native_test.py <package> [name part] — builds a package's tests as one native program and runs it.

A test file (tests/*_test.lpscr) is a script, which Loup's test runner always interprets. Here each becomes a module of a small
program whose main calls every test_* function (those whose name holds the name part) and catches what it throws. Exit 0: all passed;
1: a test failed; 2: the program did not build, or it died.

The compiler is $LOUP, else the bootstrap compiler. With --own it is Loup's own `loup` ($LOUP_OWN, else ../loup-toolchain/bin/loup),
the one that Fezzik ships with: it alone lowers sockets. A package must pass with both. --libos is --own on Loup's own system layer
(Linux), which alone lowers runtime.entropy() and io.fs handles: engine and app need it.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    words = [a for a in sys.argv[1:] if not a.startswith("--")]
    libos = "--libos" in sys.argv
    own = libos or "--own" in sys.argv
    pkg = words[0]
    part = words[1] if len(words) > 1 else ""
    loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
    compiler = os.environ.get("LOUP", str(loup / "target/release/loup-bootstrap"))
    if own:
        compiler = os.environ.get("LOUP_OWN", str(ROOT.parent / "loup-toolchain/bin/loup"))
    bootstrap = pathlib.Path(compiler).name.startswith("loup-bootstrap")
    tests = ROOT / "packages/fezzik" / pkg / "tests"
    work = ROOT / "build" / ("libos" if libos else "own" if own else "native") / pkg
    src = work / "src"
    shutil.rmtree(src, ignore_errors=True)
    src.mkdir(parents=True)
    imports, calls = [], []
    for f in sorted(tests.iterdir()):
        if f.is_file() and f.name.endswith("_test.lpscr"):
            text = re.sub(r"@mode\(host\.scripted\)", "@mode(host.native)", f.read_text(), count=1)
            module = f.name[: -len(".lpscr")]
            names = [n for n in re.findall(r"^(?:safe )?func (test_\w+)\(\)", text, re.M) if part in n]
            text = re.sub(r"^(safe )?func (test_\w+)\(\)", r"pub \1func \2()", text, flags=re.M)
            (src / (module + ".lphc")).write_text(text)
            if names:
                imports.append("from %s import (%s);" % (module, ", ".join("%s as %s_%s" % (n, module, n) for n in names)))
                calls += [(module, n) for n in names]
        elif f.is_file() and f.suffix in (".loup", ".lphc"):
            shutil.copy(f, src / f.name)
        elif f.is_dir() and f.name != "native":
            os.symlink(f, src / f.name)
    if not calls:
        sys.exit("no tests in %s" % tests)
    body = "\n".join(
        "    try {\n        %s_%s();\n        println(\"  ok    %s::%s\");\n    } catch (BaseException as e) {\n"
        "        println(\"  FAIL  %s::%s: \" + e.message);\n        failed = failed + 1;\n    }" % ((m, n) * 3) for m, n in calls)
    (src / "main.lphc").write_text(
        "@mode(host.native)\n\n%s\n\nsafe func main(): int {\n    var failed = 0;\n%s\n"
        "    println(\"Tests: %d total, \" + failed.to_string() + \" failed (native)\");\n"
        "    return if (failed == 0) { 0 } else { 1 };\n}\n" % ("\n".join(imports), body, len(calls)))
    (work / "tests.lppkg").write_text(
        'name = "fezzik-tests"\nversion = "0.1.0"\n[build]\nentry = "src/main.lphc"\nmode = "host.native"\ndelivery = "native"\n')
    env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
    env.setdefault("LOUP_NATIVE_LTO", "off")
    env.setdefault("LOUP_NATIVE_CODEGEN_UNITS", "2")
    env.setdefault("LOUP_BUILD_ENTRY_ONLY", "1")
    exe = work / "tests"
    exe.unlink(missing_ok=True)
    if bootstrap:
        command = [compiler, "build", "--target", "native", "--backend", "llvm", "-o", str(exe)]
    else:
        command = [compiler, "build", ".", "-o", str(exe)] + (["--runtime", "libos"] if libos else [])
        env["PATH"] = str(pathlib.Path(compiler).parent) + os.pathsep + env["PATH"]
    built = subprocess.run(command, cwd=work, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if built.returncode != 0 or not exe.exists():
        lines = built.stdout.splitlines()
        print("\n".join(x for x in lines if x.startswith("error"))[:6000])
        print(built.stdout[-4000:])
        print("Tests: %s did not build natively" % pkg)
        sys.exit(2)
    done = subprocess.run([str(exe)], cwd=ROOT)
    if done.returncode not in (0, 1):
        print("Tests: the native program of %s died with %d" % (pkg, done.returncode))
        sys.exit(2)
    sys.exit(done.returncode)


main()
