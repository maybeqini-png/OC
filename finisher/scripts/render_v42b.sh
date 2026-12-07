#!/bin/bash
# v4.2b (main window, after the first v4.2 report + the contact scan): tail round her right side onto the floor in
# B08-B09; the scene objects in the tail's obstacles; her parts kept out of the scene (club taps / turns, B04 vault,
# B07 hit, B08 pillar, slump club / cord / beads on the ground, enso kojiri, naijin floor, C08-C10 offsets).
# The full beauty pass of render_v42.sh had run with the earlier .blend: only the frames whose matrices changed
# (every object, against that .blend) are rendered again; everything after the beauty step is rendered from this
# .blend (render_v42.sh's later steps never ran).
set -e
cd /home/user/finisher_A/scripts
PY=/home/user/.venv_bpy/bin/python
O=/home/user/finisher_A
step() { echo "STEP_START $1 $(date -u +%H:%M:%S)"; }
done_() { echo "STEP_END $1 $(date -u +%H:%M:%S)"; }
step build;      $PY build.py;                                                    done_ build
KF=$($PY keyframes.py | tail -1)
DF=$($PY -c "import keyframes as K; print(','.join(map(str, K.drawing_frames())))" | tail -1)
step beauty;     $PY render.py beauty $O/frames/beauty "$1" 960 540 4;            done_ beauty
step tailid;     $PY render.py tailid $O/passes/tailid 120,144,167,168,336,561-570,651,660,671,680,700,719 960 540 1; done_ tailid
step id960;      $PY render.py id $O/frames/id960 1501-1504 960 540 1;           done_ id960
step keyframes;  $PY render.py beauty $O/keyframes $KF 1920 1080 4;              done_ keyframes
step passes;     $PY render.py id $O/passes/id $DF 1920 1080 1; $PY render.py depth $O/passes/depth $DF 1920 1080 1; $PY render.py line $O/passes/line $DF 1920 1080 1; done_ passes
step kf_layers;  FXBG_SPP=2 $PY layers.py keyframes 4;                           done_ kf_layers
step masks;      rm -f $O/keyframes_layers/*_pline-*.png; $PY layers.py masks 2;                                          done_ masks
step seedance;   $PY layers.py seedance 2;                                       done_ seedance
step c07;        $PY c07_silhouette.py;                                          done_ c07
echo V42B_RENDER_DONE
