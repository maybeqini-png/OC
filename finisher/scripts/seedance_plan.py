"""One action per Seedance generation (brief v1 2, FRAN-LOCK: "each generation handles one action").

Split in time where the same character does two things in a row (the boundary is a held / hit-stop frame that both
segments share and that is a Step B drawing); split by layer where two subjects act at the same time independently
(hero-only and enemy-only grey references, composited with the ID mask). An action plus the reaction it causes in
the same instant (B01, B16) stays one generation. Frames are global, [in, out).
"""
# (segment id, in, out, layer, action - the one thing this generation does)
PLAN = {
    "A03": [("A03", 108, 168, "char", "她走上参道")],
    "A06": [("A06", 228, 300, "char", "MUTE 慢慢站起来")],
    "B01": [("B01", 360, 396, "char", "MUTE 横扫一斧，她后仰半步让过（一次交手：动作＋反应）")],
    "B03": [("B03a", 444, 457, "char", "她用带鞘的刀敲它的手腕"), ("B03b", 456, 492, "char", "她用带鞘的刀敲它的膝盖")],
    "B04": [("B04a", 492, 511, "char", "她踩着斧柄跑上去，用鞘尾点在头盔上"), ("B04b", 510, 540, "char", "她从头盔上翻到它身后落地")],
    "B08": [("B08", 624, 672, "char", "她被打飞，撞上柱子滑落（一个被动的连续动作）")],
    "B13": [("B13a", 852, 901, "char", "她解下刀绳，叼住一头"), ("B13b", 900, 948, "char", "她把绳子系成襷，袖子束到肘上")],
    "B16": [("B16", 1008, 1056, "char", "她迎上一步，用鞘尾把挥来的斧头弹开（一次交手：动作＋反应）")],
    "C01": [("C01", 1080, 1116, "char", "MUTE 失衡，单膝砸地（斧头落进石板是道具的下落，不是第二个动作）")],
    "C04": [("C04", 1152, 1200, "char", "她用鞘尾一笔画円相（光点由 fx 层合成，不生成）")],
    "C05": [("C05", 1200, 1272, "bg", "内陣在空场上铺开（只生成背景板，人物由 char 层合成）")],
    "C08": [("C08", 1344, 1368, "char", "她压低身子冲刺到第一刀的位置")],
    "C09": [("C09a", 1368, 1381, "char", "第一刀"), ("C09b", 1380, 1393, "char", "第二刀"),
            ("C09c", 1392, 1405, "char", "第三刀"), ("C09d", 1404, 1428, "char", "第四刀")],
    "C10": [("C10h", 1428, 1488, "hero", "她下蹲蓄力，高高跃起"), ("C10e", 1428, 1488, "enemy", "凝固的敌人被压扁进大絵馬")],
    "C11": [("C11a", 1488, 1501, "char", "她从最高点下劈一刀"), ("C11b", 1500, 1560, "char", "她落地、站起")],
    "C14": [("C14a", 1632, 1639, "char", "一个小小的血振り"), ("C14b", 1638, 1680, "char", "纳刀")],
    "C15": [("C15h", 1680, 1752, "hero", "她走开，不回头"), ("C15e", 1680, 1752, "enemy", "巨人分四段倒下")],
}
BOUNDARY_DRAWINGS = {456: "B03 鞘敲中手腕（接触帧）", 510: "B04 鞘尾点在头盔上（最高点停）", 900: "B13 襷绕过双肩（停格）",
                     1380: "C09 第一刀命中（顿帧）", 1392: "C09 第二刀命中（顿帧）", 1404: "C09 第三刀命中（顿帧）",
                     1500: "C11 一刀切开（顿帧）", 1638: "C14 血振り甩出后（停）"}


def segments():
    return [s for v in PLAN.values() for s in v]
