"""Wrap-up item 5: per-cut prompt drafts (Chinese) -> ../prompts/

Six ADK sections per prompt: 风格 / 场景与时间 / 前情提要 / 人物指示 / 禁止项 / 分镜.
Character looks stay placeholders: {HERO_DESIGN}, {ENEMY_DESIGN}.
Beats are read from the exposure sheet (common.BEATS); key-light sides were measured from the previs cameras.
Also writes ../prompts/stepB_drawings.csv (the Step B drawing list) and ../prompts/00_总则.md.
"""
import os
import csv
import common as C

OUT = os.path.join(C.OUT, "prompts")

BEAT_ZH = {1: "一拍一（on 1s）", 2: "一拍二（on 2s）", 3: "一拍三（on 3s）", "hold": "停格（止め）",
           "slow": "顿帧／停顿：0.01 倍速微动（ヒットストップ，不是死帧）", "card": "文字卡"}


def beats_zh(a, b):
    out = []
    for s0, s1, bt in C.BEATS:
        lo, hi = max(a, s0), min(b, s1)
        if lo < hi:
            out.append(f"{lo}–{hi - 1}：{BEAT_ZH[bt]}")
    return "；".join(out)


STYLE = ("日本 TV／剧场动画的手绘赛璐璐风格（セル画調／2D cel animation）。线稿干净、有粗细变化（主线粗、内线细）；"
         "上色为平涂色块加两阶影（一影＋二影，ハード影），影子边缘硬、不渐变；高光只在金属刀身和眼睛上用小块硬高光。"
         "整体色调：广场是黄昏（低角度暖色太阳＋冷色天空），领域是近黑的空间里只有白光。")
NEG = ("不要音乐、不要字幕、不要画面文字或标志、不要人声；"
       "不要三渲二／3DCG 感（toon shader 的均匀描边、CG 体积感）、不要塑料质感高光、不要过度平滑的补帧（不要中割插值、不要帧混合拖影、不要动态模糊糊掉停格）；"
       "不要多出来的人物（不要第二个她、不要人群、不要分身），不要改变背景布局和机位。")
NEG_FX = ("领域特效一律不画：光环、星点、法阵、纸垂（结界竖片）、斩痕、切线、霞带、碎片、飞鸟、光点、残像——这些后期直接用 Blender 渲染层合成。")
STOP = "时间停止段：除她以外一切静止，像照片（敌人、尘土、余烬、飞鸟、斩痕全部凝固，零位移）；只有她和她的发梢、衣角在动。"
STOP_EXC = {
    "C05": "例外：广场剥离、镜面海起伏、光环升起是领域本身在展开，照常进行（镜面到 228 才凝固）。",
    "C06": "例外：光环旋转和镜面起伏持续到 228，同帧骤停，之后也完全静止。",
    "C10": "例外：压扁（维度坍缩）是领域作用在凝固世界上，照常进行；压扁完成后保持静止。",
    "C11": "例外：420 切开时敌人和光环沿切面分成两半、错开 0.1 m，之后保持静止。",
    "C14": "588 刀镡碰鞘口时时间恢复，之后一切重新运动。",
}
REPAINT_RULES = ("以输入的灰模 char 层为准：她和敌人的姿势、机位、构图、透视、前后遮挡关系完全保持，不许挪动或改姿势；"
                 "把灰模替换成手绘动画原画（{HERO_DESIGN}／{ENEMY_DESIGN}），保留剪影；"
                 "影子按本镜头重新设计（见下方影子设计），不要照搬灰模的明暗和渲染噪点；"
                 "背景只保留地面（广场石板地或领域镜面＋地平线），建筑由 bg 层另画，特效由 fx 层另合成。")

HERO = "{HERO_DESIGN}（女剑士，身高 1.60 m，太刀＋鞘挂左腰，马尾，短外褂）"
ENEMY = "{ENEMY_DESIGN}（重甲巨人，身高 2.40 m，双手巨斧）"

