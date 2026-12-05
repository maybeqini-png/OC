"""Halo (mirror-back) + enso design sheet for the finisher domain, v2.
Pure geometry drawn with Pillow; no generated imagery. Run: python3 make_halo_sheet.py out.png"""
import math, sys
from PIL import Image, ImageDraw, ImageFont

W, H = 2600, 1800
PAPER, INK, RED, GREY = (242, 238, 230), (24, 22, 28), (200, 52, 43), (150, 146, 140)
GOLD_HI, GOLD, GOLD_DK = (231, 207, 102), (197, 166, 52), (126, 103, 71)
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
f = lambda s: ImageFont.truetype(FONT, s)
img = Image.new("RGB", (W, H), PAPER)
d = ImageDraw.Draw(img)
d.text((40, 24), "光环（神镜背面·内行花文）+ 地上円相　设定 v2", font=f(46), fill=INK)
d.text((40, 84), "XIYIN 战斗场面 / 处决领域（全局 1188–1668）。半径直接对应白模 anim.py 的 HALO_R = 1.5 / 2.6 / 3.9 / 5.6 / 8.0 m。"
       "图为 228 帧锁定后的对齐状态（左右对称）。", font=f(24), fill=INK)

CX, CY, S = 760, 930, 78.0
def P(r, a, cx=None, cy=None, s=None):
    cx = CX if cx is None else cx; cy = CY if cy is None else cy; s = S if s is None else s
    t = math.radians(a); return (cx + r * s * math.sin(t), cy - r * s * math.cos(t))
def circle(r, w=3, fill=None, col=INK):
    d.ellipse([CX - r * S, CY - r * S, CX + r * S, CY + r * S], outline=col, width=w, fill=fill)
def tag(xy, n):
    x, y = xy; d.ellipse([x - 19, y - 19, x + 19, y + 19], fill=RED)
    d.text((x - 7, y - 15), str(n), font=f(26), fill=PAPER)

# band 4: broad rim with 4 studs
circle(8.0, 4, fill=(225, 214, 180)); circle(7.4, 3, fill=PAPER)
for a in (45, 135, 225, 315):
    x, y = P(7.7, a); d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=GOLD_DK, outline=INK, width=2)
# band 3: double line with a 6 deg gap at the top
for r in (5.5, 5.7):
    d.line([P(r, 3 + 354 * i / 300) for i in range(301)], fill=INK, width=3)
# band 2: comb teeth, index tooth at the top
circle(3.6, 2); circle(4.2, 2)
for k in range(96):
    a = k * 3.75; d.line([P(3.6, a), P(4.45 if k == 0 else 4.2, a)], fill=INK, width=4 if k == 0 else 2)
# band 1: 8 inward arcs, cusps on r = 2.9 m
circle(2.9, 2)
for k in range(8):
    a0 = 22.5 + 45 * k
    d.line([P(2.9 - 0.6 * math.sin(math.pi * i / 40), a0 + 45 * i / 40) for i in range(41)], fill=INK, width=4)
    x, y = P(2.9, a0); d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=INK)
# band 0: 8 leaves around the knob seat
for k in range(8):
    a = 45 * k; side = [(0.45 + 1.05 * i / 30, 9 * math.sin(math.pi * i / 30)) for i in range(31)]
    d.polygon([P(r, a + w) for r, w in side] + [P(r, a - w) for r, w in reversed(side)],
              outline=INK, fill=(232, 222, 190), width=3)
circle(0.35, 3, fill=(210, 196, 150))
for n, (r, a) in enumerate(((8.0 - 0.3, 60), (5.6, 52), (3.9, 44), (2.6, 36), (1.0, 22.5), (0.0, 0)), 1):
    tag(P(r, a), n)
# scale bars
bx = 1380
for hgt, name in ((1.40, "XIYIN 1.40 m"), (2.40, "MUTE 2.40 m")):
    d.rectangle([bx, CY + 8 * S - hgt * S, bx + 26, CY + 8 * S], outline=INK, width=2, fill=(200, 196, 190))
    d.text((bx - 40, CY + 8 * S + 8 + (0 if hgt < 2 else 24)), name, font=f(18), fill=INK); bx += 90
d.text((40, 1600), "直径 16 m，竖在她身后，圆心离地 2.8 m。140 帧从地板下升起；相邻的带反向转：①③⑤ 顺时针，②④ 逆时针（沿用 HALO_W 的正负号）。",
       font=f(22), fill=INK)
d.text((40, 1636), "光滑的圆转起来看不出在转，所以每条带都带可数的特征（钉、缺口、长齿、尖角、叶尖）。228 停下时这些特征全部对到正上方，拼成完整镜背。",
       font=f(22), fill=INK)
d.text((40, 1672), "白模：自发光、饱和度 0。成片：光，不是实物（神镜反射出的光像）；AI 不画它，用 Blender 渲染层合成。", font=f(22), fill=INK)

# ---------- right column ----------
RX = 1580
legend = ["① R 8.0 m　外缘：宽平缘 + 4 颗钉", "② R 5.6 m　双细线，正上方留 6° 缺口",
          "③ R 3.9 m　栉齿带 96 齿，正上方一齿加长", "④ R 2.6 m　内行花文：8 个向内的弧",
          "⑤ R 1.5 m　八葉：8 片叶", "⑥ 鈕座：C06、C12 机位让她的头落在这里（头光）"]
d.text((RX, 140), "各带说明", font=f(28), fill=INK)
for i, t in enumerate(legend):
    d.text((RX, 184 + i * 34), t, font=f(22), fill=INK)

