# 洛天依 PV《若夏日终将完结》工作目录

原曲：【洛天依原创】若夏日终将完结（Henry_28，BV1X3gd6BES2）。目标是日本 TV 动画风格的 PV。
本文件是交接说明：任何新窗口不看原对话也能接着做。最后更新 2026-11-26。

## 0. 新窗口先读这里
- **窗口约定（主理人 2026-11-26）**：最初的会话是本 PV 的总窗口；以后每个独立任务另开一个新窗口（新会话）。
- **先读**：本文件 → `S01_still/HANDOFF.md`（暂停时的进度） → `S01_layout/README_S01.md`（站位分析和参考出处） → `storyboard/`（Gemini 分镜）。
- **用中文汇报**。只报核实过的结果；没看过、打不开的资料不能说看过。
- **规则**：
  - 定稿湿街底图和最新三视图（T04）**只读**，任何时候都不改原文件。SHA256 见 `S01_layout/00_originals_readonly/SHA256SUMS.txt`。
  - **付费生成前先报价，等主理人同意再跑**。
  - 不跑多智能体流程，直接自己做。
  - API key 由环境代理注入（fal、NovelAI），脚本里**不要**加鉴权头，也不要打印 key。
  - 从网上克隆的第三方代码**不运行**（环境安全规则拦过一次）；需要的方法自己重写，例如 `S01_still/project/anime_denoise.py`。
  - 第三方动画截图和视频片段只用于分析，**不放进仓库**；出处和时间码写在 `S01_layout/README_S01.md`。
  - 没有主理人许可不提交、不推送；只用分支 `claude/charming-bardeen-yghq6d`。

## 1. 环境准备（新容器）
```bash
cd lty_pv
pip install -r requirements.txt          # Python 3.13；bpy 5.3 是 pip 版 Blender，用 Cycles CPU
apt-get install -y fonts-wqy-zenhei      # make_checks.py / make_sheets.py 的中文标注字体
mkdir -p models && curl -L -o models/RealESRGAN_x4plus_anime_6B.pth \
  https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth
echo "f872d837d3c90ed2e05227bed711af5671a6fd1c9f7d7e91c911a61f155e99da  models/RealESRGAN_x4plus_anime_6B.pth" | sha256sum -c
```
`*.exr` 渲染层、`.blend1`、`models/` 不在 git 里，都可以用脚本重新生成或下载。

## 2. S01 镜头要求（Gemini 分镜）
- 00:00–00:05，F0001–F0120；歌词“我淋着一场春雨 化开冬日残存的忧郁”。
- 春雨街道；洛天依撑透明伞，在画面左侧朝右看，右侧留白；头肩近景。
- 双脚踩在白线内侧的湿沥青上，不能踩在路面标线上。
- 伞沿和伞骨不能和眼睛、发环在画面上叠在一起；脸要完整露出。

## 3. 已核实的空间数据（`S01_layout/tools/params.json` 为准）
- **底图机位反解**：道路灭点 (4000, 440)，视平线 440 行，shift_y = +8/1536；f = 1600 px（36 mm 画幅下约 37.5 mm）；机位高 1.05 m；道路与画面成 26.34°。
- **复核**：白模叠回底图，白线误差平均 −0.5 px、最大 1.5 px，远侧路缘 ≤ 1 px（`S01_layout/04_checks/plate_alignment.json`、`C1_plate_layout_check.png`）。
- **坐标系**：X 沿道路，Y 横过道路，Z 向上；原点在底图相机正下方的地面，单位为米。
- **街道尺寸（m）**：

  | 项目 | 位置或尺寸 |
  |---|---|
  | 近侧路缘立面 | Y 4.94（路缘高按 5 cm 估计） |
  | 白线 | Y 5.458–5.604 |
  | 远侧路缘 | Y 11.69 |
  | 墙前沿 | Y 12.35，高 0.62 |
  | 墙柱 | 高 0.68，X 1.04 / 3.68 / 6.30 / 8.44 / 10.14 / 12.70 / 14.96 |
  | 电线杆 | (14.32, 12.0)，高 3.27 |
  | 房屋立面 | A 在 Y 18.5，B 在 Y 19.5 |
  | 树 | (0.86, 14) 和 (13.34, 17) |

- **站位**：双脚在 (1.544, 7.874)。这是车道湿沥青，在主理人圈出的区域里，离白线约 2.1 m；身体与道路方向一致（yaw 0）。
  - 主理人确认：这个白模人偶和站位比 R04 的好，保留。
  - `S01_layout/README_S01.md` 的站位分析有些地方已过时，以本条为准。
- **S01 机位**：80 mm，距头约 4.8 m，画框下缘约在 1.0 m 高（为让握伞手入画重新拟合过）。
  - 这个机位是在改肘部朝向之前拟合的；姿势确认后用 `s01_camera.py --write` 重新拟合一次。

## 4. 持伞姿势（主理人否决过 v1–v3，这是重做后的方案）
- **被否决的原因**：手垂在腰下、身体外侧，手臂下垂，伞像浮在身旁。
- **参考画面**：
  - 《天気の子》（混剪 BV1Y4411w7hS）01:43.5、02:05：伞杆贴着脸侧，伞面在头后，脸完全露出。
  - 混剪 BV1X7411R7c4 00:50–00:53：伞面在头后形成“光环”，伞杆在脸外侧。
  - 更多出处见 `S01_layout/README_S01.md`。
- **现在的参数**（`tools/search_umbrella4.py` 选出）：
  - 握点 grip_local (−0.15, −0.16, 1.18)：右手在胸前；
  - 伞顶 apex_local (−0.21, 0.00, 2.06)，roll 11.25°：伞杆接近竖直，从右脸颊外侧约 11 cm 处经过；伞面罩在头顶；
  - 伞的尺寸：rib_radius 0.62，canopy_depth 0.29，grip_to_apex 0.90。
