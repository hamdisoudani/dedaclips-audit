"""
Prepare real 2006 Briatore & Alonso clips for Ep 16 (Hybrid v10.0).
- Extracts 48kHz mono quote WAVs (briatore_quote.wav, alonso_quote.wav)
- Crops tightly onto face/shoulders, excluding bystanders & foreground clutter
- Grades into @t4ctix high-contrast crimson-black duotone
- Runs local OpenCV Haar + keyframe GrabCut (every 4th frame, linearly interpolated)
  with coverage-guarded elliptical head-and-shoulders fallback & smooth bottom fade
- Exports 1080x1920 RGBA PNGs to renders/shot10 and renders/shot11
- Saves qa/ep16_real_clips_preview.png for visual inspection
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
FOOTAGE_DIR = EP_DIR / "footage"
RENDERS_DIR = EP_DIR / "renders"
QA_DIR = EP_DIR / "qa"

W, H = 1080, 1920
FPS = 24


def extract_quote_wav(src_mp4: Path, start_s: float, dur_s: float, out_wav: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}", "-i", str(src_mp4),
            "-vn", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True,
    )


def extract_cropped_frames(
    src_mp4: Path,
    start_s: float,
    dur_s: float,
    crop_box: tuple[int, int, int, int],
) -> list[np.ndarray]:
    x, y, cw, ch = crop_box
    with tempfile.TemporaryDirectory() as td:
        pat = str(Path(td) / "f_%04d.png")
        vf = f"fps={FPS},crop={cw}:{ch}:{x}:{y}"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}", "-i", str(src_mp4),
                "-vf", vf, pat,
            ],
            check=True,
        )
        files = sorted(Path(td).glob("f_*.png"))
        return [cv2.imread(str(f), cv2.IMREAD_COLOR) for f in files]


def detect_smooth_face_boxes(frames: list[np.ndarray]) -> list[tuple[float, float, float, float]]:
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    clf = cv2.CascadeClassifier(cascade_path)
    h0, w0 = frames[0].shape[:2]
    # Sensible default portrait face region centered horizontally, upper-middle vertically
    default_box = (w0 * 0.28, h0 * 0.16, w0 * 0.44, h0 * 0.44)
    raw_boxes: list[tuple[float, float, float, float]] = []
    last = default_box
    for bgr in frames:
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        faces = clf.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(int(w0 * 0.18), int(h0 * 0.18)))
        if len(faces) > 0:
            fx, fy, fw, fh = max(faces, key=lambda r: r[2] * r[3])
            last = (float(fx), float(fy), float(fw), float(fh))
        raw_boxes.append(last)

    # Smooth EMA forward + backward so face box never jitters
    ema = list(raw_boxes)
    for i in range(1, len(ema)):
        ema[i] = tuple(0.25 * raw_boxes[i][k] + 0.75 * ema[i - 1][k] for k in range(4))  # type: ignore[assignment]
    for i in range(len(ema) - 2, -1, -1):
        ema[i] = tuple(0.5 * ema[i][k] + 0.5 * ema[i + 1][k] for k in range(4))  # type: ignore[assignment]
    return ema


def build_elliptical_portrait_matte(h: int, w: int, face_box: tuple[float, float, float, float]) -> np.ndarray:
    fx, fy, fw, fh = face_box
    cx = fx + fw * 0.5
    cy_head = fy + fh * 0.45
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    # Head/hair ellipse
    rx_h = max(fw * 0.72, w * 0.26)
    ry_h = max(fh * 0.78, h * 0.28)
    d_head = ((xx - cx) / rx_h) ** 2 + ((yy - cy_head) / ry_h) ** 2
    m_head = np.clip(1.0 - (d_head - 0.72) / 0.48, 0.0, 1.0)

    # Shoulders/torso trapezoid-ellipse below face
    cy_sh = fy + fh * 1.45
    rx_s = max(fw * 1.25, w * 0.44)
    ry_s = max(fh * 1.05, h * 0.36)
    d_sh = ((xx - cx) / rx_s) ** 2 + ((yy - cy_sh) / ry_s) ** 2
    m_sh = np.clip(1.0 - (d_sh - 0.70) / 0.52, 0.0, 1.0)
    m_sh *= np.clip((yy - (fy + fh * 0.55)) / max(10.0, fh * 0.35), 0.0, 1.0)

    return np.maximum(m_head, m_sh)


def grabcut_keyframe_mask(bgr: np.ndarray, face_box: tuple[float, float, float, float]) -> np.ndarray:
    h, w = bgr.shape[:2]
    scale = 0.25
    sw, sh = max(48, int(round(w * scale))), max(48, int(round(h * scale)))
    small = cv2.resize(bgr, (sw, sh), interpolation=cv2.INTER_AREA)

    fx, fy, fw, fh = [v * scale for v in face_box]
    mask = np.full((sh, sw), cv2.GC_PR_BGD, dtype=np.uint8)

    # Outer margins definitely background
    mx = max(2, int(sw * 0.07))
    my = max(2, int(sh * 0.05))
    mask[:my, :] = cv2.GC_BGD
    mask[:, :mx] = cv2.GC_BGD
    mask[:, sw - mx :] = cv2.GC_BGD

    # Head + shoulders PR_FGD
    x0 = max(mx, int(fx - fw * 0.55))
    x1 = min(sw - mx, int(fx + fw * 1.55))
    y0 = max(my, int(fy - fh * 0.35))
    y1 = sh
    mask[y0:y1, x0:x1] = cv2.GC_PR_FGD

    # Inner core of face/collar definite foreground
    ix0 = max(mx + 1, int(fx + fw * 0.15))
    ix1 = min(sw - mx - 1, int(fx + fw * 0.85))
    iy0 = max(my + 1, int(fy + fh * 0.12))
    iy1 = min(sh - 1, int(fy + fh * 1.15))
    if ix1 > ix0 and iy1 > iy0:
        mask[iy0:iy1, ix0:ix1] = cv2.GC_FGD

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(small, mask, None, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_MASK)
        fg = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 1.0, 0.0).astype(np.float32)
    except Exception:
        fg = build_elliptical_portrait_matte(sh, sw, (fx, fy, fw, fh))

    # Keep largest connected component to drop stray background blobs
    fg_u8 = (fg * 255).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(fg_u8, connectivity=8)
    if num_labels > 1:
        best_lbl = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        fg = np.where(labels == best_lbl, 1.0, 0.0).astype(np.float32)

    fg_full = cv2.resize(fg, (w, h), interpolation=cv2.INTER_LINEAR)
    cov = float(np.mean(fg_full > 0.5))
    ell = build_elliptical_portrait_matte(h, w, face_box)

    if cov < 0.12 or cov > 0.78:
        # Clean fallback blend if GrabCut over/under-captures noisy 2006 video
        fg_full = ell
    else:
        # Soften GrabCut edges and suppress stray background poles/doorways outside head-shoulders envelope
        wide_env = np.clip(ell * 1.15, 0.0, 1.0)
        fg_full = np.where(wide_env > 0.05, fg_full, 0.0) * (0.20 + 0.80 * wide_env)
        fg_full = np.minimum(fg_full, np.clip(ell * 1.25, 0.0, 1.0))

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    fg_full = cv2.morphologyEx(fg_full, cv2.MORPH_CLOSE, kernel)
    fg_full = cv2.GaussianBlur(fg_full, (25, 25), 5.0)
    return np.clip(fg_full, 0.0, 1.0)


def apply_t4ctix_crimson_duotone(bgr: np.ndarray) -> np.ndarray:
    """Map luminance to crushed-black (#060001) -> mid crimson (#8E080E) -> crisp red (#E0141E)."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l_ch = lab[:, :, 0]
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(6, 6))
    l_eq = clahe.apply(l_ch).astype(np.float32) / 255.0

    # Gentle S-curve contrast with crushed shadows and readable eye/face highlights
    t = np.clip((l_eq - 0.12) / (0.90 - 0.12), 0.0, 1.0)
    t = np.power(t, 1.22)
    t = t * t * (3.0 - 2.0 * t) * 0.65 + t * 0.35

    c_dark = np.array([6.0, 0.0, 1.0], dtype=np.float32)
    c_mid = np.array([142.0, 8.0, 14.0], dtype=np.float32)
    c_hi = np.array([224.0, 20.0, 30.0], dtype=np.float32)

    rgb = np.zeros((bgr.shape[0], bgr.shape[1], 3), dtype=np.float32)
    low_m = t <= 0.55
    u_low = np.clip(t / 0.55, 0.0, 1.0)[:, :, None]
    u_hi = np.clip((t - 0.55) / 0.45, 0.0, 1.0)[:, :, None]

    rgb_low = c_dark[None, None, :] * (1.0 - u_low) + c_mid[None, None, :] * u_low
    rgb_hi = c_mid[None, None, :] * (1.0 - u_hi) + c_hi[None, None, :] * u_hi
    rgb = np.where(low_m[:, :, None], rgb_low, rgb_hi)
    return np.clip(rgb, 0, 255).astype(np.uint8)


