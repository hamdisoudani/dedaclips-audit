import os
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

EP_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep11_toyota_turbo_spring"
RAW_PNG = os.path.join(EP_DIR, "thumbnail", "thumb_raw_cycles_v2.png")
OUT_JPG = os.path.join(EP_DIR, "ep11_thumbnail_1080x1920.jpg")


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
    # Crisp drop shadow + thick dark comic stroke
    draw.text((x, y + 6), text, font=font, fill="#090D14", stroke_width=stroke_w, stroke_fill="#090D14")
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke)
    return bbox[3] - bbox[1]


def main():
    img = Image.open(RAW_PNG).convert("RGB")
    if img.size != (1080, 1920):
        img = img.resize((1080, 1920), Image.Resampling.LANCZOS)

    # Very subtle vibrancy polish while keeping 1:1 Frame 0 continuity
    img = ImageEnhance.Color(img).enhance(1.06)
    img = ImageEnhance.Contrast(img).enhance(1.03)

    draw = ImageDraw.Draw(img)

    # Strictly inside safe center-top sky zone: x in [18%..82%] = [194..886], y in [11%..24%] = [211..460]
    font_top = pick_font(112)
    font_sub = pick_font(86)

    # Measure widths to verify strictly within 18%..82% (max width <= 690 px)
    for f, txt in ((font_top, "$5 SPRING"), (font_sub, "+50 HP CHEAT?!")):
        bb = draw.textbbox((0, 0), txt, font=f, stroke_width=8)
        w = bb[2] - bb[0]
        assert w <= 692, f"Headline '{txt}' width {w}px exceeds x=18%..82% safe zone (692px)"

    draw_outlined_centered(draw, "$5 SPRING", 540, 214, font_top, fill="#FFD83B", stroke="#090D14", stroke_w=9)
    draw_outlined_centered(draw, "+50 HP CHEAT?!", 540, 344, font_sub, fill="#FFFFFF", stroke="#090D14", stroke_w=8)

    # Save stripped JPEG with zero EXIF, ICC comment, or generator traces
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    clean.save(OUT_JPG, format="JPEG", quality=95, subsampling=0, optimize=True)
    print("THUMB_SAVED", OUT_JPG, os.path.getsize(OUT_JPG))


if __name__ == "__main__":
    main()
