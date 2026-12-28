#!/usr/bin/env python3
"""test262.py [--keep] [--every N] [--failures] [--only FOLDER] [directory] — runs the ECMAScript conformance tests with fezzik.js, in a native program.

The directory is a clone of github.com/tc39/test262 (default: ../test262 beside this repository). A file passes when it does so in every
mode that its front matter asks for: strict and not, as a module, or raw. Each run gets a realm of its own and ten seconds; a process
takes 400 runs, and one that dies counts as a failure of the run it was at.
--every N takes every Nth file only; --failures prints each failure; --keep uses the program of the last time.
build/test262/results.txt keeps every run; so_far.txt has the failures while it works. The compiler is $LOUP, as for tools/native_test.py.
"""
import collections
import os
import pathlib
import re
import resource
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RUNS = 400

# What the package leaves out (see "Not yet" in its README), and proposals that are no part of a published standard.
ABSENT = set("""SharedArrayBuffer Atomics.waitAsync tail-call-optimization Intl.DisplayNames Intl.DisplayNames-v2 Intl.DurationFormat Intl.Era-monthcode
decorators ShadowRealm IsHTMLDDA source-phase-imports source-phase-imports-module-source import-defer export-defer import-text import-bytes
immutable-arraybuffer nonextensible-applies-to-private await-dictionary error-stack-accessor Iterator.prototype.join iterator-includes
regexp-buffer-boundaries""".split())


def build(work, exe):
    loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
    compiler = os.environ.get("LOUP", str(loup / "target/release/loup-bootstrap"))
    env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
    env.setdefault("LOUP_NATIVE_LTO", "off")
    env.setdefault("LOUP_BUILD_ENTRY_ONLY", "1")
    shutil.rmtree(work / "src", ignore_errors=True)
    shutil.copytree(HERE / "test262", work, dirs_exist_ok=True)
    done = subprocess.run([compiler, "build", "--target", "native", "--backend", "llvm", "-o", str(exe)], cwd=work, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if done.returncode != 0:
        sys.exit("\n".join(l[:600] for l in done.stdout.splitlines() if "error" in l) + "\nThe runner did not build")


def words(meta, name):
    """A list of the front matter: [a, b] or lines with dashes."""
    m = re.search(r"^%s:[ \t]*\[(.*?)\]" % name, meta, re.M | re.S)
    if m:
        return [w.strip() for w in m[1].replace("\n", " ").split(",") if w.strip()]
    m = re.search(r"^%s:[ \t]*\r?\n((?:[ \t]+-.*\r?\n?)+)" % name, meta, re.M)
    return [l.strip()[1:].strip() for l in m[1].splitlines()] if m else []


def runs_of(path, name):
    """Why the file is left out, or None, and its lines for the runner."""
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"/\*---(.*?)---\*/", text, re.S)
    meta = m[1].replace("\r\n", "\n").replace("\r", "\n") if m else ""
    absent = sorted(set(words(meta, "features")) & ABSENT)
    flags = words(meta, "flags")
    if absent:
        return absent[0], []
    if "CanBlockIsTrue" in flags or "CanBlockIsFalse" in flags or "$262.agent" in text:
        return "agents", []
    includes = words(meta, "includes")
    phase = type_ = ""
    m = re.search(r"^negative:[ \t]*\n((?:[ \t]+.*\n?)+)", meta, re.M)
    if m:
        phase = re.search(r"phase:[ \t]*(\w+)", m[1])[1]
        type_ = re.search(r"type:[ \t]*(\w+)", m[1])[1]
    kind = "a" if "async" in flags else ""
    base = ["assert.js", "sta.js"] + (["doneprintHandle.js"] if kind else [])
    modes = ["r"] if "raw" in flags else ["m"] if "module" in flags else ["u"] if "onlyStrict" in flags else ["s"] if "noStrict" in flags else ["s", "u"]
    return None, ["|".join([name, mode, kind, phase, type_, ",".join(base + [i for i in includes if i not in base])]) for mode in modes]


