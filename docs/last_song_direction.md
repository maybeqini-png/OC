# XIYIN — "LAST SONG" PV: direction (v3, 2026-11-11)

Builds on "Plan v2: Nine Lives" (Claude Doc) and replaces its story centre. 90.00 s, 144 BPM, 24 fps,
54 bars (1 beat = 10 frames, 1 bar = 40 frames). Status of every claim: **[V]** verified in this session,
**[P]** carried over from Plan v2 measurements, **[K]** my own knowledge, not re-verified here.

## 1. Concept

After closing time XIYIN ducks under a half-raised shutter into a sleeping arcade. She carries nine coral
tokens. Each token wakes one machine, and each machine adds one layer to the song. The ninth token plays the
last song, and by then the whole arcade — and the game world behind its screens — is playing with her.

- **Nine Lives becomes nine credits.** A life is not lost, it is *played*. The counter runs 9 → 0 because she
  chooses to spend it. At the end the machine rolls one token back out; she catches it without looking.
  `CONTINUE? 9`. The film can start again where it ends (the roguelite loop, kept as structure).
- **She is the one who knows how this place works.** No slips, no "that didn't count". Half-lidded eyes,
  one-sided fang smirk, chin up, sleeves over her hands; ears, tail and eyes act before the body does.
  One unguarded real smile, once, in the hold before the tag. Attitude only; nothing suggestive in any shot.
- **Stakes without embarrassment:** the opponent is MUTE — magenta "NO SIGNAL" blocks that try to switch
  machines back off. She keeps the song going. Cobalt is hers, magenta is MUTE's, coral is only ever a token
  or a credit light.
- **Interface language:** INSERT COIN, 1 CREDIT, stage select (the roguelite choice screen as a shot),
  combo counter, and the name card as a hi-score name entry that spells X-I-Y-I-N.

## 2. What the benchmarks do, how they make it, and what this PV takes

The references fall into four production families. The PV borrows the *reason each family works*, not looks.

| Family | Titles | How the look is produced | What XIYIN's PV takes |
|---|---|---|---|
| Real-time 3D cel-look, staged like a live | Gakuen Idolmaster, Project SEKAI 3DMV, Homura Hime | One 3D set, one light rig, a virtual camera. Gakumas [V, CGWORLD/CEDEC2024]: solo performer, so the stage and audience carry detail; character light = dim toon main light + several additive point/spot lights + rim + specular; self-shadow angle set by hand; face shape corrected per camera angle; a custom bokeh that blurs only the background so hands stay sharp; lens flare, light beams, fog. Project SEKAI [V, Famitsu/CGWORLD summaries]: plot → rough direction → motion capture → camera, background, animation → assembled on a timeline; the stage changes with the story. | **The space is built once in 3D and every shot is a camera in it** (section 4). The light rig is the score: each instrument owns a light. Solo performer, so the room does the crowd's job. Background-only blur; face and hands sharp. |
| 2D frame animation and sprites in lit sets | BlazBlue Entropy Effect X, SiNiSistar (action staging only), NeverAwake FLASHBACK, Majogami, Touhou Shoujo, Touhou Blooming Soul, CRYMELIGHT | Drawn or pixel frames, hit-stop, smears and impact frames; SiNiSistar 2 [V, Steam text] puts pixel characters in 3D backgrounds; Majogami [V, Steam text] is a paper-craft world by Inti Creates' Yuji Natsume. | The **game world behind the screen**: flat single-colour grounds, hit-stop, crescent slashes, monochrome ink impact frames [P]. One material idea only: inside the machine, things are made of light and paper-flat colour. |
| Painted 2D with depth | Vanillaware; Realm of Ink | Vanillaware [V, Wikipedia; K]: painted parts moved by hand-scripted joints ("tebineri"), later layered 2.5D stages, depth of field and light effects. Realm of Ink [V]: ink-wash 2.5D with colour; player and enemies are both made of ink. | The **side-on, theatre-stage reading** of a room and painted light — but *not* the jointed-part animation, which is exactly the flat cutout motion ruled out for XIYIN. Hero and opponent share one substance (light), as ink does there. |
| Directed 2D MVs and anime PVs | Project SEKAI 2DMVs, the MV set in `docs/reference_breakdown.md`, the 58 trailers in Plan v2 | Storyboard → layout → key drawings → in-betweens → compositing. | Cut grammar [P]: median shot 1.21 s, peak ≈ 78 cuts/min in the third quarter, ≈ 76 % locked camera, ≤ 3 flashes/s, early eye close-up, choice screen, name card, logo card. |

