# 栖音 XIYIN - "Luv It Baby" typography PV, v15 (rebuild of v14)

36.17 s, 1920x1080, 60 fps. Song: はてなぷれいりすと feat. Nqsi 「Luv It Baby」 (lyrics らぶめいびー, track BigDog Oof).
The clip is 0:49.62-1:25.8 of the song (same cut as the reference PV BV1PzhqzgEwZ and the owner's v14).
Everything is code-rendered 2.5D compositing: textured layers placed in 3D, a perspective camera, eased keyframes,
sub-frame motion blur on fast shots. No AI video model is used for motion.

## Lyrics on screen (checked against what is sung)
Source: the Bilibili lyric video BV1afKY6YEat (aligned to the clip by audio cross-correlation, r = 0.992) and
ReazonSpeech/Whisper token times on the separated vocal. Syllable times are in `build/lyrics.json`.

| Time (s) | Sung | v14 showed | v15 shows |
|---|---|---|---|
| 0.0-2.4 | わかってる？ きみのせいだよ | same | same, each tile pops on its syllable |
| 2.4-5.4 | 最近 私かわいくなったの | extra 「最近 努力」, ending 「るのよ」 | 最近 / 私かわいく / なったの only |
| 5.4-8.4 | 勇気出したら 奇跡は起きる？ | same | same (+ ？), synced |
| 8.5-11.9 | 好きになっても いいの？ だめなの？ | same | same, synced |
| 12.1-15.5 | Luv it luv it luv it Baby | LUVIT x5, then 「好きにな」「奇跡は起」 | LUV IT x3 stamped on each "luv", BABY on "ba-by" |
| 15.5-18.6 | さびしいの？ Rabbit Baby | 「言ってく 服のまま 一生いた」「凑」「服のまま 不安を脱」 BABY x3 | さびしいの？ / RABBIT / BABY |
| 18.6-21.4 | どうしよう 抱きしめたい | GENTLE AND DROWSY rows | DOUSHIYOU rows (romaji of the sung line) |
| 20.5-24.4 | (抱きし)めたい 傷付きたくないのに | tiles 「めいた」「いなく」 (wrong order) | め・た・い / 傷・付・き・た / く・な・い / の・に |
| 24.4-27.8 | Luv it luv it luv it Baby | 2x LUV IT + BABY windows late | 3x LUV IT + BABY on the syllables |
| 27.9-35.9 | きみとなら 恋したいの | 君となら, ring text, no text in the last 4 s | きみとなら; ring lights up per syllable; search bar types 恋したいの |
| credit | - | 「HATE / PLAYLIST」 | HatenaPlaylist feat. Nqsi |

## Art
- Hero plate: the owner's own illustration, taken from v14 (28.75 s), de-washed and upscaled 2x with Real-ESRGAN
  animevideov3. There is no AI redraw: an earlier V5 img2img clean-up split her smile into two strokes and shifted
  the brows, so it was dropped. Design unchanged, never mirrored.
- New poses, NovelAI V5 txt2img: さびしいの peek (`pose_peek`), flustered どうしよう (`pose_flustered`),
  hug 抱きしめたい (`pose_hug`), shh (`pose_shh_crop`). Each one was retouched for consistency with the hero:
  plush repainted to the hero plush (blue bone eyes, pink cheeks, nose dot, light-blue ears), pin through the clip
  removed, hair hue matched to the hero, the shh pose's cat-ear headphone shell cropped out, cyan cast fixed.
- Face variants (owner approved Anlas spend), all on the original plate:
  - Eyes (half-closed, closed, wink): NAI V5 img2img (strength 0.42-0.45, seed 63001) from drawn guides. Inside the
    eye regions only lashes, iris and skin may change. The brows and the hair strands crossing the eyes are always
    copied back from the owner's drawing, so nothing above the lids moves on a blink. The upper closed lid is one
    smooth tapered stroke along the generated lid's fitted arc.
  - Mouths (A, E, O, U): designed from pixivision features on cat mouths (猫口), smug faces (ドヤ顔), fangs (八重歯) and
    singing characters (歌うキャラクター). Non-sexualised conventions only; no "brat" framing, per the OC brief.
    Each mouth is compact and centred under the nose, about a third of the eye spacing wide, with the corners up,
    a thin darker upper edge and a rounded bottom. No fang, since it isn't in her design. Built from rough guides
    with NAI V5 img2img at strength 0.50-0.52 (seeds 64001/64002), then the inside is repainted deep rose to tongue
    pink so it reads under the PV's white wash. The closed mouth is her original smile line.
  - `face_patches.py` transplants only the mouth or eye region onto the plate, aligned, colour-matched and feathered.
  - Lip-sync uses one vowel per syllable, gated by the vocal envelope (quiet syllables open less). Blinks are seeded,
    every 2.1-4.2 s: 2 frames half, 5 closed, 3 half. A wink lands on the final 「の」.
- Rejected in review and removed: the first V5 img2img mouth (dark-rimmed "hole"), procedural lid-warp blinks
  ("creepy"), hand-drawn mouths, the V5-cleaned plate (split smile, brows moving between blink states), and
  low-strength mouths that copied my long diagonal guide line (read as a crooked lip).
- NovelAI inpainting (V5 and V4.5) returned flat grey fills on this account in Nov 2026, even with single-channel
  masks. Those outputs were deleted; the calls stay in `art/gen/face/manifest.jsonl`.
- Spend this session: 797 Anlas over 64 calls. 449 went to failed V5 inpainting and 348 to usable images.
  Every call (prompt, seed, Anlas before/after) is in `art/gen/manifest.jsonl` and `art/gen/face/manifest.jsonl`.

## Rebuild
Run from `luvitbaby/build/`. Models: Real-ESRGAN ncnn models in `../models/esr/models`
(github.com/xinntao/Real-ESRGAN release v0.2.5.0). Python: numpy, opencv-python-headless, pillow, ncnn.
Fonts (apt): fonts-dotgothic16, fonts-bebas-neue, fonts-noto-cjk(-extra), fonts-inter, fonts-jetbrains-mono;
M PLUS Rounded 1c from `../../pv/fonts`.
1. `python3 pv.py still 12.9 test.png` renders one frame. `./render_all.sh <outdir>` renders 2170 PNG frames.
   Plate: `prep_hero.py`. Face variants: `naiface_i2i.py` (uses the stored guides), then `face_patches.py`.
2. Mux with the audio from the owner's v14 (not in the repo):
   `ffmpeg -framerate 60 -i frames/%05d.png -i v14.mp4 -map 0:v -map 1:a -c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -c:a copy out.mp4`

Video files, the song audio and the reference videos are not committed.
