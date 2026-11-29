#!/bin/bash
# Build every acting state blend and render its layers. Usage: bash tools/build_layers.sh [samples]
cd "$(dirname "$0")/.."; SMP=${1:-16}
for s in $(python3 -c "import json;print(' '.join(json.load(open('tools/states.json'))['states']))"); do
  st=$(python3 -c "import json;print(json.dumps(json.load(open('tools/states.json'))['states']['$s']))")
  python3 tools/t1_scene.py "$st" layers/$s.blend --points layers/$s/points.json 2>&1 | grep -E "^built|Error" &
  wait
  python3 tools/t1_render.py layers/$s.blend layers/$s --samples $SMP --shadow-samples 64 2>&1 | grep -E "Error|Traceback" 
  echo "done $s"
done
