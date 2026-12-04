"""Key-frame list for Step B (first/last frame of every cut + key poses)."""
import common as C

KEY_POSES = {
    14: "enemy knee lands", 48: "C02 inhale ('a'), lips part", 249: "C07 tsuba pushed out, habaki shows", 258: "C07 right hand takes the hilt", 30: "axe lands", 78: "origin_mote drips from the blade tip", 90: "one-stroke circle half drawn",
    108: "TIME STOP (seal)", 224: "hyoshigi 1 (halo slows)", 306: "afterimage 1 left in the air", 160: "plaza peeling away", 175: "domain revealed",
    228: "halo stops", 246: "thumb pushes tsuba", 268: "traverse through frozen dust",
    300: "hit 1", 312: "hit 2", 324: "hit 3", 336: "hit 4", 366: "collapse midway (edge-on paper)", 384: "collapse end 5%",
    408: "apex hold", 420: "CUT (1D line)", 442: "hero lands", 480: "tome-e", 588: "TIME RESUMES (click)",
    594: "plaza flies back, right halo shards fall", 630: "enemy body hits ground (stage 3)", 684: "eyes closing, light point", 696: "light gone (0D)",
}


def keyframes():
    fr = {}
    for c in C.CUTS:
        if c[5] is None:
            continue
        fr.setdefault(c[1], f"{c[0]} first")
        fr.setdefault(c[2] - 1, f"{c[0]} last")
    for f, t in KEY_POSES.items():
        fr[f] = (fr[f] + " / " if f in fr else "") + t
    return dict(sorted(fr.items()))


if __name__ == "__main__":
    print(",".join(str(f) for f in keyframes()))
