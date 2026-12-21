#!/usr/bin/env python3
"""Plan the page breaks of a Liber Responsorialis volume.

Reads the vertical list dumped by a measure-mode compilation (see README.md),
simulates TeX's page builder, and chooses before which titles and pieces a
\\newpage is inserted, so as to minimise a cost made of page turns inside
pieces, pages, and blank space left at the bottom of pages once the aeration is spent. Writes layout/<jobname>.breaks.
"""
import argparse
import bisect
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
    'illustration_per_pt': -0.001,  # an illustration, by its height: a tiny bonus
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

# an illustration is put before a marker as \vskip, a box of its height, \vskip
# (\lrillustration in common_headers.tex); 100 % of the page: a page of its own
ILLUS_SKIP = 6 * 65536
FULL_PAGE = 100
PRICE_STEP = 0.05  # first rise of the price of a scarce image
REUSE_TIMES, REUSE_GAP = 4, 20  # a small ornament (reuse flag): up to 4 times, more than 20 pages apart


def illus_nodes(h):
    return [('G', ILLUS_SKIP, 0, 0, 0, 0, 0), ('B', h, 0, 'I'), ('G', ILLUS_SKIP, 0, 0, 0, 0, 0)]


class Inserted:
    """The nodes of a segment with an illustration inserted before nodes[k]."""

    def __init__(self, nodes, k, extra):
        self.nodes, self.k, self.extra = nodes, k, extra

    def __len__(self):
        return len(self.nodes) + len(self.extra)

    def __getitem__(self, v):
        if v < self.k:
            return self.nodes[v]
        v -= self.k
        if v < len(self.extra):
            return self.extra[v]
        return self.nodes[self.k + v - len(self.extra)]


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
                staff = x[1] > STAFF and 'I' not in x[3]
                pstaff = prev[1] > STAFF and 'I' not in prev[3]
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
        self.starts = [i for i in self.markers if nodes[i][1][0] == 'S']
        # where an illustration may go, and the days it may illustrate there:
        # before a feast title (that feast, or the end of the previous one),
        # before a nocturn title or a piece of the feast, except between a
        # rubric and the piece it introduces, and at the end of the segment
        # (before the fill glue of its \newpage)
        self.points = {}
        self.points_top = {}  # the same when it opens a left page: not for the previous feast
        cur = None
        rubric = False
        for i, x in enumerate(nodes):
            if x[0] == 'M':
                kind = x[1][0]
                if kind in 'FN':
                    rubric = False
                if kind == 'F':
                    code = feast_code(x[1])
                    self.points[i] = {cur, code} - {None}
                    self.points_top[i] = {code}
                    cur = code
                elif kind in 'SN' and cur and not rubric:
                    self.points[i] = self.points_top[i] = {cur}
                if x[1].startswith('R:'):
                    rubric = True
            elif x[0] == 'B' and x[1] > STAFF:
                rubric = False
        end = len(nodes)
        while end > 0 and nodes[end - 1][0] == 'G' and nodes[end - 1][3] > 0:
            end -= 1
        if cur:
            self.points[end] = {cur}
        self.end_point = end
        self.last_key = next((nodes[i][1] for i in reversed(self.markers) if nodes[i][1] != 'J'), None)
        self.points_top[end] = set()
        # points followed by two titles in a row: an illustration opening the
        # page goes between them rather than above them
        self.double_title = set()
        for k in self.points:
            titles = 0
            for x in nodes[k:]:
                if (x[0] == 'M' and x[1][0] == 'S') or (x[0] == 'B' and x[1] > STAFF):
                    break
                if x[0] == 'M' and x[1][0] in 'FN':
                    titles += 1
            if titles >= 2:
                self.double_title.add(k)
        self.heights = {}  # point -> heights (% of the page) of the illustrations that may go there
        self.heights_top = {}  # the same, at the top of a left page (top 2)
        self.heights_topodd = {}  # the same, at the top of a right page (top 1)

    def has_piece(self, a, b):
        """True if a piece starts in nodes[a:b]."""
        j = bisect.bisect_left(self.starts, a)
        return j < len(self.starts) and self.starts[j] < b

    def point_key(self, k):
        return 'X:' + self.last_key if k == self.end_point else self.nodes[k][1]


def feast_code(key):
    """F:0118:2#2 -> 0118"""
    return key.split('#', 1)[0].split(':')[1]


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


def orphan_title(seg, start, end, ins=None):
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
    if last_title is None or (ins is not None and ins > last_title):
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
            # a page of illustration (compiled volume) follows a complete feast
            return 'I' not in x[3]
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


