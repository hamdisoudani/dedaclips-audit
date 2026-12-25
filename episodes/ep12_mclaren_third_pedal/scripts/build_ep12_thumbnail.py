import os
from PIL import Image, ImageDraw, ImageFont

EP_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep12_mclaren_third_pedal"
RAW_PNG = os.path.join(EP_DIR, "thumbnail", "thumb_raw_cycles.png")
OUT_JPG = os.path.join(EP_DIR, "ep12_thumbnail_1080x1920.jpg")


def pick_font(size: int):
    for path in (
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\seguibl.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def draw_outlined_centered(draw, text: str, center_x: int, y: int, font, fill: str, stroke: str = "#090D14", stroke_w: int = 8):
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw = bbox[2] - bbox[0]
    x = center_x - tw // 2
    draw.text((x, y + 6), text, font=font, fill="#090D14", stroke_width=stroke_w, stroke_fill="#090D14")
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke)
    return bbox[3] - bbox[1]


def main():
    img = Image.open(RAW_PNG).convert("RGB")
    if img.size != (1080, 1920):
        img = img.resize((1080, 1920), Image.Resampling.LANCZOS)

    draw = ImageDraw.Draw(img)

    # Strictly inside safe center-top sky zone: x in [18%..82%] = [194..886], y in [11%..24%] = [211..460]
    font_top = pick_font(118)
    font_sub = pick_font(94)

    for f, txt in ((font_top, "$60 PEDAL"), (font_sub, "F1 SECRET?!")):
        bb = draw.textbbox((0, 0), txt, font=f, stroke_width=9)
        w = bb[2] - bb[0]
        assert w <= 692, f"Headline '{txt}' width {w}px exceeds x=18%..82% safe zone (692px)"

    draw_outlined_centered(draw, "$60 PEDAL", 540, 212, font_top, fill="#FFD83B", stroke="#090D14", stroke_w=9)
    draw_outlined_centered(draw, "F1 SECRET?!", 540, 344, font_sub, fill="#FFFFFF", stroke="#090D14", stroke_w=8)

    # Stripped clean RGB JPEG with zero EXIF, ICC profile, or metadata comments
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    clean.save(OUT_JPG, format="JPEG", quality=95, subsampling=0, optimize=True)
    print("THUMB_SAVED", OUT_JPG, os.path.getsize(OUT_JPG))


if __name__ == "__main__":
    main()
