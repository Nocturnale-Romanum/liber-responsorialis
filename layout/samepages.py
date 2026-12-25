#!/usr/bin/env python3
"""Do two compilations of a volume have the same pagination? Compares, page by
page, the boxes (lines of text or of score, illustrations) and the markers of
two dumps:
    python3 layout/samepages.py <a.lrdump> <b.lrdump>
Prints the differing pages, or "same pagination"."""
import sys
sys.path.insert(0, 'layout')
import lrdump


def summary(path):
    pages = lrdump.read_pages(path)
    out = {}
    for num, (size, nodes, pen) in pages.items():
        boxes = sum(1 for x in nodes if x[0] == 'B')
        marks = [x[1] for x in nodes if x[0] == 'M']
        out[num] = (boxes, marks)
    return out


a, b = summary(sys.argv[1]), summary(sys.argv[2])
diff = [n for n in sorted(set(a) | set(b)) if a.get(n) != b.get(n)]
print(f'{len(a)} and {len(b)} pages')
for n in diff[:20]:
    print(f'p. {n}: {a.get(n)} / {b.get(n)}')
print('same pagination' if not diff else f'{len(diff)} pages differ')
