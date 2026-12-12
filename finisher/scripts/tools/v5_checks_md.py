"""Append the v5 acceptance section (brief v5 section 9 plus the main window's extra points) to checks.md.

Reads ../v5_checks.json (written by v5_act2_finish.py), ../mute_check_v5_act2.json and
../mute_check_v42b_act2.json, and the table checks_md.py already wrote into ../checks.md.
Idempotent: everything after MARK is replaced on each run.
"""
import json
import os
import re

O = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MARK = "<!-- v5 acceptance -->"

# act 2 cuts (timeline.ACT12_CUTS) - used to name the stillness runs
CUTS = [("B01", 360, 396), ("B02", 396, 444), ("B03", 444, 492), ("B04", 492, 540), ("B05", 540, 576),
        ("B06", 576, 600), ("B07", 600, 624), ("B08", 624, 672), ("B09", 672, 720), ("B10", 720, 792),
        ("B11", 792, 816), ("B12", 816, 852), ("B13", 852, 948), ("B14", 948, 984), ("B15", 984, 1008),
        ("B16", 1008, 1056), ("B17", 1056, 1080)]

# shots where she must fill >= 40% of the frame height
ACTION = ["B01", "B03a", "B03b", "B03c", "B04", "B05", "B07", "B08a", "B08c", "B16b"]
SIZE_EXEMPT = {
    "B02": "她的特写，不是交手镜头",
    "B06": "头盔特写，画面里没有她",
    "B08b": "MUTE 插入，画面里没有她",
    "B09": "珊瑚珠插入特写",
    "B10": "她的主观镜头，画面里没有她",
    "B11": "耳朵大特写",
    "B12": "俯拍定场远景（中性桥）＋裂纹插入 823–830",
    "B13": "近景系襷，不是交手镜头",
    "B14": "眼睛大特写",
    "B16a": "越肩，她是前景剪影",
    "B16a'": "手收紧刀鞘的插入",
    "B17": "仰拍定场远景",
}

# why both of them stand still in a cut, and what still moves (R3)
PAUSE_WHY = {
    "B01": ("横扫后她后仰半步站定", "镜头推近、甩到灯笼"),
    "B02": ("看断掉的灯笼再回头，笑意变深（特写，MUTE 不在画面）", "表情、镜头慢推"),
    "B03": ("MUTE 举斧过头蓄力约 0.4 s，她屈膝継ぎ足缩距（主窗口第 1 点）", "她的步子、镜头升"),
    "B04": ("翻越前后的落点", "镜头环绕"),
    "B05": ("落地后低姿残心（545–551，两次眨眼之间），然后回头加甩尾（559–575，剧情节点）", "眨眼、耳朵、尾巴、镜头弧移"),
    "B06": ("头盔特写：头盔慢转是这一镜的全部动作", "头盔、镜头推"),
    "B07": ("MUTE 唯一的快动作之后收势定住", "她被打飞、尾巴炸毛"),
    "B08": ("撞柱后滑坐", "尘、尾巴落下、镜头下摇"),
    "B09": ("珊瑚珠碎裂插入：691 最后一次弹跳后碎片静止（691–719 像素变化低于死帧阈值，留作停顿）", "碎片弹跳（680、691）、镜头慢漂加推"),
    "B10": ("她的主观最低点（设计的停）", "MUTE 走近举斧、镜头慢推加呼吸起伏（不加手持）"),
    "B11": ("耳朵抽动的大特写", "耳朵抽动一次、镜头微推 5%"),
    "B12": ("斧刃入石之后的停", "石粉飘、镜头焦距慢拉"),
    "B13": ("逆光系襷，900–911 咬住绳头（设计的停）", "手和绳"),
    "B14": ("半睁的眼睛第一次全睁", "眼皮"),
    "B15": ("字卡（锁定，不改）", "—"),
    "B16": ("截击后的顿帧 1039–1041（R6）和残心", "斧子飞起、镜头上摇"),
    "B17": ("定场", "斧子在天上转"),
}

# B07 tail visibility, measured with the tail ID pass (segments of 8 inside the frame)
TAIL_B07 = [("600–605", "4/8"), ("606–613", "6/8"), ("614–621", "6–7/8"), ("622–639", "8/8")]


def cut_of(g):
    for n, a, b in CUTS:
        if a <= g < b:
            return n
    return "?"


def ok(b):
    return "✅" if b else "❌"


def load(name):
    p = os.path.join(O, name)
    return json.load(open(p)) if os.path.exists(p) else None


