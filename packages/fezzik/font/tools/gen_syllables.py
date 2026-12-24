#!/usr/bin/env python3
"""Writes ../syllable_data.lphc: what the shapers of Indic scripts know about characters and syllables.

usage: gen_syllables.py UCD_DIR HARFBUZZ_SRC_DIR

The classes of characters come from HarfBuzz's generators run on the Unicode Character Database, the syllable machines from
the grammars in HarfBuzz's Ragel files, which this script turns into minimal state tables.
"""
import contextlib, io, os, re, sys, types
from unittest import mock

ucd, hb = sys.argv[1], sys.argv[2]


def run_generator(name, files):
    """Runs a HarfBuzz generator and returns its globals."""
    path = os.path.join(hb, name)
    scope = {'__name__': 'generator', '__doc__': ''}
    argv, sys.argv = sys.argv, [path] + files
    with mock.patch.dict(sys.modules, {'packTab': mock.MagicMock()}), contextlib.redirect_stdout(io.StringIO()):
        try:
            exec(compile(open(path, encoding='utf-8').read(), path, 'exec'), scope)
        except Exception as e:  # The printing part does not work with the mock; the data is complete by then.
            print('note:', name, 'stopped with', repr(e)[:80], file=sys.stderr)
    sys.argv = argv
    return scope


def u(name):
    return os.path.join(ucd, name)


def grammar(shaper):
    text = open(os.path.join(hb, 'hb-ot-shaper-%s-machine.rl' % shaper), encoding='utf-8').read()
    exports = {m[0]: int(m[1]) for m in re.findall(r'^export\s+(\w+)\s*=\s*(\d+)\s*;', text, re.M)}
    body = '\n'.join(line.split('#')[0] for line in text[text.index('\nexport '):text.index('}%%', text.index('\nexport '))].splitlines())
    head, main = body.split('main :=')
    rules = {}
    for name, value in re.findall(r'(\w+)\s*=\s*([^;]*);', re.sub(r'export[^;]*;', '', head)):
        rules[name] = value
    patterns = re.findall(r'^\s*(.+?)\s*=>\s*\{\s*found_syllable\s*\((\w+)\)', main, re.M)
    kinds = re.search(r'enum\s+\w+\s*\{(.*?)\}', text, re.S).group(1)
    kinds = [k.strip() for k in kinds.split(',') if k.strip()]
    return exports, rules, patterns, kinds


class Nfa:
    def __init__(self, exports, rules):
        self.exports, self.rules = exports, rules
        self.edges, self.eps = [], []

    def state(self):
        self.edges.append([])
        self.eps.append([])
        return len(self.eps) - 1

    def parse(self, text):
        tokens = re.findall(r'\w+|[()|*+?.]', text)
        pos = [0]

        def alt():
            a, b = self.state(), self.state()
            while True:
                s, e = seq()
                self.eps[a].append(s)
                self.eps[e].append(b)
                if pos[0] < len(tokens) and tokens[pos[0]] == '|':
                    pos[0] += 1
                else:
                    return a, b

        def seq():
            s = e = self.state()
            while pos[0] < len(tokens) and tokens[pos[0]] not in '|)':
                if tokens[pos[0]] == '.':
                    pos[0] += 1
                    continue
                a, b = atom()
                while pos[0] < len(tokens) and tokens[pos[0]] in '*+?':
                    op = tokens[pos[0]]
                    pos[0] += 1
                    c, d = self.state(), self.state()
                    self.eps[c].append(a)
                    self.eps[b].append(d)
                    if op in '*?':
                        self.eps[c].append(d)
                    if op in '*+':
                        self.eps[b].append(a)
                    a, b = c, d
                self.eps[e].append(a)
                e = b
            return s, e

        def atom():
            t = tokens[pos[0]]
            pos[0] += 1
            if t == '(':
                r = alt()
                pos[0] += 1
                return r
            if t in self.exports:
                a, b = self.state(), self.state()
                self.edges[a].append((self.exports[t], b))
                return a, b
            if t == 'any':
                a, b = self.state(), self.state()
                self.edges[a].append((None, b))
                return a, b
            return self.parse(self.rules[t])

        r = alt()
        assert pos[0] == len(tokens), text
        return r


