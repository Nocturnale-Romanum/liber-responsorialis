#!/bin/sh
# Lay out and compile a volume: measure, plan, compile three times, report.
# The page numbers of references (\respref...) change the length of some
# rubrics: the measure is repeated with the page numbers of the planned
# layout until they no longer change, and the rubrics whose lines changed
# are listed in <measure>.refchanges.
# Usage: layout/build.sh temporale|sanctorale [page cost] [max rounds]
set -e
case "$1" in
  temporale) job=liber-responsorialis_temporale; measure=lrt-measure ;;
  sanctorale) job=liber-responsorialis_sanctorale; measure=lrs-measure ;;
  *) echo "usage: $0 temporale|sanctorale [page cost] [max rounds]" >&2; exit 1 ;;
esac
cost=${2:-35}
rounds=${3:-4}
cd "$(dirname "$0")/.."
refs="$measure-refs.aux"

# the measure needs the line heights (.gaux) and labels (.aux) of a compilation
[ -f "$job.aux" ] || lualatex -interaction=nonstopmode "$job" > /dev/null || true
[ -f "$refs" ] || cp -f "$job.aux" "$refs"
: > "$measure.refchanges"

round=1
while [ "$round" -le "$rounds" ]; do
  cp -f "$job.gaux" "$measure.gaux"
  [ -f "$measure.lrdump" ] && cp -f "$measure.lrdump" "$measure.lrdump.previous"
  lualatex -interaction=nonstopmode -jobname="$measure" "\\def\\lrmeasure{}\\input{$job}" > /dev/null || true
  if [ -f "$measure.lrdump.previous" ]; then
    echo "round $round" >> "$measure.refchanges"
    python3 layout/refs.py diff "$measure.lrdump.previous" "$measure.lrdump" >> "$measure.refchanges"
  fi
  python3 layout/plan.py "$measure.lrdump" --job "$job" --config "layout/$job.json" \
    --page-cost "$cost" --pages "$measure.lrpages"
  python3 layout/refs.py write "$job.aux" "$measure.lrpages" "$refs.new"
  if cmp -s "$refs.new" "$refs"; then
    rm -f "$refs.new"
    break
  fi
  mv -f "$refs.new" "$refs"
  round=$((round + 1))
done

# the first pass already reads the planned page numbers
python3 layout/refs.py write "$job.aux" "$measure.lrpages" "$job.aux.new"
mv -f "$job.aux.new" "$job.aux"
lualatex -interaction=nonstopmode "$job" > /dev/null || true
lualatex -interaction=nonstopmode "$job" > /dev/null || true
lualatex -interaction=nonstopmode "$job" > /dev/null || true
python3 layout/report.py "$job.lrdump"
