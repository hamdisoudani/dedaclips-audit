"""
Prep Ep 16 v2 Real-World Footage & Rotoscoped Crimson-Duotone Speakers.
(Refined tight portrait crops, non-clipping headroom, bystander-free Briatore
silhouette, and clean press-wall-free Alonso GrabCut!)
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
FOOTAGE = EP_DIR / "footage"
V2_FOOTAGE = EP_DIR / "v2_footage"
V2_QA = EP_DIR / "v2_qa"
SCHEDULE = json.loads((EP_DIR / "v2_audio" / "shot_schedule.json").read_text(encoding="utf-8"))

W, H = 1080, 1920
FPS = 24
HAAR_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
FACE_CASCADE = cv2.CascadeClassifier(HAAR_PATH)


def crimson_duotone(bgr: np.ndarray, black_lift: float = 0.055, gamma: float = 0.88) -> np.ndarray:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    y = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    lum = np.clip((y - black_lift) / (0.94 - black_lift), 0.0, 1.0) ** gamma
    lum = lum * lum * (3.0 - 2.0 * lum) * 0.65 + lum * 0.35
    out = np.zeros_like(rgb)
    out[:, :, 0] = np.clip(lum * 238.0, 0.0, 238.0)
    out[:, :, 1] = np.clip((lum ** 2.8) * 24.0, 0.0, 24.0)
    out[:, :, 2] = np.clip((lum ** 2.5) * 32.0, 0.0, 32.0)
    return out.astype(np.uint8)


def extract_frames_ffmpeg(video_path: Path, t_start: float, t_end: float, n_frames: int) -> list[np.ndarray]:
    """Fast deterministic sequential extraction via ffmpeg at exact resampled rate."""
    dur = max(0.1, t_end - t_start)
    eff_fps = n_frames / dur
    with tempfile.TemporaryDirectory() as td:
        pat = str(Path(td) / "f_%04d.png")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{t_start:.3f}", "-t", f"{dur:.3f}", "-i", str(video_path),
                "-vf", f"fps={eff_fps:.4f}", "-vframes", str(n_frames), pat,
            ],
            check=True,
        )
        files = sorted(Path(td).glob("f_*.png"))
        frames = [cv2.imread(str(f), cv2.IMREAD_COLOR) for f in files]
    while len(frames) < n_frames:
        frames.append(frames[-1].copy())
    return frames[:n_frames]


def detect_face_track(frames: list[np.ndarray], fallback_rel: tuple[float, float, float]) -> list[tuple[float, float, float]]:
    h, w = frames[0].shape[:2]
    raw = []
    for f in frames:
        gray = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        faces = FACE_CASCADE.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(int(w * 0.28), int(h * 0.24)))
        if len(faces) > 0:
            # Always lock onto the LARGEST face (excludes smaller background reporters!)
            x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
            raw.append(((x + fw * 0.5) / w, (y + fh * 0.45) / h, max(fw, fh) * 0.52 / w))
        else:
            raw.append(raw[-1] if raw else fallback_rel)

    sm = [raw[0]]
    for cx, cy, r in raw[1:]:
        px, py, pr = sm[-1]
        sm.append((px + 0.25 * (cx - px), py + 0.25 * (cy - py), pr + 0.25 * (r - pr)))
    # Backward pass too
    for i in range(len(sm) - 2, -1, -1):
        sm[i] = tuple(0.5 * sm[i][k] + 0.5 * sm[i + 1][k] for k in range(3))  # type: ignore[assignment]
    return sm


def compute_roto_rgba(
    video_path: Path,
    t_start: float,
    t_end: float,
    n_frames: int,
    out_dir: Path,
    roi_frac: tuple[float, float, float, float],  # (x0, y0, w, h) relative crop focusing ONLY on speaker
    fallback_rel: tuple[float, float, float],
    head_top_y: int = 440,
    roto_mode: str = "grabcut",
) -> list[Image.Image]:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("f_*.png"):
        old.unlink()

    raw_frames = extract_frames_ffmpeg(video_path, t_start, t_end, n_frames)
    sh, sw = raw_frames[0].shape[:2]
    rx0 = int(roi_frac[0] * sw)
    ry0 = int(roi_frac[1] * sh)
    rcw = int(roi_frac[2] * sw)
    rch = int(roi_frac[3] * sh)
    # Match vertical portrait proportions covering head_top_y..H
    dst_h = H - head_top_y
    target_ar = W / dst_h  # ~0.73
    # Fit target_ar cleanly inside ROI without cropping speaker horizontally
    if rcw / rch > target_ar:
        rcw = int(rch * target_ar)
    else:
        rch = min(sh - ry0, int(rcw / target_ar))
    rx0 = int(np.clip(rx0, 0, sw - rcw))
    ry0 = int(np.clip(ry0, 0, sh - rch))

    crops = [f[ry0 : ry0 + rch, rx0 : rx0 + rcw] for f in raw_frames]
    track = detect_face_track(crops, fallback_rel)

    samples: list[Image.Image] = []
    # Compute keyframe GrabCut every 4 frames for crisp edge without grey arch/wall
    kf_alphas: dict[int, np.ndarray] = {}
    for idx in range(0, n_frames, 4):
        patch = cv2.resize(crops[idx], (W, dst_h), interpolation=cv2.INTER_LANCZOS4)
        cx_n, cy_n, r_n = track[idx]
        pcx = cx_n * W
        pcy = cy_n * dst_h
        pr = max(135.0, r_n * W)

        yy, xx = np.mgrid[0:dst_h, 0:W].astype(np.float32)
        # Tight anatomical head + shoulders envelope
        head_d = ((xx - pcx) / (pr * 0.96)) ** 2 + ((yy - (pcy - pr * 0.08)) / (pr * 1.12)) ** 2
        head_m = np.clip(1.0 - (head_d - 0.80) / 0.28, 0.0, 1.0)

        sh_top = pcy + pr * 0.58
        dy = np.maximum(0.0, yy - sh_top)
        half_w = pr * (0.68 + 1.35 * np.clip(dy / (pr * 1.25), 0.0, 1.0) ** 0.72)
        dx_norm = np.abs(xx - pcx) / half_w
        torso_m = np.where(yy >= sh_top, np.clip(1.0 - (dx_norm - 0.86) / 0.20, 0.0, 1.0), 0.0)
        anat = np.maximum(head_m, torso_m)

        # Zero out top 6% safety margin so silhouette NEVER touches flat rectangle ceiling
        top_guard = np.clip((yy - 40.0) / 45.0, 0.0, 1.0)
        # Zero out left/right 4% edges so silhouette NEVER touches vertical box seam
        side_guard = np.clip((xx - 30.0) / 35.0, 0.0, 1.0) * np.clip(((W - 30.0) - xx) / 35.0, 0.0, 1.0)
        anat = anat * top_guard * side_guard

        if roto_mode == "grabcut":
            gw, gh = 270, int(270 * dst_h / W)
            small = cv2.resize(patch, (gw, gh), interpolation=cv2.INTER_AREA)
            anat_s = cv2.resize(anat, (gw, gh))
            gc_mask = np.full((gh, gw), cv2.GC_BGD, dtype=np.uint8)
            gc_mask[anat_s > 0.12] = cv2.GC_PR_BGD
            gc_mask[anat_s > 0.55] = cv2.GC_PR_FGD
            # Definite face+collar core
            core_s = (((cv2.resize(xx, (gw, gh)) - cx_n * gw) / (pr * gw / W * 0.60)) ** 2 +
                      ((cv2.resize(yy, (gw, gh)) - cy_n * gh) / (pr * gh / dst_h * 0.72)) ** 2) <= 1.0
            gc_mask[core_s] = cv2.GC_FGD
            # Reject bright grey press-wall above/behind Alonso head explicitly
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
            bright_wall = (hsv[:, :, 2] > 105) & (hsv[:, :, 1] < 45) & (cv2.resize(yy, (gw, gh)) < cy_n * gh + 10)
            gc_mask[bright_wall & (anat_s < 0.85)] = cv2.GC_BGD

            bgd_m = np.zeros((1, 65), np.float64)
            fgd_m = np.zeros((1, 65), np.float64)
            try:
                cv2.grabCut(small, gc_mask, None, bgd_m, fgd_m, 4, cv2.GC_INIT_WITH_MASK)
                fg = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 1.0, 0.0).astype(np.float32)
                # Keep largest component
                n_lbl, lbls, stats, _ = cv2.connectedComponentsWithStats((fg * 255).astype(np.uint8), connectivity=8)
                if n_lbl > 1:
                    best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
                    fg = np.where(lbls == best, 1.0, 0.0).astype(np.float32)
                fg = fg * (anat_s > 0.08).astype(np.float32)
                alpha_f = cv2.resize(fg, (W, dst_h), interpolation=cv2.INTER_LINEAR)
                # Ensure core face never drops out + clip clean edge
                alpha_f = np.maximum(alpha_f, (anat > 0.88).astype(np.float32) * np.clip(1.0 - (yy - pcy) / dst_h, 0.35, 1.0))
                alpha_f = alpha_f * top_guard * side_guard
            except cv2.error:
                alpha_f = anat
        else:
            alpha_f = anat

        alpha_f = cv2.GaussianBlur(alpha_f, (13, 13), 4.0)
        alpha_f = np.clip((alpha_f - 0.06) / 0.88, 0.0, 1.0)
        kf_alphas[idx] = alpha_f

    kf_keys = sorted(kf_alphas.keys())
    for idx in range(n_frames):
        patch = cv2.resize(crops[idx], (W, dst_h), interpolation=cv2.INTER_LANCZOS4)
        # Linear interpolate alpha from surrounding keyframes
        lo = max(k for k in kf_keys if k <= idx)
        hi = min([k for k in kf_keys if k >= idx], default=lo)
        if lo == hi:
            alpha_f = kf_alphas[lo]
        else:
            t = (idx - lo) / (hi - lo)
            alpha_f = kf_alphas[lo] * (1.0 - t) + kf_alphas[hi] * t

        # Subtle bottom fade above YouTube HUD (last 110px of frame)
        bot_fade = np.clip((dst_h - np.arange(dst_h, dtype=np.float32)) / 100.0, 0.0, 1.0)[:, None]
        # Wait: let torso sit solidly right to the bottom edge (1920), no awkward floating bottom gap!
        alpha_u8 = (np.clip(alpha_f, 0.0, 1.0) * 255.0).astype(np.uint8)
        red_rgb = crimson_duotone(patch, black_lift=0.055, gamma=0.88)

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


def main() -> None:
    V2_QA.mkdir(parents=True, exist_ok=True)
    shots = {s["shot_id"]: s for s in SCHEDULE["shots"]}

    # Shot 6: Briatore face centered at x=0.573 in 640x480 -> center ROI around x=0.57
    s6_imgs = compute_roto_rgba(
        FOOTAGE / "briatore_06.mp4", 23.35, 25.60,
        shots[6]["duration_frames"],
        V2_FOOTAGE / "roto_shot06_briatore",
        roi_frac=(0.28, 0.04, 0.58, 0.96),
        fallback_rel=(0.50, 0.44, 0.30),
        head_top_y=400,
        roto_mode="anat",
    )

    # Shot 7a: Briatore face centered at x=0.456 in 640x480 -> center ROI around x=0.46
    s7 = shots[7]
    bria_frames = s7["briatore_end_frame"] - s7["start_frame"]
    n_p1 = int(round((1.60 / 2.64) * bria_frames))
    n_p2 = bria_frames - n_p1
    s7a = compute_roto_rgba(
        FOOTAGE / "briatore_06.mp4", 42.35, 43.95, n_p1,
        V2_FOOTAGE / "_tmp_s7a",
        roi_frac=(0.17, 0.04, 0.58, 0.96),
        fallback_rel=(0.50, 0.42, 0.30),
        head_top_y=400,
        roto_mode="anat",
    )
    s7b = compute_roto_rgba(
        FOOTAGE / "briatore_06.mp4", 49.72, 50.62, n_p2,
        V2_FOOTAGE / "_tmp_s7b",
        roi_frac=(0.17, 0.04, 0.58, 0.96),
        fallback_rel=(0.50, 0.42, 0.30),
        head_top_y=400,
        roto_mode="anat",
    )
    out_s7 = V2_FOOTAGE / "roto_shot07_briatore"
    out_s7.mkdir(parents=True, exist_ok=True)
    for old in out_s7.glob("f_*.png"):
        old.unlink()
    idx_out = 1
    for src_d in [V2_FOOTAGE / "_tmp_s7a", V2_FOOTAGE / "_tmp_s7b"]:
        for p in sorted(src_d.glob("f_*.png")):
            p.replace(out_s7 / f"f_{idx_out:04d}.png")
            idx_out += 1
        src_d.rmdir()

    # Shot 8: Alonso Monza tight crop + bright-wall-free GrabCut
    s8_imgs = compute_roto_rgba(
        FOOTAGE / "alonso_monza06.mp4", 41.00, 44.10,
        shots[8]["duration_frames"],
        V2_FOOTAGE / "roto_shot08_alonso",
        roi_frac=(0.24, 0.04, 0.52, 0.96),
        fallback_rel=(0.50, 0.38, 0.19),
        head_top_y=440,
        roto_mode="grabcut",
    )

    # Full-bleed previews already rendered cleanly: grab middle frame of each mp4 for the 2x3 check sheet
    full_previews = []
    for fn in ["crimson_shot02_onboard.mp4", "crimson_shot07b_schumi.mp4", "crimson_shot09_brazil.mp4"]:
        cap = cv2.VideoCapture(str(V2_FOOTAGE / fn))
        n_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.set(cv2.CAP_PROP_POS_FRAMES, n_f // 2)
        _, f = cap.read()
        cap.release()
        full_previews.append(Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)))

    tiles = [s6_imgs[1], s7a[1], s8_imgs[1], full_previews[0], full_previews[1], full_previews[2]]
    labels = ["Shot6 Roto Briatore", "Shot7a Roto Briatore", "Shot8 Roto Alonso", "Shot2 R26 Onboard", "Shot7b Schumi Smirk", "Shot9 Brazil '06"]
    cell_w, cell_h = 360, 640
    sheet = Image.new("RGB", (cell_w * 3, cell_h * 2), (10, 0, 0))
    for i, (im, lbl) in enumerate(zip(tiles, labels)):
        t = im.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(t)
        d.rectangle([0, 0, 250, 28], fill=(0, 0, 0))
        d.text((8, 6), lbl, fill=(255, 255, 255))
        sheet.paste(t, ((i % 3) * cell_w, (i // 3) * cell_h))
    out_qa = V2_QA / "real_clips_check.png"
    sheet.save(out_qa)
    print(f"Updated QA contact sheet: {out_qa}")


if __name__ == "__main__":
    main()
