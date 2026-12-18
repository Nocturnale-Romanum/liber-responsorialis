#!/usr/bin/env python3
"""Plan the page breaks of a Liber Responsorialis volume.

Reads the vertical list dumped by a measure-mode compilation (see README.md),
simulates TeX's page builder, and chooses before which titles and pieces a
\\newpage is inserted, so as to minimise a cost made of page turns inside
pieces, pages, and blank space left at the bottom of pages once the aeration is spent. Writes layout/<jobname>.breaks.
"""
import argparse
import os
import re
import sys
from heapq import heappop, heappush

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lrdump  # noqa: E402

# --- costs -----------------------------------------------------------------
COSTS = {
    'turn_before_repetenda': 2,   # the repetenda sign is on the next page: one turn only
    'turn_before_verse': 15,   # the turn falls right before a verse
    'turn_other': 40,             # any other turn inside a piece
    'isolated_bottom_turn': 2,    # first line of a piece alone at the bottom of a turned page
    'isolated_top_turn': 30,      # last line of a piece alone at the top of a page after a turn
    'isolated_top_facing': 1,     # same, on a facing page
    'shrink_per_pt': 0.1,         # interline glue shrunk to fit the page (mild)
    'white_per_pt': 0.001,        # blank space left at the bottom once the aeration is spent
    'page': 8,                    # every page (Lagrange multiplier on the page count)
}
# in ferias, each turn costs one level less: other -> verse -> repetenda
FERIA_KIND = {'turn_other': 'turn_before_verse',
              'turn_before_verse': 'turn_before_repetenda',
              'turn_before_repetenda': 'turn_before_repetenda'}
# great feasts on a weekday (also with the EX prefix of the appendix), not
# treated as ferias; neither are feasts of the first class
WEEKDAY_FEASTS = ('Q6F5', 'Q6F6', 'Q6F7', 'H1F5', 'H2F6')


def is_feria(feast):
    """`feast` is the id of an F marker, code:level."""
    code, _, level = feast.partition(':')
    level = level.split('#', 1)[0]
    return (re.search('F[2-7]', code) is not None and level != '1'
            and code.removeprefix('EX') not in WEEKDAY_FEASTS)

# a title may end a page only above room for an illustration
ILLUSTRATION = round(40 / 25.4 * 72.27 * 65536)
MAXPITCH = 80 * 65536
TITLEROOM = round(10 / 25.4 * 72.27 * 65536)  # aeration around a score, above a title  # maximal distance between the baselines of two aerated staves

AWFUL, INF_BAD, DEPLORABLE, EJECT = 0x3FFFFFFF, 10000, 100000, -10000


def badness(t, s):
    """TeX's badness function (tex.web §108)."""
    if t == 0:
        return 0
    if s <= 0:
        return INF_BAD
    if t <= 7230584:
        r = (t * 297) // s
    elif s >= 1663497:
        r = t // (s // 297)
    else:
        r = t
    if r > 1290:
        return INF_BAD
    return (r * r * r + 0x20000) // 0x40000


class Geometry:
    def __init__(self, vsize, maxdepth, topskip, maxpitch):
        self.vsize, self.maxdepth, self.topskip, self.maxpitch = vsize, maxdepth, topskip, maxpitch


