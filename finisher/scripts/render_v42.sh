#!/bin/bash
# v4.2 render queue (tail fix): everything with her in frame is rendered again, no frame is kept. Same resolutions and
# sample counts as the v4.1 queue (render_v41.sh + render_v41b.sh).
set -e
cd /home/user/finisher_A/scripts
PY=/home/user/.venv_bpy/bin/python
O=/home/user/finisher_A
KF=$($PY keyframes.py | tail -1)
DF=$($PY -c "import keyframes as K; print(','.join(map(str, K.drawing_frames())))" | tail -1)
step() { echo "STEP_START $1 $(date -u +%H:%M:%S)"; }
done_() { echo "STEP_END $1 $(date -u +%H:%M:%S)"; }
step tailid;     $PY render.py tailid $O/passes/tailid 120,144,167,168,336,561-570 960 540 1;     done_ tailid
step beauty;     $PY render.py beauty $O/frames/beauty all 960 540 4;            done_ beauty
step id960;      $PY render.py id $O/frames/id960 1501-1504 960 540 1;           done_ id960
step keyframes;  $PY render.py beauty $O/keyframes $KF 1920 1080 4;              done_ keyframes
step passes;     $PY render.py id $O/passes/id $DF 1920 1080 1; $PY render.py depth $O/passes/depth $DF 1920 1080 1; $PY render.py line $O/passes/line $DF 1920 1080 1; done_ passes
step kf_layers;  FXBG_SPP=2 $PY layers.py keyframes 4;                           done_ kf_layers
step masks;      rm -f $O/keyframes_layers/*_pline-*.png; $PY layers.py masks 2;                                          done_ masks
step seedance;   $PY layers.py seedance 2;                                       done_ seedance
step c07;        $PY c07_silhouette.py;                                          done_ c07
echo V42_RENDER_DONE
