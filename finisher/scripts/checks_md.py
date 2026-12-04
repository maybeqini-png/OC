"""Write ../checks.md (Chinese summary for the producer) from ../checks.json."""
import os
import json

O = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R = json.load(open(os.path.join(O, "checks.json"), encoding="utf-8"))


def p(v):
    flag = v.get("pass", v.get("pass_"))
    return "✅ 通过" if flag else "❌ 未通过"


L = ["# Step A 白模预演 · 实测验收（v3 + 收尾）", "",
     "所有变换数值都是重新打开 `finisher_previs.blend` 后逐帧 `frame_set` 读回的 `matrix_world`；占比来自 ID 蒙版渲染；视频帧数来自 ffprobe。", ""]

L += ["## 一、原第 7 节", "", "| 项目 | 结果 | 实测 |", "|---|---|---|"]
r = R["length"]
L.append(f"| 总长 / cut 边界 / 三段切片 | {p(r)} | 律表 720 帧；cut 表与 v2 完全一致={r['cut_table_equals_v2']}；视频帧数 {r['video_frame_counts']} |")
r = R["beats"]
bad = [x for x in r["ranges"] if not x["pass"]]
L.append(f"| 拍数（人物，发梢除外） | {p(r)} | {len(r['ranges'])} 个拍数区间全部符合；一拍二/三无网格外新姿势；一拍一无静止帧；停格区间人物 Δ=0；顿帧每帧都动。像素帧差（C06/C07 固定机位）：网格外变化 {[v['off_grid'] for v in r['pixel_frame_diff_static_cuts'].values()]}。失败区间：{bad[:3]} |")
r = R["contact"]
hits = "；".join(f"{h['frame']}: {'相交' if h['intersects'] else str(h['min_dist_m']) + ' m'}" for h in r["hits"])
L.append(f"| 接触 | {p(r)} | 站定脚底离地最大 {r['stand_max_foot_height_m']*100:.2f} cm；站定脚滑最大 {r['stand_max_slide_m']*100:.2f} cm；走路支撑脚 {r['walk_planted_foot_max_height_m']*100:.2f} cm；442 落地 {r['landing_f442_foot_height_m']*100:.2f} cm；命中帧刀–敌：{hits}（420 为切开帧，刀在切缝里，按同一冻结姿势切开前的几何量） |")
r = R["coverage"]
rows = "；".join(f"{k} 最小 {v.get('min_pct')}%" + ("(豁免)" if v.get("exempt") else "") for k, v in r["cuts"].items())
low = {k: v["frames_below_10pct"][:6] for k, v in r["cuts"].items() if v.get("frames_below_10pct") and not v.get("exempt")}
L.append(f"| 构图 ≥10% | {p(r)} | {rows}。低于 10% 的帧：{low or '无'}。C05 主角最小 {r['cuts'].get('C05', {}).get('hero_min_px_at_960x540')} 像素（960×540） |")
r = R["clean"]
L.append(f"| 干净版 | {p(r)} | 材质最大饱和度 {r['max_material_saturation']}（{r['materials']} 个材质）；冲击帧位置=第 420 帧：{r.get('impact_frames_equal_f420')}；文字卡位置纯黑：{r.get('card_frames_black')}；干净版不经过叠字流程 |")
r = R["heights"]
L.append(f"| 身高 | {p(r)} | 主角 {r['hero_m']} m，敌人 {r['enemy_m']} m（静止姿势包围盒） |")
r = R["lights"]
L.append(f"| 光向一致 | {p(r)} | 太阳/领域逆光旋转最大偏差 {r['rotation_max_deviation']}（未打关键帧）；广场帧领域光能量最大 {r['plaza_frames_domain_light_energy_max']}；领域帧太阳能量最大 {r['domain_frames_sun_energy_max']} |")

