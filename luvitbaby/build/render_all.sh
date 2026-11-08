#!/bin/bash
# render all 2170 frames (60 fps) with 4 workers; usage: render_all.sh <outdir>
OUT=${1:-frames}; mkdir -p "$OUT"
cd "$(dirname "$0")"
for w in 0 1 2 3; do
  ( for c in $(seq $w 4 43); do a=$((c*50)); b=$(( (c+1)*50 )); [ $b -gt 2170 ] && b=2170; [ $a -ge 2170 ] && continue
      python3 pv.py frames $a $b "$OUT" > "$OUT/../render_w$w.log" 2>&1 || echo "FAIL $a $b" >> "$OUT/../render_fail.log"; done ) &
done
wait
ls "$OUT" | wc -l