def build(seg, s, geo, forced=None, ins=None):
    """build_page from nodes[s], with an illustration of height h inserted
    before nodes[k] if ins = (k, h). Indices are given and returned in the
    segment's own numbering; the last value tells whether the illustration
    is on the page."""
    if ins is None:
        return build_page(seg.nodes, s, geo, forced) + (False,)
    k, h = ins
    extra = illus_nodes(h)
    n = len(extra)
    view = Inserted(seg.nodes, k, extra)
    # a \newpage at nodes[k] comes before the illustration
    vf = None if forced is None else (forced if forced <= k else forced + n)
    e, nx, natural, room, fired = build_page(view, s, geo, vf)

    def back(v):
        return v if v <= k else (k if v <= k + n else v - n)
    return back(e), back(nx), natural, room, back(fired), e >= k + 2


def illus_height(geo, pct):
    return round(geo.vsize * pct / 100)


def plan_segment(seg, geo, first_page, price={}, budget={}):
    """Dynamic programming over page starts. Returns, for each parity of the
    last page, (cost, pages, final state).

    A state is (start index, illustrated, page parity, lo, used): a page that ends
    naturally forbids any \\newpage, or illustration, at the markers up to
    the point where TeX decided to break it (lo), since TeX would have
    broken there instead; `illustrated` is true if an illustration was put
    since the last piece started (no two illustrations in a row). A page
    holds at most one illustration, given as (point, height, top): top is 0
    inside the page, 1 at the top of a right page, 2 at the top of a left
    page, where the end of the previous feast is out of sight (no
    illustration of it there); `price` gives the extra cost of such a triple (scarce images, see
    main), and `budget` the number of images of a height that serve this
    segment only: the state also counts how many of them were used."""
    nodes = seg.nodes
    tracked = sorted(budget)
    start = (0, False, first_page % 2, 0, (0,) * len(tracked))
    best = {start: (0.0, 0, None, None, None, None, None)}
    results = {}
    cache = {}
    bonus = COSTS['illustration_per_pt'] / 65536
    points = sorted(seg.heights)

    def built(s, forced, ins):
        key = (s, forced, ins)
        if key not in cache:
            cache[key] = build(seg, s, geo, forced, ins and (ins[0], illus_height(geo, ins[1])))
        return cache[key]

    # transitions always move forward, or add a page of illustration at the
    # same start with `illustrated` set: processing states by increasing
    # (start, illustrated) settles each of them before it is expanded
    heap = [start]
    done = set()
    while heap:
        state = heappop(heap)
        if state in done:
            continue
        done.add(state)
        s, illustrated, par, lo, used = state
        cost, pages = best[state][:2]

        def count(ins):
            """The counts after this illustration, or None if over budget."""
            if ins is None or ins[1] not in budget:
                return used
            j = tracked.index(ins[1])
            if used[j] >= budget[ins[1]]:
                return None
            return used[:j] + (used[j] + 1,) + used[j + 1:]

        def push(nstate, c, forced, ins, e, nx):
            val = (cost + c, pages + 1, state, forced, ins, e, nx)
            if nstate not in best or val[0] < best[nstate][0]:
                best[nstate] = val
                heappush(heap, nstate)

        final = s >= len(nodes) or all(x[0] != 'B' for x in nodes[s:])
        if final:
            prev = results.get(par)
            if prev is None or cost < prev[0]:
                results[par] = (cost, pages, state)
        # a page of illustration, before the first marker of the page (or
        # at the end of the segment)
        if not illustrated:
            if final:
                k = seg.end_point
            else:
                k = next(j for j in range(s, len(nodes)) if nodes[j][0] not in 'GKP')
            ins = (k, FULL_PAGE, 0)
            if k > lo and FULL_PAGE in seg.heights.get(k, ()) and count(ins) is not None:
                push((s, True, 1 - par, 0, count(ins)), COSTS['page'] + bonus * geo.vsize + price.get(ins, 0),
                     None, ins, None, None)
        if final:
            continue

        nat_end, nat_next, natural, gaps, fired, _ = built(s, None, None)
        insertions = [None]
        for k in points[bisect.bisect_left(points, max(s, lo + 1)):]:
            if k > fired:
                break
            if illustrated and not seg.has_piece(s, k):
                continue
            top = 0 if any(x[0] == 'B' and x[1] + x[2] > 0 for x in nodes[s:k]) else 2 - par
            if top and k in seg.double_title:
                continue
            hs = (seg.heights[k], seg.heights_topodd, seg.heights_top)[top]
            if top:
                hs = hs.get(k, ())
            insertions += [(k, h, top) for h in hs if h != FULL_PAGE and count((k, h, top)) is not None]
        for ins in insertions:
            e0, nx0, nt0, gp0, fired0, on = built(s, None, ins)
            if ins is not None and not on:
                continue
            # TeX saw up to fired0 before breaking: no \newpage, nor
            # illustration, there on the next page
            if any(nx0 < m <= fired0 for m in seg.breakable) or any(nx0 <= m <= fired0 for m in points):
                nat_lo = fired0
            else:
                nat_lo = 0
            options = [(e0, nx0, nt0, gp0, None, nat_lo)]
            for m in seg.breakable:
                if s < m <= fired0 and m > lo and (ins is None or m > ins[0]):
                    if not any(nodes[j][0] == 'B' for j in range(s, m)):
                        continue
                    e, nx, nt, gp, _, on = built(s, m, ins)
                    if e == m and (ins is None or on):
                        options.append((e, nx, nt, gp, m, 0))
            for e, nx, nt, gp, forced, nlo in options:
                if nx <= s:
                    continue
                k = ins[0] if ins else None
                if orphan_title(seg, s, e, k) and (geo.vsize - nt - gp < ILLUSTRATION
                                                   or not any(nodes[j][0] == 'B' and nodes[j][1] > STAFF
                                                              for j in range(s, e))):
                    continue
                if detached_rubric(seg, e, nx) or detached_lead_in(seg, e, nx):
                    continue
                c = COSTS['page'] + page_cost(geo, nt, gp)
                tc, _ = turn_cost(seg, e, nx, turned=(par == 1))
                c += tc
                if ins:
                    c += bonus * illus_height(geo, ins[1]) + price.get(ins, 0)
                    nill = not seg.has_piece(k, e)
                else:
                    nill = illustrated and not seg.has_piece(s, e)
                push((nx, nill, 1 - par, nlo, count(ins)), c, forced, ins, e, nx)
    return best, results


