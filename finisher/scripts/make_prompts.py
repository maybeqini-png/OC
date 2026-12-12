"""v4.1 per-cut prompt drafts (Chinese) for Step B -> ../prompts/

Five ADK sections per prompt: 风格 / 场景与时间 / 前情提要 / 人物指示 / 禁止项. No camera words in the prompt text
(brief v1 2: with a grey-model reference the prompt carries content, style and mood only; the board is a header note for people).
v4: {HERO_DESIGN} / {ENEMY_DESIGN} are replaced by the XIYIN / MUTE descriptions (design doc v1 section 4).
v4.1: the domain is the inner sanctuary (naijin), the halo is the back of the mirror, every cut names its expression level
(E0-E8, design doc v2 sections 3.2 and 8), new forbidden items, regular patterns come from the line layer.
Frames are global (0-1799; act 3 also gives the finisher's local frame). Beats are read from the exposure sheet
(timeline.BEATS); the key-light side is computed from cameras.json (the real sun: az -31 deg, el 12 deg).
Also writes ../prompts/stepB_drawings.csv (Step B drawing list), ../prompts/stepB_settings.csv and ../prompts/00_总则.md.
"""
import os
import csv
import json
import math
import common as C
import timeline as T
import seedance_plan as SP

OUT = os.path.join(C.OUT, "prompts")
SUN = (0.8384, -0.5038, 0.2079)

BEAT_ZH = {"keys": "按键定格（逐张定位置）", 1: "一拍一（on 1s）", 2: "一拍二（on 2s）", 3: "一拍三（on 3s）", "hold": "停格（止め）", "1h": "1 拍内停（身体停、尾巴动）",
           "slow": "顿帧：0.01 倍速微动（ヒットストップ，不是死帧）", "card": "文字卡"}

HERO_A = ("XIYIN（1.40 m、约 5.5 头身的猫耳少女剑士：及腰的藏青长直发 #5067AB（暗部 #37487F），头顶两只猫耳和一根呆毛，"
          "身后一条约 0.6 m 的猫尾（从后腰、毛衣下摆下面朝后伸出；放松时朝后下方垂、末端往后上翘成 J 形；尾尖是圆的，不带毛球；任何时候都不从身前或腿间穿出）；藏青宽松毛衣 #383C59，袖子宽大、盖过双手；短裤 #474B60；靴子；左腰挂打刀（全长约 1.0 m，"
          "藏青刀鞘），钴蓝下げ緒上穿珊瑚色珠子 #FF7B8A）")
HERO_B = ("XIYIN（本気形态：同一身服装，袖子束到肘上；下げ緒已从鞘上解下，在背后系成 X 形襷，绳上 8 颗珊瑚珠 #FF7B8A；"
          "藏青长直发、猫耳、猫尾、藏青刀鞘不变）")
ENEMY = ("MUTE（2.40 m 的石之巨铠：石头身体套古代大鎧——鍬形兜、大袖、草摺；青铜 #62523A（暗部 #453B33）、石 #76746D；"
         "头盔下没有脸，只有一块光滑的石面；胸口一道裂缝透出品红 #D027BC；双手大斧）")

EXPR = {
    "E0": "E0 慵懒：上眼睑盖住虹膜上部 40–50%，眼睑线平直；眉平；视线向下或偏一侧；嘴闭、嘴角平；耳朵半放松、耳尖稍外；尾巴低而慢",
    "E1": "E1 单边虎牙笑：E0 的眼；一侧嘴角上提、露一颗虎牙；下巴微抬",
    "E2": "E2 侧目：只动眼珠，头不动；眼睑不变",
    "E3": "E3 警觉：眼睑仍半闭、瞳孔缩小；两耳竖直朝前；尾巴僵住",
    "E4": "E4 失态：挤眼或睁一半、牙关咬紧、眉头皱；两耳朝两侧压平（イカ耳）；尾巴炸毛",
    "E5": "E5 决意：眼睑仍半闭，但眉压平变直；嘴叼着绳子；耳朵慢慢立回来",
    "E6": "E6 全睁眼：全片第一次完全睁开；瞳孔放大，高光变小",
    "E7": "E7 冷：回到半眼但比 E0 更低（盖住 50–55%）；不眨眼、不笑",
    "E8": "E8 无防备：闭眼，嘴角放松——不是得意，是终于不用撑着了",
}

STYLE = ("日本 TV／剧场动画的手绘赛璐璐风格（セル画調／2D cel animation）。线稿干净、有粗细变化（主线粗、内线细）；"
         "平涂加两阶影（一影＋二影，ハード影），影子边缘硬、不渐变；高光只在金属和眼睛上用小块硬高光。"
         "序破：山顶废弃神社的逢魔が時（低角度暖色夕阳＋冷色天空）；急·领域：本殿内陣——黑漆、朱、少量金，"
         "冻结的世界降饱和成旧画色，只有光条和光环发光。")
NEG = ("不要音乐、不要字幕、不要画面文字或标志、不要人声；不要三渲二／3DCG 感（toon shader 均匀描边、CG 体积感）、"
       "不要塑料质感高光、不要补帧插值、不要帧混合拖影、不要用动态模糊糊掉停格；不要多出来的人物（不要第二个她、不要人群、"
       "不要分身），不要改变背景布局。")
NEG41 = ("不要：西式镜子、糊纸的格子门（这里的格子门是透光的木格）、到处是金色（金色只在光环、光条里的灰尘、柱和门上的飾金具三处）、"
         "骷髅、佛像、中国建筑；不要时代剧式的夸张刀光。")
NEG_OPEN = "B14 之前任何一帧都不能把她的眼睛画成全睁（被打中时也只是挤眼）。"
NEG_FX = ("特效一律不画：光环（神鏡背面的内行花文纹样，是光不是实物）、円相、光点、斩痕、420 切线、光条里的灰尘、残像、"
          "月牙、碎片、飞鸟——这些用 Blender 渲染层（fx）合成。")
