"""Write ../checks.md (Chinese summary for the producer) from ../checks.json (v4.1)."""
import os
import json

O = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R = json.load(open(os.path.join(O, "checks.json"), encoding="utf-8"))


def p(v):
    if not isinstance(v, dict):
        return "—"
    flag = v.get("pass", v.get("pass_"))
    return "✅ 通过" if flag else "❌ 未通过"


def g(d, *ks, default="—"):
    for k in ks:
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


L = ["# Step A 白模预演 · 实测验收（v4 + v4.1）", "",
     "所有变换数值都是重新打开 `finisher_previs.blend` 后逐帧 `frame_set` 读回的 `matrix_world`；占比来自 ID 蒙版渲染；视频帧数来自 ffprobe；"
     "声音来自混音前的分轨（`audio_report.json`）。帧号是全局帧（0–1799）；处决段（1080–1799）的 v3 检查沿用局部帧号（全局 = 局部 + 1080）。", ""]

# ------------------------------------------------------------------ v4 section 7
tv = R.get("tail_v42", {})
if tv:
    d1, d2, d3 = tv.get("1_direction", {}), tv.get("2_no_intersection", {}), tv.get("3_visible", {})
    d4, d5, d6, d7 = tv.get("4_B05_flick", {}), tv.get("5_A07_hold", {}), tv.get("6_puff", {}), tv.get("7_follow", {})
    sh, sw_ = tv.get("shape_relaxed_A06_260", {}), tv.get("A03_sway", {})
    pc = d3.get("percent", {})
    fl = "；".join(f"{c} 身体 {r['body_stops']} 停、尾巴 {r['tail_stops']} 停，晚 {r['lag_frames']} 帧" for c, r in d7.get("cuts", {}).items())
    d2b = tv.get("2b_B08_B09_floor", {})
    tb = d3.get("B08_B09_tip", {})
    tbs = "；".join(f"{k} 帧 尾巴 {v['tail_px']} px、尾尖可见={v['tip_visible']}" for k, v in tb.items() if v)
    ex = d1.get("exempt_B08_B09", {})
    sc = {}
    try:
        sc = json.load(open(os.path.join(O, "scene_contacts.json"), encoding="utf-8"))
    except Exception:
        pass
    scs = "全片她和场景物体的穿透见第 10 项"
    stc, vnf, fpx = sc.get("status_counts", {}), sc.get("visible_not_fixed", []), sc.get("feet_offset_px_per_cut", {})
    big = sorted(k for k, v in fpx.items() if v.get("px_1920", 0) >= 2)
    lifted = sorted(k for k, v in fpx.items() if v.get("lifted_mm"))
    p10 = {"pass": bool(sc) and not vnf and all(k in lifted for k in big)}

    def fr_(q):
        return "、".join(f"{a}" if a == b else f"{a}–{b}" for a, b in q["now"]["frames"])
    hid = "；".join(f"{q['her'].replace('hero_', '')}↔{q['scene']} {fr_(q)}（最深 {q['now']['max_mm']} mm）"
                   for q in sc.get("places", []) if q["status"] == "hidden, no effect")
    sl = "；".join(f"{q['scene']} {fr_(q)}（{q['kind']}）" for q in sc.get("places", []) if q["status"].startswith("slash"))
    vn = "；".join(f"{q['her'].replace('hero_', '')}↔{q['scene']} {q['now']['visible_over_limit']}" for q in vnf) or "无"
    pxs = "；".join(f"{k} {v['px_1920']} px" + ("（已抬）" if v.get("lifted_mm") else "") for k, v in sorted(fpx.items()))
    L += ["## 零、v4.2 尾巴（brief v4.2 第 5 节 + 主窗口第一次汇报后的意见，全部实测）", "",
          "尾巴改成从骶骨朝后出来的 J 形（`scripts/tail42.py`）：前 2/3 朝后下方垂，后 1/3 朝后上弯；尾尖改为同半径圆头；"
          "根部短接头补到离短裤 4 mm。跟随：每节按 0–4 帧滞后跟身体（骨盆转动、重心配重、骨盆位移拖尾），身体停后 4 帧内停；"
          "出手前和 E3 僵住；每帧用身体、道具、MUTE 和斧子、广场和内阵的场景物体、地面做避让（抬高或往右侧绕），时间上平滑；"
          "抬高和绕行都解不开的帧（B04 527，她翻越时背贴着 MUTE 的胸甲）在各节方向上做局部搜索，取离平滑形状最近的不相交形状。", "",
          "B08–B09（主窗口意见）：她撞柱（632）滑坐（647）后，尾巴不再留在身后（原来 641–719 插进柱子）。滑下时从她右侧绕出来，"
          "647 落地，平放在地上，贴着右大腿往前弯，在膝下往里收；尾尖落在她身前地上、珠子碎裂处旁边，B08 远景和 B09 特写里都看得见。"
          "尾尖两节落地时多卷 12°，到 651 回到位（比身体晚 4 帧停），之后到 B10 切镜前不动。"
          "这段（633–719）按主窗口的意见不套用第 1 项“关节在骨盆后表面之后”，改用 2b 验收。", "",
          "| # | 项目 | 结果 | 实测 |", "|---|---|---|---|",
          f"| 1 | 朝向：每个关节在骨盆后表面之后 ≥ 0.02 m | {p(d1)} | 全片（633–719 除外）最小余量 {g(d1, 'min_margin_m')} m（在 {g(d1, 'at')}，关节 0 的设计位置是后表面之后 0.022 m）。633–719 侧放地面姿势不套用此条（尾尖在骨盆后表面之前 {abs(ex.get('min_margin_m') or 0)} m，{ex.get('at')}） |",
          f"| 2 | 不穿模（真实网格 BVH 相交） | {p(d2)} | {g(d2, 'frames')} 帧 × 身体类 {g(d2, 'obstacle_objects')} 个物体（身体、袖、头发、刀、鞘、下げ緒、珠子）+ 场景 {g(d2, 'scene_objects')} 个物体（MUTE 身体和铠甲、斧子、广场网格＝地面 / 台阶 / 拜殿柱、石灯笼 / 铃 / 绘马、珠子碎片、内阵地板 / 柱 / 墙 / 绘马 / 台），共测 {g(d2, 'object_pairs_tested')} 对：与身体类相交 {g(d2, 'frames_with_hits')} 帧，与场景物体相交 {g(d2, 'frames_with_scene_hits')} 帧，与广场网格（含柱子）相交 {g(d2, 'plaza_mesh_contact_count')} 帧；地面接触 {len(g(d2, 'floor_contact_frames', default=[]) or [])} 帧，最低离地 {g(d2, 'lowest_clearance_above_floor_m')} m（{g(d2, 'lowest_at')} 帧）。她在全片里碰到的场景物体（身体网格相交）：{scs} |",
          f"| 2b | B08–B09 尾巴平放在地上、尾尖落地 | {p(d2b)} | {g(d2b, 'frames')} 帧：地上四节最低点离地 {g(d2b, 'lowest_vertex_above_ground_m_segments_3_6')} m，尾尖圆头底离地 {g(d2b, 'tip_cap_bottom_above_ground_m')} m，期间矩阵最大变化 {g(d2b, 'max_matrix_change_651_719')}（静止） |",
          f"| 3 | 看得见（尾巴单独 id 通道） | {p(d3)} | A03 120：{pc.get('120', pc.get(120))}%，144：{pc.get('144', pc.get(144))}%，167：{pc.get('167', pc.get(167))}%；B05 561–570 最小 {min([v for k_, v in pc.items() if 561 <= int(k_) <= 570 and v is not None] or [0])}%；A07 336：{pc.get('336', pc.get(336))}%。168 是 A04 第一帧（脸部特写，胯部不在画面内）：{pc.get('168', pc.get(168))}%。B08 / B09 尾尖（投影点 9×9 px 内有尾巴像素）：{tbs} |",
          f"| 4 | B05 甩尾 | {p(d4)} | 561–570 尾尖横向位移 {g(d4, 'tip_lateral_travel_m')} m |",
          f"| 5 | A07 停住 | {p(d5)} | 339–360 尾尖逐帧最大位移 {g(d5, 'max_tip_step_m_339_360')} m |",
          f"| 6 | E4 炸毛 | {p(d6)} | 半径 1.5 倍从 {g(d6, 'x1.5_from')} 到 {g(d6, 'x1.5_until')}，{g(d6, 'back_to_1_at')} 回到 1 倍，852–912 单调回落={g(d6, 'monotonic_852_912')}（和 ika 耳同一条曲线、同一批采样帧） |",
          f"| 7 | 跟随：尾巴比身体晚 2–4 帧停 | {p(d7)} | {fl} |",
          f"| 8 | 原有各项仍通过 | 见下 | 本文件其余各节 |",
          f"| 9 | 尾巴对照图 | {p(tv.get('strip', {}))} | `tail_fix_strip.png`（130、160、336、548、564、700、1584、1700，上排修改前、下排修改后） |",
          f"| 10 | 全片她和场景物体不穿（身体、衣服、头发、尾巴、刀、鞘、下げ緒、珠子 vs MUTE 和斧、广场地面 / 台阶 / 柱、道具、珠子碎片、内阵） | {p(p10)} | "
          f"逐帧双向穿透深度（`scene_contacts.json`）。限值：设计接触（脚、手、背靠柱、坐 / 躺、鞘尾点击）≤ 5 mm，脚踩地 ≤ 7 mm，斩击不限，其余 0。"
          f"共 {sum(stc.values())} 处：" + "，".join(f"{k} {v}" for k, v in stc.items()) + f"。看得见、超限、没改的：{vn}。"
          f"看不见、不影响（留着，列出）：{hid or '无'}。斩击：{sl or '无'} |",
          "",
          "第 10 项脚踩地放宽到 7 mm 的理由（主窗口意见 A）：脚的网格比鞋底目标固定低 6.4 mm（全片同一个偏移，不是某一帧的动作问题），"
          "所以脚踩地实测都是 6.4 mm 左右。逐个镜头算这 6.4 mm 在 1920×1080 上是几个像素（取镜头里落地且在画面内的脚的最大值）：" + (pxs or "（见 feet_px.json）") + "。"
          f"≥ 2 px 的镜头（{'、'.join(big) or '无'}）只在这些镜头里把鞋底抬 6.4 mm，重渲这些镜头（B04 501–509 踩斧柄的帧按斧柄实测深度另放，不抬）；"
          "其余镜头不到 2 px，不改，按 7 mm 验收。", "",
          "拍数检查（第一节第 3 项 beats、拍数工具）不计尾巴，和头发一样：尾巴是次级动作，按跟随规则（v2 第 5 节第 7 条）要比身体晚 2–4 帧停，"
          "1 拍的跟随帧必然落在身体的 2 拍、3 拍网格之外；身体本身仍按律表拍数逐帧检查。v5 的按键定格段（keys：444–500、535–575、1030–1038）按她骨盆坐标读姿势，只许在画稿帧上变；鞘上的珠串和下げ緒（绳）跟头发、尾巴一样是次级摆动不计，1 mm 以下（最近的景别里不到 0.3 像素）的 IK 微差不计，袖口和鞘尾尘这类在世界里不动的辅助物体也不计（骨盆在滑，它们相对骨盆的读数会跟着变）。", "",
          f"放松形状（A06 260 帧）：前 2/3 与竖直方向 {g(sh, 'first_two_thirds_deg_from_vertical')}°；尾尖高 {g(sh, 'tip_height_m')} m（膝盖 {g(sh, 'knee_height_m')}、大腿中部 {g(sh, 'mid_thigh_height_m')}）；"
          f"尾尖离骨盆后表面 {g(sh, 'tip_behind_pelvis_back_m')} m，比最低点高 {g(sh, 'tip_higher_than_lowest_joint_m')} m（J 形）。"
          f"A03 摆动：横向 {g(sw_, 'lateral_range_m')} m，周期约 {g(sw_, 'period_s_estimate')} s，奇数帧变化 {len(g(sw_, 'changes_on_odd_frames', default=[]) or [])} 次（按 2 拍）。C15 尾尖动作 {tv.get('C15_tip_events')} 次。", ""]