def process_clip(
    name: str,
    src_mp4: Path,
    start_s: float,
    dur_s: float,
    crop_box: tuple[int, int, int, int],
    out_dir: Path,
    wav_out: Path,
    place_top: int = 560,
    place_bottom: int = 1760,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.png"):
        old.unlink()

    extract_quote_wav(src_mp4, start_s, dur_s, wav_out)
    frames = extract_cropped_frames(src_mp4, start_s, dur_s, crop_box)
    expected_n = int(round(dur_s * FPS))
    if len(frames) > expected_n:
        frames = frames[:expected_n]
    while len(frames) < expected_n:
        frames.append(frames[-1].copy())

    ch, cw = frames[0].shape[:2]
    # Briatore turns slightly 3/4 in 23.35-25.35s; ensure wide head+hair coverage so silver hair never fades
    if "shot10" in name:
        face_boxes = [(cw * 0.20, ch * 0.06, cw * 0.54, ch * 0.48) for _ in frames]
    else:
        face_boxes = detect_smooth_face_boxes(frames)

    # Keyframe GrabCut every 4 frames, linearly interpolated for zero chatter
    key_indices = list(range(0, len(frames), 4))
    if key_indices[-1] != len(frames) - 1:
        key_indices.append(len(frames) - 1)
    if "shot10" in name:
        key_masks = {idx: build_elliptical_portrait_matte(ch, cw, face_boxes[idx]) for idx in key_indices}
    else:
        key_masks = {idx: grabcut_keyframe_mask(frames[idx], face_boxes[idx]) for idx in key_indices}

    target_h = place_bottom - place_top
    cw = frames[0].shape[1]
    ch = frames[0].shape[0]
    target_w = int(round(cw * (target_h / float(ch))))
    x_off = (W - target_w) // 2

    # Precompute vertical bottom fade across y=1480..1760 in 1080x1920 canvas
    y_fade = np.ones((H, 1), dtype=np.float32)
    fade_start, fade_end = 1480, place_bottom
    for yy in range(fade_start, min(H, fade_end)):
        u = (yy - fade_start) / float(max(1, fade_end - fade_start))
        y_fade[yy, 0] = max(0.0, 1.0 - (u * u * (3.0 - 2.0 * u)))
    y_fade[min(H, fade_end) :, 0] = 0.0

    mid_preview_path = out_dir / "frame_0001.png"
    for i, bgr in enumerate(frames):
        # Interpolate mask from surrounding keyframes
        k0 = max(k for k in key_indices if k <= i)
        k1 = min(k for k in key_indices if k >= i)
        if k0 == k1:
            mask = key_masks[k0]
        else:
            alpha_t = (i - k0) / float(k1 - k0)
            mask = key_masks[k0] * (1.0 - alpha_t) + key_masks[k1] * alpha_t

        duo_rgb = apply_t4ctix_crimson_duotone(bgr)
        # Upscale portrait cleanly with Lanczos
        rgb_big = cv2.resize(duo_rgb, (target_w, target_h), interpolation=cv2.INTER_LANCZOS4)
        mask_big = cv2.resize(mask, (target_w, target_h), interpolation=cv2.INTER_LINEAR)

        canvas = np.zeros((H, W, 4), dtype=np.uint8)
        # Crop horizontally if wider than 1080
        sx0 = max(0, -x_off)
        dx0 = max(0, x_off)
        copy_w = min(target_w - sx0, W - dx0)

        canvas[place_top:place_bottom, dx0 : dx0 + copy_w, :3] = rgb_big[:, sx0 : sx0 + copy_w]
        a_u8 = np.clip(mask_big[:, sx0 : sx0 + copy_w] * y_fade[place_top:place_bottom, :] * 255.0, 0, 255).astype(np.uint8)
        canvas[place_top:place_bottom, dx0 : dx0 + copy_w, 3] = a_u8

        out_p = out_dir / f"frame_{i + 1:04d}.png"
        Image.fromarray(canvas, mode="RGBA").save(out_p, compress_level=4)
        if i == len(frames) // 2:
            mid_preview_path = out_p

    cov_mid = float(np.mean(np.array(Image.open(mid_preview_path))[:, :, 3] > 128)) * 100.0
    print(f"[prep_real] {name}: {len(frames)}f -> {out_dir} | wav={wav_out.name} | fg_area={cov_mid:.1f}%")
    return mid_preview_path


def make_crimson_preview(shot10_mid: Path, shot11_mid: Path, out_png: Path) -> None:
    def render_card(fg_path: Path, bg_word: str, sub_lbl: str, quote_txt: str) -> Image.Image:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        dist = np.sqrt(((xx - W * 0.5) / (W * 0.62)) ** 2 + ((yy - H * 0.46) / (H * 0.52)) ** 2)
        dist = np.clip(dist, 0.0, 1.0)
        c0 = np.array([255.0, 26.0, 36.0])
        c1 = np.array([217.0, 8.0, 18.0])
        c2 = np.array([138.0, 0.0, 6.0])
        bg = np.where(
            dist[:, :, None] < 0.55,
            c0 * (1.0 - dist[:, :, None] / 0.55) + c1 * (dist[:, :, None] / 0.55),
            c1 * (1.0 - (dist[:, :, None] - 0.55) / 0.45) + c2 * ((dist[:, :, None] - 0.55) / 0.45),
        )
        card = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
        draw = ImageDraw.Draw(card)
        font_path = r"C:\Windows\Fonts\impact.ttf"
        if not Path(font_path).exists():
            font_path = r"C:\Windows\Fonts\ariblk.ttf"
        f_big = ImageFont.truetype(font_path, 235)
        f_sub = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 34)
        f_cap = ImageFont.truetype(r"C:\Windows\Fonts\ariblk.ttf", 54)
        draw.text((W * 0.5, 390), bg_word, fill=(8, 10, 14, 255), font=f_big, anchor="mm")
        draw.text((W * 0.5, 535), sub_lbl, fill=(8, 10, 14, 210), font=f_sub, anchor="mm")

        fg = Image.open(fg_path).convert("RGBA")
        card = Image.alpha_composite(card, fg)
        d2 = ImageDraw.Draw(card)
        d2.text((W * 0.5, 1320), quote_txt, fill=(255, 216, 59, 255), font=f_cap, anchor="mm", stroke_width=8, stroke_fill=(9, 13, 20, 255))
        return card.convert("RGB")

    c1 = render_card(shot10_mid, "BRIATORE", "RENAULT TEAM BOSS · 2006", '"INTERFERE IN THE SPORT"')
    c2 = render_card(shot11_mid, "ALONSO", "2006 MONZA PRESS CONF.", '"NOT A SPORT ANYMORE"')
    sheet = Image.new("RGB", (W * 2 + 24, H), (16, 18, 22))
    sheet.paste(c1, (0, 0))
    sheet.paste(c2, (W + 24, 0))
    sheet.resize((1080, 960), Image.Resampling.LANCZOS).save(out_png)
    print(f"[prep_real] Saved side-by-side preview -> {out_png}")


def main() -> None:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    # Tight portrait crops verified directly from _probe_briatore.png and _probe_alonso.png (640x480)
    s10_mid = process_clip(
        name="shot10_briatore",
        src_mp4=FOOTAGE_DIR / "briatore_06.mp4",
        start_s=23.35,
        dur_s=2.00,
        crop_box=(96, 0, 324, 420),
        out_dir=RENDERS_DIR / "shot10",
        wav_out=FOOTAGE_DIR / "briatore_quote.wav",
        place_top=545,
        place_bottom=1760,
    )
    s11_mid = process_clip(
        name="shot11_alonso",
        src_mp4=FOOTAGE_DIR / "alonso_monza06.mp4",
        start_s=41.40,
        dur_s=2.70,
        crop_box=(140, 22, 332, 352),
        out_dir=RENDERS_DIR / "shot11",
        wav_out=FOOTAGE_DIR / "alonso_quote.wav",
        place_top=565,
        place_bottom=1750,
    )
    make_crimson_preview(s10_mid, s11_mid, QA_DIR / "ep16_real_clips_preview.png")


if __name__ == "__main__":
    main()
