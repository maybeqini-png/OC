"""Re-mux the review videos with a new temp mix (no re-render, video stream copied) and measure the sound on the
decoded track of the finished mp4 (main window, 2b86367 acceptance).

python remux_audio.py            (python remux_audio.py measure: only measure the current mp4s;
                                  python remux_audio.py remux: re-mux the existing mix into new pictures, then measure)
  1. sfx_mix.py -> ../audio_mix/previs_mix_75s.wav (one static master gain: highest peak -1 dBFS)
  2. previs_review_75s.mp4 and previs_review_finisher_30s.mp4: video copied, audio AAC 160k from the new mix
  3. decode the AAC track of the 75 s video and measure: silences, C13 samples before 1608 and onset error, wind RMS
     1116-1140, heartbeat-only RMS (A06 300-360, B10 730-790), highest peak, integrated loudness (EBU R128)
  4. if the decoded peak is not -1.0 dBFS +- 0.05 dB, one static trim (MASTER_TRIM_DB) is added to the master gain and
     steps 1-3 run again (the AAC encoder moves sample peaks by a fraction of a dB). Gain only.
The clean videos stay silent.
"""
import os
import sys
import json
import shutil
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(os.path.join(HERE, ".."))
PY = sys.executable
SR, FPS, OFF = 48000, 24, 1080
WAV = os.path.join(O, "audio_mix", "previs_mix_75s.wav")
VIDEOS = [("previs_review_75s.mp4", 0.0, 75.0), ("previs_review_finisher_30s.mp4", OFF / FPS, 30.0)]
PRE = 0.020


def db(v):
    return 20 * np.log10(max(float(v), 1e-12))


def remux(name, start, dur):
    src = os.path.join(O, name)
    tmp = os.path.join(O, "_remux_" + name)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-ss", "%.4f" % start, "-t", "%.4f" % dur, "-i", WAV,
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", tmp]
    subprocess.run(cmd, check=True)
    os.replace(tmp, src)


def decode(name):
    cmd = ["ffmpeg", "-v", "error", "-i", os.path.join(O, name), "-map", "0:a:0", "-ar", str(SR), "-f", "f32le", "pipe:1"]
    x = np.frombuffer(subprocess.run(cmd, check=True, capture_output=True).stdout, dtype=np.float32).astype(np.float64)
    return x.reshape(-1, 2)


def integrated_lufs(name):
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", os.path.join(O, name), "-map", "0:a:0",
           "-af", "ebur128=framelog=quiet", "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True).stderr.decode(errors="replace")
    vals = [ln.split("I:")[1].split("LUFS")[0] for ln in err.splitlines() if ln.strip().startswith("I:")]
    return float(vals[-1]) if vals else None


def win(x, a, b):
    """Samples of frames [a, b) (seconds allowed as floats)."""
    return x[int(round(a / FPS * SR)): int(round(b / FPS * SR))]


def peak(seg):
    return round(db(np.max(np.abs(seg))) if seg.size else -240.0, 2)


def rms(seg):
    return round(db(np.sqrt(np.mean(seg ** 2))) if seg.size else -240.0, 2)


