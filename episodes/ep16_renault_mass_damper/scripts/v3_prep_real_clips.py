"""
Prep Ep 16 v3 Real-World Moving Footage & Rotoscoped Crimson-Duotone Speakers.

Outputs into v3_footage/ & v3_qa/:
  - v3_footage/roto_shot07b_schumi/f_0001..f_0066.png  (Schumacher Monza '06 spoken quote, RGBA 1080x1920)
  - v3_footage/crimson_shot02_dominance.mp4           (106f: R26 Hungary hunt + Bahrain '06 wheel-to-wheel)
  - v3_footage/crimson_shot05_collapse.mp4            (24f: Ferrari China '06 wet onboard surge)
  - v3_footage/crimson_shot09_brazil_moving.mp4       (126f: Moving Interlagos '06 onboard + fist pump, cropped bug-free)
  - v3_qa/v3_real_clips_check.png                     (2x3 visual inspection sheet)

(Shots 6, 7a Briatore and Shot 8 Alonso roto sequences reuse verified v2_footage/roto_* sequences.)
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from v2_prep_real_clips import (
    FACE_CASCADE,
    FPS,
    H,
    W,
    crimson_duotone,
    detect_face_track,
    extract_frames_ffmpeg,
)

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
V2_FOOTAGE = EP_DIR / "v2_footage"
V3_FOOTAGE = EP_DIR / "v3_footage"
V3_QA = EP_DIR / "v3_qa"
SCHEDULE = json.loads((EP_DIR / "v3_audio" / "shot_schedule.json").read_text(encoding="utf-8"))


def build_schumi_roto(
    video_path: Path,
    t_start: float,
    t_end: float,
    n_frames: int,
    out_dir: Path,
    head_top_y: int = 445,
) -> list[Image.Image]:
    """Extract Schumacher Monza '06 spoken quote (232.02s-234.68s), isolate him cleanly from F1 press wall & neighbor sleeves."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("f_*.png"):
        old.unlink()

    raw_frames = extract_frames_ffmpeg(video_path, t_start, t_end, n_frames)
    sh, sw = raw_frames[0].shape[:2]

    # Source shows Schumi dead center x~0.49; neighbor white sleeves live at x<0.14 and x>0.84.
    # Crop centered at x=0.49 with 9:16 portrait proportion covering head_top_y..H.
    dst_h = H - head_top_y
    target_ar = W / dst_h  # ~0.732
    ry0 = 0
    rch = int(sh * 0.93)  # trim tiny F1 desk badge at bottom edge
    rcw = int(rch * target_ar)
    rx0 = int(np.clip(sw * 0.495 - rcw * 0.5, 0, sw - rcw))

    crops = [f[ry0 : ry0 + rch, rx0 : rx0 + rcw] for f in raw_frames]
    track = detect_face_track(crops, fallback_rel=(0.50, 0.30, 0.23))

    samples: list[Image.Image] = []
    kf_alphas: dict[int, np.ndarray] = {}
    for idx in range(0, n_frames, 4):
        patch = cv2.resize(crops[idx], (W, dst_h), interpolation=cv2.INTER_LANCZOS4)
        cx_n, cy_n, r_n = track[idx]
        pcx = cx_n * W
        pcy = cy_n * dst_h
        pr = max(160.0, r_n * W)

        yy, xx = np.mgrid[0:dst_h, 0:W].astype(np.float32)
        # Include cap dome comfortably (cy_n - 1.25*pr) + Ferrari jacket shoulders
        head_d = ((xx - pcx) / (pr * 0.98)) ** 2 + ((yy - (pcy - pr * 0.14)) / (pr * 1.18)) ** 2
        head_m = np.clip(1.0 - (head_d - 0.82) / 0.26, 0.0, 1.0)

        sh_top = pcy + pr * 0.52
        dy = np.maximum(0.0, yy - sh_top)
        half_w = pr * (0.78 + 1.55 * np.clip(dy / (pr * 1.20), 0.0, 1.0) ** 0.72)
        dx_norm = np.abs(xx - pcx) / half_w
        torso_m = np.where(yy >= sh_top, np.clip(1.0 - (dx_norm - 0.86) / 0.20, 0.0, 1.0), 0.0)
        anat = np.maximum(head_m, torso_m)

        # Gentle 12px top-edge anti-flat soften only + side guards to exclude neighbor sleeves
        top_guard = np.clip(yy / 14.0, 0.0, 1.0)
        side_guard = np.clip((xx - 45.0) / 45.0, 0.0, 1.0) * np.clip(((W - 45.0) - xx) / 45.0, 0.0, 1.0)
        anat = anat * top_guard * side_guard

        gw, gh = 270, int(270 * dst_h / W)
        small = cv2.resize(patch, (gw, gh), interpolation=cv2.INTER_AREA)
        anat_s = cv2.resize(anat, (gw, gh))
        gc_mask = np.full((gh, gw), cv2.GC_BGD, dtype=np.uint8)
        gc_mask[anat_s > 0.12] = cv2.GC_PR_BGD
        gc_mask[anat_s > 0.52] = cv2.GC_PR_FGD

        xx_s = cv2.resize(xx, (gw, gh))
        yy_s = cv2.resize(yy, (gw, gh))
        core_s = (((xx_s - cx_n * gw) / (pr * gw / W * 0.65)) ** 2 +
                  ((yy_s - cy_n * gh) / (pr * gh / dst_h * 0.82)) ** 2) <= 1.0
        gc_mask[core_s] = cv2.GC_FGD

        # Bright low-saturation grey F1 press wall around upper frame -> definite background
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        grey_wall = (hsv[:, :, 2] > 100) & (hsv[:, :, 1] < 48) & (yy_s < sh_top * gh / dst_h + 25)
        gc_mask[grey_wall & (anat_s < 0.88)] = cv2.GC_BGD

        # Red Ferrari suit / red cap has high saturation -> boost probable foreground inside anatomy
        red_suit = (hsv[:, :, 1] > 95) & (hsv[:, :, 2] > 65) & (anat_s > 0.20)
        gc_mask[red_suit] = cv2.GC_PR_FGD

        bgd_m = np.zeros((1, 65), np.float64)
        fgd_m = np.zeros((1, 65), np.float64)
        try:
            cv2.grabCut(small, gc_mask, None, bgd_m, fgd_m, 4, cv2.GC_INIT_WITH_MASK)
            fg = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 1.0, 0.0).astype(np.float32)
            n_lbl, lbls, stats, _ = cv2.connectedComponentsWithStats((fg * 255).astype(np.uint8), connectivity=8)
            if n_lbl > 1:
                best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
                fg = np.where(lbls == best, 1.0, 0.0).astype(np.float32)
            fg = fg * (anat_s > 0.08).astype(np.float32)
            alpha_f = cv2.resize(fg, (W, dst_h), interpolation=cv2.INTER_LINEAR)
            alpha_f = np.maximum(alpha_f, (anat > 0.90).astype(np.float32))
            alpha_f = alpha_f * top_guard * side_guard
        except cv2.error:
            alpha_f = anat

        alpha_f = cv2.GaussianBlur(alpha_f, (11, 11), 3.5)
        alpha_f = np.clip((alpha_f - 0.06) / 0.88, 0.0, 1.0)
        kf_alphas[idx] = alpha_f

    kf_keys = sorted(kf_alphas.keys())
    for idx in range(n_frames):
        patch = cv2.resize(crops[idx], (W, dst_h), interpolation=cv2.INTER_LANCZOS4)
        lo = max(k for k in kf_keys if k <= idx)
        hi = min([k for k in kf_keys if k >= idx], default=lo)
        if lo == hi:
            alpha_f = kf_alphas[lo]
        else:
            t = (idx - lo) / (hi - lo)
            alpha_f = kf_alphas[lo] * (1.0 - t) + kf_alphas[hi] * t

        alpha_u8 = (np.clip(alpha_f, 0.0, 1.0) * 255.0).astype(np.uint8)
        red_rgb = crimson_duotone(patch, black_lift=0.055, gamma=0.86)

        canvas = np.zeros((H, W, 4), dtype=np.uint8)
        canvas[head_top_y:H, :, :3] = red_rgb
        canvas[head_top_y:H, :, 3] = alpha_u8
        Image.fromarray(canvas, "RGBA").save(out_dir / f"f_{idx + 1:04d}.png", compress_level=1)

        if idx in (0, n_frames // 2, n_frames - 1):
            bg = np.zeros((H, W, 3), dtype=np.float32)
            bg[:, :] = np.array([238.0, 13.0, 24.0])
            a_arr = canvas[:, :, 3:4].astype(np.float32) / 255.0
            comp = (canvas[:, :, :3].astype(np.float32) * a_arr + bg * (1.0 - a_arr)).astype(np.uint8)
            samples.append(Image.fromarray(comp))

    print(f"Roto done: {out_dir.name} ({n_frames} RGBA PNGs)")
    return samples


def encode_crimson_mp4(frames_bgr: list[np.ndarray], out_path: Path, vignette_strength: float = 0.25) -> Image.Image:
    """Convert BGR frame list -> @t4ctix crimson duotone 1080x1920 24fps mp4 and return middle RGB PIL image."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.sqrt(((xx - W * 0.5) / (W * 0.62)) ** 2 + ((yy - H * 0.5) / (H * 0.58)) ** 2)
    vig = np.clip(1.0 - vignette_strength * np.maximum(0.0, dist - 0.55), 0.58, 1.0)[:, :, None]

    with tempfile.TemporaryDirectory() as td:
        for i, bgr in enumerate(frames_bgr):
            red_rgb = crimson_duotone(bgr, black_lift=0.055, gamma=0.88).astype(np.float32) * vig
            out_rgb = np.clip(red_rgb, 0, 255).astype(np.uint8)
            Image.fromarray(out_rgb).save(Path(td) / f"f_{i + 1:04d}.png", compress_level=1)
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-framerate", str(FPS),
                "-i", str(Path(td) / "f_%04d.png"),
                "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                "-pix_fmt", "yuv420p", "-colorspace", "bt709",
                "-color_primaries", "bt709", "-color_trc", "bt709",
                str(out_path),
            ],
            check=True,
        )
    mid_bgr = frames_bgr[len(frames_bgr) // 2]
    mid_red = (crimson_duotone(mid_bgr, black_lift=0.055, gamma=0.88).astype(np.float32) * vig)
    print(f"Encoded crimson mp4: {out_path.name} ({len(frames_bgr)}f)")
    return Image.fromarray(np.clip(mid_red, 0, 255).astype(np.uint8))


def crop_vertical(bgr: np.ndarray, x_center: float, y_center: float, height_frac: float) -> np.ndarray:
    """Exact 9:16 portrait crop centered at (x_center, y_center) occupying height_frac of source height, resized to 1080x1920."""
    sh, sw = bgr.shape[:2]
    ch = max(16, int(sh * height_frac))
    cw = max(16, int(ch * (W / H)))
    if cw > sw:
        cw = sw
        ch = int(cw * (H / W))
    x0 = int(np.clip(sw * x_center - cw * 0.5, 0, sw - cw))
    y0 = int(np.clip(sh * y_center - ch * 0.5, 0, sh - ch))
    crop = bgr[y0 : y0 + ch, x0 : x0 + cw]
    return cv2.resize(crop, (W, H), interpolation=cv2.INTER_LANCZOS4)


def main() -> None:
    V3_QA.mkdir(parents=True, exist_ok=True)
    shots = {s["shot_id"]: s for s in SCHEDULE["shots"]}

    # 1. Schumacher Monza '06 spoken quote roto (66f for Shot 7b)
    s7 = shots[7]
    schumi_frames = s7["end_frame"] - s7["schumi_start_frame"]
    schumi_samples = build_schumi_roto(
        V2_FOOTAGE / "schumacher_monza06.mp4",
        232.02, 234.68,
        schumi_frames,
        V3_FOOTAGE / "roto_shot07b_schumi",
        head_top_y=445,
    )

    # 2. Shot 2: 106f split -> 53f R26 Hungary hunt + 53f Bahrain '06 Alonso vs Schumi battle
    n_s2 = shots[2]["duration_frames"]
    n_s2a = n_s2 // 2
    n_s2b = n_s2 - n_s2a
    s2a_raw = extract_frames_ffmpeg(V2_FOOTAGE / "r26_hungary06.mp4", 20.00, 22.30, n_s2a)
    s2a_vert = [
        crop_vertical(f, x_center=0.50, y_center=0.49, height_frac=0.92 - 0.08 * (i / max(1, n_s2a - 1)))
        for i, f in enumerate(s2a_raw)
    ]
    s2b_raw = extract_frames_ffmpeg(V3_FOOTAGE / "battle_bahrain06.mp4", 41.20, 42.90, n_s2b)
    # Battle spans x~0.08..0.48 at 41.2s widening to center; track cleanly so both R26 & Ferrari stay visible
    s2b_vert = [
        crop_vertical(f, x_center=0.22 + 0.16 * (i / max(1, n_s2b - 1)), y_center=0.49, height_frac=0.98)
        for i, f in enumerate(s2b_raw)
    ]
    s2_mid_a = encode_crimson_mp4(s2a_vert + s2b_vert, V3_FOOTAGE / "crimson_shot02_dominance.mp4")
    s2_mid_b = Image.fromarray(crimson_duotone(s2b_vert[len(s2b_vert) // 2], black_lift=0.055, gamma=0.88))

    # 3. Shot 5 middle surge: 24f China '06 Ferrari wet onboard surge
    s5_raw = extract_frames_ffmpeg(V3_FOOTAGE / "china06_schumi_tie.mp4", 40.50, 41.80, 24)
    s5_vert = [
        crop_vertical(f, x_center=0.50, y_center=0.49, height_frac=0.92 - 0.06 * (i / 23.0))
        for i, f in enumerate(s5_raw)
    ]
    s5_mid = encode_crimson_mp4(s5_vert, V3_FOOTAGE / "crimson_shot05_collapse.mp4")

    # 4. Shot 9: 126f moving Interlagos '06 Alonso onboard + real Alonso cockpit hands-up celebration (bug & chyron free)
    n_s9 = shots[9]["duration_frames"]
    s9a_n = n_s9 // 2  # 63f moving onboard (14.0-16.6s)
    s9b_n = n_s9 - s9a_n  # 63f Alonso gloved hands-up cockpit salute (44.1-47.1s)
    s9a_raw = extract_frames_ffmpeg(V3_FOOTAGE / "alonso_brazil06_moving.mp4", 14.00, 16.60, s9a_n)
    s9b_raw = extract_frames_ffmpeg(V3_FOOTAGE / "alonso_brazil06_moving.mp4", 44.10, 47.10, s9b_n)
    # Trim bottom Team Radio / F1 chyron (y>0.68) and top-right '5' logo cleanly
    s9_vert = [
        crop_vertical(f, x_center=0.31 + 0.04 * (i / max(1, s9a_n - 1)), y_center=0.37, height_frac=0.66)
        for i, f in enumerate(s9a_raw)
    ] + [
        crop_vertical(f, x_center=0.29 + 0.06 * (i / max(1, s9b_n - 1)), y_center=0.37, height_frac=0.68)
        for i, f in enumerate(s9b_raw)
    ]
    s9_mid_a = encode_crimson_mp4(s9_vert, V3_FOOTAGE / "crimson_shot09_brazil_moving.mp4")
    s9_mid_b = Image.fromarray(crimson_duotone(s9_vert[s9a_n + s9b_n // 2], black_lift=0.055, gamma=0.88))

    # Build 2x3 visual inspection sheet
    tiles = [
        schumi_samples[1],
        Image.fromarray(crimson_duotone(s2a_vert[len(s2a_vert) // 2], black_lift=0.055, gamma=0.88)),
        s2_mid_b,
        s5_mid,
        Image.fromarray(crimson_duotone(s9_vert[s9a_n // 2], black_lift=0.055, gamma=0.88)),
        s9_mid_b,
    ]
    labels = [
        "Shot7b Roto Schumi",
        "Shot2a Hungary '06",
        "Shot2b Bahrain Battle",
        "Shot5b China '06 Surge",
        "Shot9a Brazil Onboard",
        "Shot9b Brazil Fist Pump",
    ]
    cell_w, cell_h = 360, 640
    sheet = Image.new("RGB", (cell_w * 3, cell_h * 2), (10, 0, 0))
    for i, (im, lbl) in enumerate(zip(tiles, labels)):
        t = im.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(t)
        d.rectangle([0, 0, 260, 28], fill=(0, 0, 0))
        d.text((8, 6), lbl, fill=(255, 255, 255))
        sheet.paste(t, ((i % 3) * cell_w, (i // 3) * cell_h))
    out_qa = V3_QA / "v3_real_clips_check.png"
    sheet.save(out_qa)
    print(f"Saved QA sheet: {out_qa}")


if __name__ == "__main__":
    main()
