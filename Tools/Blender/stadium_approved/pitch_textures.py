"""
Textures of the match strip and of the LED wicket. Run with Blender's own Python:
  python.exe pitch_textures.py <poly haven folder> <output folder> [look,look]
Pitch: 4.0 x 24.0 m, map 2048 x 4096. sg_pitch_<look>.png = colour with the relief already shaded in, sg_pitch_<look>_n.png = normal x, normal y, smoothness.
Soil photographs: Poly Haven, CC0. The wicket's sponsor name is invented.
"""
import os, subprocess, sys, tempfile
import numpy as np
import OpenImageIO as oiio
SRC, OUT = sys.argv[1], sys.argv[2]
W, H, LX, LY = 2048, 4096, 4.0, 24.0
LOOKS = {   # crack depth, live grass, dead grass, dust, tint, brightness
    "standard": (0.55, 0.07, 0.42, 0.60, (0.99, 1.0, 0.985), 1.08), "green": (0.30, 0.62, 0.40, 0.25, (0.96, 1.0, 0.93), 0.92),
    "dusty": (1.05, 0.02, 0.22, 1.00, (1.05, 0.97, 0.88), 1.02), "flat": (0.32, 0.07, 0.30, 0.30, (1.01, 1.0, 0.97), 1.08)}


def read(f, gray=False):
    a = oiio.ImageBuf(os.path.join(SRC, f)).get_pixels(oiio.FLOAT)[:, :, :3].astype("f")
    return a.mean(2) if gray else a


def save(name, a):
    a = np.clip(a, 0, 1).astype("f"); b = oiio.ImageBuf(oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], "uint8")); b.set_pixels(b.roi, a); b.write(os.path.join(OUT, name))


def tile(a, size, ox=0.0, oy=0.0, turn=False):
    """The photo repeated every `size` metres over the strip (area averaged so it stays sharp but does not flicker)."""
    n = a.shape[0]; u, v = (X + ox) / size, (Y + oy) / size
    if turn: u, v = v, -u
    px, py = (u % 1) * n, (v % 1) * n; i, j = px.astype(np.int32) % n, py.astype(np.int32) % n
    fx, fy = px - np.floor(px), py - np.floor(py)
    if a.ndim == 3: fx, fy = fx[:, :, None], fy[:, :, None]
    i1, j1 = (i + 1) % n, (j + 1) % n
    return (a[j, i] * (1 - fx) + a[j, i1] * fx) * (1 - fy) + (a[j1, i] * (1 - fx) + a[j1, i1] * fx) * fy


def shrink(a, n):
    k = a.shape[0] // n; return a[:n * k, :n * k].reshape((n, k, n, k) + a.shape[2:]).mean((1, 3))


def noise(cell, seed):
    r = np.random.default_rng(seed); g = r.random((int(LY / cell) + 3, int(LX / cell) + 3)).astype("f")
    u, v = (X + LX / 2) / cell, (Y + LY / 2) / cell; i, j = u.astype(np.int32), v.astype(np.int32); fx, fy = u - i, v - j; fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    return (g[j, i] * (1 - fx) + g[j, i + 1] * fx) * (1 - fy) + (g[j + 1, i] * (1 - fx) + g[j + 1, i + 1] * fx) * fy


def cloud(cell, seed): return noise(cell, seed) * .55 + noise(cell / 2.3, seed + 50) * .28 + noise(cell / 5.1, seed + 90) * .17
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def blur(a, r):
    for ax in (0, 1):
        k = 2 * r + 1; p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], "edge"); c = np.cumsum(p, ax, dtype="f8")
        a = ((np.take(c, range(k, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - k), ax)) / k).astype("f")
    return a


X, Y = np.meshgrid(((np.arange(W) + .5) / W - .5) * LX, (.5 - (np.arange(H) + .5) / H) * LY); X, Y = X.astype("f"), Y.astype("f")
AY = np.abs(Y)
P = {n: (shrink(read(n + "_diff.jpg"), 1024), shrink(read(n + "_disp.jpg", True), 1024)) for n in ("mud_cracked_dry_03", "brown_mud_dry", "dry_ground_01", "withered_grass")}
for n, (c, d) in P.items(): P[n] = (c / c.mean((0, 1)), (d - np.median(d)) / (d.std() + 1e-6))


