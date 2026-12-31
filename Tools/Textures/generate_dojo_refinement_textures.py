"""Generate original, tileable wear masks and small detail textures for dojo v08."""
from pathlib import Path
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
OUT = ROOT / "SourceAssets" / "DojoRefinement"
OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(1603)
random.seed(1603)


def unit(a):
    a = a.astype(np.float32)
    return (a - a.min()) / max(1e-6, float(a.max() - a.min()))


def periodic_noise(size, cycles):
    white = RNG.normal(0, 1, (size, size))
    spectrum = np.fft.fft2(white)
    freq = np.fft.fftfreq(size)
    kx, ky = np.meshgrid(freq, freq)
    cutoff = cycles / size
    spectrum *= np.exp(-(kx * kx + ky * ky) / (2 * cutoff * cutoff))
    return unit(np.fft.ifft2(spectrum).real)


def save_rgb(name, array):
    Image.fromarray(np.uint8(np.clip(array, 0, 255)), "RGB").save(OUT / name)


def save_rgba(name, array):
    Image.fromarray(np.uint8(np.clip(array, 0, 255)), "RGBA").save(OUT / name)


# Neutral, seamless surface variation: broad dust plus granular dark pores.
size = 1024
broad = periodic_noise(size, 6)
medium = periodic_noise(size, 28)
fine = periodic_noise(size, 95)
mask = .98 - .22 * broad - .13 * medium + .055 * fine
pores = RNG.random((size, size))
mask[pores > .997] -= .22
mask = np.clip(mask, .58, 1.0)
Image.fromarray(np.uint8(mask * 255), "L").save(OUT / "T_Dojo_Grunge.png")

# Moss and water staining, strongest near the wall base, with vertical runnels.
size = 512
yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / (size - 1)
base = np.clip((yy - .20) / .80, 0, 1) ** 1.45
cloud = periodic_noise(size, 9)
runnels = .50 + .25 * np.sin(xx * 93 + cloud * 5) + .20 * np.sin(xx * 181 + 1.7)
alpha = np.clip((base * (cloud * .85 + runnels * .55) - .16) * 1.65, 0, .78)
color = np.zeros((size, size, 4), dtype=np.float32)
color[..., 0] = 37 + cloud * 17
color[..., 1] = 45 + cloud * 22
color[..., 2] = 28 + cloud * 12
color[..., 3] = alpha * 255
save_rgba("T_Dojo_WallStain.png", color)

# Soft sole marks, heel scuffs and dragged practice scratches in one decal atlas.
size = 1024
scuff = Image.new("L", (size, size), 0)
draw = ImageDraw.Draw(scuff)
for i in range(20):
    cx = random.randint(110, 914)
    cy = random.randint(90, 934)
    angle = random.uniform(-.75, .75)
    length = random.randint(62, 100)
    width = random.randint(23, 34)
    sole = Image.new("L", (160, 220), 0)
    sd = ImageDraw.Draw(sole)
    sd.ellipse((80 - width, 28, 80 + width, 28 + length), fill=random.randint(28, 67))
    sd.ellipse((80 - width * .70, 34 + length, 80 + width * .70, 55 + length), fill=random.randint(24, 55))
    sole = sole.rotate(math.degrees(angle), resample=Image.Resampling.BICUBIC, expand=True)
    scuff.paste(sole, (cx - sole.width // 2, cy - sole.height // 2), sole)
for i in range(44):
    x = random.randint(80, 944)
    y = random.randint(80, 944)
    length = random.randint(35, 160)
    draw.arc((x - length, y - length // 3, x + length, y + length // 3), random.randint(5, 80), random.randint(100, 175), fill=random.randint(22, 60), width=random.randint(1, 4))
scuff = scuff.filter(ImageFilter.GaussianBlur(2.0))
color = np.zeros((size, size, 4), dtype=np.float32)
color[..., :3] = (63, 55, 43)
color[..., 3] = np.asarray(scuff)
save_rgba("T_Dojo_Scuff.png", color)

# Pine spray alpha card. Draw at 2x then downsample for clean needle edges.
size = 1024
pine = Image.new("RGBA", (size, size), (0, 0, 0, 0))
draw = ImageDraw.Draw(pine)
origin = np.array([512.0, 690.0])
for branch in range(19):
    angle = math.radians(-166 + branch * 18.4 + random.uniform(-5, 5))
    length = random.uniform(250, 410)
    direction = np.array([math.cos(angle), math.sin(angle)])
    end = origin + direction * length
    draw.line((*origin, *end), fill=(49, 71, 35, 255), width=5)
    for j in range(4, 18):
        center = origin + direction * (length * j / 19)
        for side in (-1, 1):
            needle_angle = angle + side * random.uniform(.48, .95)
            needle_len = random.uniform(38, 90) * (1.12 - .35 * j / 19)
            tip = center + np.array([math.cos(needle_angle), math.sin(needle_angle)]) * needle_len
            shade = random.randint(0, 24)
            draw.line((*center, *tip), fill=(35 + shade, 62 + shade, 27 + shade // 2, 255), width=random.choice([3, 3, 4]))
pine = pine.resize((512, 512), Image.Resampling.LANCZOS)
pine.save(OUT / "T_Dojo_PineNeedles.png")

# Woven straw with subdued fibres and a matching tangent-space normal.
size = 1024
noise = periodic_noise(size, 45)
yy, xx = np.mgrid[0:size, 0:size]
weave = .50 + .18 * np.sin(xx * math.pi / 5.0) + .12 * np.sin(yy * math.pi / 9.0)
weave += .08 * np.sin((xx + yy) * math.pi / 17.0) + (noise - .5) * .18
weave = unit(weave)
base = np.stack((105 + weave * 54, 88 + weave * 44, 52 + weave * 30), axis=-1)
save_rgb("T_Dojo_Straw.png", base)
dy, dx = np.gradient(weave)
normal = np.stack((-dx * 2.2, -dy * 2.2, np.ones_like(weave)), axis=-1)
normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
save_rgb("T_Dojo_StrawNormal.png", normal * 127.5 + 127.5)

# Small source sheet for review; these files stay outside Content.
items = [
    ("Grunge", "T_Dojo_Grunge.png"),
    ("Wall stain", "T_Dojo_WallStain.png"),
    ("Training scuff", "T_Dojo_Scuff.png"),
    ("Pine spray", "T_Dojo_PineNeedles.png"),
    ("Woven straw", "T_Dojo_Straw.png"),
    ("Straw normal", "T_Dojo_StrawNormal.png"),
]
cell = 360
sheet = Image.new("RGB", (cell * 3, (cell + 38) * 2), "#22282a")
sd = ImageDraw.Draw(sheet)
font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 20)
for i, (label, filename) in enumerate(items):
    im = Image.open(OUT / filename).convert("RGBA")
    bg = Image.new("RGBA", im.size, "#777b78")
    bg.alpha_composite(im)
    bg = bg.convert("RGB").resize((cell, cell), Image.Resampling.LANCZOS)
    x, y = (i % 3) * cell, (i // 3) * (cell + 38)
    sheet.paste(bg, (x, y))
    sd.text((x + 12, y + cell + 7), label, font=font, fill="#eeeeea")
sheet.save(OUT / "texture_sheet.jpg", quality=92)
print("DOJO_REFINEMENT_TEXTURES_OK")
for _, filename in items:
    path = OUT / filename
    print(f"{filename}: {path.stat().st_size} bytes")
print(f"texture_sheet.jpg: {(OUT / 'texture_sheet.jpg').stat().st_size} bytes")
