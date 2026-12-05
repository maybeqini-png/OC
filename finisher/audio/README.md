# finisher/audio: real-recording temp sound

The previs temp track uses **only real recordings** (field recordings, real instruments, real-material
Foley, armour actually worn, real heartbeats). Allowed processing: cut, gain, EQ, pitch, reverb, layering.
No oscillators, noise generators, synthesizers or AI sound generators. Voice and breath cues stay empty
until a voice actor records them. Rules and reasoning: `../design/combat_scene_v2.md`, section 7.

| File | What |
|---|---|
| `sfx_manifest.csv` | Every source sound: page URL, site name and description, license, recording evidence, sha256 / sha1, measured duration and onsets, use |
| `sfx_cues.csv` | Every cue in global frames (24 fps, 0-1799). `anchor` names a measured key frame in the animation; when present, the measured frame wins over the nominal `frame_in`. `align=onset` puts the first transient after `src_from_s` exactly on the frame. Rows with no `sfx_id` are control rows (silence, hard cut) |
| `fetch_sfx.py` | Downloads the sounds into `raw/` and checks the hashes (standard library only) |

`proc` tokens: `lpf:<Hz>`, `hpf:<Hz>`, `pitch:<semitones>`, `hall` (reverb of the shrine hall), `dry`.

`gain_db` is relative to the source after a static level match, not to the raw file (the raw files differ by up to
20 dB: the weak-wind recording sits at about -44 dBFS mean). Before mixing, give each source file one static gain so
its integrated loudness (EBU R128, whole file) is -20 LUFS; files shorter than 0.5 s are peak-matched to -1 dBFS
instead. Then apply `gain_db` and `proc`. After mixing, scale the whole mix with one static gain so its highest
sample peak is -1 dBFS. Gain only: no compressor or limiter.

## Licensing

- **soundeffect-lab.info (効果音ラボ):** free, commercial use included, credit optional. Its files must not be
  redistributed or hotlinked, and must not be used as AI training data. So:
  - `raw/` and any standalone temp-audio `.wav` are not committed (`.gitignore`).
  - Only the mixed previs videos are committed.
  - These sounds are never uploaded to Seedance or any generative model.
- **Wikimedia Commons:** CC BY 4.0 and CC BY-SA 3.0/4.0 recordings, attributed in `sfx_manifest.csv` and
  `LICENSES.md`. Because CC BY-SA audio is mixed in, the previs audio track is ShareAlike.
  Replace it with own or bought recordings before any final release.

## Known gaps

- No real tsuke (附け板) recording found. The two 柝 at 1304 and 1308 use real wooden clappers (拍子木) as a substitute.
- `katana-hold1` and `katana-storage1`: recording method not stated by the site. Re-record a real sword's koiguchi and noto before final.
