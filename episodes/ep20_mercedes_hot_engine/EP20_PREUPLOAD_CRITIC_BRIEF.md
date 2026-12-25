# Episode 20 Pre-Upload Critic Brief — `"Legal Cold. Faster Hot?"`

**Goal:** Give the external critic **everything** — the actual finished master video (`ep20_upload_ready.mp4`), every script, audio generator, Blender scene script, Remotion `.tsx`, thumbnail, 12-frame decoded timeline, and rewritten `skill.md` (`v10.0`) — for a ruthless **SHIP TONIGHT vs. FIX FIRST** verdict before tonight's `22:00–23:30 UTC+1` publish slot.

---

## 1. Key Files to Inspect

| Asset | Repo Path | What to Check |
| :--- | :--- | :--- |
| **Finished Master Video (`71.8 MB`, `2160×3840`)** | [`ep20_upload_ready.mp4`](ep20_upload_ready.mp4) | Watch & LISTEN end-to-end (dialogue acting, pauses, tension drop, visual clarity, pacing) |
| **Cover Thumbnail (`1080×1920`)** | [`ep20_thumbnail_1080x1920.jpg`](ep20_thumbnail_1080x1920.jpg) | Readability, headline-vs-screen overlap |
| **12-Frame Decoded Timeline** | [`qa/ep20_final_timeline.png`](qa/ep20_final_timeline.png) | Visual flow, caption spacing, overlays, human silhouettes, W14 car, trophy |
| **Spotcheck v2 (5 key beats)** | [`qa/ep20_spotcheck_v2.png`](qa/ep20_spotcheck_v2.png) | Piston cutaway detail & lighting |
| **Rewritten Rulebook (`v10.0`)** | [`../../skill.md`](../../skill.md) | Verify all `n=1` bans removed & 3 social gates + 5 real QA gates applied cleanly |
| **Script & Voice Spec** | [`script_ep20.json`](script_ep20.json) | Facts, hedging, unresolved verdict, DM target |
| **Word Timings & Schedule** | [`audio/shot_schedule.json`](audio/shot_schedule.json) · [`audio/captions.json`](audio/captions.json) | Pause durations, speaker switches, exact beat lengths |
| **Audio Pipeline** | [`scripts/build_ep20_audio.py`](scripts/build_ep20_audio.py) | 3-voice TTS, procedural tension bed, music silence drop, EBU R128 mastering |
| **Blender 5.3 Scene Script** | [`scripts/ep20_scenes.py`](scripts/ep20_scenes.py) | Camera moves, beat states, cold-vs-hot expansion animation |
| **Remotion Composition & Data** | [`../../remotion/compositions/DedaClipsEp20.tsx`](../../remotion/compositions/DedaClipsEp20.tsx) · [`../../remotion/data/ep20Data.ts`](../../remotion/data/ep20Data.ts) | Speaker-colored captions, overlays, `TAINTED VS JUST SLOW` camps |
| **Upload Package & Metadata** | [`ep20_upload_package.md`](ep20_upload_package.md) · [`ep20_youtube_metadata.txt`](ep20_youtube_metadata.txt) | Title, description, 8-word pinned comment, Hour-1 ops |

---

## 2. Verified Specs & Source Facts

- **Video:** `2160×3840` (`9:16`), `24 fps` (`1,203` frames), **`50.125s`**, `75,289,070` bytes (`12.0 Mbps`), `bt709`, `yuv420p`, `+faststart`, metadata scrubbed.
- **Audio:** `AAC` `48 kHz` stereo (`192k`), **`147.2 WPM`** (down from 176–199 WPM on Ep 11–19!), **`I = -13.90 LUFS`**, **`TP = -2.00 dBFS`** *(zero clipping)*, **`LRA = 2.40 LU`**, `100%` original subtle tension score dropping to **true silence** before Beat 7 verdict (`"So pick one..."`).
- **3 Voices Used (`edge-tts`):**
  - `RIVAL`: `en-US-GuyNeural` (`+8%`, `+2Hz`)
  - `MERC`: `en-GB-OliverNeural` (`+4%`, `-1Hz`)
  - `HOST`: `en-US-BrianMultilingualNeural` (`+8%`, `0Hz`)
- **Primary-Source Facts Verified (2026 F1 Season):**
  - Article `C5.4.3`: 2026 compression ratio cut to `16:1`, originally measured cold/ambient.
  - Rival allegation (Ferrari, Audi, Honda): suspected thermal-expansion designs running higher compression hot on track *(strictly hedged in script: `"rivals suspected"`, `"legal as written"` — never stating cheating or `18:1` as proven)*.
  - FIA accelerated dual cold + `130°C` hot test starting **June 1, 2026**.
  - **2026 World Drivers' Champion:** Kimi Antonelli (Mercedes); runner-up: Max Verstappen (Red Bull).
- **3D Assets (`$0.00` CC/CC0):** Sketchfab machined piston (`f7878b113c284a359daf9b1e4c4a2515`), Golden Trophy (`79389eecca164e27a75d362fbbecfe3b`), Pointing Hand (`5ffe1da878224c83b0e5f5641365b66d`), mechanic human silhouettes (`0728feefdd174869ac7d22017cb5a077`), real **Mercedes F1 W14** (`26fda66f3e8a48d5a636056f8a64e299`, Lewis `#44` decals hidden, zero fake sponsors), Poly Haven `autoshop_01` 2K HDRI.

---

## 3. Known Self-Flagged Flaws (Judge Ruthlessly!)

1. **`LRA = 2.40 LU` & 3-voice TTS naturalness:** Even with real `300–480ms` pauses and per-speaker RMS contrast (`RIVAL 0.255`, `HOST 0.195`, `MERC 0.145`), `edge-tts` outputs broadcast-compressed speech. Does it sound genuinely performed, or still obviously AI TTS?
2. **Beat 5 overlay touch (`31.3s` / `35.5s` in timeline):** `JUNE 1 · 130°C HOT TEST` overlaps the top edge of the wall screen slightly.
3. **Thumbnail headline touch:** `FASTER HOT?` slightly kisses the top corners of the `16:1` and `130°C` wall screens.
4. **Mechanic silhouettes:** Rigid T-pose arms near the edges of Beats 1, 4, and 7 (and Beat 4 shows full body with floating-looking matte-teal shader). Does it add human stakes or read uncanny/cheap?
5. **Beat 1 pointing hand:** Positioned foreground-left pointing *up* toward the left Cold cylinder rather than jabbing directly right at the Hot cylinder.
6. **Is the Beat 6 trophy-under-nose (`39.7s`) awkward or awesome?** (It sits on the pit floor in front of the hovering F1 front wing.)
7. **Beat 1 duration (`5.54s`) & total duration (`50.1s`):** Are the first 5 seconds fast & punchy enough to hold cold scrollers?

---

## 4. Question for the Critic
Give a **binary verdict**: **`SHIP TONIGHT`** or **`FIX FIRST`** (only block upload for changes that materially move comments, shares, likes, or scroll-stop — max 3 surgical fixes if `FIX FIRST`, executable in `< 20 min` before `22:00 UTC+1`).