L += ["## 一、v4 第 7 节（12 项）", "", "| # | 项目 | 结果 | 实测 |", "|---|---|---|---|"]
r = R.get("length", {})
L.append(f"| 1 | 总长 / cut 边界 | {p(r)} | 律表 {g(r, 'frames_in_sheet')} 帧；全局 cut 表与 v4 规格一致={g(r, 'global_cut_table_equals_v4_spec')}，连续 0–1800={g(r, 'contiguous_0_1800')}；"
         f"处决段 = v2 cut 表 +1080：{g(r, 'finisher_cut_table_equals_v2_plus_1080')}；视频帧数 {g(r, 'video_frame_counts')} |")
r = R.get("heights", {})
L.append(f"| 2 | 身高 | {p(r)} | XIYIN {g(r, 'hero_m')} m，MUTE {g(r, 'enemy_m')} m（规格 1.40 / 2.40 ±1 cm） |")
c = R.get("contact", {})
v = R.get("v4_contacts", {})
rows = []
for k, lab in (("B01_axe_nose", "B01 斧刃离鼻尖"), ("B03_wrist", "B03 鞘敲手腕"), ("B03_knee", "B03 鞘敲膝"), ("B04_foot_on_haft", "B04 踩斧柄"),
               ("B04_kojiri_helmet", "B04 鞘尾点头盔"), ("B07_backhand_hit", "B07 反手打中"), ("B08_pillar", "B08 撞柱"),
               ("B12_axe_clearance", "B12 离斧"), ("B16_kojiri_haft", "B16 鞘尾点斧柄")):
    x = v.get(k, {})
    det = {"B01_axe_nose": f"{g(x, 'min_dist_m')} m @{g(x, 'frame')}", "B04_foot_on_haft": f"滑 {g(x, 'max_slide_m')} m，离柄（压进为负）{min(x.get('signed_gap_mm_per_frame') or [0])}～{max(x.get('signed_gap_mm_per_frame') or [0])} mm",
           "B08_pillar": f"间隙 {g(x, 'min_gap_m')} m", "B12_axe_clearance": f"最近 {g(x, 'min_dist_m')} m",
           "B16_kojiri_haft": f"鞘尾到斧 {g(x, 'kojiri_to_axe_m')} m"}.get(k, f"相交={g(x, 'intersects')} @{g(x, 'frame')}")
    rows.append(f"{lab} {'✅' if x.get('pass') else '❌'} {det}")