d.text((RX, 410), "时间线（处决内帧号；全局 = +1080）", font=f(28), fill=INK)
def fx(fr):   # piecewise axis: 90-240 wide, 240-650 compressed
    return RX + (fr - 90) * 3.2 if fr <= 240 else RX + 150 * 3.2 + (fr - 240) * 1.1
rows = [("96–108", "円相", 96, 108, "鞘尾一笔画圆，闭合那一帧 = 108 时间停止"),
        ("108–228", "内陣", 108, 228, "地板翻转、朱柱升起、御簾落下、天花板最后合上"),
        ("140–228", "光环", 140, 228, "140 升起 → 转 → 224 柝：减半 → 228 柝：骤停对齐"),
        ("228–420", "锁定", 228, 420, "全部不动"),
        ("420–588", "切开", 420, 588, "墨线竖切：左半亮 1.0，右半灭 0.0"),
        ("588–640", "散華", 588, 640, "588 右半碎，592 左半碎；8 片花瓣形缓落")]
for i, (rng, name, a, b, t) in enumerate(rows):
    y = 456 + i * 54
    d.text((RX, y), f"{name} {rng}", font=f(20), fill=INK)
    d.rectangle([fx(a), y + 28, fx(b), y + 40], fill=GREY if name == "切开" else GOLD, outline=INK)
    d.text((RX + 230, y + 2), t, font=f(18), fill=INK)
for fr, t, dy in ((108, "108", 0), (224, "224", 0), (228, "228", 22), (420, "420", 0), (588, "588", 0)):
    d.line([(fx(fr), 452), (fx(fr), 780)], fill=RED, width=1)
    d.text((fx(fr) - 14, 784 + dy), t, font=f(16), fill=RED)

for i, c in enumerate(((255, 243, 200), GOLD_HI, GOLD, GOLD_DK, (20, 18, 24))):
    d.rectangle([RX + i * 70, 840, RX + 60 + i * 70, 880], fill=c, outline=INK)
d.text((RX, 886), "光环色：亮 #FFF3C8 / 主 #E7CF66 / 暗 #C5A634 / 边 #7E6747；墨线 #141218", font=f(18), fill=INK)

d.text((RX, 940), "地上円相：鞘尾（鐺）在石板上一笔划出", font=f(28), fill=INK)
ex, ey, er = RX + 150, 1140, 130
for i in range(361):
    a0 = -100 + i; w = 14 * (1 - i / 360) ** 0.6 + 2
    x, y = ex + er * math.cos(math.radians(a0)), ey + er * math.sin(math.radians(a0))
    d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=INK)
for i in range(14):
    a0 = 260 + i; x, y = ex + er * math.cos(math.radians(a0)), ey + er * math.sin(math.radians(a0))
    d.ellipse([x - 1.5, y - 1.5, x + 1.5, y + 1.5], fill=INK)
for i, t in enumerate(["起笔重（鐺压下去），收笔轻，尾巴略越过起点", "半径约 1.1 m（手臂 + 刀鞘），单脚转一圈约 12 帧",
                       "线 = 石板上的白色刮痕 + 被推开的石粉（B12 碎石）", "闭合那一帧 = 108：降饱和、鸟冻结、全部静音",
                       "然后地板从这个圆往外一圈圈翻成黑漆"]):
    d.text((RX + 320, 1040 + i * 40), t, font=f(18), fill=RED if i == 3 else INK)

d.text((RX, 1320), "420 切开 / 588 碎成花瓣（散華）", font=f(28), fill=INK)
cx2, cy2, r2 = RX + 120, 1500, 100
d.pieslice([cx2 - r2, cy2 - r2, cx2 + r2, cy2 + r2], 90, 270, fill=GOLD_HI, outline=INK, width=3)
d.pieslice([cx2 - r2, cy2 - r2, cx2 + r2, cy2 + r2], 270, 90, fill=(70, 66, 60), outline=INK, width=3)
d.line([(cx2, cy2 - r2 - 24), (cx2, cy2 + r2 + 24)], fill=INK, width=7)
d.text((cx2 - 110, cy2 + r2 + 28), "左半亮　墨线　右半灭", font=f(18), fill=INK)
for k in range(8):   # each fragment = one inward-arc piece (a crescent), drifting down
    px, py = RX + 330 + (k % 4) * 150, 1400 + (k // 4) * 120 + (k % 4) * 18
    rot = (-25, 15, -8, 30, 20, -30, 5, -15)[k]
    outer = [P(1.0 - 0.25 * math.sin(math.pi * i / 20), rot - 22.5 + 45 * i / 20, px, py + 70, 70) for i in range(21)]
    inner = [P(0.8 - 0.25 * math.sin(math.pi * i / 20), rot + 22.5 - 45 * i / 20, px, py + 70, 70) for i in range(21)]
    d.polygon(outer + inner, fill=GOLD if k < 4 else GOLD_HI, outline=INK)
d.text((RX + 330, 1640), "右 4 片 588 先落，左 4 片晚 4 帧（592）。", font=f(18), fill=INK)
d.text((RX + 330, 1668), "初速向下、带空气阻力，像落花，不往外炸。", font=f(18), fill=INK)
d.text((RX + 330, 1696), "8 片 = 刀绳上剩下的 8 颗珠（不点破）。", font=f(18), fill=RED)
img.save(sys.argv[1] if len(sys.argv) > 1 else "halo_sheet_v2.png")