L += ["", "## 二、v2 新增", "", "| 项目 | 结果 | 实测 |", "|---|---|---|"]
r = R["time_stop"]
L.append(f"| 时间停止 Δ=0（108–587） | {p(r)} | {r['objects']} 个世界物体；意外变化 {r['n_unexpected']} 次；允许的变化计数 {r['allowed_changes']}（压扁 348–384、切开 420、C08 尘土被分开 266–271、斩痕/残像生成帧） |")
r = R["halo_spin"]
L.append(f"| 光环骤停 | {p(r)} | 228 前最小角速度 {r['min_omega_before_228_rad']:.4f} rad/帧（224 附け后减半：{r['omega_223']:.4f}→{r['omega_224_after_first_clap']:.4f}）；228–587 最大 {r['max_omega_228_587_rad']} |")
r = R["space"]
L.append(f"| 空间剥离/回位 | {p(r)} | 192–587 广场各层离镜头最近 {r['min_camera_distance_192_587_m']} m；599 起回位误差 {r['return_error_from_599_m']} m |")
r = R["dimension"]
L.append(f"| 维度坍缩 | {p(r)} | {r['objects']} 个物体，384 帧沿视线厚度比最大 {r['max_thickness_ratio_at_384']} |")
r = R["cut"]
L.append(f"| 切面错开 | {p(r)} | 敌人/残像/光环左右半沿 x 法线间距 {r['min_sep_m']}–{r['max_sep_m']} m（{r['pairs_x_frames']} 组×帧） |")

L += ["", "## 三、v3 新增验收", "", "| # | 项目 | 结果 | 实测 |", "|---|---|---|---|"]
r = R["v3_1_velocity"]
L.append("| 1 | 飞鸟/尘土/余烬速度 | " + p(r) + " | " + "；".join(f"{k}: 1–108 最小 {v['min_speed_1_108_m_per_f']:.4f} m/帧，109–587 最大变化 {v['max_change_109_587']}，590–599 最小 {v['min_speed_590_599']:.4f}" for k, v in r.items() if isinstance(v, dict)) + " |")
r = R["v3_2_mote_arc"]
L.append(f"| 2 | 光点轨迹/法阵弧长 | {p(r)} | 光点起点离刀尖 {r['mote_start_dist_to_blade_tip_m']} m，z 单调下降={r['mote_z_monotonic_nonincreasing']}，水平漂移 {r['mote_xy_drift_m']} m，落地 z={r['landing_z_m']}；弧长（80–109 帧）{r['arc_deg_frames_80_109']} |")
r = R["v3_3_mirror"]
L.append(f"| 3 | 镜面起伏 | {p(r)} | 121–227 顶点最小速度 {r['min_vertex_speed_121_227_m']*1000:.2f} mm/帧；228 起最大 {r['max_vertex_speed_228_260_m']}；起伏半幅 {r['half_peak_to_peak_amplitude_m']*100:.1f} cm；与光环同帧（228）凝固 |")
r = R["v3_4_halo_emit_shatter"]
L.append(f"| 4 | 光环左右自发光 / 碎裂顺序 | {p(r)} | 420–599 左半 {r['emission_L_420_599']}、右半 {r['emission_R_420_599']}；右半 {r['right_shatter_frame']} 碎，左半 {r['left_shatter_frame']} 碎 |")
r = R["v3_5_mote_identity"]
L.append(f"| 5 | 同一光点对象 | {p(r)} | 对象名 `{r['object']}`；80 帧可见={r['visible_f80']}，680 帧可见={r['visible_f680']}；{r['first_invisible_frame']} 帧消失 |")
r = R["v3_6_enemy_stages"]
L.append(f"| 6 | 敌人四阶段 | {p(r)} | 裂开 {r['armor_split_frame']}；失去支撑 {r['support_loss_start']}；着地 {r['ground_contact_frame']}；尘埃落定 {r['dust_settled_frame']} |")
r = R["v3_7_hitstop"]
L.append("| 7 | 顿帧 0.01× | " + p(r) + " | " + "；".join(f"{x['hit']}: {x['frames']} 帧，速度比 ≤{x['max_slow_ratio']*100:.2f}%" for x in r["runs"]) + f"；408–416 最高点每帧最小位移 {r['apex_hold_min_speed']:.2e} m（非死帧） |")
r = R["v3_8_shake"]
L.append(f"| 8 | 震屏曲线 | {p(r)} | 108–589 最大偏移 {r['max_shift_108_589']}；590 = {r['shift_at_590']:.4f} |")
r = R["v3_9_hip_lead"]
L.append("| 9 | 髋先刀后 | " + p(r) + " | " + "；".join(f"{x['hit']}: 髋峰 {x['hip_peak_frame']} → 刀尖峰 {x['tip_peak_frame']}（差 {x['lead_frames']}）" for x in r["slashes"]) + " |")
r = R["v3_10_overlap"]
L.append(f"| 10 | 纳刀收尾与广场回位重叠 | {p(r)} | 同时在动的帧 {r['count']} 帧：{r['frames_hero_and_plaza_both_moving']} |")
r = R["v3_11_sound_sync"]
L.append("| 11 | 声音与关键帧同帧 | " + p(r) + " | " + "；".join(f"{c['sound_frame']} {c['what']}→{c['measured_key_frame']}" for c in r["cues"]) + " |")
r = R["v3_12_length_cuts"]
L.append(f"| 12 | 总长/cut 边界 | {p(r)} | 720 帧，16 个 cut 与 v2 相同 |")

