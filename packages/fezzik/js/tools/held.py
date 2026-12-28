#!/usr/bin/env python3
"""held.py PACKAGE [name part] | libjs [arguments] | test262 [arguments] | nomemory — looks for values that nobody holds while a script may run.

The heap collects only at safe points of a script, so a built-in function or a binding that keeps a value in a variable while it calls
a script must hold it (keepTemp). This runs a package's native tests, or conformance.py or test262.py with their arguments, on a copy
of the packages in build/held whose heap collects at almost every safe point, writes over what it frees, and prints STALE for a value
that is still used after that (CHECK_HELD in heap.lphc). It is slow, so the runners give each file a hundred seconds.
`nomemory` runs the files of tools/nomemory, in which every allocation of a piece of work fails in turn.
Exit 1: something was STALE, or the run itself failed. Everything it printed is in build/held/log.txt.
"""
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[4]


def main():
    what, rest = sys.argv[1], sys.argv[2:]
    work = pathlib.Path(os.environ.get("FEZZIK_HELD", ROOT / "build/held"))
    shutil.rmtree(work / "packages", ignore_errors=True)
    shutil.copytree(ROOT / "packages", work / "packages")
    shutil.copytree(ROOT / "tools", work / "tools", dirs_exist_ok=True)
    heap = work / "packages/fezzik/js/heap.lphc"
    text = heap.read_text()
    off = "pub const CHECK_HELD: bool = false;"
    assert text.count(off) == 1
    heap.write_text(text.replace(off, off.replace("false", "true")))
    # The ten seconds of the two runners become a hundred.
    for name in ("conformance", "test262"):
        runner = work / "packages/fezzik/js/tools" / name / "src/main.lphc"
        text = runner.read_text()
        assert "10000000000" in text
        runner.write_text(text.replace("10000000000", "100000000000"))
    env = dict(os.environ)
    env.setdefault("LOUP_DIR", str(ROOT.parent / "loup"))
    env.setdefault("LOUP_OWN", str(ROOT.parent / "loup-toolchain/bin/loup"))
    own = work / "packages/fezzik/js/tools"
    if what == "nomemory":
        rest = [str(own / "nomemory")]
    script = {"libjs": [own / "conformance.py"], "nomemory": [own / "conformance.py"], "test262": [own / "test262.py"]}.get(what, [work / "tools/native_test.py", what])
    log = []
    run = subprocess.Popen([sys.executable] + [str(s) for s in script] + rest, cwd=work, env=env, stdout=subprocess.PIPE, text=True, errors="replace")
    for line in run.stdout:
        log.append(line)
        if not line.startswith("STALE") or log[-2:-1] != [line]:
            print(line, end="", flush=True)
    code = run.wait()
    (work / "log.txt").write_text("".join(log))
    stale = sum("STALE" in l for l in log)
    print("held: %d lines with STALE, exit code %d" % (stale, code))
    failed = what == "nomemory" and any(l.startswith(("FAIL", "DEAD")) for l in log)
    sys.exit(1 if stale or code or failed else 0)


main()
