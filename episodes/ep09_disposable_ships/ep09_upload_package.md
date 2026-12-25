# `@JustDedaClips` Episode 9 — Upload & Packaging Guide

**Episode:** Ep 09 — *The 1824 "Disposable Ships"* (*Columbus* & *Baron of Renfrew*)  
**Master Video:** `ep09_upload_ready.mp4`  
**Custom Thumbnail:** `ep09_thumbnail_1080x1920.jpg`

---

## 1. Upload Metadata (Copy-Paste Ready)

* **Title (`34` chars — zero mobile Home Shelf truncation `<= 36` chars, ad-safe, non-spoiler):**
  ```text
  Why They Destroyed Brand-New Ships
  ```
  *(Optional A/B alternates: `Why They Scrapped Brand-New Ships` [`33` chars] · `Built a 300ft Ship Just to Scrap It` [`35` chars])*
* **Description (non-spoiler curiosity framing + hashtags):**
  ```text
  In 1824, one bizarre loophole in British import law convinced timber merchants to build colossal 300-foot wooden sailing ships for a single one-way voyage—just to rip them apart the second they reached London.

  How did nailing masts onto a solid block of lumber beat the British Empire's tax code? Watch until the end to see what happened when they got greedy and tried it a second time.

  #shorts #history #engineering #loophole #maritime #dedaclips
  ```
* **YouTube Tags (`408` chars — safely under YouTube Studio's `500`-char limit):**
  ```text
  disposable ships, timber tax loophole, 1824 disposable ship, columbus ship 1824, baron of renfrew, british timber tax, tax loophole history, bizarre history facts, clever loopholes, maritime history, weird laws history, engineering loophole, historical loopholes, perverse incentives, crazy history stories, short history documentary, youtube shorts history, dedaclips, justdedaclips, strange engineering
  ```
* **Pinned Comment (`13` words, anchored to `"round two"` at `0:28` to drive replay looping behind the comment drawer):**
  ```text
  0:28 — Would you scrap it for guaranteed cash, or risk round two? 👇
  ```

---

## 2. Clean Residential 2-Step Upload Checklist

1. **Step 1 — Mobile Unlisted Upload (Clean Topnet Wi-Fi):**
   * Ensure **VPN OFF**, **GoLogin OFF**, **Phone GPS OFF**.
   * Upload `ep09_upload_ready.mp4` as **Unlisted** via the official YouTube mobile app.
2. **Step 2 — Desktop Chrome YouTube Studio Finalize & Publish:**
   * Attach custom thumbnail: `ep09_thumbnail_1080x1920.jpg` (`1080x1920`, sRGB, metadata-free).
   * Audience: **Not made for kids**.
   * Altered content: **No** (stylized 3D animation).
   * Language: **English (United States)** · Category: **Science & Technology** · Automatic dubbing: **ON**.
   * Switch visibility to **Public** and **immediately post & pin** the `0:28` comment above.
   * **Do not** delete or unlist any prior Wave-1 public uploads.

---

## 3. Verified Technical Telemetry

* **Video Stream (`ffprobe`):** `1080x1920` (`9:16`), `H.264 High`, `yuv420p`, `bt709` (`color_space` / `color_primaries` / `color_transfer`), `24.000 fps` CFR (`1,050` frames), `43.755s`, `33,958,488` bytes (`32.39 MB`), `6.21 Mbps`.
* **Audio Stream (`ffmpeg ebur128` + `ffprobe`):** `AAC LC`, `48 kHz`, `stereo`, `192 kbps`, Integrated Loudness **`-13.9 LUFS`**, True Peak **`-2.9 dBFS`**, Word 1 starts at **`0.000s`** (`0ms`).
* **Metadata Scrub:** Container `encoder`/`comment` tags and stream `encoder` tags stripped (`-map_metadata -1 -fflags +bitexact -movflags +faststart`).
* **Virgin-Topic Saturation (`yt-dlp`):** `0` viral Shorts `>= 50,000` views on `"disposable ship timber tax loophole"` and `"baron of renfrew timber ship"` (top existing Short: `2,735` views).

---

## 4. Ground-Truth Critic Audit (v2) Summary

* **Verdict:** **`PASS_WAVE2_READY`** (all 5 Gate-4 Hard Caps passed).
* **Scores:**
  * Topic Novelty: **`8.8 / 10`**
  * Story & Zinger: **`7.8 / 10`**
  * Visual Hook & Frame 0 Continuity: **`7.3 / 10`**
  * Captions & Zero-HUD Cleanliness: **`8.8 / 10`**
  * Packaging: **`9.2 / 10`**
* **Forecast:** **`69.5% – 73.5%` Stayed to Watch** (`~71.5%`, projected above Ep 2's `68.3%` channel best) and **`3.2% – 3.8%` Likes / Engaged View** (`~3.5%`).

### Non-Blocking Notes for Episode 10+
* Add atmospheric sky/harbor silhouettes (distant city lights, clouds, or Poly Haven HDRI skies) in the upper third so dark navy backgrounds feel richer.
* Replace thin stick rain streaks with motion-blurred streak cards or subtle volumetric fog.
* Tighten `DedaPopCaptions` horizontal spacing slightly (`margin: "0 6px"` instead of `14px` alongside `gap`).
