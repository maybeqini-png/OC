"""Rewrite the 'events' and 'sound' columns of ../exposure_sheet.csv from timeline.py (no Blender, the .blend is untouched).
build.py writes the same values; this is for refreshing the sheet after the audio anchors were measured."""
import os
import csv
import timeline as T

p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "exposure_sheet.csv")
rows = list(csv.DictReader(open(p, encoding="utf-8")))
for r in rows:
    g = int(r["frame"])
    r["events"] = ";".join(T.events_of(g))
    r["sound"] = ";".join(T.sound_cues(g))
    cut = T.cut_of(g)
    r["focal_mm"] = cut[5] if cut[5] else ""
with open(p, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("sheet refreshed", len(rows), "rows;", sum(1 for r in rows if r["sound"]), "frames with sound cues")
