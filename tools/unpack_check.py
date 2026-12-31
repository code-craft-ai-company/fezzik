#!/usr/bin/env python3
"""unpack_check.py [seed] [megabytes] — undoes generated Content-Encoding bodies with fezzik.compress and compares every byte with what went in.

Python packs the gzip and deflate bodies, some in several members or with other bytes behind their end. Where `node` is installed it adds brotli and Zstandard. The sizes lie
mostly around 64 KB, the piece in which the decoders work. Builds one small native program with $LOUP, else the bootstrap compiler, as native_test.py does.
Exit 0: all the same; 1: some are not; 2: the program did not build, or it died.
"""
import os
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CODINGS = ["gzip", "deflate", "br", "zstd"]

PROGRAM = """@mode(host.native)

from fezzik.compress.packed import (packed);
from fezzik.compress.unpack import (BodyUnpacker);
from io.fs import (readBytes);

func number(d: bytes, i: int): int {
    return ((d[i] as int) << 24) | ((d[i + 1] as int) << 16) | ((d[i + 2] as int) << 8) | (d[i + 3] as int);
}

# Why the case is wrong, or "".
safe func fault(coding: string, code: bytes, plain: bytes): string {
    let data = packed(code);
    let u = BodyUnpacker(coding, data, 10000000);
    var steps = 0;
    while (true) {
        steps = steps + 1;
        match (u.step()) {
            Ok(all) => { if (all) { break; } }
            Err(e) => { return e; }
        }
    }
    let made = u.made();
    if (made.length() != plain.len()) { return "gives " + made.length().to_string() + " bytes"; }
    if (steps > plain.len() / 4096 + code.len() / 65536 + 40) { return "takes " + steps.to_string() + " steps"; }
    for (i in 0..plain.len()) { if (made.at(i) != plain[i] as int) { return "is wrong from byte " + i.to_string(); } }
    return "";
}

func main(): int {
    let args = runtime.args();
    let d = readBytes(args[args.length() - 1]);
    let codings = ["gzip", "deflate", "br", "zstd"];
    var at = 0;
    var cases = 0;
    var bad = 0;
    while (at < d.len()) {
        let coding = codings[d[at] as int];
        let n = number(d, at + 1);
        let m = number(d, at + 5);
        let why = fault(coding, d[at + 9:at + 9 + n], d[at + 9 + n:at + 9 + n + m]);
        if (why != "") {
            bad = bad + 1;
            println("case " + cases.to_string() + ", " + coding + ", " + n.to_string() + " bytes for " + m.to_string() + ": " + why);
        }
        cases = cases + 1;
        at = at + 9 + n + m;
    }
    println(cases.to_string() + " cases, " + bad.to_string() + " wrong");
    return if (bad == 0) { 0 } else { 1 };
}
"""

# Reads the case (coding, options, plain) from stdin and writes it packed.
NODE = """const z = require('zlib'), d = require('fs').readFileSync(0), a = process.argv.slice(1).map(Number), c = z.constants;
process.stdout.write(a[0] == 2 ? z.brotliCompressSync(d, {params: {[c.BROTLI_PARAM_QUALITY]: a[1], [c.BROTLI_PARAM_LGWIN]: a[2]}})
    : z.zstdCompressSync(d, {params: {[c.ZSTD_c_compressionLevel]: a[1] + 1, [c.ZSTD_c_checksumFlag]: a[2] & 1}}));"""


def plain(r):
    n = r.choice([r.randrange(300), r.randrange(70000), 65530 + r.randrange(12), 100000 + r.randrange(400000), r.randrange(1000000)])
    kind = r.randrange(4)
    if kind == 0:
        return r.randbytes(n)
    if kind == 1:
        return bytes(b & 63 for b in r.randbytes(n))
    if kind == 2:
        return bytes(65 if b > 8 else b for b in r.randbytes(n))
    part = r.randbytes(1 + r.randrange(70000))   # comes again and again, with some other bytes between
    out = b""
    while len(out) < n:
        out += part[:r.randrange(len(part)) + 1] + r.randbytes(r.randrange(200))
    return out[:n]


def members(r):
    """A gzip body of several members and what is in it. The first one ends near 64 KB, sometimes within the next one's header."""
    parts = [r.randbytes(65536 - 18 - 5 - r.randrange(40))] + [plain(r)[:r.randrange(200000)] for _ in range(1 + r.randrange(4))]
    return b"".join(gzipped(r.randrange(10) if i else 0, p) for i, p in enumerate(parts)), b"".join(parts)


def gzipped(level, data):
    c = zlib.compressobj(level, zlib.DEFLATED, 31)
    return c.compress(data) + c.flush()


def coded(r, coding, data):
    if coding >= 2:
        options = [str(coding), str(r.randrange(10)), str(10 + r.randrange(13))]
        return subprocess.run(["node", "-e", NODE, *options], input=data, capture_output=True, check=True).stdout
    c = zlib.compressobj(r.randrange(10), zlib.DEFLATED, 31 if coding == 0 else r.choice([15, -15]), 8, r.randrange(5))
    return c.compress(data) + c.flush() + (bytes([7]) * r.randrange(300000) if r.randrange(4) == 0 else b"")


def node_codings():
    if not shutil.which("node"):
        return []
    has = subprocess.run(["node", "-p", "+!!require('zlib').zstdCompressSync"], capture_output=True, text=True).stdout.strip()
    return [2, 3] if has == "1" else [2]


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    most = int(float(sys.argv[2]) * 1000000) if len(sys.argv) > 2 else 20000000
    r = random.Random(seed)
    codings = [0, 1] + node_codings()
    print("codings: " + ", ".join(CODINGS[c] for c in codings) + ("" if len(codings) == 4 else " (the others need a recent node)"), flush=True)
    loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
    compiler = os.environ.get("LOUP", str(loup / "target/release/loup-bootstrap"))
    with tempfile.TemporaryDirectory(prefix="unpack-check-") as d:
        d = pathlib.Path(d)
        (d / "src").mkdir()
        (d / "src/main.lphc").write_text(PROGRAM)
        (d / "check.lppkg").write_text(
            'name = "unpack-check"\nversion = "0.1.0"\n[build]\nentry = "src/main.lphc"\nmode = "host.native"\ndelivery = "native"\n')
        env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
        built = subprocess.run([compiler, "build", "--target", "native", "-o", str(d / "check")], cwd=d, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if built.returncode != 0 or not (d / "check").exists():
            print(built.stdout[-4000:])
            return 2
        with open(d / "cases", "wb") as f:
            large = list(codings)   # first a body of several MB in each coding
            while f.tell() < most or large:
                if large:
                    coding, data = large.pop(), b""
                    while len(data) < 3000000:
                        data += plain(r)
                    code = coded(r, coding, data)
                elif r.randrange(8) == 0:
                    coding = 0
                    code, data = members(r)
                else:
                    data, coding = plain(r), r.choice(codings)
                    code = coded(r, coding, data)
                f.write(bytes([coding]) + len(code).to_bytes(4, "big") + len(data).to_bytes(4, "big") + code + data)
        code = subprocess.run([str(d / "check"), str(d / "cases")]).returncode
        return code if code in (0, 1) else 2


sys.exit(main())
