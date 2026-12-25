"""
Builds custom 1080x1920 sRGB thumbnail for @JustDedaClips Ep 10 directly from Google Flow Shot 1 plate
(100% Thumbnail-to-Frame-0 visual continuity).
Composites stacked 2-line 3D comic headline strictly inside x=18%..82% (194..886px), y=10%..24% (192..460px)
right inside the bright upper sky band, keeping the bottom 32% 100% text-free. Exports metadata-scrubbed JPEG via ffmpeg.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep10_iex_speed_bump")
RAW_THUMB = EP_DIR / "plates" / "shot1_v2_raw.jpg"
TMP_PNG = EP_DIR / "thumbnail" / "_tmp_thumb_ep10.png"
OUT_THUMB = EP_DIR / "ep10_thumbnail_1080x1920.jpg"


def load_bold_font(size: int) -> ImageFont.FreeTypeFont:
    for p in (
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\seguibl.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def fit_font(draw: ImageDraw.ImageDraw, lines: list[str], max_w: int, max_h: int) -> tuple[ImageFont.FreeTypeFont, int]:
    for sz in range(126, 48, -2):
        font = load_bold_font(sz)
        boxes = [draw.textbbox((0, 0), ln, font=font, stroke_width=11) for ln in lines]
        w_max = max(b[2] - b[0] for b in boxes)
        line_h = max(b[3] - b[1] for b in boxes)
        total_h = line_h * len(lines) + int(sz * 0.22) * (len(lines) - 1)
        if w_max <= max_w and total_h <= max_h:
            return font, line_h
    return load_bold_font(64), 70


def apply_top_sky_scrim(base_rgba: Image.Image) -> Image.Image:
    w, h = base_rgba.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(520):
        t = 1.0 - (y / 520.0)
        alpha = int((t ** 1.35) * 108)
        od.line([(0, y), (w, y)], fill=(8, 22, 52, alpha))
    return Image.alpha_composite(base_rgba, overlay)


def main() -> None:
    OUT_THUMB.parent.mkdir(parents=True, exist_ok=True)
    TMP_PNG.parent.mkdir(parents=True, exist_ok=True)

    im = Image.open(RAW_THUMB).convert("RGBA")
    w, h = im.size
    target_ratio = 9.0 / 16.0
    cur_ratio = w / h
    if abs(cur_ratio - target_ratio) > 0.001:
        if cur_ratio > target_ratio:
            new_w = int(round(h * target_ratio))
            x0 = (w - new_w) // 2
            im = im.crop((x0, 0, x0 + new_w, h))
        else:
            new_h = int(round(w / target_ratio))
            y0 = (h - new_h) // 2
            im = im.crop((0, y0, w, y0 + new_h))
    if im.size != (1080, 1920):
        im = im.resize((1080, 1920), Image.Resampling.LANCZOS)

    im = apply_top_sky_scrim(im).convert("RGB")
    draw = ImageDraw.Draw(im)

    # Safe Box: x=18%..82% (194..886), y=10%..24% (192..460) — centered inside bright sky band
    safe_x0, safe_x1 = 194, 886
    safe_y0, safe_y1 = 192, 460
    max_w = safe_x1 - safe_x0
    max_h = safe_y1 - safe_y0

    lines = ["38-MILE CABLE", "BEAT WALL ST?!"]
    colors = ["#FFFFFF", "#FFD60A"]
    font, line_h = fit_font(draw, lines, max_w=max_w, max_h=max_h)
    gap = int(line_h * 0.22)
    total_h = line_h * len(lines) + gap * (len(lines) - 1)
    y_cur = safe_y0 + (max_h - total_h) // 2

    cx = 540
    for ln, col in zip(lines, colors):
        bbox = draw.textbbox((0, 0), ln, font=font, stroke_width=11)
        tw = bbox[2] - bbox[0]
        tx = cx - tw // 2 - bbox[0]
        ty = y_cur - bbox[1]
        for depth in range(10, 0, -2):
            draw.text((tx + int(depth * 0.65), ty + depth), ln, font=font, fill="#050811", stroke_width=12, stroke_fill="#050811")
        draw.text((tx, ty), ln, font=font, fill=col, stroke_width=11, stroke_fill="#070B14")
        y_cur += line_h + gap

    im.save(TMP_PNG, format="PNG")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(TMP_PNG),
            "-map_metadata",
            "-1",
            "-q:v",
            "2",
            "-pix_fmt",
            "yuvj420p",
            str(OUT_THUMB),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if TMP_PNG.exists():
        TMP_PNG.unlink()
    print(f"[ep10_thumb] Saved scrubbed thumbnail {im.size[0]}x{im.size[1]} -> {OUT_THUMB}")


if __name__ == "__main__":
    main()
