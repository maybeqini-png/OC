#!/bin/bash
# Wrap-up render queue (after the item-4 fixes): everything that depends on the blend is re-rendered.
set -e
cd /home/user/finisher_A/scripts
PY=/home/user/.venv_bpy/bin/python
O=/home/user/finisher_A
KF=$($PY keyframes.py | tail -1)
export SKIP_EXISTING=1   # resumable: a restarted queue keeps finished frames
step() { echo "STEP_START $1 $(date -u +%H:%M:%S)"; }
done_() { echo "STEP_END $1 $(date -u +%H:%M:%S)"; }
# id_lo was rendered at 13:11 with the current blend
step kf_layers;  $PY layers.py keyframes 12;                                    done_ kf_layers
step seedance;   $PY layers.py seedance 10;                                     done_ seedance
step beauty;     $PY render.py beauty $O/frames/beauty all 960 540 10;          done_ beauty
step id960;      $PY render.py id $O/frames/id960 421-424 960 540 1;            done_ id960
step keyframes;  $PY render.py beauty $O/keyframes $KF 1920 1080 16;            done_ keyframes
step passes;     $PY render.py id $O/passes/id $KF 1920 1080 1; $PY render.py depth $O/passes/depth $KF 1920 1080 1; $PY render.py line $O/passes/line $KF 1920 1080 1; done_ passes
step c07sil;     $PY c07_silhouette.py;                                         done_ c07sil
echo WRAPUP_RENDER_DONE
