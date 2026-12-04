"""Wrap-up item 1: stage the archive folder finisher/ (for the GitHub branch) and write its README.md.

python stage_archive.py DEST          (DEST/finisher/ is created; nothing outside it is touched)

Copies scripts + project + videos + images + sound + briefs + small wrap-up outputs; leaves out 1080p frames,
passes, frame sequences and logs (all re-renderable).  Enforces <= 50 MB per file and <= 100 MB in total.
"""
import os
import re
import sys
import json
import glob
import shutil
import platform
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
O = os.path.abspath(os.path.join(HERE, ".."))
MAX_FILE, MAX_TOTAL = 50 * 2 ** 20, 100 * 2 ** 20

TOP = ["finisher_previs.blend", "cameras.json", "exposure_sheet.csv", "checks.json", "checks.md",
       "finisher_A_brief_v1.md", "finisher_A_brief_v2.md", "finisher_A_brief_v3.md", "finisher_A_wrapup.md",
       "previs_review_30s.mp4", "previs_clean_30s.mp4", "clean_seg01.mp4", "clean_seg02.mp4", "clean_seg03.mp4",
       "daily_cut_8s.csv", "daily_cut_8s_preview.mp4", "contact_sheet.png", "keyposes_contact.png", "probe_test.png",
       "temp_audio.wav", "afterimages.json", "seedance_refs.csv", "c07_silhouette.json", "c07_silhouette_strip.png"]
DIRS = {"prompts": ("*.md", "*.csv"), "seedance_refs": ("*.mp4",),
        "tools_test": ("*.json", "*.txt", "l0/*.png", "l0/*.json", "camera_compare_*/*.json", "camera_compare_*/overlay_sheet.png")}


def sh(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, shell=True).stdout.strip()
    except Exception:
        return ""


def render_times():
    """Durations per render call from the logs ('RENDER DONE mode n Ns'), plus the step clock of the wrap-up queue."""
    rows = []
    for log in ("_render_part1.log", "_render_fixup.log", "_render_part2.log", "_render_wrapup_run1.log", "_render_wrapup.log"):
        p = os.path.join(HERE, log)
        if not os.path.exists(p):
            continue
        last_prog = None
        for line in open(p, errors="replace"):
            m = re.match(r"RENDER DONE (\w+) (\d+) (\d+)s", line)
            if m:
                rows.append(dict(log=log, mode=m.group(1), frames=int(m.group(2)), seconds=int(m.group(3))))
                last_prog = None
            m = re.match(r"\[(\w+)\] (\d+)/(\d+) f\d+ (\d+)s", line)
            if m:
                last_prog = dict(log=log, mode=m.group(1), frames=int(m.group(2)), seconds=int(m.group(4)), interrupted=True)
        if last_prog and log == "_render_wrapup_run1.log":
            rows.append(last_prog)     # the queue run that was killed by the worker restart
    return rows


def tools_summary():
    T = os.path.join(O, "tools_test")
    out = []
    try:
        rows = json.load(open(os.path.join(T, "l0", "l0_selftest.json")))
        out.append("- L0 洗图（3 张 1080p 灰模关键帧）：平坦区高频 RMS " + "；".join(
            f"{r['image']} {r['flat_hf_rms_before']}→{r['flat_hf_rms_after']}" for r in rows) + "（8-bit 灰阶）；强边缘梯度基本不变（"
            + "、".join(f"{r['edge_grad_before']}→{r['edge_grad_after']}" for r in rows) + "）。")
    except Exception:
        pass
    try:
        b = json.load(open(os.path.join(T, "beat_selftest_masked.json")))
        bad = [f"{r['cut']} {r['frames']}（律表 {r['expected']}，测得 {r['measured']}）" for r in b["runs"] if not r["match"]]
        out.append(f"- 拍数测量（previs_clean_30s.mp4 + ID 蒙版）：{b['runs_matching']}/{b['runs_total']} 个拍数段与律表一致，"
                   f"可判定的 {b['per_frame_judged']} 帧里没有一帧在格子外换画（{b['per_frame_no_off_grid_change']}）。不一致的：{'；'.join(bad)}。"
                   "原因：这些段镜头在快速环绕/下落/后拉（每帧 16–37 级灰度的镜头变化），或主角只占画面 2%，单靠像素分不出“人物停格”和“镜头在动”。")
    except Exception:
        pass
    try:
        a = json.load(open(os.path.join(T, "camera_compare_aligned", "lock_scores.json")))
        o = json.load(open(os.path.join(T, "camera_compare_offset12", "lock_scores.json")))
        import statistics
        ma = statistics.median([r["median_px"] for r in a if r.get("median_px") is not None])
        mo = statistics.median([r["median_px"] for r in o if r.get("median_px") is not None])
        out.append(f"- 机位比对：线稿叠干净版，线稿到画面边缘的中位距离 {ma} px（960×540）；故意错开 12 帧时 {mo} px。")
    except Exception:
        pass
    try:
        i = json.load(open(os.path.join(T, "iou_c05_png_vs_mp4.json")))
        out.append(f"- 蒙版 IoU：C05 ID 蒙版 PNG 对 C05_idmask_ref.mp4（参考视频帧 i = 胶片帧 108+i）逐帧 IoU 平均 {i['mean']}，最低 {i['min']}（只有压缩误差）。")
    except Exception:
        pass
    return "\n".join(out)


