#!/bin/bash
# Final renders of the S01 blockout. Usage: bash tools/render_all.sh
cd "$(dirname "$0")/.."; B=02_blockout/S01_rain_street.blend; O=03_renders
R() { python3 tools/render_view.py $B "$@" 2>&1 | grep -E "^rendered|Error|Traceback"; }
R CAM_PLATE $O/plate_whitemodel.png --samples 64
R CAM_PLATE $O/plate_id.png --mode id --opaque
R CAM_S01 $O/S01_base_whitemodel.png --samples 96
R CAM_S01 $O/S01_id.png --mode id --opaque
R CAM_S01 $O/S01_depth.png --mode depth --opaque
R CAM_S01 $O/S01_normal.png --mode normal --opaque
R CAM_S01 $O/S01_id_no_umbrella.png --mode id --hide PROP_umbrella
R CAM_S01_GEMINI_LITERAL $O/S01_gemini_literal_whitemodel.png --samples 64
R CAM_S01_EXTENDED $O/S01_extended_canvas_whitemodel.png --samples 64
R CAM_THIRD $O/layout_third_person.png --samples 64 --show HELPERS
R CAM_TOP $O/layout_top.png --samples 32 --show HELPERS