def backtrack(best, final_state):
    """Pages of the plan: (start, end, next start, forced break, illustration);
    a page of illustration has no end."""
    pages = []
    st = final_state
    while best[st][2] is not None:
        _, _, prev, forced, ins, e, nx = best[st]
        pages.append((prev[0], e, nx, forced, ins))
        st = prev
    return list(reversed(pages))


def match_images(slots, bank, pages):
    """Give an image to each slot (segment, point, height, days, top), on
    pages[slot]: a distinct one, but a small ornament may serve REUSE_TIMES
    times, more than REUSE_GAP pages apart. Returns {slot index: image
    index} and the unmatched slot indices (augmenting paths, slots and images
    in order)."""
    cands = [[i for i, im in enumerate(bank) if im.pct == h and im.fits(days, top > 0)]
             for _, _, h, days, top in slots]
    owners = {}  # image -> slots

    def blockers(i, j):
        """Slots holding image i that keep slot j from it."""
        held = owners.get(i, [])
        if not bank[i].reuse:
            return list(held)
        near = [v for v in held if abs(pages[v] - pages[j]) <= REUSE_GAP]
        if not near and len(held) >= REUSE_TIMES:
            return held[:1]
        return near

    def augment(j, seen):
        for i in cands[j]:
            if i in seen:
                continue
            seen.add(i)
            bl = blockers(i, j)
            if len(bl) > 1:
                continue
            if bl:
                v = bl[0]
                owners[i].remove(v)
                if not augment(v, seen):
                    owners[i].append(v)
                    continue
            owners.setdefault(i, []).append(j)
            return True
        return False
    unmatched = [j for j in range(len(slots)) if not augment(j, set())]
    return {j: i for i, js in owners.items() for j in js}, unmatched


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('dump', help='<job>.lrdump of a measure-mode compilation')
    ap.add_argument('--job', required=True, help='jobname of the real volume (names the .breaks file)')
    ap.add_argument('--config', default=None, help='layout/<volume>.cfg: fixed blocks and constraints')
    ap.add_argument('--page-cost', type=float, default=COSTS['page'])
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--pages', default=None, help='write the planned page of each marker to this file')
    ap.add_argument('--no-illustrations', action='store_true')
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

    # illustrations: the days each point may illustrate, from the segment
    # itself and from its place in the volume
    bank = [] if args.no_illustrations else read_bank(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), cfg.get('illustrations', 'illustrations.csv')))
    plan_units = [i for i, u in enumerate(units) if u[0] == 'plan']
    part_ends = set(cfg.get('part_ends', []))
    for i in plan_units:
        seg = units[i][1]
        if seg.end_point in seg.points:
            if i + 1 < len(units) and units[i + 1][0] == 'fixed':
                seg.points[seg.end_point] |= set(run_of[i + 1].get('days', []))
            if seg_name(seg) in part_ends or i == plan_units[-1]:
                seg.points[seg.end_point].add('END')
        if i > 0 and units[i - 1][0] == 'fixed':
            first = next((m for m in seg.markers if seg.nodes[m][1][0] == 'F'), None)
            if first in seg.points:
                seg.points[first] |= set(run_of[i - 1].get('days', []))
                seg.points_top[first] |= set(run_of[i - 1].get('days', []))
        for k, days in seg.points.items():
            hs = {im.pct for im in bank if im.fits(days)}
            if hs:
                seg.heights[k] = hs
                seg.heights_top[k] = {im.pct for im in bank if im.fits(seg.points_top[k], True)}
                seg.heights_topodd[k] = {im.pct for im in bank if im.fits(days, True)}

    # heights whose images all serve a single segment: counted by the
    # planner itself (plan_segment's budget)
    serves = {j: set() for j in range(len(bank))}
    for i in plan_units:
        seg = units[i][1]
        for k in seg.heights:
            for j, im in enumerate(bank):
                if im.fits(seg.points[k]) or im.fits(seg.points_top[k], True):
                    serves[j].add(i)
    budgets = {}
    for i in plan_units:
        mine = [j for j in serves if i in serves[j]]
        # a small ornament: twice at most in a chapter (more than 20 pages apart)
        budgets[i] = {h: n for h in {bank[j].pct for j in mine}
                      for n in [sum(2 if bank[j].reuse else 1 for j in mine if bank[j].pct == h)]
                      if all(serves[j] == {i} for j in mine if bank[j].pct == h)}
    for i in plan_units:
        if budgets[i]:
            n = 1
            for v in budgets[i].values():
                n *= v + 1
            print(f'{seg_name(units[i][1]):24} counted heights {budgets[i]} ({n} states per start)', file=sys.stderr)

    def plan_all(price, memo):
        """Plan every segment in order: [(unit, first page, cost, pages)]."""
        out, page = [], cfg.get('first_page', 1)
        for i, u in enumerate(units):
            if u[0] == 'fixed':
                page += run_of[i]['pages']
                continue
            seg = u[1]
            need = None
            if i + 1 < len(units) and units[i + 1][0] == 'fixed':
                need = run_of[i + 1].get('parity')
            key = (i, page % 2, frozenset(price.get(i, {}).items()))
            if key not in memo:
                best, results = plan_segment(seg, geo, page, price.get(i, {}), budgets[i])
                cands = list(results.items())
                if need is not None:
                    ok = [(p, r) for p, r in cands if (page + r[1]) % 2 == need]
                    if ok:
                        cands = ok
                    else:
                        print(f'warning: cannot reach parity {need} after {seg_name(seg)}', file=sys.stderr)
                _, (cost, npages, final) = min(cands, key=lambda kv: kv[1][0])
                memo[key] = (cost, backtrack(best, final))
            cost, pages = memo[key]
            out.append((i, page, cost, pages))
            page += len(pages)
        return out

    # a distinct image for each illustration: when the bank runs short, the
    # images wanted by the illustrations left without one get dearer (each
    # time twice as much as the last), and the volume is planned again; a
    # (point, height, top) costs the price of its cheapest image. Once every
    # illustration has an image, the images left unused are free again (their
    # price may have gone up too far), or half as dear for those that go
    # anywhere, for a few more rounds: the best plan where every illustration
    # has an image wins
    raised = dict.fromkeys(range(len(bank)), 0.0)
    step = dict.fromkeys(range(len(bank)), PRICE_STEP)
    eligible = {}
    for i in plan_units:
        seg = units[i][1]
        for k in seg.heights:
            for top in (0, 1, 2):
                days = seg.points_top[k] if top == 2 else seg.points[k]
                for h in (seg.heights, seg.heights_topodd, seg.heights_top)[top].get(k, ()):
                    eligible[(i, k, h, top)] = [j for j, im in enumerate(bank)
                                                if im.pct == h and im.fits(days, top > 0)]
    memo = {}
    found, after = None, 0
    for rnd in range(60):
        price = {}
        for (i, k, h, top), js in eligible.items():
            v = min(raised[j] for j in js)
            if v:
                price.setdefault(i, {})[(k, h, top)] = v
        plans = plan_all(price, memo)
        slots, slot_pages = [], []
        for i, first, _, pages in plans:
            for p, (*_, ins) in enumerate(pages, first):
                if ins:
                    days = (units[i][1].points_top if ins[2] == 2 else units[i][1].points)[ins[0]]
                    slots.append((i, ins[0], ins[1], days, ins[2]))
                    slot_pages.append(p)
        assigned, unmatched = match_images(slots, bank, slot_pages)
        # the cost of the plan, without the prices
        cost = sum(c for _, _, c, _ in plans) - sum(price.get(i, {}).get(ins, 0)
                                                    for i, _, _, pages in plans for *_, ins in pages if ins)
        print(f'round {rnd}: {len(slots)} illustrations, {len(unmatched)} without an image, '
              f'cost {cost:.1f}', file=sys.stderr)
        if os.environ.get('LRPLAN_DEBUG'):
            for u in unmatched:
                i, k, h, days, top = slots[u]
                print(f'    {units[i][1].point_key(k)} {h}% top={top} {sorted(days)}', file=sys.stderr)
        if not unmatched:
            if found is None or cost < found[0] - 1e-9:
                found = (cost, plans, slots, assigned)
            used = set(assigned.values())
            lower = [j for j in raised if raised[j] and j not in used]
            after += 1
            if not lower or after > 8:
                break
            for j in lower:
                if '*' in bank[j].days or bank[j].reuse:
                    raised[j] /= 2
                    step[j] = max(raised[j], PRICE_STEP)
                else:
                    raised[j], step[j] = 0.0, PRICE_STEP
            continue
        for j in {j for u in unmatched for j in eligible[(slots[u][0],) + slots[u][1:3] + (slots[u][4],)]}:
            raised[j] += step[j]
            step[j] *= 2
    if found is None:
        sys.exit('could not give a distinct image to each illustration')
    _, plans, slots, assigned = found
    image_of = {slots[j][:2]: bank[im] for j, im in assigned.items()}

    all_breaks = []
    stats = {'turn_before_repetenda': 0, 'turn_before_verse': 0, 'turn_other': 0}
    feria = dict.fromkeys(stats, 0)
    pages_of = {}  # marker key -> planned page
    utinfra = []   # nocturn titles ending a page: "Ut infra" below them
    illus = []     # (marker key, image, page)
    plan_of = {p[0]: p for p in plans}
    page = cfg.get('first_page', 1)
    for i, u in enumerate(units):
        if u[0] == 'fixed':
            run = run_of[i]
            if run.get('parity') is not None and page % 2 != run['parity']:
                print(f'warning: fixed block {run.get("name", i)} starts on page {page}', file=sys.stderr)
            print(f'{run.get("name", "fixed"):24} pages {page}-{page + run["pages"] - 1}  (fixed)')
            page += run['pages']
            continue
        seg = u[1]
        _, _, cost, pages = plan_of[i]
        breaks = [f for _, _, _, f, _ in pages if f is not None]
        placed = {}
        p = page
        for k, (s, e, nx, forced, ins) in enumerate(pages):
            if ins:
                placed[ins[0]] = ins[1]
                illus.append((seg.point_key(ins[0]), image_of[(i, ins[0])], p))
            if e is not None:
                _, info = turn_cost(seg, e, nx, turned=(p % 2 == 1))
                if info and info[1]:
                    stats[info[1]] += 1
                    if info[0] in seg.feria:
                        feria[info[1]] += 1
                if orphan_title(seg, s, e, ins and ins[0]):
                    last = [m for m in seg.markers if s <= m < e and seg.nodes[m][1][0] in 'FN'][-1]
                    if seg.nodes[last][1].startswith('N:'):
                        utinfra.append('U:' + seg.nodes[last][1])
                stop = pages[k + 1][0] if k + 1 < len(pages) else len(seg.nodes)
                for m in seg.markers:
                    if s <= m < stop:
                        pages_of.setdefault(seg.nodes[m][1].split('#', 1)[0], p)
            p += 1
        # what TeX will do with these breaks and illustrations
        replayed = replay(seg, geo, breaks, placed)
        if replayed != [x[0] for x in pages]:
            k = next((k for k, (a, b) in enumerate(zip(replayed, pages)) if a != b[0]), min(len(replayed), len(pages)))
            print(f'warning: {seg_name(seg)}: {len(pages)} pages planned, {len(replayed)} replayed, '
                  f'from page {page + k} on ({pages[k - 1] if k else None})', file=sys.stderr)
        all_breaks += [seg.nodes[m][1] for m in breaks]
        print(f'{seg_name(seg):24} pages {page}-{page + len(pages) - 1}  breaks {len(breaks)}  '
              f'illustrations {len(placed)}  cost {cost:.0f}')
        page += len(pages)
    if cfg.get('tail_pages'):
        # material not laid out in measure mode (indices)
        print(f'{"tail":24} pages {page}-{page + cfg["tail_pages"] - 1}  (fixed)')
        page += cfg['tail_pages']
    nfull = sum(1 for _, im, _ in illus if im.pct == FULL_PAGE)
    print(f'total {page - 1} pages; turns: {stats}; of which in ferias: {feria}; '
          f'illustrations: {len(illus)}, of which {nfull} full pages')
    if args.pages:
        with open(args.pages, 'w') as f:
            for key, p in pages_of.items():
                f.write(f'{key} {p}\n')
    if not args.dry_run:
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, args.job + '.breaks')
        with open(path, 'w') as f:
            f.write('# written by layout/plan.py: a \\newpage is inserted before each marker below;\n'
                '# U:<nocturn marker>: "Ut infra" under that nocturn title\n')
            for b in all_breaks + utinfra:
                f.write(b + '\n')
        print('wrote', path)
        path = os.path.join(here, args.job + '.illus')
        with open(path, 'w') as f:
            f.write('# written by layout/plan.py: marker before which the illustration goes (X:<marker>:\n'
                    '# at the end of the chapter whose last marker it is), file, height in sp or "page",\n'
                    '# width (full or half), planned page\n')
            for key, im, p in illus:
                h = 'page' if im.pct == FULL_PAGE else illus_height(geo, im.pct)
                f.write(f'{key}\t{im.file}\t{h}\t{im.width}\t{p}\n')
        print('wrote', path)