def run(exe, work, tests, jobs):
    """"" or why it failed, for each line."""
    answers = []
    while len(answers) < len(jobs):
        (work / "list.txt").write_text("\n".join([str(tests)] + jobs[len(answers):len(answers) + RUNS]) + "\n")
        try:
            done = subprocess.run([str(exe)], cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1200,
                                  preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30)))
            text, how = done.stdout, "died: %d" % done.returncode
        except subprocess.TimeoutExpired as e:
            text, how = e.stdout or b"", "hung"
        lines = text.decode("utf-8", "replace").split("\n")
        got, stale = [], ""
        for l in lines:
            if l == "PASS" or l.startswith("FAIL "):
                got.append(stale + (l[5:] or "?" if l != "PASS" else ""))
                stale = ""
            elif l.startswith("STALE "):
                stale = l + " "    # see held.py
        begun = sum(l.startswith("BEGIN ") for l in lines)
        answers += got
        if begun == 0:
            sys.exit("The runner died at once:\n" + "\n".join(lines[-20:]))
        if begun > len(got):
            answers.append(how)
        (work / "so_far.txt").write_text("".join("%s: %s\n" % (j, a) for j, a in zip(jobs, answers) if a))
        print("%d of %d runs, %d failed" % (len(answers), len(jobs), sum(a != "" for a in answers)), file=sys.stderr, flush=True)
    return answers


def main():
    given = sys.argv[1:]
    every = int(given.pop(given.index("--every") + 1)) if "--every" in given else 1
    only = given.pop(given.index("--only") + 1) if "--only" in given else ""
    rest = [a for a in given if not a.startswith("--")]
    tests = pathlib.Path(rest[0] if rest else ROOT.parent / "test262").resolve()
    work = pathlib.Path(os.environ.get("FEZZIK_TEST262", ROOT / "build/test262"))
    work.mkdir(parents=True, exist_ok=True)
    exe = work / "run"
    if "--keep" not in given or not exe.exists():
        build(work, exe)
    files = sorted(str(p.relative_to(tests / "test")) for p in (tests / "test").rglob("*.js") if "_FIXTURE" not in p.name)
    files = [f for f in files if f.startswith(only)][::every]
    skipped, jobs = {}, []
    for f in files:
        why, lines = runs_of(tests / "test" / f, f)
        if why:
            skipped[f] = why
        jobs += lines
    answers = run(exe, work, tests, jobs)
    bad = collections.defaultdict(list)
    for job, a in zip(jobs, answers):
        if a:
            bad[job.split("|")[0]].append(job.split("|")[1] + ": " + a)
    # Some use it without saying so.
    for f in [f for f in bad if all("SharedArrayBuffer is not defined" in w for w in bad[f])]:
        skipped[f] = "SharedArrayBuffer"
        del bad[f]
    with open(work / "results.txt", "w") as out:
        for f in files:
            out.write("SKIP %s: %s\n" % (f, skipped[f]) if f in skipped else "FAIL %s\n%s\n" % (f, "\n".join("    " + w for w in bad[f])) if f in bad else "PASS %s\n" % f)
    if "--failures" in given:
        for f in sorted(bad):
            print(f + "\n" + "\n".join("    " + w for w in bad[f]))
    table = collections.defaultdict(lambda: [0, 0, 0])
    for f in files:
        i = 2 if f in skipped else 1 if f in bad else 0
        parts = f.split("/")
        for name in {parts[0], "/".join(parts[:2]) if len(parts) > 2 else parts[0], "all"}:
            table[name][i] += 1
    print("| Folder | passed | failed | left out | of those run |\n|---|---:|---:|---:|---:|")
    for name in sorted(table, key=lambda n: (n == "all", n)):
        p, n, s = table[name]
        print("| %s | %d | %d | %d | %s |" % (name, p, n, s, "%.1f %%" % (100 * p / (p + n)) if p + n else "–"))
    print("\nLeft out: " + ", ".join("%s %d" % x for x in collections.Counter(skipped.values()).most_common()))


main()