# key light / shadow per cut (measured from the previs cameras at mid-cut; 'sun' = low dusk sun 12 deg, 'domain' = backlight 20 deg)
SHADOW = {
    "C01": ("太阳（黄昏，仰角约 12°）从画面左侧横向打来", "两人的影子都很长，沿石板地向画面右侧拉出，长度约身高的 4–5 倍；敌人跪下后影子变成一大块压在右侧地面",
            "迎光面（画面左侧）一影少，背光面（右侧）大面积一影＋贴身二影"),
    "C02": ("太阳从画面左后方打来（侧逆光）", "脸的正面大部分落在一影里，左侧脸颊和鼻梁边缘一条亮的轮廓光；刘海在额头和眼睛上方投下硬边影",
            "眼白也分一影；睫毛下沿一条二影"),
    "C04": ("太阳从画面右前方打来（顺光偏侧）", "她和刀的影子向画面左上方（她身后）斜拉出去，落在石板地上，被法阵的圆环压过",
            "脸和身体右侧亮，左侧一影；刀身一条硬高光"),
    "C05": ("前半太阳从画面右前方，随广场剥离逐渐熄灭；后半领域逆光从她身后右上方升起", "地面从石板变成镜面海：先是向左上方的长太阳影，后变成向画面左下（朝镜头）的逆光影，并在镜面里有倒影",
            "人物很小，只需剪影清楚：逆光时轮廓一圈亮边，内部整块一影"),
    "C06": ("领域逆光从她身后右上方打来（光背）", "影子向画面左下方（朝镜头）落在镜面地上，同时镜面里有她的倒影；228 镜面凝固后倒影不再晃",
            "仰拍：她的正面几乎全在一影，只有头顶、肩、刀柄有一圈白色轮廓光（リムライト）"),
    "C07": ("领域逆光从画面左后方打来", "手和刀镡的影子朝画面右下方落在鞘和衣服上；刀镡在拇指上投下一块硬边影",
            "刀镡边缘、拇指指甲、鞘口各有一条细的白色轮廓光；手背一影"),
    "C08": ("领域逆光从她身后右侧", "影子朝画面左下（朝镜头）贴着镜面地拉出，冲刺时影子跟脚走；被分开的凝固尘粒不投影",
            "冲刺姿势正面整块一影，背和发梢一条亮边"),
    "C09": ("领域逆光，镜头环绕时光源相对画面一直在变：始终在她和敌人身后", "影子始终朝镜头方向落在镜面上；敌人的大影子罩住她的脚下",
            "两人都是逆光剪影为主：外轮廓白边，内部一影；出刀瞬间刀身一条硬高光"),
    "C10": ("领域光从画面右侧横向打来", "压扁中的敌人变成没有厚度的纸片，影子也变成一条细线；她跃起后影子留在地面向左上方",
            "压扁的物体改为无高光的平涂（只有一个颜色，没有阴影层次）；她保持正常两阶影"),
    "C11": ("领域逆光从她正后方（画面中央偏上）打来", "她在空中时脚下没有接地影；落地（442）时影子朝画面右下（朝镜头）",
            "最高点停格时整个人是逆光剪影加白边；切开后光环左半发光、右半熄灭（合成），她的脸只被左侧光照亮"),
    "C12": ("领域逆光从画面左后方", "影子朝画面右下（朝镜头）落在镜面上，静止不动", "残心（残心）姿势的剪影清楚，刀身一条硬高光"),
    "C14": ("前段（552–587）领域逆光从画面左后方；588 时间恢复后黄昏太阳从画面右侧回来", "前段影子朝画面右下；588 后影子换成向左拉长的太阳影，地面从镜面变回石板",
            "纳刀动作的手和刀镡在逆光里有白边；590 后脸的右侧被暖光照亮"),
    "C15": ("太阳从画面右侧横向打来（黄昏）", "她走路时影子向画面左下（朝镜头）拉长，随步伐交替；敌人倒地扬起的尘土在地上投出模糊的大影（这里也用硬边）",
            "她的左侧（背光侧）大面积一影＋二影，右侧暖色亮面"),
    "C16": ("太阳从画面右前方", "刘海在额头和眼睑上投下硬边影；闭眼后上眼睑下沿一条二影", "脸右侧暖色亮面，左侧一影；脖子在下巴下方二影"),
}

