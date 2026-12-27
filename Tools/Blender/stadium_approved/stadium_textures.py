"""
Textures for the London Ground stadium: one opaque trim atlas, one cut-out atlas, the ground and the screens.

Run with Blender's own Python (no Blender window, little memory):
  <blender>/5.3/python/bin/python.exe stadium_textures.py <ambientCG folder> <output folder>

Trim atlas: 2048 x 4096. Every strip repeats along U. STRIPS in strips.json gives, per strip: v0, v1 (0 = bottom),
metres covered by the full width, metres covered by the strip height, smoothness and metallic.
All brands on the boards are invented.
"""
import json, os, sys, glob
import numpy as np
import OpenImageIO as oiio

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)
W, H = 2048, 4096


def load(name, w, h, gray=False):
    f = glob.glob(os.path.join(SRC, name, "*Color.jpg"))[0]
    b = oiio.ImageBuf(f)
    s = oiio.ImageBuf(oiio.ImageSpec(w, h, 3, "float"))
    oiio.ImageBufAlgo.resize(s, b)
    a = s.get_pixels(oiio.FLOAT)[:, :, :3].copy()
    return a.mean(2, keepdims=True).repeat(3, 2) if gray else a


def save(path, a, ch=None):
    a = np.clip(a, 0, 1).astype("f")
    b = oiio.ImageBuf(oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], "uint8"))
    b.set_pixels(b.roi, a)
    b.write(path)


def flat(h, col, w=W):
    return np.ones((h, w, 3)) * np.array(col)


def noise(h, w, cell, amp):
    """Smooth noise that repeats along x."""
    gh, gw = max(2, h // cell + 2), max(2, w // cell)
    g = rng.random((gh, gw)) - 0.5
    y, x = np.arange(h) / h * (gh - 1.001), np.arange(w) / w * gw
    y0, x0 = y.astype(int), x.astype(int)
    fy, fx = (y - y0)[:, None], (x - x0)[None]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b = g[y0][:, x0 % gw], g[y0][:, (x0 + 1) % gw]
    c, d = g[y0 + 1][:, x0 % gw], g[y0 + 1][:, (x0 + 1) % gw]
    return ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)[:, :, None] * amp * 2


def streaks(h, amp, cell=9):
    """Rain stains: narrow vertical streaks that fade downwards, plus soft dirt."""
    t = np.repeat(noise(1, W, cell, 0.5), h, 0) + np.repeat(noise(1, W, cell * 5, 0.5), h, 0)
    return np.clip(t, 0, 1) * np.linspace(1, .35, h)[:, None, None] * amp * np.array((0.8, 0.95, 1.1))


def box(a, x0, y0, x1, y1, col, r=0.0, alpha=1.0, soft=1.0):
    """Rounded rectangle, pixels, y down."""
    X0, X1, Y0, Y1 = max(0, int(x0 - 3)), min(a.shape[1], int(x1 + 4)), max(0, int(y0 - 3)), min(a.shape[0], int(y1 + 4))
    if X1 <= X0 or Y1 <= Y0:
        return
    yy, xx = np.mgrid[Y0:Y1, X0:X1] + 0.5
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - r, (y1 - y0) / 2 - r
    dx, dy = np.abs(xx - cx) - hx, np.abs(yy - cy) - hy
    d = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r
    m = np.clip(0.5 - d / soft, 0, 1)[:, :, None] * alpha
    a[Y0:Y1, X0:X1] = a[Y0:Y1, X0:X1] * (1 - m) + np.array(col) * m


PS = r"""
Add-Type -AssemblyName System.Drawing
foreach ($l in Get-Content -Encoding UTF8 '%s') { $p = $l.Split('|'); $f = New-Object System.Drawing.Font('Arial', [single]$p[1], [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$b = New-Object System.Drawing.Bitmap(1100, 240); $g = [System.Drawing.Graphics]::FromImage($b); $g.Clear('Black'); $g.TextRenderingHint = 'AntiAlias'
$q = New-Object System.Drawing.StringFormat; $q.Alignment = 'Center'; $q.LineAlignment = 'Center'
$g.DrawString($p[2], $f, [System.Drawing.Brushes]::White, (New-Object System.Drawing.RectangleF(0, 0, 1100, 240)), $q); $b.Save($p[0]) }
"""
TEXTS = [(46, "LONDON GROUND"), (44, "MERIDIAN TEA"), (44, "HOLLOWAY & FINCH"), (44, "LONDON GROUND"), (44, "KESTREL BATS"),
         (44, "Meridian Tea"), (32, "NORTHLINE RAIL"), (32, "Holloway & Finch"), (44, "OAKWELL"), (24, "PLAY LONDON GROUND"), (34, "KESTREL BATS"), (34, "Meridian Tea"),
         (52, "LONDON GROUND"), (150, "186-4"), (60, "OVERS"), (80, "32.4"), (50, "BATTER 1   74      BATTER 2   31"), (40, "NEED 52 FROM 44 BALLS")]


