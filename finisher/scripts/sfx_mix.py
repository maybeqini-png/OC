"""v4.1 temp track from real recordings only (finisher/audio/sfx_cues.csv + sfx_manifest.csv).

python sfx_mix.py            -> ../audio_mix/previs_mix_75s.wav (NOT committed), ../audio_report.json

Allowed processing only: cut, gain (incl. fades), EQ (ffmpeg lowpass / highpass), pitch (resampling: asetrate + aresample),
reverb (ffmpeg aecho on the recording itself), layering. Nothing in this file creates a signal: every sample comes out of a
downloaded recording decoded by ffmpeg. Voice / breath cues are left empty (the cue sheet has none).

Frames are global (24 fps). `anchor` = a measured key frame from ../audio_anchors.json (audio_anchors.py); when present it
overrides frame_in. align=onset puts the first transient after src_from_s exactly on the frame (20 ms pre-roll kept).
Control rows: SILENCE_B07 mutes every track in [600, 624); CUT_1188 hard-cuts every track that started before 1188.

Gain reference (audio/README.md, 2b86367): before mixing every source file gets one static gain so the whole file's
integrated loudness (EBU R128, measured with ffmpeg's ebur128 filter on exactly the signal the mix decodes: mono, 48 kHz,
no filters) is -20 LUFS; files shorter than 0.5 s are peak-matched to -1 dBFS instead. Then gain_db and proc. After
mixing, one static gain puts the highest sample peak at -1 dBFS (MASTER_TRIM_DB, set by remux_audio.py, adds a static
correction for the AAC encoder so the decoded track lands on -1 dBFS). Gain only: no compressor, no limiter.
"""
import os
import sys
import csv
import json
import math
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SR = 48000
FPS = 24
NF = 1800
PRE = 0.020
OUT_DIR = os.path.join(ROOT, "audio_mix")


def audio_dir():
    for d in (os.environ.get("SFX_AUDIO_DIR", ""), os.path.join(ROOT, "audio"), "/home/user/oc/finisher/audio"):
        if d and os.path.exists(os.path.join(d, "sfx_cues.csv")):
            return d
    raise SystemExit("sfx_cues.csv not found (set SFX_AUDIO_DIR)")


AD = audio_dir()
RAW = os.path.join(AD, "raw")


def local_name(row):
    prefix = "lab__" if row["source"] == "soundeffect-lab" else "commons__"
    return prefix + row["id"] + os.path.splitext(row["file_name"])[1]


