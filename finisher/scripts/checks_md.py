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
    det = {"B01_axe_nose": f"{g(x, 'min_dist_m')} m @{g(x, 'frame')}", "B04_foot_on_haft": f"滑 {g(x, 'max_slide_m')} m，离柄 {g(x, 'max_gap_to_haft_m')} m",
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
L.append(f"| 10 | 构图 ≥10%（豁免 C05、C07、A01、B10） | {p(cv)} | " + "；".join(f"{k} {x2.get('min_pct')}%" + ("(豁免)" if x2.get("exempt") else "") for k, x2 in cv.get("cuts", {}).items()) + f"。低于 10%：{low or '无'} |")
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
L.append("C13 技名卡：**暂定「刻止メ　内陣」，等主理人选**（另一候选「刻止メ　御扉開キ」）。")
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