def make_texts():
    """The bundled image library has no font support, so Windows draws the words (Arial) as masks."""
    import subprocess, tempfile
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "list.txt"), "w", encoding="utf8") as f:
        f.write("\n".join("%s|%d|%s" % (os.path.join(d, "%d.png" % i), s, t) for i, (s, t) in enumerate(TEXTS)))
    ps = os.path.join(d, "t.ps1")
    open(ps, "w").write(PS % os.path.join(d, "list.txt"))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps], check=True)
    return {k: oiio.ImageBuf(os.path.join(d, "%d.png" % i)).get_pixels(oiio.FLOAT)[:, :, :1] for i, k in enumerate(TEXTS)}


MASKS = make_texts()


def text(a, x, y, size, s, col, center=True):
    m = MASKS[(size, s)]
    x0, y0 = int(x - 550), int(y - 120)
    X0, X1, Y0, Y1 = max(0, x0), min(a.shape[1], x0 + 1100), max(0, y0), min(a.shape[0], y0 + 240)
    k = m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    a[Y0:Y1, X0:X1] = a[Y0:Y1, X0:X1] * (1 - k) + np.array(col) * k


STRIPS = {}
rows = []


def strip(name, a, tile_m, high_m, smooth=0.25, metal=0.0):
    rows.append((name, np.clip(a, 0, 1), tile_m, high_m, smooth, metal))


# --- seats: 16 seats in 8 m ------------------------------------------------------------------------
h = 96
a = flat(h, (0.30, 0.30, 0.30))
a *= np.linspace(1.0, 0.55, h)[:, None, None]
for i in range(16):
    x = i * 128 + 64
    t = 0.95 + rng.uniform(-0.09, 0.03)
    box(a, x - 57, 6, x + 57, h + 30, (0.60 * t, 0.61 * t, 0.62 * t), 20)
    box(a, x - 54, 8, x + 54, h + 30, (0.86 * t, 0.87 * t, 0.87 * t), 18)
    box(a, x - 42, 18, x + 42, h + 30, (0.80 * t, 0.81 * t, 0.82 * t), 14)
    box(a, x - 17, 20, x + 17, 28, (0.33, 0.33, 0.34), 4)
strip("seat_back", a - streaks(h, 0.16, 5), 8.0, 0.44, 0.45)
h = 64
a = flat(h, (0.26, 0.26, 0.26))
for i in range(16):
    x = i * 128 + 64
    box(a, x - 54, 0, x + 54, 58, (0.72, 0.73, 0.73), 16)
    box(a, x - 46, 6, x + 46, 48, (0.80, 0.81, 0.81), 14)
strip("seat_pan", a, 8.0, 0.42, 0.45)

# --- plain materials -------------------------------------------------------------------------------
c = load("Concrete034", W, 512, True)
strip("concrete", (c[:128] - c.mean()) * 0.8 + np.array((0.60, 0.59, 0.57)) + noise(128, W, 40, 0.06) - streaks(128, 0.18), 8.0, 1.0, 0.15)
strip("concrete_dark", (c[200:264] - c.mean()) * 0.8 + np.array((0.36, 0.355, 0.35)), 8.0, 0.4, 0.1)
a = flat(64, (0.86, 0.87, 0.87)) + noise(64, W, 90, 0.02)
for i in range(8):
    box(a, i * 256 - 1, 0, i * 256 + 1, 64, (0.62, 0.63, 0.64))
strip("white", a - streaks(64, 0.13),  16.0, 1.0, 0.4)
a = flat(96, (0.87, 0.88, 0.885)) + noise(96, W, 90, 0.03)
for i in range(32):
    box(a, i * 64 - 3, 0, i * 64 + 1, 96, (0.70, 0.71, 0.73))
    box(a, i * 64 + 1, 0, i * 64 + 3, 96, (0.95, 0.95, 0.95))
strip("roof_white", a - streaks(96, 0.12) - noise(96, W, 24, 0.03),  24.0, 4.0, 0.45)
a = flat(96, (0.21, 0.215, 0.23)) + noise(96, W, 60, 0.03)
for i in range(32):
    box(a, i * 64 - 3, 0, i * 64 + 1, 96, (0.13, 0.13, 0.14))
    box(a, i * 64 + 1, 0, i * 64 + 3, 96, (0.32, 0.33, 0.34))
