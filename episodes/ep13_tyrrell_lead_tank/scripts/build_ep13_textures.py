import os
import random
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep13"
os.makedirs(OUT_DIR, exist_ok=True)


def pick_font(size: int, mono: bool = False):
    candidates = (
        (
            r"C:\Windows\Fonts\consolab.ttf",
            r"C:\Windows\Fonts\lucon.ttf",
            r"C:\Windows\Fonts\ariblk.ttf",
        )
        if mono
        else (
            r"C:\Windows\Fonts\impact.ttf",
            r"C:\Windows\Fonts\ariblk.ttf",
            r"C:\Windows\Fonts\seguibl.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
        )
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def draw_centered(draw: ImageDraw.ImageDraw, text: str, cx: int, cy: int, font, fill, stroke_w: int = 0, stroke_fill="#05070A"):
    bb = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = cx - tw // 2 - bb[0]
    y = cy - th // 2 - bb[1]
    if stroke_w > 0:
        draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)
    else:
        draw.text((x, y), text, font=font, fill=fill)


def build_scale_screen(filename: str, main_txt: str, main_color: str, badge_txt: str, badge_bg: str):
    w, h = 1024, 420
    img = Image.new("RGB", (w, h), "#0D1118")
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((10, 10, w - 10, h - 10), radius=24, fill="#0B1017", outline="#323C4D", width=10)
    draw.rounded_rectangle((28, 28, w - 28, h - 28), radius=14, fill="#090D13", outline="#1F2836", width=4)
    for gy in range(44, h - 36, 18):
        draw.line((34, gy, w - 34, gy), fill="#101824", width=1)

    f_header = pick_font(34)
    draw.text((56, 44), "FIA OFFICIAL WEIGHBRIDGE • MIN 540 KG", font=f_header, fill="#7E8CA4")

    f_num = pick_font(184)
    draw_centered(draw, main_txt, 370, 222, f_num, fill=main_color, stroke_w=4, stroke_fill="#04060A")

    bx0, by0, bx1, by1 = 674, 130, 974, 344
    draw.rounded_rectangle((bx0, by0, bx1, by1), radius=20, fill=badge_bg, outline="#FFFFFF", width=5)
    parts = badge_txt.split("•")
    f_b1 = pick_font(70)
    f_b2 = pick_font(44)
    draw_centered(draw, parts[0].strip(), (bx0 + bx1) // 2, 198, f_b1, fill="#FFFFFF", stroke_w=3, stroke_fill="#090D14")
    if len(parts) > 1:
        draw_centered(draw, parts[1].strip(), (bx0 + bx1) // 2, 288, f_b2, fill="#FFF6C4", stroke_w=2, stroke_fill="#090D14")

    out = os.path.join(OUT_DIR, filename)
    img.save(out, format="PNG")
    print("SAVED", out)


def build_water_label():
    w, h = 1024, 384
    img = Image.new("RGB", (w, h), "#F5C418")
    draw = ImageDraw.Draw(img)

    draw.rectangle((0, 0, w, 46), fill="#11151D")
    draw.rectangle((0, h - 46, w, h), fill="#11151D")
    for sx in range(-60, w + 60, 64):
        draw.polygon([(sx, 0), (sx + 32, 0), (sx + 10, 46), (sx - 22, 46)], fill="#F5C418")
        draw.polygon([(sx, h - 46), (sx + 32, h - 46), (sx + 10, h), (sx - 22, h)], fill="#F5C418")

    draw.rounded_rectangle((18, 60, w - 18, h - 60), radius=14, fill="#F7CB2D", outline="#11151D", width=8)
    for rx, ry in ((46, 86), (w - 46, 86), (46, h - 86), (w - 46, h - 86)):
        draw.ellipse((rx - 12, ry - 12, rx + 12, ry + 12), fill="#7A8494", outline="#11151D", width=4)

    f_main = pick_font(104)
    f_sub = pick_font(54)
    draw_centered(draw, "WATER INJECTION", w // 2, 158, f_main, fill="#11151D")
    draw.rounded_rectangle((210, 232, w - 210, 304), radius=10, fill="#11151D")
    draw_centered(draw, "FIA LEGAL TOP-UP", w // 2, 268, f_sub, fill="#22EE77")

    out = os.path.join(OUT_DIR, "tex_water_label.png")
    img.save(out, format="PNG")
    print("SAVED", out)


def build_fuel_lab_screen():
    w, h = 1024, 512
    img = Image.new("RGB", (w, h), "#0B111C")
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((12, 12, w - 12, h - 12), radius=22, fill="#0D1522", outline="#324156", width=10)
    draw.rounded_rectangle((28, 28, w - 28, h - 28), radius=14, fill="#091019", outline="#1E2B3E", width=4)

    # Red header strip
    draw.rectangle((36, 36, w - 36, 126), fill="#C81E1A")
    f_hdr = pick_font(44)
    draw_centered(draw, "FIA LAB SPECTROMETER • DETROIT GP", w // 2, 80, f_hdr, fill="#FFFFFF", stroke_w=2, stroke_fill="#11151D")

    # Subtle spectrometer trace grid
    for gx in range(56, w - 56, 48):
        draw.line((gx, 144, gx, h - 54), fill="#121E2E", width=1)
    for gy in range(150, h - 54, 38):
        draw.line((52, gy, w - 52, gy), fill="#121E2E", width=1)

    # Amber-orange waveform trace along bottom background
    pts = [(64, 412), (160, 408), (240, 396), (320, 410), (430, 315), (495, 225), (560, 342), (650, 395), (760, 368), (850, 405), (960, 410)]
    draw.line(pts, fill="#FF9C1A", width=5)

    f_big = pick_font(156)
    draw_centered(draw, "27.5% FUEL", w // 2, 248, f_big, fill="#FF4438", stroke_w=6, stroke_fill="#06080D")

    f_bot = pick_font(38)
    draw_centered(draw, "ILLEGAL HYDROCARBONS DETECTED", w // 2, 442, f_bot, fill="#FFD83B", stroke_w=3, stroke_fill="#06080D")

    out = os.path.join(OUT_DIR, "tex_fuel_lab_screen.png")
    img.save(out, format="PNG")
    print("SAVED", out)


def build_standings_1984():
    w, h = 1024, 720
    img = Image.new("RGB", (w, h), "#F3EEE2")
    draw = ImageDraw.Draw(img)

    draw.rectangle((18, 18, w - 18, h - 18), fill="#F7F3E8", outline="#15243D", width=10)
    draw.rectangle((32, 32, w - 32, 134), fill="#15243D")
    f_title = pick_font(74)
    draw_centered(draw, "1984 F1 CONSTRUCTORS", w // 2, 82, f_title, fill="#FFD83B")

    rows = [
        ("1.  McLAREN", "143.5 PTS", False),
        ("2.  FERRARI", "57.5 PTS", False),
        ("3.  LOTUS", "47.0 PTS", False),
        ("4.  BRABHAM", "38.0 PTS", False),
        ("5.  TYRRELL", "13.0 PTS", True),
    ]
    f_row = pick_font(54)
    y = 176
    row_h = 92
    for name, pts, highlight in rows:
        bx0, by0, bx1, by1 = 54, y, w - 54, y + row_h - 10
        if highlight:
            draw.rounded_rectangle((bx0, by0, bx1, by1), radius=12, fill="#FFE6A3", outline="#C9221A", width=5)
            txt_col = "#111622"
            pts_col = "#C9221A"
        else:
            draw.rounded_rectangle((bx0, by0, bx1, by1), radius=10, fill="#EAE4D3", outline="#C6BFA9", width=2)
            txt_col = "#1A2538"
            pts_col = "#2A3954"
        draw.text((bx0 + 34, by0 + 13), name, font=f_row, fill=txt_col)
        bb = draw.textbbox((0, 0), pts, font=f_row)
        pw = bb[2] - bb[0]
        draw.text((bx1 - 34 - pw, by0 + 13), pts, font=f_row, fill=pts_col)
        y += row_h

    f_foot = pick_font(28)
    draw.text((58, h - 60), "FIA OFFICIAL CHAMPIONSHIP LEDGER — SEASON RECORD", font=f_foot, fill="#566175")

    out = os.path.join(OUT_DIR, "tex_standings_1984.png")
    img.save(out, format="PNG")
    print("SAVED", out)


def build_disqualified_bar():
    w, h = 1024, 320
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Bold translucent-crimson FIA banner with crisp white outline + distressed edges
    draw.rounded_rectangle((20, 44, w - 20, h - 44), radius=24, fill=(196, 18, 18, 242), outline=(255, 255, 255, 255), width=10)
    draw.rounded_rectangle((38, 62, w - 38, h - 62), radius=16, outline=(255, 216, 59, 245), width=6)

    f_txt = pick_font(96)
    draw_centered(draw, "DISQUALIFIED • 0 PTS", w // 2, h // 2 - 2, f_txt, fill=(255, 255, 255, 255), stroke_w=5, stroke_fill=(36, 4, 4, 255))

    rng = random.Random(1984)
    px = img.load()
    for _ in range(3800):
        sx = rng.randint(20, w - 21)
        sy = rng.randint(44, h - 45)
        r, g, b, a = px[sx, sy]
        if a > 0 and r > 140 and g < 60:
            px[sx, sy] = (r, g, b, int(a * 0.45))

    out = os.path.join(OUT_DIR, "tex_disqualified_bar.png")
    img.save(out, format="PNG")
    print("SAVED", out)


def main():
    build_scale_screen("tex_scale_476.png", "476 KG", "#FF3830", "FAIL • -64 KG", "#B51D17")
    build_scale_screen("tex_scale_508.png", "508 KG", "#FFAE20", "FILLING • -32 KG", "#B66E0C")
    build_scale_screen("tex_scale_540.png", "540 KG", "#24EE76", "PASS • LEGAL", "#138A44")
    build_water_label()
    build_fuel_lab_screen()
    build_standings_1984()
    build_disqualified_bar()


if __name__ == "__main__":
    main()
