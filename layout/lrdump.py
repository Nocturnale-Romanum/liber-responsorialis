"""Reading the vertical lists dumped by layout/lrlayout.lua (<job>.lrdump)."""
import json


def pt(sp):
    return sp / 65536


def parse(path):
    """Yield (page number, size, nodes, outputpenalty) for every page."""
    page = None
    with open(path, encoding='utf-8') as f:
        for line in f:
            w = line.split()
            if not w:
                continue
            k = w[0]
            if k == 'VSIZE':
                continue
            if k == 'PAGE':
                page = (int(w[1]), int(w[2]), [])
            elif k == 'END':
                yield page[0], page[1], page[2], int(w[1])
                page = None
            elif k == 'B':
                page[2].append(('B', int(w[1]), int(w[2]), w[3] if len(w) > 3 else ''))
            elif k == 'G':
                page[2].append(('G',) + tuple(int(x) for x in w[1:7]))
            elif k == 'K':
                page[2].append(('K', int(w[1])))
            elif k == 'P':
                page[2].append(('P', int(w[1])))
            elif k == 'M':
                page[2].append(('M', w[1]))
            elif k == 'W':
                page[2].append(('W',))


def strip_topskip(nodes):
    if nodes and nodes[0][0] == 'G' and nodes[0][6] == 10:
        return nodes[1:]
    return nodes


def substantial(nodes):
    return sum(x[1] + x[2] for x in nodes if x[0] == 'B') > 65536


# \needspace{8\baselineskip} in \feast: \vskip 0pt plus D \penalty-100
# \vskip 0pt plus -D \vskip D \penalty9999 \vskip -D \vskip 0pt
NEEDSPACE = 7486856


def needspace_nodes(d=NEEDSPACE):
    return [('G', 0, d, 0, 0, 0, 0), ('P', -100), ('G', 0, -d, 0, 0, 0, 0),
            ('G', d, 0, 0, 0, 0, 0), ('P', 9999), ('G', -d, 0, 0, 0, 0, 0),
            ('G', 0, 0, 0, 0, 0, 0)]


def with_needspace(nodes):
    """Measure-mode dumps made while \\needspace was disabled lack its nodes,
    which follow the feast marker: put them back."""
    out = []
    for k, x in enumerate(nodes):
        out.append(x)
        if x[0] == 'M' and x[1].startswith('F:'):
            if ('P', 9999) not in nodes[k + 1:k + 12]:
                out += needspace_nodes()
    return out


def read_segments(path):
    """Concatenate the giant pages of a measure-mode dump into segments,
    a segment ending at each forced break (\\newpage in the source)."""
    segments, cur = [], []
    for _, _, nodes, penalty in parse(path):
        if penalty < -10000:
            continue  # LaTeX's internal output (\clearpage, paracol): not a page
        if cur:
            # a giant page ended naturally: the glue discarded at the break
            # was a breakpoint, keep one
            cur.append(('G', 0, 0, 0, 0, 0, 0))
        cur += strip_topskip(nodes)
        if penalty <= -10000:
            if substantial(cur):
                segments.append(cur)
            cur = []
    if substantial(cur):
        segments.append(cur)
    return [with_needspace(s) for s in segments]


def read_pages(path):
    """Pages of a normal compilation, the last shipment of each page number winning."""
    pages = {}
    for num, size, nodes, penalty in parse(path):
        if penalty >= -10000:
            pages[num] = (size, nodes, penalty)
    return pages


def read_config(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)
