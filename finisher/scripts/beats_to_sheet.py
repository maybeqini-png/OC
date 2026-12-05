"""Write the beats measured by tools/beat_measure.py on the clean video into the exposure sheet (brief v1 2 / ADK:
the beat is never taken from the prompt - every cut is measured frame by frame).

Adds two columns to ../exposure_sheet.csv: beat_measured (the measured beat of the run that holds the frame: 1 / 2 / 3 /
hold / slow / card) and beat_match (the tool's verdict for that run).
"""
import os
import csv
import json

O = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def run_ranges(br):
    out = []
    for r in br["runs"]:
        a, b = (int(x) for x in r["frames"].split("-"))
        out.append((a, b, r))
    return out


def main():
    br = json.load(open(os.path.join(O, "beat_report_v41.json")))
    runs = run_ranges(br)
    p = os.path.join(O, "exposure_sheet.csv")
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    for row in rows:
        f = int(row["frame"])
        hit = [r for a, b, r in runs if a <= f <= b]
        row["beat_measured"] = str(hit[0]["measured"]) if hit else ""
        row["beat_match"] = ("yes" if hit[0]["match"] else "no") if hit else ""
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("exposure sheet: measured beats for", sum(1 for r in rows if r["beat_measured"]), "of", len(rows), "frames")


if __name__ == "__main__":
    main()
