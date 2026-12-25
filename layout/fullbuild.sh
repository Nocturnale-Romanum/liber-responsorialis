#!/bin/sh
# Full unattended build of a volume, from the repositories to the report:
# update lr and nocturnale-romanum, fresh copy in a build directory, two
# normal compilations, measure and plan (repeated while the page numbers of
# the references change), three passes, checks, report.
#
# Usage: layout/fullbuild.sh temporale|sanctorale [options]
#   --cost N      page cost (default: 35 for temporale, 80 for sanctorale)
#   --nr DIR      nocturnale-romanum clone (default: ../liber-responsorialis/nocturnale-romanum)
#   --dir DIR     build directory (default: ~/lr-build/<volume>-<date>)
#   --seed DIR    previous build whose .aux/.gaux start the compilations
#                 (default: the latest ~/lr-build/<volume>-*)
#   --no-pull     do not update the repositories
#   --commit      commit the new layout/<job>.breaks and .illus in lr
#   --skip-pre    no normal compilations first: the seed's .aux and .gaux must
#                 be up to date with the scores (e.g. a build that failed later)
#   --no-signs    print without the rhythmic signs (the two lines of common_headers.tex);
#                 with --keep-plan, the PDF goes to lr as <job>_nosigns.pdf
#   --keep-plan   no measure and no plan: the committed layout/<job>.breaks and
#                 .illus are kept (pagination frozen), three passes from the
#                 seed's .aux/.gaux; the seed's <measure>.lrpages serves the checks
# Run it detached: nohup layout/fullbuild.sh sanctorale > /dev/null 2>&1 &
# Progress: <build dir>/fullbuild.log ; result: <build dir>/rapport.txt
set -u
lr=$(cd "$(dirname "$0")/.." && pwd)
vol=${1:-}
case "$vol" in
  temporale) job=liber-responsorialis_temporale; m=lrt-measure; cost=35 ;;
  sanctorale) job=liber-responsorialis_sanctorale; m=lrs-measure; cost=80 ;;
  *) sed -n '2,24p' "$0"; exit 1 ;;
esac
shift
nr="$lr/../liber-responsorialis/nocturnale-romanum"
B="$HOME/lr-build/$vol-$(date +%Y%m%d-%H%M)"
seed=$(ls -d "$HOME/lr-build/$vol-"* 2>/dev/null | tail -1)
pull=1; commit=0; pre=1; keep=0; signs=1
while [ $# -gt 0 ]; do
  case "$1" in
    --cost) cost=$2; shift ;;
    --nr) nr=$2; shift ;;
    --dir) B=$2; shift ;;
    --seed) seed=$2; shift ;;
    --no-pull) pull=0 ;;
    --commit) commit=1 ;;
    --skip-pre) pre=0 ;;
    --keep-plan) keep=1; pre=0 ;;
    --no-signs) signs=0 ;;
    *) echo "unknown option $1" >&2; exit 1 ;;
  esac
  shift
done
nr=$(cd "$nr" && pwd) || exit 1
mkdir -p "$B" || exit 1
B=$(cd "$B" && pwd)
log="$B/fullbuild.log"
say() { echo "$(date '+%F %T') $*" | tee -a "$log"; }
die() { say "ERROR: $*"; exit 1; }

# one LuaLaTeX at a time on a small server: wait for the others
waitfree() {
  while pgrep -x lualatex > /dev/null; do sleep 60; done
}

# a compilation that died (out of memory) leaves an empty or truncated .aux
# (the measure prints no "Output written": check that the PDF is complete)
compile() { # name of the log, job name, then the arguments of lualatex
  out=$1; name=$2; shift 2
  waitfree
  say "lualatex $* > $out"
  touch "$B/.start"
  lualatex -interaction=nonstopmode "$@" > "$B/$out" 2>&1
  [ "$B/$name.pdf" -nt "$B/.start" ] && pdfinfo "$B/$name.pdf" > /dev/null 2>&1 &&
    [ -s "$B/$name.aux" ] && ! grep -q 'File ended within' "$B/$out"
}

# 1. repositories
if [ $pull = 1 ]; then
  say "updating $nr and $lr"
  git -C "$nr" pull --rebase -q || die "pull of nocturnale-romanum failed"
  git -C "$lr" pull --rebase -q || say "lr: pull --rebase failed or no upstream, building the local HEAD"
fi
[ -n "$(git -C "$lr" status --porcelain --untracked-files=no -- layout '*.tex')" ] &&
  say "WARNING: uncommitted changes in lr are not built (git archive HEAD)"
say "lr $(git -C "$lr" log --oneline -1) ; nr $(git -C "$nr" log --oneline -1)"

# 2. fresh copy
[ -e "$B/$job.tex" ] && die "$B already holds a build"
git -C "$lr" archive HEAD | tar x -C "$B"
mkdir -p "$B/nocturnale-romanum"
git -C "$nr" archive HEAD gabc | tar x -C "$B/nocturnale-romanum"
cd "$B" || exit 1
sed -i 's/\[forcecompile\]/[autocompile]/' common_headers.tex
# this server has the font as "Charis SIL" only
if ! fc-list : family | grep -qx 'Charis'; then
  sed -i 's/{Charis}/{Charis SIL}/' common_headers.tex
fi
if [ $signs = 0 ]; then
  sed -i 's/^%\\gresethepisema{break}/\\gresethepisema{break}/; s/^%\\greprintsigns{all}{disable}/\\greprintsigns{all}{disable}/' common_headers.tex
  [ "$(grep -c '^\\gresethepisema{break}\|^\\greprintsigns{all}{disable}' common_headers.tex)" = 2 ] || die "--no-signs: the two lines were not found"
  say "without the rhythmic signs"