# per cut: type, story-so-far, character direction, storyboard lines, drawings (frame -> content)
CUTS = {
    "C01": dict(kind="seedance", time="黄昏的废墟广场（石板地、断柱、远处残墙），时间正常流动",
                story="开场：她已经和巨人交过手，巨人的护甲被打破，失去防守。",
                act=[f"{ENEMY}：防守被破，0 帧起向前踉跄，14 帧单膝砸地（地面扬尘），30 帧巨斧脱手落地。",
                     f"{HERO}：远远站在画面深处，几乎不动，只有发梢和衣角被风吹动。",
                     "环境：尘土、余烬在风里一直飘（速度不为 0），3–5 只飞鸟在广场上空飞（鸟和余烬后期合成）。"],
                board="极远景，24 mm 低机位，缓慢推近；巨人在前景右侧占大块，她在深处很小。",
                drawings={0: "巨人防守被破、身体前倾的瞬间", 35: "巨人单膝跪地、巨斧落在地上；她在深处站立"}),
    "C02": dict(kind="swap", time="同一黄昏，时间正常流动",
                story="巨人跪下。她看着它，准备结束这场战斗。",
                act=[f"{HERO}：眼部特写。头慢慢歪 17°，只动眼睑、发梢和嘴：嘴唇微张、吸一口气（“阿”）。"],
                board="眼部大特写，85 mm，机位不动。",
                drawings={36: "眼睛平视前方，嘴闭着", 48: "嘴唇刚张开、吸气，发梢被风轻轻抬起", 59: "头歪到 17°，嘴唇微张"}),
    "C04": dict(kind="seedance", time="黄昏广场；72–107 时间流动，108 帧时间停止（画面后期降饱和，飞鸟冻结，声音全断）",
                story="她决定发动领域。",
                act=[f"{HERO}：持刀垂下（72），刀尖滴下一颗光点（78 离开刀尖、84 落在她脚前约 0.5 m，光点后期合成），她的视线跟着光点；"
                     "随后左手结印、刀竖在身前（96 起），108 时间停止时保持结印姿势不动。",
                     f"{ENEMY}：跪在她身后右侧，0–107 有呼吸起伏，108 起完全凝固。",
                     "法阵从光点落点开始沿圆周一笔画出再扩到 6 m，外缘一圈纸垂——全部后期合成，视频里地面保持干净。"],
                board="中景，50 mm，机位缓慢上升。",
                drawings={72: "持刀垂下，看着刀尖", 119: "结印姿势，刀竖在身前，时间已停止"}),
    "C05": dict(kind="seedance-bg", time="时间停止中（120–191）：广场像六层纸一样一层层剥离飞走，露出领域：镜面地面（刚出现时像海面一样起伏 2–5 cm）和远处地平线",
                story="领域展开。",
                act=["视频只生成背景板（bg）：广场各层剥离、镜面海起伏、地平线出现；画面里没有人物。",
                     f"人物另行合成：{HERO} 很小（只占画面约 2%），一拍三把刀收进鞘；{ENEMY} 跪着凝固。用 char 层和 ID 蒙版在合成里放人。",
                     "层与层之间的霞带、升起的光环属于特效，后期合成。"],
                board="极远景，24→30 mm，机位后拉并升高。",
                drawings={120: "背景板：广场刚开始剥离（无人物）", 191: "背景板：领域全貌，镜面地面和地平线（无人物）"},
                extra={160: "小人物原画（合成用）：收刀中段，剪影清楚", 191: "小人物原画（合成用）：刀已入鞘，站定"}),
    "C06": dict(kind="swap", time="领域内，时间停止中",
                story="领域完成。她站在镜面上，巨人远远凝固着。",
                act=[f"{HERO}：持鞘静立（神前的站姿），只有发梢和衣角动；224、228 两声附け之后，228 起发梢也静下来。",
                     f"{ENEMY}：远处跪姿凝固，零位移。",
                     "光环在她身后旋转、228 骤停，镜面同帧凝固（特效与镜面波纹后期合成）。"],
                board="低机位仰拍，26 mm，机位不动。",
                drawings={192: "持鞘静立，发梢在动", 228: "光环骤停同帧：发梢落定，姿势不变"}),
    "C07": dict(kind="swap", time="领域内，时间停止中",
                story="她准备出刀。",
                act=[f"{HERO}：左手握鞘，拇指推刀镡（240“嗒”，鲤口切开），刀被推出约 2 cm 露出刀根；右手从上方移来，258 握住刀柄。",
                     "手要读得出：拇指和四指分开，刀镡是有厚度的圆盘。"],
                board="大特写，60 mm，从她左侧略高处平看刀镡和左手，机位不动。",
                drawings={240: "拇指压在刀镡上（“嗒”），右手还在画外上方", 249: "刀镡被推出、露出刀根，拇指伸直", 258: "右手握住刀柄"}),
    "C08": dict(kind="seedance", time="领域内，时间停止中",
                story="出刀前的突进。",
                act=[f"{HERO}：264–265 压低蓄力，266–271 冲刺穿过凝固在空中的尘粒（尘粒被她分开），272–287 甩到第一刀的准备位。",
                     f"{ENEMY}：凝固不动。",
                     "冲刺留下的冻结残影后期合成，视频里只画一个她。"],
                board="中景，38 mm，镜头横向快甩（whip pan）跟上她。",
                drawings={264: "蓄力压低的起跑姿势", 287: "到达第一刀的准备位"}),
    "C09": dict(kind="seedance", time="领域内，时间停止中",
                story="停止的时间里连砍四刀，伤害全部挂起，敌人没有任何反应。",
                act=[f"{HERO}：四刀，命中帧 300、312、324、336；每一刀髋部先转、刀尖晚 2 帧到位；命中后顿 3 帧（0.01 倍速微动，不是死帧）。",
                     f"{ENEMY}：完全凝固，被砍中也不动。",
                     "每一刀留在空中的斩痕和她的冻结残影都后期合成。"],
                board="镜头绕凝固的敌人连续环绕，28 mm。",
                drawings={288: "第一刀前的准备姿势", 347: "第四刀砍完后的随势姿势"}),
    "C10": dict(kind="seedance", time="领域内，时间停止中",
                story="维度坍缩：凝固的敌人、斩痕和碎片被压成纸一样薄。",
                act=["348–384：敌人和周围的东西沿视线方向被压扁到 5% 厚度，变成无高光的平涂纸片。",
                     f"{HERO}：一拍二，下蹲蓄力后高高跃起。"],
                board="镜头环绕 180° 并上升，32 mm。",
                drawings={348: "下蹲蓄力，敌人还是立体的", 407: "她跃到高处，下方敌人已是纸片"}),
    "C11": dict(kind="seedance", time="领域内，时间停止中",
                story="最后一刀：切开。",
                act=[f"{HERO}：408–416 最高点停格（0.01 倍速微动），417–419 三帧下劈，420 切开（顿 4 帧），442 落地，之后一拍一起身。",
                     f"{ENEMY}：被一条线切成左右两半，两半沿切面错开 0.1 m，仍然凝固。",
                     "421–424 的冲击帧（白帧、剪影帧）后期做；切线后期合成。"],
                board="镜头跟着她下落，32 mm。",
                drawings={408: "最高点举刀", 479: "落地后起身，背对切开的敌人"}),
    "C12": dict(kind="single", time="领域内，时间停止中，绝对安静",
                story="止め絵：一切静止。",
                act=[f"{HERO}：残心姿势，完全静止。", f"{ENEMY}：切开、凝固。"],
                board="中景，40 mm；合成里推近 5%。",
                drawings={480: "残心姿势的止め絵"}),
    "C14": dict(kind="seedance", time="552–587 领域内、时间停止；588 刀镡碰鞘口＝时间恢复；590 所有斩击同时落下",
                story="纳刀。挂起的伤害在时间恢复时一起结算。",
                act=[f"{HERO}：纳刀——先举刀、刀尖向下对准鞘口，前 2/3 一拍二慢推，最后 4 帧一拍一推到底，588 刀镡碰鞘口（“咔”）。",
                     f"{ENEMY}：590 护甲沿切面裂开。",
                     "588 起广场各层飞回原位（背景）；光环右半 588 先碎、左半晚 7 帧再碎，碎片像落花一样缓落（特效后期合成）；590 起镜头开始震动。"],
                board="中近景，40 mm。",
                drawings={552: "残心收势，开始纳刀", 599: "刀已入鞘，广场回来、敌人裂开"}),
    "C15": dict(kind="seedance", time="黄昏广场，时间正常流动",
                story="结算之后。",
                act=[f"{ENEMY}：分四个阶段倒下——590 护甲裂开；600–620 跪姿失去支撑；约 630 倒地扬尘；672 尘埃落定。",
                     f"{HERO}：一拍三，转身走开，不回头；左手扶鞘。",
                     "飞鸟恢复飞行、飞出画面（后期合成）。"],
                board="全景跟拍她，32 mm，机位后拉并升高；震动小幅、低频。",
                drawings={600: "她开始迈步，敌人跪姿开始失去支撑", 671: "她走远，敌人倒在地上、尘土落定"}),
    "C16": dict(kind="swap", time="黄昏，时间正常流动",
                story="结束。",
                act=[f"{HERO}：脸部特写，闭眼、闭口（“吽”）。", "最后的光点（和 C04 是同一颗）向斜上方 45° 微移后熄灭（696），配极轻的落点声——光点后期合成。"],
                board="脸部特写，85 mm，机位不动；696 之后停格到结尾。",
                drawings={672: "脸部特写，嘴微张", 684: "眼睛正在闭上", 696: "眼睛闭上、嘴闭上（“吽”），之后停格"}),
}