strip("roof_dark", a, 24.0, 4.0, 0.3)
a = flat(96, (0.47, 0.49, 0.51)) + noise(96, W, 50, 0.05)
for i in range(32):
    box(a, i * 64 - 4, 0, i * 64 + 1, 96, (0.30, 0.31, 0.33))
    box(a, i * 64 + 1, 0, i * 64 + 4, 96, (0.62, 0.64, 0.66))
strip("roof_grey", a * 0.92 - streaks(96, 0.10) + noise(96, W, 24, 0.05),  20.0, 3.0, 0.35)
s = load("RoofingTiles013A", 1024, 1024)[:192]
strip("slate", np.hstack([s, s]) * 1.35 + 0.05, 12.0, 1.2, 0.3)
a = flat(64, (0.90, 0.905, 0.90)) + noise(64, W, 200, 0.03)
strip("canvas", a - streaks(64, 0.07, 30) - (np.arange(W) % 171 < 2)[None, :, None] * 0.10,  24.0, 6.0, 0.25)
wd = load("Wood049", W, 512)[100:164]
strip("timber", (wd - wd.mean()) * 0.8 * 0.7 + np.array((0.57, 0.425, 0.28)), 2.4, 0.4, 0.3)

# --- glass fronts ----------------------------------------------------------------------------------
h = 256                                             # hospitality boxes: 12 m x 3 m, doors every 1.5 m
a = flat(h, (0.10, 0.125, 0.135)) + noise(h, W, 160, 0.05)
a += np.linspace(0.12, 0.0, h)[:, None, None] * np.array((0.7, 0.9, 1.0))
for i in range(8):
    x = i * 256
    if i % 4 in (0, 2):
        box(a, x + 40, 90, x + 214, 250, (0.27, 0.215, 0.15), 0, 0.55, 30)
    for k in range(3):
        bx = x + rng.uniform(30, 210)
        box(a, bx, 12, bx + 26, 18, (0.95, 0.86, 0.62), 2, 0.9)
    box(a, x + 40, 178, x + 200, 188, (0.40, 0.36, 0.30), 2, 0.5)
    box(a, x - 5, 0, x + 6, h, (0.78, 0.79, 0.80))
    box(a, x + 126, 0, x + 131, h, (0.55, 0.57, 0.58))
box(a, 0, 0, W, 10, (0.80, 0.81, 0.82))
strip("glass_box", a, 12.0, 3.0, 0.88)
h = 256                                             # media centre: 16 m x 7 m, blue-green, two decks
a = flat(h, (0.10, 0.25, 0.24)) + noise(h, W, 200, 0.05)
a += np.linspace(0.17, -0.02, h)[:, None, None] * np.array((0.6, 1.0, 0.95))
for y, w_ in ((118, 9), (146, 5)):
    box(a, 0, y, W, y + w_, (0.40, 0.58, 0.56))
for i in range(40):
    x = rng.uniform(0, W)
    box(a, x, 86 + rng.uniform(-4, 6), x + 12, 116, (0.05, 0.08, 0.09), 5, 0.75)
    x = rng.uniform(0, W)
    box(a, x, 212 + rng.uniform(-4, 6), x + 12, 246, (0.05, 0.08, 0.09), 5, 0.75)
for k in range(5):
    x = k * 410 + rng.uniform(0, 200)
    box(a, x, 6, x + 120, 60, (0.55, 0.72, 0.70), 0, 0.35, 8)
for i in range(16):
    box(a, i * 128 - 2, 0, i * 128 + 2, h, (0.62, 0.74, 0.73))
strip("glass_green", a, 16.0, 7.0, 0.92)

# --- boards ----------------------------------------------------------------------------------------
h = 96                                              # stand fascia, 32 m
a = flat(h, (0.155, 0.125, 0.12))
box(a, 0, 0, W, 5, (0.85, 0.85, 0.85)); box(a, 0, h - 5, W, h, (0.85, 0.85, 0.85))
for i in range(4):
    text(a, i * 512 + 256, h / 2, 46, "LONDON GROUND", (0.92, 0.90, 0.86))
