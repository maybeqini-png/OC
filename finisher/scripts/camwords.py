"""Camera words in the Step B model prompts (brief v1 2: with a grey-model reference the prompt carries content,
style and mood only - the camera comes from the previs). Scans the prompt sections (### blocks) of prompts/*.md."""
import os
import re
import sys

CAM = ["特写", "大特写", "极特写", "近景", "中近景", "中景", "全景", "远景", "大全景", "广角", "长焦", "焦距", "镜头", "机位", "分镜",
       "推镜", "拉镜", "慢推", "后拉", "推近", "拉远", "摇镜", "甩镜", "横摇", "跟拍", "环绕", "俯拍", "仰拍", "俯视", "仰视", "鸟瞰", "主观镜头",
       "固定机位", "手持", "变焦", "景深", "对焦", "运镜", "镜头", "构图", "mm", "close-up", "wide shot", "dolly", "pan", "tilt", "zoom",
       "orbit", "tracking", "whip", "POV", "crane"]
WORD = re.compile("|".join(sorted({re.escape(w) for w in CAM}, key=len, reverse=True)), re.I)


def prompt_sections(text):
    """The text that goes to a model: the ### numbered blocks; headers and file notes for humans are skipped."""
    out, keep = [], False
    for line in text.splitlines():
        if line.startswith("### "):
            keep = True
            continue
        if line.startswith("**重绘规则**"):        # the repaint instruction goes to the image model too
            out.append(line)
            continue
        if line.startswith("## ") or line.startswith("# "):
            keep = False
            continue
        if keep:
            out.append(line)
    return "\n".join(out)


def scan(d):
    hits = {}
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".md"):
            t = prompt_sections(open(os.path.join(d, fn), encoding="utf-8").read())
            m = [x.group(0) for x in WORD.finditer(t)]
            if m:
                hits[fn] = m
    return hits


if __name__ == "__main__":
    h = scan(sys.argv[1])
    tot = sum(len(v) for v in h.values())
    from collections import Counter
    print("files", len(h), "hits", tot, Counter(w.lower() for v in h.values() for w in v).most_common(40))
