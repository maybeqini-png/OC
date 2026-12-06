# finisher/ — XIYIN 战斗场面 Step A 白模预演（v4.1）

75 秒（1800 帧 @24 fps）原创日式动画战斗场面的 Blender 灰模预演：序（0–359）、破（360–1079）、急（1080–1799 = 原 30 秒处决，帧号整体 +1080）。
用于 Step B（关键帧重绘、换画原画、Seedance 视频生成）。画面、几何体、材质、动画都由 `scripts/` 里的程序生成；
临时音轨只用真实录音（见 `audio/`，由主窗口整理），本目录不含任何录音文件。

设计依据：`design/combat_scene_v1.md`、`design/combat_scene_v2.md`（v2 在冲突处取代 v1）；任务：`finisher_A_brief_v4.md`、`finisher_A_brief_v4_1.md`。

## 目录

| 路径 | 内容 |
|---|---|
| `finisher_previs.blend` | Blender 工程（`scripts/build.py` 生成，所有动画烘成关键帧） |
| `previs_review_75s.mp4` | 审片版：cut、全局帧号、处决局部帧号、她和 MUTE 的拍数、时间状态、事件、声音点、冲击帧标记；带实录临时音轨 |
| `previs_clean_75s.mp4` | 干净版（无文字、无辅助线、无冲击帧标记；时间停止段降饱和；无声） |
| `clean_act1.mp4` / `clean_act2.mp4` / `clean_act3.mp4` | 干净版按序 / 破 / 急切开（360 / 720 / 720 帧，无声） |
| `previs_review_finisher_30s.mp4` | 可选：急段 30 秒单独导出（审片版，带对应段的音轨） |
| `exposure_sheet.csv` | 律表：逐帧 cut、幕、她和 MUTE 的拍数、采样帧、时间状态、空间、事件、声音、焦距、干净版切片、处决局部帧 |
| `cameras.json` | 每个 cut 的机位首尾、灯光方向，和“3Dのウソ”作弊清单 |
| `checks.json`, `checks.md` | 全部验收的实测数字（v4 第 7 节 12 项、v4.1 第 8 节、去 AI 感清单（设计 v2 第 9 节）、教程结论（brief v1 第 2 节）、沿用的 v2/v3/收尾检查） |
| `contact_sheet.png`, `keyposes_contact.png` | 联系表（每 cut 一张 + Step B 关键帧）；一拍三段落每 3 帧的剪影表 |
| `audio_anchors.json` | 声音锚点：从动画实测的接触、落地、睁眼等帧（`sfx_cues.csv` 的 `anchor` 列） |
| `audio_report.json` | 混音报告：每个声音实例的目标帧和起音实测误差、静音段电平、来源核对、每个源文件的电平匹配（−20 LUFS 或短文件峰值 −1 dBFS）和整轨增益 |
| `audio_mp4_report.json` | 成品审片版 mp4 解码后的音轨实测：静音段、C13 起音、风声和心跳 RMS、峰值、整轨响度 |
| `beat_report_v41.json` | 拍数测量工具在新干净版上的结果 |
| `afterimages.json` | 残像清单（全局帧） |
| `seedance_refs.csv`, `seedance_refs/*.mp4` | 17 个视频 cut 拆成 27 段生成（每段只做一个动作，`scripts/seedance_plan.py`），每段一条 4.0 s 灰模参考（char 层，或按图层拆分的 hero / enemy 层；段落居中、前后同机位停格；无声） |
| `prompts/` | 每个 cut 的提示词草稿（ADK 五段：风格、场景与时间、前情提要、人物指示、禁止项；不写镜头词，分镜只在文件头给人看）、`stepB_drawings.csv` 原画清单、`stepB_blinks.csv` 眨眼时间表、`stepB_settings.csv` 设定图清单 |
| `camera_words_removed.json` | 提示词里删掉的镜头词统计（有白模时提示词只写内容、风格、情绪） |
| `rerender_region_log.json` | 去 AI 感修改（眼睑、眨眼、头部）后只局部重渲的帧和区域 |
| `rerender_region_shadow_log.json`、`rerender_region_ao_log.json` | 光影蒙版、AO 蒙版里眼睑定型后只局部补渲的区域（同一脚本，`RR_MODE` 等环境变量） |
| `c07_silhouette_strip.png`, `c07_silhouette.json` | C07“拇指推刀镡”剪影验收 |
| `tools_test/` | 工具自测结果（v3 时的 L0 洗图、拍数测量、机位比对） |
| `scripts/` | 全部源程序 |