strip("fascia_dark", a, 32.0, 1.2, 0.3)
a = flat(h, (0.88, 0.885, 0.88))
box(a, 0, h - 8, W, h, (0.60, 0.61, 0.62))
for i, (t, cc) in enumerate((("MERIDIAN TEA", (0.45, 0.10, 0.12)), ("HOLLOWAY & FINCH", (0.10, 0.16, 0.34)),
                             ("LONDON GROUND", (0.30, 0.26, 0.24)), ("KESTREL BATS", (0.08, 0.30, 0.20)))):
    text(a, i * 512 + 256, h / 2 - 2, 44, t, cc)
strip("fascia_white", a, 32.0, 1.2, 0.3)
h = 128                                             # LED boundary boards, 48 m x 1 m
a = flat(h, (0, 0, 0))
ads = [("KESTREL BATS", (0.02, 0.30, 0.18), (1, 1, 1)), ("Meridian Tea", (0.62, 0.05, 0.09), (1, 0.95, 0.8)),
       ("NORTHLINE RAIL", (0.03, 0.10, 0.36), (1, 1, 1)), ("Holloway & Finch", (0.92, 0.90, 0.84), (0.10, 0.12, 0.25)),
       ("OAKWELL", (0.95, 0.62, 0.05), (0.10, 0.08, 0.05)), ("PLAY LONDON GROUND", (0.25, 0.07, 0.36), (1, 0.85, 0.35))]
for i, (t, bg, fg) in enumerate(ads):
    x0 = i * W / 6
    box(a, x0, 0, x0 + W / 6, h, bg)
    text(a, x0 + W / 12, h / 2, {"OAKWELL": 44, "PLAY LONDON GROUND": 24, "KESTREL BATS": 34, "Meridian Tea": 34}.get(t, 32), t, fg)
strip("led", a, 48.0, 1.0, 0.5)

# --- pavilion --------------------------------------------------------------------------------------
b = oiio.ImageBuf(os.path.join(SRC, "polyhaven", "red_brick_03_diff.jpg"))                    # real courses: 14 to 1.05 m
q = oiio.ImageBuf(oiio.ImageSpec(341, 320, 3, "float")); oiio.ImageBufAlgo.resize(q, b); q = q.get_pixels(oiio.FLOAT)[:, :, :3]
b = np.hstack([q] * 7)[:, (np.arange(W) * 2046 / W).astype(int)]
b = b.mean(2, keepdims=True) * .55 + b * .45                                                   # calmer hue, like old London stock
strip("brick", (b - b.mean((0, 1))) * 1.0 + np.array((0.500, 0.290, 0.215)) + noise(320, W, 90, 0.05) - streaks(320, 0.10), 6.3, 1.05, 0.12)
a = np.array((0.665, 0.475, 0.36)) + (c[300:396] - c.mean()) * 0.5 + noise(96, W, 40, 0.08)
for y in (4, 30, 62, 88):
    a[y:y + 4] *= 0.62
    a[y + 4:y + 8] *= 1.14
strip("terracotta", a, 8.0, 0.6, 0.2)
h = 256                                             # tall sash window: 2 m x 4 m, eight across (16 m)
a = flat(h, (0.665, 0.475, 0.36))
for i in range(8):
    x = i * 256
    box(a, x, 0, x + 256, h, (0.86, 0.86, 0.84))
    box(a, x + 26, 14, x + 230, h - 12, (0.07, 0.09, 0.11))
    box(a, x + 26, 14, x + 230, 100, (0.17, 0.22, 0.26), 0, 0.6, 24)
    if i % 3 == 0:
        box(a, x + 26, 14, x + 90, h - 12, (0.60, 0.56, 0.48), 0, 0.5)
    for q in (94, 162):
        box(a, x + q - 4, 14, x + q + 4, h - 12, (0.86, 0.86, 0.84))
    for q in (70, 126, 186):
        box(a, x + 26, q - 4, x + 230, q + 4, (0.86, 0.86, 0.84))
strip("sash", a, 16.0, 4.0, 0.7)

# --- buildings around the ground -------------------------------------------------------------------
def facade(h, floors, cols, wall, draw, tile, high, tint=0.05):
    a = wall.copy() if isinstance(wall, np.ndarray) else flat(h, wall) + noise(h, W, 64, tint)
    fw, fh = W / cols, h / floors
    for f in range(floors):
        for i in range(cols):
            draw(a, i * fw, f * fh, fw, fh, i, f)
    return a, tile, high


def bw(a, x, y, w, h, i, f):                        # black and white flats
    if i % 2 == 0:
        box(a, x, y, x + w, y + h, (0.27, 0.275, 0.28))
        box(a, x + w * 0.2, y + h * 0.2, x + w * 0.8, y + h * 0.72, (0.16, 0.18, 0.20))
    else:
        box(a, x + w * 0.12, y + h * 0.2, x + w * 0.88, y + h * 0.72, (0.22, 0.27, 0.30))
        box(a, x + w * 0.48, y + h * 0.2, x + w * 0.52, y + h * 0.72, (0.85, 0.85, 0.84))
    box(a, x, y + h * 0.94, x + w, y + h, (0.52, 0.52, 0.51))