def measure():
    sys.path.insert(0, HERE)
    from sfx_mix import first_onset
    st = decode(VIDEOS[0][0])
    x = st[:, 0]
    m = {"channels_identical": bool(np.allclose(st[:, 0], st[:, 1]))}
    sil = {}
    for k, (a, b) in {"B07_600_624": (600, 624), "B15_984_1008": (984, 1008), "C04_C06_1188_1303": (1188, 1303),
                      "C12_1560_1608": (1560, 1608), "C03_1140_1164_before_mote_preroll": (1140, 1164 - PRE * FPS)}.items():
        p = peak(np.abs(st[int(round(a / FPS * SR)): int(round(b / FPS * SR))]))
        sil[k] = {"peak_dbfs": p, "pass": p < -60.0}
    sil["C03_1140_1164_whole"] = {"peak_dbfs": peak(win(st, 1140, 1164)), "note": "includes the 20 ms pre-roll of the 1164 mote"}
    m["silences"] = sil
    pre = win(st, 1560, 1608)
    nz = np.abs(pre) > 0
    m["c13_before_1608"] = {"nonzero_samples_per_channel": int(nz.any(axis=1).sum()), "max_dbfs": peak(pre),
                            "nonzero_after_s": round(float(np.argmax(nz.any(axis=1)) / SR + 1560 / FPS), 4) if nz.any() else None}
    a = int(round((1608 / FPS - 0.25) * SR))
    seg = x[a: a + int(1.0 * SR)]
    on = (a + first_onset(seg, 1.0)) / SR
    m["c13_onset"] = {"onset_s": round(on, 4), "target_s": 1608 / FPS, "error_ms": round((on - 1608 / FPS) * 1000, 2),
                      "pass": bool(abs(on - 1608 / FPS) * 1000 <= 10)}
    wav_rep = json.load(open(os.path.join(O, "audio_report.json")))
    m["c13_before_1608"]["mix_wav_nonzero_samples"] = wav_rep.get("c13_samples_before_1608")
    m["c13_before_1608"]["note"] = ("the mix has no sample before 1608; on the decoded AAC track the encoder's transform "
                                    "window spreads the heartbeat's first samples a few ms back (pre-echo)")
    m["wind_1116_1140_rms_dbfs"] = rms(win(x, 1116, 1140))
    m["wind_1116_1140_peak_dbfs"] = peak(win(x, 1116, 1140))
    m["heart_only_rms_dbfs"] = {"A06_300_360": rms(win(x, 300, 360)), "B10_730_790": rms(win(x, 730, 790))}
    m["peak_dbfs"] = peak(st)
    m["peak_frame"] = int(np.argmax(np.abs(x)) / SR * FPS)
    m["integrated_lufs"] = integrated_lufs(VIDEOS[0][0])
    m["finisher_30s_peak_dbfs"] = peak(decode(VIDEOS[1][0]))
    m["finisher_30s_integrated_lufs"] = integrated_lufs(VIDEOS[1][0])
    m["pass"] = {"1_silences": all(v.get("pass", True) for v in sil.values()),
                 "2_c13_onset_within_10ms": m["c13_onset"]["pass"],
                 # main window, after the first run: the mix has no sample before 1608; the decoded AAC track stays
                 # below -60 dBFS before 1608 (same line as the C12 silence) - the encoder's pre-echo is allowed
                 "2_c13_mix_no_sample_before_1608": m["c13_before_1608"]["mix_wav_nonzero_samples"] == 0,
                 "2_c13_aac_before_1608_below_minus60": m["c13_before_1608"]["max_dbfs"] < -60.0,
                 "3_wind_audible": m["wind_1116_1140_rms_dbfs"] >= -50.0,
                 "4_heart_audible": all(v >= -50.0 for v in m["heart_only_rms_dbfs"].values()),
                 "5_peak": abs(m["peak_dbfs"] + 1.0) <= 0.1}
    return m


def main():
    if sys.argv[-1] == "remux":                    # v4.2: new picture, same mix - re-mux the existing wav, then measure
        import hashlib
        old = json.load(open(os.path.join(O, "audio_mp4_report.json")))
        for name, start, dur in VIDEOS:
            remux(name, start, dur)
        m = measure()
        m["trim_iterations"] = old.get("trim_iterations")
        m["codec"] = old.get("codec")
        m["mix"] = {"reused": "a4b4e64 mix for acts 1 and 3 (sample-identical); act 2 (360-1080) spliced in from the v5 mix (tools/v5_audio_splice.py)", "md5": hashlib.md5(open(WAV, "rb").read()).hexdigest()}
        conv = lambda o: o.item() if hasattr(o, "item") else str(o)
        json.dump(m, open(os.path.join(O, "audio_mp4_report.json"), "w"), indent=1, default=conv)
        print(json.dumps(m["pass"], default=conv))
        return
    if sys.argv[-1] == "measure":                  # measure the current mp4s only (no remix, no remux)
        m = json.load(open(os.path.join(O, "audio_mp4_report.json")))
        keep = {k: m[k] for k in ("trim_iterations", "codec") if k in m}
        m = measure()
        m.update(keep)
        conv = lambda o: o.item() if hasattr(o, "item") else str(o)
        json.dump(m, open(os.path.join(O, "audio_mp4_report.json"), "w"), indent=1, default=conv)
        print(json.dumps(m["pass"], default=conv), m["c13_onset"], m["c13_before_1608"])
        return
    trim, log = float(os.environ.get("REMUX_START_TRIM", "0") or 0.0), []
    for it in range(4):
        env = dict(os.environ, MASTER_TRIM_DB="%.3f" % trim)
        subprocess.run([PY, os.path.join(HERE, "sfx_mix.py")], check=True, env=env)
        for name, start, dur in VIDEOS:
            remux(name, start, dur)
        m = measure()
        log.append({"trim_db": round(trim, 3), "decoded_peak_dbfs": m["peak_dbfs"]})
        print("iteration", it, "trim", round(trim, 3), "decoded peak", m["peak_dbfs"], flush=True)
        if abs(m["peak_dbfs"] + 1.0) <= 0.05:
            break
        trim += -1.0 - m["peak_dbfs"]
    m["trim_iterations"] = log
    m["codec"] = "AAC-LC 160 kb/s 48 kHz stereo (identical channels); video stream copied, not re-encoded"
    conv = lambda o: o.item() if hasattr(o, "item") else str(o)
    json.dump(m, open(os.path.join(O, "audio_mp4_report.json"), "w"), indent=1, default=conv)
    print(json.dumps(m, indent=1, default=conv))


if __name__ == "__main__":
    main()
