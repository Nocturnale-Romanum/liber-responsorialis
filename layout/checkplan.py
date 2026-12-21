#!/usr/bin/env python3
"""Planned layout vs compiled volume: page of every end-of-piece (E) and title (F)
marker (.lrpages of the plan vs .lrdump of the compilation), and pages of the
illustrations (layout/<job>.illus vs I boxes). Run from the build directory:
    python3 checkplan.py <job>
S markers may differ harmlessly (a piece start marker left at the bottom of a page)."""
import sys
sys.path.insert(0, 'layout')
import lrdump
job = sys.argv[1]
planned = dict(l.split() for l in open('lrs-measure.lrpages' if 'sanctorale' in job else 'lrt-measure.lrpages'))
pages = lrdump.read_pages(job + '.lrdump')
real = {}
for num, (size, nodes, pen) in sorted(pages.items()):
    for x in nodes:
        if x[0] == 'M':
            real.setdefault(x[1].split('#', 1)[0], num)
for pre in ('E:', 'F:', 'S:'):
    keys = [k for k in planned if k.startswith(pre)]
    d = [(k, planned[k], real.get(k)) for k in keys if str(real.get(k)) != planned[k]]
    print(f'{pre} {len(keys)} markers, {len(d)} on another page', d[:8])
ill = [int(l.split('\t')[4]) for l in open(f'layout/{job}.illus') if not l.startswith('#')]
got = sorted(n for n, (s, nodes, pen) in pages.items() for x in nodes if x[0] == 'B' and 'I' in x[3])
print(f'illustrations: {len(ill)} planned, {len(got)} compiled, pages differing: {sorted(set(ill) ^ set(got))}')
