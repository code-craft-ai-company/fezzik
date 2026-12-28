#!/usr/bin/env python3
"""fields.py [DIR...]: lists every field of a class that has the name of a field of any of its parents (default: packages and app). Exit 1 if
there is one.

Loup takes such a class without a word. With the same type both are one field; with another type native code ends with a segmentation fault.
"""
import pathlib, re, sys
CLASS = re.compile(r'^(?:pub )?(?:(?:abstract|final|open|sealed) )*class (\w+)(?:\[[^\]]*\])?(?:\s*\([^)]*\))?\s*(?::\s*(\w+))?')
FIELD = re.compile(r'^    (?:(?:pub|protected|private|static|weak|unowned) )*(?:var|let) (\w+)\s*(?::\s*([^=]+?))?\s*(?:=.*)?;?\s*$')
ROOT = pathlib.Path(__file__).resolve().parent.parent
classes = {}
for top in sys.argv[1:] or [ROOT / 'packages', ROOT / 'app']:
    for f in sorted(pathlib.Path(top).rglob('*')):
        if f.suffix not in ('.lphc', '.loup', '.lpscr') or not f.is_file(): continue
        inside = None; quoted = False
        for n, l in enumerate(f.read_text(errors='replace').split('\n'), 1):
            was = quoted
            if l.count('"""') % 2: quoted = not quoted
            if was: continue
            m = CLASS.match(l)
            if m:
                inside = {'file': f, 'parent': m[2], 'fields': {}}
                classes.setdefault(m[1], []).append(inside)
                if '}' in l and l.count('{') == l.count('}'):
                    for k, t in re.findall(r'(?:var|let) (\w+)\s*:\s*([^=;]+)', l): inside['fields'][k] = (n, t.strip())
                    inside = None
                continue
            if l.startswith('}'): inside = None
            m = inside is not None and FIELD.match(l)
            if m: inside['fields'][m[1]] = (n, (m[2] or '?').strip())
def parent(c):
    all_ = classes.get(c['parent'] or '', [])
    same = [p for p in all_ if p['file'] == c['file']]
    return (same or all_ or [None])[0]
found = 0
for name, cs in classes.items():
    for c in cs:
        p = parent(c); pn = c['parent']; seen = 0
        while p and p is not c and seen < 60:
            for k in c['fields'].keys() & p['fields'].keys():
                found += 1; a, b = c['fields'][k], p['fields'][k]
                print(f"{c['file']}:{a[0]}: {name}.{k}: {a[1]}  hides {pn}.{k}: {b[1]} ({p['file'].name}:{b[0]})")
            pn = p['parent']; p = parent(p); seen += 1
print(f"{sum(map(len, classes.values()))} classes, {found} hidden fields")
sys.exit(1 if found else 0)