ok3 = c.get("pass") and all(v.get(k, {}).get("pass") for k in ("B01_axe_nose", "B03_wrist", "B03_knee", "B04_foot_on_haft", "B04_kojiri_helmet",
                                                                  "B07_backhand_hit", "B08_pillar", "B12_axe_clearance", "B16_kojiri_haft"))
L.append(f"| 3 | 接触（原有 + 新 7 处） | {'✅ 通过' if ok3 else '❌ 未通过'} | 处决段：站定脚离地最大 {g(c, 'stand_max_foot_height_m')} m、滑动最大 {g(c, 'stand_max_slide_m')} m，命中帧 "
         f"{'；'.join(str(h['frame']) + ('相交' if h['intersects'] else '') for h in c.get('hits', []))}。新：{'；'.join(rows)} |")
x = v.get("axe_landing", {})
L.append(f"| 4 | 斧头 1110 落点 | {p(x)} | 1110 位置 {g(x, 'pos')}，原 C01 第 30 帧 {g(x, 'v3_rest')}，误差 {g(x, 'error_m')} m；落地后移动 {g(x, 'moves_after_landing_m')} m |")
x = v.get("blade_sheathed_before_1320", {})
L.append(f"| 5 | 1320 前刀不出鞘 | {p(x)} | 0–1319 每 4 帧检查，刀身露出鞘外最大 {g(x, 'max_blade_outside_scabbard_m')} m |")
x = v.get("beads", {})
L.append(f"| 6 | 珠子 9/8、B13 后在背上 | {p(x)} | 数量错误 {g(x, 'count_errors')}；936 之后不在背后的帧 {g(x, 'not_on_back_after_936')} |")
ts = R.get("time_stop", {})
nj = g(R, "v41", "naijin", "delta0_1308_1667")
L.append(f"| 7 | 时间停止 1188–1667 Δ=0 | {'✅ 通过' if ts.get('pass') and isinstance(nj, dict) and nj.get('pass') else '❌ 未通过'} | 世界物体 {g(ts, 'objects')} 个，意外变化 {g(ts, 'n_unexpected')}（允许：{g(ts, 'allowed_changes')}）；"
         f"内陣 {g(nj, 'objects')} 个物体 1308–1667 违规 {g(nj, 'n_violations')}（C10 压扁窗口内大絵馬下降 {g(nj, 'allowed_collapse_window_changes')} 次变化，属压扁例外）；1188–1308 是内陣建起来的允许例外 |")
