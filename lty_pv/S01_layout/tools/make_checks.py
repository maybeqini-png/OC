"""Annotated verification sheets + masks for S01 (writes 04_checks/*, 03_renders/S01_mask_*, S01_lineart)."""
import sys, json, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, 'tools'); from read_pass import read_id, read_depth
F = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
def font(s): return ImageFont.truetype(F, s)
P = json.load(open('tools/params.json')); AL = json.load(open('04_checks/plate_alignment.json'))
lines = open('04_checks/S01_camera_checks.txt').read().strip().split('\n')
CL = json.loads(lines[0].split(':', 1)[1]); GL = json.loads(lines[1]); CO = json.loads(lines[2])
OR, BL, GR, RD, YE, WH = (255, 140, 0), (40, 110, 255), (40, 200, 90), (230, 40, 40), (250, 210, 0), (255, 255, 255)
def label(d, xy, text, size=26, fill=WH, bg=(0, 0, 0, 170)):
    f = font(size); x, y = xy; b = d.textbbox((x, y), text, font=f)
    d.rectangle((b[0] - 6, b[1] - 4, b[2] + 6, b[3] + 4), fill=bg); d.text((x, y), text, font=f, fill=fill)
def header(img, title, sub):
    W = img.width; H = 110; out = Image.new('RGB', (W, img.height + H), (24, 24, 28)); out.paste(img, (0, H))
    d = ImageDraw.Draw(out); d.text((24, 14), title, font=font(40), fill=WH); d.text((24, 64), sub, font=font(24), fill=(200, 200, 200)); return out

# ---------------- C1 plate: white model edges on the approved plate + feet inset
plate = cv2.imread('01_plate_analysis/approved_rain_street_bg.png'); wm = cv2.imread('03_renders/plate_whitemodel.png')
ids = read_id('03_renders/plate_id.png')
edge = np.zeros(ids.shape, bool)
edge[:-1] |= ids[:-1] != ids[1:]; edge[:, :-1] |= ids[:, :-1] != ids[:, 1:]
ov = plate.copy(); ov[edge] = (60, 60, 255)
char = np.isin(ids, [20, 21, 22, 23, 24, 25, 30, 31, 32, 33])
ov[char] = (0.45 * ov[char] + 0.55 * np.array([255, 255, 255])).astype(np.uint8)
img = Image.fromarray(cv2.cvtColor(ov, cv2.COLOR_BGR2RGB)); d = ImageDraw.Draw(img, 'RGBA')
ys, xs = np.where(np.isin(ids, [20, 24, 25]) | (ids == 21)); cx = int(np.median(xs)); yb = AL['char_lowest_row_px']
box = (cx - 70, yb - 55, cx + 70, yb + 35)
ins = img.crop(box).resize((420, 270), Image.NEAREST); img.paste(ins, (1536 - 440, 864 - 290)); d.rectangle((1536 - 440, 864 - 290, 1536 - 20, 864 - 20), outline=YE, width=3)
d.rectangle(box, outline=YE, width=2)
label(d, (1536 - 436, 864 - 330), '放大：鞋底正下方 = 车道沥青（ID 1）', 20, YE)
d.rectangle((146, 607, 338, 701), outline=(0, 220, 255), width=2)
label(d, (20, 20), f"白线中心对位：平均 {AL['white_line_centre_err_mean_px']:+.1f}px，最大 {AL['white_line_centre_err_max_px']:.1f}px（{AL['columns_checked']} 列）", 22)
label(d, (20, 56), f"远侧路缘：{min(AL['far_curb_err_px']):+.0f}～{max(AL['far_curb_err_px']):+.0f}px；墙柱中心：渲染 {AL['post_centres_render_px']}", 22)
label(d, (20, 92), "墙柱实测 [136, 496, 791, 993, 1141, 1336, 1495]；红线 = 白模物体边界；青框 = 你圈出的路面", 22)
fy = CL['feet_Y_range']; wl = P['street']['white_line_Y']
label(d, (20, 128), f"双脚在车道上：鞋尖距白线外缘 {fy[0] - wl[1]:.2f} m，距远侧路缘 {P['street']['far_curb_face_Y'] - fy[1]:.1f} m；身体与道路正交", 22)
header(img, 'C1 背景机位白模对位检查（CAM_PLATE，37.5mm 等效，机位高 1.05m）',
       '定稿湿街底图未改动，只叠加白模边界；人物（白色）为 156cm 白模人偶，站在车道湿沥青上').save('04_checks/C1_plate_layout_check.png')