PATTERN = ("规则纹样（格子门、格天井、御簾竹条、朱柱列、镜背纹样）由线稿层给出（keyframes_layers/*_pline-lattice / coffer / misu / pillars / halo.png，每组一层），不要自己画、不要改间距和数量。")
STOP = "时间停止段（1188–1667）：除她以外一切静止，像照片（敌人、尘土、灰尘、紙垂、内陣全部凝固，零位移）；只有她和她的发梢、衣角在动。"
STOP_EXC = {
    "C04": "1188 円相闭合＝时间停止：同帧降饱和、飞鸟冻结、声音全断。",
    "C05": "例外：内陣在 1188–1308 建起来（地板从円相向外变黑、朱柱成对升起、光环升起、御簾垂下、注連縄拉直）——这是领域本身在展开。",
    "C06": "例外：格天井合拢、光环旋转持续到 1308，同帧咬合停住、地板凝固，之后完全静止。",
    "C10": "例外：压扁是领域作用在凝固世界上；大絵馬降到敌人身后，压扁完成后它就是大絵馬上的武者绘。",
    "C11": "例外：1500 切开时敌人和光环沿切面分成两半、错开 0.1 m，之后静止。",
    "C14": "1668 刀镡碰鞘口＝时间恢复；内陣像旧漆一样剥落，光环右半先碎、左半晚 4 帧，8 片月牙缓落。",
}
REPAINT = ("以输入的灰模 char 层为准：她和敌人的姿势、大小、在画面里的位置、透视、前后遮挡都和输入图一致，不许挪动或改姿势；"
           "把灰模替换成手绘动画原画（XIYIN／MUTE），保留剪影；影子按下方的影子设计重新画，不要照搬灰模的明暗和渲染噪点；"
           "背景只保留地面，建筑由 bg 层另画，特效由 fx 层另合成；规则纹样按线稿层。")

KIND_ZH = {"video": "Seedance 视频（灰模参考视频＋首尾帧重绘）", "video-bg": "Seedance 视频（只生成背景板；人物用 char 层＋ID 蒙版合成）",
           "swap": "换画：2–3 张原画按拍数切换（合成里做，不用视频生成）", "single": "单张：一张原画，只做整帧推拉摇",
           "key": "关键原画：快动作原画＋拖影（＋冲击帧）", "rot": "旋转原画一拍一（6 张）＋背景单张", "card": "文字卡"}


def beats_zh(a, b):
    out = []
    for s0, s1, bt in T.BEATS:
        lo, hi = max(a, s0), min(b, s1)
        if lo < hi:
            out.append(f"{lo}–{hi - 1}：{BEAT_ZH[bt]}")
    return "；".join(out)


def cam_of(cid):
    cams = json.load(open(os.path.join(C.OUT, "cameras.json")))["cuts"]
    return [c for c in cams if c["cut"] == cid][0]


def light_text(cid, domain):
    c = cam_of(cid)
    loc = c["start"]["location_m"]
    tgt = c["start"]["look_at_m"]
    fwd = [t - l for t, l in zip(tgt, loc)]
    n = math.sqrt(sum(x * x for x in fwd))
    fwd = [x / n for x in fwd]
    right = [fwd[1], -fwd[0], 0.0]
    rn = math.sqrt(right[0] ** 2 + right[1] ** 2) or 1.0
    right = [x / rn for x in right]
    sx = sum(a * b for a, b in zip(SUN, right))
    sz = sum(a * b for a, b in zip(SUN, fwd))
    side = "画面右侧" if sx > 0.3 else ("画面左侧" if sx < -0.3 else "画面正中方向")
    depth = "逆光（太阳在画面深处）" if sz > 0.3 else ("顺光（太阳在观者身后）" if sz < -0.3 else "侧光")
    sh_side = "左" if sx > 0.3 else ("右" if sx < -0.3 else "")
    sh_depth = "朝画面下方" if sz > 0.3 else ("向画面深处" if sz < -0.3 else "横向")
    src = "格子门透进的夕阳光条（与现实太阳同向，仰角 12°）" if domain else "黄昏的太阳（仰角 12°，全片不动）"
    key = f"{src}从{side}打来，{depth}"
    shadow = f"影子向画面{sh_side}{'、' if sh_side else ''}{sh_depth}拉出，长度约身高的 4–5 倍（低太阳）"
    if domain:
        shadow += "；黑漆地板上同时有倒影；光环在她身后给头发和肩一圈边光（藏青头发靠这圈边光读出来）"
    form = ("迎光面一影少、背光面大面积一影＋贴身二影" if abs(sz) < 0.3 else
            ("剪影为主：外轮廓一圈亮边，内部整块一影" if sz > 0.3 else "正面亮，二影只在衣褶和下巴下"))
    return key, shadow, form


