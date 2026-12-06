#!/bin/bash
# After the renders (v4.1 + de-AI pass): masks for the beat tool, sound, sheet, prompts, edit, beat tool, checks.
set -e
cd /home/user/finisher_A/scripts
PY=/home/user/.venv_bpy/bin/python
step() { echo "STEP_START $1 $(date -u +%H:%M:%S)"; }
done_() { echo "STEP_END $1 $(date -u +%H:%M:%S)"; }
python3 -c "import os; n = len(os.listdir('../frames/beauty')); print('beauty frames', n); assert n == 1716"
step id_lo;   rm -rf ../frames/id_lo; $PY render.py id ../frames/id_lo 0-1799 320 180 1;  done_ id_lo
step audio;   $PY audio_anchors.py; $PY sfx_mix.py; $PY sheet_refresh.py; python3 make_prompts.py; done_ audio
step post;    $PY post.py;                                                                done_ post
step remux;   $PY remux_audio.py;                                                         done_ remux   # level-matched mix, measured on the mp4
step beats;   $PY tools/beat_measure.py ../previs_clean_75s.mp4 --sheet ../exposure_sheet.csv --masks ../frames/id_lo --mask-pattern id_{f:04d}.png --out ../beat_report_v41.json
              python3 beats_to_sheet.py;                                                  done_ beats
step checks;  $PY checks.py > ../checks_run.log 2>&1; $PY checks_md.py; tail -45 ../checks_run.log; done_ checks
ls -la ../*.mp4
echo FINAL_PIPELINE_DONE