a, t, m = facade(192, 3, 16, (0.62, 0.62, 0.60), bw, 28.0, 8.7); strip("flats_bw", a, t, m, 0.3)


def brown(a, x, y, w, h, i, f):
    if i % 4 == 1:
        box(a, x + w * 0.04, y + h * 0.12, x + w * 0.96, y + h * 0.94, (0.12, 0.13, 0.14))
        box(a, x + w * 0.04, y + h * 0.60, x + w * 0.96, y + h * 0.94, (0.66, 0.65, 0.62))
    else:
        box(a, x + w * 0.14, y + h * 0.22, x + w * 0.86, y + h * 0.70, (0.82, 0.82, 0.80))
        for q in (0.17, 0.52):
            box(a, x + w * q, y + h * 0.26, x + w * (q + 0.31), y + h * 0.66, (0.17, 0.20, 0.23))
    box(a, x, y + h * 0.96, x + w, y + h, (0.72, 0.70, 0.66))
a, t, m = facade(192, 3, 16, (0.30, 0.20, 0.155), brown, 40.0, 8.7); strip("flats_brown", a, t, m, 0.3)


def red(a, x, y, w, h, i, f):
    if i % 5 == 2:
        box(a, x, y, x + w, y + h, (0.78, 0.74, 0.67))
    box(a, x + w * 0.24, y + h * 0.16, x + w * 0.76, y + h * 0.80, (0.88, 0.87, 0.83))
    box(a, x + w * 0.29, y + h * 0.20, x + w * 0.71, y + h * 0.76, (0.13, 0.15, 0.17))
    box(a, x + w * 0.48, y + h * 0.20, x + w * 0.52, y + h * 0.76, (0.88, 0.87, 0.83))
    box(a, x + w * 0.29, y + h * 0.46, x + w * 0.71, y + h * 0.50, (0.88, 0.87, 0.83))
a, t, m = facade(192, 3, 20, (0.43, 0.235, 0.18), red, 44.0, 9.6); strip("flats_red", a, t, m, 0.2)


def glassy(a, x, y, w, h, i, f):
    box(a, x + 2, y + h * 0.14, x + w - 2, y + h * 0.90, (0.20, 0.32, 0.33))
    if i % 7 in (0, 1):
        box(a, x, y, x + w, y + h, (0.66, 0.25, 0.13))
        box(a, x + w * 0.3, y + h * 0.2, x + w * 0.7, y + h * 0.8, (0.18, 0.22, 0.25))
    if i % 3 == 0:
        box(a, x + 4, y + h * 0.2, x + w * 0.6, y + h * 0.6, (0.55, 0.66, 0.68), 0, 0.5, 10)
a, t, m = facade(160, 3, 28, (0.80, 0.80, 0.78), glassy, 42.0, 9.3); strip("flats_glass", a, t, m, 0.6)


def house(a, x, y, w, h, i, f):
    box(a, x + w * 0.28, y + h * 0.20, x + w * 0.72, y + h * 0.78, (0.92, 0.92, 0.90))
    box(a, x + w * 0.33, y + h * 0.24, x + w * 0.67, y + h * 0.74, (0.14, 0.16, 0.18))
    box(a, x + w * 0.48, y + h * 0.24, x + w * 0.52, y + h * 0.74, (0.92, 0.92, 0.90))
a, t, m = facade(128, 2, 14, (0.74, 0.70, 0.62), house, 42.0, 6.4); strip("house", a, t, m, 0.2)
g = load("Concrete034", W, 512, True)[400:464]
strip("asphalt", (g - g.mean()) * 0.5 + np.array((0.30, 0.295, 0.29)) + noise(64, W, 30, 0.05), 16.0, 4.0, 0.1)
bk = load("Bark012", 1024, 1024)[:64]
strip("bark", np.hstack([bk, bk]) * 0.6 * np.array((0.95, 0.92, 0.95)), 4.0, 1.0, 0.05)
strip("sheet", flat(48, (0.90, 0.905, 0.90)) - (np.arange(W) % 64 < 3)[None, :, None] * 0.12, 24.0, 1.0, 0.2)
strip("black", flat(32, (0.035, 0.035, 0.04)), 4.0, 1.0, 0.35)
strip("gold", flat(32, (0.78, 0.56, 0.16)), 4.0, 1.0, 0.6, 0.6)
strip("green", flat(32, (0.05, 0.22, 0.13)), 4.0, 1.0, 0.35)
strip("lamp", flat(32, (1.0, 0.98, 0.92)), 4.0, 1.0, 0.8)
strip("steel", flat(32, (0.62, 0.64, 0.66)), 4.0, 1.0, 0.45, 0.2)
strip("red", flat(32, (0.55, 0.05, 0.06)), 4.0, 1.0, 0.3)