# --------------------------------------------------------------------------------------- the cuts (global frames)
# kind, expr, time/scene, story, action lines, board, drawings {frame: content}, extra drawings (fx / small figures)
CUTS = {
    "A01": dict(kind="single", expr="—", time="山顶废弃神社，逢魔が時；空参道，拝殿檐下挂着褪色、画面已看不清的大絵馬，正面挂本坪鈴和鈴緒",
                story="开场。什么都还没发生。", act=[f"{ENEMY}：坐在拝殿台阶上，像一尊石像，一动不动。", "落叶滑过石板，3–5 只鸟从上空掠过（鸟和叶是手绘换画，合成，不滑动）。"],
                board="大全景，24 mm 低机位，固定。间：3 秒什么都不发生。", drawings={0: "空参道、巨铠坐像、大絵馬和本坪鈴"},
                extra={10: "鸟（换画 2 张：扇翅上／下）", 40: "落叶（换画 2 张）"}),
    "A02": dict(kind="swap", expr="—", time="同一黄昏；参道入口的石阶", story="她到了。",
                act=[f"{HERO_A}：靴子踏上最后一级石阶，停住；着地那一帧压实，鞋跟后落。"], board="脚部特写，低机位。",
                drawings={72: "靴子悬在最后一级石阶上方", 84: "靴子落定、鞋跟压实"}),
    "A03": dict(kind="video", expr="—", time="同一黄昏，参道", story="她走向拝殿。",
                act=[f"{HERO_A}：双手缩在袖子里走上参道，放松的走姿，重心左右摆；9 颗珠子随步子轻晃，尾巴低而慢。"],
                board="中景，35 mm，背后跟拍。", drawings={108: "背影，迈步", 167: "背影，走近拝殿"}),
    "A04": dict(kind="swap", expr="E0 → E1", time="同一黄昏", story="她看见了坐着的巨铠。",
                act=[f"{HERO_A}：慢眨一次（张→半→闭停一拍→半→张），眨完视线才抬起，然后单边一笑；一只耳朵转向前方。"],
                board="近景，正面 85 mm，固定。", drawings={168: "半眼（E0），视线向下", 186: "慢眨后视线抬起", 192: "单边虎牙笑（E1），一只耳朵朝前"}),
    "A06": dict(kind="video", expr="—", time="同一黄昏；声音被抽干", story="巨铠站起来了。",
                act=[f"{ENEMY}：慢慢站起，碎石从肩上滚落（无声），铠甲缝里亮起品红。", f"{HERO_A}：站在它前面，只到它的腰。"],
                board="仰拍 24 mm，缓慢上摇。体积对比。", drawings={228: "巨铠还坐着，她站在前面", 299: "巨铠站直，她只到它的腰"}),
    "A07": dict(kind="single", expr="E2", time="同一黄昏，无声", story="对峙。",
                act=[f"{HERO_A}：歪头，耳朵朝它竖起——什么都听不到；视线侧过去看它，头不转（侧目前 327–335 先眨一下）；尾巴停住。", f"{ENEMY}：站着不动。"],
                board="双人中景，侧面，固定。间。", drawings={300: "对峙（底图）", 312: "换画：歪头、耳朵竖起", 336: "换画：侧目（E2）、尾巴停住"}),
    "B01": dict(kind="video", expr="E0（不眨眼）", time="同一黄昏", story="第一斧。",
                act=[f"{ENEMY}：迈一步横扫一斧（预备极慢、出手极快）。", f"{HERO_A}：只后仰半步，斧刃擦过鼻尖前 5–15 cm；耳朵比身体早 3 帧往后转。斧刃劈开她身后的石灯笼，上半截飞出。"],
                board="大全景，24 mm。先证明敌人强。", drawings={360: "举斧前，她站着", 395: "斧刃扫过后，她后仰半步，灯笼上半截在空中"}),
    "B02": dict(kind="swap", expr="E1", time="同一黄昏", story="她看了一眼被劈开的灯笼。",
                act=[f"{HERO_A}：先眨眼再转视线，瞥一眼碎灯笼，看回来，嘴角更翘。"], board="近景。",
                drawings={396: "眨眼", 405: "瞥向碎灯笼", 423: "看回来，单边笑更深"}),
    "B03": dict(kind="video", expr="E0", time="同一黄昏", story="她不拔刀。",
                act=[f"{HERO_A}：用带鞘的刀连敲它的手腕和膝盖（接触帧前后各停 2 帧）；出手前尾尖僵住。", f"{ENEMY}：被敲中的铠甲没有回声。"],
                board="中景，跟拍，32 mm。", drawings={444: "持鞘逼近", 491: "敲完膝盖后收势"}),
    "B04": dict(kind="video", expr="E0", time="同一黄昏", story="她踩着斧柄跑上去。",
                act=[f"{HERO_A}：踩着斧柄跑上去，用鞘尾在头盔上一点，翻到它身后；最高点停 4 帧；袖子跟随，尾巴抬到接近水平帮她平衡，翻身时晚身体 2–4 帧跟过去。", f"{ENEMY}：斧头砸在地上，被她踩着。"],
                board="仰拍，半环绕，24 mm。", drawings={492: "斧头砸地，她起跑", 539: "她在它身后落地"}),
    "B05": dict(kind="swap", expr="E2 → E1", time="同一黄昏", story="挑衅。",
                act=[f"{HERO_A}：背对它落地，先低头眨一下（540–543），544 转头到残心；再眨一下（547–550），552 侧目回看，头随后转过来，尾尖挑衅地一甩（尾巴＝回答）。"], board="中景，40 mm。",
                drawings={540: "背对它落地", 552: "侧目回看（E2）", 564: "尾尖一甩（E1）"}),
    "B06": dict(kind="swap", expr="（反打 E3，可选）", time="同一黄昏，完全无声", story="它转过头来。",
                act=[f"{ENEMY}：头盔慢慢转过来——下面没有脸。"], board="头盔特写，85 mm。",
                drawings={576: "头盔侧面", 597: "头盔转正：光滑的石面，没有脸"}),
    "B07": dict(kind="key", expr="E3 → E4", time="同一黄昏，全部静音", story="它突然快了。",
                act=[f"{ENEMY}：反手一击，一直很慢的它突然快了，6 帧一拍一带拖影。", f"{HERO_A}：第 1 帧耳朵竖起（E3），被打中时挤眼、牙关咬紧、两耳朝两侧压平（E4）。"],
                board="中景，32 mm。全片最强的快慢反差。", drawings={600: "她回头，耳朵竖起（E3）", 603: "它的反手预备", 606: "打中：拖影（オバケ）沿斧柄", 609: "她被打飞（E4）"},
                extra={6061: "冲击帧 1（品红反色，2 帧之一）", 6071: "冲击帧 2"}),
    "B08": dict(kind="video", expr="E4", time="同一黄昏", story="她被打飞。",
                act=[f"{HERO_A}：飞出去撞上拝殿的柱子，滑落；耳朵压平。尾巴炸毛（粗 1.5 倍），滑下时从她右侧绕出来，坐定后平放在地上，"
                     "贴着右大腿往前弯，尾尖落在她身前地上；坐定后晚 4 帧停住，之后不动。尾巴不插进柱子、不悬空。", "柱子上方的本坪鈴无声地晃，到 B10 结束前停下。尘土。"],
                board="大全景，24 mm。", drawings={624: "她在空中", 671: "靠柱滑坐在地，鈴还在晃"}),
    "B09": dict(kind="swap", expr="—", time="同一黄昏", story="代价。",
                act=["下げ緒上一颗珊瑚珠碎开，碎片在石板上弹两下（唯一清楚的声音）。画面左上是她平放在地上的尾尖（炸毛、圆头），一动不动，碎片不碰到它。"], board="插入特写，100 mm。",
                drawings={672: "珠子碎开", 681: "碎片第一次弹起", 691: "碎片第二次弹起后落定"}),
    "B10": dict(kind="single", expr="E4", time="同一黄昏，只有心跳", story="最低点。",
                act=[f"{HERO_A}：趴在地上，耳朵压平（她的视角）。", f"{ENEMY}：逆着落日走近，品红照在她脸上；它举起斧头。巨人的脚步无声。"],
                board="她的视角，仰拍，缓推（整帧推镜）。", drawings={720: "逆光的巨人举斧"}),
    "B11": dict(kind="swap", expr="—", time="同一黄昏", story="反转的种子。", act=["心跳漏一拍，她的一只耳朵抖了一下。"],
                board="极特写，135 mm。", drawings={792: "压平的耳朵", 801: "耳朵一抖"}),
    "B12": dict(kind="key", expr="E4（眼睛藏在刘海下）", time="同一黄昏", story="她已经不在那里了。",
                act=[f"{ENEMY}：斧头劈下，斧刃埋进石板，裂纹放射。", f"{HERO_A}：在画面边缘半跪，鞘尾沾着石粉（C04 的伏笔）。"],
                board="大全景，俯拍。", drawings={816: "斧头劈下", 822: "斧刃埋进石板、裂纹放射", 834: "她在画面边缘半跪，鞘尾有石粉"}),
    "B13": dict(kind="video", expr="E5", time="同一黄昏，正逆光", story="决意。",
                act=[f"{HERO_A}→{HERO_B}：解下刀绳，叼住一头，绕过双肩系成襷，袖子束到肘上；8 颗珠子落到背后；耳朵慢慢立回来。全片最慢的一镜。"
                     "每次抬头、转头之前先眨一下（852、870、912 各一次，半→闭→半，一拍三），眨完再转。"],
                board="中近景，正逆光，50 mm。（备选：关键原画 6–8 张）", drawings={852: "半跪，开始解绳", 947: "襷系好，站起"}),
    "B14": dict(kind="swap", expr="E5 → E6", time="同一黄昏", story="信号。",
                act=[f"{HERO_B}：半闭的眼睛第一次完全睁开：先慢慢抬起眼睑（3 张），全开后停住。"], board="眼睛极特写，135 mm。",
                drawings={948: "半闭的眼（E5）", 957: "眼睑抬起一半", 963: "全睁（E6），瞳孔放大"}),
    "B16": dict(kind="video", expr="E6", time="同一黄昏", story="弹开。",
                act=[f"{ENEMY}：全力挥斧。", f"{HERO_B}：迎上一步，用鞘尾点在斧柄最细处，把整把斧头弹开；耳朵和尾巴比身体早 2–4 帧动。接触帧冲击帧 1 帧＋顿帧 3 帧。"],
                board="中景，侧面，35 mm。", drawings={1008: "巨人蓄力挥斧", 1055: "斧头被弹开，她收势"}),
    "B17": dict(kind="rot", expr="—", time="同一黄昏", story="斧头飞上天。",
                act=[f"{ENEMY}：失去平衡。", "斧头旋转着飞上天：6 张手绘旋转原画一拍一（白模里斧头是 3D 旋转，只作参考；不做 2.5D 旋转）。"],
                board="大全景，仰拍 18 mm。", drawings={1056 + k: f"斧头旋转原画 {k + 1}/6" for k in range(6)}, extra={1079: "背景单张（天空＋巨人剪影）"}),
    "C01": dict(kind="video", expr="E6", time="同一黄昏，时间正常流动", story="它失去了武器。",
                act=[f"{ENEMY}：失衡，单膝砸地（1094，扬尘）；斧头从天上落进石板（1110）。铠甲开始有声音。", f"{HERO_B}：远远站着，只有发梢和衣角被风吹动。"],
                board="24 mm 低机位，缓慢推近。", drawings={1080: "巨人失衡", 1115: "巨人单膝跪地、斧头插在石板里"}),
    "C02": dict(kind="swap", expr="E6", time="同一黄昏", story="她看着它。",
                act=[f"{HERO_B}：睁着眼；嘴唇微张吸一口气（“阿”，人声留空）。"], board="眼部大特写，85 mm，固定。",
                drawings={1116: "睁眼平视", 1128: "嘴唇刚张开、吸气", 1139: "头微歪，嘴唇微张"}),
    "C04": dict(kind="video", expr="E6 → E7", time="同一黄昏；1188 円相闭合＝时间停止", story="她画下円相。",
                act=[f"{HERO_B}：刀仍在鞘里。光点从鞘尾滴下（1158 离开、1164 落地）；鞘尾落在光点旁，1176–1188 以左脚为轴转一圈，用沾着石粉的鞘尾一笔画円相（半径 1.1 m，起笔粗、收笔细，尾巴越过起点约 15°）。",
                     f"{ENEMY}：跪在她身后。"],
                board="高机位前侧 43 mm，看得到整个円相。", drawings={1152: "持鞘，鞘尾向外", 1199: "円相闭合，时间停止，她在圆心"}),
    "C05": dict(kind="video-bg", expr="E7", time="时间停止中：内陣建起来", story="领域展开。",
                act=["视频只生成背景板：黑漆地板从円相向外铺开，朱柱成对升起（由近到远），光环从她身后升起，御簾一层层垂下，注连縄拉直、紙垂停在半空。",
                     f"人物另行合成：{HERO_B} 很小（约占画面 2%）；{ENEMY} 跪着凝固。"],
                board="极远景，24→30 mm，后拉并升高。", drawings={1200: "背景板：外面剥离，地板变黑（无人物）", 1271: "背景板：内陣柱列、御簾、注连縄（无人物）"},
                extra={1240: "小人物原画（合成用）：把带鞘的刀挂回腰上", 1271: "小人物原画（合成用）：站定"}),
    "C06": dict(kind="swap", expr="E7", time="领域内，时间停止中", story="领域完成。",
                act=[f"{HERO_B}：持鞘静立，只有发梢和衣角动；1304、1308 两声柝后静下来。她的头正好在光环的钮座上。", "格天井合拢，1308 最后一格合上；光环咬合停住；地板凝固。"],
                board="她脚边的仰拍 24 mm，固定（她的头、钮座在一条视线上）。", drawings={1272: "她、头顶的光环和合拢中的格天井", 1308: "咬合同帧：发梢落定"}),
    "C07": dict(kind="swap", expr="E7", time="领域内，时间停止中", story="全片第一次拔刀。",
                act=[f"{HERO_B}：左手握鞘，拇指推开刀镡（1320“嗒”，鯉口を切る），刀被推出约 2 cm 露出刀根；右手从上方移来握住刀柄。拇指和四指分开，刀镡是有厚度的圆盘。"],
                board="大特写，60 mm，从她左侧略高处，固定。", drawings={1320: "拇指压在刀镡上", 1329: "刀镡被推出、露出刀根", 1338: "右手握住刀柄"}),
    "C08": dict(kind="video", expr="E7", time="领域内，时间停止中", story="冲刺。",
                act=[f"{HERO_B}：压低蓄力，冲刺穿过凝固在空中的灰尘（灰尘被她分开），甩到第一刀的准备位。", f"{ENEMY}：凝固。"],
                board="中景，38 mm，横向甩镜。", drawings={1344: "蓄力压低", 1367: "到达第一刀的准备位"}),
    "C09": dict(kind="video", expr="E7", time="领域内，时间停止中", story="四刀，伤害全部挂起。",
                act=[f"{HERO_B}：四刀，命中帧 1380、1392、1404、1416；髋部先转、刀尖晚 2 帧；命中后顿 3 帧（她 0.01 倍速微动）。", f"{ENEMY}：完全凝固。",
                     "柱列的视差证明这是真空间；四个残像＝同一空间里四个时刻的她（異時同図，合成）。"],
                board="绕敌人环绕 330°，28 mm。", drawings={1368: "第一刀前的准备", 1427: "第四刀后的随势"}),
    "C10": dict(kind="video", expr="E7", time="领域内，时间停止中", story="它变成大絵馬上的画。",
                act=["1428–1464：敌人被压扁到 5% 厚度，入口长押上的大絵馬降到它身后——它成了大絵馬上的武者绘（平涂、无高光）。", f"{HERO_B}：一拍二，下蹲蓄力后高高跃起。"],
                board="环绕 180° 并上升，32 mm。", drawings={1428: "下蹲蓄力，敌人还是立体的", 1487: "她在高处，下方敌人已是大絵馬上的画"}),
    "C11": dict(kind="video", expr="E7", time="领域内，时间停止中", story="最后一刀。",
                act=[f"{HERO_B}：1488–1496 最高点停格（0.01 倍速微动），三帧下劈，1500 一刀（顿 4 帧），1522 落地。",
                     f"{ENEMY}：墨线贯穿柱列、敌人和光环；切开的两半错开 0.1 m。光环左半亮、右半灭。"],
                board="跟着她下落，40 mm。", drawings={1488: "最高点举刀", 1559: "落地起身，背对切开的敌人"}),
    "C12": dict(kind="single", expr="E7", time="领域内，时间停止中，绝对安静", story="止め絵。",
                act=[f"{HERO_B}：残心，完全静止；她的头正好落在光环钮座里（头光）。出崎式ハーモニー：用背景美术笔触画的人物定格。"],
                board="光环后方高机位，85 mm，沿视线微推。", drawings={1560: "止め絵（ハーモニー）：头在钮座里"}),
    "C14": dict(kind="video", expr="E7", time="1632–1667 时间停止；1668 刀镡碰鞘口＝时间恢复；1670 所有斩击同时落下",
                story="纳刀。挂起的伤害一起结算。",
                act=[f"{HERO_B}：先一个小小的血振り（没有血可甩——是习惯），再举刀、刀尖对准鞘口，前 2/3 一拍二、慢慢送进鞘口，最后 4 帧一拍一，1668 刀镡碰鞘口（“咔”）。",
                     f"{ENEMY}：1670 铠甲沿切面裂开。", "内陣剥落、光环碎成月牙落下（合成）；1670 起震屏。"],
                board="中近景，40 mm。", drawings={1632: "残心收势", 1679: "刀已入鞘，内陣剥落，同一个黄昏"}),
    "C15": dict(kind="video", expr="E0", time="同一黄昏，时间正常流动", story="结算之后。",
                act=[f"{ENEMY}：四段倒下——1670 裂开；1680–1700 跪不住；1710 倒地扬尘；1752 落定。",
                     f"{HERO_B}：一拍三，走开，不回头；一只耳朵一直朝着它，1752 它落定才转回前方。碎珠的一片在石板上反光。"
                     "1692 先眨一下（半→闭→半），眨完头才放松低下（1701–1710）。尾巴低而静，只在 1712 前后尾尖轻轻卷一下。"],
                board="全景跟拍，32 mm，后拉升高；震动小幅低频。", drawings={1680: "她迈步，巨人跪不住", 1751: "她走远，巨人倒地、尘土落定"}),
    "C16": dict(kind="swap", expr="E8", time="同一黄昏", story="结束。",
                act=[f"{HERO_B}：闭眼，嘴角放松（“吽”）；最后的光点（与 C04 同一颗）微移后熄灭（1776）——光点合成。"],
                board="脸部特写，85 mm，固定；1776 之后停格到结尾。", drawings={1752: "闭眼的脸，嘴角放松", 1764: "眼睛正在闭上", 1776: "闭眼、嘴角放松（E8）"}),
}
CARDS = {"A05": "卡①「逢魔が時」（卡在 ひぐらし 断掉的那一帧）", "B15": "卡②「——余裕、だもん。」（静）",
         "C03": "卡「止」", "C13": "技名卡「刻止メ　内陣」"}
