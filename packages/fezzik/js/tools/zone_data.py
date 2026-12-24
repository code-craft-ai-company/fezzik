#!/usr/bin/env python3
"""zone_data.py > ../zone_data.lphc: the time zones of the IANA database (public domain), from this machine's /usr/share/zoneinfo.

Each row: the names, those that people use now first; "|"; the rule that holds after the last change, as POSIX writes it, without the
names of its times; "|"; the changes that no rule tells, from 1970 on (before that a zone has the offset it had then): how many quarters of an hour after the last one, and the minutes
that local time is ahead of UTC from then on, both in base 36, parted by ","; "|"; the countries of the first names, "-" for none.
"""
import calendar
import datetime
import os
import re
import struct
import sys

BASE = "/usr/share/zoneinfo"
SINCE = 0


def read(path):
    b = open(path, "rb").read()
    if b[:4] != b"TZif":
        return None

    def head(o):
        return struct.unpack(">6l", b[o + 20:o + 44])
    isut, isstd, leap, times, types, chars = head(0)
    o = 44 + times * 5 + types * 6 + chars + leap * 8 + isstd + isut
    isut, isstd, leap, times, types, chars = head(o)
    o += 44
    at = struct.unpack(">%dq" % times, b[o:o + 8 * times])
    o += 8 * times
    which = b[o:o + times]
    o += times
    kinds = [struct.unpack(">lbB", b[o + 6 * i:o + 6 * i + 6]) for i in range(types)]
    rule = b.rstrip(b"\n").split(b"\n")[-1].decode()
    return list(zip(at, [kinds[i][0] for i in which])), kinds[0][0], re.sub(r"<[^>]*>|[A-Za-z]{3,}", "", rule)


def minutes(s):
    m = re.fullmatch(r"([+-]?)(\d+)(?::(\d+))?(?::\d+)?", s)
    v = int(m[2]) * 60 + int(m[3] or 0)
    return -v if m[1] == "-" else v


def expand(rule, year):
    """The changes of a rule in a year: (seconds, offset in minutes)."""
    m = re.fullmatch(r"([+-]?[\d:]+)([+-]?[\d:]+)?,(.*),(.*)", rule)
    if not m:
        return []
    std = -minutes(m[1])
    dst = -minutes(m[2]) if m[2] else std + 60
    out = []
    for text, before, after in ((m[3], std, dst), (m[4], dst, std)):
        date, _, time = text.partition("/")
        if date[0] == "J":
            day = datetime.date(year, 1, 1) + datetime.timedelta(int(date[1:]) - 1 + (calendar.isleap(year) and int(date[1:]) >= 60))
        else:
            month, week, weekday = map(int, date[1:].split("."))
            first = datetime.date(year, month, 1)
            day = first + datetime.timedelta((weekday - (first.weekday() + 1)) % 7 + 7 * (week - 1))
            while day.month != month:
                day -= datetime.timedelta(7)
        out.append((calendar.timegm(day.timetuple()) + (minutes(time) if time else 120) * 60 - before * 60, after))
    return sorted(out)


def base36(n):
    s, m = "", abs(n)
    while True:
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[m % 36] + s
        m //= 36
        if not m:
            return ("-" if n < 0 else "") + s


def main():
    links = {}
    if os.path.exists(BASE + "/tzdata.zi"):
        for line in open(BASE + "/tzdata.zi"):
            if line.startswith("L "):
                links[line.split()[2]] = line.split()[1]
    rows = {}
    for folder, _, files in os.walk(BASE):
        for f in files:
            name = os.path.relpath(os.path.join(folder, f), BASE)
            if name.startswith(("posix", "right")) or name in ("localtime", "Factory", "posixrules"):
                continue
            got = read(os.path.join(folder, f))
            if got is None:
                continue
            all_, first, rule = got
            before = [x for t, x in all_ if t < SINCE]
            now = round((before[-1] if before else first) / 60)
            kept = [(SINCE, now)]
            for t, x in all_:
                if t >= SINCE and round(x / 60) != kept[-1][1]:
                    kept.append((t, round(x / 60)))
            told = {c for y in range(1970, 2045) for c in expand(rule, y)}
            # One change of the rule stays: the rule holds after it.
            while len(kept) > 2 and kept[-1] in told and kept[-2] in told:
                kept.pop()
            out, last = [], SINCE
            for t, x in kept:
                out += [base36(round((t - last) / 900)), base36(x)]
                last += round((t - last) / 900) * 900
            rows.setdefault((rule, ",".join(out)), []).append(name)
    # The old names that this machine has no file for.
    for names in rows.values():
        have = set(names)
        names += [n for n, target in links.items() if target in have and n not in have and not os.path.exists(os.path.join(BASE, n))]
    countries = {}
    for line in open(BASE + "/zone.tab"):
        if line[0] != "#":
            countries[line.split("\t")[2].strip()] = line[:2]
    version = open(BASE + "/tzdata.zi").readline().split()[-1] if os.path.exists(BASE + "/tzdata.zi") else "unknown"
    text = []
    for (rule, changes), names in sorted(rows.items(), key=lambda r: r[1]):
        names.sort(key=lambda n: (n in links and n not in countries, "/" not in n, n))
        text.append(" ".join(names) + "|" + rule + "|" + changes + "|" + " ".join(countries.get(n, "-") for n in names).rstrip(" -"))
    print("@mode(host.native)\n\n# Written by tools/zone_data.py, which says how a row is read: do not edit. From the IANA time zone database, version %s (public domain).\n" % version)
    print("## A row for each zone.\npub func zoneRows(): string {\n    return \"%s\";\n}" % "\\n".join(text))
    print("%d zones, %d rows, %d bytes" % (sum(map(len, rows.values())), len(rows), len("\n".join(text))), file=sys.stderr)


main()
