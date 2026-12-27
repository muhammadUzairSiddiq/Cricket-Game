"""
Colour, normal and roughness maps for the cricket balls and the bats. One mesh, one layout; a new bat is only a new texture.
  <blender>/5.3/python/bin/python.exe gear_textures.py <ambientCG folder> <sticker folder> <output folder>
Bat atlas 2048 x 2048, y down: face 0-540, back 546-1086, edges 1092-1292 and 1298-1498, grip 1504-2028.
Blade: 5 px/mm across, 3.5 px/mm along, shoulder at the top. Ball: longitude/latitude map, seam on the equator.
"""
import os, sys, glob
import numpy as np
import OpenImageIO as oiio
SRC, ST, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(5); F = np.float32


def read(p, w=None, h=None):
    b = oiio.ImageBuf(p); n = b.spec().nchannels
    if w: s = oiio.ImageBuf(oiio.ImageSpec(w, h, n, "float")); oiio.ImageBufAlgo.resize(s, b); b = s
    return b.get_pixels(oiio.FLOAT).astype(F)


def save(name, a, half=False):
    a = np.clip(a, 0, 1).astype("f"); a = a[:, :, None] if a.ndim == 2 else a
    b = oiio.ImageBuf(oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], "uint8")); b.set_pixels(b.roi, a); b.write(os.path.join(OUT, name))


def srgb(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], F) / 255


def noise(h, w, cy, cx, wrap=True):
    """Smooth noise, -1..1, cell size in pixels per axis; repeats along x."""
    gh, gw = max(2, int(h / cy) + 2), max(2, int(round(w / cx))); g = (rng.random((gh, gw)) * 2 - 1).astype(F)
    y, x = np.arange(h) / h * (gh - 1.001), np.arange(w) / w * gw; y0, x0 = y.astype(int), x.astype(int)
    fy, fx = (y - y0)[:, None].astype(F), (x - x0)[None].astype(F); fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b, c, d = g[y0][:, x0 % gw], g[y0][:, (x0 + 1) % gw], g[y0 + 1][:, x0 % gw], g[y0 + 1][:, (x0 + 1) % gw]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def normal(h, px, py):
    """h in mm, px/py = pixels per mm; y of the normal points up (OpenGL)."""
    gx, gy = np.gradient(h, axis=1) * px, -np.gradient(h, axis=0) * py
    n = np.stack([-gx, -gy, np.ones_like(h)], 2); return n / np.linalg.norm(n, axis=2, keepdims=True) * .5 + .5


def mix(a, b, m): m = m[:, :, None]; return a * (1 - m) + b * m


# ------------------------------------------------------------------------------------------------ bats
micro = read(glob.glob(SRC + "/Wood095/*Color.jpg")[0], 1024, 2048)[:, :, :3].mean(2); micro = (micro - micro.mean()) / micro.std()
L = 1960


def willow(w_mm, seed, lines):
    """Pale willow: straight, slightly drifting year lines along the blade, fine pores, faint warm side."""
    global rng; rng = np.random.default_rng(seed); w = int(w_mm * 5)
    x = np.arange(w)[None] / 5; y = np.arange(L)[:, None] / 3.5
    drift = noise(L, w, 700, 4000) * 2.4 + noise(L, w, 260, 900) * .5
    pos = np.cumsum(rng.uniform(.75, 1.3, lines + 6)); pos = (pos - pos[0]) / (pos[-4] - pos[0]) * (w_mm + 14) - 7; t = x + drift
    d = np.full((L, w), 99, F)
    for p in pos: q = t - p; d = np.where((q <= 0) & (-q < d), -q, d)
    late = np.exp(-d / .55) * .85 + np.exp(-d / 3.0) * .35                                 # dark late wood, soft on one side only
    late *= .8 + .35 * noise(L, w, 500, 60)
    c = np.ones((L, w, 1), F) * srgb("#E3C592"); c = mix(c, srgb("#A9783F"), np.clip(late * .62, 0, 1))
    c *= (1 + .035 * noise(L, w, 90, 3) + .03 * noise(L, w, 40, 1.6) + .05 * noise(L, w, 600, 160))[:, :, None]
    m = micro[:L, 100:100 + w]; c *= (1 + .018 * m)[:, :, None]
    side = ss(.55, 1.1, (x / w_mm) + .06 * noise(L, w, 300, 400)) * .22; c = mix(c, srgb("#C48B55"), np.broadcast_to(side, (L, w)))
    pores = (noise(L, w, 22, 1.5) > .80) & (noise(L, w, 60, 9) > .1); c = mix(c, srgb("#8E6233"), pores * .28)
    for _ in range(5):                                                                        # small birdseye flecks
        cx, cy = rng.uniform(8, w_mm - 8), rng.uniform(270, 540); c = mix(c, srgb("#8A5A2C"), .35 * np.exp(-((x - cx) / .9) ** 2 - ((y - cy) / 2.6) ** 2))
    return c, -late * .035 + m * .006