def build_page(nodes, start, geo, forced=None):
    """Run TeX's page builder from nodes[start].

    `forced` is the index of a marker before which a \\newpage is inserted.
    Returns (end, next_start, natural, room, fired): the page holds
    nodes[start:end], the next page starts at next_start, `natural` is the
    packed height of the page, `room` how much aeration its staves can take
    boxes, and `fired` the index at which TeX decided to break (the page
    overflowed there): a \\newpage before any marker up to `fired` wins over
    the natural break."""
    total = depth = 0
    stretch = shrink = 0
    fil = False
    empty = True
    best, least = None, AWFUL + 1
    prev_breakable = False  # previous node may precede a break (box or whatsit)
    i = start
    n = len(nodes)

    def try_break(idx, pi):
        nonlocal best, least
        if empty:
            return False
        goal = geo.vsize
        if total < goal:
            b = 0 if fil else badness(goal - total, stretch)
        elif total - goal > shrink:
            b = AWFUL
        else:
            b = badness(total - goal, shrink)
        if b < AWFUL:
            if pi <= EJECT:
                c = pi
            elif b < INF_BAD:
                c = b + pi
            else:
                c = DEPLORABLE
        else:
            c = b
        if c <= least:
            best, least = (idx, total + depth), c
        return c == AWFUL or pi <= EJECT

    fired = n
    while i < n:
        if forced is not None and i == forced and not empty:
            # \newpage: \vfil\penalty-10000 just before the marker; the
            # \vfil is itself a breakpoint and brings the last depth in
            if prev_breakable and try_break(i, 0):
                break
            total += depth
            depth = 0
            fil = True
            prev_breakable = False
            if try_break(i, EJECT):
                break
        node = nodes[i]
        k = node[0]
        if k == 'B':
            h, d = node[1], node[2]
            if empty:
                empty = False
                total = max(geo.topskip - h, 0)
            total += depth + h
            depth = d
            if depth > geo.maxdepth:
                total += depth - geo.maxdepth
                depth = geo.maxdepth
            prev_breakable = True
        elif k == 'M' or k == 'W':
            prev_breakable = True
        elif k == 'G':
            if empty:
                i += 1
                continue
            if prev_breakable and try_break(i, 0):
                break
            w, st, sto, sh, sho = node[1:6]
            total += depth + w
            depth = 0
            if sto > 0 and st > 0:
                fil = True
            else:
                stretch += st
            shrink += sh
            prev_breakable = False
        elif k == 'K':
            if empty:
                i += 1
                continue
            if i + 1 < n and nodes[i + 1][0] == 'G' and try_break(i, 0):
                break
            total += depth + node[1]
            depth = 0
            prev_breakable = False
        elif k == 'P':
            if empty:
                i += 1
                continue
            if node[1] < 10000 and try_break(i, node[1]):
                break
            prev_breakable = False
        i += 1
    else:
        # end of the segment: the page is shipped as it is
        best = (n, total + depth)
    if i < n:
        fired = i
    end, natural = best
    room = aeration_room(nodes, start, end, geo.maxpitch)
    if forced is not None and end == forced:
        nxt = forced
    else:
        nxt = end
    return end, nxt, natural, room, fired


STAFF = 30 * 65536  # a box taller than this is a line of score


def staff_gaps(nodes, start, end, maxpitch):
    """Intervals that take the aeration: (index of the glue, room). Between
    consecutive lines of score, the room left below the maximal pitch between
    baselines; between a line of score and another box (rubric, title), and
    above a feast or nocturn title, TITLEROOM."""
    gaps = {}
    prev, between, glue, title = None, 0, None, False
    for i in range(start, end):
        x = nodes[i]
        if x[0] == 'M' and x[1][0] in 'FN':
            title = True
        elif x[0] == 'B':
            if prev is not None and glue is not None:
                staff, pstaff = x[1] > STAFF, prev[1] > STAFF
                if staff and pstaff:
                    gaps[glue] = max(maxpitch - (prev[2] + between + x[1]), 0)
                elif staff or pstaff or title:
                    gaps[glue] = TITLEROOM
            prev, between, glue, title = x, 0, None, False
        elif x[0] in 'GK':
            between += x[1]
            if x[0] == 'G' and x[3] == 0:
                glue = i
    return list(gaps.items())


def aeration_room(nodes, start, end, maxpitch):
    return sum(r for _, r in staff_gaps(nodes, start, end, maxpitch))


class Segment:
    """A run of material between two source-level forced breaks."""

    def __init__(self, nodes):
        self.nodes = nodes
        self.markers = [i for i, x in enumerate(nodes) if x[0] == 'M']
        # piece membership of each line box, and line features
        self.piece_of = {}     # box index -> (piece key, line number)
        self.pieces = {}       # piece key -> list of box indices
        self.feria = set()     # pieces of a feria
        cur = feast = None
        for i, x in enumerate(nodes):
            if x[0] == 'M':
                kind = x[1].split(':', 1)[0]
                if kind == 'F':
                    feast = x[1][2:]
                elif kind == 'S':
                    cur = x[1][2:]
                    self.pieces[cur] = []
                    if feast and is_feria(feast):
                        self.feria.add(cur)
                elif kind == 'E':
                    cur = None
            elif x[0] == 'B' and cur is not None:
                self.piece_of[i] = (cur, len(self.pieces[cur]))
                self.pieces[cur].append(i)
        self.breakable = [i for i in self.markers if nodes[i][1][0] in 'SFN']


