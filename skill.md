---
name: dedaclips-viral-shorts
description: DedaClips v10.0 YouTube Shorts system — Social Machine first (Tribe + Accusation + Unfinished Viewer Job + Named DM Target), performed multi-voice/human audio with real pauses, phone-legible visuals with human presence, and only the 5 real QA gates.
---

# DedaClips Shorts System (`v10.0` — Social Engine First)

Rebuilt December 25, 2026 after the external forensic audit of Episodes 1–19 exposed why the channel had `68–77%` STW and `94–109%` AVP yet hit a `~10K` ceiling with `0` organic comments and `0–2` shares: **we built a retention machine with no social machine, and turned `n=1` crashes into pseudoscientific hard bans.**

---

## 1. The 3 Mandatory Social Pre-Production Gates (Blank Answer = DO NOT RENDER)

Before writing a single Blender line or generating audio, answer all three in one sentence each:

1. **Who is accused and who defends them?** *(Must involve a living tribe, current team/brand, or real identity stake — never a settled museum fact nobody feels defensive about.)*
2. **What unfinished job does the viewer leave with?** *(Pick a verdict, guess before reveal, check their own car/object, or argue an unproven allegation — never a closed Wikipedia summary.)*
3. **Name the specific person this gets DM'd to.** *(e.g. "a Verstappen fan", "your friend who drives a Model Y", "the frequent flyer in your group chat" — ideally named out loud in the ending.)*

If any of these three answers is blank or vague, **stop and re-angle the topic before producing.**

---

## 2. What Was Deleted (No Longer Laws)

- **Deleted — Virgin-topic hard rejection (`<3` Shorts `>= 50K`):** Replaced with **Proven Demand + Ownable Angle**. Saturation is evidence of TAM, not a disqualifier.
- **Deleted — `AndrewMultilingualNeural`-only lock & MiniMax ban:** Voice is an active creative variable. Prefer real human performance; when using TTS, use **distinct expressive voices at `145–165 WPM` with real dramatic pauses** — never auctioneer-speed single-rate narration.
- **Deleted — Hard caps on `silence <= 110ms`, `word-1-at-0.000s`, `30–35s` / `90–106 words` / `8–11 beats`:** Pacing, runtime, and deliberate pauses serve the tension of the story (viral comparators broke out at `30s`, `58s`, and `95s`).
- **Deleted — Mandatory `$X` hook formula:** Conflict, accusation, or physical wrongness is the default opener — not a recited `"This $15 million..."` template.
- **Deleted — Closed mic-drop endings & timestamp-essay pinned comments:** Default ending is an **unresolved verdict / assigned job + named DM recipient**, paired with a **short `<= 10`-word camp-sparking pinned comment** and **Hour-1 replies**.

---

## 3. Defaults (Helpful Starting Points, NOT Hard Laws)

- **Visuals:** Favor exaggerated, phone-legible physical contrast, **human presence** (real silhouettes, hands, pointing/reaction cues), clean real vehicle colors, zero fake/garbled sponsor text, and atmospheric grounded environments over sterile empty boxes.
- **Packaging:** Short punchy title matching the hook; non-spoiler description; `Autos & Vehicles` or `Science & Technology`; `Altered content: No` when applicable. Do not over-engineer tags, thumbnail crop percentages, or title character counts at the expense of the social angle.
- **Render Config (RTX 4060):** Blender 5.3 Cycles OptiX (`1080×1920`, `16–24 spp`, `AgX - Punchy`, Motion Blur `0.32`, Medium Bloom, `volume_bounces=0`, no `ShaderNodeBevel`/`ShaderNodeAO`). Always inspect a contact sheet before launching full batch renders.
- **Pacing:** Let speaker turns, accusations, and twists breathe (`280–450ms` beats). Music supports tension underneath and **drops out cleanly** before key verdicts.

---

## 4. The 5 Real QA Gates (Mandatory Before Publishing)

| Gate | Requirement | Fail Action |
| :--- | :--- | :--- |
| **1. Facts & Hedging** | Every date, rule, number, and race result verified against primary sources. Unproven allegations strictly hedged (`"rivals suspected"`, `"legal as written"`). | Fix wording before rendering VO. |
| **2. Phone-Legible Captions** | Clean word spacing (**zero** fused words like `HANDLEANDINSIDE`), speaker-distinguishable if dialogue, zero overlap with key visuals. | Fix CSS flex `columnGap` + `whiteSpace: "nowrap"` and re-check decoded timeline. |
| **3. Clean Audio Dynamics** | **Zero clipping** (`True Peak <= -1.0 dBTP`), target `-14.0 ± 0.8 LUFS`, natural breathing room (`LRA >= 4.5 LU`), speech clearly above music. | Re-master preserving dynamics; drop music gain. |
| **4. Zero Copyright Claims** | `100%` original procedural/licensed audio. **`bgm_fallin.wav` (`Fallin - Ferco`) permanently banned.** | Swap to clean original bed before upload. |
| **5. Title Matches Hook** | Title numbers, grammar, and promise match the spoken hook (no `$100K` title vs `$15M` hook). | Edit title or hook until aligned. |

---

## 5. How We Judge Success (`48h` & `7d`, NOT on AVP)

AVP can be inflated by confused viewers replaying fast narration (`Ep 15`: `108.9%` AVP, `0.67%` likes, `0` organic comments). Judge every episode on **social conversion**:
- **Organic comments** (`>= 3` at 48h/7d target, `>= 5` stretch — excluding creator pin)
- **Shares** (`>= 5` target, `>= 10` stretch)
- **Likes / Raw View** (`>= 1.5%`, internal benchmark Ep 11 `1.92%`)
- **Subscriber conversion** (visible new subs per upload)

If AVP drops slightly while comments, shares, likes, and subs move up, **that is a win**.
