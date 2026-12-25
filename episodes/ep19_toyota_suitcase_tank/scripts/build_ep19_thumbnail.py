import os
from PIL import Image, ImageDraw, ImageFont

EP_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep19_toyota_suitcase_tank"
RAW_PNG = os.path.join(EP_DIR, "thumbnail", "thumb_raw_cycles.png")
OUT_JPG = os.path.join(EP_DIR, "ep19_thumbnail_1080x1920.jpg")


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


def draw_outlined_centered(draw, text: str, center_x: int, y: int, font, fill: str, stroke: str = "#090D14", stroke_w: int = 11):
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw = bbox[2] - bbox[0]
    x = center_x - tw // 2
    draw.text((x, y + 7), text, font=font, fill="#090D14", stroke_width=stroke_w, stroke_fill="#090D14")
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke)
    return bbox[3] - bbox[1]


def main():
    img = Image.open(RAW_PNG).convert("RGB")
    if img.size != (1080, 1920):
        img = img.resize((1080, 1920), Image.Resampling.LANCZOS)

    draw = ImageDraw.Draw(img)
    font_top = pick_font(124)
    font_sub = pick_font(112)

    # Strictly inside safe center-top zone: x in [18%..82%] = [194..886] (<= 692px wide), y in [11%..24%]
    for f, txt in ((font_top, "TRUNK IN"), (font_sub, "GAS TANK?!")):
        bb = draw.textbbox((0, 0), txt, font=f, stroke_width=11)
        w = bb[2] - bb[0]
        assert w <= 692, f"Headline '{txt}' width {w}px exceeds 692px safe zone"

    draw_outlined_centered(draw, "TRUNK IN", 540, 212, font_top, fill="#FFFFFF", stroke="#090D14", stroke_w=11)
    draw_outlined_centered(draw, "GAS TANK?!", 540, 344, font_sub, fill="#FFD83B", stroke="#090D14", stroke_w=11)

    clean = Image.new("RGB", img.size)
    clean.paste(img)
    clean.save(OUT_JPG, format="JPEG", quality=95, subsampling=0, optimize=True)
    print("THUMB_SAVED", OUT_JPG, os.path.getsize(OUT_JPG))


if __name__ == "__main__":
    main()
