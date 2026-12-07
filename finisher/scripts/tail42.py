"""v4.2 tail (brief v4.2): a J-shaped cat tail that leaves the sacrum backwards.

The v4 tail() rotated its root by pi/2 + 0.35 about X, so the chain ran forwards through the pelvis and stuck out in
front of her. Here every joint is placed explicitly in pelvis-local space (+X her right, +Y forward, +Z up):

  joint 0 sits 0.022 m behind the rearmost point of the pelvis mesh (the sweater hem), just below the hem; a short root
  stub (hero_tail_root) reaches forward to 4 mm off the shorts, so the tail is attached without entering the body.
  Relaxed (E0-E2): the first 2/3 hang back-down ~27 deg from vertical, the last third curls back and up (J);
  the tip sits between knee and mid-thigh height, ~0.34 m behind the pelvis. Raised (running / flipping): near horizontal.

Per frame (global g) the shape comes from
  1. the authored performance (perf(g)): lift towards the raised profile, idle sway on 2s, side bias, B05 flick,
     C15 tip curl, E4 puff (radius x1.5 on the ika-mimi curve);
  2. follow-through: segment i is driven by the body's state LAG[i] frames ago (0 at the root .. 4 at the tip): the
     pelvis rotation, a counterbalance signal (the body's centre of mass in pelvis space) and a drag along the pelvis'
     travel over those LAG[i] frames;
     so when the body stops, the tail stops 4 frames later (design doc v2 5, rule 7: 2-4 frames);
  3. freezes: TAIL_FREEZE windows and E3 (603-606) hold the pelvis-local shape (tip still), released over 3 frames;
  4. clearance: per frame the smallest extra lift (then a side wrap to her right, away from the scabbard) that keeps
     every tail segment off her body, the sword / scabbard / cord / beads and the ground / plaza geometry; the extra is
     smoothed in time with a max filter and a box average (never below what a frame needs), held constant inside freezes.
solve(...) returns {g: {object name: world Matrix}} for hero_tail_0..6 and hero_tail_root.
"""
import math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import models
import timeline as T
from rig import HERO

S = HERO.s
N = models.N_TAIL
SEG = models.TAIL_SEG * S                       # 0.0852 m per segment
RAD = [(0.032 - 0.0015 * i) * S for i in range(N)]
BACK_Y = -0.1108                                # rearmost point of the pelvis mesh (sweater hem), pelvis-local
ROOT = Vector((0.0, BACK_Y - 0.022, -0.055))    # joint 0
SHORTS_Y = -0.0808                              # shorts back surface at the root height
STUB = (ROOT.y - (SHORTS_Y - 0.004)) * -1.0     # root stub length (forward from joint 0)
REST = [25.0, 23.0, 22.0, 24.0, 52.0, 112.0, 155.0]       # pitch from straight down, degrees (+ = backwards)
RAISED = [74.0, 80.0, 84.0, 86.0, 88.0, 96.0, 112.0]
FLOOR = [50.0, 70.0, 90.0, 90.0, 90.0, 92.0, 100.0]       # sitting / lying: down to the floor, then along it
HANG = [14.0, 10.0, 10.0, 12.0, 26.0, 70.0, 118.0]        # drooping (lift < 0: leaning back, the counterweight drops)
LAG = [0, 0, 2, 2, 2, 4, 4]                 # even lags keep 2s motion on 2s (A03); tip lags the body by 4 frames
TAIL_FREEZE = [(448, 458), (462, 472), (508, 518), (1029, 1040), (603, 606),    # act12 windows + E3 before the blow
               (336, 361)]                                                      # A07: stays put 336-360 (incl. B01's first frame)
COM_PARTS = ("chest", "head", "l_upperarm", "r_upperarm", "l_forearm", "r_forearm", "l_hand", "r_hand",
             "l_thigh", "r_thigh", "l_shin", "r_shin", "l_foot", "r_foot")
OBSTACLE_PREFIX = ("hero_pelvis", "hero_chest", "hero_head", "hero_l_", "hero_r_", "hero_hair", "hero_scabbard", "hero_cord",
                   "hero_bead", "hero_kojiri", "sword_")