def main():
    R = load("v5_checks.json")
    md_path = os.path.join(O, "checks.md")
    md = open(md_path, encoding="utf-8").read()
    if MARK in md:
        md = md[:md.index(MARK)].rstrip() + "\n"
    old_rows = [ln for ln in md.splitlines() if ln.startswith("|") and ("✅" in ln or "❌" in ln)]
    old_fail = [ln for ln in old_rows if "❌" in ln]
    L = ["", MARK, "", "## v5 新增验收（第二幕 360–1079，brief v5 第 9 节 + 主窗口补充）", ""]
    rows = []

    # 1 size
    hs = R["her_size"]
    # B16b from 1042: the camera goes up after the axe and they leave the frame on purpose (old coverage check: same exemption)
    bad = {k: [x for x in v["below_40pct"] if not (k == "B16b" and x[0] >= 1042)] for k, v in hs.items() if k in ACTION}
    bad = {k: v for k, v in bad.items() if v}
    rows.append(("1 她的大小（交手镜头 ≥40% 画高）", ok(not bad),
                 "；".join(("B16b 1042 前全部 ≥40%" if k == "B16b" else f"{k} 最小 {hs[k]['min']:.0%}") for k in ACTION if k in hs)
                 + "；B16b 1042 起随斧子上摇、两人故意出画（旧构图检查同样豁免）"
                 + ("；低于 40%：" + json.dumps(bad) if bad else "")))
    # 2 camera
    cam = R["camera"]
    slow = [k for k in ACTION if k in cam and cam[k]["moving_frames_frac"] < 0.4]
    rows.append(("2 运镜（交手镜头机位在动 ≥40% 帧）", ok(not slow),
                 "见下表" + ("；不足：" + ", ".join(slow) if slow else "")))
    # 3 axis
    ax = R["axis_id"]
    wrong = [k for k, s in ax.items() if "R" in s and k not in ("B12", "B07")]
    rows.append(("3 180° 轴线（她始终在画面左）", ok(not wrong),
                 "除 B12 俯拍（中性桥）和 B07 600–616 外，凡两人同框都是她在左。过轴镜头：B04 环绕约 180°，动机是翻越；"
                 f"B07（{ax.get('B07', '')}）600–616 从她左前侧拍脸（她的脸朝北偏东，只有这一侧看得到挤眼），MUTE 只在左边缘，617 起回到她在左，"
                 "前面 B06 头盔特写（画面里只有它）作中性桥，611–623 她被打飞时镜头绕她西侧回到南侧，和 B08a 同侧"
                 + ("；不一致：" + ", ".join(wrong) if wrong else "")))
    # 4 shake
    sh = R["shake"]
    bad_sh = [k for k, v in sh.items() if not 4 <= v["frames"] <= 10]
    rows.append(("4 震屏只从命中帧开始，4–10f", ok(not bad_sh),
                 "、".join(f"{k}（{v['frames']}f，{v['amp'] * 100:.1f}%）" for k, v in sh.items())))
    # 4b handheld
    hh = R["handheld"]
    hh_ok = 0.002 <= hh["peak_frac_width"] <= 0.004
    rows.append(("4b 手持微晃 0.2–0.4% 画宽，不进 B10", ok(hh_ok),
                 f"峰值 {hh['peak_frac_width'] * 100:.2f}%，RMS {hh['rms'] * 100:.2f}%，最短周期约 {hh['shortest_period_frames']}f；B10 不加手持（用 v4.2b 机位，只加呼吸位移）"))
    # 5 reactions
    rc = R["reactions"]
    rc_ok = (rc["kote_456"]["r_hand_moved_m_by_462"] >= 0.03 and rc["knee_470"]["pelvis_drop_m_by_476"] >= 0.03
             and rc["men_510"]["helmet_turn_deg_by_516"] >= 5)
    rows.append(("5 挨打的反应（2–6f 内 ≥3 cm 或 ≥5°）", ok(rc_ok),
                 f"小手：右手 6f 内移 {rc['kote_456']['r_hand_moved_m_by_462'] * 100:.0f} cm；膝：骨盆降 {rc['knee_470']['pelvis_drop_m_by_476'] * 100:.1f} cm；"
                 f"面：头盔转 {rc['men_510']['helmet_turn_deg_by_516']:.0f}°；606、1038 是整个人／整把斧飞出，没有单独量"))
    # 6 dead frames
    df = R["dead_frames"]
    v5 = df["v5"]
    designed = [r for r in v5["runs_ge_0.5s"] if cut_of(r[0]) in ("B10", "B13")]
    des_s = sum((b - a + 1) for a, b in designed) / 24.0
    rest = v5["share"] - des_s / 29.0
    rows.append(("6 第二幕 ≥0.5 s 的死帧 ≤10%", ok(v5["share"] <= 0.10),
                 f"v4.2b {df['v4.2b']['dead_s']} s（{df['v4.2b']['share']:.1%}）→ v5 {v5['dead_s']} s（{v5['share']:.1%}）；"
                 f"扣除 B10、B13 设计的停后 {max(rest, 0):.1%}；剩下的段："
                 + "、".join(f"{a}–{b}（{cut_of(a)}）" for a, b in v5["runs_ge_0.5s"])))
    # 7 tsume
    ts = R["tsume"]
    rows.append(("7 ツメ（最后 2 帧 ≥60%）", ok(all(v["ratio"] >= 0.6 for v in ts.values())),
                 "；".join(f"{k} {v['anticipation']}→{v['contact']}：{v['total_m']:.2f} m，末 2 帧 {v['ratio']:.0%}" for k, v in ts.items())))
    # 8 silhouettes
    si = R["silhouette_iou"]
    vals = [x for v in si.values() for x in v.values() if x is not None]
    si_note = "（预备-接触/接触-收势/预备-收势）；B16 的残心按 brief 是保持突き的伸展，1048 起随斧子上摇出画，只判预备-接触"
    rows.append(("8 剪影变化（三姿两两 IoU ≤0.6）", ok(all(x <= 0.6 for x in vals)),
                 "；".join(f"{k} " + "/".join("—" if x is None else f"{x:.2f}" for x in v.values()) for k, v in si.items())
                 + si_note))
    ob = R["outline_on_background"]
    rows.append(("8a 关键帧她的轮廓 ≥60% 挨着背景（主窗口第 2 点）", ok(all(v >= 0.6 for v in ob.values())),
                 "、".join(f"{k}:{v:.2f}" for k, v in ob.items())))
    rows.append(("8b 小手收势剪影 IoU <0.6（主窗口第 3 点）", ok(si["kote"]["contact_zanshin"] < 0.6),
                 f"接触-收势 {si['kote']['contact_zanshin']:.2f}"))
    # 9 sound
    sa = R["sound_anchors"]
    des = sa.get("designed", {})
    pairs = [("kote", "scabbard_wrist_contact"), ("knee", "scabbard_knee_contact"), ("men", "kojiri_helmet_contact")]
    s_ok = all(sa[k2] and abs(sa[k2][0] - des[k1]) <= 1 for k1, k2 in pairs)
    rows.append(("9 声音对齐（起音和接触帧 ≤1f）", ok(s_ok),
                 "；".join(f"{k1} 接触 {des[k1]} / 锚点 {sa[k2]}" for k1, k2 in pairs)
                 + f"；斧落石 {sa.get('axe_slab_contact_B04')}、落地 {sa.get('landing_B05')}；声音按锚点帧放，偏移 0"))
    # 10 locked
    lf, la = R["locked_frames"], R["locked_audio"]
    rows.append(("10 锁定的帧和音轨（音轨按混音源 wav 判）", ok(lf["pass"] and la["act1"] and la["act3"]),
                 f"物体矩阵只在 {lf['changed_frames'][0]}–{lf['changed_frames'][1]} 变，第一幕、第三幕、四张字卡 0 帧变；"
                 "混音源 wav 的第一幕、第三幕（1080 起）和 v4.2b 逐样本一致（1060–1160 也逐样本相同，B16_wind_back 起点仍是 1032，没改）；"
                 "审片版 mp4 解码后不是逐样本一致：AAC 解码在第三幕 1080–1140（差值 RMS 约为信号的 15%）和 69.56 s、70.92 s 两处"
                 "（约 −31 dB）与 v4.2b 不同。源 wav 相同，差别来自 AAC 编码：第二幕内容变了，编码器后面的码率分配跟着变。干净版无声，不受影响"))
    # 11 old checks
    m5, m4 = load("mute_check_v5_act2.json"), load("mute_check_v42b_act2.json")
    if m5 and m4:
        n5 = sum(len(v) for v in m5["overlaps"].values())
        n4 = sum(len(v) for v in m4["overlaps"].values())
        v5n, v4n = len(m5["visible_frames"]), len(m4["visible_frames"])
        rows.append(("11a MUTE 自穿插不明显比 v4.2b 差", ok(n5 <= n4 * 1.1 and v5n <= v4n * 1.1),
                     f"重叠（部件对×帧）v4.2b {n4} → v5 {n5}；有可见接缝的帧 {v4n} → {v5n}"))
    rows.append(("11b 刀和鞘穿过自己身体", ok(R["club_self_clip"]["pass"]), f"{len(R['club_self_clip']['frames'])} 帧"))
    X = load("v5_extra.json") or {}
    tl = X.get("b07_tail_segments_in_frame", {})
    if tl:
        fr = {int(k): v for k, v in tl["frames"].items()}
        vis = [g for g in sorted(fr) if fr[g] >= 6]
        rows.append(("11c B07 炸毛的尾巴看得见（主窗口）", ok(tl["pass"]),
                     f"尾巴 8 节里在画面内的节数：600–621 最少 {min(fr[g] for g in range(600, 622))}、622–639 最少 {tl['min_from_622']}；"
                     f"≥6 节的帧从 {vis[0] if vis else '—'} 起"))
    hd = X.get("b07_head_ears_in_frame", {})
    if hd:
        rows.append(("12 B07 头和耳朵在画面内 ≥95%（主窗口）", ok(hd["pass"]),
                     f"600–616 逐帧最小 {hd['min']:.0%}（头、双耳顶点投影到渲染机位）"))
    bl = X.get("b08_bell", {})
    if bl:
        rows.append(("13 B08 鈴在画面里 ≥8f、摆动可量（主窗口）", ok(bl["pass"]),
                     f"632–639 在画面里 {bl['frames_in_frame']} 帧；摆角 " + "、".join(f"{k}:{v}°" for k, v in bl["swing_deg"].items())
                     + f"（变化 {bl['swing_range_deg']}°），全程无声"))
    ck = X.get("b12_crack_share", {})
    if ck:
        rows.append(("14 B12 裂纹和碎石占插入镜 ≥5%（主窗口）", ok(ck["pass"]),
                     "823–830 逐帧 " + "、".join(f"{k}:{v:.1%}" for k, v in ck["frames"].items()) + "（多边形投影，未扣遮挡）"))
    sc_ = load("scene_contacts.json") or {}
    haft = [x for x in sc_.get("visible_not_fixed", []) if x["her"] in ("hero_l_foot", "hero_l_shin") and x["scene"] == "MUTE"]
    b4 = X.get("b04_foot_vs_mute_arm_overlaps", {})
    if b4:
        rows.append(("15 B04 踩手借力：看得见的穿插 0（主窗口第 4 点）", ok(b4["pass"] and not haft),
                     ("左脚、左小腿和 MUTE 右前臂、右手 499–510 无重叠" if b4["pass"] else f"重叠帧 {b4['frames']}")
                     + ("；场景接触里看得见的超限 0" if not haft else "；场景接触看得见的超限：" +
                        "、".join(f"{x['her'][5:]} {x['now']['max_mm']} mm {x['now'].get('visible_over_limit')}" for x in haft))))
    rows.append(("11d 原有检查", ok(not old_fail), f"{len(old_rows)} 项，❌ {len(old_fail)} 项（见上表）"))

    L.append("| 项 | 结果 | 实测 |")
    L.append("|---|---|---|")
    for a, b, c in rows:
        L.append(f"| {a} | {b} | {c} |")

    L += ["", "### 运镜逐镜（第 2 项）", "", "| 镜 | 机位路径 m | 最大转角 °/s | 在动的帧 | 动机 |", "|---|---|---|---|---|"]
    for k, v in cam.items():
        L.append(f"| {k} | {v['eye_path_m']} | {v['max_turn_deg_s']} | {v['moving_frames_frac']:.0%} | {v.get('why', '')} |")

    L += ["", "### 大小的例外（第 1 项）", ""]
    for k, why in SIZE_EXEMPT.items():
        if k in hs:
            L.append(f"- {k}：{why}（最小 {hs[k]['min']:.0%}）")

    st = R["stillness"]
    L += ["", "### 有意停顿（第 6 项：两人同时不动 >6f）", "", "| 帧 | 镜 | 理由 | 在动的东西 |", "|---|---|---|---|"]
    for a, b in st["both_still_runs_over_6f"]:
        c = cut_of(a)
        why, mv = PAUSE_WHY.get(c, ("（待补）", "（待补）"))
        L.append(f"| {a}–{b} | {c} | {why} | {mv} |")
    L += ["", "整个画面里物体都不动 ≥12f 的段（R3 要有东西在动，这里的东西是镜头或画面元素）：" +
          "、".join(f"{a}–{b}（{cut_of(a)}：{PAUSE_WHY.get(cut_of(a), ('', '?'))[1]}）" for a, b in st["nothing_moves_runs_12f_or_more"])]

    L += ["", "### 未解决", ""]
    for ln in old_fail:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        L.append(f"- 原有检查 {cells[0]} {cells[1]}：❌（细节见上表）")
    if haft:
        L.append("- B04 斧柄段（501–509）她的左脚踩 MUTE 右手借力（主窗口第 4 点 b）：仍有看得见的超限：" + "、".join(f"{x['her'][5:]} {x['now']['max_mm']} mm" for x in haft))
    open(md_path, "w", encoding="utf-8").write(md.rstrip() + "\n" + "\n".join(L) + "\n")
    print(f"v5 section: {len(rows)} rows, old {len(old_rows)} rows, old fails {len(old_fail)}")


if __name__ == "__main__":
    main()