def wear_maps():
    """Where feet land: (worn, crumbs, spikes). Both ends; the bowler's side is worn most."""
    r = np.random.default_rng(11); worn = np.zeros((H, W), "f"); dig = np.zeros((H, W), "f"); spikes = np.zeros((H, W), "f")
    def spot(x, y, rx, ry, a, k, depth):
        j0, j1 = max(0, int((.5 - (y + 3 * ry + .1) / LY) * H)), min(H, int((.5 - (y - 3 * ry - .1) / LY) * H)); i0, i1 = max(0, int((x - 3 * ry - .1 + 2) / 4 * W)), min(W, int((x + 3 * ry + .1 + 2) / 4 * W))
        if j1 <= j0 or i1 <= i0: return
        dx, dy = X[j0:j1, i0:i1] - x, Y[j0:j1, i0:i1] - y; u, v = dx * np.cos(a) + dy * np.sin(a), -dx * np.sin(a) + dy * np.cos(a)
        m = np.exp(-((u / rx) ** 2 + (v / ry) ** 2)); worn[j0:j1, i0:i1] = np.maximum(worn[j0:j1, i0:i1], m * k); dig[j0:j1, i0:i1] -= m * depth
    for s in (-1, 1):
        for _ in range(26): spot(r.choice((-1, 1), p=(.65, .35)) * r.normal(.72, .17), s * r.normal(8.75, .24), .06, .15, r.normal(0, .25), r.uniform(.5, 1), r.uniform(1, 5))      # front foot
        for _ in range(18): spot(r.choice((-1, 1), p=(.65, .35)) * r.normal(.62, .15), s * r.normal(10.35, .28), .06, .15, r.normal(0, .3), r.uniform(.4, .9), r.uniform(1, 4))      # back foot
        for _ in range(22): spot(r.normal(-.12 * s, .17), s * r.normal(8.95, .22), .055, .14, r.normal(1.3, .4), r.uniform(.35, .85), r.uniform(.5, 3))                             # batter's guard
        for _ in range(16): k = r.random(); spot(r.choice((-1, 1)) * (.62 + .45 * k) + r.normal(0, .06), s * (8.2 - 4.2 * k), .05, .14, r.normal(0, .2), r.uniform(.2, .5), r.uniform(.3, 1.5))   # follow-through
        for _ in range(500):
            x, y = (r.normal(0, .55), s * r.normal(9.1, .75)); i, j = int((x + 2) / 4 * W), int((.5 - y / LY) * H)
            if 2 < i < W - 3 and 2 < j < H - 3: spikes[j:j + 2, i:i + 4] = 1
    marks = np.zeros((H, W), "f")
    for s in (-1, 1):
        for _ in range(46):
            x, y, n = r.normal(-.1, .28), s * r.normal(3.9, 1.3), r.uniform(.5, 1); marks += n * np.exp(-(((X - x) / .022) ** 2 + ((Y - y) / .045) ** 2))
    return worn, dig, spikes, np.clip(marks, 0, 1)


def chalk(worn):
    m = np.zeros((H, W), "f"); jit = (noise(.10, 31) - .5) * .008
    def line(d, on): return np.where(on, step(.030, .021, np.abs(d + jit)), 0)
    for s in (-1, 1):
        m = np.maximum(m, line(Y - s * 10.06, np.abs(X) < 1.32)); m = np.maximum(m, line(Y - s * 8.84, np.abs(X) < 1.83))
        for q in (-1, 1): m = np.maximum(m, line(X - q * 1.345, (Y * s > 8.84) & (Y * s < 11.28)))
    halo = blur(m, 7) * .55 + blur(m, 22) * .35
    keep = np.clip(1.25 - worn * 1.15, 0, 1) * step(.16, .42, cloud(.05, 41) * .6 + noise(.012, 42) * .4)
    return np.clip(m * keep + halo * .30 * cloud(.12, 44) * 1.6, 0, 1), m


