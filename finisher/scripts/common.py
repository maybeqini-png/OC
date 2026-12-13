"""Shared timeline data for the finisher previs (Step A, revision v2: domain + time stop + space + dimension).

All frame numbers are 0-based, ranges are [start, end) (start inclusive, end exclusive).
24 fps, 720 frames = 30.0 s. Three 240-frame segments (= the three clean 10 s slices).
"""
import os

FPS = 24
NFRAMES = 720
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = ROOT

# id, start, end, segment, shot description, lens(mm) or None for cards
CUTS = [
    ("C01", 0, 36, 1, "extreme wide, low 24mm, slow push-in: enemy guard broken, kneels, axe lands f30", 24),
    ("C02", 36, 60, 1, "hero eye ECU 85mm: head tilt 17deg, only eyelids + hair tips move", 85),
    ("C03", 60, 72, 1, "title card #1 placeholder (black in clean)", None),
    ("C04", 72, 120, 1, "v4.1 high front 3/4 43mm: mote drips from the kojiri, enso drawn in one stroke (r 1.1 m) 96-108, TIME STOPS at f108", 43),
    ("C05", 120, 192, 1, "extreme wide, pull back + rise: plaza peels into 6 layers, mirror floor + horizon, halo rises", 24),
    ("C06", 192, 240, 1, "v4.1 worm's-eye 24mm on the line knob->head: ceiling closes, halo locks at f228, her head on the knob seat", 24),
    ("C07", 240, 264, 2, "ECU left hand + tsuba: thumb pushes the tsuba, 'tak' at f240", 60),
    ("C08", 264, 288, 2, "medium whip-pan: anticipation 2f, traverse 6f through frozen dust (parted), whip 16f", 38),
    ("C09", 288, 348, 2, "continuous orbit round the frozen enemy: 4 slashes, hits f300/312/324/336, slash planes stay", 28),
    ("C10", 348, 408, 2, "camera orbits 180deg and rises: dimension collapse 348-384 (enemy/slashes/debris -> 5% thick), hero leaps", 32),
    ("C11", 408, 480, 2, "camera falls along (holds during 408-417 and 421-425): apex hold, downstroke 3f, CUT f420 (1D line, halves shift 0.1 m), impact 421-424", 40),
    ("C12", 480, 528, 3, "v4.1 85mm from behind the halo: tome-e (harmony), her head inside the knob seat, slow push, absolute silence", 85),
    ("C13", 528, 552, 3, "title card #2 placeholder (black in clean)", None),
    ("C14", 552, 600, 3, "medium close: noto; f588 tsuba hits koiguchi = TIME RESUMES; f590 all slashes land", 40),
    ("C15", 600, 672, 3, "full shot following the hero, pull back + rise: enemy falls with dust, hero walks off, dusk plaza again", 32),
    ("C16", 672, 720, 3, "hero face close-up: eyes close, last light point shrinks to nothing (0D) 672-696; last 24f hold", 85),
]

SEGMENTS = {
    1: ("Seg1 Trigger+Domain/起・領域展開", 0, 240),
    2: ("Seg2 Strikes in stopped time/停止の中の斬撃", 240, 480),
    3: ("Seg3 Stop->Resume->End/止・時間再開・終", 480, 720),
}

# Beat ranges: (start, end, beat). beat: 1/2/3, 'hold' (no new poses), 'card',
# 'slow' = hit-stop / apex hold at 0.01x speed (v3 G1: tiny motion every frame, never a dead frame)
BEATS = [
    (0, 36, 2), (36, 60, 3), (60, 72, "card"), (72, 96, 3), (96, 108, 1), (108, 120, 3), (120, 192, 3), (192, 240, 3),
    (240, 264, 3), (264, 288, 1),
    (288, 301, 1), (301, 304, "slow"), (304, 313, 1), (313, 316, "slow"), (316, 325, 1), (325, 328, "slow"),
    (328, 337, 1), (337, 340, "slow"), (340, 348, 1),
    (348, 408, 2),
    (408, 417, "slow"), (417, 421, 1), (421, 425, "slow"), (425, 480, 1),
    (480, 528, "hold"), (528, 552, "card"), (552, 584, 2), (584, 600, 1),
    (600, 672, 3), (672, 696, 3), (696, 720, "hold"),
]
SLOW_ANCHOR = {301: 300, 313: 312, 325: 324, 337: 336, 408: 408, 421: 420}   # slow run start -> anchor frame

TIME_STOP = (108, 588)          # world frozen for frames 108..587 (time resumes at 588)
HALO_STOP = 228
HALO_CLAP1 = 224               # first hyoshigi: halo spin halves
COLLAPSE = (348, 384)
CUT_F = 420
HITS = [300, 312, 324, 336, 420]
# v6 (brief v6): act 3 rework. C09: hand-placed drawings between the hit-stops (antic held 2f, two tsume breakdowns,
# contact, the R14 follow-through held 2f, two dash drawings); the hit-stops stay 0.01x
import os as _os
V6 = _os.environ.get("V6", "1") == "1"
C09_DRAWINGS = [288, 291, 294, 295, 296, 298, 299, 300, 304, 306, 307, 308, 310, 311, 312, 316, 318, 319, 320, 322, 323, 324,
                328, 330, 331, 332, 334, 335, 336, 340, 343, 345, 347]