h = R.get("v4_hitstop_camera", {})
L.append(f"| 8 | 顿帧时镜头停（≤ 正常帧 2%） | {p(h)} | " + "；".join(f"{r['hit']}：最大变化 {r['max_change']:.2e}（正常 {r['normal_mean']:.3f}）" for r in h.get("runs", []))
         + f"；C11 最高点停 408–417 镜头变化 {g(h, 'c11_apex_hold_408_417_max_change')}；C09 首尾机位 {g(h, 'c09_first_last_camera')}（与 v3 相同，共 330°） |")
b = R.get("beat_tool_clean", {})
c09s = "；".join(f"{r['frames']} 表 {r['expected']} → 测 {r['measured']}" for r in b.get("c09_runs", []))
L.append(f"| 9 | 拍数测量工具（新干净版） | {p(b) if b else '—'} | 全片 {g(b, 'runs_matching')}/{g(b, 'runs_total')} 段与律表一致，逐帧无离格变化 {g(b, 'per_frame_no_off_grid_change')}；"
         f"**C09 四次顿帧能测出来={g(b, 'c09_hitstops_measured')}**（{c09s}）。不一致的段见 `beat_report_v41.json`：主要是工具只读主角那一列拍数，"
         f"而画面里 MUTE 按自己的拍数（beat_enemy 列）换画、头发一拍二二次运动、移动镜头被对比法读成 1 |")
cv = R.get("coverage", {})
low = {k: x2.get("frames_below_10pct", [])[:5] for k, x2 in cv.get("cuts", {}).items() if x2.get("frames_below_10pct") and not x2.get("exempt")}
ex1 = "；".join(f"{f} 帧：{why}" for x2 in cv.get("cuts", {}).values() for f, why in (x2.get("exempt_frames") or {}).items())
L.append(f"| 10 | 构图 ≥10%（豁免 C05、C07、A01、B10；单帧例外见右；判定：除豁免外全过） | {p(cv)} | " + "；".join(f"{k} {x2.get('min_pct')}%" + ("(豁免)" if x2.get("exempt") else "") for k, x2 in cv.get("cuts", {}).items()) + f"。低于 10%：{low or '无'}。单帧例外：{ex1 or '无'} |")
a = R.get("audio", {})
L.append(f"| 11 | 声音同步 | {p(a)} | 见下方 v4.1 声音（v4 的程序合成音轨已按 v4.1 删除，改为实录素材按动画实测帧对齐） |")
cl = R.get("clean", {})
L.append(f"| 12 | 干净版 | {p(cl)} | 材质最大饱和度 {g(cl, 'max_material_saturation')}；C11 冲击帧在干净版=前一帧 {g(cl, 'impact_frames_equal_f420')}；文字卡黑 {g(cl, 'card_frames_black')}；B07 品红反色只在审片版 {g(cl, 'b07_impact_review_only')} |")
L.append("")

am = R.get("audio_mp4", {})
if am.get("items"):
    it, sl = am["items"], am.get("silences", {})
    L += ["### 成品审片版音轨（previs_review_75s.mp4 解码后实测；电平基准见 audio/README.md）", "",
          "| # | 项目 | 结果 | 实测 |", "|---|---|---|---|",
          f"| 1 | 四段静音 < −60 dBFS，1140–1163 静音 | {'✅ 通过' if it.get('1_silences') else '❌ 未通过'} | " + "；".join(f"{k} {v['peak_dbfs']} dBFS" for k, v in sl.items()) + " |",
          f"| 2a | C13 起音误差 ≤ 10 ms | {'✅ 通过' if it.get('2_c13_onset_within_10ms') else '❌ 未通过'} | {am['c13_onset']['error_ms']} ms |",
          f"| 2b | C13 1608 之前：混音 wav 0 个样本，解码后的 AAC ≤ −60 dBFS | {'✅ 通过' if it.get('2_c13_mix_no_sample_before_1608') and it.get('2_c13_aac_before_1608_below_minus60') else '❌ 未通过'} | 混音 wav：{am['c13_before_1608'].get('mix_wav_nonzero_samples')} 个；AAC 解码后每声道 {am['c13_before_1608'].get('nonzero_samples_per_channel')} 个非零样本（编码 pre-echo，从 {am['c13_before_1608'].get('nonzero_after_s')} s 起），最大 {am['c13_before_1608'].get('max_dbfs')} dBFS。判定按主窗口改后的定义（第一版要求解码后也 0 个，AAC 做不到） |",
          f"| 3 | 1116–1140 风声 RMS ≥ −50 dBFS | {'✅ 通过' if it.get('3_wind_audible') else '❌ 未通过'} | {am['wind_1116_1140_rms_dbfs']} dBFS |",
          f"| 4 | 只剩心跳的区间 RMS ≥ −50 dBFS | {'✅ 通过' if it.get('4_heart_audible') else '❌ 未通过'} | A06 300–360：{am['heart_only_rms_dbfs']['A06_300_360']} dBFS；B10 730–790：{am['heart_only_rms_dbfs']['B10_730_790']} dBFS |",
          f"| 5 | 最高峰值 −1.0 ±0.1 dBFS | {'✅ 通过' if it.get('5_peak') else '❌ 未通过'} | {am['peak_dbfs']} dBFS（处决段 30 s 版 {am['finisher_30s']['peak_dbfs']}） |",
          f"| 6 | 整轨响度 | — | {am['integrated_lufs']} LUFS（处决段 30 s 版 {am['finisher_30s']['integrated_lufs']} LUFS） |", ""]