def decode(path, t0, dur, filters):
    """ffmpeg decode of a recording segment -> mono float32 at 48 kHz, with the given filter chain."""
    af = ["aresample=%d" % SR] + filters
    cmd = ["ffmpeg", "-v", "error", "-ss", "%.4f" % max(0.0, t0), "-t", "%.4f" % dur, "-i", path,
           "-af", ",".join(af), "-ac", "1", "-ar", str(SR), "-f", "f32le", "pipe:1"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def proc_filters(proc):
    f, pitch = [], 0.0
    for tok in proc.split():
        if tok.startswith("lpf:"):
            f.append("lowpass=f=%s:poles=2" % tok[4:])
        elif tok.startswith("hpf:"):
            f.append("highpass=f=%s:poles=2" % tok[4:])
        elif tok.startswith("pitch:"):
            pitch = float(tok[6:])
        elif tok == "hall":
            f.append("aecho=0.8:0.62:47|97|163|251:0.34|0.25|0.17|0.10")
        elif tok == "dry":
            pass
    if pitch:
        r = 2 ** (pitch / 12.0)
        f = ["asetrate=%d" % int(round(SR * r)), "aresample=%d" % SR] + f      # resampling: pitch and speed together
    return f, pitch


def envelope(x, win=48):
    a = np.abs(x)
    k = np.ones(win) / win
    return np.convolve(a, k, mode="same")


def first_onset(x, search_s=0.6):
    """Transient = the first strong rise of the 1 ms log-energy (>= 50 % of the steepest rise in the window, and loud:
    within 30 dB of the window maximum). Same detector for the source segment and for the placed stem."""
    n = min(len(x), int(search_s * SR))
    if n < 96:
        return 0
    hop = 48
    m = n // hop
    fr = x[: m * hop].reshape(m, hop)
    e = 10 * np.log10(np.mean(fr * fr, axis=1) + 1e-14)
    d = np.diff(e, prepend=e[0] if len(e) else 0.0)
    d[0] = 0.0
    d = np.convolve(d, [0.5, 0.5], mode="same")
    loud = e >= e.max() - 30.0
    cand = np.where(loud)[0]
    if len(cand) == 0 or d.max() <= 0:
        return 0
    dmax = d[: cand[-1] + 1].max()
    for i in range(1, m):
        if d[i] >= 0.5 * dmax and (loud[i] or (i + 1 < m and loud[i + 1])):
            return int((i - 1) * hop)
    return 0


def db(x):
    return 20 * math.log10(max(x, 1e-12))


def lufs(x):
    """Integrated loudness (EBU R128 / ITU-R BS.1770) of a mono 48 kHz float signal, via ffmpeg's ebur128 filter."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
           "-af", "ebur128=framelog=quiet", "-f", "null", "-"]
    err = subprocess.run(cmd, input=x.astype(np.float32).tobytes(), capture_output=True).stderr.decode(errors="replace")
    vals = [ln.split("I:")[1].split("LUFS")[0] for ln in err.splitlines() if ln.strip().startswith("I:")]
    return float(vals[-1]) if vals else float("-inf")


SRC_LEVEL = {}


def source_gain(path):
    """Static level match of one source file: -20 LUFS integrated, or peak -1 dBFS for files shorter than 0.5 s."""
    if path not in SRC_LEVEL:
        cmd = ["ffmpeg", "-v", "error", "-i", path, "-af", "aresample=%d" % SR, "-ac", "1", "-ar", str(SR), "-f", "f32le", "pipe:1"]
        x = np.frombuffer(subprocess.run(cmd, check=True, capture_output=True).stdout, dtype=np.float32).astype(np.float64)
        dur = len(x) / SR
        pk = db(np.max(np.abs(x))) if len(x) else -240.0
        if dur < 0.5:
            g, how, val = -1.0 - pk, "peak", pk
        else:
            val = lufs(x)
            g, how = -20.0 - val, "lufs"
        SRC_LEVEL[path] = {"file": os.path.basename(path), "duration_s": round(dur, 3), "method": how,
                           "measured": round(val, 2), "peak_dbfs": round(pk, 2), "gain_db": round(g, 2)}
    return SRC_LEVEL[path]["gain_db"]


def main():
    cues = list(csv.DictReader(open(os.path.join(AD, "sfx_cues.csv"), encoding="utf-8")))
    man = {r["id"]: r for r in csv.DictReader(open(os.path.join(AD, "sfx_manifest.csv"), encoding="utf-8"))}
    anchors = json.load(open(os.path.join(ROOT, "audio_anchors.json")))
    N = int(NF / FPS * SR)
    stems = []          # (cue_id, start sample, data, target time s or None, source id, onset offset in data)
    report = {"cues": [], "missing_sources": [], "unmatched_rows": [], "control": []}
    controls = [c for c in cues if not c["sfx_id"]]
    for c in cues:
        sid = c["sfx_id"]
        if not sid:
            report["control"].append(c["cue_id"])
            continue
        if sid not in man:
            report["unmatched_rows"].append(c["cue_id"])
            continue
        path = os.path.join(RAW, local_name(man[sid]))
        if not os.path.exists(path):
            report["missing_sources"].append({"cue": c["cue_id"], "sfx": sid})
            continue
        # target frames
        frames = []
        if c["anchor"]:
            name, _, off = c["anchor"].partition("+")
            fr = anchors.get(name, [])
            frames = [f + (int(off) if off else 0) for f in fr]
        if not frames and c["frame_in"]:
            frames = [int(c["frame_in"])]
        note = c["note"]
        if "every 2nd step" in note:
            frames = frames[::2]
        offsets = [0]
        if "stack x4" in note:
            offsets = [0, 0, 1, 1]
        f_out = int(c["frame_out"]) if c["frame_out"] else None
        filt, pitch = proc_filters(c["proc"])
        src0 = float(c["src_from_s"] or 0.0)
        onsets = [float(x) for x in (man[sid]["onsets_s"] or "").split()]
        for i, fr in enumerate(frames):
            for k, fo in enumerate(offsets):
                f = fr + fo
                s0 = src0
                if "round-robin" in note and onsets:
                    cand = [o for o in onsets if o >= src0 - 1e-6] or onsets
                    s0 = max(0.0, cand[i % len(cand)] - 0.03)
                if c["dur_s"]:
                    dur = float(c["dur_s"])
                elif f_out is not None:
                    dur = (f_out - f) / FPS + (PRE if c["align"] == "onset" else 0.0)
                else:
                    dur = 4.0
                rate = 2 ** (pitch / 12.0) if pitch else 1.0
                x = decode(path, s0, dur * rate + 0.6, filt)
                on = first_onset(x) if c["align"] == "onset" else 0
                lead = int(PRE * SR) if c["align"] == "onset" else 0
                for _ in range(4):                       # settle: detect again in exactly the window the stem will have
                    if not lead:
                        break
                    a_ = max(0, on - lead)
                    on2 = a_ + first_onset(x[a_:])
                    if on2 == on:
                        break
                    on = on2
                no_pre = "no pre-roll" in note                # C13_heart: nothing before the frame, onset 0-10 ms after it
                if no_pre:
                    on = first_onset(x)
                    lead = int(0.005 * SR)
                a = max(0, on - lead)
                L = int(dur * SR)
                x = x[a: a + L].copy()
                gain = float(c["gain_db"] or 0.0)
                if "decreasing gain" in note:
                    gain -= 3.0 * i
                x *= 10 ** ((source_gain(path) + gain) / 20.0)
                fi, fo_ = int(c["fade_in_f"] or 0), int(c["fade_out_f"] or 0)
                if fi:
                    n = min(len(x), int(fi / FPS * SR))
                    x[:n] *= np.linspace(0, 1, n)
                if fo_:
                    n = min(len(x), int(fo_ / FPS * SR))
                    x[len(x) - n:] *= np.linspace(1, 0, n)
                if "declick" in note.lower():                # hard cut-out (B16 wind at 1140): 5 ms declick only
                    n = min(len(x), int(0.005 * SR))
                    x[len(x) - n:] *= np.linspace(1, 0, n)
                t = f / FPS
                if no_pre:
                    n = min(len(x), int(0.002 * SR))          # 2 ms declick at the first sample
                    x[:n] *= np.linspace(0, 1, n)
                    start = int(round(t * SR))
                else:
                    start = int(round((t - (on - a) / SR) * SR)) if c["align"] == "onset" else int(round(t * SR))
                if "edit out one beat near 800" in note:          # cut (edit) one heartbeat out near frame 800
                    e = envelope(x, 240)
                    pos = int((801 / FPS) * SR) - start                 # the beat just before the ear twitch (801)
                    if 0 <= pos < len(x):
                        lo = max(0, pos - int(0.55 * SR))
                        pk = lo + int(np.argmax(e[lo: pos + int(0.02 * SR)]))
                        x[max(0, pk - int(0.08 * SR)): pk + int(0.28 * SR)] = 0.0
                        report.setdefault("edits", []).append({"cue": c["cue_id"], "removed_beat_at_s": round((start + pk) / SR, 3)})
                stems.append({"cue": c["cue_id"], "inst": f"{c['cue_id']}#{i}{'.' + str(k) if len(offsets) > 1 else ''}",
                              "start": start, "data": x, "target_s": t if c["align"] == "onset" else None, "sfx": sid,
                              "frame": f})
    # control rows
    for c in controls:
        if c["cue_id"].startswith("SILENCE"):
            a, b = int(c["frame_in"]) / FPS, int(c["frame_out"]) / FPS
            for s in stems:
                i0, i1 = int(a * SR) - s["start"], int(b * SR) - s["start"]
                i0, i1 = max(0, i0), min(len(s["data"]), i1)
                if i1 > i0:
                    s["data"][i0:i1] = 0.0
        elif "nothing but silence" in c["note"]:          # C03_wind_stops: every sound already playing is cut on the card
            tc = int(c["frame_in"]) / FPS
            n5 = int(0.005 * SR)
            for s in stems:
                i0 = int(tc * SR) - s["start"]
                if s["start"] < int(tc * SR) and 0 < i0 < len(s["data"]):
                    s["data"][max(0, i0 - n5):i0] *= np.linspace(1, 0, i0 - max(0, i0 - n5))
                    s["data"][i0:] = 0.0
                    report.setdefault("edits", []).append({"cue": c["cue_id"], "cut_stem": s["inst"], "at_frame": int(c["frame_in"])})
        elif c["cue_id"].startswith("CUT_"):
            tc = int(c["frame_in"]) / FPS
            for s in stems:
                if s["start"] < int(tc * SR):
                    i0 = int(tc * SR) - s["start"]
                    if i0 < len(s["data"]):
                        s["data"][i0:] = 0.0
    # measure each onset-aligned stem before mixing (independent detector on the placed stem)
    for s in stems:
        if s["target_s"] is None:
            continue
        x = s["data"]
        if np.max(np.abs(x)) <= 0:
            report["cues"].append({"inst": s["inst"], "frame": s["frame"], "muted_by_control": True})
            continue
        on = first_onset(x)
        t_on = (s["start"] + on) / SR
        err = (t_on - s["target_s"]) * 1000
        report["cues"].append({"inst": s["inst"], "frame": s["frame"], "target_s": round(s["target_s"], 4),
                               "onset_s": round(t_on, 4), "error_ms": round(err, 2), "pass": bool(abs(err) <= 10.0)})
    mix = np.zeros(N)
    for s in stems:
        a = max(0, s["start"])
        d = s["data"][a - s["start"]:]
        b = min(N, a + len(d))
        if b > a:
            mix[a:b] += d[: b - a]
    pk = np.max(np.abs(mix))
    trim = float(os.environ.get("MASTER_TRIM_DB", "0") or 0.0)
    master = -1.0 - db(pk) + trim                       # one static gain: highest sample peak at -1 dBFS (+ AAC trim)
    mix *= 10 ** (master / 20.0)
    report["source_level_match"] = sorted(SRC_LEVEL.values(), key=lambda r: r["file"])
    report["peak_before_master_dbfs"] = round(db(pk), 2)
    report["master_gain_db"] = round(master, 3)
    report["master_trim_db"] = trim
    report["peak_dbfs"] = round(db(np.max(np.abs(mix))), 2)
    sil = {}
    for name, (a, b) in {"B07_600_624": (600, 624), "B15_984_1008": (984, 1008), "C04_C06_1188_1303": (1188, 1303),
                         "C12_1560_1608": (1560, 1608)}.items():
        seg = mix[int(a / FPS * SR): int(b / FPS * SR)]
        sil[name] = {"peak_dbfs": round(db(np.max(np.abs(seg)) if len(seg) else 0.0), 1), "pass": bool((np.max(np.abs(seg)) if len(seg) else 0.0) < 10 ** (-60 / 20))}
    report["silence"] = sil
    seg = mix[int(1140 / FPS * SR): int((1164 / FPS - PRE) * SR)]     # C03: wind cut on the card; up to the 1164 mote's 20 ms pre-roll
    report["c03_1140_1164_peak_dbfs"] = round(db(np.max(np.abs(seg))), 1)
    pre = mix[int(1560 / FPS * SR): int(1608 / FPS * SR)]
    report["c13_samples_before_1608"] = int(np.count_nonzero(pre))
    report["n_instances"] = len(stems)
    report["cue_rows"] = len(cues)
    report["rows_with_manifest_source"] = sum(1 for c in cues if c["sfx_id"] and c["sfx_id"] in man)
    report["control_rows"] = len(controls)
    report["onset_pass"] = all(r.get("pass", True) for r in report["cues"])
    os.makedirs(OUT_DIR, exist_ok=True)
    wav = os.path.join(OUT_DIR, "previs_mix_75s.wav")
    st = np.stack([mix, mix], axis=1).astype(np.float32)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0", "-c:a", "pcm_s16le", wav]
    subprocess.run(cmd, input=st.tobytes(), check=True)
    json.dump(report, open(os.path.join(ROOT, "audio_report.json"), "w"), indent=1, ensure_ascii=False)
    bad = [r for r in report["cues"] if r.get("pass") is False]
    print("instances", len(stems), "onset errors > 10 ms:", len(bad), "silence:", {k: v["peak_dbfs"] for k, v in sil.items()},
          "peak", report["peak_dbfs"], "missing", report["missing_sources"])
    for r in bad[:20]:
        print("  BAD", r)


if __name__ == "__main__":
    main()
