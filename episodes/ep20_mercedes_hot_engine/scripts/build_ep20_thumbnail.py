import os
from PIL import Image, ImageDraw, ImageFont

EP_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep20_mercedes_hot_engine"
RAW_PNG = os.path.join(EP_DIR, "thumbnail", "thumb_raw_cycles.png")
OUT_JPG = os.path.join(EP_DIR, "ep20_thumbnail_1080x1920.jpg")


def pick_font(size: int):
    for p in (r"C:\Windows\Fonts\impact.ttf", r"C:\Windows\Fonts\ariblk.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def draw_centered(draw, text: str, cx: int, y: int, font, fill: str, stroke: str = "#090D14", sw: int = 12):
    bb = draw.textbbox((0, 0), text, font=font, stroke_width=sw)
    x = cx - (bb[2] - bb[0]) // 2
    draw.text((x, y + 7), text, font=font, fill="#090D14", stroke_width=sw, stroke_fill="#090D14")
    draw.text((x, y), text, font=font, fill=fill, stroke_width=sw, stroke_fill=stroke)


def main():
    img = Image.open(RAW_PNG).convert("RGB")
    if img.size != (1080, 1920):
        img = img.resize((1080, 1920), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(img)
    draw_centered(d, "LEGAL COLD.", 540, 200, pick_font(124), "#18C8FF")
    draw_centered(d, "FASTER HOT?", 540, 336, pick_font(122), "#FF4D4D")
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    clean.save(OUT_JPG, format="JPEG", quality=95, subsampling=0, optimize=True)
    print("THUMB_SAVED", OUT_JPG, os.path.getsize(OUT_JPG))


if __name__ == "__main__":
    main()