SETTINGS = [("XIYIN 三视图（形态 A：袖子盖手、9 颗珠子在下げ緒上）", "v1"), ("XIYIN 形态 B（袖子束肘、背后 X 形襷、8 颗珠子）", "v1"),
            ("XIYIN 表情阶梯 E0–E8（含耳朵、尾巴规格）", "v1"), ("MUTE 三视图（大鎧、无脸石面、胸口裂缝）", "v1"), ("MUTE 大斧", "v1"),
            ("神社外景（参道、石灯笼、鸟居、森林剪影）", "v1"), ("拝殿正面（台阶、柱、大絵馬、本坪鈴和鈴緒）", "v1"), ("色彩脚本（序／破／急）", "v1"),
            ("内陣领域设定（黑漆地板、朱柱、御簾、格天井、格子门、注連縄、大絵馬、神鏡台）", "v4.1 新增"),
            ("神鏡和光环设定（内行花文鏡背面五圈纹样、钮座、月牙）", "v4.1 新增")]


def frame_label(f):
    return f"g{f:04d}" + (f"（处决局部 {f - T.OFF}）" if f >= T.OFF else "")


def is_domain(cid):
    return cid in ("C05", "C06", "C07", "C08", "C09", "C10", "C11", "C12")


def hero_form(cid, s):
    return "B" if s >= 852 else "A"


