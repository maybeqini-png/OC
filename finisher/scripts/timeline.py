"""v4 global timeline: 75 s = 1800 frames @24 fps.

序 (act 1) 0-360, 破 (act 2) 360-1080: new (design doc combat_scene_v1.md section 5).
急 (act 3) 1080-1800: the existing 30 s finisher, every frame number shifted by OFF = 1080 (common.py stays in local time).
"""
import common as C

FPS = 24
OFF = 1080
NFRAMES = 1800

ACTS = {1: ("序 Jo: prologue", 0, 360), 2: ("破 Ha: the fight", 360, 1080), 3: ("急 Kyu: the finisher", 1080, 1800)}

# id, start, end, act, shot, lens (None = card)
ACT12_CUTS = [
    ("A01", 0, 72, 1, "extreme wide, low 24mm, locked: empty sando, MUTE seated on the haiden steps like a statue, leaves, birds", 24),
    ("A02", 72, 108, 1, "boots close-up, low: her boot lands on the last stone step and stops", 50),
    ("A03", 108, 168, 1, "medium, tracking from behind: hands in the sleeves, walking up the sando; beads swing, tail sways", 35),
    ("A04", 168, 204, 1, "close-up front 85mm: half-closed eyes, one-sided smile, one ear turns forward", 85),
    ("A05", 204, 228, 1, "title card 1: 'Oumagatoki' (higurashi cut off)", None),
    ("A06", 228, 300, 1, "low angle 24mm, slow tilt up: sound drains, magenta in the armour gaps, MUTE stands up; she reaches its waist", 24),
    ("A07", 300, 360, 1, "two-shot side, locked: standoff, she tilts her head, ears up - hears nothing; tail stops", 40),
    ("B01", 360, 396, 2, "extreme wide: first horizontal sweep, she leans back half a step (edge 5-15 cm from her nose), lantern behind her split", 24),
    ("B02", 396, 444, 2, "close-up: glance at the broken lantern, back, smile widens", 60),
    ("B03", 444, 492, 2, "medium tracking: sheathed sword taps MUTE's wrist and knee (two wooden 'ka')", 32),
    ("B04", 492, 540, 2, "low angle half-orbit: runs up the axe haft, kojiri taps the helmet ('ka' 3), flips over behind it", 24),
    ("B05", 540, 576, 2, "medium: lands with her back to it, looks back, tail flick", 40),
    ("B06", 576, 600, 2, "helmet close-up: the helmet turns slowly - no face under it", 85),
    ("B07", 600, 624, 2, "medium: the backhand - 6 frames on 1s, hits her; 2 magenta-negative impact frames (review only)", 35),
    ("B08", 624, 672, 2, "extreme wide: she flies into the haiden pillar and slides down", 24),
    ("B09", 672, 720, 2, "insert close-up: a coral bead breaks, fragments bounce twice on the slab", 100),
    ("B10", 720, 792, 2, "her POV, low angle, slow push: lowest point, ears flat; MUTE walks in against the sunset, raises the axe", 28),
    ("B11", 792, 816, 2, "extreme close-up: one ear twitches", 135),
    ("B12", 816, 852, 2, "extreme wide top-down: axe buried in the slab, cracks radiate; she is half-kneeling at the frame edge", 24),
    ("B13", 852, 948, 2, "medium close, full backlight: unties the cord, holds one end in her teeth, ties the tasuki, sleeves up", 50),
    ("B14", 948, 984, 2, "eye extreme close-up: the half-closed eyes open fully for the first time", 135),
    ("B15", 984, 1008, 2, "title card 2: '-- yoyuu, damon.'", None),
    ("B16", 1008, 1056, 2, "medium side: MUTE's full swing; she steps in, kojiri on the thinnest point of the haft, the axe flies off", 35),
    ("B17", 1056, 1080, 2, "extreme wide worm's-eye 18mm: the axe spins up into the sky, MUTE loses its balance", 18),
]
CUTS = ACT12_CUTS + [(c[0], c[1] + OFF, c[2] + OFF, 3, c[4], c[5]) for c in C.CUTS]

