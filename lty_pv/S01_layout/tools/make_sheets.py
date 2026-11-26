"""ADK-style layout map (step 1) and art setting sheet (step 3) for S01, from the renders + params."""
import json, math, numpy as np
from PIL import Image, ImageDraw, ImageFont
F = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
fn = lambda s: ImageFont.truetype(F, s)
P = json.load(open('tools/params.json')); S = P['street']; C = P['character']; CAM = P['shot_cameras']
WH, YE, OR, BL, RD, CY = (255, 255, 255), (250, 210, 0), (255, 140, 0), (60, 120, 255), (230, 50, 50), (40, 200, 230)
def lab(d, xy, t, s=24, col=WH):
    b = d.textbbox(xy, t, font=fn(s)); d.rectangle((b[0] - 5, b[1] - 3, b[2] + 5, b[3] + 3), fill=(0, 0, 0, 170)); d.text(xy, t, font=fn(s), fill=col)

# ---------------- L1 layout map from the orthographic top render (100 px per metre, centre 2.6, 6.2)
top = Image.open('03_renders/layout_top.png').convert('RGB'); Wt, Ht = top.size
sc = Wt / 16.0; cx, cy = 2.6, 6.2
def px(X, Y): return (Wt / 2 + (X - cx) * sc, Ht / 2 - (Y - cy) * sc)
d = ImageDraw.Draw(top, 'RGBA')
fx, fy = C['feet_XY']
for y, t in ((S['near_curb_face_Y'], '近侧路缘（高 5cm）'), (S['white_line_Y'][1], '白线（宽 0.15m）'), (S['far_curb_face_Y'], '远侧路缘')):
    x0, y0 = px(-5.2, y); lab(d, (x0 + 10, y0 - 34), t, 22)
lab(d, px(-5.0, 2.6), '近侧人行道（1.25m 方砖）', 22); lab(d, (1040, 118), '↑ 远侧人行道 0.66m + 砌块墙 0.62m + 墙柱', 22); lab(d, px(-5.0, 9.6), '车道（湿沥青）', 26, YE)
# dimension lines across the road at her X
def dim(y0, y1, x, text, col=YE):
    a, b = px(x, y0), px(x, y1); d.line([a, b], fill=col, width=4)
    for p in (a, b): d.line([(p[0] - 12, p[1]), (p[0] + 12, p[1])], fill=col, width=4)
    lab(d, ((a[0] + b[0]) / 2 + 14, (a[1] + b[1]) / 2 - 14), text, 22, col)
dim(S['white_line_Y'][1], fy - 0.155, fx + 0.9, f"{fy - 0.155 - S['white_line_Y'][1]:.1f} m（鞋尖→白线外缘）")
dim(fy + 0.065, S['far_curb_face_Y'], fx + 0.9, f"{S['far_curb_face_Y'] - fy - 0.065:.1f} m（脚跟→远侧路缘）")
dim(S['near_curb_face_Y'], S['far_curb_face_Y'], fx + 3.6, f"路宽 {S['far_curb_face_Y'] - S['near_curb_face_Y']:.2f} m", WH)
lab(d, (px(fx, fy)[0] + 30, px(fx, fy)[1] + 10), '洛天依（156cm 白模）', 24, CY)
lab(d, (px(fx, fy)[0] + 30, px(fx, fy)[1] + 44), '身体与路正交，头转向街道深处（+X）', 20, CY)
for name, col, t in (('CAM_PLATE', BL, '背景机位：37.5mm，高 1.05m'), ('CAM_S01', OR, 'S01 机位：80mm，高 1.30m，距头 3.75m'), ('CAM_S01_GEMINI_LITERAL', RD, 'Gemini 原参数：80mm，3.0m')):
    loc = (0.0, 0.0) if name == 'CAM_PLATE' else tuple(CAM[name]['loc'][:2])
    p = px(*loc); lab(d, (p[0] + 18, p[1] - 12 + (34 if name == 'CAM_S01' else 0)), t, 20, col)
lab(d, (24, 20), 'L1 S01 布局图（俯视，正交，1 格 = 1.25m 方砖）', 34)
lab(d, (24, 70), '尺寸均来自对定稿底图的透视解算；+X（向右）= 底图右侧灭点方向', 22)
top.save('04_checks/L1_layout_map_top.png')

# ---------------- L2 third-person view with labels
tp = Image.open('03_renders/layout_third_person.png').convert('RGB'); d = ImageDraw.Draw(tp, 'RGBA')
lab(d, (24, 20), 'L2 第三视角：两台机位与人物的空间关系', 34)
lab(d, (24, 70), '蓝 = 背景机位（定稿底图）  橙 = S01 修正机位  红 = Gemini 原参数  青 = 身体朝向/道路方向  黄 = 视线', 22)
tp.save('04_checks/L2_third_person.png')

