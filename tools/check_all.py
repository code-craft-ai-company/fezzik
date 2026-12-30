#!/usr/bin/env python3
"""check_all.py [part] — the type check of the compiler that builds Fezzik, over everything that nobody may have built lately: the application for Linux,
macOS and Windows, the modules for one system that the application does not use yet, the programs in the packages' tools, and the tests of every package as
native programs. It makes no code and needs under a minute per program and 1 GB. With a part, only the programs whose names hold it.

`loup check` of a program sees only the modules that the program imports. The compiler is $LOUP (`loup-bootstrap`), and $LOUP_DIR the Loup repository."""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGES = ROOT / "packages/fezzik"
SYSTEMS = ["linux", "macos", "windows"]
PROJECT = 'name = "checked"\nversion = "0.1.0"\n[build]\nentry = "src/main.lphc"\nmode = "host.native"\ndelivery = "native"\n'
loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
compiler = os.environ.get("LOUP", str(loup / "target/release/loup-bootstrap"))
environment = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
wanted = sys.argv[1] if len(sys.argv) > 1 else ""


def check(name, folder, system="linux"):
    """How many errors the compiler finds in the project in `folder`."""
    command = [compiler, "build", "--target", "check", "-o", str(folder / "none")] + ([] if system == "linux" else ["--os", system])
    done = subprocess.run(command, cwd=folder, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    lines = re.sub(r"\x1b\[[0-9;]*m", "", done.stdout).splitlines()
    errors = [i for i, x in enumerate(lines) if x.startswith("error")]
    print("%s: %s" % (name, "ok" if done.returncode == 0 else "exit code %d" % done.returncode), flush=True)
    for i in errors:
        print("    " + lines[i][:300] + (" " + lines[i + 1].strip().replace(str(folder), "") if i + 1 < len(lines) else ""))
    return 0 if done.returncode == 0 else max(len(errors), 1)


def imported(roots):
    """All modules of Fezzik that these files need."""
    seen, left = set(), list(roots)
    while left:
        f = left.pop()
        if f in seen:
            continue
        seen.add(f)
        for name in re.findall(r"^from ([\w.]+) import", f.read_text(), re.M):
            rest = name.lstrip(".")
            place = f.parents[len(name) - len(rest) - 1] if name != rest else ROOT / "packages"
            module = place / (rest.replace(".", "/") + ".lphc")
            if module.exists():
                left.append(module)
    return seen


def applications(work):
    for system in SYSTEMS:
        folder = work / "app"
        shutil.copytree(ROOT / "app", folder, dirs_exist_ok=True)
        project = (ROOT / "app/fezzik.lppkg").read_text().replace("main_linux", "main_" + system)
        project = project.replace('"../packages', '"%s/packages' % ROOT).replace('"../deps/loup', '"%s' % loup)
        (folder / "fezzik.lppkg").write_text(project)
        yield "app for " + system, folder, system


def others(work):
    """Modules for one system that its application does not have."""
    for system in SYSTEMS:
        has = imported([ROOT / "app/src/main_{}.lphc".format(system)])
        lines = []
        for f in sorted(PACKAGES.glob("*/*%s.lphc" % system)):
            name = re.search(r"^pub (?:safe )?(?:func|class|const|interface|enum) (\w+)", f.read_text(), re.M)
            if f not in has and name:
                lines.append("from fezzik.%s.%s import (%s as given%d);\n" % (f.parent.name, f.stem, name[1], len(lines)))
        folder = work / ("others_" + system)
        (folder / "src").mkdir(parents=True)
        (folder / "a.lppkg").write_text(PROJECT)
        (folder / "src/main.lphc").write_text("@mode(host.native)\n\n" + "".join(lines) + "\nfunc main(): void {}\n")
        yield "%d other modules for %s" % (len(lines), system), folder, system


def tools(work):
    for project in sorted(PACKAGES.glob("*/tools/**/*.lppkg")):
        name = str(project.parent.relative_to(PACKAGES))
        folder = work / name.replace("/", "_")
        shutil.copytree(project.parent, folder, ignore=shutil.ignore_patterns(".temp", ".loup-cache", "build"))
        text = project.read_text()
        text = re.sub(r'(path = ")((?:\.\./)+[^"]*)', lambda m: m[1] + str((project.parent / m[2]).resolve()), text)
        (folder / project.name).write_text(text)
        entry = re.search(r'entry = "([^"]+)"', text)[1]
        system = next((s for s in SYSTEMS if s in entry), "linux")
        yield name, folder, system


def tests(work):
    for place in sorted(PACKAGES.glob("*/tests")):
        folder = work / ("tests_" + place.parent.name)
        shutil.copytree(place, folder / "src")
        (folder / "a.lppkg").write_text(PROJECT)
        lines = []
        for f in sorted((folder / "src").glob("*_test.lpscr")):
            text = re.sub(r"@mode\(host\.scripted\)", "@mode(host.native)", f.read_text(), count=1)
            text = re.sub(r"^(safe )?func (test_\w+)\(\)", r"pub \1func \2()", text, flags=re.M)
            name = re.search(r"^pub (?:safe )?func (test_\w+)", text, re.M)
            f.unlink()
            f.with_suffix(".lphc").write_text(text)
            if name:
                lines.append("from .%s import (%s as given%d);\n" % (f.stem, name[1], len(lines)))
        (folder / "src/main.lphc").write_text("@mode(host.native)\n\n" + "".join(lines) + "\nfunc main(): void {}\n")
        yield "tests of " + place.parent.name, folder, "linux"


def main():
    wrong = 0
    with tempfile.TemporaryDirectory() as folder:
        for part in (applications, others, tools, tests):
            for name, project, system in part(pathlib.Path(folder)):
                if wanted in name:
                    wrong += check(name, project, system)
    print("%d errors" % wrong)
    sys.exit(1 if wrong else 0)


main()