# ---------------- S01 masks / line art
sid = read_id('03_renders/S01_id.png'); sid_nu = read_id('03_renders/S01_id_no_umbrella.png'); dep = read_depth('03_renders/S01_depth.png')
nrm = cv2.imread('03_renders/S01_normal.png', cv2.IMREAD_UNCHANGED).astype(np.float64) / 65535.0
charm = np.isin(sid_nu, [20, 21, 22, 23, 24, 25]); umbm = np.isin(sid, [30, 31, 32, 33])
umb_front_of_char = umbm & charm
cv2.imwrite('03_renders/S01_mask_character.png', (charm * 255).astype(np.uint8))
cv2.imwrite('03_renders/S01_mask_umbrella_visible.png', (umbm * 255).astype(np.uint8))
cv2.imwrite('03_renders/S01_mask_umbrella_over_character.png', (umb_front_of_char * 255).astype(np.uint8))
e = np.zeros(sid.shape, bool)
e[:-1] |= sid[:-1] != sid[1:]; e[:, :-1] |= sid[:, :-1] != sid[:, 1:]
dz = np.abs(np.diff(dep, axis=0, append=dep[-1:])) + np.abs(np.diff(dep, axis=1, append=dep[:, -1:]))
e |= dz > 0.04 * np.maximum(dep, 1)
nn = nrm[..., :3]; dn = np.linalg.norm(np.diff(nn, axis=0, append=nn[-1:]), axis=2) + np.linalg.norm(np.diff(nn, axis=1, append=nn[:, -1:]), axis=2)
e |= dn > 0.25
la = np.where(e, 0, 255).astype(np.uint8); cv2.imwrite('03_renders/S01_lineart.png', cv2.erode(la, np.ones((2, 2), np.uint8)))

# ---------------- C2 S01 framing
base = Image.open('03_renders/S01_base_whitemodel.png').convert('RGB'); W, H = base.size
tint = np.array(base).astype(np.float64)
face = sid == 25; tint[face] = 0.5 * tint[face] + 0.5 * np.array(GR)
tint[umb_front_of_char & (sid_nu == 25)] = RD
img = Image.fromarray(tint.astype(np.uint8)); d = ImageDraw.Draw(img, 'RGBA')
for k in (1, 2):
    d.line([(W * k / 3, 0), (W * k / 3, H)], fill=(255, 255, 255, 90), width=2); d.line([(0, H * k / 3), (W, H * k / 3)], fill=(255, 255, 255, 90), width=2)
def hline(pct, col, text, x=1300):
    y = H * pct / 100; d.line([(0, y), (W, y)], fill=col + (255,), width=3); label(d, (x, y + 6), text, 24, col)
d.line([(W * CO['head_x_pct'] / 100, 0), (W * CO['head_x_pct'] / 100, H)], fill=OR + (255,), width=3)
label(d, (W * CO['head_x_pct'] / 100 + 10, 230), f"头部中轴 X={CO['head_x_pct']:.0f}%", 24, OR)
hline(CO['umbrella_top_from_top_pct'], YE, f"伞顶 {CO['umbrella_top_from_top_pct']:.0f}%（留边）")
hline(CO['loops_top_from_top_pct'], (180, 120, 255), f"发环顶 {CO['loops_top_from_top_pct']:.0f}%；前伞沿高出 {CO['front_rim_lowest_over_loops_pct']:.0f}% 画高")
hline(CO['horizon_from_top_pct'], BL, f"视平线 {CO['horizon_from_top_pct']:.0f}%（机位高 1.30m < 她的眼高 1.39m）")
n_face = int(face.sum()); n_hit = int((umb_front_of_char & (sid_nu == 25)).sum())
label(d, (24, H - 150), f"脸部（绿）可见 {n_face} px，被伞杆/伞骨/伞沿遮挡 {n_hit} px", 24, GR)
label(d, (24, H - 112), f"伞杆在画面中倾角 {CO['shaft_lean_deg']:+.1f}°（负 = 顶端偏左），从右颊外侧穿出画面下缘；握点在画外", 24)
label(d, (24, H - 74), f"80mm，距头部 {CO['dist_to_head_m']:.2f}m，仰 {CO['pitch_deg']:.1f}°；画框下缘≈人物处 {CO['frame_bottom_z_at_char']:.2f}m（胸下），上缘 {CO['frame_top_z_at_char']:.2f}m", 24)
header(img, 'C2 S01 修正机位：头肩＋伞顶构图检查（CAM_S01）',
       f"3D 间隙：伞面—发环 {CL['canopy_to_loops'] * 100:.0f}cm，伞骨/撑杆—发环 {min(CL['ribs_to_loops'], CL['stretchers_to_loops']) * 100:.0f}cm，伞杆—头发 {CL['shaft_to_hair'] * 100:.0f}cm，伞杆—耳机 {CL['shaft_to_headset'] * 100:.0f}cm").save('04_checks/C2_S01_framing_check.png')