worn, dig, spikes, marks = wear_maps()
line, line_h = chalk(worn)
c0, h0 = P["dry_ground_01"]; c1, h1 = P["mud_cracked_dry_03"]; c2, h2 = P["brown_mud_dry"]; c3, h3 = P["withered_grass"]
FA, FAh = tile(c0, 1.7), tile(h0, 1.7)
FB, FBh = tile(c0, 2.3, .7, 1.1, True), tile(h0, 2.3, .7, 1.1, True)
CC, CCh = tile(c1, 2.9, .4, .2), tile(h1, 2.9, .4, .2)
DD, DDh = tile(c2, 1.15, .1, .3), tile(h2, 1.15, .1, .3)
GG, GGh = tile(c3, .95, .3, .7), tile(h3, .95, .3, .7)
sel, cr, dg, lv, pat = step(.42, .58, cloud(.9, 1)), cloud(1.3, 5), cloud(.55, 9), cloud(.8, 13), cloud(1.9, 17)
edge = 1.525 - np.abs(X) + (noise(.17, 21) - .5) * .10 + (noise(.045, 22) - .5) * .05
for look in (sys.argv[3].split(",") if len(sys.argv) > 3 else LOOKS):
    crack, green, dead, dust, tint, gain = LOOKS[look]
    k = lambda m: m[:, :, None]
    fine_c, fine_h = FA * k(1 - sel) + FB * k(sel), FAh * (1 - sel) + FBh * sel
    middle = step(9.6, 6.5, AY)                                      # plates open most between the good length and the crease
    big = np.clip(crack * step(.36, .60, cr) * (.45 + .55 * middle), 0, 1.2)
    crumbs = np.clip(worn * 1.25 * (.5 + dust) + dust * .30 * step(.55, .72, dg) + dust * .35 * step(8.2, 10.2, AY) * step(.38, .6, dg), 0, 1)
    straw = dead * step(.40, .62, dg) * (1 - crumbs)
    # relief in millimetres
    smooth = step(.35, .65, pat)                                     # polished by the roller
    h = np.clip(fine_h, -3, 1.2) * (.55 + .5 * crack) * (1 - .45 * smooth) + np.clip(CCh, -3, 1) * 1.7 * big + np.clip(DDh, -2, 4) * 2.1 * crumbs + np.clip(GGh, -2, 3) * .55 * straw
    h += dig * .9 + (pat - .5) * 5 - spikes * 3.0 + line * .5
    # colour: straw clay, normalised photo detail on top
    base = np.array((.640, .572, .425), "f") * k(1 - pat) + np.array((.560, .488, .338), "f") * k(pat)
    col = base * (1 + (fine_c - 1) * .55) * (1 + (CC - 1) * k(np.clip(big, 0, 1) * .75))
    col = col * k(1 - crumbs * .85) + (np.array((.632, .555, .410), "f") * (1 + (DD - 1) * .50)) * k(crumbs * .85)
    col *= k(1 - .16 * step(.55, .95, worn) - .20 * marks * (1 - .4 * worn)) * np.array(tint, "f") * gain
    gl = GG.mean(2)
    col = col * k(1 - straw * .75) + np.array((.660, .580, .400), "f") * k(np.clip(gl, .45, 1.5) * straw * .75)
    live = np.clip(green * 1.5 * step(.42, .66, lv) + green * .35, 0, 1) * step(.95, 1.25, gl * .5 + noise(.014, 23) * .5 + .45) * (1 - crumbs)
    col = col * k(1 - live * .8) + np.array((.330, .400, .165), "f") * k(np.clip(gl, .5, 1.5) * live * .8)
    e = step(.13, .0, edge) * (.35 + .65 * step(.35, .6, noise(.03, 24)))                 # turf reaches in at the cut edge
    col = col * k(1 - e * .85) + np.array((.255, .325, .125), "f") * k(np.clip(gl, .5, 1.5) * e * .85)
    cav = np.clip((h - blur(h, 6)) * .085, -.34, .14) + np.clip((h - blur(h, 40)) * .022, -.12, .08)
    col *= k(1 + cav)
    col = col * k(1 - line * .93) + np.array((.90, .89, .85), "f") * k(line * .93) * k(1 + np.clip(cav, -.25, .05) * 1.1)
    # normal: metres per pixel differ along and across
    mx, my = LX / W * 1000, LY / H * 1000
    gx, gy = np.gradient(h, axis=1) / mx, -np.gradient(h, axis=0) / my
    gx, gy = gx * 1.0, gy * 1.35
    n = 1 / np.sqrt(gx * gx + gy * gy + 1)
    gloss = np.clip(.10 + .24 * smooth * (1 - crumbs) - .1 * straw, .04, .4)
    save("sg_pitch_%s.png" % look, col); save("sg_pitch_%s_n.png" % look, np.stack([-gx * n * .5 + .5, -gy * n * .5 + .5, gloss], 2))
    print("PITCH", look, col.mean((0, 1)))
d = shrink(read("brown_mud_dry_diff.jpg"), 1024).mean(2); f = shrink(read("dry_ground_01_diff.jpg"), 1024).mean(2)
det = np.clip(.5 + (d / d.mean() - 1) * .22 + (f / f.mean() - 1) * .25, 0, 1); save("sg_pitch_detail.png", np.repeat(shrink(det[:, :, None], 512), 3, 2))