# ------------------------------------------------------------------ v4.1
v41 = R.get("v41", {})
L += ["拍数工具（第 9 项）这一轮的修改（主窗口意见 5）：C09 1396–1404（第 2 次顿帧后）测成 3 拍，是工具读错，动画是逐帧动的。"
      "证据（v4.2b 工程逐帧实测，1396 → 1404）：骨盆每帧位移 36、2、1008、785、40、26、5、20、38 mm，身体矩阵逐帧最大变化 "
      "1.655、0.069、3.174、1.950、1.682、0.101、0.769、1.136、1.823，没有一帧不动。原来的判据只比较“换画帧”和“停格帧”两组的中位数"
      "（相差 25 % 就判 2 拍 / 3 拍），冲刺那两帧一下移动约 1 m，旁边几帧只有几毫米，就被读成每 3 帧一换。"
      "新判据另加一条：每组 2 帧或 3 帧里，第一帧必须是这一组变化最大的帧，至少 76 % 的组做到才判 2 拍 / 3 拍"
      "（`tools/beat_measure.py` 的 CONSIST）。在已知答案的段上：C10（真 2 拍）0.77、C15（真 3 拍）0.92；"
      "误读的 B03 444–467 为 0.67，B04 492–509 为 0.67，B04 514–539 为 0.75，C09 1396–1404 为 0.67。"
      "C10 和 B04 514–539 只差 0.02，余量小，各段的数值都写在 `beat_report_v41.json` 的 groups 里。"
      "改后全片一致的段从 50/66 升到 54/66，C09 四次顿帧都能测出来。", "",
      "律表“1 拍内停”（主窗口意见 6，选项丁）：v4 律表里有几段写 1 拍、她的身体却停住。v4.1 时旧尾巴每帧都在晃，把它盖住了；"
      "尾巴改成跟随身体以后露了出来。尾巴还在动的帧，律表这一栏记成 1h（1 拍内停），并写原因；采样和动画仍按 1 拍，画面不变；"
      "拍数检查和拍数工具按停格判。逐帧证据（尾尖每帧位移）：" + "；".join(
          f"{x['frames'][0]}–{x['frames'][1]} {x['reason']}：{'、'.join(str(v) for v in x['tail_tip_mm_per_frame'])} mm"
          + ("" if x.get("pass") else "（有不到 1 mm 的帧 ❌）") for x in R.get("beats", {}).get("holds_in_1s", [])) + "。"
      "身体和尾巴都停了的帧（全身死帧）改成动态停顿（选项乙）：在停住的帧里骨盆平滑地沉 5 mm、胸口前倾 1.5°，逐帧都在动，衔接下一个动作。这些帧是 "
      + "、".join(f"{a}–{b}" if a != b else f"{a}" for a, b in R.get("beats", {}).get("moving_holds", [])) +
      "。B01 两段（等斧子横扫）原来打算记 1h，但这 18 帧里有 13 帧尾尖不到 1 mm（其中 10 帧为 0），在大远景里看不出在动，所以整段改成动态停顿。", "",
      "B03 补查（主窗口：站位改动后）：" + (lambda b: "；".join(
          f"{g} 帧接触点 {'看得见' if v['seen'] else '看不见 ❌'}（相机射线先打到 {v['first_hit_from_camera'] or '无遮挡'}，"
          f"接触点周围 {v['window_px']} px 里鞘 / 她 {v['scabbard_and_her_px']} px、MUTE {v['mute_px']} px），构图 {v['coverage_pct']} %"
          for g, v in b.get("taps", {}).items()) + "。她在 MUTE 的哪一边（B03 机位，骨盆）：" + "、".join(
          f"{g} {'左' if v['she_is'] == 'left' else '右'}" for g, v in b.get("sides", {}).items()) +
          f"；B02 / B03 / B04 同一边 = {b.get('same_side_B02_B03_B04')}。")(
          json.load(open(os.path.join(O, "b03_check.json"), encoding="utf-8")) if os.path.exists(os.path.join(O, "b03_check.json")) else {}), "",
      "MUTE 的手臂和斧子穿他自己（主窗口选甲：代理护甲的已知局限，标准是“B03 新动作不比原来明显多”）：" + (lambda a, b: (
          lambda sa, sb: f"改动的 444–473 帧，看得见的交线（相机先看到的穿插线）改前 v4.2a {sa[0]} 对 / {sa[1]} 帧次 / {sa[2]} 个点，"
          f"改后 {sb[0]} 对 / {sb[1]} 帧次 / {sb[2]} 个点；B03 全段（444–491）改前 {sa[3]} 帧次、改后 {sb[3]} 帧次。"
          "原来的举斧（双手和斧子过头）本来就穿过头盔和角、手臂穿过固定在肩上的大袖；新动作把举斧改成扛到右肩上方，剩下的主要是手臂穿大袖。"
          "每一对、每一帧见 `mute_check.json`（改后）和 `mute_check_v42a.json`（改前）；受影响的关键帧在 prompts 里注明按设定重绘护甲。")(
          *[(len(w), sum(len(x) for x in w.values()), sum(sum(x.values()) for x in w.values()), sum(len(x) for x in d.get("visible_seam_points", {}).values()))
            for d in (a, b) for w in [{k: {g: n for g, n in x.items() if 444 <= int(g) <= 473} for k, x in d.get("visible_seam_points", {}).items()
                                       if any(444 <= int(g) <= 473 for g in x)}]]))(
          *[json.load(open(os.path.join(O, f))) if os.path.exists(os.path.join(O, f)) else {} for f in ("mute_check_v42a.json", "mute_check.json")]), "",
      "这一轮验收回退的修正（主窗口意见 1–4）："
      "鞘尾点击（B03 手腕 456、膝 470，B16 斧柄 1038）的站位搜索改用验收的量法：鞘的网格离目标 0–10 mm、不压进去"
      "（采样算深度会漏掉很浅的重叠，扫描量到过 6.5 mm），离 MUTE 其他部位 ≥ 2 mm，刀和鞘不穿她自己的身体，站位不上拝殿中央台阶。"
      "结果：B03 手腕这一下站位绕目标转 70°、点在前臂 55 % 处，头偏开 30°（原来刀鞘从她头上扫过）；B03 膝这一下站位转 −100°；"
      "两次之间绕 MUTE 的弧线改走不经过台阶的一侧。棍子的逐帧转角求解（B03、B04 跑上斧柄，新加 B04 514–521 翻越开头）"
      "也排除穿她自己的角度，点击帧用同样的网格量法。"
      "B04 踩斧柄：右脚整段用同一个抬高量（各帧需要的最大值），不再在斧柄上滑。"
      "鞋底抬高只抬踩进地面的脚、踩进多深抬多少（空中的脚、本来在地面以上的脚不动）。"
      "内阵地板抬高的结束帧从 1256 挪到 1257（C05 的 3 拍格上）。", ""]
