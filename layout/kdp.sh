#!/bin/sh
# Print edition for KDP, 8.25 x 11 in: each page of the volume scaled to the
# height of the format (205 mm -> 11 in, x1.3629) and centred, which adds the
# same margin left and right (2.6 mm). The pages are embedded as they are
# (pdfpages): vectors and colours untouched, black stays pure black.
# Usage: layout/kdp.sh <volume.pdf> <output name without .pdf>
set -eu
in=$(realpath "$1")
out=$2
dir=$(mktemp -d "${TMPDIR:-/tmp}/kdp.XXXXXX")
cat > "$dir/kdp.tex" <<EOF
\\documentclass{article}
\\usepackage[paperwidth=8.25in, paperheight=11in, margin=0pt]{geometry}
\\usepackage{pdfpages}
\\begin{document}
\\includepdf[pages=-, noautoscale, scale=\\directlua{tex.sprint(11 * 25.4 / 205)}]{$in}
\\end{document}
EOF
(cd "$dir" && lualatex -interaction=nonstopmode kdp.tex > kdp.out 2>&1) || { tail -20 "$dir/kdp.out"; exit 1; }
mv -f "$dir/kdp.pdf" "$out.pdf"
rm -rf "$dir"
pdfinfo "$out.pdf" | grep -E 'Pages|Page size'