def section(title, lines):
    return [f"### {title}", ""] + lines + [""]


def six(cid, c, s, e, focus=None, acts=None):
    key, sh, form = light_text(cid, is_domain(cid) or cid == "C14")
    stop = s < T.TIME_STOP[1] and e > T.TIME_STOP[0]
    out = []
    out += section("1. 风格", [STYLE])
    out += section("2. 场景与时间", [c["time"], "", "**影子设计（本 cut 单独设计，两阶影、边缘硬）**", f"- 主光：{key}。", f"- 影子：{sh}。", f"- 人物上的影：{form}。"])
    out += section("3. 前情提要", [c["story"]])
    pl = [f"- {x}" for x in (acts if acts is not None else c["act"])]
    ex = c["expr"]
    if ex.startswith("E"):
        codes = [x for x in ex.replace("→", " ").replace("（", " ").split() if x in EXPR]
        pl.append("- 表情级别：" + ex + "。" + "；".join(EXPR[k] for k in codes) + "。")
    else:
        pl.append(f"- 表情级别：{ex}（看不到脸）。")
    pl.append(f"- 拍数（exposure_sheet.csv）：{beats_zh(s, e)}。")
    if stop:
        pl.append(f"- （{max(s, T.TIME_STOP[0])}–{min(e, T.TIME_STOP[1]) - 1} 帧）{STOP}{STOP_EXC.get(cid, '')}")
    elif cid in STOP_EXC:
        pl.append(f"- {STOP_EXC[cid]}")
    if focus:
        pl.append(f"- 本张：{focus}")
    out += section("4. 人物指示", pl)
    neg = [f"- {NEG}", f"- {NEG41}", f"- {NEG_FX}", f"- {PATTERN}"]
    if s < 948:
        neg.append(f"- {NEG_OPEN}")
    out += section("5. 禁止项", neg)
    return out