- **手**：握拳已换成包住伞柄的手（4 根手指、指节、掌心、拇指、手腕），IK 目标是手腕。
- **手肘**：IK 朝向目标 (−0.20, 0.15, 0.55)、pole_angle 120°。
  - 数值测试：肘部局部坐标 (−0.16, −0.02, 0.954)，收在腰侧。
  - blend 里已经是这个设置，**但还没重新渲染确认**。

## 5. 制作流程（按 ADK 教程，出处和时间码见 `S01_layout/README_S01.md`）
- **AI 动画指北 BV15AsY62Edy**：布局图 → Blender 建模 → 美术设定图 → 分镜图；后期 13:36–13:48 讲柔光、色散、颗粒、光效。
- **仿物语拆解 BV1MW4B6xEyF**：FBX 人偶放进场景定姿势 → GPT 出效果图 → Nano Banana 洗线 → Seedance 做动态。
  - 原话：“白模管结构，二维那股劲儿得靠 GPT 重绘”。
  - 墙面光渐变见 02:38–02:45。
- **去噪 BV1EC4B6rEMs**：缩到 60% → Real-ESRGAN x4plus anime 6B 放大 → LANCZOS 缩回 → L0 平滑 λ 0.001。
  - 已自己重写成 `S01_still/project/anime_denoise.py`，实测能去掉 GPT 的鱼鳞噪点。
- **CGWORLD Studio Q**：半透明物体（透明伞）和不透明物体分开渲染，透明度在合成里定。
- **生成工具实测**：

  | 工具 | 单价 | 实测结论 |
  |---|---|---|
  | fal Nano Banana Pro edit | $0.15/张 | 最像角色；不认给定构图，需要按头部对位；没有透明背景 |
  | GPT Image 2.5 edit | — | 支持 mask_url 和透明背景 |
  | Seedream 5.5 edit | — | 被内容审核拒绝 |

## 6. 进度
- **已完成**：
  - 底图机位反解与白模复核；
  - 站位；
  - 握伞手；
  - 投影背景：定稿底图投到立面和绿篱墙两张卡片上，从 S01 机位渲染，f/5.6 景深；回投到原机位，平均误差 1.7/255；
  - 去噪脚本。
- **已否决**：`S01_still/final/S01_still_v1~v3.png`，持伞姿势不对，只作反例。
- **已花费**：fal 约 $0.85，明细在 `S01_still/gen/manifest.jsonl`。

## 7. 下一步（按顺序）
1. **重新渲染并核查握伞姿势（免费）**。S01 主机位和 `CAM_POSE_WORK` 宽视图里，肩、肘、腕、手指、伞柄、伞杆要连贯，`merge_check` 要通过：
   ```bash
   cd lty_pv/S01_layout
   python3 tools/build_scene.py
   python3 tools/export_points.py 02_blockout/S01_rain_street.blend /tmp/pts.json
   python3 tools/s01_camera.py /tmp/pts.json 1.30       # 第 2 个参数是机位高 (m)；看取景和间隙数值，满意后末尾加 --write 再重建
   B=02_blockout/S01_rain_street.blend
   python3 tools/render_view.py $B CAM_S01 /tmp/s01.png --samples 64
   python3 tools/render_view.py $B CAM_POSE_WORK /tmp/pose.png --samples 64
   python3 tools/render_view.py $B CAM_S01 /tmp/id_all.png --mode id
   python3 tools/render_view.py $B CAM_S01 /tmp/id_noumb.png --mode id --hide PROP_umbrella
   python3 tools/merge_check.py /tmp/id_all.png /tmp/id_noumb.png /tmp/merge_vis.png
   ```
   确认后用 `bash tools/render_all.sh` 和 `make_checks.py` 更新交付图。
2. **出整帧效果图（付费，先报价）**：
   - 底图 = 投影背景 + 按 T04 上色的人偶 + 3D 伞；
   - 用 GPT Image 2.5（带蒙版）或 Nano Banana Pro 重绘整帧；
   - 相关脚本：`S01_still/project/render_guide.py`、`render_layers.py`、`gen_char*.py`、`fal.py`。
3. **清理**：用 Nano Banana 洗杂线；GPT 出的图跑 `anime_denoise.py`。重绘后叠回线稿和 ID 图，检查有没有多出模型里没有的东西。
4. **合成**（`S01_still/project/composite.py`）：
   - 伞外的背景还原成投影背景；
   - 伞用 3D 分层，按深度决定在人物前面还是后面；
   - 人物调色贴近阴天街道的白点。
5. **摄影处理**：墙面光渐变、柔光、轻微色散、颗粒。先不加雨，确认不像贴图后再加。
6. **交付**：16:9 PNG、可编辑工程（PSD 分层 + blend）、白模叠图预览，用中文汇报。

## 8. 文件地图
- `storyboard/`：主理人提供的两份 Gemini 分镜，全曲 28 镜带歌词，外加摘要。时间码是暂定值。
- `S01_layout/`：白模工程。
  - `00_originals_readonly/`：只读原图；
  - `01_plate_analysis/`：底图分析；
  - `02_blockout/`：`.blend` 和 FBX 人偶；
  - `03_renders/`、`04_checks/`：渲染和核查图；
  - `05_setting_sheet/`：美术设定图；
  - `tools/`：全部脚本，参数在 `params.json`。
- `S01_still/`：S01 成片静帧工程。
  - `src_readonly/`：只读原图；
  - `project/`：投影背景和合成脚本；
  - `gen/`：生成图和记录；
  - `final/`：被否决的 v1–v3；
  - `HANDOFF.md`：暂停时的进度。
