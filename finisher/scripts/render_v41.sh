#!/bin/bash
# v4.1 render queue (global 1800-frame timeline). Resumable: SKIP_EXISTING keeps finished frames.
set -e
cd /home/user/finisher_A/scripts
PY=/home/user/.venv_bpy/bin/python
O=/home/user/finisher_A
export SKIP_EXISTING=1
KF=$($PY keyframes.py | tail -1)
step() { echo "STEP_START $1 $(date -u +%H:%M:%S)"; }
done_() { echo "STEP_END $1 $(date -u +%H:%M:%S)"; }
step id_lo;      $PY render.py id $O/frames/id_lo 0-1799 320 180 1;              done_ id_lo
step beauty;     $PY render.py beauty $O/frames/beauty all 960 540 4;            done_ beauty
step id960;      $PY render.py id $O/frames/id960 1501-1504 960 540 1;           done_ id960
step keyframes;  $PY render.py beauty $O/keyframes $KF 1920 1080 8;              done_ keyframes
step passes;     $PY render.py id $O/passes/id $KF 1920 1080 1; $PY render.py depth $O/passes/depth $KF 1920 1080 1; $PY render.py line $O/passes/line $KF 1920 1080 1; done_ passes
step kf_layers;  $PY layers.py keyframes 4;                                      done_ kf_layers
step seedance;   $PY layers.py seedance 4;                                       done_ seedance
step c07;        $PY c07_silhouette.py;                                   done_ c07
echo V41_RENDER_DONE