Two production case studies decide the method [V, CGWORLD]:
- *Twins Hinahima* and the SOLA × Love Machine *ULTRAMAN* test keep layout, animation and camera in
  conventional 3D and use AI only for the finishing pass. Their stated reason: AI is good at inventing, anime
  needs it to follow the model. Structure first, AI last.
- *Rakuen Tsuihō* teaser PVs: 3D looks stiff because shape and motion are too correct; they cheat the model to
  the camera and draw over it. So the 3D here is a guide, never the picture.

Not available: Eternal Palace Sakura stays a keep-clear reference (cat-eared lead, dream palace) [P]; the
"Majo to Yajuu" roguelite could not be identified by search — please send the exact title; Gakumas, Project
SEKAI and Vanillaware footage could not be watched in this session (their sites and YouTube downloads are
blocked), so those rows rest on articles, not on frame study.

## 3. Production method (chosen after inspecting the assets)

What exists: the reference sheet and `refboard_A.png` (on-model); 75 pose drawings on plain backgrounds
(lit for no place, several taller than 4.6 heads, wavier hair than the sheet) — usable as acting reference
only; no rig, no 3D model, no returned video clips. NovelAI has 3 Anlas left [V], so Precise Reference
(5 Anlas each) is unavailable; normal-size V5 is still free and was used for the style plate.

The pipeline follows the anime order of work, with a generator standing in for two crafts:

1. **Layout (3DLO)** — `pv4/layout/arcade_layout.py` builds the arcade to scale in Blender and renders every
   shot's camera, in the dark and the lit state, with a 4.6-head mannequin 1.40 m tall. Free, local. [V]
2. **Background art** — an image-edit model paints each layout render in the style of one master plate
   (`art/generated/lastsong/plates/arcade_dark_s7101.png`, NovelAI V5), so all angles are the same room.
3. **Key frames (genga)** — the same model replaces the mannequin with XIYIN from the reference sheet, in
   pose, lit by that shot's lights. First frame always; last frame when the action must land somewhere.
   Each key frame is checked against the model sheet *before* any video is bought.
4. **In-betweens (dōga)** — an image-to-video model animates between the key frames. This is where turns,
   weight and cloth come from; nothing is slid, scaled or rotated.
5. **Finishing and compositing** — code: frame-by-frame QA, cut to the 144 BPM grid, one grade per place,
   rim/diffusion/grain shared by all shots, interface graphics and type.

Why not the alternatives: sticker/puppet rigs are ruled out; text-to-video without key frames loses the
design; a rigged 3D XIYIN restyled by AI (the Hinahima route) needs a model and hand animation that do not
exist — it stays the fallback for a shot the video model cannot turn.

## 4. The space

One room, 9 × 16 m, ceiling 3.1 m (`pv4/layout/renders/plan.png`). North is always "towards the machine".

```
 N  ┌──────────── neon sign ────────────┐
    │   [spk] [ LAST SONG ] [spk]       │  stage: step 0.22 m high
    │   ─────────── step ───────────    │  y 12.6
    │  ▌▌                        ▐▐      │
    │  ▌▌  west row   aisle  east row    │  8 + 8 uprights, 1.72 m tall,
    │  ▌▌  (8)        2.6 m  (8)   ▐▐    │  screens face the aisle
    │  ▌▌                        ▐▐      │  y 3.6
    │ [crane]                 [change]   │
 S  └──────── shutter (half up) ────────┘  streetlight, cool white
```

