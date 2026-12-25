"""
Build Ep 16 v2 @t4ctix-styled 1080x1920 Vertical Thumbnail.
Composites high-res 64-spp Blender R26 wireframe pass onto luminous #EE0D18 red
with giant condensed Anton headline 'BANNED / 9 KG SECRET' behind the R26 silhouette.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
FG_PNG = EP_DIR / "v2_renders" / "thumb_r26_wireframe.png"
OUT_JPG = EP_DIR / "ep16_v2_thumbnail_1080x1920.jpg"

W, H = 1080, 1920
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
dist = np.clip(np.sqrt(((xx - W * 0.5) / (W * 0.62)) ** 2 + ((yy - H * 0.48) / (H * 0.56)) ** 2), 0.0, 1.0)
bg = np.zeros((H, W, 3), dtype=np.float32)
bg[:, :, 0] = 246.0 - dist * 82.0
bg[:, :, 1] = 16.0 * (1.0 - dist)
bg[:, :, 2] = 26.0 * (1.0 - dist)

canvas = Image.fromarray(bg.astype(np.uint8), mode="RGB").convert("RGBA")
draw = ImageDraw.Draw(canvas)

font_path = r"C:\Windows\Fonts\impact.ttf"
f_big = ImageFont.truetype(font_path, 255)
f_sub = ImageFont.truetype(font_path, 128)

t1 = "BANNED"
b1 = draw.textbbox((0, 0), t1, font=f_big)
draw.text(((W - (b1[2] - b1[0])) // 2, 195), t1, fill=(9, 3, 4), font=f_big)

t2 = "9 KG SECRET"
b2 = draw.textbbox((0, 0), t2, font=f_sub)
draw.text(((W - (b2[2] - b2[0])) // 2, 465), t2, fill=(255, 255, 255), font=f_sub)

fg = Image.open(FG_PNG).convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
canvas.alpha_composite(fg)

# Crisp black pill footer well below the bright white kerb square
d2 = ImageDraw.Draw(canvas)
badge_txt = "2006 RENAULT R26 · MASS DAMPER"
f_foot = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 34)
bf = d2.textbbox((0, 0), badge_txt, font=f_foot)
tw, th = bf[2] - bf[0], bf[3] - bf[1]
px, py = (W - tw) // 2, 1650
d2.rounded_rectangle([px - 28, py - 14, px + tw + 28, py + th + 20], radius=12, fill=(9, 3, 4, 240))
d2.text((px, py), badge_txt, fill=(255, 255, 255), font=f_foot)

canvas.convert("RGB").save(OUT_JPG, quality=95)
print(f"Saved thumbnail: {OUT_JPG}")