PAD = 4                                             # repeated edge rows stop bleeding in the mip levels
atlas, mask, y = np.zeros((H, W, 3)), np.zeros((H, 64, 4)), 0
for name, a, tile, high, sm, me in rows:
    n = a.shape[0]
    atlas[y:y + PAD], atlas[y + PAD:y + PAD + n], atlas[y + PAD + n:y + 2 * PAD + n] = a[:1], a, a[-1:]
    mask[y:y + 2 * PAD + n] = (me, 1.0, 0.0, sm)
    STRIPS[name] = dict(v0=1 - (y + PAD + n - 0.5) / H, v1=1 - (y + PAD + 0.5) / H, tile=tile, high=high, smooth=sm, metal=me)
    y += n + 2 * PAD
print("atlas rows used", y, "of", H)
assert y <= H
save(os.path.join(OUT, "sg_trim_color.png"), atlas)
save(os.path.join(OUT, "sg_trim_mask.png"), mask)

# --- cut-out atlas 1024: fence, railing, ironwork, leaf clumps ---------------------------------------
C = 1024
rgb, al = flat(C, (0.88, 0.885, 0.88), C), np.zeros((C, C, 1))
CUT = {}


def cbox(x0, y0, x1, y1, r=0.0):
    box(al, x0, y0, x1, y1, (1.0,), r)


def cstrip(name, y, h, tile, high):
    CUT[name] = dict(v0=1 - (y + h) / C, v1=1 - y / C, tile=tile, high=high)


y = 8                                               # picket fence, 4 m x 1 m, pales every 0.125 m
for i in range(32):
    cbox(i * 32 + 6, y + 8, i * 32 + 25, y + 120, 6)
for q in (y + 26, y + 88):
    cbox(-9, q, C + 9, q + 12)
for i in range(3):
    cbox(i * 512 - 13, y, i * 512 + 13, y + 124, 4)
cstrip("picket", y, 124, 4.0, 0.95)
y = 144                                             # steel handrail, 4 m x 1 m
for q in (0, 34, 62, 90):
    cbox(-9, y + 4 + q, C + 9, y + 4 + q + (13 if q == 0 else 6))
for i in range(5):
    cbox(i * 256 - 7, y, i * 256 + 7, y + 112)
cstrip("rail", y, 112, 4.0, 1.0)
y = 264                                             # pavilion ironwork, 4 m x 1 m
yy, xx = np.mgrid[0:112, 0:C] + 0.5
for i in range(16):
    d = np.hypot(xx - (i * 64 + 32), yy - 56)
    ring = np.clip(5.5 - np.abs(d - 24), 0, 1) + np.clip(4.5 - np.abs(d - 9), 0, 1)
    dia = np.clip(4.5 - np.abs(np.abs(xx - i * 64) + np.abs(yy - 56) - 20), 0, 1)
    al[y:y + 112, :, 0] = np.maximum(al[y:y + 112, :, 0], np.clip(ring + dia, 0, 1))
for q in (0, 22, 82, 100):
    cbox(-9, y + q, C + 9, y + q + (12 if q in (0, 100) else 5))
for i in range(5):
    cbox(i * 256 - 9, y, i * 256 + 9, y + 112)
cstrip("iron", y, 112, 4.0, 1.0)

leaf = oiio.ImageBuf(glob.glob(os.path.join(SRC, "LeafSet024", "*Color.jpg"))[0])
lop = oiio.ImageBuf(glob.glob(os.path.join(SRC, "LeafSet024", "*Opacity.jpg"))[0])
lc = leaf.get_pixels(oiio.FLOAT)[:, :, :3]
lo = lop.get_pixels(oiio.FLOAT)[:, :, :1]
S3 = lc.shape[0] // 3
leaves = [(lc[r * S3:(r + 1) * S3, q * S3:(q + 1) * S3], lo[r * S3:(r + 1) * S3, q * S3:(q + 1) * S3]) for r in range(3) for q in range(3)]