OBSTACLE_SKIP = ("hero_kojiri_dust",)
# scene objects she touches somewhere in the film (main window, after the first v4.2 report): MUTE's body and armour, the
# axe (B04 haft, B07, B16), the stone lantern / bell / ema of the plaza, the bead fragments (B09), the inner sanctuary
# (floor boards, pillars, walls, ema, stand ...). The plaza ground, steps and haiden pillars are env_bvh; the naijin
# mirror floor is the floor plane (its frozen wave crest).
SCENE_PREFIX = ("enemy_", "prop_", "fx_frag", "nj_")
MARGIN = 0.010
# B08-B09 (main window, after the first v4.2 report): she hits the haiden pillar (632), slides down it (632-647) and slumps
# against it until the B10 cut (720). Behind her the tail went into the pillar (641-719), so here it comes round her
# right side while she slides (it is already wrapped to her right in flight) and lies flat on the floor along her right
# thigh, curving forward under the knee; the tip lands on the floor in front of her, beside the spot where the bead
# breaks (seen in the B08 wide and in the B09 insert). Body still from 647; the tail tip lands 4 frames later (651),
# then everything holds. Those frames are exempt from the "every joint behind the pelvis" rule (item 1) by that instruction.
SLUMP = (632, 720)
SLUMP_SWING = 9                                  # frames for a segment to turn from the solved shape to the floor shape
SLUMP_REST = 647                                 # body still from here (slump_pose(1.0))
SLUMP_SETTLE = 12.0                              # deg: the last two segments land curled a little further in and
                                                 # settle into place over 4 frames (follow-through: tip stops at 651)
SLUMP_CLEAR = 0.003                              # m: minimum gap to her body / props kept by the per-frame turn
# pelvis-local joints 0..7 at the slump rest pose (pelvis at 0.187 m): found by a search against the real meshes of the
# rest frames (her body, hair, sleeves, cord, beads, club; the pillar; the bead fragments 672-719) with the E4 puff
# (radius x1.5): every segment >= 4 mm off them; joints 3..7 on the floor (lowest mesh points 1-3.5 mm above the ground).
SLUMP_REST_LOCAL = [(0.0, -0.1328, -0.055), (0.0706, -0.1395, -0.1022), (0.1536, -0.1480, -0.1194),
                    (0.2119, -0.0928, -0.1504), (0.2422, -0.0132, -0.1523), (0.2107, 0.0660, -0.1542),
                    (0.1536, 0.1292, -0.1561), (0.0813, 0.1742, -0.1570)]


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------------------------- performance
def perf(g):
    """Authored tail acting at global frame g (design doc v2 3 / 3.2, brief v4.2 2.2)."""
    sg = T.sample_frame(g)
    cut = T.cut_of(g)[0]
    bt = T.beat_of(g)
    running = T.time_running(g) and bt not in ("hold", "slow", "card")
    p = dict(lift=0.0, amp=0.0, period=72.0, bias=0.0, curl=0.0, puff=1.0, gain=1.0)
    if g < 108:                                     # A01-A02: arriving
        p.update(amp=8.0, period=60.0)
    elif g < 168:                                   # A03: low and slow, one sway >= 2 s, on 2s
        p.update(amp=11.0, period=56.0)
    elif g < 228:                                   # A04: tip curled round to her right (seen past the hip)
        p.update(amp=4.0, period=72.0, bias=24.0, curl=10.0)
    elif g < 300:                                   # A06: still in front of MUTE, very slow
        p.update(amp=5.0, period=84.0, bias=10.0)
    elif g < 360:                                   # A07: the sway dies out by 336 and the tail stays put
        k = 1.0 - ease((g - 328) / 6.0)           # root still from 334, tip (4 frames behind) from 338
        p.update(amp=5.0 * k, period=84.0, bias=10.0)
    elif g < 444:                                   # B01-B02: no idle sway; only follow-through
        p.update(bias=6.0)
    elif g < 492:                                   # B03: strikes with the sheathed sword
        p.update(lift=0.55)
    elif g < 540:                                   # B04: runs up the haft and flips over: tail out behind, balancing
        p.update(lift=0.9)
    elif g < 576:                                   # B05: lands, looks back; 564 the tip snaps = her answer
        p.update(lift=0.25)
        flick = {564: 50.0, 565: 50.0, 566: -38.0, 567: -38.0, 568: 10.0, 569: 10.0}
        if g in flick:
            p["bias"] = flick[g]
    elif g < 600:                                   # B06
        p.update(amp=4.0, period=72.0, lift=0.1)
    elif g < 624:                                   # B07: stiff (E3), then the blow
        p.update(lift=0.2)
    elif g < 852:                                   # B08-B12: knocked down, slumped, prone (E4, no idle sway)
        p.update(bias=20.0)
    elif g < 948:                                   # B13: rises again with the ears (E5)
        p.update(amp=3.0, period=96.0, bias=8.0)
    elif g < 1008:                                  # B14-B15: E6, still
        p.update(bias=4.0)
    elif g < 1056:                                  # B16: steps in, deflects the axe
        p.update(lift=0.45)
    elif g < 1080:                                  # B17: dashes back
        p.update(lift=0.8)
    elif 1680 <= g < 1752:                          # C15 zanshin: rigid, one small tip curl
        p.update(gain=0.0, curl=12.0 * ease((g - 1712) / 6.0))      # one small curl of the tip, then still
    else:                                           # the finisher: low and slow
        p.update(amp=4.0 if running else 0.0, period=96.0, lift=0.1)
    p["phase"] = 2 * math.pi * (g - g % 2) / p["period"]     # idle sway on 2s
    # E4 puff: radius x1.5 from the frame after the blow (606) until 852, then back on the ika-mimi curve (852-912,
    # same sample frames as act12.form's ear_ika)
    if g >= 607 and sg < 852:
        p["puff"] = 1.5
    elif 852 <= sg < 912:
        p["puff"] = 1.0 + 0.5 * (1.0 - ease((sg - 852) / 60.0))
    return p