def readme(times):
    def tsum(log=None, mode=None):
        return sum(r["seconds"] for r in times if (log is None or r["log"] == log) and (mode is None or r["mode"] == mode))
    v3 = [r for r in times if r["log"] in ("_render_part1.log", "_render_fixup.log", "_render_part2.log")]
    wr = [r for r in times if r["log"].startswith("_render_wrapup")]
    lines_v3 = "\n".join(f"| v3 | {r['mode']} | {r['frames']} | {r['seconds'] / 60:.1f} |" for r in v3)
    lines_wr = "\n".join(f"| 收尾 | {r['mode']}{'（被会话重启打断的部分，约）' if r.get('interrupted') else ''} | {r['frames']} | {r['seconds'] / 60:.1f} |" for r in wr)
    pyv = platform.python_version()
    ff = sh("ffmpeg -version | head -1")
    return f"""# finisher/ — 处决演出 Step A 白模预演（v3 + 收尾）

30 秒（720 帧 @24 fps）原创日式动画处决演出的 Blender 灰模预演，用于 Step B（关键帧重绘 + Seedance 视频生成）。
所有画面、几何体、材质、动画和声音都由本目录 `scripts/` 里的程序生成，没有使用任何第三方素材。

## 目录

| 路径 | 内容 |
|---|---|
| `finisher_previs.blend` | Blender 工程（由 `scripts/build.py` 生成，所有动画都烘成关键帧） |
| `previs_review_30s.mp4` | 叠字审片版（cut/帧号/拍数/时间状态/事件/挂起伤害，带临时音轨） |
| `previs_clean_30s.mp4`, `clean_seg01–03.mp4` | 干净版（无文字/辅助线/冲击帧标记），三段各 240 帧 |
| `daily_cut_8s.csv`, `daily_cut_8s_preview.mp4` | 日常版 8 s 剪辑表和预览 |
| `exposure_sheet.csv` | 律表：逐帧 cut、拍数、采样帧、时间状态、事件、声音、焦距 |
| `cameras.json` | 每个 cut 的镜头运动和 12 处“3Dのウソ”作弊记录 |
| `checks.json`, `checks.md` | 全部验收的实测数字（原第 7 节、v2、v3、G7、收尾） |
| `contact_sheet.png`, `keyposes_contact.png` | 联系表；一拍三段落每 3 帧的剪影表 |
| `c07_silhouette_strip.png`, `c07_silhouette.json` | C07“拇指推刀镡”剪影验收 |
| `probe_test.png` | 刀镡处高反射小球的反射测试 |
| `temp_audio.wav` | 程序合成的临时音轨（声音先行） |
| `afterimages.json` | 残像清单：每个残像出现帧、对应命中帧、在哪些关键帧可见 |
| `seedance_refs.csv`, `seedance_refs/*.mp4` | 9 个 Seedance cut 的 4.0 s 灰模参考视频（char 层内容，cut 居中、前后同机位停格） |
| `prompts/` | 每个 cut 的提示词草稿（ADK 六段）和 `stepB_drawings.csv` 原画清单 |
| `tools_test/` | 工具自测结果（L0 洗图、拍数测量、机位比对） |
| `finisher_A_brief_v1.md` … `finisher_A_wrapup.md` | 所有 brief 原文 |
| `scripts/` | 全部源程序（见下） |

没有放进来的（都能用脚本重渲）：1080p 关键帧、ID/深度/线稿 passes、分层关键帧 `keyframes_layers/`、逐帧序列、渲染日志。

## 依赖和版本

- Python {pyv}，Blender 用 PyPI 官方 `bpy` 4.5.17（无界面运行）；`numpy` 1.26.4，`Pillow`（PIL）13.0.0
- {ff}
- 渲染器：Cycles CPU（无 GPU；无界面环境下 Workbench/Eevee 缺 libEGL 无法用），OIDN 降噪，AgX 色彩
- 叠字用的系统字体：文泉驿正黑 `wqy-zenhei.ttc`（GPL v2 + 字体嵌入例外），只用于在审片版画面里写字，字体文件本身不在本目录

```bash
python3.11 -m venv .venv_bpy && .venv_bpy/bin/pip install bpy==4.5.17 numpy==1.26.4 pillow
```

## 从脚本重新生成全部输出

在 `scripts/` 里运行（`PY=.venv_bpy/bin/python`；输出写到上一级目录）：

| 步骤 | 命令 | 产物 |
|---|---|---|
| 1 建工程 | `$PY build.py` | `finisher_previs.blend`、`exposure_sheet.csv`、`cameras.json`（约 7 s） |
| 2 ID 蒙版（构图验收） | `$PY render.py id ../frames/id_lo all 320 180 1` | `frames/id_lo/` |
| 3 成片帧 | `$PY render.py beauty ../frames/beauty all 960 540 10`；`$PY render.py id ../frames/id960 421-424 960 540 1` | `frames/beauty/`、冲击帧剪影 |
| 4 关键帧和 passes | `KF=$($PY keyframes.py \\| tail -1)`；`$PY render.py beauty ../keyframes $KF 1920 1080 16`；`render.py id/depth/line ../passes/<mode> $KF 1920 1080 1` | `keyframes/`、`passes/` |
| 5 分层关键帧 | `$PY layers.py keyframes 12` | `keyframes_layers/{{帧}}_{{cut}}_{{char,fx,bg}}.png`（C05 另有 `_id`）、`afterimages.json` |
| 6 Seedance 参考 | `$PY layers.py seedance 10` | `seedance_refs/*.mp4`、`seedance_refs.csv` |
| 7 C07 剪影验收 | `$PY c07_silhouette.py` | `c07_silhouette.json`、`c07_silhouette_strip.png` |
| 8 剪辑和声音 | `$PY post.py` | 两版 30 s 视频、三段切片、临时音轨、联系表、日常版 |
| 9 验收 | `$PY checks.py && $PY checks_md.py` | `checks.json`、`checks.md` |
| 10 提示词 | `$PY make_prompts.py` | `prompts/` |

一键：`render_wrapup.sh`（步骤 5→6→3→4→7，可断点续渲：`SKIP_EXISTING=1` 时跳过已有帧），之后跑步骤 8–10。
图层定义（`render.py` 的 char / fx / bg 模式）：
- char：人物、地面、投影和天空，保留场景光。
- fx：领域特效，RGBA 透明背景，人物和地面作 holdout。
- bg：去掉人物的场景。

### 工具（`scripts/tools/`，纯 numpy + Pillow + ffmpeg）

- `l0_smooth.py`：L0 梯度最小化洗图（Xu et al. 2011），默认 λ=0.001、κ=2、β_max=1e5；“缩 60% + ESRGAN”只留了接口 `downscale_upscale()`。
- `beat_measure.py`：逐帧判断新画还是保持，按律表的拍数段统计一拍几并对比；可给 ID 蒙版只看人物。
- `camera_compare.py`：把 1080p 线稿叠到任意视频帧上（附“线稿到画面边缘的距离”机位分数）；两组蒙版逐帧 IoU。

## 各步渲染时长（本机 4 核 CPU 实测，分钟）

| 轮次 | 模式 | 帧数 | 分钟 |
|---|---|---|---|
{lines_v3}
{lines_wr}

合计：v3 {tsum(None) and sum(r['seconds'] for r in v3) / 60:.0f} 分钟；收尾 {sum(r['seconds'] for r in wr) / 60:.0f} 分钟（另：`build.py` 约 7 s，`post.py` 约 3.5 分钟，`checks.py` 约 0.5 分钟）。

## 工具自测结果（`tools_test/`）

{tools_summary()}

## 许可和素材

所有几何体（人偶、刀、鞘、敌人、广场、领域道具）、材质、动画、粒子和临时音轨都由本目录脚本程序生成，没有第三方模型、贴图、声音或角色。
唯一外部资源是渲染叠字用的系统字体文泉驿正黑（GPL v2 + 字体嵌入例外），未随本目录分发。
"""