def mute_note(f):
    """v4.2 (main window): keyframes where mute_check.py saw MUTE's arms / axe go through its own armour (proxy limit)."""
    p = os.path.join(C.OUT, "mute_check.json")
    vis = set(json.load(open(p)).get("visible_frames", [])) if os.path.exists(p) else set()
    return ["**MUTE 护甲**：MUTE 的大袖随上臂抬起，不被手臂穿过；头盔和角完整（白模里代理护甲被手臂、斧子穿过，重绘按设定画）。", ""] if f in vis else []


def write_cut(cid, c):
    cut = [x for x in T.CUTS if x[0] == cid][0]
    s, e = cut[1], cut[2]
    loc = f"；处决局部 {s - T.OFF}–{e - 1 - T.OFF}" if s >= T.OFF else ""
    L = [f"# {cid}（全局 {s}–{e - 1} 帧{loc}；{e - s} 帧 = {(e - s) / T.FPS:.2f} s）", "",
         f"- 处理方式：{KIND_ZH[c['kind']]}", f"- 表情：{c['expr']}", f"- 拍数：{beats_zh(s, e)}",
         f"- 分镜（只给人看，不写进提示词；镜头完全由白模决定）：{c['board']}" + (f"（{cut[5]} mm）" if cut[5] else ""), ""]
    if c["kind"] in ("video", "video-bg"):
        ref = f"seedance_refs/{cid}_ref.mp4" if c["kind"] == "video" else "seedance_refs/C05_bg_ref.mp4（另有 C05_ref.mp4 人物参考、C05_idmask_ref.mp4 蒙版）"
        L += [f"- 参考视频：`{ref}`，96 帧（4.0 s），cut 本体在中间，前后为同机位停格（见 seedance_refs.csv）；参考视频不带声音，声音也不上传。", ""]
        src = "灰模 bg 层（无人物）" if c["kind"] == "video-bg" else "灰模 char 层"
        segs = SP.PLAN[cid]
        if len(segs) == 1:
            L += ["## 一、视频提示词（Seedance）", "", f"输入：参考视频（{src}，只给动作和机位，不给光影和质感）＋首尾两张重绘关键帧；generate_audio 关闭。",
                  f"本段只做一个动作：{segs[0][4]}。", ""]
            L += six(cid, c, s, e, acts=c["act"] + [f"本段只做一个动作：{segs[0][4]}。"])
        else:
            L += [f"## 一、视频提示词（Seedance）：本 cut 分 {len(segs)} 段生成，每段只做一个动作", ""]
            hero = HERO_A if s < 852 else (HERO_B if s >= 948 else f"{HERO_A}→{HERO_B}")
            for sid, a, b, lay, action in segs:
                lsrc = {"char": "灰模 char 层", "hero": "灰模 hero 层（只有她；MUTE 由 C" + cid[1:] + "e 段另生成，按 ID 蒙版合成）",
                        "enemy": "灰模 enemy 层（只有 MUTE；她由另一段生成，按 ID 蒙版合成）"}[lay]
                who = ENEMY if lay == "enemy" else hero
                L += [f"### 段 {sid}（全局 {a}–{b - 1} 帧）", "",
                      f"输入：`seedance_refs/{sid}_ref.mp4`（{lsrc}）＋首尾两张重绘关键帧 g{a:04d} / g{b - 1:04d}；与相邻段共用的那一帧是停住的帧，接缝处不动。", ""]
                bl = [f"眨眼是表演：{f0}–{f0 + (12 if k == 'slow' else 9) - 1} 先眨一下（半→闭→半，一拍三，闭眼线在眼睛下方 1/5），眨完才{then}。"
                      for bc, f0, k, then, *_ in BLINKS if bc == cid and a <= f0 < b and lay != "enemy"]
                L += six(cid, c, a, b, acts=[f"{who}：{action}。"] + bl + ["本段只做这一个动作；画面里的其他人物保持参考视频里的样子，不另加动作。"])
        for f, what in c["drawings"].items():
            layer = "bg" if c["kind"] == "video-bg" else "char"
            L += [f"## 关键帧重绘：{frame_label(f)} — {what}", "", f"输入：`keyframes_layers/{f:04d}_{cid}_{layer}.png`（参考：同名 _bg / _fx / _shadow / _ao / _pline-*，线稿 `passes/line`）。", "", f"**重绘规则**：{REPAINT}", ""]
            L += mute_note(f) + six(cid, c, s, e, focus=what)
        for f, what in c.get("extra", {}).items():
            L += [f"## 合成用小人物原画：{frame_label(f)} — {what}", "", f"输入：`keyframes_layers/{f:04d}_{cid}_char.png` ＋ `{f:04d}_{cid}_id.png`（ID：红=她，绿=MUTE，蓝=刀）。", "",
                  f"**重绘规则**：{REPAINT} 只画人物，背景留空（纯色），按 ID 蒙版的位置和大小合成。", ""]
            L += mute_note(f) + six(cid, c, s, e, focus=what)
    else:
        L += ["## 原画清单", ""] + [f"- {frame_label(f)}：{w}" for f, w in c["drawings"].items()]
        L += [f"- （效果／合成）{w}" for f, w in c.get("extra", {}).items()] + [""]
        if c["kind"] == "swap":
            L += ["换画规则：每张原画从它的帧号开始保持到下一张；换画只发生在拍数格子上；合成里只做整帧推拉摇。", ""]
        if c["kind"] == "rot":
            L += ["旋转规则：6 张原画一拍一循环，不在合成里旋转、缩放或平移斧头。", ""]
        for f, what in c["drawings"].items():
            kf = f if f in (T.CUTS and [x for x in [f]]) else f
            L += [f"## 原画重绘：{frame_label(f)} — {what}", "", f"输入：`keyframes_layers/{kf:04d}_{cid}_char.png`（若无此帧，用本 cut 首帧图层；参考 _bg / _fx / _shadow / _ao / _pline-*、线稿 `passes/line`）。", "",
                  f"**重绘规则**：{REPAINT}", ""]
            L += mute_note(f) + six(cid, c, s, e, focus=what)
    open(os.path.join(OUT, f"{cid}.md"), "w", encoding="utf-8").write("\n".join(L))


