#!/bin/bash
# Re-render C10 frames 376-400 with the current blend (camera retuned after part 1 loaded the blend).
set -e
cd /home/user/finisher_A/scripts
PY=/home/user/.venv_bpy/bin/python
O=/home/user/finisher_A
date
$PY render.py beauty $O/frames/beauty 376-400 960 540 10
$PY render.py id $O/frames/id_lo 376-400 320 180 1
date
echo FIXUP_DONE