class Image:
    def __init__(self, file, pct, width, days, flags=()):
        self.file, self.pct, self.width, self.days = file, pct, width, days
        self.notop = 'notop' in flags
        self.reuse = 'reuse' in flags

    def fits(self, days, top=False):
        """May illustrate a point that may take these days (EX: appendix
        offices, like the feast itself), at the top of a page or not."""
        if top and self.notop:
            return False
        days = days | {d.removeprefix('EX') for d in days}
        return bool(self.days & days) or '*' in self.days


def read_bank(path):
    """layout/illustrations.csv"""
    bank = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            file, pct, width, main, other, *flags = (x.strip() for x in line.split(';'))
            flags = ' '.join(flags).split()
            if 'off' in flags:
                continue
            bank.append(Image(file, int(pct), width, set(main.split()) | set(other.split()), flags))
    return bank


def page_end(seg, geo, s, breaks, ins=None):
    """End of the page from nodes[s] with these breaks (and the illustration
    ins = (point, height in sp)), as TeX makes it: (end, next start, illustration on the page)."""
    nat_end, nat_next, _, _, fired, on = build(seg, s, geo, None, ins)
    for m in breaks:
        if s < m <= fired:
            e, nx, _, _, _, on2 = build(seg, s, geo, m, ins)
            if e == m:
                return e, nx, on2
    return nat_end, nat_next, on


def replay(seg, geo, breaks, placed):
    """Starts of the pages TeX makes of the segment with these breaks and
    illustrations ({point: height in % of the page})."""
    nodes = seg.nodes
    s, n, used = 0, [], set()
    while True:
        final = all(x[0] != 'B' for x in nodes[s:])
        k = seg.end_point if final else next(j for j in range(s, len(nodes)) if nodes[j][0] not in 'GKP')
        if placed.get(k) == FULL_PAGE and k not in used:
            used.add(k)
            n.append(s)
        if final:
            return n
        ins = next(((k, pct) for k, pct in sorted(placed.items())
                    if k >= s and pct != FULL_PAGE and k not in used), None)
        e, nx, on = page_end(seg, geo, s, breaks, ins and (ins[0], illus_height(geo, ins[1])))
        if ins and on:
            used.add(ins[0])
        n.append(s)
        s = nx


def seg_name(seg):
    for i in seg.markers:
        v = seg.nodes[i][1]
        if v.startswith('F:'):
            return v
    return '(no title)'


if __name__ == '__main__':
    main()
