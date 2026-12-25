# Episode 14 Autopsy & Carbon–Neon Adversarial Debate Verdict (`v9.0` Reset)

**Date:** December 15, 2026  
**Debaters:** Neon (`High`) vs. Carbon (`pro` Adversarial Strategist)  
**Subject:** Live YouTube Studio Telemetry for Ep 14 (`al6ILzC2leA`) vs. Ep 11–13 Ground Truth  

---

## 1. Live Telemetry Comparison (Ep 11–14)

| Episode & Video ID | Title & Runtime | Raw Views | Engaged Views | Stayed to Watch | AVD / AVP | Likes (Likes/Engaged) | Comments / Shares / Subs |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :---: |
| **Ep 11 v2** (`Ym3JL_RlQlA`) | `Toyota's $5 Vanishing Turbo Spring` (`47.3s`) | `10,026` | `5,765` | **`76.7%`** | `0:45` (**`94.5%`**) | `193` (**`3.35%`**) | `0` (`2` analytics) / `0` / — |
| **Ep 12** (`iGrxNDr4JPw`) | `McLaren's $60 Secret Third Pedal` (`39.1s`) | `9,964` | `5,697` | **`71.4%`** | `0:33` (**`84.6%`**) | `97` (`1.70%`) | `4` / `0` / — |
| **Ep 13** (`cwbgqnU-59s`, ~17h) | `How an F1 Team Hid 140 Pounds of Lead` (`46.3s`) | `1,563` | `758` | `54.5%` | `0:36` (`78.3%`) | `16` (`2.11%`) | `1` / `0` / `+1` |
| **Ep 14** (`al6ILzC2leA`, ~17.3h) | `Why One Exhaust Pipe Hides a Door` (`35.2s`) | **`1,491`** | **`715`** | **`53.0%`** | `0:21` (**`60.7%`**) | **`11`** (**`1.54%`**) | `1` / `0` / `0` |

- **Channel Health Confirmed:** `1,442` of `1,491` Ep 14 views (`96.7%`) came from the Shorts feed (`11` views in last 60 min). Zero shadowban, zero metadata penalty — Ep 14 failed inside the Wave-1 viewer test.

---

## 2. Root-Cause Blame Split (`45% / 40% / 15%`)

1. **~45% Strategy / `v8.0` Over-Corrections (Layer A):**
   - `skill.md` `v8.0` misapplied `Ricks Clips`' `"zero early spoiler"` rule (which works only with Frame 0 physical peril) by stripping all stakes, villainy, and `$` contrast out of `0.00–12.0s` into a low-stakes riddle.
   - `skill.md` `v8.0` prescribed a `"dark studio cyclorama sweep"` without banning `#000/#010101` black voids, whereas `Zack D.` (`vHE_9gQSU1U`) uses a medium-bright radial blue sweep.
   - `skill.md` `v8.0` mandated MiniMax `Gentle Teacher - Warm,Airy,Velvety` + `(chuckle)` tags, cutting vocal urgency for an `87.3%` Male adult automotive/engineering audience.

