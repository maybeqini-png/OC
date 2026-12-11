"""Wrap-up items 2-3: layered keyframes for the repaint, afterimage list, Seedance reference videos.

python layers.py keyframes [SPP]   ../keyframes_layers/{f:04d}_{cut}_{char|fx|bg}.png at 1920x1080 for every keyframe
                                   (+ {f:04d}_C05_id.png ID masks for the C05 keyframes) and ../afterimages.json
python layers.py seedance [SPP]    char-layer frames (960x540) for the 9 Seedance cuts -> ../seedance_refs/{cut}_ref.mp4
                                   (96 frames = 4.0 s, cut in the middle, same-camera holds before/after),
                                   C05 also gets a bg plate and an ID-mask reference; writes ../seedance_refs.csv
python layers.py encode            only re-encode the reference videos from the rendered frames
python layers.py manifest          only afterimages.json + seedance_refs.csv

Layer definitions live in render.py (modes char / fx / bg).
"""
import os
import sys
import csv
import json
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: F401  (PyPI bpy provides mathutils)
import common as C
import timeline as T
import seedance_plan as SP
import keyframes as K

PY = sys.executable
O = C.OUT
KL = os.path.join(O, "keyframes_layers")
SR = os.path.join(O, "seedance_refs")
SEEDANCE_CUTS = ["A03", "A06", "B01", "B03", "B04", "B08", "B13", "B16",            # v4: 8 new video cuts
                 "C01", "C04", "C05", "C08", "C09", "C10", "C11", "C14", "C15"]     # the 9 finisher video cuts
REF_FRAMES = 96          # 4.0 s at 24 fps (Seedance minimum generation length)


def _only():
    """LAYERS_ONLY=FRAMES (comma list / ranges): re-render only these frames (the others are already current)."""
    spec = os.environ.get("LAYERS_ONLY")
    if not spec:
        return None
    out = set()
    for t in spec.split(","):
        a, _, b = t.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def run_render(mode, outdir, frames, w, h, spp, name):
    only = _only()
    if only is not None:
        frames = [f for f in frames if f in only]
        if not frames:
            return
    env = dict(os.environ, NAME=name)
    fl = ",".join(str(f) for f in frames)
    subprocess.run([PY, os.path.join(HERE, "render.py"), mode, outdir, fl, str(w), str(h), str(spp)], check=True, env=env)


def cut_row(cid):
    return [c for c in T.CUTS if c[0] == cid][0]


def beat_summary(a, b):
    """'start-end:beat' runs from the exposure sheet beats that intersect [a, b)."""
    out = []
    for s0, s1, bt in T.BEATS:
        lo, hi = max(a, s0), min(b, s1)
        if lo < hi:
            out.append(f"{lo}-{hi - 1}:{bt}")
    return " ".join(out)


def ref_table():
    """One row per Seedance generation (seedance_plan: one action each; segment ids like B13a / C15h)."""
    rows = []
    for cid in SEEDANCE_CUTS:
        c = cut_row(cid)
        for sid, cin, cout, layer, action in SP.PLAN[cid]:
            n = cout - cin
            pre = (REF_FRAMES - n) // 2
            post = REF_FRAMES - n - pre
            rows.append(dict(cut=sid, parent_cut=cid, layer=layer, action=action, ref_in=cin - pre, ref_out=cout + post,
                             cut_in=cin, cut_out=cout, cut_frames=n, pre_hold=pre, post_hold=post, ref_frames=REF_FRAMES,
                             seconds=REF_FRAMES / T.FPS, cut_starts_at_ref_frame=pre, segment=c[3], beats=beat_summary(cin, cout),
                             padding="same camera; first/last segment frame held (no new animation)",
                             file=f"seedance_refs/{sid}_ref.mp4"))
    return rows


def afterimages():
    """Afterimages (grey, 33 % alpha) left in the air; mirrors build.py GHOSTS."""
    import anim
    kf = K.keyframes()
    out = []
    o = T.OFF                                     # v4: global frames
    for k, (h, _, _) in enumerate(anim.SLASH_SLOTS):
        out.append(dict(name=f"fx_ghost{k}", kind="slash", hit_frame=h + o, pose_copied_from_frame=h + o, appears_frame=h + 4 + o,
                        last_visible_frame=593 + o, split_by_cut_at=C.CUT_F + o,
                        split_halves=[f"fx_ghost{k}_L", f"fx_ghost{k}_R"], opacity=0.33))
    for k, f0 in enumerate((267, 269, 271)):
        out.append(dict(name=f"fx_dashghost{k}", kind="dash (C08 optional item)", hit_frame=None, pose_copied_from_frame=f0 + o,
                        appears_frame=f0 + 1 + o, last_visible_frame=593 + o, split_by_cut_at=None, split_halves=[], opacity=0.33))
    for g in out:
        g["visible_in_keyframes"] = [f for f in sorted(kf) if g["appears_frame"] <= f <= g["last_visible_frame"]]
    note = ("Afterimages are NOT in the char or fx layers. Composite them by copying the hero from the char layer of "
            "pose_copied_from_frame (same camera only inside the same cut) at 33 % over the plate; from the cut frame "
            "(1500 = finisher 420) the slash afterimages are split into _L/_R halves like the enemy. Frames are global (0-1799).")
    return dict(note=note, afterimages=out)