L += ["## 二、v4.1 第 8 节", "", "| 项目 | 结果 | 实测 |", "|---|---|---|"]
hl = v41.get("halo", {})
rings = "；".join(f"{r['ring']}（{'顺' if r['dir_seen_from_south'] == 'cw' else '逆'}时针）{r['half_speed_from']} 减半、{r['stopped_from']} 停、标记偏 {r['marker_deg_from_up_at_1308']}°" for r in hl.get("rings", []))
L.append(f"| 1 光环 | {p(hl)} | {rings}；亮度 L/R {g(hl, 'emission_L_R')}；右半碎 {g(hl, 'shatter_right')}、左半碎 {g(hl, 'shatter_left')}；落下的月牙 {g(hl, 'falling_crescents')} 片 |")
en = v41.get("enso", {})
L.append(f"| 2 円相 | {p(en)} | 弧长逐帧 {g(en, 'arc_deg_by_frame')}（单调={g(en, 'monotonic')}）；闭合帧 {g(en, 'closure_frame')}；鞘尾半径 {g(en, 'kojiri_radius_m')} m，笔画半径 {g(en, 'stroke_radius_m')} m；线宽 {g(en, 'width_first_last_m')} m 单调变细={g(en, 'width_monotonic_thinner')} |")
nn = v41.get("naijin", {})
bt = nn.get("build_table", {})
L.append(f"| 3 内陣 | {p(nn)} | " + "；".join(f"{k} {x2['measured']}（规格 {x2['spec']}）" for k, x2 in bt.items()) + f"；1308–1667 Δ=0 违规 {g(nn, 'delta0_1308_1667', 'n_violations')} |")
ea = v41.get("ears", {})
L.append(f"| 4 耳朵和尾巴 | {p(ea)} | " + "；".join(f"{k} 身体 {x2['body_first_change']}、耳朵 {x2['ear_first_change']}，领先 {x2['lead_frames']} 帧" for k, x2 in ea.get("lead", {}).items())
         + f"；C15 残心耳（{g(ea, 'zanshin_ear', 'ear')}）1680–1751 最大偏航误差 {g(ea, 'zanshin_ear', 'max_yaw_error_deg_1680_1751')}°，1752 后转回（与头朝向夹角 {g(ea, 'zanshin_ear', 'ear_vs_head_forward_after_deg')}°） |")
L.append(f"| 5 声音 | {p(a)} | cue 表 {g(a, 'cue_rows')} 行（控制行 {g(a, 'control_rows')}），能在 manifest 找到来源的 {g(a, 'rows_with_manifest_source')} 行，找不到的 {g(a, 'unmatched_rows')}；"
         f"{g(a, 'instances')} 个实例，{g(a, 'onsets_measured')} 个起音对齐的最大误差 {g(a, 'onset_max_error_ms')} ms；静音段 {json.dumps(g(a, 'silence'), ensure_ascii=False)}；"
         f"缺素材 {g(a, 'missing_sources')}；剪辑 {g(a, 'edits')}；代码里生成声音的写法：{g(a, 'generator_code_found') or '无'} |")
rp = R.get("repo", {})
L.append(f"| 6 仓库 | {p(rp) if rp else '—'} | temp_audio.wav 仍在 git={g(rp, 'temp_audio_wav_tracked')}；audio/raw 进 git 的文件 {g(rp, 'raw_audio_tracked')}；任何 .wav {g(rp, 'wav_tracked')}；>50 MB 文件 {g(rp, 'files_over_50MB')} |")
L.append("")
L.append("C13 技名卡：「刻止メ　内陣」（v4.2 定名）。")
L.append("")

# ------------------------------------------------------------------ de-AI checklist (design doc v2 section 9, v1 section 6)
da = R.get("deai", {})
L += ["## 三、去 AI 感清单（设计文档 v2 第 9 节；白模能测的部分）", "",
      "眼睑高度按几何实测：上眼睑盖住眼睛（深色眼区）从上往下的比例。规格：E0 45%（40–50%）、E7 53%（50–55%，比 E0 低）、E4 睁一半 50%、"
      "E6 全睁 15%、闭眼线 80%（落在眼睛下方 1/5）。", "", "| # | 项目 | 结果 | 实测 |", "|---|---|---|---|"]
e1 = da.get("item1_expression", {})
bad1 = [k for k, v in e1.get("cuts", {}).items() if not v["pass"]]
tr = e1.get("transitions", {})
L.append(f"| 1 | 表情阶梯（逐帧） | {p(e1)} | {len(e1.get('cuts', {}))} 个 cut 的基线全部对上表情级别（不符的 {bad1 or '无'}）；B07 挨打挤眼 {g(tr, 'B07_squeeze_606_623', 'min')}；"
         f"B14 眼睑 {g(tr, 'B14_rise_951_963', 'start')}→{g(tr, 'B14_rise_951_963', 'end')} 单调抬起；C04 {g(tr, 'C04_E6_to_E7', 'start')}→{g(tr, 'C04_E6_to_E7', 'end')}；"
         f"C16 {g(tr, 'C16_E8_closes', 'start')}→{g(tr, 'C16_E8_closes', 'end')} 闭上；B14 之前逐帧最大睁开量 {g(e1, 'max_opening_before_B14')}（遮盖最小 {g(e1, 'min_level_before_B14')}，不全睁={g(e1, 'never_fully_open_before_B14')}）；"
         f"B14 实测全睁帧 {g(tr, 'B14_fully_open', 'measured_frame')} = 心跳锚点 {g(tr, 'B14_fully_open', 'heartbeat_anchor')}（cue 名义 966）；眼睑在眼睛表面之前（最小间隙 {g(tr, 'lid_in_front_of_eye', 'min_gap_m')} m） |")
