#!/bin/sh
# Lay out and compile a volume: measure, plan, compile twice, report.
# The page numbers of references (\respref...) change the length of some
# rubrics, hence the measure: repeat until the planned breaks are stable.
# Usage: layout/build.sh temporale|sanctorale [page cost] [max rounds]
set -e
case "$1" in
  temporale) job=liber-responsorialis_temporale; measure=lrt-measure ;;
  sanctorale) job=liber-responsorialis_sanctorale; measure=lrs-measure ;;
  *) echo "usage: $0 temporale|sanctorale [page cost] [max rounds]" >&2; exit 1 ;;
esac
cost=${2:-50}
rounds=${3:-3}
cd "$(dirname "$0")/.."
breaks="layout/$job.breaks"

round=1
while [ "$round" -le "$rounds" ]; do
  # gregorio's line heights come from the .gaux of the previous compilation
  [ -f "$job.gaux" ] && cp -f "$job.gaux" "$measure.gaux"
  lualatex -interaction=nonstopmode -jobname="$measure" "\\def\\lrmeasure{}\\input{$job}" > /dev/null || true
  [ -f "$breaks" ] && cp -f "$breaks" "$breaks.previous"
  python3 layout/plan.py "$measure.lrdump" --job "$job" --config "layout/$job.json" --page-cost "$cost"
  if [ -f "$breaks.previous" ] && cmp -s "$breaks" "$breaks.previous" && [ -f "$job.pdf" ]; then
    rm -f "$breaks.previous"
    break
  fi
  rm -f "$breaks.previous"
  lualatex -interaction=nonstopmode "$job" > /dev/null || true
  lualatex -interaction=nonstopmode "$job" > /dev/null || true
  round=$((round + 1))
done
python3 layout/report.py "$job.lrdump"