def turn_cost(seg, end, nxt, turned):
    """Cost of a page break between nodes[:end] and nodes[nxt:]."""
    nodes = seg.nodes
    last = next((i for i in range(end - 1, -1, -1) if nodes[i][0] == 'B'), None)
    first = next((i for i in range(nxt, len(nodes)) if nodes[i][0] == 'B'), None)
    if last is None or first is None:
        return 0, None
    a, b = seg.piece_of.get(last), seg.piece_of.get(first)
    if not a or not b or a[0] != b[0]:
        return 0, None
    piece, la = a
    lines = seg.pieces[piece]
    lb = b[1]
    cost, kind = 0, None
    if turned:
        dline = next((k for k, idx in enumerate(lines) if 'D' in nodes[idx][3]), None)
        if dline is not None and lb <= dline:
            kind = 'turn_before_repetenda'
        elif 'V' in nodes[lines[lb]][3]:
            kind = 'turn_before_verse'
        else:
            kind = 'turn_other'
        cost += COSTS[FERIA_KIND[kind] if piece in seg.feria else kind]
        if la == 0:
            cost += COSTS['isolated_bottom_turn']
        if lb == len(lines) - 1:
            cost += COSTS['isolated_top_turn']
    elif lb == len(lines) - 1:
        cost += COSTS['isolated_top_facing']
    return cost, (piece, kind)


def orphan_title(seg, start, end):
    """True if the page ends after a title that is not followed, on the same
    page, by the first line of a piece (or by the end of its feast)."""
    nodes = seg.nodes
    last_title = None
    for i in range(start, end):
        x = nodes[i]
        if x[0] == 'M' and x[1][0] in 'FN':
            last_title = i
        elif x[0] == 'B' and last_title is not None and i in seg.piece_of:
            last_title = None
    if last_title is None:
        return False
    # the marker alone at the bottom: the title itself opens the next page
    if not any(nodes[i][0] == 'B' and nodes[i][1] > 0 for i in range(last_title, end)):
        return False
    # a feast without any piece before the next title is complete if its
    # material ends on this page
    for j in range(end, len(nodes)):
        x = nodes[j]
        if x[0] == 'M' and x[1][0] == 'F':
            return False
        if x[0] == 'M' and x[1][0] == 'N':
            return True
        if x[0] == 'M' and x[1][0] == 'S':
            return True
        if x[0] == 'B':
            return True
    return False


def detached_rubric(seg, end, nxt):
    """True if the break separates a score from its \\velalius rubric (V
    marker), which must stay attached to it."""
    nodes = seg.nodes
    last = next((i for i in range(end - 1, -1, -1) if nodes[i][0] == 'B'), -1)
    first = next((i for i in range(nxt, len(nodes)) if nodes[i][0] == 'B'), len(nodes))
    return any(nodes[i][0] == 'M' and nodes[i][1].startswith('V:') for i in range(last + 1, first))


def detached_lead_in(seg, end, nxt):
    """True if the next page opens with the first line of a piece and this
    page ends with a rubric (R marker) introducing it."""
    nodes = seg.nodes
    first = next((i for i in range(nxt, len(nodes)) if nodes[i][0] == 'B'), None)
    if first is None or seg.piece_of.get(first, (None, -1))[1] != 0:
        return False
    for i in range(first - 1, -1, -1):
        x = nodes[i]
        if x[0] == 'B' and x[1] > STAFF:
            return False
        if x[0] == 'M' and x[1].startswith('R:'):
            return any(nodes[j][0] == 'B' for j in range(i, end))
    return False


def page_cost(geo, natural, room):
    """Blank space left at the bottom once the staves are aerated, and
    interline space shrunk to fit the page."""
    white = max(geo.vsize - natural - room, 0)
    shrunk = max(natural - geo.vsize, 0)
    return (white * COSTS['white_per_pt'] + shrunk * COSTS['shrink_per_pt']) / 65536


