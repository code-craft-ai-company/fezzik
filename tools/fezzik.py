#!/usr/bin/env python3
"""Fetches what Fezzik is built with, builds it, runs it and checks it, on Linux, macOS and Windows.

  tools/fezzik.py fetch               clone Loup at LOUP_COMMIT into deps/loup
  tools/fezzik.py toolchain           build Loup's compiler there and stage it in deps/loup-toolchain
  tools/fezzik.py build [--os OS] [--type-check] [--output FILE]
                                      build the browser, for this system or (types only, as a rule) another
  tools/fezzik.py run [ARGUMENT...]   build it if a source is newer, then run it
  tools/fezzik.py check [PACKAGE...]  the tests of the packages and of the app, then the app's own self-test

LOUP_DIR names a Loup checkout to use in place of deps/loup, and LOUP a compiler (`loup` or `loup-bootstrap`) in place of
the staged one; with both, nothing is fetched and no toolchain is built.
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPS = ROOT / "deps"
BUILD = ROOT / "build"
PACKAGES = ROOT / "packages" / "fezzik"
LOUP_URL = "https://github.com/code-craft-ai-company/loup.git"
SYSTEMS = {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}
EXE = ".exe" if os.name == "nt" else ""


def fail(text):
    sys.exit("fezzik.py: " + text)


def run(command, **more):
    print("+ " + " ".join(str(c) for c in command), flush=True)
    try:
        return subprocess.run([str(c) for c in command], **more).returncode
    except FileNotFoundError:
        fail(f"{command[0]} is not installed")


def must(command, **more):
    code = run(command, **more)
    if code != 0:
        fail(f"{command[0]} ended with {code}")


def this_system():
    name = SYSTEMS.get(platform.system())
    if name is None:
        fail(f"{platform.system()} is not supported")
    return name


def loup_dir():
    given = os.environ.get("LOUP_DIR")
    path = Path(given).resolve() if given else DEPS / "loup"
    if not (path / "source" / "packages" / "loup" / "ui").is_dir():
        fail(f"no Loup checkout in {path}: run `fetch`, or set LOUP_DIR")
    return path


def compiler():
    given = os.environ.get("LOUP")
    if given:
        path = Path(given).resolve()
        if not path.is_file():
            fail(f"LOUP names {path}, which is not a file")
        return path
    for name in ("loup", "loup-bootstrap"):
        path = DEPS / "loup-toolchain" / "bin" / (name + EXE)
        if path.is_file():
            return path
    fail("no compiler: run `toolchain`, or set LOUP")


def environment(source):
    env = dict(os.environ)
    env["LOUPPATH"] = os.pathsep.join([str(ROOT / "packages"), str(source / "source" / "packages")])
    return env


def fetch(_):
    wanted = (ROOT / "LOUP_COMMIT").read_text().split()[0]
    target = DEPS / "loup"
    if not (target / ".git").exists():
        target.mkdir(parents=True, exist_ok=True)
        must(["git", "init", "--quiet", target])
        must(["git", "-C", target, "remote", "add", "origin", LOUP_URL])
    must(["git", "-C", target, "fetch", "--depth", "1", "origin", wanted])
    must(["git", "-C", target, "checkout", "--quiet", "--detach", wanted])


def toolchain(_):
    source = loup_dir()
    stage = DEPS / "loup-toolchain"
    if os.name == "nt":
        # Loup's own scripts compile the compiler that is written in Loup, and install it.
        must(["powershell", "-ExecutionPolicy", "Bypass", "-File", source / "packaging" / "windows" / "build-toolchain.ps1", "-Prefix", stage],
             cwd=source)
    else:
        # Two runs: in one, the compiler would get the launcher's features.
        must(["cargo", "build", "--release", "-p", "loup_cli"], cwd=source)
        must(["cargo", "build", "--release", "-p", "loup_launcher"], cwd=source)
        must(["bash", "install.sh", "--stage", "--prefix", stage], cwd=source)
    print(f"staged {stage}")


def quoted(path):
    return '"' + str(path).replace("\\", "/") + '"'


def project(system, source):
    """A copy of the app with a manifest for one system: its entry, and the paths as they are on this machine."""
    place = BUILD / f"app-{system}"
    shutil.rmtree(place / "src", ignore_errors=True)
    shutil.copytree(ROOT / "app" / "src", place / "src")
    lines = []
    for line in (ROOT / "app" / "fezzik.lppkg").read_text().splitlines():
        if line.startswith("entry"):
            line = f'entry = "src/main_{system}.lphc"'
        elif line.startswith('"loup.'):
            name = line.split('"')[1]
            line = f'"{name}" = {{ path = {quoted(source / "source" / "packages" / Path(*name.split(".")))} }}'
        elif line.startswith('"fezzik.'):
            name = line.split('"')[1]
            line = f'"{name}" = {{ path = {quoted(ROOT / "packages" / Path(*name.split(".")))} }}'
        lines.append(line)
    (place / "fezzik.lppkg").write_text("\n".join(lines) + "\n")
    return place


def binary():
    return BUILD / ("fezzik" + EXE)


def build_for(system, output, types_only):
    source = loup_dir()
    loup = compiler()
    place = project(system, source)
    if types_only:
        must([loup, "check", place], cwd=place, env=environment(source))
        return
    command = [loup, "build", "--target", "native", "--release", "-o", output]
    if system != this_system():
        command += ["--os", system]
    must(command, cwd=place, env=environment(source))
    print(f"built {output}")


def build(options):
    system = options.os or this_system()
    build_for(system, Path(options.output).resolve() if options.output else binary(), options.type_check)


def newest(folder):
    return max((p.stat().st_mtime for p in folder.rglob("*") if p.suffix in (".loup", ".lphc", ".lppkg")), default=0)


def run_app(options):
    made = binary().stat().st_mtime if binary().is_file() else 0
    if max(newest(ROOT / "packages"), newest(ROOT / "app")) > made:
        build_for(this_system(), binary(), False)
    sys.exit(run([binary(), *options.arguments]))


def check(options):
    source = loup_dir()
    loup = compiler()
    env = environment(source)
    names = options.packages or sorted(p.name for p in PACKAGES.iterdir() if (p / "tests").is_dir()) + ["app"]
    bad = []
    for name in names:
        folder = ROOT / "app" if name == "app" else PACKAGES / name
        if not (folder / "tests").is_dir():
            fail(f"{name} has no tests")
        if "bootstrap" in loup.name:
            # The compiler written in Rust takes one file at a time.
            files = sorted((folder / "tests").glob("*_test.lpscr"))
            codes = [run([loup, "test", "--file", f], env=env) for f in files]
        else:
            codes = [run([loup, "test", "--strict", folder / "tests"], env=env)]
        if any(codes):
            bad.append(name)
    if binary().is_file() and not options.packages:
        if run([binary(), "--self-test"]) != 0:
            bad.append("the self-test")
    if bad:
        fail("failed: " + ", ".join(bad))
    print("all passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch").set_defaults(do=fetch)
    commands.add_parser("toolchain").set_defaults(do=toolchain)
    one = commands.add_parser("build")
    one.add_argument("--os", choices=sorted(SYSTEMS.values()))
    one.add_argument("--type-check", action="store_true")
    one.add_argument("--output")
    one.set_defaults(do=build)
    one = commands.add_parser("run")
    one.add_argument("arguments", nargs=argparse.REMAINDER)
    one.set_defaults(do=run_app)
    one = commands.add_parser("check")
    one.add_argument("packages", nargs="*")
    one.set_defaults(do=check)
    # What follows `run` is the browser's, its options too.
    if sys.argv[1:2] == ["run"] and sys.argv[2:] not in (["-h"], ["--help"]):
        run_app(argparse.Namespace(arguments=sys.argv[2:]))
    options = parser.parse_args()
    options.do(options)


if __name__ == "__main__":
    main()