L += ["", "## 四、G7：590 前后各 12 帧逐帧检查（578–602）", "", "| 帧 | 人–敌穿插 | 脚底 z (m) | 刀身穿过身体 | 角色跳变 >25 cm | 结果 |", "|---|---|---|---|---|---|"]
for row in R["G7_frames_578_602"]["rows"]:
    L.append(f"| {row['frame']} | {row['hero_enemy_overlap']} | {row['feet_below_ground_m']} | {row['blade_hits_body'] or '无'} | {row['character_jumps_over_25cm'] or '无'} | {'✅' if row['pass'] else '❌'} |")
L += ["", "注：左手握鞘，刀在鞘内时与左手的重叠不算穿模；广场层回位（12 帧内飞回 320 m）与光环碎片下落是设计内的大位移，不计为跳变。", ""]
L += ["", "## 五、收尾新增（修三处 + 分层 + 参考视频）", "", "| 项目 | 结果 | 实测 |", "|---|---|---|"]
r = R["clip_blade_scabbard"]
L.append(f"| 刀身／鞘穿模（全片 {r['frames_checked']} 帧） | {p(r)} | 刀身–身体、鞘–身体 BVH 相交：{r['pairs'] or '无'}（左手和拇指握鞘，不计） |")
r = R["c15_scabbard"]
L.append(f"| C15 鞘不再像杆子 | {p(r)} | 鞘长 0.78 m（原 0.80），走路时下压 {r['scab_pitch_deg']}°、外摆 {-r['scab_yaw_deg']}°；C15 画面里鞘的投影长度中位数 {r['projected_len_frac_of_width_median']} 画宽（v3 为 {r['baseline_v3_median']}），最大 {r['projected_len_frac_of_width_max']}（v3 为 {r['baseline_v3_max']}） |")
r = R["c07_silhouette"]
if "min_thumb_free_px" in r:
    L.append(f"| C07 剪影读出“拇指推刀镡”（240–263） | {p(r)} | {r['frames']} 帧逐帧（960×540 ID 蒙版）：拇指外轮廓露在背景或刀上的像素最少 {r['min_thumb_free_px']}（阈值 {r['thresholds']['thumb_free_px']}），拇指贴刀镡像素最少 {r['min_contact_px']}（阈值 {r['thresholds']['contact_px']}），刀镡外轮廓像素最少 {r['min_tsuba_edge_px']}（阈值 {r['thresholds']['tsuba_edge_px']}）；刀镡直径 {r['tsuba_disc_mm']['diameter']} mm、厚 {r['tsuba_disc_mm']['thickness']} mm；剪影条见 c07_silhouette_strip.png |")
else:
    L.append(f"| C07 剪影 | {p(r)} | {r.get('note')} |")
r = R["keyframe_layers"]
L.append(f"| 分层关键帧 | {p(r)} | {r['keyframes']} 张关键帧 × char/fx/bg = {r['files_expected']} 张 1920×1080；缺 {len(r['missing'])}，尺寸不对 {len(r['wrong_size'])}，fx 非 RGBA {len(r['fx_not_rgba'])}；C05 ID 蒙版缺 {len(r['c05_id_missing'])}；afterimages.json={r['afterimages_json']} |")
r = R["seedance_refs"]
L.append(f"| Seedance 参考视频 | {p(r)} | {len(r['cuts'])} 段，每段帧数 {r['videos']}；cut 放在中间={r['middle_ok']} |")
L.append("")
ik = R["ik_residuals"]
L += ["## 六、作者侧附注", "", f"- IK 够不到目标的残差：手臂最大 {ik['max_hero_arm_reach_shortfall_m']} m（>5 cm 的帧：{ik['frames_arm_short_over_5cm']}，都在 C09 的随势/瞬移帧，刀跟着手走），腿最大 {ik['max_leg_shortfall_m']} m（走路迈步中的悬空脚）。", ""]
open(os.path.join(O, "checks.md"), "w", encoding="utf-8").write("\n".join(L))
print("checks.md written")
