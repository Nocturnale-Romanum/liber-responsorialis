#!/usr/bin/env python3
"""Page numbers of references (\\respref, \\velalius...) for the measure.

The rubrics that cite a page change length with its number ("pag. 99" may
fit on a line where "pag. 353" does not), so the measure must be done with
the page numbers of the planned layout. Two commands:

  write AUX PAGES OUT   copy AUX to OUT with the page of every label set to
                        the page planned for its marker (plan.py --pages);
                        a label without marker is shifted like the planned
                        label before it
  diff OLD NEW          list the titles and pieces whose measured lines
                        differ between two measure dumps
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lrdump  # noqa: E402

LABEL = re.compile(r'^(\\newlabel\{([^}]*)\}\{\{[^}]*\}\{)(\d+)(\}.*)$')


def read_pages(path):
    """Planned page of each label, from the marker keys written by plan.py."""
    pages = {}
    with open(path) as f:
        for line in f:
            key, p = line.split()
            kind, _, rest = key.partition(':')
            if kind == 'S':
                pages.setdefault(rest, int(p))
            elif kind == 'F':
                pages.setdefault(rest.split(':', 1)[0], int(p))
    return pages


def write(aux, pages_path, out):
    pages = read_pages(pages_path)
    shift = 0
    lines = []
    with open(aux) as f:
        for line in f:
            m = LABEL.match(line)
            if m:
                old = int(m.group(3))
                new = pages.get(m.group(2))
                if new is None:
                    new = old + shift
                else:
                    shift = new - old
                line = f'{m.group(1)}{new}{m.group(4)}\n'
            lines.append(line)
    with open(out, 'w') as f:
        f.writelines(lines)


def blocks(path):
    """Measured lines under each marker: key -> tuple of (height, depth)."""
    res = {}
    for seg in lrdump.read_segments(path):
        key = None
        for x in seg:
            if x[0] == 'M':
                key = x[1]
                res.setdefault(key, [])
            elif x[0] == 'B' and key is not None:
                res[key].append((x[1], x[2]))
    return {k: tuple(v) for k, v in res.items()}


def diff(old, new):
    a, b = blocks(old), blocks(new)
    for key in b:
        if key in a and a[key] != b[key]:
            ha = sum(h + d for h, d in a[key]) / 65536
            hb = sum(h + d for h, d in b[key]) / 65536
            print(f'{key:28} lines {len(a[key])} -> {len(b[key])}  height {ha:.1f} -> {hb:.1f} pt')


if __name__ == '__main__':
    if len(sys.argv) == 5 and sys.argv[1] == 'write':
        write(*sys.argv[2:])
    elif len(sys.argv) == 4 and sys.argv[1] == 'diff':
        diff(*sys.argv[2:])
    else:
        sys.exit(__doc__)