# --- LED wicket: 1024 x 1024. Left half = stump wrapped once (0.12 m round, 0.711 m high), right half = bail, spike, camera window ------------
PS = r"""Add-Type -AssemblyName System.Drawing
$b = New-Object System.Drawing.Bitmap(640, 200); $g = [System.Drawing.Graphics]::FromImage($b); $g.Clear('Black'); $g.TextRenderingHint = 'AntiAlias'
$f = New-Object System.Drawing.Font('Arial', 120, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel); $q = New-Object System.Drawing.StringFormat; $q.Alignment = 'Center'; $q.LineAlignment = 'Center'
$g.DrawString('KESTREL', $f, [System.Drawing.Brushes]::White, (New-Object System.Drawing.RectangleF(0, 0, 640, 200)), $q); $b.Save('%s')"""
td = tempfile.mkdtemp(); pg = os.path.join(td, "k.png"); open(os.path.join(td, "k.ps1"), "w").write(PS % pg)
subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(td, "k.ps1")], check=True)
word = np.rot90(oiio.ImageBuf(pg).get_pixels(oiio.FLOAT)[:, :, 0])                        # reads upwards: 640 high, 200 wide
N = 1024; r = np.random.default_rng(5); yy, xx = np.mgrid[0:N, 0:N]; z = 1 - (yy + .5) / N; u = (xx + .5) / 512
col = np.ones((N, N, 3), "f") * (.80, .80, .775); led = np.zeros((N, N), "f"); sm = np.full((N, N), .62, "f"); left = xx < 512
strips = np.max([np.exp(-(((u * 6) % 1 - .5) / .055) ** 2)], 0); dots = .5 + .5 * np.cos(z * 2 * np.pi * 48)
led[left] = (.40 + .60 * strips * (.55 + .45 * dots))[left]
col[left] *= (1 - .10 * strips * (.4 + .6 * dots))[left][:, None]                         # the strips just show through the milky shell
band = left & (z > .30) & (z < .80); col[band] = (.045, .085, .20); led[band] *= .16
for x0 in (28, 284):
    y0 = int((1 - .55) * N) - 235; w = word[::1, :]; w = w[: 640 // 1]; w = w[np.linspace(0, 639, 470).astype(int)][:, np.linspace(0, 199, 200).astype(int)]
    reg = (slice(y0, y0 + 470), slice(x0, x0 + 200)); col[reg] = col[reg] * (1 - w[:, :, None]) + np.array((.93, .93, .90)) * w[:, :, None]; led[reg] = led[reg] * (1 - w) + .55 * w
for za, zb, c in ((.295, .305, (.72, .55, .20)), (.795, .805, (.72, .55, .20)), (.955, .962, (.25, .25, .26))):
    m = left & (z > za) & (z < zb); col[m] = c; led[m] = 0
dirt = np.clip(1 - z / .075, 0, 1) * left * (.5 + .5 * r.random((N, N))); col = col * (1 - .75 * dirt[:, :, None]) + np.array((.50, .41, .28)) * .75 * dirt[:, :, None]; led *= 1 - .6 * dirt; sm -= .45 * dirt
for _ in range(150):                                                                      # scratches and ball marks
    x, y, L, a = r.integers(6, 500), r.integers(20, 1000), r.integers(8, 60), r.normal(0, .35)
    for q in range(L):
        i, j = int(x + np.sin(a) * q), int(y + np.cos(a) * q)
        if 0 <= i < 511 and 0 <= j < N: col[j, i] = col[j, i] * .72 + (.12 if _ % 3 else .2); sm[j, i] *= .5
for _ in range(9):
    x, y, s = r.uniform(30, 480), r.uniform(330, 980), r.uniform(8, 20); m = np.exp(-(((xx - x) / s) ** 2 + ((yy - y) / (s * 1.5)) ** 2)) * .45 * left; col = col * (1 - m[:, :, None]) + np.array((.42, .10, .08)) * m[:, :, None]
R = ~left; bz = z > .5; col[R & bz] = (.83, .83, .80); led[R & bz] = .75 + .25 * np.exp(-((((xx[R & bz] - 512) / 512 * 4) % 1 - .5) / .12) ** 2)
m = R & bz & (np.abs(z - .75) < .012); col[m] = (.045, .085, .20); led[m] = .1
m = R & (z < .5) & (xx < 768); col[m] = (.42, .40, .38); sm[m] = .5                         # metal spike
m = R & (z < .5) & (xx >= 768); col[m] = (.015, .016, .02); sm[m] = .95                     # lens
g = np.exp(-((xx - 860) ** 2 + (yy - 800) ** 2) / 300.) ; col += g[:, :, None] * np.array((.25, .32, .5)) * m[:, :, None]
save("sg_wicket.png", col); save("sg_wicket_m.png", np.stack([led, np.clip(sm, .05, 1), np.zeros((N, N))], 2)); print("WICKET OK")