def plan_segment(seg, geo, first_page, end_parity=None):
    """Dynamic programming over page starts. Returns, for each parity of the
    last page, (cost, pages, breaks, turns).

    A state is (start index, page parity, lo): a page that ends naturally
    forbids any \\newpage at the markers up to the point where TeX decided to
    break it (lo), since TeX would have broken there instead."""
    nodes = seg.nodes
    start = (0, first_page % 2, 0)
    best = {start: (0.0, 0, None, None)}
    results = {}
    cache = {}
    # transitions always move forward: processing states by increasing start
    # index settles each of them before it is expanded
    heap = [start]
    done = set()
    while heap:
        state = heappop(heap)
        if state in done:
            continue
        done.add(state)
        s, par, lo = state
        cost, pages, _, _ = best[state]
        if s >= len(nodes) or all(x[0] != 'B' for x in nodes[s:]):
            prev = results.get(par)
            if prev is None or cost < prev[0]:
                results[par] = (cost, pages, state)
            continue
        key = (s, None)
        if key not in cache:
            cache[key] = build_page(nodes, s, geo)
        nat_end, nat_next, natural, gaps, fired = cache[key]
        if any(nat_next < m <= fired for m in seg.breakable):
            nat_lo = fired
        else:
            nat_lo = 0
        options = [(nat_end, nat_next, natural, gaps, None, nat_lo)]
        for m in seg.breakable:
            if s < m <= fired and m > lo:
                if not any(nodes[j][0] == 'B' for j in range(s, m)):
                    continue
                k2 = (s, m)
                if k2 not in cache:
                    cache[k2] = build_page(nodes, s, geo, forced=m)
                e, nx, nt, gp, _ = cache[k2]
                if e == m:
                    options.append((e, nx, nt, gp, m, 0))
        for e, nx, nt, gp, forced, nlo in options:
            if nx <= s:
                continue
            if orphan_title(seg, s, e) and (geo.vsize - nt - gp < ILLUSTRATION
                                            or not any(nodes[j][0] == 'B' and nodes[j][1] > STAFF
                                                       for j in range(s, e))):
                continue
            if detached_rubric(seg, e, nx) or detached_lead_in(seg, e, nx):
                continue
            c = COSTS['page'] + page_cost(geo, nt, gp)
            tc, _ = turn_cost(seg, e, nx, turned=(par == 1))
            c += tc
            nstate = (nx, 1 - par, nlo)
            val = (cost + c, pages + 1, state, forced)
            if nstate not in best or val[0] < best[nstate][0]:
                best[nstate] = val
                heappush(heap, nstate)
    return best, results