# ---------------- C3 Gemini literal vs corrected
g = Image.open('03_renders/S01_gemini_literal_whitemodel.png').convert('RGB').resize((960, 540)); c = Image.open('03_renders/S01_base_whitemodel.png').convert('RGB').resize((960, 540))
img = Image.new('RGB', (1940, 860), (24, 24, 28)); img.paste(g, (0, 120)); img.paste(c, (980, 120)); d = ImageDraw.Draw(img)
d.text((20, 20), 'C3 Gemini 原参数（左） vs 修正机位（右），同一空间、同一人偶', font=font(36), fill=WH)
d.text((20, 70), '左：80mm、距 3.0m、仰 6.5°、机位 1.30m　右：80mm、距 3.40m、仰 3.1°、机位 1.30m', font=font(24), fill=(200, 200, 200))
tl = [f"画框在人物处只有 {GL['vertical_span_at_char_m']:.2f}m 高：下缘 {GL['frame_bottom_z_at_char']:.2f}m（锁骨），装不下“胸下至伞顶”",
      f"视平线落在画面 {GL['horizon_from_top_pct']:.0f}% 处（分镜要求 32–36%，与仰拍矛盾）", f"伞顶在 {GL['umbrella_top_from_top_pct']:.0f}%，头顶空白偏大"]
tr = [f"画框高 {CO['vertical_span_at_char_m']:.2f}m：下缘 {CO['frame_bottom_z_at_char']:.2f}m（胸下），上缘含伞顶 {CO['umbrella_top_from_top_pct']:.0f}%",
      f"视平线 {CO['horizon_from_top_pct']:.0f}%：仰拍时视平线必然在画面中线以下", f"握伞手在画外，伞沿高出发环 {CO['front_rim_lowest_over_loops_pct']:.0f}% 画高"]
for i, t in enumerate(tl): d.text((20, 675 + i * 36), '• ' + t, font=font(22), fill=(255, 170, 170))
for i, t in enumerate(tr): d.text((1000, 675 + i * 36), '• ' + t, font=font(22), fill=(170, 255, 190))
img.save('04_checks/C3_gemini_literal_vs_corrected.png')

# ---------------- C4 extended canvas
ex = Image.open('03_renders/S01_extended_canvas_whitemodel.png').convert('RGB'); d = ImageDraw.Draw(ex, 'RGBA')
EW, EH = ex.size; sw = EW * 36 / 54; sh = sw * 1080 / 1920; cy = EH / 2 - (0.1667 * 54) * (EW / 54); x0 = EW / 2 - sw / 2; y0 = cy - sh / 2
d.rectangle((x0, y0, x0 + sw, y0 + sh), outline=OR + (255,), width=6); label(d, (x0 + 12, y0 + sh + 12), 'S01 成片画框（握点在框外）', 34, OR)
label(d, (40, EH - 120), '扩展画布：同一机位、同一焦距，只放大传感器；用来确认右手、伞柄、伞杆连续且手腕方向成立', 30)
label(d, (40, EH - 70), f"握点高 {P['character']['grip_local'][2]:.2f}m（腰上），J 形柄朝外；握点到伞顶 {P['umbrella']['grip_to_apex']:.2f}m（70cm 骨大号透明伞）", 30)
ex = ex.resize((EW // 2, EH // 2))
header(ex, 'C4 扩展画布：握伞手与伞杆连续性', '分镜要求“画外握伞也要在扩展草图里画全右手和伞柄”').save('04_checks/C4_extended_canvas_grip.png')
print('checks written')
