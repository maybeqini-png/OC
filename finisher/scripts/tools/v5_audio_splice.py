"""v5: the act 1 / act 3 audio must stay sample-identical to the v4.2b track (a4b4e64 mix). The mixer renders the whole
75 s from the current anchors, and some act 3 anchors have moved since that mix was made, so act 2 is spliced in:
samples [360, 1080) frames come from the new mix (same master gain: MASTER_TRIM_DB=0.2 as in v4.2b), the rest is the
v4.2b track. python tools/v5_audio_splice.py OLD.wav NEW.wav OUT.wav"""
import json
import sys
import wave

import numpy as np

A, B, FPS = 360, 1080, 24


def read(p):
    w = wave.open(p)
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, w.getnchannels())
    return a, w.getframerate()


def main(old, new, out):
    o, sr = read(old)
    n, sr2 = read(new)
    assert sr == sr2 and o.shape == n.shape, (sr, sr2, o.shape, n.shape)
    s0, s1 = int(A / FPS * sr), int(B / FPS * sr)
    m = o.copy()
    m[s0:s1] = n[s0:s1]
    w = wave.open(out, "wb")
    w.setnchannels(m.shape[1]); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(m.astype(np.int16).tobytes())
    w.close()
    r = {"splice_samples": [s0, s1], "step_at_start": int(np.abs(n[s0].astype(int) - o[s0 - 1].astype(int)).max()),
         "step_at_end": int(np.abs(o[s1].astype(int) - n[s1 - 1].astype(int)).max()),
         "new_vs_old_at_start_sample": int(np.abs(n[s0 - 1].astype(int) - o[s0 - 1].astype(int)).max()),
         "new_vs_old_at_end_sample": int(np.abs(n[s1].astype(int) - o[s1].astype(int)).max())}
    print(json.dumps(r))


if __name__ == "__main__":
    main(*sys.argv[1:])
