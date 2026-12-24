#!/usr/bin/env python3
"""Reduced copies of the Pustet engravings for the LR, in illustrations/ (\\lrillustrationdir).

    python3 layout/reduce_illustrations.py <Pustet_Breviary_Engravings> [illustrations]

One file per engraving, <name>.png, at most 1700 px wide and 2750 px high
(about 390 dpi over the 110 mm of the text block). Version: line art if it
exists (crisp black and white), else greyscale; the rewritten text if it
exists. The three engravings whose fine screen breaks in line art (see the
README of the engravings) are taken in greyscale. Existing copies are kept.
"""
import os
import sys
from PIL import Image

GREYSCALE = {'Ornament_Cherub', 'Ornament_Incense', 'Ornament_Palms_and_lily'}


def source(src, name):
    kinds = ('greyscale',) if name in GREYSCALE else ('lineart', 'greyscale')
    for kind in kinds:
        for text in ('newtext', 'oldtext'):
            path = os.path.join(src, f'{kind}_{text}', name + '.png')
            if os.path.exists(path):
                return path
    raise FileNotFoundError(name)


def main():
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else 'illustrations'
    os.makedirs(out, exist_ok=True)
    names = sorted(f[:-4] for f in os.listdir(os.path.join(src, 'greyscale_oldtext')) if f.endswith('.png'))
    for name in names:
        dest = os.path.join(out, name + '.png')
        if os.path.exists(dest):
            continue
        path = source(src, name)
        with Image.open(path) as im:
            im = im.convert('L')
            im.thumbnail((1700, 2750), Image.LANCZOS)
            im.save(dest, optimize=True)
        print(dest, '<-', os.path.relpath(path, src), im.size)


if __name__ == '__main__':
    main()