KIND_ZH = {"seedance": "Seedance 视频（灰模参考视频＋首尾帧重绘）", "seedance-bg": "Seedance 视频（只生成背景板；人物用 char 层＋ID 蒙版合成）",
           "swap": "2–3 张原画，按一拍三换画（合成里做，不用视频生成）", "single": "一张原画，合成里推镜"}


def section(title, lines):
    return [f"### {title}", ""] + lines + [""]


def six(cid, c, s, e, focus=None):
    key, sh, form = SHADOW[cid]
    stop = (s < C.TIME_STOP[1] and e > C.TIME_STOP[0])
    out = []
    out += section("1. 风格", [STYLE])
    tl = [c["time"], "", "**影子设计（本镜头单独设计，两阶影、边缘硬）**", f"- 主光：{key}。", f"- 影子形状和落点：{sh}。", f"- 人物上的影：{form}。"]
    out += section("2. 场景与时间", tl)
    out += section("3. 前情提要", [c["story"]])
    pl = [f"- {x}" for x in c["act"]] + [f"- 拍数（exposure_sheet.csv）：{beats_zh(s, e)}。"]
    if stop:
        pl.append(f"- （{max(s, C.TIME_STOP[0])}–{min(e, C.TIME_STOP[1]) - 1} 帧）{STOP}" + (STOP_EXC.get(cid, "")))
    if focus:
        pl.append(f"- 本张：{focus}")
    out += section("4. 人物指示", pl)
    out += section("5. 禁止项", [f"- {NEG}", f"- {NEG_FX}"])
    out += section("6. 分镜", [c["board"]])
    return out