e2 = da.get("item2_blinks", {})
bl = "、".join(f"{x['cut']} {x['start']}–{x['end']}" for x in e2.get("blinks", []))
ev = "；".join(f"{x['cut']} {x['onset']} {'转头' if x['kind'] == 'head turn' else '转视线'}（眨完后 {x['frames_after_blink']} 帧）" for x in e2.get("acting_events", []))
L.append(f"| 2 | 先眨眼再转 | {p(e2)} | 眨眼 {len(e2.get('blinks', []))} 次：{bl}；A04 慢眨闭眼停 {g(e2, 'A04_slow_blink_closed_held_frames')} 帧；闭眼线 {g(e2, 'closed_line_levels')}；"
         f"转头/转视线 {len(e2.get('acting_events', []))} 次全部在眨眼之后：{ev}；不许眨眼的 cut 里眨眼 {len(e2.get('blinks_in_no_blink_cuts', []))} 次。豁免：B01（设计写明不眨）、B03/B04/B16/B17 动作中头随身体、B07–B12 E4、B14–C14 E6/E7、C16 E8 |")
e3 = da.get("item3_ears_lead", {})
L.append(f"| 3 | 耳朵、尾巴先动 2–4 帧 | {p(e3)} | " + "；".join(f"{k} 领先 {x2['lead_frames']} 帧" for k, x2 in (e3.get("lead") or {}).items()) + " |")
e4 = da.get("item4_no_sliding", {})
L.append(f"| 4 | 不滑动 | {p(e4)} | 白模的运动全部是 3D 的，后期只做整帧推拉摇和震屏；B17 斧头原画 {g(e4, 'B17_axe_drawings')} 张（含首张）；分层不平移的规则在 Step B 合成时检查 |")
e5 = da.get("item5_line_art", {})
L.append(f"| 5 | 规则纹样只出自 Blender 线稿 | {p(e5)} | 线稿层 {g(e5, 'line_pass_frames')} 张 / 原画帧 {g(e5, 'drawing_frames')} 帧，缺 {g(e5, 'missing') or '无'}；纹样几何都在：{g(e5, 'pattern_geometry')} |")
e6 = da.get("item6_gold", {})
e6t = da.get("item6_gold_tags", {})
L.append(f"| 6a | 金色标签 | {p(e6t)} | 白模材质上打了金色标签的只有 {g(e6t, 'tagged_materials')}；带这些材质的物体 {g(e6t, 'objects')} 个，全部是光环、光条灰尘、柱和门的金具、本坪鈴 |")
L.append(f"| 6b | 金色只在三处 | {p(e6)} | 白模没有颜色；光环、灰尘、金具各用独立材质 {g(e6, 'separate_materials')}，上色时可单独遮罩；每条提示词都写了金色规则={g(e6, 'prompt_rule')}；成图逐张检查留给 Step B |")
e7 = da.get("item7_sound_sources", {})
L.append(f"| 7 | 声音全部有来历 | {p(e7)} | 找不到来源的 cue {g(e7, 'unmatched_rows') or '无'}（详见二-5） |")
e8 = da.get("item8_silences", {})
L.append(f"| 8 | 静音段 < −60 dBFS | {p(e8)} | " + "；".join(f"{k} 峰值 {v['peak_dbfs']} dBFS" for k, v in (e8.get("windows") or {}).items()) + "（C05 在 1188–1303 这一段里） |")
c8 = da.get("v1_item8_cards_on_sound", {})
L.append(f"| v1-8 | 字卡卡在声音节点上 | {p(c8)} | " + "；".join(f"{k} 首帧 {v['first_frame']}，最近节点 {v['nearest_cue']}" for k, v in (c8.get("cards") or {}).items()) + " |")
L.append("")
L.append("v1 第 6 节其余各条：2 空间（同一个 3D 布局、共用机位和光向，见 space）、3 拍数（见 beats 和拍数工具）、4 快动作（冲击帧 606/607/1038 和处决段、拖影 afterimages.json、17 个视频 cut）、"
         "6 特效（全部用 Blender 渲染层，见分层）、9 声音先行（MUTE 无声，见静音段）在白模里已经满足；1 设定图比色 ΔE、5 两阶硬影、7 摄影处理、10 逐帧 QA、11 克制要等 Step B 成图。")
L.append("")

# ------------------------------------------------------------------ brief v1 section 2: tutorial conclusions
tu = R.get("tutorial", {})
L += ["## 四、教程结论（brief v1 第 2 节：ADK、FRAN-LOCK、擎苍与爱、ZeteroGeneouZ、云途归痕）", "",
      "B 站视频页在这里打不开（403/412），没有绕过；按 brief v1 第 2 节记下的结论逐条做。", "",
      "| # | 要求 | 结果 | 实测 |", "|---|---|---|---|"]