# ----------------------------------------------------------------------------------------------- shape
def local_dirs(p, drv):
    """Seven unit segment directions in pelvis space for performance p and drive drv (dict side, lift)."""
    lift = min(max(p["lift"] + drv.get("lift", 0.0), -0.6), 1.0)
    side = p["bias"] + drv.get("side", 0.0)
    out = []
    for i in range(N):
        if lift >= 0:
            phi = (1 - lift) * REST[i] + lift * RAISED[i]
        else:
            phi = (1 + lift) * REST[i] - lift * HANG[i]
        if i >= 5:
            phi += p["curl"]
        a = math.radians(side * (i + 1) / N + p["amp"] * (i + 1) / N * math.sin(p["phase"] - 0.45 * i))
        a = max(-1.05, min(1.05, a))
        ph = math.radians(phi)
        d = Vector((0.0, -math.sin(ph), -math.cos(ph))) * math.cos(a) + Vector((1.0, 0.0, 0.0)) * math.sin(a)
        out.append(d.normalized())
    return out


def apply_clearance(dl, lift_x, wrap):
    """Extra lift and a side wrap to her right, applied to pelvis-local directions. lift_x 0..1 blends towards the raised
    profile, 1..2 from raised on to the floor profile (sitting / lying)."""
    out = []
    for i, d in enumerate(dl):
        phr = math.radians(RAISED[i])
        r = Vector((0.0, -math.sin(phr), -math.cos(phr)))
        if lift_x <= 1.0:
            v = d.lerp(r, lift_x) if lift_x > 0 else d.copy()
        else:
            phf = math.radians(FLOOR[i])
            fl = Vector((0.0, -math.sin(phf), -math.cos(phf)))
            v = r.lerp(fl, lift_x - 1.0)
        if wrap > 0:
            v = v + Vector((wrap * (0.4 + 0.6 * i / (N - 1)), 0.0, 0.0))
        out.append(v.normalized())
    return out


def frame_for(d):
    z = -d
    x = Vector((1.0, 0.0, 0.0))
    x = (x - z * x.dot(z))
    if x.length < 1e-6:
        x = Vector((0.0, 1.0, 0.0)) - z * z.y
    x.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()


