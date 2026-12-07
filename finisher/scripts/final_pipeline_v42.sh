#!/bin/bash
# v4.2 after the renders: masks for the beat tool, sheet + prompts (C13 settled), edit, the a4b4e64 mix re-muxed into
# the new review videos (no remix), tail strip, B08/B09 tail id frames, which scene objects she touches, beat tool,
# checks. Sound is not regenerated (brief v4.2).
set -e
cd /home/user/finisher_A/scripts
PY=/home/user/.venv_bpy/bin/python
step() { echo "STEP_START $1 $(date -u +%H:%M:%S)"; }
done_() { echo "STEP_END $1 $(date -u +%H:%M:%S)"; }
python3 -c "import os; n = len(os.listdir('../frames/beauty')); print('beauty frames', n); assert n == 1716"
step id_lo;   rm -rf ../frames/id_lo; $PY render.py id ../frames/id_lo 0-1799 320 180 1;  done_ id_lo
step sheet;   $PY sheet_refresh.py; python3 make_prompts.py;                             done_ sheet
# the sole-lift / B03 455 / B04 knee frames are re-rendered after the queue's beauty step; edit only once they are in
while [ ! -f /tmp/claude-0/s/071364554481/scratchpad/v42b/re375.done ]; do sleep 60; done
step post;    $PY post.py;                                                                done_ post
step cstrip;  $PY contact_strip.py;                                                       done_ cstrip
step remux;   $PY remux_audio.py remux;                                                   done_ remux
step strip;   $PY tail_strip.py;                                                          done_ strip
step tailid2; $PY render.py tailid ../passes/tailid 651,660,671,680,700,719 960 540 1;      done_ tailid2
step contacts; ($PY scene_contacts.py 0 600 & $PY scene_contacts.py 600 1200 & $PY scene_contacts.py 1200 1800 & $PY scene_contacts.py feetpx & wait); $PY scene_contacts.py merge; done_ contacts
step beats;   $PY tools/beat_measure.py ../previs_clean_75s.mp4 --sheet ../exposure_sheet.csv --masks ../frames/id_lo --mask-pattern id_{f:04d}.png --out ../beat_report_v41.json
              python3 beats_to_sheet.py;                                                  done_ beats
step checks;  $PY checks.py > ../checks_run.log 2>&1; $PY checks_md.py; tail -45 ../checks_run.log; done_ checks
ls -la ../*.mp4
echo FINAL_V42_DONE
