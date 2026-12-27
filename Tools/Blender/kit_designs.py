"""27 shirt designs, one for each player except Faris (his approved shirt stays in kit_cloth.py). Used by kit_cloth.py, kit_gear.py and helmet_kit.py.
OWN[id]: colours as web hex (m main, l second, d dark, t trim, x letters), sleeve style, number, club, word on the chest, trouser colour, body to cut on."""
import numpy as np, math
pi = math.pi
def lin(h): c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]); return np.where(c < .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def _o(m, l, d, t, x, sleeve, num, city, word, legs="m", body=None, name=None): return dict(m=m, l=l, d=d, t=t, x=x, sleeve=sleeve, number=num, city=city, word=word, legs=legs, body=body, name=name)
OWN = {
 "rayan":   _o("0f9c98", "7fe0d8", "064b50", "f2f6f4", "f7f9f8", "hoops", 10, "KARACHI", "TIDES"),
 "omar":    _o("1f4fd0", "ff8a1c", "0c1f63", "ff9a2e", "ffffff", "light", 9, "DHAKA", "TIGERS"),
 "zeeshan": _o("9fd21e", "c9ee55", "12204f", "12204f", "12204f", "dark", 21, "LAHORE", "LANCERS", "d"),
 "kamran":  _o("f4701a", "ff9b3d", "151416", "ffd9a0", "ffffff", "claw", 17, "SYDNEY", "SURGE", "d"),
 "marcus":  _o("ffcf1a", "ffe36b", "0b4a2c", "0b4a2c", "0b4a2c", "dark", 55, "SYDNEY", "SURGE", "d"),
 "haris":   _o("58b7ee", "bfe6fb", "14285c", "ffffff", "ffffff", "diag", 45, "DELHI", "COMETS", "d"),
 "elias":   _o("4a4f58", "8d95a1", "1b1d22", "d5dae1", "f2f4f7", "hoops", 4, "LONDON", "FOXES"),
 "danish":  _o("d61f86", "ff6cb8", "1a1748", "ffd23c", "ffffff", "dark", 5, "DELHI", "COMETS", "d"),
 "titan":   _o("8a1429", "b3273f", "3d0712", "e8b444", "f5cf74", "light", 88, "DHAKA", "TIGERS"),
 "ayla":    _o("ff7a66", "ffb3a1", "4c1a48", "fff0e6", "ffffff", "dark", 11, "LAHORE", "LANCERS", "d", None, "Mandhana"),
 "tessa":   _o("8fe6c4", "d6fbec", "4b2a86", "4b2a86", "3b2070", "hoops", 13, "SYDNEY", "SURGE", "d", None, "Mooney"),
 "rohail":  _o("b8481f", "f3e3c3", "5a1f0e", "f3e3c3", "fbf1dc", "light", 8, "CAPE TOWN", "KITES", "m", None, "Jayawardene"),
 "dev":     _o("f6ec4a", "fffbb0", "1b3fb8", "1b3fb8", "1b3fb8", "diag", 33, "MUMBAI", "MONSOON", "d", None, "Dhoni"),
 "idris":   _o("0a5a3c", "eef6f0", "043022", "ffffff", "ffffff", "light", 65, "LAHORE", "LANCERS"),
 "zayn":    _o("1746c8", "e8202e", "0a1f66", "ffffff", "ffffff", "light", 90, "CAPE TOWN", "KITES"),
 "callum":  _o("d9a11e", "f4cf62", "6b3f14", "fff1c2", "ffffff", "dark", 12, "LONDON", "FOXES", "d"),
 "storm":   _o("17191b", "35f05a", "08090a", "35f05a", "ffffff", "claw", 99, "KARACHI", "TIDES"),
 "kwame":   _o("16c2c0", "8af0e6", "0e1214", "0e1214", "ffffff", "claw", 6, "CAPE TOWN", "KITES", "d"),
 "tobias":  _o("e6eef3", "a9bccb", "14171b", "14171b", "14171b", "dark", 31, "SYDNEY", "SURGE"),
 "grace":   _o("ee6f92", "ffc2d0", "5c1030", "ffe9ee", "ffffff", "dark", 24, "LONDON", "FOXES", "d"),
 "owen":    _o("16265c", "e02a2f", "0a1230", "e02a2f", "ffffff", "hoops", 23, "LONDON", "FOXES"),
 "bilal":   _o("6d7630", "d9c58c", "333a16", "e6d6a4", "f6eed2", "light", 14, "KARACHI", "TIDES"),
 "nuwan":   _o("7a34d6", "a56bf2", "2f1068", "ffd62e", "ffffff", "diag", 32, "DHAKA", "TIGERS"),
 "sameer":  _o("e0261c", "ff5a44", "141011", "ffffff", "ffffff", "dark", 27, "MUMBAI", "MONSOON", "d"),
 "mira":    _o("b79be8", "e4d8fb", "33257a", "ffffff", "2b1f69", "dark", 19, "MUMBAI", "MONSOON", "d"),
 "kiran":   _o("6d1230", "7cc4ef", "38081a", "7cc4ef", "ffffff", "hoops", 18, "MUMBAI", "MONSOON"),
 "mystic":  _o("3a1470", "22d8ee", "170633", "22d8ee", "ffffff", "claw", 77, "DELHI", "COMETS"),
}
def kit_of(team, who):
    """The team file's kit, with the player's own colours and words over it."""
    s = dict(team["shirts"].get(who, {})); k = dict(team["teams"][s.get("team", "lahore")])
    if who in OWN:
        o = OWN[who]; k.update(main=lin(o["m"]), light=lin(o["l"]), dark=lin(o["d"]), trim=lin(o["t"]), letters=lin(o["x"]), name=o["city"] + " " + o["word"]); s.update(number=o["number"], front=o["word"], city=o["city"], own=o); s["name"] = o["name"] or s["name"]
    return k, s
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
fr = lambda v: v - np.floor(v)
def bar(v, duty, soft=.03): f = np.abs(fr(v) - .5) * 2; return ss(duty + soft, duty - soft, f)           # repeating bars, 1 inside
def ln(d, w, s=.0006): return ss(w + s, w - s, np.abs(d))
def over(c, col, w): return c * (1 - w[..., None]) + np.asarray(col) * w[..., None]
def noise(u, v, seed, n=7):
    r = np.random.default_rng(seed); o = np.zeros_like(u)
    for _ in range(n): a = r.uniform(0, 2 * pi); f = r.uniform(.6, 1.7); o += np.sin((u * math.cos(a) + v * math.sin(a)) * f * 2 * pi + r.uniform(0, 6.28))
    return o / math.sqrt(n / 2)
def cells(u, v, seed, jit=.9):                                                 # nearest and second nearest scattered point: (d1, d2, id)
    i, j = np.floor(u).astype(int), np.floor(v).astype(int); b1 = np.full(u.shape, 9.); b2 = b1.copy(); bi = b1 * 0; h = lambda a, b, k: fr(np.sin(a * 127.1 + b * 311.7 + k * 74.7 + seed) * 43758.5453)
    for p in (-1, 0, 1):
        for q in (-1, 0, 1):
            a, b = i + p, j + q; d = np.hypot(a + .5 + (h(a, b, 1) - .5) * jit - u, b + .5 + (h(a, b, 2) - .5) * jit - v); n = d < b1; b2 = np.where(n, b1, np.minimum(b2, d)); bi = np.where(n, h(a, b, 3), bi); b1 = np.where(n, d, b1)
    return b1, b2, bi
def hexes(u, v):                                                                # distance to the edge of a honeycomb cell (0 at the edge .. .5) and its number
    s = np.array((1., math.sqrt(3))); a = np.stack((fr(u / s[0]) * s[0] - .5 * s[0], fr(v / s[1]) * s[1] - .5 * s[1]), -1); b = np.stack((fr(u / s[0] - .5) * s[0] - .5 * s[0], fr(v / s[1] - .5) * s[1] - .5 * s[1]), -1); g = np.where(((a ** 2).sum(-1) < (b ** 2).sum(-1))[..., None], a, b); e = np.maximum(np.abs(g[..., 0]), np.abs(g[..., 0]) * .5 + np.abs(g[..., 1]) * s[1] / 2); cx, cy = u - g[..., 0], v - g[..., 1]; return .5 - e, fr(np.sin(np.round(cx * 2) * 12.99 + np.round(cy * 2) * 78.2) * 43758.5)
def body(who, t, z, M, L, D, T):
    """Colour of the shirt body. t metres sideways from the middle (front or back), z height: hem .95, waist 1.10, chest 1.40, shoulder 1.55."""
    a = np.abs(t); c = np.broadcast_to(M, t.shape + (3,)).copy(); up = ss(1.02, 1.40, z); dn = 1 - up
    if who == "rayan":                                                          # tides: waves rising from the hem
        c = over(c, M * .82, bar(z / .024 + .25 * np.sin(t * 40), .5) * .5)
        for k in range(6): lv = 1.245 - k * .052; w = .013 * np.sin(t * 26 + k * 1.7) + .006 * np.sin(t * 61 + k); q = z - lv - w; c = over(c, D * (.7 + .1 * k) + M * .10 * k + L * .16 * (k % 2), ss(.001, -.001, q)); c = over(c, T if k in (0, 3) else L, ln(q, .0016 if k in (0, 3) else .0009))
    elif who == "omar":                                                         # sunrise: rays from the left hip, orange slash
        an = np.arctan2(z - .93, t + .20); c = over(c, D * 1.2, bar(an / .20, .5, .04) * .62); q = (t + .02) - (z - 1.17) * .55; c = over(c, L, ss(.030, .029, np.abs(q + .115)) * (z < 1.6)); c = over(c, L * np.array((1, 1.25, 1.6)), ln(q + .075, .0035)); c = over(c, D, ss(1.12, .96, z) * .55)
    elif who == "zeeshan":                                                      # shards: broken glass falling from the shoulders
        d1, d2, i = cells(t / .062, z / .085, 3); c = c * (.86 + .28 * i)[..., None]; g = ss(1.30, 1.52, z + .10 * (i - .5)); c = over(c, D * (1 + .9 * i[..., None]), (g > .5) * 1.); c = over(c, L, ln(d2 - d1, .018, .01) * .55); lo = ss(1.09, .98, z + .09 * (i - .5)); c = over(c, D * 1.2, (lo > .5) * .92)
    elif who == "kamran":                                                       # tiger stripes torn in from the sides
        f = z / .058; k = np.floor(f); r = fr(np.sin(k * 91.7 + (t > 0) * 13.1) * 4375.8); reach = .120 + .085 * r; e = np.clip((.27 - a) / reach, 0, 1); wv = np.abs(fr(f + .30 * np.sin(a * 24 + r * 6) * 1.) - .5); c = over(c, L, ss(1.05, 1.5, z) * .5); c = over(c, D, ss(.03, -.02, wv - .34 * (1 - e) ** .7) * (e < 1))
    elif who == "marcus":                                                       # pinstripes under a green yoke with a V edge
        c = over(c, L, bar(t / .036, .16, .06) * .9); c = over(c, D, ln(fr(t / .036 + .5) * .036 - .018, .0009) * .7); y = z - (1.468 + a * .16); c = over(c, D, ss(-.0008, .0008, y)); c = over(c, D, ln(y + .013, .0030)); lo = z - .985; c = over(c, D, ss(.0008, -.0008, lo)); c = over(c, D, ln(lo - .010, .0025))
    elif who == "haris":                                                        # slanting rain
        s = t + z * .42; col = np.floor(s / .0125); r = fr(np.sin(col * 57.3) * 9341.7); q = fr(z / .16 + r * 7); dash = (q < .30 + .35 * r) * ss(.45, .25, np.abs(fr(s / .0125) - .5)); c = over(c, L, dash * .75 * ss(1.55, 1.2, z)); c = over(c, D, dash * ss(1.30, 1.0, z) * (r > .45)); c = over(c, D, ss(1.10, .94, z) * .85); c = over(c, L, ss(1.44, 1.56, z) * .6)
    elif who == "elias":                                                        # height lines of a mountain map
        n = noise(t / .34, z / .30, 11) + z * 3; f = fr(n * 3.2); w = np.minimum(f, 1 - f); c = c * (.72 + .30 * fr(np.floor(n * 3.2) * .37))[..., None]; c = over(c, L, ss(.10, .05, w) * .85); big = np.abs(fr(n * .8) - .5); c = over(c, T, ss(.020, .010, big))
    elif who == "danish":                                                       # half tone: magenta dots dissolving into navy
        p = .0165; i = np.floor(z / p); u = fr(t / p + .5 * (i % 2)) - .5; v = fr(z / p) - .5; r = .74 * ss(.99, 1.36, z + .03 * np.sin(t * 22)); c = over(np.broadcast_to(D, c.shape).copy(), M, ss(.05, -.05, np.hypot(u, v) - r)); c = over(c, L, ss(.05, -.05, np.hypot(u, v) - (.30 * ss(1.40, 1.55, z))) * 1.)
    elif who == "titan":                                                        # argyle: big diamonds, gold thread
        u, v = t / .096, z / .150; d = np.abs(fr(u) - .5) + np.abs(fr(v) - .5); d2 = np.abs(fr(u + .5) - .5) + np.abs(fr(v + .5) - .5); c = over(c, D * 1.3, ss(.505, .495, d) * .85); e = np.minimum(np.abs(fr(u + v + .5) - .5), np.abs(fr(u - v + .5) - .5)); c = over(c, T, ss(.022, .010, e)); c = over(c, L, ss(.20, .18, d2) * .8)
    elif who == "ayla":                                                         # petals: rows of overlapping leaves, darker downwards
        p, h = .044, .036
        for k in range(17, -1, -1):
            zc = .93 + k * h * 1.0; u = (fr(t / p + .5 * (k % 2)) - .5) * p; q = np.hypot(u / (p * .53), (z - zc) / (h * 1.55)); m = ss(1.01, .98, q) * (z > zc - .001); f = ss(6, 15, np.array(float(k))); col = D * (1 - f) + M * f; col = col * (1 if k % 2 else .88); c = over(c, col, m * 1.) if k < 17 else c; c = over(c, L * .5 + col * .5, m * ss(.86, .97, q) * .75); c = over(c, L * .4 + col * .6, m * ln(u, .0006) * (q < .8))
        c = over(c, M, ss(1.46, 1.50, z))
    elif who == "tessa":                                                        # wide purple hoop with thin friends
        c = over(c, L, bar(z / .020, .5, .08) * .45)
        for zc, w in ((1.235, .034), (1.180, .0060), (1.160, .0030), (1.290, .0060), (1.310, .0030), (1.02, .016), (.992, .004)): c = over(c, D, ln(z - zc - .010 * np.cos(t * 9), w))
    elif who == "rohail":                                                       # truck art: cream band with diamonds and flowers
        c = over(c, D, bar(t / .030 + .0, .06, .03) * .5); b = z - 1.185; c = over(c, L, ln(b, .036)); c = over(c, D, ln(np.abs(b) - .042, .0022)); c = over(c, L, ln(np.abs(b) - .049, .0014)); u = (fr(t / .046) - .5) * .046; q = np.abs(u) / .019 + np.abs(b) / .030; c = over(c, M, ss(1.02, .98, q)); c = over(c, L, ss(.66, .62, q)); c = over(c, D, ss(.40, .36, q)); u2 = (fr(t / .046 + .5) - .5) * .046; r = np.hypot(u2, np.abs(b) - .022); an = np.arctan2(np.abs(b) - .022, u2); c = over(c, M, ss(.0005, -.0005, r - .0058 * (.72 + .28 * np.cos(an * 5)))); c = over(c, L, ss(.0016, .0011, r)); lo = z - 1.0; zg = np.abs(fr(t / .022) - .5) * .022; c = over(c, L, ln(lo - zg, .0022))
    elif who == "dev":                                                          # helicopter: turning arcs round the right hip
        r = np.hypot(t - .13, z - 1.02); an = np.arctan2(z - 1.02, t - .13); w = fr(r / .055 + an / (2 * pi)); k = np.floor(r / .055 + an / (2 * pi)); m = ss(0, .03, w) * ss(.46, .40, w); c = over(c, L, m * .8); c = over(c, D, ss(0, .02, w - .52) * ss(.68, .64, w) * ss(-.2, .9, np.sin(an * 2 + k * 1.3)) * ss(.50, .30, r)); c = over(c, D, ss(1.03, .955, z) * .9)
    elif who == "idris":                                                        # eagle: two wings of long feathers sweeping up to the shoulders
        c = over(c, D * 1.1, bar(z / .018, .5, .1) * ss(1.14, 1.0, z) * .8)
        for k in range(8): x0, x1 = .012 + .006 * k, .118 + .012 * min(k, 5); q = np.clip((a - x0) / (x1 - x0), 0, 1); zc = 1.085 + .024 * k + .10 * q ** 1.6 * (1 + .16 * k); w = .0098 * np.sqrt(np.clip(np.sin(pi * q ** .75), 0, 1)); m = ss(.0008, -.0008, np.abs(z - zc) - w) * (q > 0) * (q < 1); c = over(c, D, ss(.004, .001, np.abs(z - zc + .003) - w) * (q > 0) * (q < 1) * .7); c = over(c, L * (.55 + .45 * ss(0, .5, q))[..., None], m)

    elif who == "zayn":                                                         # one great lightning bolt
        c = c * (.90 + .16 * bar((t * .5 + z) / .016, .5, .15))[..., None]; pz = np.array((.94, 1.13, 1.15, 1.30, 1.32, 1.60)); px = np.array((-.20, -.055, -.115, .035, -.03, .19)); cx = np.interp(z, pz, px); w = np.interp(z, (.94, 1.2, 1.6), (.012, .032, .052)); c = over(c, D, ss(.001, -.001, np.abs(t - cx + .012) - w - .012)); c = over(c, L, ss(.0008, -.0008, np.abs(t - cx) - w)); c = over(c, T, ln(np.abs(t - cx) - w, .0014))
    elif who == "callum":                                                       # nested V's getting heavier
        v = (z - 1.02 - a * .95); k = np.floor(v / .048); f = fr(v / .048); w = np.clip(.75 - .10 * k, .12, .80); m = ss(0, .03, f) * ss(w + .02, w - .02, f) * (v > -.10) * (k < 7); c = over(c, D, m * (v < .30)); c = over(c, L, ln(f - w - .08, .03, .02) * (v > -.10) * (v < .30)); c = over(c, D, (v < -.10) * 1.)
    elif who == "storm":                                                        # cracks of green light on black
        d1, d2, i = cells(t / .105 + .25 * noise(t / .05, z / .05, 2, 4) * .35, z / .125 + .10 * noise(t / .04, z / .04, 5, 4), 8.0, 1.); e = d2 - d1; on = (.25 + .75 * ss(1.42, 1.02, z)) * (a > -1); on = on * np.clip(.35 + .65 * noise(t / .22, z / .22, 6), 0, 1.0); c = c * (.75 + .7 * i)[..., None]; c = over(c, L * .30, ss(.20, .0, e) * on * .75); c = over(c, L, ss(.030, .014, e) * on)
    elif who == "kwame":                                                        # rows of triangles, growing towards the hem
        h = .040; k = np.floor((z - .93) / h); f = fr((z - .93) / h); s = np.clip(1.0 - .115 * k, 0, 1); u = np.abs(fr(t / .046 + .5 * (k % 2)) - .5) * 2; m = ss(.03, -.03, u - (1 - f) * s) * (f < s + .02) * (s > 0); c = over(c, D, m); m2 = ss(.03, -.03, u - (1 - f * 1.0) * s * .45 + .02) * (f < s * .5) * (s > 0); c = over(c, L, m2); top = ss(1.462, 1.464, z - a * .10); c = over(c, D, top)
    elif who == "tobias":                                                       # black brush stroke across an ice shirt
        s = (t * .80 + (z - 1.085) * .60); v = (-t * .60 + (z - 1.085) * .80); br = noise(s / .55, v / .012, 4, 9); ed = .048 + .010 * noise(s / .06, v * 0, 9, 5) + .004 * br; m = ss(.003, -.003, np.abs(v) - ed); c = over(c, D, m * ss(-.9 + 0, -.5, br + 1.2 * ss(.30, .10, np.abs(s)))); c = over(c, L, ln(np.abs(v + .010) - .078 - .003 * br, .004, .002) * .9); c = over(c, L, ss(1.08, .95, z) * .6 * bar(z / .014, .5, .1))
    elif who == "grace":                                                        # ribbons flowing down
        for k, (x0, col, w) in enumerate(((-.16, L, .020), (-.10, D, .010), (-.055, L, .006), (.075, D, .020), (.125, L, .013), (.175, D, .007))): q = t - x0 - .030 * np.sin(z * 15 + k * .55) - .06 * (z - 1.2); wd = w * (.65 + .35 * np.sin(z * 11 + k)); c = over(c, col, ss(.0008, -.0008, np.abs(q) - wd) * (.92 if k % 2 else .75)); c = over(c, T, ln(q - wd, .0008) * .8)
    elif who == "owen":                                                         # sailor: thin scarlet hoops, plain chest plate
        k = np.floor(z / .030); m = ss(.0008, -.0008, np.abs(fr(z / .030) - .5) * .030 - .0036) * (z < 1.462); c = over(c, L, m); pl = (np.abs(z - 1.300 - .012) < .088); c = over(c, D, ss(1.462, 1.466, z)); c = over(c, M, ln(z - 1.312, .062)); c = over(c, T, ln(np.abs(z - 1.312) - .062, .0010))
    elif who == "bilal":                                                        # dunes: layers of sand
        n = noise(t / .30, z / .17, 21, 6) * .5 + noise(t / .11, z / .07, 22, 5) * .16; q = n + (z - 1.2) * 2.2
        for lv, col in ((-.55, D * 1.4), (-.10, M * .72), (.62, M * 1.35)): c = over(c, col, (ss(.02, -.02, q - lv) if lv < 0 else ss(-.02, .02, q - lv))) if lv != -.10 else over(c, col, ss(.02, -.02, np.abs(q + .10) - .16))
        c = over(c, L, ln(q + .55, .035, .02) * .9); c = over(c, L, ss(-.02, .02, q - 1.15) * .85); c = over(c, D * 1.4, ss(1.06, .97, z) * .8)
    elif who == "nuwan":                                                        # mandala: petals round the chest badge of the sun
        r = np.hypot(t, z - 1.115); an = np.arctan2(z - 1.115, t)
        for k, (r0, n_, col) in enumerate(((.235, 28, D), (.185, 22, L), (.135, 16, D), (.088, 12, T), (.050, 8, D), (.026, 8, T))): e = r0 * (.86 + .14 * np.abs(np.cos(an * n_ / 2))); c = over(c, col, ss(.0008, -.0008, r - e) * (.9 if k else .75)); c = over(c, T, ln(r - e, .0011) * (.95 if k < 3 else 0)); c = over(c, M, ln(r - r0 * .80, .0016) * .8)
    elif who == "sameer":                                                       # chess board breaking up
        p = .030; i, j = np.floor(t / p + .5), np.floor(z / p); r = fr(np.sin(i * 41.3 + j * 289.1) * 7413.7); m = ((i + j) % 2 == 0) * (r < ss(1.40, 1.02, z) * 1.25); u, v = np.abs(fr(t / p + .5) - .5), np.abs(fr(z / p) - .5); c = over(c, D, m * ss(.5, .47, np.maximum(u, v))); c = over(c, L, ((i + j) % 2 == 1) * (r > .80) * ss(.46, .43, np.maximum(u, v)) * .8)
    elif who == "mira":                                                         # stars at dusk
        g = ss(1.42, .95, z); c = over(c, D, g * .93); p = .034; i, j = np.floor(t / p), np.floor(z / p); h = lambda k: fr(np.sin(i * 127.1 + j * 311.7 + k * 53.3) * 43758.5); sz = np.where(h(3) > .45, .0035 + .0105 * h(4) ** 2, 0); u = (fr(t / p) - .5 - (h(1) - .5) * .35) * p; v = (fr(z / p) - .5 - (h(2) - .5) * .35) * p; q = np.sqrt(np.abs(u)) + np.sqrt(np.abs(v)); c = over(c, T, ss(1.04, .96, q / np.sqrt(np.maximum(sz, 1e-9))) * (sz > 0) * ss(1.46, 1.30, z)); c = over(c, L, ss(1.40, 1.56, z) * .7)
    elif who == "kiran":                                                        # leg spin: a turning spiral
        r = np.hypot(t, z - 1.10) + 1e-6; an = np.arctan2(z - 1.10, t); f = fr((an + 2.2 * np.log(r / .05)) / (2 * pi) * 7); m = ss(0, .05, f) * ss(.55, .50, f); c = over(c, D, m * .95); c = over(c, L, (ln(f - .02, .030, .02) + ln(f - .53, .030, .02)).clip(0, 1) * ss(.34, .10, r)); c = over(c, L, ss(.034, .033, r))
    elif who == "mystic":                                                       # honeycomb with cells lit from inside
        e, i = hexes(t / .044, z / .044); lit = ss(1.44, .98, z) * i; c = c * (.72 + .55 * i)[..., None]; c = over(c, D, ss(1.1, .95, z) * .6); c = over(c, L * .55, (lit > .52) * ss(.03, .07, e) * .85); c = over(c, L, (lit > .52) * ss(.10, .03, e) * ss(0, .03, e)); c = over(c, D * .8, ss(.045, .025, e))
    else: raise SystemExit("no design for " + who)
    return c
def sleeve(style, u, S, L_, M, L, D, T):
    """Colour of the sleeve. u metres round from the outside of the arm, S metres from the shoulder, L_ length."""
    e = L_ - S; c = np.broadcast_to(M, S.shape + (3,)).copy()
    if style == "dark": c[:] = D * 1.15; c = over(c, M, ln(np.abs(u) - .034, .0050)); c = over(c, T, ln(np.abs(u) - .046, .0010))
    elif style == "light": c[:] = L; c = over(c, D, ss(.0008, -.0008, np.abs(u) - .016 - .012 * S / L_)); c = over(c, T, ln(np.abs(u) - .016 - .012 * S / L_ - .005, .0010))
    elif style == "hoops": c[:] = D * 1.1; [c := over(c, col, ln(e - p, w)) for p, w, col in ((.052, .0075, L), (.072, .0045, M), (.087, .0025, L), (.100, .0015, M))]
    elif style == "diag": c = over(c, D, ss(.0, .002, S - .115 - u * .35)); c = over(c, T, ln(S - .108 - u * .35, .0022)); c = over(c, L, ln(S - .096 - u * .35, .0045))
    elif style == "claw":
        c[:] = D * 1.1
        for k in range(3): q = u - (k - 1) * .024 - (S - .09) * .35; w = .0085 * np.sqrt(np.clip(1 - ((S - .100 - .008 * k) / .068) ** 2, 0, 1)); c = over(c, M if k != 1 else L, ss(.0008, -.0008, np.abs(q) - w) * (w > 0))
    c = over(c, D * .9, ss(-.0008, .0008, (np.abs(u) / np.abs(u).max() - .56) * .24 - S))      # dark gusset under the arm, like the side panel it meets
    c = over(c, D * .8, ss(.0005, -.0005, e - .024)); c = over(c, T, ln(e - .0085, .0020)); return c