def splice(c, h, w_mm):
    x = np.abs(np.arange(c.shape[1])[None] / 5 - w_mm / 2); y = np.arange(L)[:, None] / 3.5; hw = 17.5 * (1 - y / 128)
    m = ss(-.15, .15, hw - x); cane = srgb("#C99A58") * (1 + .10 * np.sin(x * 5.2)[:, :, None] + .05 * noise(L, c.shape[1], 60, 2)[:, :, None])
    c = mix(c, cane, m); g = np.exp(-((hw - x) / .28) ** 2); return mix(c, srgb("#6B4420"), g * .75), h - g * .05


def sticker(c, h, r, path):
    s = read(path); a = s[:, :, 3]; col = s[:, :, :3]; a = a * (1 - .0 * a); w = a.shape[1]
    worn = ss(.72, .95, noise(L, w, 26, 34) * .5 + noise(L, w, 7, 9) * .35 + noise(L, w, 2.2, 3) * .3 + .08) * .4                        # rubbed spots
    k = a * (1 - worn); c = mix(c, col * (1 + .03 * noise(L, w, 14, 14))[:, :, None], k); return c, h * (1 - .6 * a) + a * .09, r * (1 - k) + .40 * k


GRIP = dict(club=("#14284B", "#C8102E"), ember=("#1B1B1D", "#F0560F"), frostline=("#EDF4F8", "#2AA5E0"), stormbird=("#FFD400", "#17181C"),
            serpent=("#0C1F14", "#8CC92B"), shadow=("#6C2BD9", "#15101F"), crown=("#141416", "#CFA648"), nova=("#FF2E93", "#22C9C2"))


def grip(c1, c2):
    w, H = 524, 2048; x = np.arange(w)[None] / w; y = np.arange(H)[:, None] / H * 295; tri = np.abs((x * 4) % 1 - .5) * 2
    ph = (y + tri * 6) / 3.6; rib = np.clip(1.4 * np.cos(ph * 2 * np.pi) + .35, 0, 1); h = rib * .55 + noise(H, w, 3, 3) * .015
    c = np.ones((H, w, 1), F) * srgb(c1); k = np.floor(ph) % 9; c = mix(c, srgb(c2), ((k == 0) | (k == 2)).astype(F) * np.ones((H, w), F))
    c *= (.66 + .34 * rib)[:, :, None]; c = mix(c, srgb("#8C8378"), np.clip(.10 + .14 * noise(H, w, 90, 90), 0, 1) * rib)
    band = ss(286, 287, y) * np.ones((H, w), F); c = mix(c, srgb("#101010"), band); return c, h * (1 - band), .72 + .1 * (1 - rib)


def bat(name):
    seed = 20 + sorted(GRIP).index(name); C = np.ones((2048, 2048, 3), F) * srgb("#D9B884"); Hh = np.zeros((2048, 2048), F); R = np.full((2048, 2048), .5, F)
    for x0, wm, k, n in ((0, 108, "face", 9), (546, 108, "back", 9), (1092, 40, "edge", 8), (1298, 40, "edge", 8)):
        c, h = willow(wm, seed * 7 + x0, n); w = c.shape[1]; r = .46 + .07 * noise(L, w, 60, 60); xx, yy = np.arange(w)[None] / 5, np.arange(L)[:, None] / 3.5
        if wm == 108: c, h = splice(c, h, wm)
        if k == "face":                                                                       # played-in: cherry marks, small dents, dirty toe
            for _ in range(9):
                cx, cy, s = rng.normal(54, 17), rng.normal(395, 45), rng.uniform(5, 10); d = np.hypot(xx - cx, (yy - cy) * .9); n2 = .5 * noise(L, w, 19, 27) + .35 * noise(L, w, 6, 9) + .35 * noise(L, w, 2.2, 3)
                c = mix(c, srgb("#A8483C"), np.exp(-(d / s) ** 4) * np.clip(.16 + .30 * n2, 0, 1)); h = h - .05 * np.exp(-(d / s) ** 2)
        dirt = ss(500, 560, yy + 22 * noise(L, w, 40, 40)) * .28; c = mix(c, srgb("#7C5E3C"), dirt * np.ones((L, w), F))
        c, h, r = sticker(c, h, r, f"{ST}/{name}_{k}.png")
        C[:L, x0:x0 + w], Hh[:L, x0:x0 + w], R[:L, x0:x0 + w] = c, h, r
    c, h = willow(108, seed, 9); C[1960:, :540] = c[900:988] * np.array((.80, .76, .70), F)                    # toe end
    c, h, r = grip(*GRIP[name]); C[:, 1504:2028], Hh[:, 1504:2028], R[:, 1504:2028] = c, h, r
    save(f"bat_{name}_color.png", C); save(f"bat_{name}_normal.png", normal(Hh, 5, 3.5)); save(f"bat_{name}_rough.png", R)