def chain(P, dl, puff):
    """World matrices for pelvis world matrix P, pelvis-local directions dl and radius scale puff."""
    out = {}
    pos = ROOT.copy()
    pz = Matrix.Diagonal((puff, puff, 1.0, 1.0))
    joints = []
    for i, d in enumerate(dl):
        out[f"hero_tail_{i}"] = P @ Matrix.Translation(pos) @ frame_for(d).to_4x4() @ pz
        joints.append(pos.copy())
        pos = pos + d * SEG
    joints.append(pos.copy())
    # root stub: local -Z points forward (+Y) into the pelvis gap; it does not scale with the puff
    out["hero_tail_root"] = P @ Matrix.Translation(ROOT) @ Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()
    return out, joints


def sample_points(dl, puff):
    """Pelvis-local sample points along the tail axis with their radius (for the clearance test)."""
    pts = []
    pos = ROOT.copy()
    for i, d in enumerate(dl):
        r = RAD[i] * puff
        for t in (0.1, 0.3, 0.5, 0.7, 0.9):
            pts.append((pos + d * (SEG * t), r))
        pos = pos + d * SEG
    pts.append((pos, RAD[-1] * puff * 0.9))
    return pts


# ----------------------------------------------------------------------------------------------- B08-B09 slump
def _slerp(a, b, t):
    if t <= 0:
        return a.copy()
    if t >= 1:
        return b.copy()
    om = a.angle(b, 0.0)
    if om < 1e-6:
        return b.copy()
    so = math.sin(om)
    return (a * (math.sin((1 - t) * om) / so) + b * (math.sin(t * om) / so)).normalized()


def slump_dirs():
    J = [Vector(j) for j in SLUMP_REST_LOCAL]
    return [(J[i + 1] - J[i]).normalized() for i in range(N)]


def _turn(dirs, start, deg):
    """Turn segments start.. about the pelvis' up axis (+ = towards her left, i.e. further round in front of her)."""
    if abs(deg) < 1e-9:
        return [d.copy() for d in dirs]
    R = Matrix.Rotation(math.radians(deg), 3, "Z")
    return [d.copy() if k < start else (R @ d).normalized() for k, d in enumerate(dirs)]


def slump_override(P, dl, clear_fn):
    """P: {g: pelvis world matrix}; dl: {g: solved pelvis-local directions}; clear_fn(g, dirs) -> smallest gap (m) to her
    body / props / the pillar / the floor. -> ({g: directions}, {g: extra turn deg}) for the SLUMP frames.
    1. segment k turns from the solved direction to the floor-shape direction over SLUMP_SWING frames, LAG[k] frames late
       (slerp, eased): the tail comes round her right side while she slides down the pillar, and lands with her (647);
    2. follow-through: the last two segments land SLUMP_SETTLE deg further round and settle by 651 (rule 7: 4 frames);
    3. while she slides her legs are still unfolding: where the shape would touch her, the segments from 4 on are turned
       (smallest angle that keeps SLUMP_CLEAR), the turn smoothed in time (max filter + box, 2 frames) and re-tested."""
    a, b = SLUMP
    ds = slump_dirs()
    base = {}
    for g in range(a, b):
        dirs = [_slerp(dl[g][k], ds[k], ease((g - a - LAG[k]) / SLUMP_SWING)) for k in range(N)]
        if SLUMP_REST <= g < SLUMP_REST + 4:
            dirs = _turn(dirs, 5, SLUMP_SETTLE * (1.0 - ease((g - SLUMP_REST) / 4.0)))
        base[g] = dirs
    # 3. smallest turn path (dynamic programming over 632..650, turn 0 at both ends, <= 20 deg change per frame) that
    #    keeps SLUMP_CLEAR on every frame; from 651 on the rest shape (turn 0) holds
    ANG = list(range(-60, 61, 3))
    STATES = [(0, 0)] + [(st, t) for st in (1, 2, 3, 4, 5) for t in ANG if t != 0]
    frames = list(range(a, SLUMP_REST + 4))
    clear = {(g, sv): clear_fn(g, _turn(base[g], sv[0], sv[1])) for g in frames for sv in STATES}

    def node(g, sv):
        c = clear[(g, sv)]
        return 0.02 * abs(sv[1]) + (1000.0 + 1000.0 * (SLUMP_CLEAR - c) if c < SLUMP_CLEAR else 0.0)

    def edge(u, v):
        if abs(u[1] - v[1]) > 20:
            return 1e6
        sw = 2.0 if (u[1] != 0 and v[1] != 0 and u[0] != v[0]) else 0.0
        return 0.05 * abs(u[1] - v[1]) + sw
    cost = {sv: (node(frames[0], sv) + edge((0, 0), sv), None) for sv in STATES}
    back = [cost]
    for g in frames[1:]:
        prev = back[-1]
        cur = {}
        for sv in STATES:
            bu, bc = None, 1e18
            for u, (cu, _) in prev.items():
                c = cu + edge(u, sv)
                if c < bc:
                    bc, bu = c, u
            cur[sv] = (bc + node(g, sv), bu)
        back.append(cur)
    last = min(back[-1], key=lambda sv: back[-1][sv][0] + edge(sv, (0, 0)))
    path = [last]
    for k in range(len(frames) - 1, 0, -1):
        path.append(back[k][path[-1]][1])
    path.reverse()
    choice = dict(zip(frames, path))
    res, turn = {}, {}
    for g in range(a, b):
        sv = choice.get(g, (0, 0))
        res[g] = _turn(base[g], sv[0], sv[1])
        turn[g] = (sv[0], sv[1])
    return res, turn


