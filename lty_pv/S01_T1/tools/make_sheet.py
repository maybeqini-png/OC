"""One check sheet (Chinese labels) from checks/*.png and t1_checks.json -> checks/T1_check_sheet.png"""
import json, cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = json.load(open('checks/t1_checks.json')); C = json.load(open('checks/composition.json'))
FT = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'; f1 = ImageFont.truetype(FT, 26); f2 = ImageFont.truetype(FT, 19)
W = 2400; sheet = Image.new('RGB', (W, 2350), (245, 245, 242)); d = ImageDraw.Draw(sheet)
def put(path, x, y, w, title):
    im = cv2.imread(path)[:, :, ::-1]; h = int(im.shape[0] * w / im.shape[1]); im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    sheet.paste(Image.fromarray(im), (x, y + 34)); d.text((x, y), title, font=f1, fill=(20, 20, 20)); return y + 34 + h
d.text((20, 10), 'S01 T1 白模合成样片 · 核查总图（数据：checks/t1_checks.json、composition.json、umbrella_search_plate.json）', font=f1, fill=(0, 0, 0))
y1 = put('checks/K1_sole_line.png', 20, 60, 760, 'K1 鞋底线 ×5（红：鞋底最低行；黄：脚下地面线）')
y2 = put('checks/K5_cut_head_overlay.png', 820, 60, 640, 'K5 S01 末帧 × S02 首帧 头部叠图 ×4')
y3 = put('checks/K8_phone_390w_x3_view.png', 1500, 60, 880, 'K8 手机尺寸 390×219（放大 3 倍显示）')
y = max(y1, y2, y3) + 20
row = []
for s in ('A_open', 'B'):
    for v in ('top', 'third', 'side'): row.append(cv2.resize(cv2.imread(f'checks/views/{s}_{v}.png'), (380, 285))[:, :, ::-1])
grid = np.vstack([np.hstack(row[:3]), np.hstack(row[3:])]); sheet.paste(Image.fromarray(grid), (20, y + 34))
d.text((20, y), 'K2 俯视 / 第三视角 / 左侧视（上：姿势 A；下：姿势 B，倾伞 10°、抬头 6°）', font=f1, fill=(20, 20, 20))
ty = y; tx = 1200
u = R['umbrella']; integ = R['integration']; so = R['soles']
lines = ['K3 伞–脸 / 伞–发环（每张姿势，实际渲染几何）',
         '姿势      伞面-发环  伞面-头发  伞杆-脸  伞杆-发环  脸上伞线px  脸上伞膜px  手可见px  手握柄']
for s, v in u.items():
    lines.append(f"{s:9s} {v['canopy_to_loops_cm']:6.1f}cm {v['canopy_to_hair_cm']:7.1f}cm {v['shaft_to_face_cm']:6.1f}cm {v['shaft_to_loops_cm']:7.1f}cm {v['umbrella_line_px_on_face']:8d} {v['umbrella_film_px_on_face']:9d} {v['hand_px_visible']:8d}   {'是' if v['hand_touches_handle'] else '否'}")
r30 = integ['F0030']
lines += ['', 'K4 她 vs 同深度背景（关雨合成帧 F0030 / F0100）',
          f"边缘 10–90%：她 {integ['F0030']['her_edge_10_90_px']:.2f}/{integ['F0100']['her_edge_10_90_px']:.2f} px，R01 {r30['plate_edge_10_90_px']:.2f} px → 更锐 {integ['F0030']['sharper_pct']}% / {integ['F0100']['sharper_pct']}%（限 20%）",
          f"亮部 p95：她 {r30['her_luma_p95']} / 背景 {r30['bg_luma_p95']} → {r30['brighter_pct_p95']}%   暗部 p5：她 {r30['her_luma_p5']} / 背景 {r30['bg_luma_p5']}（她不比背景深）",
          f"对比 p95-p5：{r30['contrast_pct']}%   饱和度 p95：{r30['sat_pct']}%   平均亮度：她 {r30['her_luma_mean']} / 背景 {r30['bg_luma_mean']}（+{round((r30['her_luma_mean']/r30['bg_luma_mean']-1)*100)}%，T04 浅色服装）",
          '', 'K6 倒影强度',
          f"R01 墙柱倒影 k = {R['reflection']['plate_post_k']}（中位 {R['reflection']['k_used']}）",
          f"她的倒影实测有效 k = {R['reflection']['effective_k']}",
          '', 'K7 鞋底 / 身高 / 接地',
          f"鞋底最低点 z = {so['per_state']['A_open']['min_z_m']} m；鞋底下 ID = {so['per_state']['A_open']['plate_id_under_soles']}（1 = 车道沥青）",
          f"亚像素：轮廓 50% 边 − 接地线 平均 {round(so['subpixel_edge_vs_ground_contact']['A_open']['mean_px1536']*1.25,2)} px（1080p，正值 = 压在地面线下）",
          f"7 张姿势之间脚部 alpha 最大变化 {so['feet_alpha_max_change_between_drawings']}；身高 1.56 m 模型误差 {so['height_err_pct']}%，1080p 高 {so['per_state']['A_open']['height_px1080']} px",
          f"鞋底投影 1080p ≈ ({round(332*1.25)}, {round(so['per_state']['A_open']['sole_row_proj']*1.25,1)})，目标 (415, 821)",
          '', 'K8 切点 / 底图 / 雨 / 手机',
          f"跨切点头部位移 {R['cut']['head_shift_pct_width']}% 画宽；头部（发+脸）高差 {R['cut']['head_size_diff_pct']}%",
          f"R01 区域帧间变化（8 位成片、关雨）：最大 {R['plate_static_8bit']['max_level_change']} 级，{R['plate_static_8bit']['max_pixels_changed_between_two_frames']} 像素",
          f"近层雨落在脸上的像素：{R['rain']['near_rain_px_on_face_max']}（抽 {R['rain']['sampled_frames']} 帧）；伞下雨滴按几何删除",
          f"手机 390×219：伞覆盖 {R['phone']['umbrella_px']} px，其中与底图差 >8 级的 {R['phone']['umbrella_px_differing_from_plate_by_8_levels']} px",
          '', 'K9 构图（姿势 A，1536 网格）',
          f"脸中心在画宽 {C['A_open']['face_x_pct']}%；脸右侧（视线方向）留空 {C['A_open']['space_right_of_face_pct']}%；人物高 {C['A_open']['figure_height_pct_frame']}% 画高",
          f"伞顶到画框顶 {C['A_open']['headroom_umbrella_pct']}% 画高；地平线 {C['A_open']['horizon_pct']}%（机高 1.05 m，眼高 1.39 m 在地平线上方）",
          '切线（<4 px 算相切）：' + '；'.join(f"{t['pair']} {t['distance_px1536']}px" for t in C['A_open']['tangents'])]
yy = ty + 34
for l in lines:
    bold = l.startswith('K'); d.text((tx, yy), l, font=f1 if bold else f2, fill=(0, 0, 0) if bold else (40, 40, 40)); yy += 34 if bold else 27
sheet = sheet.crop((0, 0, W, max(yy, y + 34 + grid.shape[0]) + 20)); sheet.save('checks/T1_check_sheet.png'); print(sheet.size)