def clump(x0, y0, size, n, dark):
    cx, cy = size / 2, size / 2
    col, a = np.ones((size, size, 3)) * np.array((0.10, 0.17, 0.05)), np.zeros((size, size, 1))
    for k in range(n):
        L, O = leaves[rng.integers(9)]
        ang, rr = rng.uniform(0, 2 * np.pi), (size / 2 - 30) * np.sqrt(rng.random()) * (0.80 + 0.2 * np.sin(5 * k))
        px, py, s = cx + np.cos(ang) * rr, cy + np.sin(ang) * rr, rng.uniform(13, 23)
        t = rng.uniform(0, 2 * np.pi)
        X0, X1, Y0, Y1 = int(max(px - s, 0)), int(min(px + s, size)), int(max(py - s, 0)), int(min(py + s, size))
        yy, xx = np.mgrid[Y0:Y1, X0:X1]
        u = ((xx - px) * np.cos(t) + (yy - py) * np.sin(t)) / s * 0.7 + 0.5
        v = (-(xx - px) * np.sin(t) + (yy - py) * np.cos(t)) / s * 0.9 + 0.5
        ok = (u > 0) & (u < 1) & (v > 0) & (v < 1)
        iu, iv = np.clip(u * S3, 0, S3 - 1).astype(int), np.clip(v * S3, 0, S3 - 1).astype(int)
        m = (O[iv, iu, 0] > 0.5) & ok
        depth = k / n
        lit = (0.35 + 0.75 * depth) * rng.uniform(0.75, 1.15) * dark
        tint = np.array((rng.uniform(0.80, 1.05), 0.86, rng.uniform(0.70, 0.95)))
        col[Y0:Y1, X0:X1][m] = (L[iv, iu] * lit * tint)[m]
        a[Y0:Y1, X0:X1][m] = 1
    rgb[y0:y0 + size, x0:x0 + size], al[y0:y0 + size, x0:x0 + size] = col, a


clump(0, 512, 512, 2300, 1.02)
clump(512, 512, 512, 1900, 1.16)
CUT["leaf0"], CUT["leaf1"] = dict(u0=0.0, u1=0.5, v0=0.0, v1=0.5), dict(u0=0.5, u1=1.0, v0=0.0, v1=0.5)
save(os.path.join(OUT, "sg_cutout.png"), np.concatenate([rgb, al], 2))

# --- ground 2048 for 200 x 200 m: mown bands, square, worn strips -------------------------------------
G, SPAN = 2048, 200.0
yy, xx = np.mgrid[0:G, 0:G]
X, Y = (xx + 0.5) / G * SPAN - SPAN / 2, SPAN / 2 - (yy + 0.5) / G * SPAN


def bands(t, width):
    return np.clip(np.sin(t / width * np.pi) * 7, -1, 1)


# One colour and one set of bands (5.6 m, along the pitch) over the whole field. The bands here are only 3 %: the rest comes
# from the lean of the blades, in the shader (see the SG_Ground material), so it turns with the view.
g = np.array((0.232, 0.318, 0.108))[None, None] * np.ones((G, G, 1))
wob = noise(G, G, 128, 0.35)[:, :, 0]
g = g * (1 + 0.03 * np.clip(np.cos((X + wob) / 5.6 * np.pi) * 5, -1, 1)[:, :, None])
dry = np.clip(noise(G, G, 90, 0.5) + noise(G, G, 31, 0.35) + noise(G, G, 11, 0.25), -1, 1)
g = g * (1 + dry * np.array((0.10, 0.045, 0.02)))
edge = np.hypot(np.maximum(np.abs(X) - 24.5, 0), np.maximum(np.abs(Y) - 9.5, 0)) + noise(G, G, 20, 1.2)[:, :, 0]
fine = np.clip(1 - edge / 4.0, 0, 1); fine = (fine * fine * (3 - 2 * fine))[:, :, None]
g = g * (1 + 0.02 * fine)                           # the square is cut a little finer: 2 %, same hue, 4 m soft edge
for k, (cx, wear) in enumerate(((0.0, 1.0), (-9.15, 0.42), (-15.2, 0.25), (9.15, 0.5), (15.2, 0.3), (18.3, 0.18), (-21.3, 0.15))):
    ex, ey = noise(G, G, 5, 0.12)[:, :, 0], noise(G, G, 7, 0.4)[:, :, 0]
    m = np.clip((1.62 - np.abs(X - cx) + ex) * 3.2, 0, 1) * np.clip((11.3 - np.abs(Y) + ey) * 1.2, 0, 1)
    ends = np.exp(-((np.abs(Y) - 9.4) / 1.6) ** 2) * np.exp(-((X - cx) / 1.0) ** 2)
    soil = np.array((0.60, 0.50, 0.30)) if k == 0 else np.array((0.50, 0.44, 0.22))
    mm = np.clip(m * (wear * 0.86) + ends * wear * 0.35 * (np.abs(X - cx) < 1.5), 0, 1)[:, :, None]
    g = g * (1 - mm) + soil * mm