fi
[ -d "$lr/illustrations" ] && ln -s "$lr/illustrations" illustrations
if [ -n "$seed" ] && [ "$seed" != "$B" ] && [ -s "$seed/$job.aux" ]; then
  say "seed: $seed"
  cp -f "$seed/$job.aux" "$seed/$job.gaux" . 2>/dev/null
fi

# 3. two normal compilations: line heights (.gaux) and labels (.aux)
if [ $pre = 1 ]; then
  compile pre1.out "$job" "$job" || say "WARNING: pre1 failed"
  compile pre2.out "$job" "$job" || die "pre2 failed (see pre2.out)"
else
  [ -s "$job.aux" ] && [ -s "$job.gaux" ] || die "--skip-pre needs the .aux and .gaux of a seed"
  say "skipping the two normal compilations: .aux and .gaux of the seed"
fi

# 4. measure and plan, while the planned page numbers change the references
plan() {
  python3 layout/plan.py $m.lrdump --job $job --config layout/$job.json \
    --page-cost "$cost" --pages $m.lrpages > plan.out 2>&1 || die "plan.py failed (see plan.out)"
  grep -i warning plan.out >> "$log"
}
cp -f "$job.aux" $m-refs.aux
: > refchanges.txt
round=1
if [ $keep = 1 ]; then
  cp -f "$seed/$m.lrpages" . || die "--keep-plan needs the $m.lrpages of the seed"
  say "plan kept: committed layout/$job.breaks and .illus"
  round=0
fi
while [ $keep = 0 ]; do
  cp -f "$job.gaux" $m.gaux
  [ -f $m.lrdump ] && cp -f $m.lrdump $m.lrdump.previous
  compile measure$round.out $m -jobname=$m "\\def\\lrmeasure{}\\input{$job}" || die "measure failed"
  if [ -f $m.lrdump.previous ]; then
    echo "round $round" >> refchanges.txt
    python3 layout/refs.py diff $m.lrdump.previous $m.lrdump >> refchanges.txt
  fi
  say "plan, round $round"
  plan
  python3 layout/refs.py write "$job.aux" $m.lrpages $m-refs.aux.new
  if cmp -s $m-refs.aux.new $m-refs.aux && [ $round -gt 1 ]; then break; fi
  mv -f $m-refs.aux.new $m-refs.aux
  [ $round -ge 4 ] && { say "WARNING: references still changing after 4 rounds"; break; }
  round=$((round + 1))
done
rm -f $m-refs.aux.new

# 5. three passes, the first one reading the planned page numbers
python3 layout/refs.py write "$job.aux" $m.lrpages "$job.aux.new" && mv -f "$job.aux.new" "$job.aux"
for pass in 1 2 3; do
  cp -f "$job.aux" "$job.aux.before$pass"
  if ! compile pass$pass.out "$job" "$job"; then
    say "pass $pass died: retrying once"
    cp -f "$job.aux.before$pass" "$job.aux"
    compile pass$pass.out "$job" "$job" || die "pass $pass failed twice (see pass$pass.out)"
  fi
done

# 6. checks and report
say "checks"
{
  echo "Build $B"
  echo "lr $(git -C "$lr" log --oneline -1)"
  echo "nr $(git -C "$nr" log --oneline -1)"
  echo "page cost $cost, measure rounds $round"
  echo
  echo "== Pages"
  pdfinfo "$job.pdf" 2>/dev/null | grep Pages
  echo "fixed blocks (labels of the .aux, check against layout/$job.json):"
  grep -oE 'newlabel\{(lr[st]?[0-9]+_[a-z_]*)\}\{\{[^}]*\}\{[0-9]+' "$job.aux" |
    sed -E 's/newlabel\{([^}]*)\}\{\{[^}]*\}\{/  \1 p. /' | grep -E ' lr(s|t)?(01|20|30|40|90)'
  echo
  echo "== Plan"
  tail -n 25 plan.out
  echo
  echo "== Plan vs compiled (E and F markers and illustrations should not move)"
  python3 layout/checkplan.py "$job"
  echo
  echo "== Report"
  python3 layout/report.py "$job.lrdump" -v
  echo
  echo "== NABC in the margin"
  if python3 -c 'import pymupdf' 2>/dev/null; then python3 layout/nabc_margin.py "$job.pdf"
  elif [ -n "${LRVENV:-}" ]; then "$LRVENV/bin/python" layout/nabc_margin.py "$job.pdf"
  else echo "skipped: no pymupdf (pip install pymupdf, or LRVENV=<venv with pymupdf>)"; fi
  echo
  echo "== Rubrics changed by the page numbers"
  cat refchanges.txt
} > rapport.txt 2>&1

# 7. results back into lr
if [ $keep = 1 ] && [ $signs = 0 ]; then
  cp -f "$job.pdf" "$lr/${job}_nosigns.pdf"
else
  cp -f "layout/$job.breaks" "layout/$job.illus" "$lr/layout/" 2>/dev/null
  cp -f "$job.pdf" "$lr/"
fi
if [ $commit = 1 ]; then
  git -C "$lr" add "layout/$job.breaks" "layout/$job.illus"
  git -C "$lr" commit -q -m "$(echo "$vol" | sed 's/temporale/LRT/;s/sanctorale/LRS/') replanned: $(pdfinfo "$job.pdf" | awk '/Pages/{print $2}') pages" \
    && say "committed $(git -C "$lr" log --oneline -1)"
fi
say "done: $B/rapport.txt"
