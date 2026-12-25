"""Generate crisp PNG textures for Ep 18 using system Python + Pillow + NumPy."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

TEX_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\assets\3d\ep18\textures")
TEX_DIR.mkdir(parents=True, exist_ok=True)


def load_font(size: int, bold: bool = True):
    for c in (
        r"C:\Windows\Fonts\ariblk.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ):
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


# 1. Yellow/black emergency door release sticker (1024x512)
img = Image.new("RGBA", (1024, 512), (255, 206, 0, 255))
d = ImageDraw.Draw(img)
d.rectangle([14, 14, 1010, 498], outline=(18, 18, 20, 255), width=20)
for x in range(-512, 1100, 64):
    d.polygon([(x, 14), (x + 32, 14), (x + 74, 96), (x + 42, 96)], fill=(18, 18, 20, 255))
d.text((64, 128), "EMERGENCY EXIT", font=load_font(86), fill=(18, 18, 20, 255))
d.text((64, 240), "LIFT MAT -> PULL CABLE", font=load_font(58), fill=(180, 18, 22, 255))
d.polygon([(460, 340), (564, 340), (564, 405), (610, 405), (512, 472), (414, 405), (460, 405)], fill=(18, 18, 20, 255))
img.save(TEX_DIR / "tex_emergency_sticker.png")

# 2. Bright showroom concrete tile floor (2048x2048)
fimg = Image.new("RGB", (2048, 2048), (222, 227, 234))
fd = ImageDraw.Draw(fimg)
for g in range(0, 2048, 512):
    fd.line([(g, 0), (g, 2048)], fill=(182, 190, 204), width=6)
    fd.line([(0, g), (2048, g)], fill=(182, 190, 204), width=6)
arr = np.asarray(fimg, dtype=np.int16)
rng = np.random.default_rng(18)
arr = np.clip(arr + rng.integers(-6, 7, size=(2048, 2048, 1)), 0, 255).astype(np.uint8)
Image.fromarray(arr).save(TEX_DIR / "tex_showroom_floor.png")

# 3. 12V Battery label (1024x512)
bi = Image.new("RGBA", (1024, 512), (24, 28, 34, 255))
bd = ImageDraw.Draw(bi)
bd.rectangle([20, 20, 1004, 492], outline=(0, 210, 255, 255), width=14)
bd.text((70, 90), "12V LOW VOLTAGE", font=load_font(82), fill=(0, 220, 255, 255))
bd.text((70, 230), "DOOR LATCH POWER", font=load_font(62), fill=(240, 244, 250, 255))
bd.text((70, 345), "CUTS OFF ON IMPACT", font=load_font(54), fill=(255, 92, 66, 255))
bi.save(TEX_DIR / "tex_12v_label.png")

# 4. GB 48001-2026 showroom safety sign (1536x768)
si = Image.new("RGBA", (1536, 768), (248, 250, 253, 255))
sd = ImageDraw.Draw(si)
sd.rectangle([0, 0, 1536, 170], fill=(205, 24, 34, 255))
sd.text((66, 36), "GB 48001-2026  •  BANNED", font=load_font(78), fill=(255, 255, 255, 255))
sd.text((66, 230), "EFFECTIVE JAN 1, 2027", font=load_font(90), fill=(18, 22, 28, 255))
sd.text((66, 385), "DIRECT MECHANICAL BACKUP", font=load_font(66), fill=(36, 44, 56, 255))
sd.text((66, 480), "REQUIRED INSIDE & OUTSIDE", font=load_font(66), fill=(205, 24, 34, 255))
si.save(TEX_DIR / "tex_gb_sign.png")

print("GENERATED 4 TEXTURES IN", TEX_DIR)
