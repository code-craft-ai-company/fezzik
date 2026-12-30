#!/usr/bin/env python3
"""native_test.py <package> [name part] [--again] — builds a package's tests as one native program and runs it. With --again it
builds nothing: the program of the last build runs its tests whose names hold the name part, as often as one asks.

A test file (tests/*_test.lpscr) is a script, which Loup's test runner always interprets. Here each becomes a module of a small
program whose main calls every test_* function (those whose name holds the name part) and catches what it throws. Exit 0: all passed;
1: a test failed; 2: the program did not build, or it died.

A test file with a line "# Runs as a script only: <reason>" is left out, and the output names it. Any other that does not build is an error.

A package whose tests start this program again as a helper has `func childRole()` in a test file, which does the work of its arguments and
exits. The program runs tests only with the argument --tests, which this script gives it; without it, it calls every childRole and ends, whatever
tests were chosen. When it has more than MOST_PROCESSES at a time, all of them are ended.

The compiler is $LOUP, else the bootstrap compiler. With --own it is Loup's own `loup` ($LOUP_OWN, else ../loup-toolchain/bin/loup),
the one that Fezzik ships with: it alone lowers sockets. A package must pass with both. --libos is --own on Loup's own system layer
(Linux), which alone lowers runtime.entropy() and io.fs handles: engine and app need it.
"""
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent


def arguments(s, i):
    """The arguments of a call whose first one starts at s[i], and where the call ends."""
    args, depth, start, quoted = [], 0, i, False
    while True:
        c = s[i]
        if quoted:
            if c == "\\":
                i += 1
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return args + [s[start:i]], i + 1
            depth -= 1
        elif c == "," and depth == 0:
            args.append(s[start:i])
            start = i + 1
        i += 1


def without_expect_eq(s):
    """expectEq(a, b, why) as expect(a == b, why): expectEq writes out both sides, and for some classes of the engine no native build can (loup#587)."""
    s = s.replace("(expect, expectEq)", "(expect)").replace("(expectEq)", "(expect)")
    out, i = "", 0
    while (j := s.find("expectEq(", i)) >= 0:
        a, end = arguments(s, j + 9)
        out += s[i:j] + "expect((%s) == (%s), %s)" % (a[0].strip(), a[1].strip(), a[2].strip() if len(a) > 2 else '""')
        i = end
    return out + s[i:]


MOST_PROCESSES = 64


def session_size(number):
    """The processes of a session, but for those that are over."""
    n = 0
    for p in pathlib.Path("/proc").glob("[0-9]*/stat"):
        try:
            words = p.read_text(errors="replace").rpartition(")")[2].split()
        except OSError:
            continue
        n += words[3] == str(number) and words[0] != "Z"
    return n