def write_cut(cid, c):
    cut = [x for x in C.CUTS if x[0] == cid][0]
    s, e = cut[1], cut[2]
    L = [f"# {cid}（{s}–{e - 1} 帧，{e - s} 帧 = {(e - s) / C.FPS:.2f} s）", "",
         f"- 处理方式：{KIND_ZH[c['kind']]}", f"- 拍数：{beats_zh(s, e)}", f"- 焦距：{cut[5]} mm；分镜见第 6 段", ""]
    if c["kind"] in ("seedance", "seedance-bg"):
        ref = f"seedance_refs/{cid}_ref.mp4" if c["kind"] == "seedance" else "seedance_refs/C05_bg_ref.mp4（另有 C05_ref.mp4 人物参考、C05_idmask_ref.mp4 蒙版）"
        L += [f"- 参考视频：`{ref}`，96 帧（4.0 s），cut 本体放在中间，前后为同机位停格余量（见 seedance_refs.csv）。", ""]
        src = "灰模 bg 层（无人物）" if c["kind"] == "seedance-bg" else "灰模 char 层"
        L += ["## 一、视频提示词（Seedance）", "", f"输入：参考视频（{src}，只给动作和机位，不给光影和质感）＋首尾两张重绘关键帧。", ""]
        L += six(cid, c, s, e)
        for f, what in c["drawings"].items():
            layer = "bg" if c["kind"] == "seedance-bg" else "char"
            L += [f"## 关键帧重绘（GPT）：f{f:04d} — {what}", "",
                  f"输入：`keyframes_layers/{f:04d}_{cid}_{layer}.png`（参考：同名 _bg / _fx）。", "", f"**重绘规则**：{REPAINT_RULES}", ""]
            L += six(cid, c, s, e, focus=what)
        for f, what in c.get("extra", {}).items():
            L += [f"## 合成用小人物原画（GPT）：f{f:04d} — {what}", "",
                  f"输入：`keyframes_layers/{f:04d}_{cid}_char.png` ＋ `{f:04d}_{cid}_id.png`（ID 蒙版：红=她，绿=敌人，蓝=刀）。", "",
                  f"**重绘规则**：{REPAINT_RULES} 只画人物，背景留空（纯色），按 ID 蒙版的位置和大小合成。", ""]
            L += six(cid, c, s, e, focus=what)
    else:
        L += ["## 原画清单", ""] + [f"- f{f:04d}：{w}" for f, w in c["drawings"].items()] + [""]
        if c["kind"] == "swap":
            L += ["换画规则：每张原画从它的帧号开始一直保持到下一张；换画只发生在一拍三的格子上。光环、星点等特效在合成里按帧动。", ""]
        for f, what in c["drawings"].items():
            L += [f"## 原画重绘（GPT）：f{f:04d} — {what}", "",
                  f"输入：`keyframes_layers/{f:04d}_{cid}_char.png`（参考：同名 _bg / _fx）。", "", f"**重绘规则**：{REPAINT_RULES}", ""]
            L += six(cid, c, s, e, focus=what)
    open(os.path.join(OUT, f"{cid}.md"), "w", encoding="utf-8").write("\n".join(L))


