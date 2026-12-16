"""Reading the vertical lists dumped by layout/lrlayout.lua (<job>.lrdump)."""
import json
import sys


def pt(sp):
    return sp / 65536


def parse(path):
    """Yield (page number, size, nodes, outputpenalty, rest) for every page;
    rest (measure mode) holds the discardable nodes after the break, or None."""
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
                cur, rest = page[2], None
            elif k == 'REST':
                cur = rest = []
            elif k == 'END':
                yield page[0], page[1], page[2], int(w[1]), rest
                page = None
            elif k == 'B':
                cur.append(('B', int(w[1]), int(w[2]), w[3] if len(w) > 3 else ''))
            elif k == 'G':
                cur.append(('G',) + tuple(int(x) for x in w[1:7]))
            elif k == 'K':
                cur.append(('K', int(w[1])))
            elif k == 'P':
                cur.append(('P', int(w[1])))
            elif k == 'M':
                cur.append(('M', w[1]))
            elif k == 'W':
                cur.append(('W',))


def strip_topskip(nodes):
    """Remove the \\topskip glue, put before the first box of the page."""
    for i, x in enumerate(nodes):
        if x[0] == 'B':
            break
        if x[0] == 'G' and x[6] == 10:
            return nodes[:i] + nodes[i + 1:]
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
    segments, cur, last_penalty, last_rest = [], [], 10000, None
    for _, _, nodes, penalty, rest in parse(path):
        if penalty < -10000:
            continue  # LaTeX's internal output (\clearpage, paracol): not a page
        if cur and last_penalty == 'J':
            pass  # broken before a piece in measure mode: nothing was discarded
        elif cur:
            # a giant page ended naturally: put back what was discarded at
            # the break (the material arriving after the output is lost)
            print(f'warning: {path}: giant page broken at penalty {last_penalty}', file=sys.stderr)
            if last_rest:
                if last_penalty != 10000 and last_rest[0] == ('P', 10000):
                    last_rest = [('P', last_penalty)] + last_rest[1:]
                cur += last_rest
            elif last_penalty == 10000:
                # older dumps: the glue of the break was a breakpoint, keep one
                cur.append(('G', 0, 0, 0, 0, 0, 0))
            else:
                cur.append(('P', last_penalty))
                if cur[-2] == needspace_nodes()[0] and last_penalty == -100:
                    cur += needspace_nodes()[2:]
        if ('M', 'J') in nodes[-2:]:
            # see lrlayout.mark (older dumps: the piece marker may follow)
            cur += strip_topskip([x for x in nodes if x != ('M', 'J')])
            last_penalty, last_rest = 'J', None
            continue
        cur += strip_topskip(nodes)
        last_penalty, last_rest = penalty, rest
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
    for num, size, nodes, penalty, _ in parse(path):
        if penalty >= -10000:
            pages[num] = (size, nodes, penalty)
    return pages


def read_config(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)