def write_index(n_draw, n_video):
    L = ["# 提示词草稿总则（Step B，v4.1）", "",
         "- 每个 cut 一个文件；每条提示词按 ADK 写五段：风格、场景与时间、前情提要、人物指示、禁止项。分镜和焦距只写在文件头给人看，"
         "不进提示词：有白模时提示词只写内容、风格、情绪，镜头完全由白模决定（擎苍与爱 / ZeteroGeneouZ / 云途归痕）。",
         f"- 角色：{HERO_A}；B13 起为本気形态：{HERO_B}。敌人：{ENEMY}。",
         "- 表情阶梯（设计文档 v2 第 3.2 节）：" + "；".join(EXPR.values()) + "。每个 cut 文件写明本镜头的级别。",
         "- 影子：每个 cut 单独写主光方向、影子形状和落点（从 cameras.json 的机位和现实太阳方向算出：方位 −31°、仰角 12°；领域内是格子门透进的同一个太阳＋光环边光）。一律两阶影、硬边。",
         "- " + STOP,
         "- 合成分工：" + NEG_FX + " 合成里不平移、缩放、旋转人物或道具，只做整帧推拉摇。残像在合成里复制命中帧的她、半透明叠上（afterimages.json）；时间停止段降饱和、冲击帧、震屏都在合成里做。",
         "- " + PATTERN,
         "- 声音：参考视频和生成都不带声音；効果音ラボ和 Commons 的录音不上传给 Seedance 或任何生成模型。",
         "- A05、B15、C03、C13 是文字卡，不生成。",
         "- 眨眼是表演，不是随机：每次转视线或转头之前先眨一下，眨完再转；闭眼线在眼睛下方 1/5；慢眨 = 半→闭（停一拍）→半；"
         "B01 不眨，E4、E6、E7 的段落不眨（时间表见 stepB_blinks.csv）。", "",
         "## 禁止项（每条提示词都带）", "", f"- {NEG}", f"- {NEG41}", f"- {NEG_FX}", f"- {PATTERN}", f"- {NEG_OPEN}（只对 B14 之前的 cut）", "",
         "## 重绘规则", "", REPAINT, "",
         f"## Step B 数量", "", f"- 原画：{n_draw} 张（stepB_drawings.csv；含 B17 旋转原画 6 张）", f"- 设定图：{len(SETTINGS)} 张（stepB_settings.csv；v4.1 新增 2 张）",
         f"- 视频 cut：{n_video} 个，分 {len(SP.segments())} 段生成，每段只做一个动作（seedance_refs.csv；每段参考视频 4.0 s）",
         f"- 眼部换画（目パチ）：{3 * sum(1 for c, *_ in BLINKS if CUTS[c]['kind'] not in ('video', 'video-bg'))} 张"
         f"（stepB_blinks.csv；换画 cut 里的 {sum(1 for c, *_ in BLINKS if CUTS[c]['kind'] not in ('video', 'video-bg'))} 次眨眼，每次 3 张；视频 cut 里的眨眼由提示词指定）", ""]
    open(os.path.join(OUT, "00_总则.md"), "w", encoding="utf-8").write("\n".join(L))
    for cid, what in CARDS.items():
        cut = [x for x in T.CUTS if x[0] == cid][0]
        open(os.path.join(OUT, f"{cid}.md"), "w", encoding="utf-8").write(
            f"# {cid}（全局 {cut[1]}–{cut[2] - 1} 帧）\n\n- 处理方式：不生成，合成里做——{what}。\n")