- XIYIN is 1.40 m; the uprights are 1.72 m and the LAST SONG machine 2.05 m on a step. The machines are
  taller than she is in every shot: the scale motif. Low cameras (0.5–1.2 m) keep her chin up.
- Screen direction: she travels north (into depth, or left → right in profile) until the tag, when she
  leaves south.
- **The game world is the same floor plan, re-dressed.** The aisle becomes the note highway, the rows become
  room walls, the stage becomes the arena. We enter through the screen glass (scanlines resolve into floor
  tiles) and come back through the floor's reflection. Rooms inside keep one pale ground colour each [P].
- Light: asleep, only streetlight from the south and one coral standby LED (mean luma ≈ 0.25–0.30). Awake,
  each layer of the song adds a source: lead = the machine's screen (sky-white key on her face), bass =
  cobalt glow under the cabinets, drums = ceiling tubes, chords = the warm-white neon sign. XIYIN's sweater
  (luma 0.22) always gets a white or sky rim; she is never placed on cobalt without one. Inside the game:
  high-key, luma ≥ 0.6.

## 5. Music direction (I cannot hear audio; I can only measure tempo, sections and loudness)

144 BPM, 4/4, 54 bars, instrumental with a wordless hook (no lyrics, so no lip-sync to fake).
The arrangement *is* the story: one new layer per token, thin and mono from one speaker at first, full
stereo by the last song.

| Bars | Time | Section | Sound | Picture |
|---|---|---|---|---|
| 1–6 | 0–10.0 | Closed | room tone, shutter rattle, boot steps; a heartbeat-soft kick from bar 5 | she enters; eye close-up with the coral LED in it |
| 7–14 | 10.0–23.3 | Insert coin | token 1: square-wave hook, 4 bars; token 2: sub bass; token 3: arcade drum kit | machine wakes, rows wake in waves, name entry `XIYIN` |
| 15–24 | 23.3–40.0 | Stage select | tokens 4–8 in one arc: arps, piano stabs, pad, chopped "nya" | choice screen, through the glass, three rooms |
| 25–42 | 40.0–70.0 | Full band | pre-chorus drop at 25; MUTE cuts the band to nothing for one bar at 33; token 9 and key lift at 35; fastest cutting 29–42 | arcade and game fuse; she out-plays MUTE; last chorus |
| 43–46 | 70.0–76.7 | Hold | the hook alone on a music-box tone | quiet close-up, the one real smile |
| 47–54 | 76.7–90.0 | Continue? | hook on coin chimes; credit jingle; shutter | token returns, dawn at the shutter, logo, credits |

Mix target −14 LUFS, −1 dBTP [P]. Source: an instrumental generator (Mureka v9 on fal, $0.045 a track) or
the owner's own tool from this brief; either way the owner must choose by ear.

## 6. Shot outline (36 shots; G = generated motion from key frames, T = graphics in code)