if V6:
    BEATS = [(a, b, "keys" if (288 <= a < 348 and bt == 1) else bt) for a, b, bt in BEATS]

HITSTOP = {300: (301, 304), 312: (313, 316), 324: (325, 328), 336: (337, 340), 420: (421, 425)}
HOLDS = list(range(480, 528)) + list(range(696, 720))
IMPACT = [421, 422, 423, 424]          # impact-frame markers (review only; they sit on the 420 hit-stop)
IMPACT_KIND = {421: "white", 422: "white", 423: "sil", 424: "sil"}
CARDS = list(range(60, 72)) + list(range(528, 552))
SHATTER = {1: 588, 0: 592}     # halo half side (1 = right/+X, 0 = left/-X) -> shatter frame
MOTE = {"drip": 75, "detach": 78, "land": 84, "arc_end": 96, "vanish": 696}
ENEMY_STAGES = {590: "armor splits along the cut", 600: "kneel loses support (600-620)", 630: "hits the ground, dust",
                672: "dust settled"}
# temp audio cue sheet (G5: sound first, keys aligned to it). kind: sharp / hardwood / dull / burst / soft / env
SOUNDS = [
    (0, "env", "guard break"), (14, "env", "knee hits ground"), (30, "env", "axe lands"), (84, "soft", "mote lands"),
    (108, "cut", "TIME STOP: all sound cut"), (224, "hardwood", "hyoshigi 1"), (228, "hardwood", "hyoshigi 2 = halo stops"),
    (240, "sharp", "tak (thumb on tsuba)"), (300, "dull", "hit 1"), (312, "dull", "hit 2"), (324, "dull", "hit 3"),
    (336, "dull", "hit 4"), (420, "dull", "cut"), (588, "sharp", "kachin (tsuba/koiguchi) = time resumes"),
    (590, "burst", "all delayed strikes + low boom"), (630, "env", "enemy body hits ground"), (696, "soft", "mote vanishes"),
]
CONTACTS = {30: "axe lands", 84: "mote lands", 442: "hero lands", 588: "tsuba hits koiguchi (click) = time resumes",
            630: "enemy body hits ground"}
EXTRA_EVENTS = {75: "mote drips from blade tip", 96: "first circle stroke closed", 108: "TIME STOP", 224: "hyoshigi 1",
                228: "halo rotation stops; mirror freezes", 240: "tak (thumb)", 264: "anticipation",
                266: "traverse (dust parts)", 272: "whip pan", 348: "dimension collapse start", 384: "collapse end (5%)",
                408: "apex hold (0.01x)", 588: "TIME RESUMES; right halo shatters; plaza returns 588-599",
                590: "all slashes land, armor splits; shake starts", 592: "left halo shatters",
                480: "tome-e hold", 600: "enemy loses support", 630: "enemy hits ground",
                672: "dust settled; last light point shrinks", 696: "light gone (0D); final hold"}


def cut_of(f):
    for c in CUTS:
        if c[1] <= f < c[2]:
            return c
    raise ValueError(f)


def beat_range(f):
    for a, b, bt in BEATS:
        if a <= f < b:
            return a, b, bt
    raise ValueError(f)


def beat_of(f):
    return beat_range(f)[2]


def sample_frame(f):
    """(Possibly fractional) time whose continuous character pose is shown at frame f (stepped/held/slowed)."""
    a, b, bt = beat_range(f)
    if bt == "keys":                                # v6 C09: the latest hand-placed drawing
        return max(d for d in C09_DRAWINGS if d <= f)
    if bt == "hold":
        return a
    if bt == "card":
        return f
    if bt == "slow":
        anc = SLOW_ANCHOR[a]
        return anc + 0.01 * (f - anc)
    return a + ((f - a) // bt) * bt


def time_running(f):
    return not (TIME_STOP[0] <= f < TIME_STOP[1])


def world_time(f):
    """'World clock' frame: frozen at 108 during the stop, continues after 588."""
    if f < TIME_STOP[0]:
        return f
    if f < TIME_STOP[1]:
        return float(TIME_STOP[0])
    return TIME_STOP[0] + (f - TIME_STOP[1])


def events_of(f):
    ev = []
    if f in HITS:
        ev.append("hit")
    if f in IMPACT:
        ev.append("impact")
    if f in HOLDS:
        ev.append("hold")
    if beat_of(f) == "slow":
        ev.append("hitstop(0.01x)" if f > 409 or f < 408 else "apex hold(0.01x)")
    for sf_, kind, txt in SOUNDS:
        if sf_ == f:
            ev.append(f"sound[{kind}]:{txt}")
    if f in CONTACTS:
        ev.append("contact:" + CONTACTS[f])
    if f in CARDS:
        ev.append("card")
    if f in EXTRA_EVENTS:
        ev.append(EXTRA_EVENTS[f])
    return ev