def main():
    dest = os.path.join(sys.argv[1], "finisher")
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(dest)
    copied = []

    def cp(src, rel):
        dst = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        copied.append((rel, os.path.getsize(dst)))

    for f in TOP:
        p = os.path.join(O, f)
        if os.path.exists(p):
            cp(p, f)
        else:
            print("MISSING", f)
    for d, pats in DIRS.items():
        for pat in pats:
            for p in sorted(glob.glob(os.path.join(O, d, pat))):
                cp(p, os.path.relpath(p, O))
    for p in sorted(glob.glob(os.path.join(HERE, "*.py")) + glob.glob(os.path.join(HERE, "*.sh")) + glob.glob(os.path.join(HERE, "tools", "*.py"))):
        cp(p, os.path.join("scripts", os.path.relpath(p, HERE)))
    times = render_times()
    json.dump(times, open(os.path.join(dest, "scripts", "render_times.json"), "w"), indent=1)
    copied.append(("scripts/render_times.json", os.path.getsize(os.path.join(dest, "scripts", "render_times.json"))))
    open(os.path.join(dest, "README.md"), "w", encoding="utf-8").write(readme(times))
    copied.append(("README.md", os.path.getsize(os.path.join(dest, "README.md"))))
    big = [(r, s) for r, s in copied if s > MAX_FILE]
    total = sum(s for _, s in copied)
    print(f"staged {len(copied)} files, total {total / 2 ** 20:.1f} MB, largest {max(s for _, s in copied) / 2 ** 20:.1f} MB")
    if big or total > MAX_TOTAL:
        print("SIZE LIMIT EXCEEDED", big, total)
        sys.exit(1)
    json.dump(sorted(copied), open(os.path.join(sys.argv[1], "staged_files.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