def write_manifests():
    json.dump(afterimages(), open(os.path.join(O, "afterimages.json"), "w"), indent=1)
    rows = ref_table()
    with open(os.path.join(O, "seedance_refs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("manifests written")


def encode(seq_dir, pattern, first, n, pre, post, out):
    # take exactly the n cut frames, then clone the first / last frame for the same-camera holds
    vf = f"trim=end_frame={n},setpts=PTS-STARTPTS,tpad=start={pre}:stop={post}:start_mode=clone:stop_mode=clone"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(T.FPS), "-start_number", str(first),
                    "-i", os.path.join(seq_dir, pattern), "-vf", vf, "-frames:v", str(n + pre + post), "-r", str(T.FPS), "-an",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", out], check=True)


def keyframe_layers(spp):
    kf = K.drawing_frames()
    os.makedirs(KL, exist_ok=True)
    for mode in ("char", "fx", "bg"):          # FXBG_SPP: fewer samples for the fx / bg reference layers (char = repaint input)
        sp = spp if mode == "char" else int(os.environ.get("FXBG_SPP", spp))
        run_render(mode, KL, kf, 1920, 1080, sp, "{f:04d}_{cut}_{mode}.png")
    c05 = [f for f in kf if T.cut_of(f)[0] == "C05"]
    run_render("id", KL, c05, 1920, 1080, 1, "{f:04d}_{cut}_{mode}.png")
    write_manifests()


def comp_masks(spp):
    """de-AI pass (brief v1 2 / ADK): compositing masks for every Step B drawing frame - light/shadow mask, contact
    shadow (AO) and one Freestyle line layer per rule-pattern group (only where the group is in view)."""
    kf = K.drawing_frames()
    os.makedirs(KL, exist_ok=True)
    for mode in ("shadow", "ao"):
        run_render(mode, KL, kf, 1920, 1080, spp, "{f:04d}_{cut}_{mode}.png")
    for grp in ("lattice", "coffer", "misu", "pillars", "halo"):
        run_render("pline-" + grp, KL, kf, 1920, 1080, 1, "{f:04d}_{cut}_{mode}.png")


def encode_refs():
    rows = ref_table()
    for r in rows:
        lay = "char" if r["layer"] == "bg" else r["layer"]          # C05: the char ref is kept beside the bg plate
        encode(os.path.join(O, "frames", f"seedance_{lay}"), f"{lay}_%04d.png", r["cut_in"], r["cut_frames"], r["pre_hold"],
               r["post_hold"], os.path.join(SR, f"{r['cut']}_ref.mp4"))
    r = [x for x in rows if x["cut"] == "C05"][0]
    encode(os.path.join(O, "frames", "seedance_c05_bg"), "bg_%04d.png", r["cut_in"], r["cut_frames"], r["pre_hold"], r["post_hold"],
           os.path.join(SR, "C05_bg_ref.mp4"))
    encode(os.path.join(O, "frames", "seedance_c05_id"), "id_%04d.png", r["cut_in"], r["cut_frames"], r["pre_hold"], r["post_hold"],
           os.path.join(SR, "C05_idmask_ref.mp4"))


def seedance(spp):
    os.makedirs(SR, exist_ok=True)
    seq = os.path.join(O, "frames", "seedance_char")
    rows = ref_table()
    frames = sorted({f for r in rows if r["layer"] in ("char", "bg") for f in range(r["cut_in"], r["cut_out"])})
    run_render("char", seq, frames, 960, 540, spp, "char_{f:04d}.png")
    for lay in ("hero", "enemy"):
        fl = sorted({f for r in rows if r["layer"] == lay for f in range(r["cut_in"], r["cut_out"])})
        run_render(lay, os.path.join(O, "frames", f"seedance_{lay}"), fl, 960, 540, spp, lay + "_{f:04d}.png")
    c05 = cut_row("C05")
    run_render("bg", os.path.join(O, "frames", "seedance_c05_bg"), range(c05[1], c05[2]), 960, 540, spp, "bg_{f:04d}.png")
    run_render("id", os.path.join(O, "frames", "seedance_c05_id"), range(c05[1], c05[2]), 960, 540, 1, "id_{f:04d}.png")
    encode_refs()
    write_manifests()


if __name__ == "__main__":
    what = sys.argv[1]
    spp = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    if what == "keyframes":
        keyframe_layers(spp)
    elif what == "seedance":
        seedance(spp)
    elif what == "masks":
        comp_masks(spp)
    elif what == "encode":
        encode_refs()
    else:
        write_manifests()