def _clear_slump(pts_world, body, env):
    """Lying on the floor: (min distance to body / props, to scene meshes other than the ground, height above ground)."""
    mb = me = mf = 9.0
    for p, r in pts_world:
        if body is not None:
            loc, _, _, d = body.find_nearest(p, 1.0)
            if loc is not None:
                mb = min(mb, d - r)
        if env is not None:
            loc, _, _, d = env.find_nearest(p, 1.0)
            if loc is not None and loc.z > 0.004:
                me = min(me, d - r)
        mf = min(mf, p.z - r)
    return mb, me, mf


def _free_search(dl0, starts, score, seed, iters=3000, w_dev=0.02):
    """Random local search on the segment directions (rotations of the chain from a random segment on), from each start
    shape; keeps the result close to dl0 (the reference shape): minimise 50 x contact score + w_dev x summed turn from dl0
    (rad). -> (directions, contact score) of the best run (contact first, then the turn)."""
    import random

    def dev(dl):
        return sum(a.angle(b, 0.0) for a, b in zip(dl, dl0))
    results = []
    for si, st in enumerate(starts):
        rng = random.Random(seed * 31 + si)
        best = [d.copy() for d in st]
        bc = score(best)
        bs = 50.0 * bc + w_dev * dev(best)
        step = 0.5
        for it in range(iters):
            k = rng.randrange(N)
            ax = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            R = Matrix.Rotation(rng.gauss(0.0, step), 3, ax)
            cand = [d.copy() if j < k else (R @ d).normalized() for j, d in enumerate(best)]
            c = score(cand)
            s_ = 50.0 * c + w_dev * dev(cand)
            if s_ < bs:
                best, bs, bc = cand, s_, c
            if it % 600 == 599:
                step *= 0.6
        results.append((bc > 0, bc, dev(best), best))
    results.sort(key=lambda r: (r[0], r[1], r[2]))
    return results[0][3], results[0][1]


# ----------------------------------------------------------------------------------------------- solve
def _com(seg_world, P):
    Pi = P.inverted()
    acc = Vector((0.0, 0.0, 0.0))
    n = 0
    for k in COM_PARTS:
        m = seg_world.get("hero_" + k)
        if m is None or abs(m.determinant()) < 1e-12:
            continue
        acc += Pi @ m.translation
        n += 1
    return acc / max(n, 1)


def _bvh_world(names, mats, geo):
    vs, fs = [], []
    for n in names:
        m = mats.get(n)
        if m is None or abs(m.determinant()) < 1e-12 or n not in geo:
            continue
        lv, lf = geo[n]
        M = np.array(m)
        w = (M @ lv.T).T[:, :3]
        off = len(vs)
        vs.extend(map(tuple, w))
        fs.extend(tuple(i + off for i in f) for f in lf)
    return BVHTree.FromPolygons(vs, fs) if fs else None


