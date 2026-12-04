#!/bin/bash
set -e
cd /home/user/finisher_A/scripts
PY=/home/user/.venv_bpy/bin/python
O=/home/user/finisher_A
date
$PY render.py id $O/frames/id_lo all 320 180 1
$PY render.py beauty $O/frames/beauty all 960 540 10
$PY render.py id $O/frames/id960 421-424 960 540 1
date
echo PART1_DONE