2. **~40% Ep 14 Execution Violations & Pipeline Decay (Layer B):**
   Auditing [ep14_scenes.py](file:///c:/Users/siham/OneDrive/Desktop/DedaClips/episodes/ep14_exhaust_flap_loophole/scripts/ep14_scenes.py), [DedaClipsEp14.tsx](file:///C:/Users/siham/OneDrive/Desktop/video_montage/src/compositions/DedaClipsEp14.tsx), and rendered contact sheets uncovered **7 direct execution violations**:
   1. `set_tree_visible(m4, False)` hid the BMW M4 completely in Shot 1 (`0:00–4.42s`) and Shot 4B (`~19.7–23.0s`), leaving disembodied pipes in Frame 0 (`ep14_scenes.py#L1538`, `#L1114`).
   2. Almost-black cyclorama `(0.010, 0.012, 0.016)` left `#000` voids across Frame 0 and `~0:18–0:23`.
   3. `VaporPuff` scaled `ico_sphere`s read as grey toothpaste worms sticking out of the bumper (`0:06`, `#L917-L938`).
   4. `Asset_NoiseMic` aligned in camera tangent directly over the M4 roof (`0:15`, `#L1088-L1089`), looking like a pole impaling the roof.
   5. `primitive_cube_add` grey waffle ECU slab floating in a 75% black void (`0:18–0:21`, `#L1114-L1223`) triggered the **exact `0:21` AVD cliff**, followed by pastel Lego cube fuses (`#L1271-L1396`) and a dark cybernetic hand (`0:27–0:30`).
   6. `DedaClipsEp14.tsx` (`#L132-L274`, `#L408-L438`) brought back **10 banned dark rounded `CalloutPill` HUD boxes** and downgraded `DedaClipsEp11.tsx`'s `ALL-CAPS Arial Black` (`top: 1248`) to smaller mixed-case `Montserrat`.
   7. Collapsed 13 planned beats (`ep14_carbon_locked_blueprint.md`) back into 6 long shots (`100–191f`), and forced a backwards `flow_R` shut toggle at `0:34` (`#L1478`) to fake a loop into Frame 0.

3. **~15% Topic Misjudgment (Layer C):**
   - Active valvetronic exhaust flaps are standard factory OEM hardware (`1.54%` Likes/Engaged = lowest of all Blender episodes; `0` shares). Even cleanly rendered, `"noise-law muffler door"` lacked the outrage/awe of a `$5 vs $1M` illegal cheat.

---

## 3. Debate Pushback & Convergence Log

- **Where Neon Challenged Carbon (`v8.0` Over-Correction & Multi-Set Sprawl):**
  - *Challenge:* Why did Shots 4B–6 rot into `primitive_cube_add` boxes in a black void? Because asking a single Blender script to stage 5–6 disconnected prop rooms exceeded the asset budget. Ep 11 stayed cohesive by focusing on **one hero assembly**.
  - *Carbon Concession & Lock:* **Agreed.** Lock every episode to **`1` Primary Hero Assembly (`MAX 2` sets total)** and drive **`8–11` kinetic beats (`<= 3.8s` max static hold)** via tight framing cuts, cutaways, and mechanical state changes on that hero rig.
  - *Runtime Convergence:* Converged on **`30.0–35.0s` (`90–106` words)** — enough room for setup + cutaway "aha!" + mic-drop zinger while keeping `>= 98–100%` AVP realistic.

- **Where Carbon Challenged Neon (`deda_mascot.blend` & Ep 11's `10K` Ceiling):**
  - *Challenge:* Ep 13 didn't fail because of Deda (`"In 1984..."` `5.14s` delay + frozen frame crashed STW), **but** Ep 11 (`10,026`) + Ep 12 (`9,964`) got **`0` shares across `19,990` views** and hit an identical `10K` Wave-2 ceiling. Bringing back a 2D-outlined cartoon professor hurts adult shareability (`87.3%` Male), and blindly reverting to `47s` 1990s trivia keeps us capped at `10K`.
  - *Neon Concession & Lock:* **Agreed.** Keep `deda_mascot.blend` permanently retired from Cycles shots; combine Ep 11's **bright dual-subject Frame 0 + `$`-paradox opener + `Andrew` + `ALL-CAPS Arial Black`** with **`30–35s` pacing, `0` HUD pills, clean mic-drop endings (loop strictly optional and never reversing payoff), and higher-shareability topics.**

---

## 4. Locked `v9.0` 8 Binary Kill-Gates

Full specification codified in [skill.md](file:///c:/Users/siham/OneDrive/Desktop/DedaClips/skill.md):
1. **Virgin Topic & Loophole DNA** (`< 3` Shorts `>= 50K` via `yt-dlp`; primary-verified specs; active rule-bending exploit or extreme-peril loophole; ban mundane OEM features).
2. **Instant `$`/Peril Paradox (`0–2.2s`)** (`<= 8` words, Word 1 at `0.000s`: `[Real Machine/Entity] + [$ or Physical Extreme] + [Illegal/Absurd Conflict]`; withhold *how* until `10–16s`, NEVER hide stakes).
3. **Bright Dual-Subject Frame 0** (`Cam_Thumbnail` decoupled; BOTH full hero machine AND bold cutaway visible; `RGB >= 0.18–0.35` bright workshop/tarmac or medium-bright radial sweep; `70–85%` fill; `>= 0.45 m/s` motion; cutaway by `<= 1.0s`; `0` mascot; `0` black voids).
4. **`1–2` Hero Sets & Asset Purity** (`1` Primary Hero Assembly, `MAX 2` sets; `clean_sketchfab_mesh()` + real CAD/Sketchfab; ZERO `primitive_cube_add` hero props or `ico_sphere` fake steam).
5. **Mandatory `3x4` Contact-Sheet Gate** (Render `1` frame from EVERY beat `8–11` into a `3x4` PNG and inspect via `read_file` *before* batch render; auto-kill any void, tangent clip, missing hero, or Lego prop).
6. **RTX 4060 OptiX Budget** (`1080x1920`, `24–28 spp`, `AgX - Punchy`, Motion Blur `0.35`, `Glare('Bloom', 'Medium')`, `<= 2.0s/f`, `0%` Veo, NO `ShaderNodeBevel`/`AO`/Volume/`Lensdist`).
7. **Runtime (`30–35s`), Cuts & Zero HUD Pills** (`90–106` words; `8–11` beats `<= 3.8s` static hold; clean visual mic-drop; `CalloutPill` deleted from TSX — 2D vector lines/numbers only).
8. **Authority Voice, Caps & Packaging** (`en-US-AndrewMultilingualNeural`; `ALL-CAPS Arial Black` at `top: 1248`, max 3 words; `-13.9 ± 0.3 LUFS`; PCM silence `<= 110ms`; Title `<= 36c`, non-spoiler Desc `<= 120c`, Tags, `Autos`/`Sci&Tech`, Related = `Ep 11`, pinned specific-timestamp comment, EXIF scrubbed).

---

## 5. Ep 15 Recovery Decision & Falsifiable Targets

- **Falsifiable Success Thresholds:** `STW >= 75.0%` | `AVP >= 98%` | `Likes/Engaged >= 2.5%` | `Shares > 0.2%`.
- **Pick #1 — Untapped Modern F1 Mechanical Loophole** *(pending live `yt-dlp` Gate 1 `< 3` Shorts `>= 50K` check)*:
  - Perfect `1`-set execution on a sunlit F1 car + glowing internal X-ray cutaway (`Ep 12 = 71.4%` STW baseline), present-tense conflict, high comment debate velocity.
- **Pick #1B (Immediate Fallback if F1 candidates saturate) — Airliner Melting Wheel Fuse Plug (Corrected):**
  - Already verified `0` Shorts `>= 50K`; clean `1`-set landing-gear bogie + `1,000°C` glowing carbon brake stack (`Animagraffs` / `Zack D.` visual clarity).
  - **Mandatory factual corrections:** Replace fabricated `"$4"` with verified **`$100–$500` FAA fusible plug** vs. **`200 PSI` shrapnel bomb / `$100M` jet** contrast, and fix bogie wheel count (`4` main wheels on `737`/`A320` or `8` on `787`, never `"6"`).
- **Disqualified for Ep 15 (Hold for Ep 16+):** Ford Transit Connect `$365M` Seat Shredding (multi-set dock/shredder sprawl + torn-foam CGI risk).