def _pen(pts_world, b, r_extra=0.0):
    """Penetration score of the sample spheres against one BVH: sum of (radius + margin - distance) over touching
    samples, plus 1 for every axis piece that crosses a surface. The root is always outside, so any penetration either
    touches or crosses. No normal-sign test: the plaza meshes are open and the cord / hair are thin."""
    if b is None:
        return 0.0
    tot = 0.0
    for k, (p, r) in enumerate(pts_world):
        loc, nrm, idx, dist = b.find_nearest(p, r + MARGIN + r_extra)
        if loc is not None:
            tot += r + MARGIN - dist + 1e-4
        if k:
            q = pts_world[k - 1][0]                     # (consecutive samples, also across segments)
            d = p - q
            if d.length > 1e-9 and b.ray_cast(q, d.normalized(), d.length)[0] is not None:
                tot += 1.0
    return tot


def _floor_pen(pts_world, floor_z):
    return sum(max(0.0, floor_z + MARGIN - (p.z - r)) for p, r in pts_world)


def _hits(pts_world, bvhs, floor_z):
    if _floor_pen(pts_world, floor_z) > 0:
        return True
    return any(_pen(pts_world, b) > 0 for b in bvhs)


def floor_height(g):
    return 0.05 if g >= 1188 else 0.0             # naijin: lacquer floor (wave <= +-0.04); plaza ground z = 0


