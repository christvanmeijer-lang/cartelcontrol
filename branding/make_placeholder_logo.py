#!/usr/bin/env python3
"""Buat logo sementara (branding/logo.png) dari nama aplikasi di branding.json.

Ganti file branding/logo.png dengan logo kantor asli kapan saja: PNG persegi,
minimal 1024x1024, latar transparan.
"""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BRAND_DIR = Path(__file__).resolve().parent
name = json.loads((BRAND_DIR / "branding.json").read_text(encoding="utf-8"))["app_name"]

# Inisial: huruf besar di dalam nama (CartelControl -> CC), atau 2 huruf pertama.
caps = "".join(c for c in name if c.isupper())[:2]
initials = caps if len(caps) == 2 else name[:2].upper()

S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

# Latar: kotak membulat dengan gradasi biru.
grad = Image.new("RGBA", (S, S))
top, bottom = (37, 117, 252), (12, 64, 160)
for y in range(S):
    t = y / (S - 1)
    grad.paste(tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,), (0, y, S, y + 1))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=230, fill=255)
img.paste(grad, (0, 0), mask)

# Ikon monitor sederhana + inisial.
d = ImageDraw.Draw(img)
d.rounded_rectangle((182, 222, 842, 692), radius=48, outline="white", width=44)
d.rectangle((462, 692, 562, 790), fill="white")
d.rounded_rectangle((332, 772, 692, 822), radius=25, fill="white")

font = None
for f in ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
    if Path(f).exists():
        font = ImageFont.truetype(f, 250)
        break
font = font or ImageFont.load_default(size=250)
l, t, r, b = d.textbbox((0, 0), initials, font=font)
d.text(((S - (r - l)) // 2 - l, 457 - (b - t) // 2 - t), initials, font=font, fill="white")

img.save(BRAND_DIR / "logo.png")
print(f"Logo sementara dibuat: {BRAND_DIR / 'logo.png'} ({initials})")
