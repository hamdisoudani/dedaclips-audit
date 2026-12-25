"""
Center-crops & Lanczos-resizes all 6 Google Flow Ep 10 comic plates to exact 1080x1920 sRGB JPEGs
inside video_montage/public/dedaclips/ep10/shot{1..6}.jpg.
"""
from __future__ import annotations

from pathlib import Path
from PIL import Image

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep10_iex_speed_bump")
PLATES_DIR = EP_DIR / "plates"
PUB_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage\public\dedaclips\ep10")


def prep_plate(src: Path, dst: Path) -> None:
    im = Image.open(src).convert("RGB")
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
    im.save(dst, format="JPEG", quality=95, subsampling=0)
    print(f"[prep] {src.name} ({w}x{h}) -> {dst.name} ({im.size[0]}x{im.size[1]})")


def main() -> None:
    PUB_DIR.mkdir(parents=True, exist_ok=True)
    for sid in range(1, 7):
        src = PLATES_DIR / f"shot{sid}_raw.jpg"
        dst = PUB_DIR / f"shot{sid}.jpg"
        prep_plate(src, dst)


if __name__ == "__main__":
    main()