def machine(shaper):
    """The table of a scanner: rows of states, each with what it accepts (kind + 1) and the next state for each symbol."""
    exports, rules, patterns, kinds = grammar(shaper)
    nfa = Nfa(exports, rules)
    start = nfa.state()
    accept = {}
    for order, (text, kind) in enumerate(patterns):
        a, b = nfa.parse(text)
        nfa.eps[start].append(a)
        accept[b] = (order, kinds.index(kind))
    symbols = sorted(set(exports.values()))

    def close(states):
        out, todo = set(states), list(states)
        while todo:
            for t in nfa.eps[todo.pop()]:
                if t not in out:
                    out.add(t)
                    todo.append(t)
        return frozenset(out)

    ids, rows, todo = {close([start]): 0}, [], [close([start])]
    for s in todo:
        hits = sorted(accept[t] for t in s if t in accept)
        row = [hits[0][1] + 1 if hits else 0]
        for c in symbols:
            t = close([n for q in s for (v, n) in nfa.edges[q] if v is None or v == c])
            if not t:
                row.append(-1)
                continue
            if t not in ids:
                ids[t] = len(ids)
                todo.append(t)
            row.append(ids[t])
        rows.append(row)
    # Minimise by splitting classes until nothing changes.
    klass = [r[0] for r in rows]
    while True:
        seen, new = {}, []
        for i, r in enumerate(rows):
            key = (klass[i],) + tuple(klass[t] if t >= 0 else -1 for t in r[1:])
            new.append(seen.setdefault(key, len(seen)))
        if len(seen) == len(set(klass)):
            break
        klass = new
    klass = new
    out = {}
    for i, r in enumerate(rows):
        out[klass[i]] = [r[0]] + [klass[t] if t >= 0 else -1 for t in r[1:]]
    assert klass[0] == 0
    return symbols, [out[i] for i in range(len(out))], kinds


def runs(data, default):
    text, last = [], default
    top = max(data)
    for cp in range(top + 2):
        v = data.get(cp, default)
        if v != last:
            text.append('%05x%02x%x' % (cp, v[0], v[1]))
            last = v
    return ''.join(text)


indic = run_generator('gen-indic-table.py', [u('IndicSyllabicCategory.txt'), u('IndicPositionalCategory.txt'), u('Blocks.txt')])
ms = os.path.join(hb, 'ms-use')
use = run_generator('gen-use-table.py', [u('IndicSyllabicCategory.txt'), u('IndicPositionalCategory.txt'), u('ArabicShaping.txt'),
    u('DerivedCoreProperties.txt'), u('UnicodeData.txt'), u('Blocks.txt'), u('Scripts.txt'),
    os.path.join(ms, 'IndicSyllabicCategory-Additional.txt'), os.path.join(ms, 'IndicPositionalCategory-Additional.txt')])

POSITIONS = ['START', 'RA_TO_BECOME_REPH', 'PRE_M', 'PRE_C', 'BASE_C', 'AFTER_MAIN', 'ABOVE_C', 'BEFORE_SUB', 'BELOW_C', 'AFTER_SUB',
    'BEFORE_POST', 'POST_C', 'AFTER_POST', 'SMVD', 'END']
categories = {'VD': 9}
for s in ('indic', 'khmer', 'myanmar'):
    for k, v in grammar(s)[0].items():
        categories.setdefault(k, v)
table = dict(indic['indic_data'])
table.update(indic['singles'])
indic_text = runs({cp: (categories[c], POSITIONS.index(p)) for cp, (c, p, _) in table.items()}, (0, 14))
use_exports = grammar('use')[0]
use_text = runs({cp: (use_exports[v[0]], 0) for cp, v in use['use_data'].items()}, (0, 0))

out = ['@mode(host.native)', '', '# Generated by tools/gen_syllables.py from the Unicode Character Database and HarfBuzz ("Old MIT" licence); do not edit.', '']


def text_const(name, text, note):
    out.append('# ' + note)
    out.append('pub const %s: string = "%s";' % (name, text))
    out.append('')


for i, p in enumerate(POSITIONS):
    out.append('pub const POS_%s: int = %d;' % (p, i))
out.append('')
RECORDS = 'Runs of characters: 5 hexadecimal digits for the first, 2 for the category, 1 for the position.'
text_const('INDIC_RUNS', indic_text, RECORDS)
text_const('USE_RUNS', use_text, RECORDS)
for s in ('indic', 'khmer', 'myanmar', 'use'):
    symbols, rows, kinds = machine(s)
    name = s.upper()
    print(s, len(rows), 'states', len(symbols), 'symbols', file=sys.stderr)
    prefix = os.path.commonprefix([k for k in kinds])
    out.append('# The syllable machine for %s. Kinds: %s.' % (s, ', '.join('%d %s' % (i, k[len(prefix):].replace('_', ' ')) for i, k in enumerate(kinds))))
    out.append('pub const %s_SYMBOLS: int = %d;' % (name, len(symbols)))
    columns = ['00'] * 64
    for i, c in enumerate(symbols):
        columns[c] = '%02x' % (i + 1)
    text_const(name + '_COLUMNS', ''.join(columns), 'For each category, 2 digits for its column.')
    cells = ['%02x' % (c if j == 0 else c + 1) for r in rows for j, c in enumerate(r)]
    assert len(rows) < 255
    text_const(name + '_STATES', ''.join(cells), 'For each state: what it accepts (kind + 1) and the next states (+ 1), 2 digits each.')

here = os.path.dirname(os.path.abspath(__file__))
open(os.path.join(here, '..', 'syllable_data.lphc'), 'w').write('\n'.join(out).rstrip() + '\n')