# hero beats in acts 1-2 (start, end, beat); act 3 = common.BEATS shifted
ACT12_BEATS = [
    (0, 72, 3), (72, 108, 2), (108, 168, 2), (168, 204, 3), (204, 228, "card"), (228, 300, 3),
    (300, 348, 3), (348, 360, "hold"),
    (360, 396, 1), (396, 444, 3), (444, 501, "keys"), (501, 510, 1), (510, 514, "hold"), (514, 535, 1),
    (535, 576, "keys"), (576, 600, 3),
    (600, 624, 1), (624, 632, 1), (632, 635, "hold"), (635, 648, 1), (648, 672, 3), (672, 720, 2), (720, 792, "hold"), (792, 816, 3),
    (816, 834, 1), (834, 852, "hold"), (852, 900, 3), (900, 912, "hold"), (912, 948, 3), (948, 984, 3), (984, 1008, "card"),
    (1008, 1030, 2), (1030, 1039, "keys"), (1039, 1042, "slow"), (1042, 1056, 1), (1056, 1080, 1),
]
BEATS = ACT12_BEATS + [(a + OFF, b + OFF, bt) for a, b, bt in C.BEATS]
# MUTE is slow and heavy: on 3s everywhere in acts 1-2 except its one fast move (B07) and the final swing (B16-B17)
# B07: six frames on 1s (600-606, the hit lands on 606), then it holds its follow-through; B16: hit-stop 1039-1041
ENEMY_BEATS = [(0, 204, 3), (204, 228, "card"), (228, 600, 3), (600, 607, 1), (607, 624, "hold"), (624, 984, 3),
               (984, 1008, "card"), (1008, 1032, 2), (1032, 1039, 1), (1039, 1042, "slow"), (1042, 1080, 1)]
# B16 (design table): impact frame on the contact (1038) + 3-frame hit-stop 1039-1041 in which attacker, defender and
# camera stop (0.01x, not dead frames); the action time catches up by the end of B16 (1056) so B17 is unchanged
B16_HIT = 1038
B16_STOP = (1039, 1042)
B16_CATCH = 1056
SLOW_RATE = 0.01


def hitstop_time(g):
    """Action time shown at global frame g (acts 1-2): identity except around the B16 hit-stop."""
    a, b = B16_STOP
    if g < a or g >= B16_CATCH:
        return g
    if g < b:
        return B16_HIT + SLOW_RATE * (g - B16_HIT)
    t0 = B16_HIT + SLOW_RATE * (b - 1 - B16_HIT)                 # action time on the last hit-stop frame
    return t0 + (g - (b - 1)) * (B16_CATCH - t0) / float(B16_CATCH - (b - 1))


CARDS = list(range(204, 228)) + list(range(984, 1008)) + [f + OFF for f in C.CARDS]
CARD_TEXT = {"A05": "逢魔が時", "B15": "——余裕、だもん。", "C03": "止", "C13": "刻止メ　内陣"}
CARD_PROVISIONAL = {}          # v4.2: C13 settled as 刻止メ　内陣 (the director left the name to us)
B07_HIT = 606
IMPACT = [606, 607, 1038] + [f + OFF for f in C.IMPACT]      # review-only impact markers (B07 2f, B16 1f, C11 4f)
IMPACT_KIND = {606: "magenta_neg", 607: "magenta_neg", 1038: "magenta_neg"}
IMPACT_KIND.update({f + OFF: k for f, k in C.IMPACT_KIND.items()})
TIME_STOP = (C.TIME_STOP[0] + OFF, C.TIME_STOP[1] + OFF)      # 1188 .. 1668
BEAD_BREAK = 672
AXE_KNOCK = 1038
AXE_LAND = 30 + OFF                                           # 1110 = C01 frame 30
FIRST_DRAW = 240 + OFF                                        # 1320: the blade leaves the scabbard for the first time

