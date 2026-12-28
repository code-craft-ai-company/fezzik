#!/usr/bin/env python3
"""run.py [--keep] [--valgrind] — WebSocket, EventSource and streamed bodies through the system's sockets (Linux).

Builds sockets.lphc with the bootstrap compiler in build/sockets, serves page.html on a free port of 127.0.0.1, lets the program open it, and
compares what the page logs with EXPECTED. --keep takes the program that is there. --valgrind runs it under valgrind, and also prints every
wrong read or write and the largest losses by function.
Exit 0: all as expected; 1: not; 2: the program did not build.
"""
import base64
import collections
import hashlib
import http.server
import os
import pathlib
import re
import struct
import subprocess
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT / "build/sockets"
PACE = 0.15  # seconds between the parts of a body

EXPECTED = """\
ws 0 /ws
ws InvalidStateError
ws open two 1
ws message hé true
ws message 1,2,3 true
ws InvalidAccessError
ws 2
ws close 3001 bye true 3
refused error
refused close 1006 false
events open 1
events tick t1 1
events tick t2 2
events error 0
events open 1
events tick t3 3
events 2
plain 2
body 200
body p0p1p2p3 in several parts: true
body whole p0p1p2p3
body cut AbortError
The web socket to ws://127.0.0.1:1/ did not open: Port 1 belongs to another kind of service.
"""


class Server(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def head(self, kind, **headers):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()

    def whole(self, kind, data):
        self.head(kind, Content_Length=str(len(data)))
        self.wfile.write(data)

    def slow(self):
        self.head("text/plain", Transfer_Encoding="chunked")
        for i in range(4):
            self.wfile.write(b"2\r\np%d\r\n" % i)
            time.sleep(PACE)
        self.wfile.write(b"0\r\n\r\n")

    def events(self):
        self.close_connection = True
        self.head("text/event-stream", Connection="close")
        last = int(self.headers.get("Last-Event-ID") or 0)
        self.wfile.write(b"retry: 20\n\n")
        for i in range(last + 1, last + 3):
            self.wfile.write(b"event: tick\nid: %d\ndata: t%d\n\n" % (i, i))
            time.sleep(0.05)

    # Sends every message back, the closing one too.
    def socket(self):
        key = self.headers["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
        self.close_connection = True
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", base64.b64encode(hashlib.sha1(key.encode()).digest()).decode())
        self.send_header("Sec-WebSocket-Protocol", "two")
        self.end_headers()
        while True:
            head = self.rfile.read(2)
            if len(head) < 2:
                return
            n = head[1] & 127
            if n == 126:
                n = struct.unpack(">H", self.rfile.read(2))[0]
            mask = self.rfile.read(4)
            data = bytes(c ^ mask[i % 4] for i, c in enumerate(self.rfile.read(n)))
            self.wfile.write(bytes([head[0], len(data)]) + data)
            if head[0] & 15 == 8:
                return

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.slow()

    def do_GET(self):
        if self.path == "/":
            self.whole("text/html; charset=utf-8", (HERE / "page.html").read_bytes())
        elif self.path == "/plain":
            self.whole("text/plain", b"x")
        elif self.path in ("/slow", "/events", "/ws"):
            {"/slow": self.slow, "/events": self.events, "/ws": self.socket}[self.path]()
        else:
            self.send_error(404)


class Listening(http.server.ThreadingHTTPServer):
    # The page breaks one answer off.
    def handle_error(self, request, client_address):
        pass


def build(exe):
    (WORK / "src").mkdir(parents=True, exist_ok=True)
    (WORK / "src/main.lphc").write_text((HERE / "sockets.lphc").read_text())
    (WORK / "sockets.lppkg").write_text(
        'name = "fezzik-sockets"\nversion = "0.1.0"\n[build]\nentry = "src/main.lphc"\nmode = "host.native"\ndelivery = "native"\n')
    loup = pathlib.Path(os.environ.get("LOUP_DIR", ROOT.parent / "loup"))
    compiler = os.environ.get("LOUP", str(loup / "target/release/loup-bootstrap"))
    env = dict(os.environ, LOUPPATH=os.pathsep.join([str(ROOT / "packages"), str(loup / "source/packages")]))
    for k, v in (("LOUP_NATIVE_LTO", "off"), ("LOUP_NATIVE_CODEGEN_UNITS", "2"), ("LOUP_BUILD_ENTRY_ONLY", "1")):
        env.setdefault(k, v)
    exe.unlink(missing_ok=True)
    done = subprocess.run([compiler, "build", "--target", "native", "--backend", "llvm", "-o", str(exe)], cwd=WORK, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if done.returncode != 0 or not exe.exists():
        print("\n".join(l[:700] for l in done.stdout.splitlines() if "error" in l), "\nThe program did not build")
        sys.exit(2)


def groups(text):
    out = collections.defaultdict(list)
    for line in text.splitlines():
        out[line.split(" ")[0]].append(line)
    return out


# The first function of a block that is not the runtime's own.
def losses(report):
    by = collections.Counter()
    for m in re.finditer(r"== ([\d,]+)(?: \([^)]*\))? bytes in [\d,]+ blocks are definitely lost.*?\n((?:==\d+==    \S.*\n)+)", report):
        names = re.findall(r": (\S+) \(", m[2])
        own = [n for n in names if n.startswith("loup.")]
        by[" < ".join(own[:3]) or names[-1]] += int(m[1].replace(",", ""))
    return by


def main():
    global PACE
    exe = WORK / "sockets"
    if "--keep" not in sys.argv or not exe.exists():
        build(exe)
    if "--valgrind" in sys.argv:
        PACE = 4
    server = Listening(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    valgrind = "--valgrind" in sys.argv
    command = [str(exe), "http://127.0.0.1:%d/" % server.server_port, "150" if valgrind else "15"]
    if valgrind:
        command = ["valgrind", "--leak-check=full", "--num-callers=30", "--log-file=%s" % (WORK / "valgrind.txt")] + command
    ran = subprocess.run(command, stdout=subprocess.PIPE, text=True, errors="replace")
    want, got = groups(EXPECTED), groups(ran.stdout)
    bad = ran.returncode != 0
    if bad:
        print("The program ended with %d" % ran.returncode)
    for name in list(want) + [n for n in got if n not in want]:
        same = want[name] == got[name]
        bad = bad or not same
        print("  ok    " + name if same else "  FAIL  %s\n    expected %s\n    got      %s" % (name, want[name], got[name]))
    if valgrind:
        report = (WORK / "valgrind.txt").read_text(errors="replace")
        for m in re.finditer(r"(Invalid (?:read|write|free).*|.*uninitialised.*)\n(?:.*\n){6}", report):
            print(m[0])
        errors = re.search(r"definitely lost: .*\n.*indirectly lost: .*\n", report)
        print(errors[0] if errors else report[-600:])
        for where, n in losses(report).most_common(12):
            print("%9d  %s" % (n, where))
    sys.exit(1 if bad else 0)


main()
