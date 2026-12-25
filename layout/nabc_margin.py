"""List the NABC glyphs (grehartker font) that stick out of the text block."""
import sys, collections
import pymupdf
pdf, tol = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
doc = pymupdf.open(pdf)
glyphs = []  # (page index, font, x0, x1, y0)
for i, page in enumerate(doc):
    for b in page.get_text('rawdict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                for ch in s['chars']:
                    x0, y0, x1, y1 = ch['bbox']
                    glyphs.append((i, s['font'], x0, x1, y0))
# text block per parity of the page index, from the body text (Charis): the most
# frequent left and right edges (justified lines), so that a line sticking out
# does not move the edge
lefts, rights = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
for i, f, x0, x1, y in glyphs:
    if 'Charis' in f:
        lefts[i % 2][round(x0)] += 1
        rights[i % 2][round(x1)] += 1
edges = {k: [min(x for x, n in lefts[k].items() if n >= lefts[k].most_common(1)[0][1] / 10),
             max(x for x, n in rights[k].items() if n >= rights[k].most_common(1)[0][1] / 10) + 0.5]
         for k in lefts}
print('text block (pt):', {k: [round(a, 1) for a in v] for k, v in edges.items()})
out = collections.defaultdict(float)
for i, f, x0, x1, y in glyphs:
    if 'hartker' in f:
        l, r = edges[i % 2]
        over = max(l - x0, x1 - r)
        if over > tol:
            key = (i + 1, 'droite' if x1 > r else 'gauche', round(y))
            out[key] = max(out[key], over)
for (p, side, y), over in sorted(out.items()):
    print(f'p. {p:3d} ({doc[p-1].get_label() or p})  {side:6}  y={y:4d}  dépasse de {over:.1f} pt')
print(len(out), 'dépassements')