def write_index():
    L = ["# 提示词草稿总则（Step B）", "",
         "- 每个 cut 一个文件；每条提示词按 ADK 六段写：风格、场景与时间、前情提要、人物指示、禁止项、分镜。",
         "- 角色外观未定：统一用占位符 `{HERO_DESIGN}`、`{ENEMY_DESIGN}`，定稿后全局替换。",
         "- 影子：每个 cut 单独写主光方向、影子形状和落点；一律两阶影、硬边（11-29 那次失败是影子太扁平）。主光方向是从灰模机位实测的（广场＝黄昏太阳，仰角 12°；领域＝光背逆光，仰角 20°）。",
         "- 时间停止段（108–587）：" + STOP,
         "- 合成分工：光环、星点、法阵、纸垂、斩痕、切线、霞带、碎片、飞鸟、光点用 Blender 渲染层（fx）；残像在合成里复制命中帧的她、半透明叠上（见 afterimages.json）；时间停止段的降饱和、冲击帧、震屏都在合成里做。",
         "- C03、C13 是文字卡，不生成。", "",
         "## 禁止项（每条提示词都带）", "", f"- {NEG}", f"- {NEG_FX}", "",
         "## 重绘规则（GPT 关键帧／原画）", "", REPAINT_RULES, ""]
    open(os.path.join(OUT, "00_总则.md"), "w", encoding="utf-8").write("\n".join(L))
    for cid, what in (("C03", "文字卡 #1"), ("C13", "文字卡 #2")):
        cut = [x for x in C.CUTS if x[0] == cid][0]
        open(os.path.join(OUT, f"{cid}.md"), "w", encoding="utf-8").write(
            f"# {cid}（{cut[1]}–{cut[2] - 1} 帧）\n\n- 处理方式：不生成，合成里做（{what}，字和底色待定）。\n")


def write_drawings_csv():
    rows = []
    for cid, c in CUTS.items():
        for f, what in c["drawings"].items():
            layer = "bg" if c["kind"] == "seedance-bg" else "char"
            role = {"seedance": "Seedance 首/尾关键帧", "seedance-bg": "Seedance 背景板首/尾帧", "swap": "换画原画", "single": "止め絵原画"}[c["kind"]]
            rows.append(dict(cut=cid, kind=c["kind"], frame=f, role=role, content=what, input=f"keyframes_layers/{f:04d}_{cid}_{layer}.png"))
        for f, what in c.get("extra", {}).items():
            rows.append(dict(cut=cid, kind=c["kind"], frame=f, role="合成用小人物原画", content=what, input=f"keyframes_layers/{f:04d}_{cid}_char.png"))
    with open(os.path.join(OUT, "stepB_drawings.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    write_index()
    for cid, c in CUTS.items():
        write_cut(cid, c)
    rows = write_drawings_csv()
    print("prompts written:", len(CUTS) + 3, "files;", len(rows), "drawings")


if __name__ == "__main__":
    main()