if False:                                           # the match strip has its own texture (pitch_textures.py)
    for s in (-1, 1):
        for yc, hw in ((10.06, 1.32), (8.84, 1.83)):
            m = np.clip((0.06 - np.abs(Y - s * yc)) * 20 + 0.5, 0, 1) * (np.abs(X) < hw)
            g = g * (1 - m[:, :, None]) + 0.9 * m[:, :, None]
g = g * (1 + noise(G, G, 6, 0.05) + noise(G, G, 40, 0.05)) + noise(G, G, 200, 0.008)
save(os.path.join(OUT, "sg_ground.png"), g)
gt = load("Grass004", 512, 512)
save(os.path.join(OUT, "sg_grass_detail.png"), np.clip(gt / gt.mean((0, 1)) * 0.5, 0, 1))

# --- big screen ------------------------------------------------------------------------------------
a = flat(576, (0.03, 0.05, 0.10), 1024)
box(a, 0, 0, 1024, 92, (0.10, 0.22, 0.45))
text(a, 512, 46, 52, "LONDON GROUND", (1, 1, 1))
text(a, 300, 230, 150, "186-4", (1, 0.93, 0.6)); text(a, 790, 190, 60, "OVERS", (0.7, 0.8, 0.95)); text(a, 790, 270, 80, "32.4", (1, 1, 1))
text(a, 512, 410, 50, "BATTER 1   74      BATTER 2   31", (0.9, 0.95, 1)); text(a, 512, 500, 40, "NEED 52 FROM 44 BALLS", (0.55, 0.95, 0.65))
save(os.path.join(OUT, "sg_screen.png"), a)
json.dump(dict(trim=STRIPS, cut=CUT, ground_span=SPAN), open(os.path.join(OUT, "strips.json"), "w"), indent=1)
print("TEXTURES OK")

# --- night: what glows by itself, half size, black elsewhere; loaded only for night matches --------------
def emit_strip(name, k):
    s = STRIPS[name]; r0, r1 = int((1 - s["v1"]) * H), int((1 - s["v0"]) * H) + 1
    return r0, r1, atlas[r0:r1] * 1.0, k


em = np.zeros((H, W, 3))
for name, k in (("lamp", 1.0), ("led", 0.42), ("fascia_dark", 0.16), ("fascia_white", 0.12)):
    r0, r1, a, k = emit_strip(name, k); em[r0:r1] = a * k
def windows(name, cols, rows_, warm, chance, k, x0, x1, y0, y1):
    """Lights in windows: random panes with a soft fall-off to the bottom."""
    r0, r1, a, _ = emit_strip(name, 1); n = r1 - r0; dark = np.clip(1 - a.mean(2) * 2.4, 0, 1)[:, :, None]
    for f in range(rows_):
        for i in range(cols):
            if rng.random() < chance:
                c = np.array(warm) * rng.uniform(.45, 1.0) * k; X0, X1 = int((i + x0) * W / cols), int((i + x1) * W / cols); Y0, Y1 = int((f + y0) * n / rows_), int((f + y1) * n / rows_)
                em[r0 + Y0:r0 + Y1, X0:X1] = c * dark[Y0:Y1, X0:X1] * np.linspace(1, .55, Y1 - Y0)[:, None, None]
windows("glass_box", 32, 1, (1.0, .78, .50), .8, .34, .04, .96, .05, .98)
windows("glass_green", 16, 2, (.72, 1.0, .92), 1.0, .30, .03, .97, .05, .92)
windows("sash", 8, 1, (1.0, .70, .36), 1.0, .42, .1, .9, .05, .96)
for n_, c_, r_, ch in (("flats_bw", 16, 3, .3), ("flats_brown", 16, 3, .3), ("flats_red", 20, 3, .3), ("flats_glass", 28, 3, .3), ("house", 14, 2, .3)):
    windows(n_, c_, r_, (1.0, .74, .42), ch, .16, .15, .85, .2, .8)
save(os.path.join(OUT, "sg_trim_emit.png"), em.reshape(H // 2, 2, W // 2, 2, 3).mean((1, 3)))
print("NIGHT TEXTURE OK")