# key frames of the new contacts (act 1-2)
EV = {
    "boot_land": 84, "steps": [112, 124, 136, 148, 160], "ear_turn": 186, "higurashi_stop": 205, "mute_on": 228, "magenta_on": 240,
    "mute_standing": 288, "ears_up": 318, "tail_stop": 336,
    "b01_closest": 378, "lantern_split": 381, "lantern_land": 391, "debris": 400,
    "b03_wrist": 456, "b03_knee": 470, "b04_foot_on": 501, "b04_foot_off": 509, "b04_helmet": 510, "b04_land": 534,
    "b05_tail": 564, "b07_hit": B07_HIT, "b08_pillar": 632, "bead_break": BEAD_BREAK, "frag_bounce": [681, 691],
    "b11_twitch": 801, "b12_embed": 822, "b13_bite": 870, "b13_tied": 936, "b14_open": 963, "heartbeat": 960,
    "b16_contact": AXE_KNOCK, "axe_land": AXE_LAND,
}

# sound cues: (frame, class, text). Classes: env, step, soft, sharp, hardwood, dull, burst, cut, metal, glass, crack, rope, heart
ACT12_SOUNDS = [
    (0, "amb", "higurashi + wind (0-204)"), (84, "step", "boot on the last stone step"),
    (112, "step", "footstep"), (124, "step", "footstep"), (136, "step", "footstep"), (148, "step", "footstep"), (160, "step", "footstep"),
    (205, "cut", "higurashi cut off (card 1)"), (228, "amb", "MUTE eats the sound: ambience drains, low pressure + tinnitus"),
    (391, "env", "lantern top lands (outside MUTE's reach - audible)"), (400, "env", "stone debris"),
    (456, "sharp", "wooden 'ka' 1 (wrist)"), (470, "sharp", "wooden 'ka' 2 (knee)"), (510, "sharp", "wooden 'ka' 3 (helmet)"),
    (600, "cut", "total silence (B07)"), (632, "env", "only the dust (impact swallowed)"),
    (672, "glass", "bead breaks"), (681, "glass", "fragment bounce 1"), (691, "glass", "fragment bounce 2"),
    (720, "amb", "low pressure"), (822, "crack", "slab cracks"), (852, "rope", "cord friction + breathing (B13)"),
    (870, "rope", "bites the cord"), (936, "rope", "tasuki pulled tight"), (960, "heart", "one low heartbeat"),
    (AXE_KNOCK, "metal", "huge metal clang - first loud sound of the film"), (1056, "env", "wind"),
]
SOUNDS = ACT12_SOUNDS + [(f + OFF, k, t) for f, k, t in C.SOUNDS] + [(600 + OFF, "amb", "higurashi returns (MUTE is dead)")]


# v4.2 (main window, option D): her body holds while the run is on 1s and the tail keeps moving (>= 1 mm / frame at the
# tip, measured in checks.json beats.holds_in_1s). The sheet marks these frames "1h" with the reason; sampling and the
# animation stay on 1s. Holds where the tail had stopped too got a moving hold instead (act12.MOVING_HOLD).
HOLDS_IN_1S = [
    (535, 538, "B04 翻越后落地定住"),
    (601, 603, "B07 反手打中后的冲击停顿"),
    (607, 607, "B07 第二个冲击帧，和 606 同一个姿势（两个冲击帧连着停）"),
    (829, 833, "B12 斧子砍进石板后，她半跪在画面边上不动"),
]


def hold_in_1s(g):
    """-> the reason (str) if global frame g is a hold inside a 1s run, else None."""
    for a, b, why in HOLDS_IN_1S:
        if a <= g <= b:
            return why
    return None


def cut_of(g):
    for c in CUTS:
        if c[1] <= g < c[2]:
            return c
    raise ValueError(g)


def _run(table, g):
    for s0, s1, bt in table:
        if s0 <= g < s1:
            return s0, s1, bt
    raise ValueError(g)


def beat_of(g):
    return _run(BEATS, g)[2]


# v5 (brief v5, R5): B03-B05 drawn as explicit drawings (keys + hand-spaced breakdowns), each held until the next one
V5 = __import__("os").environ.get("V5", "1") == "1"
STEP_HERO = [(444, 501, [444, 448, 450, 453, 455, 456, 459, 462, 464, 466, 468, 470, 473, 476, 478, 480, 483, 486, 488, 490,
                         492, 494, 496, 498, 499, 500]),
             (535, 576, [535, 536, 537, 538, 539, 540, 541, 542, 544, 547, 548, 549, 551, 552, 555, 558] + list(range(561, 571)) + [573]),
             (632, 635, [632]),                                   # B08: hit-stop on the pillar
             (1030, 1039, [1030, 1032, 1036, 1038])] if V5 else []   # B16: coil (held) -> breakdown -> contact