def backtrack(best, final_state):
    breaks, pages = [], []
    st = final_state
    while best[st][2] is not None:
        _, _, prev, forced = best[st]
        if forced is not None:
            breaks.append(forced)
        pages.append(prev[0])
        st = prev
    return list(reversed(breaks)), list(reversed(pages))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('dump', help='<job>.lrdump of a measure-mode compilation')
    ap.add_argument('--job', required=True, help='jobname of the real volume (names the .breaks file)')
    ap.add_argument('--config', default=None, help='layout/<volume>.cfg: fixed blocks and constraints')
    ap.add_argument('--page-cost', type=float, default=COSTS['page'])
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--pages', default=None, help='write the planned page of each marker to this file')
    args = ap.parse_args()
    COSTS['page'] = args.page_cost

    cfg = lrdump.read_config(args.config) if args.config else {}
    geo = Geometry(cfg.get('vsize', 33191302), cfg.get('maxdepth', 360448),
                   cfg.get('topskip', 720896), cfg.get('maxpitch', MAXPITCH))
    segs = [Segment(n) for n in lrdump.read_segments(args.dump)]
    # consecutive fixed segments (no title or piece of their own, or listed in
    # the configuration) form fixed blocks whose page count is given by the
    # configuration, in order
    fixed_markers = tuple(cfg.get('fixed_markers', []))
    def is_fixed(seg):
        keys = [seg.nodes[i][1] for i in seg.markers]
        return not any(k[0] in 'SFN' for k in keys) or any(k.startswith(fixed_markers) for k in keys)
    units = []
    for seg in segs:
        if is_fixed(seg):
            if units and units[-1][0] == 'fixed':
                units[-1][1].append(seg)
            else:
                units.append(('fixed', [seg]))
        else:
            units.append(('plan', seg))
    runs = list(cfg.get('fixed_runs', []))
    if cfg.get('tail_pages') and units and units[-1][0] == 'fixed':
        units.pop()  # the beginning of the tail (indices), counted in tail_pages
    nfixed = sum(1 for u in units if u[0] == 'fixed')
    if len(runs) != nfixed:
        sys.exit(f'{nfixed} fixed blocks found, {len(runs)} described in the configuration')
    run_of = {}
    k = 0
    for i, u in enumerate(units):
        if u[0] == 'fixed':
            run_of[i] = runs[k]
            k += 1

    page = cfg.get('first_page', 1)
    all_breaks = []
    stats = {'turn_before_repetenda': 0, 'turn_before_verse': 0, 'turn_other': 0}
    feria = dict.fromkeys(stats, 0)
    pages_of = {}  # marker key -> planned page
    utinfra = []   # nocturn titles ending a page: "Ut infra" below them
    for i, u in enumerate(units):
        if u[0] == 'fixed':
            run = run_of[i]
            if run.get('parity') is not None and page % 2 != run['parity']:
                print(f'warning: fixed block {run.get("name", i)} starts on page {page}', file=sys.stderr)
            print(f'{run.get("name", "fixed"):24} pages {page}-{page + run["pages"] - 1}  (fixed)')
            page += run['pages']
            continue
        seg = u[1]
        best, results = plan_segment(seg, geo, page)
        need = None
        if i + 1 < len(units) and units[i + 1][0] == 'fixed':
            need = run_of[i + 1].get('parity')
        cands = list(results.items())
        if need is not None:
            ok = [(p, r) for p, r in cands if (page + r[1]) % 2 == need]
            if ok:
                cands = ok
            else:
                print(f'warning: cannot reach parity {need} after {seg_name(seg)}', file=sys.stderr)
        par, (cost, pages, final) = min(cands, key=lambda kv: kv[1][0])
        breaks, starts = backtrack(best, final)
        p = page
        for k, s in enumerate(starts):
            e, nx = page_end(seg, geo, s, breaks)
            _, info = turn_cost(seg, e, nx, turned=(p % 2 == 1))
            if info and info[1]:
                stats[info[1]] += 1
                if info[0] in seg.feria:
                    feria[info[1]] += 1
            if orphan_title(seg, s, e):
                last = [m for m in seg.markers if s <= m < e and seg.nodes[m][1][0] in 'FN'][-1]
                if seg.nodes[last][1].startswith('N:'):
                    utinfra.append('U:' + seg.nodes[last][1])
            stop = starts[k + 1] if k + 1 < len(starts) else len(seg.nodes)
            for m in seg.markers:
                if s <= m < stop:
                    pages_of.setdefault(seg.nodes[m][1].split('#', 1)[0], p)
            p += 1
        # what TeX will do with these breaks
        s, replayed = 0, 0
        while any(x[0] == 'B' for x in seg.nodes[s:]):
            s = page_end(seg, geo, s, breaks)[1]
            replayed += 1
        if replayed != pages:
            print(f'warning: {seg_name(seg)}: {pages} pages planned, {replayed} replayed', file=sys.stderr)
        all_breaks += [seg.nodes[m][1] for m in breaks]
        print(f'{seg_name(seg):24} pages {page}-{page + pages - 1}  breaks {len(breaks)}  cost {cost:.0f}')
        page += pages
    if cfg.get('tail_pages'):
        # material not laid out in measure mode (indices)
        print(f'{"tail":24} pages {page}-{page + cfg["tail_pages"] - 1}  (fixed)')
        page += cfg['tail_pages']
    print(f'total {page - 1} pages; turns: {stats}; of which in ferias: {feria}')
    if args.pages:
        with open(args.pages, 'w') as f:
            for key, p in pages_of.items():
                f.write(f'{key} {p}\n')
    if not args.dry_run:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), args.job + '.breaks')
        with open(path, 'w') as f:
            f.write('# written by layout/plan.py: a \\newpage is inserted before each marker below;\n'
                '# U:<nocturn marker>: "Ut infra" under that nocturn title\n')
            for b in all_breaks + utinfra:
                f.write(b + '\n')
        print('wrote', path)


def page_end(seg, geo, s, breaks):
    nat_end, nat_next, _, _, fired = build_page(seg.nodes, s, geo)
    for m in breaks:
        if s < m <= fired:
            e, nx, _, _, _ = build_page(seg.nodes, s, geo, forced=m)
            if e == m:
                return e, nx
    return nat_end, nat_next


def seg_name(seg):
    for i in seg.markers:
        v = seg.nodes[i][1]
        if v.startswith('F:'):
            return v
    return '(no title)'


if __name__ == '__main__':
    main()