def solve(states, geo, env_bvh, log=print):
    """states: {g: {object name: world Matrix}} (hero body / props at frame g); geo: {name: (local verts (n,4), faces)}.
    -> ({g: {tail object name: Matrix}}, info)"""
    G = sorted(states)
    P = {g: states[g]["hero_pelvis"] for g in G}
    # drive signals: counterbalance from the body's centre of mass (pelvis space) and pelvis velocity
    com = {g: _com(states[g], P[g]) for g in G}
    c0 = com[G[0]]
    drv = {}
    for g in G:                                   # only the body pose: when the body stops, the drive stops
        dc = com[g] - c0
        drv[g] = {"side": max(-25.0, min(25.0, -160.0 * dc.x)),
                  "lift": max(-0.6, min(0.5, 1.6 * dc.y + 0.8 * dc.z))}
    pf = {g: perf(g) for g in G}

    # 1. raw shape with per-segment lag (orientation of the pelvis and drive LAG[i] frames ago), in pelvis space now
    def raw(g):
        R_now_inv = P[g].to_3x3().inverted()
        dl = []
        c0_ = T.cut_of(g)[1]
        for i in range(N):
            h = max(G[0], g - LAG[i])
            if pf[g]["gain"] == 0:                 # C15: rigid and calm, no follow-through carried over from C14
                h = max(h, c0_)
            p_h = pf[h]
            k = p_h["gain"]
            d_h = {"side": k * drv[h]["side"], "lift": k * drv[h]["lift"]}
            di = local_dirs(p_h, d_h)[i]
            if k > 0:
                di = R_now_inv @ (P[h].to_3x3() @ di)
                # drag: the segment trails the pelvis' travel over its own lag (zero LAG[i] frames after the body stops)
                disp = R_now_inv @ (P[g].translation - P[h].translation)
                pull = disp * -0.6
                if pull.length > 0.8:
                    pull = pull * (0.8 / pull.length)
                di = di.normalized() + pull * k
            di = di.normalized()
            if di.y > -0.12:                       # never forwards: every joint stays behind the previous one
                di.y = -0.12
                di = di.normalized()
            dl.append(di)
        return dl
    shape = {g: raw(g) for g in G}
    # 2. freezes: hold the pelvis-local shape from the window's first frame, release over 3 frames
    for w0, w1 in TAIL_FREEZE:
        if w0 not in shape:
            continue
        hold = [d.copy() for d in shape[w0]]
        for g in range(w0, w1):
            shape[g] = [d.copy() for d in hold]
        for k, g in enumerate(range(w1, w1 + 3)):
            if g in shape:
                t = (k + 1) / 4.0
                shape[g] = [a.lerp(b, t).normalized() for a, b in zip(hold, shape[g])]
    # 3. clearance per frame
    obst = sorted(n for n in geo if n.startswith(OBSTACLE_PREFIX + SCENE_PREFIX) and not n.startswith(OBSTACLE_SKIP))
    need_l, need_w = {}, {}
    LIFTS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    WRAPS = [0.0, 0.25, 0.5, 0.75, 1.0, 1.4, 1.8]
    FLOORS = [1.25, 1.5, 1.75, 2.0]
    FWRAPS = [0.5, 1.0, 1.8, 2.6, 3.5]
    info_env = {}
    unresolved = set()
    for g in G:
        body = _bvh_world(obst, states[g], geo)
        env = env_bvh if g < 1188 else None
        fz = floor_height(g)
        puff = pf[g]["puff"]

        def score(lx, w):
            dl = apply_clearance(shape[g], lx, w)
            pts = [(P[g] @ p, r) for p, r in sample_points(dl, puff)]
            return _pen(pts, body) + _floor_pen(pts, fz), _pen(pts, env)
        best = None
        for w in WRAPS:
            for lx in LIFTS:
                f_, e_ = score(lx, w)
                if f_ == 0 and e_ == 0:
                    best = (lx, w)
                    break
            if best:
                break
        if best is None:                                # sitting / lying: try the floor profile too, then accept the
            cands = [(lx, w) for w in WRAPS for lx in LIFTS] + [(fl, w) for w in FWRAPS for fl in FLOORS]
            scored = sorted(((score(lx, w), lx, w) for lx, w in cands), key=lambda t: (t[0][0] > 0, t[0][0], t[0][1]))
            (f_, e_), lx, w = scored[0]
            best = (lx, w)
            if f_ > 0:
                log(f"[tail] frame {g}: body / prop / floor contact left (score {f_:.3f}), free search follows")
                unresolved.add(g)
                best = (0.0, 0.0)                       # nothing to spread to the neighbours: 5b fixes this frame alone
            if e_ > 0:
                info_env[g] = round(e_, 4)
        need_l[g], need_w[g] = best
    # 4. smooth: max filter then box average (>= need everywhere), constant inside freezes / A07 hold
    def smooth(need, w=5):
        mx = {g: max(need[h] for h in range(g - w, g + w + 1) if h in need) for g in G}
        return {g: sum(mx[h] for h in range(g - w, g + w + 1) if h in mx) / len([h for h in range(g - w, g + w + 1) if h in mx]) for g in G}
    sl, sw = smooth(need_l), smooth(need_w)
    cand_all = [(lx, w) for w in WRAPS for lx in LIFTS] + [(fl, w) for w in FWRAPS for fl in FLOORS]
    for w0, w1 in TAIL_FREEZE + [(336, 361)]:
        win = [g for g in range(w0, w1) if g in sl]
        if not win:
            continue
        a, b = max(sl[g] for g in win), max(sw[g] for g in win)
        for lx, w in [(a, b)] + sorted(cand_all, key=lambda c: (c[1], c[0])):
            if lx < a - 1e-9 and w <= b:
                continue
            okw = True
            for g in win:
                bd = _bvh_world(obst, states[g], geo)
                dl = apply_clearance(shape[g], lx, w)
                pts = [(P[g] @ p, r) for p, r in sample_points(dl, pf[g]["puff"])]
                if _pen(pts, bd) + _floor_pen(pts, floor_height(g)) > 0:
                    okw = False
                    break
            if okw:
                a, b = lx, w
                break
        for g in win:
            sl[g], sw[g] = a, b
    # cuts are separate shots: no smoothing across a cut boundary is needed for continuity, but the max filter keeps safety
    # 5. smoothing can land between tested candidates: re-test, fall back to the frame's own need where it fails
    for g in G:
        body = _bvh_world(obst, states[g], geo)
        dl = apply_clearance(shape[g], sl[g], sw[g])
        pts = [(P[g] @ p, r) for p, r in sample_points(dl, pf[g]["puff"])]
        f_ = _pen(pts, body) + _floor_pen(pts, floor_height(g))
        e_ = _pen(pts, env_bvh if g < 1188 else None)
        frozen = any(w0 <= g < w1 for w0, w1 in TAIL_FREEZE + [(336, 361)])
        if (f_ > 0 or (e_ > 0 and g not in info_env)) and not frozen:
            sl[g], sw[g] = need_l[g], need_w[g]
    DL = {g: apply_clearance(shape[g], sl[g], sw[g]) for g in G}
    # 5b. frames no lift / wrap clears (B04 527: her back is against MUTE's breastplate in the vault): free search
    free = {}

    def make_sc(g):
        body = _bvh_world(obst, states[g], geo)
        env = env_bvh if g < 1188 else None

        def sc(dl):
            pts = [(P[g] @ p, r) for p, r in sample_points(dl, pf[g]["puff"])]
            back = 0.0
            pos = ROOT.copy()
            for d in dl:
                pos = pos + d * SEG
                back += max(0.0, pos.y - (BACK_Y - 0.02))
            return _pen(pts, body) + _floor_pen(pts, floor_height(g)) + _pen(pts, env) + 10.0 * back
        return sc
    for g in sorted(unresolved):
        sc = make_sc(g)
        # reference = the neighbours' mean shape; starts: that, the frame's own and turned variants, the best grid shapes
        ref = [((DL[g - 1][i] if g - 1 in DL else DL[g][i]) + (DL[g + 1][i] if g + 1 in DL else DL[g][i])).normalized()
               for i in range(N)]
        grid = sorted(((sc(apply_clearance(shape[g], lx, w)), lx, w) for lx, w in cand_all), key=lambda t: t[0])[:3]
        starts = [ref, DL[g]] + [_turn(ref, k0, t) for k0 in (2, 4) for t in (-30, -60, 30, 60)]
        starts += [apply_clearance(shape[g], lx, w) for _, lx, w in grid]
        DL[g], f_ = _free_search(ref, starts, sc, g, w_dev=0.1)
        free[g] = {"contact": round(f_, 4), "ramp": {}}
        log(f"[tail] frame {g}: free search -> contact score {f_:.4f}")
        # the neighbours lean towards that shape (3 frames each side) so it is a swing, not a one-frame jump
        for k in (1, 2, 3):
            for h in (g - k, g + k):
                if h not in DL or h in unresolved:
                    continue
                sch = make_sc(h)
                for w in [1.0 - k / 4.0 - 0.1 * j for j in range(8)]:
                    if w <= 0:
                        break
                    cand = [_slerp(a_, b_, w) for a_, b_ in zip(DL[h], DL[g])]
                    if sch(cand) == 0:
                        DL[h] = cand
                        free[g]["ramp"][h] = round(w, 2)
                        break

    # 6. B08-B09: round her left side and onto the floor (replaces the solved shape there, incl. its pillar contact)
    body_cache = {}

    def clear_fn(g, dirs):
        if g not in body_cache:
            body_cache[g] = _bvh_world(obst, states[g], geo)
        pts = [(P[g] @ p, r) for p, r in sample_points(dirs, pf[g]["puff"])][1:]     # (the root sample is fixed)
        return min(_clear_slump(pts, body_cache[g], env_bvh))
    slump, slump_turn = slump_override(P, DL, clear_fn)
    DL.update(slump)
    slump_chk = {}
    for g in sorted(slump):
        info_env.pop(g, None)
        pts = [(P[g] @ p, r) for p, r in sample_points(DL[g], pf[g]["puff"])][1:]     # (the root sample is fixed)
        mb, me, mf = _clear_slump(pts, _bvh_world(obst, states[g], geo), env_bvh)
        slump_chk[g] = (round(mb, 4), round(me, 4), round(mf, 4), list(slump_turn[g]))
        if mb < 0 or me < 0 or mf < 0:
            log(f"[tail] slump frame {g}: clearance body {mb:.4f} scene {me:.4f} floor {mf:.4f}")
    out, info = {}, {"need_lift": need_l, "need_wrap": need_w, "lift": sl, "wrap": sw, "joints": {}, "env_contact": info_env,
                     "slump": slump_chk, "free_search": free}
    for g in G:
        dl = DL[g]
        mats, joints = chain(P[g], dl, pf[g]["puff"])
        out[g] = mats
        info["joints"][g] = joints
        info.setdefault("puff", {})[g] = pf[g]["puff"]
    return out, info