# de-AI pass: acting blinks (mirrors act12.BLINKS12 / anim.BLINKS3; checks_deai measures them in the scene).
# (cut, first frame, kind, what comes right after)
BLINKS = [("A04", 171, "slow", "视线抬起（186）"), ("A07", 327, "norm", "侧目（336）"), ("B02", 396, "norm", "瞥向碎灯笼（405）"),
          ("B02", 414, "norm", "看回来（423）"), ("B05", 540, "norm", "转头到残心（544）", 1), ("B05", 547, "norm", "侧目回看，头随后转（552）", 1),
          ("B13", 852, "norm", "抬头（864）"), ("B13", 870, "norm", "转头（882）"), ("B13", 912, "norm", "转头（924）"),
          ("C15", 1692, "norm", "头放松低下（1704）")]


def write_blinks():
    rows = []
    for row in BLINKS:
        cid, f0, kind, after = row[:4]
        bt = row[4] if len(row) > 4 else 3          # v5 B05: blinks on 1s (one beat each, between the stepped drawings)
        video = CUTS[cid]["kind"] in ("video", "video-bg")
        seq = "半→闭→闭（停一拍）→半" if kind == "slow" else "半→闭→半"
        rows.append(dict(cut=cid, first_frame=f0, last_frame=f0 + (4 if kind == "slow" else 3) * bt - 1, kind="慢眨" if kind == "slow" else "普通眨眼",
                         drawings=seq + ("，一拍三" if bt == 3 else f"，一拍{bt}") + "；闭眼线在眼睛下方 1/5", then=after,
                         how="视频生成（提示词写明时间点）" if video else "眼部换画 3 张（半、闭、半；身体原画不变）"))
    with open(os.path.join(OUT, "stepB_blinks.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


def write_lists():
    for f, what in SP.BOUNDARY_DRAWINGS.items():          # one action per Seedance generation: shared boundary drawings
        cid = T.cut_of(f)[0]
        CUTS[cid]["drawings"].setdefault(f, what.split(" ", 1)[1] + "（分段的首/尾帧）")
    for c in CUTS.values():
        c["drawings"] = dict(sorted(c["drawings"].items()))
    rows = []
    role = {"video": "Seedance 首/尾关键帧", "video-bg": "Seedance 背景板首/尾帧", "swap": "换画原画", "single": "单张原画",
            "key": "关键原画", "rot": "旋转原画（一拍一）"}
    for cid, c in CUTS.items():
        for f, what in c["drawings"].items():
            layer = "bg" if c["kind"] == "video-bg" else "char"
            rows.append(dict(cut=cid, kind=c["kind"], frame=f, role=role[c["kind"]], expression=c["expr"], content=what,
                             input=f"keyframes_layers/{f:04d}_{cid}_{layer}.png"))
        for f, what in c.get("extra", {}).items():
            fr = f // 10 if f > 1800 else f
            rows.append(dict(cut=cid, kind=c["kind"], frame=fr, role="合成用原画／效果原画", expression=c["expr"], content=what,
                             input=f"keyframes_layers/{fr:04d}_{cid}_char.png"))
    with open(os.path.join(OUT, "stepB_drawings.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(OUT, "stepB_settings.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["setting", "since"])
        w.writerows(SETTINGS)
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith(".md") or fn.endswith(".csv"):
            os.remove(os.path.join(OUT, fn))
    rows = write_lists()
    write_blinks()
    n_video = sum(1 for c in CUTS.values() if c["kind"] in ("video", "video-bg"))
    write_index(len(rows), n_video)
    for cid, c in CUTS.items():
        write_cut(cid, c)
    print("prompts written:", len(CUTS) + len(CARDS) + 1, "files;", len(rows), "drawings;", len(SETTINGS), "settings;", n_video, "video cuts;", len(SP.segments()), "Seedance generations")


if __name__ == "__main__":
    main()
