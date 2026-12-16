#!/usr/bin/env python3
"""Layout report of a compiled volume, from its <jobname>.lrdump:
page turns inside pieces (with their kind), pages whose blank space exceeds
the capped aeration, and titles left alone at the bottom of a page."""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lrdump  # noqa: E402
import plan  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dump')
    ap.add_argument('--cap', type=int, default=1491743)
    ap.add_argument('-v', '--verbose', action='store_true', help='list every turn')
    args = ap.parse_args()

    pages = lrdump.read_pages(args.dump)
    nums = sorted(pages)
    nodes, bounds = [], []  # bounds: (page, start, end) in the concatenated list
    for p in nums:
        size, ns, _ = pages[p]
        s = len(nodes)
        nodes += ns
        bounds.append((p, s, len(nodes), size))
    seg = plan.Segment(nodes)

    turns = {'turn_before_repetenda': [], 'turn_before_versicle': [], 'turn_other': []}
    facing, white, orphans = 0, [], []
    for k, (p, s, e, size) in enumerate(bounds):
        if k + 1 < len(bounds) and bounds[k + 1][0] == p + 1:
            nxt = bounds[k + 1][1]
            cost, info = plan.turn_cost(seg, e, nxt, turned=(p % 2 == 1))
            if info:
                if info[1]:
                    turns[info[1]].append((p, info[0], cost))
                else:
                    facing += 1
            if plan.orphan_title(seg, s, e):
                orphans.append(p)
        # blank space beyond the capped aeration
        box_total, seen, glue, gaps, total, depth = 0, False, False, 0, 0, 0
        for x in nodes[s:e]:
            if x[0] == 'B':
                total += depth + x[1]
                depth = x[2]
                if seen and glue:
                    gaps += 1
                seen, glue = True, False
            elif x[0] == 'G':
                total += depth + x[1]
                depth = 0
                if x[3] == 0:
                    glue = True
            elif x[0] == 'K':
                total += depth + x[1]
                depth = 0
        excess = size - total - depth
        rest = excess - min(excess / gaps, args.cap) * gaps if gaps and excess > 0 else max(excess, 0)
        if rest > 20 * 65536:
            white.append((p, rest / 65536))

    print(f'{len(nums)} pages (last page number {nums[-1]})')
    print(f'pieces across facing pages: {facing}')
    for kind, lst in turns.items():
        feria = sum(1 for _, piece, _ in lst if piece in seg.feria)
        print(f'{kind}: {len(lst)} (in ferias: {feria})')
        if args.verbose:
            for p, piece, cost in lst:
                print(f'    p. {p}-{p + 1}  {piece}  (cost {cost})')
    print(f'pages with more than 20 pt of blank beyond the aeration: {len(white)}')
    if args.verbose:
        for p, w in white:
            print(f'    p. {p}: {w:.0f} pt')
    if orphans:
        print('titles alone at the bottom of a page:', ', '.join(map(str, orphans)))


if __name__ == '__main__':
    main()
