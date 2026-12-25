"""Build EXIF-scrubbed 1080x1920 sRGB thumbnail cover for Episode 18."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep18_tesla_door_ban")
BASE_PNG = EP_DIR / "ep18_thumb_base.png"
OUT_JPG = EP_DIR / "ep18_thumbnail_1080x1920.jpg"


def load_font(size: int):
    for p in (r"C:\Windows\Fonts\ariblk.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def main() -> None:
    im = Image.open(BASE_PNG).convert("RGB").resize((1080, 1920), Image.LANCZOS)
    d = ImageDraw.Draw(im)

    # Stacked bold 2-line headline strictly inside x=18%..82%, y=10%..24%
    f1 = load_font(94)
    f2 = load_font(98)

    lines = [
        ("HIDDEN EXIT", f1, (255, 255, 255), 88),
        ("BANNED JAN 1", f2, (255, 212, 0), 192),
    ]
    for txt, fnt, fill, cy in lines:
        bb = d.textbbox((0, 0), txt, font=fnt)
        tw = bb[2] - bb[0]
        x = (1080 - tw) // 2
        # Heavy black stroke for instant mobile thumbnail legibility
        d.text((x, cy), txt, font=fnt, fill=fill, stroke_width=10, stroke_fill=(10, 12, 16))

    # Clean EXIF-free sRGB save
    clean = Image.new("RGB", im.size)
    clean.paste(im)
    clean.save(OUT_JPG, "JPEG", quality=93, subsampling=0)
    print(f"SAVED THUMB: {OUT_JPG} ({OUT_JPG.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