t1 = tu.get("t1_division", {})
L.append(f"| 1 | 3D 管空间，2D 管好看 | {p(t1)} | 镜头只在白模里（提示词无镜头词={g(t1, 'camera_only_in_previs')}）；特效全部是 Blender 层={g(t1, 'fx_as_layers')}；白模不带颜色和质感（中性灰={g(t1, 'light_colour_in_prompts_not_previs')}），身份、质感、光色写在首帧提示词里 |")
t2 = tu.get("t2_lit_grey_model", {})
L.append(f"| 2 | 灰模在带光影的场景里 | {p(t2)} | {g(t2, 'frames_measured')} 张原画帧：主体（主角；B10 她的主观镜头和她不到 1 % 画面时取敌人）在 char 层的明暗跨度最小 {g(t2, 'min_subject_shading')}；关键帧里角色以外的场景亮度标准差最小 {g(t2, 'min_scene_std_keyframe')}；平涂帧 {len(g(t2, 'flat_frames', default=[]) or [])} 个；场景灯 {g(t2, 'scene_lights')}。第一版只量 char 层背景，内陣里那是领域的暗底，标了 {len(g(t2, 'first_version_flags_char_layer_background', default=[]) or [])} 帧，已改为量关键帧 |")
t3 = tu.get("t3_neutral_grey", {})
L.append(f"| 3 | 中性灰（饱和度 ≤ 0.3） | {p(t3)} | {g(t3, 'colours_checked')} 个材质颜色，最大饱和度 {g(t3, 'max_saturation')} |")
t4 = tu.get("t4_clean_version", {})
L.append(f"| 4 | 干净版无辅助线、文字、卡片 | {p(t4)} | 干净版逐帧就是渲染本身（时停段按规定降饱和）；字卡帧全黑={g(t4, 'card_frames_black')}；冲击帧只在审片版={g(t4, 'impact_frames_review_only')}；审片版和干净版分开出={g(t4, 'separate_files')} |")
t5 = tu.get("t5_puppets_coverage", {})
L.append(f"| 5 | 四肢分段完整、主体 ≥ 10% | {p(t5)} | 缺的四肢分段 {g(t5, 'limb_segments_missing') or '无'}；占比检查（A01/B10/C05 豁免）={g(t5, 'coverage_pass')} |")
t6 = tu.get("t6_one_action_per_generation", {})
L.append(f"| 6 | 每段 Seedance 只做一个动作 | {p(t6)} | {g(t6, 'video_cuts')} 个视频 cut 拆成 {g(t6, 'generations')} 段（计划 {g(t6, 'planned')}）；拆分：{g(t6, 'split')}；分段首尾帧都在原画清单里={g(t6, 'boundary_drawings_in_list')} |")
t7 = tu.get("t7_no_camera_words", {})
L.append(f"| 7 | 提示词不写镜头 | {p(t7)} | 删掉 {g(t7, 'removed')} 处镜头词（{g(t7, 'removed_by_word')}），剩 {g(t7, 'left')} 处；分镜只留在文件头给人看 |")
t8 = tu.get("t8_measured_beats", {})
L.append(f"| 8 | 拍数逐帧实测，写进律表和 QA | {p(t8)} | 拍数工具 {g(t8, 'runs_matching')}/{g(t8, 'runs_total')} 段一致；律表 {g(t8, 'sheet_frames_with_measured_beat')}/{g(t8, 'sheet_frames')} 帧写了实测拍数（beat_measured、beat_match 两列） |")
t9 = tu.get("t9_comp_layers", {})
L.append(f"| 9 | 合成分层备齐（ADK 摄影处理留给 Step B） | {p(t9)} | {g(t9, 'drawing_frames')} 个原画帧各有 char / fx / bg / 光影蒙版 shadow / 接触影 ao / 遮挡 id / depth / 线稿 line；"
         f"纹样线稿分组 {g(t9, 'pattern_line_layers')}（只在该组入画的帧出）；缺 {g(t9, 'missing') or '无'} |")
L.append("")
bt = R.get("beat_tool_clean", {})
runs = bt.get("runs", []) if isinstance(bt.get("runs"), list) else []
if runs:
    L += ["各 cut 实测拍数（拍数工具，干净版逐帧）：", "", "| cut | 帧 | 律表 | 实测 | 一致 |", "|---|---|---|---|---|"]
    for r in runs:
        L.append(f"| {r['cut']} | {r['frames']} | {r['expected']} | {r['measured']} | {'是' if r['match'] else '否'} |")
    L.append("")

# ------------------------------------------------------------------ v3 / wrap-up items kept
L += ["## 五、沿用的 v2 / v3 / 收尾检查（处决段局部帧；clip_blade_scabbard 为全片 0–1799）", "", "| 项目 | 结果 |", "|---|---|"]
for k in ("beats", "lights", "time_stop", "halo_spin", "space", "dimension", "cut", "v3_1_velocity", "v3_2_mote_arc", "v3_3_mirror",
          "v3_4_halo_emit_shatter", "v3_5_mote_identity", "v3_6_enemy_stages", "v3_7_hitstop", "v3_8_shake", "v3_9_hip_lead",
          "v3_10_overlap", "v3_12_length_cuts", "G7_frames_578_602", "clip_blade_scabbard", "c15_scabbard", "c07_silhouette",
          "keyframe_layers", "seedance_refs"):
    if k in R:
        L.append(f"| {k} | {p(R[k])} |")
L.append("")
cb = R.get("clip_blade_scabbard", {})
L.append(f"刀身 / 鞘穿模（全片 75 秒，{g(cb, 'frames_checked')} 帧，左手和拇指握鞘除外）：处决段 {g(cb, 'pairs_finisher_global') or '无'}；序和破 {g(cb, 'pairs_acts_1_2_global') or '无'}。")
L.append("")
ik = R.get("ik_residuals", {})
L.append(f"IK 残差（作者信息）：手臂最大够不到 {g(ik, 'max_hero_arm_reach_shortfall_m')} m，腿 {g(ik, 'max_leg_shortfall_m')} m。")
open(os.path.join(O, "checks.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("checks.md written")