# ------------------------------------------------------------------------------------------------ balls
def ball_maps(variants, W=4096):
    global rng; H = W // 2; Rm = 36.0; lon = (np.arange(W, dtype=F) + .5) / W * 2 * np.pi; lat = np.pi / 2 - (np.arange(H, dtype=F) + .5) / H * np.pi
    s = (Rm * lat)[:, None]; cl = np.cos(lat)[:, None]; around = 2 * np.pi * Rm; n_st = 78; pitch = around / n_st; u = (lon / (2 * np.pi) * around)[None]
    a = np.abs(s); h = np.zeros((H, W), F) + .85 * (1 - ss(1.8, 4.2, a)) + .28 * (1 - ss(8.2, 10.6, a)) - .55 * np.exp(-(s / .22) ** 2)
    thread = np.zeros((H, W), F); hole = np.zeros((H, W), F); tw = np.zeros((H, W), F)
    for k, (row, slant, ln) in enumerate(((1.35, .30, 1.0), (4.4, .10, .92), (7.6, .10, .92))):
        for sg in (-1, 1):
            q = ((u + (.5 * k + .25 * (sg > 0)) * pitch) % pitch) - pitch / 2; b = s - sg * row; ang = slant * sg
            p, o = q * np.cos(ang) + b * np.sin(ang), -q * np.sin(ang) + b * np.cos(ang); e = np.maximum(np.abs(p) - ln * .72, 0); d = np.hypot(e, o); wd = .47 if k == 0 else .40
            dome = np.sqrt(np.clip(1 - (d / wd) ** 2, 0, 1)); thread = np.maximum(thread, dome); tw = np.where(dome > 0, np.sin((p * 1.0 + o * .9) * 9), tw)
            hole = np.maximum(hole, np.exp(-(np.hypot(np.abs(p) - ln * .72 - wd, o) / .34) ** 2)); h = h - .10 * np.exp(-(o / .7) ** 2)
    h = h + thread * (.40 + .05 * tw) - hole * .22 * (thread < .05)
    q = np.minimum(np.abs(np.sin(lon - 0.0))[None] * cl, 9) * Rm; q2 = np.abs(np.sin(lon - np.pi / 2))[None] * cl * Rm; quarter = np.where(s > 0, q, q2)
    qs = np.exp(-(quarter / .20) ** 2) * ss(9.8, 10.8, a); qb = np.exp(-(quarter / 1.3) ** 2) * ss(9.8, 10.8, a); h = h - .10 * qs + .05 * qb * ss(.0, .5, cl)
    lea = noise(H, W, 9, 9) * .6 + noise(H, W, 17, 17) * .5 + noise(H, W, 4, 4) * .5; pole = ss(.02, .30, cl); lea = lea * pole                                  # fine pores of polished leather
    ink = np.zeros((H, W), F)                                                                 # gold print, one per half
    for f, sg, l0 in (("a", 1, np.pi / 2), ("b", -1, 0.0)):
        t = read(f"{ST}/ball_{f}.png")[:, :, 0]; la = sg * np.radians(50); cz = np.array((np.cos(la) * np.cos(l0), np.cos(la) * np.sin(l0), np.sin(la)), F); e = np.array((-np.sin(l0), np.cos(l0), 0), F); no = np.cross(cz, e)
        dx, dy, dz = cl * np.cos(lon)[None], cl * np.sin(lon)[None], np.sin(lat)[:, None] * np.ones((1, W), F); z = dx * cz[0] + dy * cz[1] + dz * cz[2]
        px = (dx * e[0] + dy * e[1]) * Rm / 34 * 1024 + 512; py = 230 - (dx * no[0] + dy * no[1] + dz * no[2]) * Rm / 34 * 1024; ok = (z > .3) & (px >= 0) & (px < 1023) & (py >= 0) & (py < 511)
        ink = np.maximum(ink, np.where(ok, t[np.clip(py, 0, 511).astype(int), np.clip(px, 0, 1023).astype(int)], 0))
    ppm = W / around; rng = np.random.default_rng(3); big, mid, fine = noise(H, W, 300, 300) * pole, noise(H, W, 60, 60) * pole, noise(H, W, 5, 5) * pole
    for name, base, deep, ink_c, wear in variants:
        c = np.ones((H, W, 1), F) * srgb(base); c = mix(c, srgb(deep), np.clip(.30 + .28 * big + .16 * mid, 0, 1)); c *= (1 + .025 * lea + .02 * fine)[:, :, None]; hh = h + lea * (.012 + .022 * wear); r = .30 + .04 * mid + .02 * lea
        if wear:
            north = ss(-6, 6, s) * .75 + .25; sc = np.clip(ss(-.25, 1.0, noise(H, W, 60, 90) * .5 + noise(H, W, 17, 23) * .35 + noise(H, W, 5, 7) * .3 + .1) * pole * north * wear, 0, 1); c = mix(c, srgb("#A9705A"), sc * .5); r = r + .34 * sc + .12 * wear; hh = hh - sc * .05
            for _ in range(70):
                x0, y0, an, ln = rng.uniform(0, W), rng.uniform(H * .08, H * .92), rng.uniform(0, 3.14), rng.uniform(20, 110); X0, X1, Y0, Y1 = int(max(0, x0 - 130)), int(min(W, x0 + 130)), int(max(0, y0 - 130)), int(min(H, y0 + 130)); Y, X = np.mgrid[Y0:Y1, X0:X1].astype(F)
                p, o = (X - x0) * np.cos(an) + (Y - y0) * np.sin(an), -(X - x0) * np.sin(an) + (Y - y0) * np.cos(an); m = np.exp(-(o / 2.4) ** 2) * np.exp(-(p / ln) ** 4) * .7; hh[Y0:Y1, X0:X1] -= m * .09; c[Y0:Y1, X0:X1] = mix(c[Y0:Y1, X0:X1], srgb("#C29478"), m * .6)
        k = ink * np.clip(.93 - .8 * wear + .35 * mid * wear, 0, 1); c = mix(c, srgb(ink_c), k); r = r * (1 - k) + .34 * k; hh = hh - .02 * ink
        ao = 1 - .55 * np.exp(-(s / .5) ** 2) - .45 * hole * (thread < .1) - .25 * qs - .18 * np.exp(-((a - 3.6) / .8) ** 2); c *= np.clip(ao, .15, 1)[:, :, None]
        tc = srgb("#EFE8D6") if name != "white" else srgb("#F4F1E8"); tc = tc * (1 - .22 * wear); shade = .60 + .40 * thread + .05 * tw; tcol = np.clip(tc * shade[:, :, None], 0, 1); tcol = mix(tcol, srgb(base), np.clip(.08 + .14 * mid + .15 * wear, 0, 1)); tm = ss(.05, .35, thread)
        c = mix(c, tcol, tm); r = r * (1 - tm) + .75 * tm
        gx = np.gradient(hh, axis=1) * ppm / np.maximum(cl, .03); gy = -np.gradient(hh, axis=0) * ppm; n = np.stack([-gx, -gy, np.ones_like(hh)], 2); n /= np.linalg.norm(n, axis=2, keepdims=True)
        save(f"ball_{name}_color.png", c); save(f"ball_{name}_normal.png", n * .5 + .5); save(f"ball_{name}_rough.png", r); print(name, flush=True)


what = sys.argv[4] if len(sys.argv) > 4 else "all"
if what in ("all", "ball"):
    ball_maps((("red", "#A3141F", "#6E0A13", "#D9B25A", 0.0), ("white", "#EFECE4", "#DDD8CC", "#3B3F4A", 0.0), ("pink", "#F0457F", "#CC2561", "#2A2A30", 0.0), ("worn", "#94202A", "#5E1018", "#C9A25A", 0.85)))
if what in ("all", "bat"):
    for n in GRIP: bat(n); print(n, flush=True)
print("TEXTURES OK")