| # | Bars | Shot | Type |
|---|---|---|---|
| 1 | 1–2 | Black. Shutter half up, streetlight on wet pavement, her boots stop. | G |
| 2 | 3 | She ducks under, ears first; the tail follows last. | G |
| 3 | 4 | Master wide, the dark aisle; she is small at the bottom of frame. | G |
| 4 | 5 | Extreme close-up, one eye, the coral LED reflected. | G |
| 5 | 6 | Her sleeve opens: nine coral tokens. Counter `9`. | G+T |
| **6** | **7–8** | **Demo D1. At the panel, 3/4 close: token in; the screen wakes and its light climbs her face.** | **G** |
| **7** | **9–10** | **Demo D2. Reverse wide: she turns from the machine as the rows light, far to near; slow dolly.** | **G** |
| **8** | **11–12** | **Demo D3. Low angle: she walks the aisle on the beat between lit screens; smirk to camera.** | **G** |
| 9 | 13 | Tokens 2 and 3 flicked left and right without looking; cabinets catch them. | G |
| 10 | 14 | Name entry: `X I Y I N`, bust pose, chin up. | G+T |
| 11 | 15–16 | Choice screen: three doors, three songs. Her paw-sleeve picks. | T |
| 12 | 17 | She presses her palm to the glass; scanlines open into floor tiles. | G |
| 13–15 | 18–20 | Room 1, rhythm lane (sky ground): running the highway, notes burst cobalt. | G+T |
| 16–18 | 21–22 | Room 2, bullet garden (cream ground): she strolls through a magenta pattern, hands in sleeves. | G+T |
| 19–20 | 23–24 | Room 3, side-on stage (pale lilac ground): one crescent slash, hit-stop, ink impact frame. | G+T |
| 21 | 25–26 | Back through the floor reflection: the arcade, now half game. | G |
| 22–26 | 27–32 | Machines join one by one: crane claws clap, tubes strobe (≤ 3/s), she conducts with a sleeve. | G |
| 27 | 33 | MUTE: every screen magenta `NO SIGNAL`, silence, her ears flatten — then one ear flicks. | G+T |
| 28 | 34 | Token 9 between two fingers, coral, close. | G |
| 29–33 | 35–42 | Last song: five fast cuts per two bars — slash, leap off the step, spin with hair and tail, cabinets as stage lights, MUTE breaks into cobalt. | G+T |
| 34 | 43–46 | Hold. She sits on the step, the machine breathing behind her. The real smile. | G |
| 35 | 47–50 | A token rolls out; caught without looking. `CONTINUE? 9`. She leaves south, dawn at the shutter. | G+T |
| 36 | 51–54 | White logo card, credits, AI disclosure. | T |

## 7. Budget and honest limits

- Demo (shots 6–8, 3 × 3.33 s = 10.0 s): key art ≤ $5, a one-shot bake-off of five video models on D2 at
  720p $4.29 (Kling 4 $0.79, Wan 3.0 $0.50, Vidu Q4 $0.33, MiniMax H3 $0.30, Seedance 2.5 $2.37), then the
  three shots on the winner with one retake each ≤ $10, music drafts ≤ $0.50. **Hard cap $20.**
- Full PV: ≈ 110 s of generated footage at about two takes per shot, plus ≈ 80 key-art images: roughly
  $30 (Vidu Q4) to $120 (Seedance 2.5), fixed after the bake-off. Prices read from fal's catalogue [V].
- Not proven yet: that the fal key works (the first paid call will show it), that any model holds one ahoge,
  the clip side, the tie emblem and 4.6 heads through a turn, and that cel shading survives motion without
  drifting towards 3D. The demo exists to answer exactly these.
- Structural limits: generated in-betweens cannot be corrected drawing by drawing — a bad take is re-rolled
  or the shot is redesigned; clips are 3–5 s, so the 1.2 s average cut comes from editing inside takes;
  I cannot judge the music; the design will be checked on every frame and failures reported as failures.

## Sources

Opened in this session: CGWORLD — [Gakuen Idolmaster, CEDEC2024](https://cgworld.jp/article/202410-cedec-imas.html),
[Twins Hinahima](https://cgworld.jp/article/307HS-hinahima.html),
[SOLA × Love Machine](https://cgworld.jp/article/2502-sola-lovemachine.html),
[Rakuen Tsuihō teaser PVs](https://cgworld.jp/article/202611-rakuen-2.html),
[Project SEKAI virtual live](https://cgworld.jp/article/202405-cagc-proseka.html);
[Vanillaware (Wikipedia)](https://en.wikipedia.org/wiki/Vanillaware); fal model catalogue and price texts.
Search summaries only (pages blocked here): Famitsu and 4Gamer on Project SEKAI MVs, Automaton on Homura Hime
and SiNiSistar 2, Steam store texts for Majogami, SiNiSistar 2, Touhou Shoujo, Realm of Ink, and vendor
comparisons of video models (treated as leads, not evidence).
