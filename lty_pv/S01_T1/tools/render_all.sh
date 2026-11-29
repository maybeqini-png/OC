#!/bin/bash
# All T1 deliverables. Usage: bash tools/render_all.sh [song.mp3]
cd "$(dirname "$0")/.."; A=${1:+--audio $1}
C() { python3 tools/t1_comp.py "$@" $A; }
C out/S01_T1_main_cutF0115.mp4 --cut 115 & C out/S01_T1_norain_cutF0115.mp4 --cut 115 --norain & C out/S01_T1_cutF0113.mp4 --cut 113 & C out/S01_T1_cutF0117.mp4 --cut 117 & wait
C out/S01_T1_cutF0121.mp4 --cut 121 & C out/S01_T1_cutF0140.mp4 --cut 140 & C out/S01_T1_phone_640x360_cutF0115.mp4 --cut 115 --size 640x360 & wait
