"""Key-frame list for Step B (global frames 0..1799): first / last frame of every non-card cut + key poses."""
import os
import timeline as T

OFF = T.OFF
# acts 1-2 (new in v4 / v4.1)
KEY_POSES_12 = {
    84: "A02 boot lands on the last step", 186: "A04 one ear turns forward", 260: "A06 MUTE rising, magenta in the gaps",
    288: "A06 MUTE standing", 312: "A07 head tilt (ears up)", 378: "B01 axe edge passes her nose", 381: "B01 lantern split",
    456: "B03 kojiri taps the wrist", 470: "B03 taps the knee", 501: "B04 foot on the haft", 510: "B04 kojiri on the helmet",
    522: "B04 flip", 534: "B04 lands behind it", 564: "B05 tail flick", 597: "B06 helmet turned (no face)",
    603: "B07 ears up (E3)", 606: "B07 backhand hits her (E4)", 632: "B08 into the pillar, bell starts swinging",
    672: "B09 bead breaks", 681: "B09 fragment bounce 1", 760: "B10 MUTE raises the axe against the sun",
    801: "B11 ear twitch", 822: "B12 axe in the slab, she is gone", 870: "B13 cord in her teeth", 936: "B13 tasuki tied",
    963: "B14 eyes fully open (E6)", 1036: "B16 steps in", 1038: "B16 kojiri on the haft", 1066: "B17 axe spinning up",
}
# act 3 = the v3 finisher key poses, shifted by +1080 and updated for v4.1 (enso, naijin, mirror-back halo)
KEY_POSES_3 = {
    14: "enemy knee lands", 30: "axe lands", 48: "C02 inhale ('a'), eyes open (E6)", 78: "origin_mote drips from the kojiri",
    90: "kojiri on the slab beside the mote", 102: "enso half drawn", 108: "TIME STOP: the enso closes",
    140: "halo rises (mirror back)", 160: "vermilion pillars rising", 175: "misu down, shimenawa taut",
    210: "coffered ceiling closing", 224: "hyoshigi 1 (halo slows)", 228: "halo locks, last ceiling cell closes",
    246: "thumb pushes tsuba", 249: "C07 tsuba pushed out, habaki shows", 258: "C07 right hand takes the hilt",
    268: "traverse through frozen dust", 300: "hit 1", 306: "afterimage 1 left in the air", 312: "hit 2", 324: "hit 3",
    336: "hit 4", 366: "collapse midway (pressed into the ema)", 384: "collapse end 5% (warrior picture on the ema)",
    408: "apex hold", 420: "CUT (1D line)", 442: "hero lands", 480: "tome-e (head on the knob seat)", 555: "chiburi",
    588: "TIME RESUMES (click), naijin peels", 594: "halo crescents fall", 630: "enemy body hits ground (stage 3)",
    640: "zanshin ear still on MUTE", 684: "eyes closing, light point", 696: "light gone (0D)",
}
KEY_POSES = dict(KEY_POSES_12)
KEY_POSES.update({f + OFF: t for f, t in KEY_POSES_3.items()})


# v4.1: every Step B drawing frame (prompts/stepB_drawings.csv) also gets its layers
DRAWING_FRAMES = {10: "A01 birds", 40: "A01 leaves", 186: "A04 eyes lifted after the slow blink", 192: "A04 one-sided smile",
                  336: "A07 side glance, tail stops", 405: "B02 glance at the lantern", 423: "B02 looks back, smile",
                  552: "B05 side glance back", 607: "B07 impact frame 2", 609: "B07 thrown (E4)", 691: "B09 bounce 2",
                  834: "B12 half-kneeling at the edge", 957: "B14 lids half up", 1057: "B17 rotation 2", 1058: "B17 rotation 3",
                  1059: "B17 rotation 4", 1060: "B17 rotation 5", 1061: "B17 rotation 6"}
import seedance_plan as _SP                          # de-AI pass: one action per Seedance generation - the shared
DRAWING_FRAMES.update({f: t for f, t in _SP.BOUNDARY_DRAWINGS.items() if f not in DRAWING_FRAMES})   # boundary frames
KEY_POSES.update({f: t for f, t in DRAWING_FRAMES.items() if f not in KEY_POSES})


def drawing_frames():
    """The Step B drawing frames (prompts/stepB_drawings.csv): these get the compositing layers, masks and passes;
    the other key poses only get a beauty keyframe for reference."""
    import csv
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prompts", "stepB_drawings.csv")
    if not os.path.exists(p):
        return sorted(keyframes())
    return sorted({int(r["frame"]) for r in csv.DictReader(open(p, encoding="utf-8"))})


def keyframes():
    fr = {}
    for c in T.CUTS:
        if c[5] is None:
            continue
        fr.setdefault(c[1], f"{c[0]} first")
        fr.setdefault(c[2] - 1, f"{c[0]} last")
    for f, t in KEY_POSES.items():
        if f in T.CARDS:
            continue
        fr[f] = (fr[f] + " / " if f in fr else "") + t
    return dict(sorted(fr.items()))


if __name__ == "__main__":
    print(",".join(str(f) for f in keyframes()))