def run_tests(exe, part=""):
    """Runs the tests in a session of their own, which ends with them, and at once when it grows too large. Without /proc (macOS) nothing counts."""
    signal.signal(signal.SIGTERM, lambda number, frame: sys.exit(2))
    tests = subprocess.Popen([str(exe), "--tests"] + ([part] if part else []), cwd=ROOT, start_new_session=True)
    try:
        while (code := tests.poll()) is None:
            if session_size(tests.pid) > MOST_PROCESSES:
                print("Tests: more than %d processes at a time; all are ended" % MOST_PROCESSES)
                return 2
            time.sleep(0.1)
        return code
    finally:
        try:
            os.killpg(tests.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        tests.wait()


def main():
    # These need more than 2 GB each: they wait for a place among the large builds.
    if "--again" not in sys.argv and not os.environ.get("FEZZIK_BIG_BUILD") and ({"engine", "js", "process", "app"} & set(sys.argv[1:]) or "--own" in sys.argv or "--libos" in sys.argv):
        os.execv(str(ROOT / "tools/big_build"), ["big_build", sys.executable] + sys.argv)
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
    if "--again" in sys.argv:
        if not (work / "tests").exists():
            sys.exit("%s has not been built yet" % pkg)
        code = run_tests(work / "tests", part)
        sys.exit(code if code in (0, 1) else 2)
    src = work / "src"
    shutil.rmtree(src, ignore_errors=True)
    src.mkdir(parents=True)
    imports, calls, roles = [], [], []
    for f in sorted(tests.iterdir()):
        if f.is_file() and f.name.endswith("_test.lpscr"):
            text = f.read_text()
            if said := re.search(r"^# Runs as a script only: (.+)$", text, re.M):
                print("Left out: %s: %s Run it with `loup test --file %s`." % (f.name, said.group(1), f.relative_to(ROOT)))
                continue
            text = re.sub(r"@mode\(host\.scripted\)", "@mode(host.native)", text, count=1)
            module = f.name[: -len(".lpscr")]
            names = [n for n in re.findall(r"^(?:safe )?func (test_\w+)\(\)", text, re.M) if part in n]
            if pkg == "engine" and re.search(r"^from debug\.assert import \(.*\bexpectEq\b", text, re.M):
                text = without_expect_eq(text)
            text = re.sub(r"^(safe )?func (test_\w+|childRole)\(\)", r"pub \1func \2()", text, flags=re.M)
            if re.search(r"^pub (safe )?func childRole\(\)", text, re.M):
                imports.append("from %s import (childRole as childRole_%s);" % (module, module))
                roles.append("        childRole_%s();\n" % module)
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
        "    if (\"%s\".contains(part)) {\n        total = total + 1;\n        try {\n            %s_%s();\n            println(\"  ok    %s::%s\");\n        } catch (BaseException as e) {\n"
        "            println(\"  FAIL  %s::%s: \" + e.message);\n            failed = failed + 1;\n        }\n    }" % ((n,) + (m, n) * 3) for m, n in calls)
    (src / "main.lphc").write_text(
        "@mode(host.native)\n\n%s\n\nsafe func main(): int {\n    if (!runtime.args().contains(\"--tests\")) {\n%s"
        "        println(\"This program runs its tests only with --tests.\");\n        return 97;\n    }\n    let given = runtime.args();\n    let at = given.indexOf(\"--tests\") + 1;\n"
        "    let part = if (at < given.length()) { given[at] } else { \"\" };\n    var total = 0;\n    var failed = 0;\n%s\n"
        "    println(\"Tests: \" + total.to_string() + \" total, \" + failed.to_string() + \" failed (native)\");\n"
        "    return if (failed == 0 and total > 0) { 0 } else { 1 };\n}\n" % ("\n".join(imports), "".join(roles), body))
    (work / "tests.lppkg").write_text(
        'name = "fezzik-tests"\nversion = "0.1.0"\n[build]\nentry = "src/main.lphc"\nmode = "host.native"\ndelivery = "native"\n')
    env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
    env.setdefault("LOUP_NATIVE_LTO", "off")
    env.setdefault("LOUP_NATIVE_CODEGEN_UNITS", "2")
    env.setdefault("LOUP_BUILD_ENTRY_ONLY", "1")
    exe = work / "tests"
    exe.unlink(missing_ok=True)
    if bootstrap:
        command = [compiler, "build", "--target", "native", "--backend", "llvm", "--separate", "-o", str(exe)]
    else:
        command = [compiler, "build", ".", "-o", str(exe)] + (["--runtime", "libos"] if libos else [])
        env["PATH"] = str(pathlib.Path(compiler).parent) + os.pathsep + env["PATH"]
    built = subprocess.run(command, cwd=work, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if built.returncode != 0 or not exe.exists():
        code = built.returncode
        # The compiler's warnings are long; what clang and the linker say stands somewhere between them.
        said = re.compile(r"^error|^clang|\bld: |undefined (reference|symbol)|: (fatal )?error: |No space left|Killed|LLVM ERROR")
        print("\n".join(x for x in built.stdout.splitlines() if said.search(x))[:6000])
        print(built.stdout[-4000:])
        print("Tests: %s did not build natively: %s" % (pkg, "ended by signal %d" % -code if code < 0 else "exit code %d" % code))
        if code < 0 or code > 128:
            sys.exit(code if code > 0 else 128 - code)
        sys.exit(2)
    sys.stdout.flush()
    code = run_tests(exe)
    if code not in (0, 1):
        print("Tests: the native program of %s died with %d" % (pkg, code))
        sys.exit(2)
    sys.exit(code)


main()