STEP_ENEMY = [(444, 499, [444, 447, 450, 453, 456, 459, 462, 465, 473, 476, 479, 482, 485, 486, 491, 493, 495, 496, 497, 498])] if V5 else []


def next_drawing(g):
    """v5: the first hero drawing after g inside a stepped range (else g + 1)."""
    for a, b, fr in STEP_HERO:
        if a <= g < b:
            later = [f for f in fr if f > g]
            return later[0] if later else None
    return None


def _step(table, g):
    for a, b, fr in table:
        if a <= g < b:
            return max(f for f in fr if f <= g)
    return None


def sample_frame(g):
    """Hero drawing frame (on the beat grid)."""
    if g >= OFF:
        return OFF + C.sample_frame(g - OFF)
    if B16_STOP[0] <= g < B16_CATCH:
        return hitstop_time(g)
    st = _step(STEP_HERO, g)
    if st is not None:
        return st
    s0, s1, bt = _run(ACT12_BEATS, g)
    if bt in ("hold",):
        return s0
    if bt == "card":
        return g
    return s0 + ((g - s0) // bt) * bt


def enemy_sample_frame(g):
    if g >= OFF:
        return OFF + C.sample_frame(g - OFF)
    if B16_STOP[0] <= g < B16_CATCH:
        return hitstop_time(g)
    st = _step(STEP_ENEMY, g)
    if st is not None:
        return st
    s0, s1, bt = _run(ENEMY_BEATS, g)
    if bt == "card":
        return g
    if bt == "hold":
        return s0
    return s0 + ((g - s0) // bt) * bt


def time_running(g):
    return True if g < OFF else C.time_running(g - OFF)


def world_time(g):
    """World clock (continuous with the finisher's local clock: negative in acts 1-2)."""
    return (g - OFF) if g < OFF else C.world_time(g - OFF)


def local(g):
    """Finisher local frame (negative in acts 1-2)."""
    return g - OFF


def act_of(g):
    for k, (_, a, b) in ACTS.items():
        if a <= g < b:
            return k
    raise ValueError(g)


def events_of(g):
    """Animation events only (v4.1: the sound plan is the real-recording cue sheet, see sound_cues())."""
    if g >= OFF:
        return [e for e in C.events_of(g - OFF) if not e.startswith("sound[")]
    out = []
    for k, v in EV.items():
        if (isinstance(v, list) and g in v) or v == g:
            out.append(k)
    if g in IMPACT:
        out.append("IMPACT frame (review only)")
    return out


_CUES = None


def sound_cues(g):
    """v4.1 sound cues at global frame g: cue ids from finisher/audio/sfx_cues.csv, anchored frames from
    ../audio_anchors.json when it exists (measured from the animation), else the nominal frame_in."""
    global _CUES
    if _CUES is None:
        import csv
        import json
        import os
        here = os.path.dirname(os.path.abspath(__file__))
        root = os.path.abspath(os.path.join(here, ".."))
        cue_dir = next((d for d in (os.path.join(root, "audio"), "/home/user/oc/finisher/audio") if os.path.exists(os.path.join(d, "sfx_cues.csv"))), None)
        anchors = {}
        ap = os.path.join(root, "audio_anchors.json")
        if os.path.exists(ap):
            anchors = json.load(open(ap))
        _CUES = {}
        if cue_dir:
            for r in csv.DictReader(open(os.path.join(cue_dir, "sfx_cues.csv"), encoding="utf-8")):
                frames = []
                if r["anchor"]:
                    name, _, off = r["anchor"].partition("+")
                    frames = [f + (int(off) if off else 0) for f in anchors.get(name, [])]
                if not frames and r["frame_in"]:
                    frames = [int(r["frame_in"])]
                for f in frames:
                    _CUES.setdefault(f, []).append(r["cue_id"])
    return _CUES.get(g, [])