# ---------------- art setting sheet (ADK: model -> 美术设定图), palette sampled from the approved plate and T04
plate = Image.open('01_plate_analysis/approved_rain_street_bg.png').convert('RGB'); t04 = Image.open('01_plate_analysis/turnaround_latest.png').convert('RGB')
def samp(im, x, y, r=4):
    a = np.array(im.crop((x - r, y - r, x + r, y + r))).reshape(-1, 3); return tuple(int(v) for v in np.median(a, 0))
pal_bg = [('阴天天空', samp(plate, 900, 40)), ('房屋外墙', samp(plate, 500, 250)), ('屋瓦', samp(plate, 600, 140)), ('窗玻璃', samp(plate, 250, 380)),
          ('砌块墙', samp(plate, 300, 530)), ('树叶', samp(plate, 1120, 190)), ('绿篱', samp(plate, 450, 470)), ('湿沥青', samp(plate, 700, 640)),
          ('沥青反光', samp(plate, 420, 655)), ('白线', samp(plate, 700, 718)), ('方砖', samp(plate, 900, 830))]
pal_ch = [('发色', samp(t04, 170, 110)), ('瞳色', samp(t04, 215, 146, 2)), ('上衣', samp(t04, 205, 385)), ('领/裙', samp(t04, 240, 520)),
          ('领结', samp(t04, 238, 300, 3)), ('袜', samp(t04, 212, 800)), ('乐福鞋', samp(t04, 205, 890, 3)), ('耳机灯圈', samp(t04, 186, 155, 2))]
Wd, Hd = 2400, 1500
sh = Image.new('RGB', (Wd, Hd), (236, 236, 232)); d = ImageDraw.Draw(sh)
d.text((30, 20), '洛天依《若夏日终将完结》S01 春雨街边 — 美术设定（白模版）', font=fn(40), fill=(30, 30, 30))
d.text((30, 74), '左：定稿湿街底图（色彩与笔触基准，未改动）  右：同机位白模（空间与人物比例基准）  下：俯视布局、S01 底图、色指定', font=fn(22), fill=(80, 80, 80))
def put(im, box, cap):
    x, y, w, h = box; sh.paste(im.resize((w, h)), (x, y)); d.rectangle((x - 1, y - 1, x + w, y + h), outline=(120, 120, 120)); d.text((x, y + h + 6), cap, font=fn(20), fill=(50, 50, 50))
put(plate, (30, 120, 1150, 647), '定稿湿街底图（1536×864）')
put(Image.open('03_renders/plate_whitemodel.png'), (1220, 120, 1150, 647), '同机位白模：37.5mm 等效，机位高 1.05m，道路与画面成 26°')
put(Image.open('03_renders/layout_top.png'), (30, 820, 560, 490), '俯视布局')
put(Image.open('03_renders/S01_base_whitemodel.png'), (620, 820, 870, 490), 'S01 底图（白模，80mm，人物居左 1/3）')
x0, y0 = 1530, 820; d.text((x0, y0), '色指定（取样）', font=fn(24), fill=(30, 30, 30))
for i, (n, c) in enumerate(pal_bg):
    x = x0 + (i % 4) * 210; y = y0 + 40 + (i // 4) * 100
    d.rectangle((x, y, x + 60, y + 60), fill=c, outline=(90, 90, 90)); d.text((x + 68, y + 4), n, font=fn(18), fill=(30, 30, 30)); d.text((x + 68, y + 30), '#%02X%02X%02X' % c, font=fn(16), fill=(90, 90, 90))
y1 = y0 + 360; d.text((x0, y1), '人物固有色（T04，正常光）', font=fn(22), fill=(30, 30, 30))
for i, (n, c) in enumerate(pal_ch):
    x = x0 + (i % 4) * 210; y = y1 + 36 + (i // 4) * 90
    d.rectangle((x, y, x + 60, y + 60), fill=c, outline=(90, 90, 90)); d.text((x + 68, y + 4), n, font=fn(18), fill=(30, 30, 30)); d.text((x + 68, y + 30), '#%02X%02X%02X' % c, font=fn(16), fill=(90, 90, 90))
d.text((30, Hd - 40), '雨天阴影色未定：需按定稿底图的冷灰蓝天光另做一套人物阴影色（色彩设计），不能直接用 T04 的晴天阴影。', font=fn(20), fill=(150, 40, 40))
sh.save('05_setting_sheet/S01_art_setting_sheet.png'); print('sheets written')