没有放进来的（都能用脚本重渲）：1080p 关键帧、ID/深度/线稿 passes、分层关键帧 `keyframes_layers/`、逐帧序列、渲染日志、混好的 wav。

## 依赖和版本

- Python 3.11.18，Blender 用 PyPI 官方 `bpy` 4.5.17（无界面）；`numpy` 1.26.4，`Pillow` 13.0.0
- ffmpeg version 6.1.1-3ubuntu5 Copyright (c) 2000-2023 the FFmpeg developers
- 渲染器：Cycles CPU，OIDN 降噪，AgX；叠字字体：文泉驿正黑（系统字体，不随本目录分发）

## 从脚本重新生成

在 `scripts/` 里运行（`PY=.venv_bpy/bin/python`；输出写到上一级目录）：

| 步骤 | 命令 | 产物 |
|---|---|---|
| 1 建工程 | `$PY build.py` | `finisher_previs.blend`、`exposure_sheet.csv`、`cameras.json`（约 25 s） |
| 2 渲染队列 | `./render_v41.sh`，之后 `./render_v41b.sh`（可断点续渲） | ID 蒙版、成片帧（960×540，4 采样）、关键帧（1920×1080）、passes、分层关键帧（char / fx / bg / 光影 shadow / 接触影 ao / 纹样线稿 pline-*）、Seedance 参考 |
| 2b 局部重渲 | `$PY rerender_region.py OLD.npz NEW.npz FRAMES.txt` | 只重渲有变化的屏幕区域并贴回原帧；蒙版用 `RR_MODE=shadow RR_W=1920 RR_H=1080 RR_DIR=keyframes_layers RR_NAME='{f:04d}_{cut}_{mode}.png'` |
| 3 C07 剪影 | `$PY c07_silhouette.py` | `c07_silhouette.*` |
| 4 声音 | `cd ../audio && python3 fetch_sfx.py`；`$PY audio_anchors.py`；`python3 sfx_mix.py` | `raw/`（不进 git）、`audio_anchors.json`、`audio_mix/previs_mix_75s.wav`（不进 git）、`audio_report.json` |
| 4b 只换音轨 | `$PY remux_audio.py`（post.py 之后；不重渲画面） | 重混音轨，复制视频流重新封装两个审片版，在解码后的音轨上实测 → `audio_mp4_report.json` |
| 5 剪辑 | `$PY post.py` | 75 s 两版、三幕切片、30 s 急段导出、联系表 |
| 6 拍数工具 | `$PY tools/beat_measure.py ../previs_clean_75s.mp4 --sheet ../exposure_sheet.csv --masks ../frames/id_lo --out ../beat_report_v41.json` | `beat_report_v41.json` |
| 6b 实测拍数进律表 | `python3 beats_to_sheet.py` | `exposure_sheet.csv` 的 beat_measured / beat_match 两列 |
| 7 验收 | `$PY checks.py && $PY checks_md.py` | `checks.json`、`checks.md` |
| 8 提示词 | `$PY make_prompts.py` | `prompts/` |

声音规则：只用真实录音；处理只有剪切、音量、EQ（ffmpeg lowpass/highpass）、变调（重采样）、混响（ffmpeg aecho）、叠加；
`sfx_mix.py` 和 `post.py` 里没有任何生成声音的代码（`checks.py` 会扫描）。混好的 wav 和 `audio/raw/` 都不提交，只提交混好的视频。
这些声音不上传给 Seedance 或任何生成模型（参考视频都是无声的）。

## 渲染时长（本机 4 核 CPU 实测）

| 步骤 | 分钟 |
|---|---|
| id_lo | 0.0 |
| beauty | 44.9 |
| id960 | 0.0 |
| keyframes | 50.1 |
| passes | 5.4 |
| kf_layers | 65.2 |
| masks | 24.4 |
| seedance | 71.1 |
| c07 | 0.1 |

合计 261 分钟（另：`build.py` 约 25 s，`post.py` 约 6 分钟，`checks.py` 约 3 分钟）。

## 许可和素材

几何体、材质、动画、粒子都由本目录脚本程序生成，没有第三方模型、贴图或角色。临时音轨的素材许可见 `audio/README.md`、`audio/sfx_manifest.csv`
和仓库根目录的 `LICENSES.md`：Wikimedia Commons 的 CC BY / CC BY-SA 录音混入了审片视频，所以审片视频的音轨按 BY-SA 处理；
効果音ラボ的原文件不随仓库分发。
