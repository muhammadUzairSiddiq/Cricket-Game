"""Bowling actions for the shared bowler skeleton, solved in plain numpy and drawn by Blender.
  python  build_bowling.py idris|zayn                      solve and measure only
  blender --background --python build_bowling.py -- idris [--stills DIR] [--video FILE] [--save FILE]
Author space: s = towards the bowling-arm side, f = towards the batter, u = up; metres, seconds, 0 = ball release.
A left-armer is the same writing with s mirrored. Figures come from docs/design/BOWLING_ACTIONS.md. Movement only."""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
RIG = json.load(open(os.path.join(HERE, "bowler_rig.json")))["bones"]; H = {k: np.array(v["head"]) for k, v in RIG.items()}; TOPO = list(RIG); FPS = 120
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
dot = lambda a, b: (a * b).sum(-1); rad = np.radians
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def gauss(v, ms):
    s = ms / 1000 * FPS; n = int(3 * s) + 1; k = np.exp(-.5 * (np.arange(-n, n + 1) / s) ** 2); k /= k.sum(); v = np.asarray(v, float); p = np.concatenate((np.repeat(v[:1], n, 0), v, np.repeat(v[-1:], n, 0))); return np.apply_along_axis(lambda c: np.convolve(c, k, "valid"), 0, p)
def pchip(tk, vk, t):
    """Smooth curve through the keys without overshoot."""
    tk = np.asarray(tk, float); vk = np.asarray(vk, float); one = vk.ndim == 1; vk = vk[:, None] if one else vk; h = np.diff(tk)[:, None]; d = np.diff(vk, axis=0) / h; m = np.zeros_like(vk)
    w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]; ok = d[1:] * d[:-1] > 0
    with np.errstate(all="ignore"): m[1:-1] = np.where(ok, (w1 + w2) / (w1 / d[:-1] + w2 / d[1:]), 0)
    m[0], m[-1] = d[0], d[-1]; return hermite(tk, vk, m, t)[:, 0] if one else hermite(tk, vk, m, t)
def hermite(tk, vk, m, t):
    i = np.clip(np.searchsorted(tk, t, "right") - 1, 0, len(tk) - 2); h = (tk[i + 1] - tk[i])[:, None]; x = np.clip((t - tk[i])[:, None] / h, 0, 1)
    return vk[i] * (2 * x ** 3 - 3 * x ** 2 + 1) + m[i] * h * (x ** 3 - 2 * x ** 2 + x) + vk[i + 1] * (3 * x ** 2 - 2 * x ** 3) + m[i + 1] * h * (x ** 3 - x ** 2)
def smoothkeys(tk, vk, t, ms=8): return gauss(pchip(tk, vk, t), ms)
def dirs(tk, vk, t, ms=6):
    """Directions: great-circle arcs between keys, evenly eased, never a straight blend."""
    v = unit(np.asarray(vk, float)); T2 = np.arange(tk[0], tk[-1] + 1e-9, .001); out = np.zeros((len(T2), 3)); i = np.clip(np.searchsorted(tk, T2, "right") - 1, 0, len(tk) - 2); tk = np.asarray(tk)
    # quadrangle blending: arc a->b mixed with the arcs of the neighbours
    def sl(a, b, x): c = np.clip(dot(a, b), -1, 1); w = np.arccos(c)[:, None]; s = np.sin(w); return unit(np.where(s < 1e-4, a + (b - a) * x, (np.sin((1 - x) * w) * a + np.sin(x * w) * b) / np.maximum(s, 1e-6)))
    x = ((T2 - tk[i]) / (tk[i + 1] - tk[i]))[:, None]; a, b = v[i], v[i + 1]; i0 = np.maximum(i - 1, 0); i3 = np.minimum(i + 2, len(tk) - 1)
    def tang(j0, j, j1):                                             # tangent at key j on the sphere, per second
        lg = lambda p, q: (lambda c: np.arccos(np.clip(c, -1, 1))[:, None] * unit(q - c[:, None] * p))(dot(p, q)); h0 = np.maximum(tk[j] - tk[j0], 1e-6)[:, None]; h1 = np.maximum(tk[j1] - tk[j], 1e-6)[:, None]; d0, d1 = -lg(v[j], v[j0]) / h0, lg(v[j], v[j1]) / h1; e = (j0 == j)[:, None]; g = (j1 == j)[:, None]
        m = (d0 * h1 + d1 * h0) / (h0 + h1); lim = 2.2 * np.minimum(np.linalg.norm(d0, axis=1), np.linalg.norm(d1, axis=1))[:, None]; m = m * np.minimum(1, lim / np.maximum(np.linalg.norm(m, axis=1)[:, None], 1e-6)); return np.where(e, d1, np.where(g, d0, m))
    ex = lambda p, w: (lambda n: p * np.cos(n) + unit(w) * np.sin(n))(np.linalg.norm(w, axis=1)[:, None]); h = (tk[i + 1] - tk[i])[:, None]; c1 = ex(a, tang(i0, i, i + 1) * h / 3); c2 = ex(b, -tang(i, i + 1, i3) * h / 3)
    p, q, r = sl(a, c1, x), sl(c1, c2, x), sl(c2, b, x); out = sl(sl(p, q, x), sl(q, r, x), x); return unit(gauss(np.stack([np.interp(t, T2, out[:, k]) for k in range(3)], 1), ms))
def frame(d, h): d = unit(d); h = unit(h - d * dot(h, d)[..., None]); return np.stack((d, h, np.cross(d, h)), -1)
def turn(d0, h0, d, h): return frame(d, h) @ frame(np.asarray(d0, float), np.asarray(h0, float)).T
def rotv(w):
    a = np.linalg.norm(w, axis=-1); x = unit(w); K = np.zeros((*a.shape, 3, 3)); K[..., 0, 1], K[..., 0, 2], K[..., 1, 0], K[..., 1, 2], K[..., 2, 0], K[..., 2, 1] = -x[..., 2], x[..., 1], x[..., 2], -x[..., 0], -x[..., 1], x[..., 0]; return np.eye(3) + np.sin(a)[..., None, None] * K + (1 - np.cos(a))[..., None, None] * K @ K
def logm(R): c = np.clip((np.trace(R, axis1=-2, axis2=-1) - 1) / 2, -1, 1); a = np.arccos(c); w = np.stack((R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]), -1); return w * (a / np.maximum(2 * np.sin(a), 1e-6))[..., None]
def between(P, Q, k): return P @ rotv(logm(np.swapaxes(P, -1, -2) @ Q) * k)
mv = lambda M, v: np.einsum("...ij,...j->...i", M, v)

# ------------------------------------------------------------------ the two actions
RUNARM = dict(idris=dict(flex=95, swing=(-42, 34), med=.30, lat=.16), zayn=dict(flex=108, swing=(-20, 18), med=.52, lat=.24))
ACT = {}
ACT["idris"] = dict(name="Idris Khan", bowls="Left", height=1.96, end=1.75, run=dict(step=.26, stance=.135, n=9, last=-.690, off=-.545, v=6.0, lean=7, bounce=.030),
    v=[(-.70, 6.0), (-.545, 5.9), (-.345, 5.5), (-.09, 3.8), (0, 2.8), (.10, 2.3), (.25, 2.4), (.46, 2.5), (.9, 2.1), (1.4, 1.5), (1.75, 1.1)],
    side=[(-.6, 0), (0, 0), (.25, -.08), (.7, -.35), (1.75, -1.1)],
    dz=[(-.69, -.055), (-.61, -.075), (-.545, -.034), (-.45, .075), (-.345, .000), (-.27, -.070), (-.215, -.085), (-.16, -.075), (-.09, -.050), (-.03, .000), (.02, .010), (.07, -.010), (.14, -.055), (.24, -.12), (.34, -.14), (.46, -.09), (.70, -.06), (1.0, -.05), (1.75, -.03)],
    bf=dict(on=-.345, off=-.190, ahead=.22, yaw=58), ff=dict(on=-.092, off=.215, stride=.850, yaw=6, s=-.03), after=[(.245, .17), (.47, .16), (.72, .17), (.98, .19), (1.27, .24), (1.58, .30), (1.93, .3)],
    pyaw=[(-.69, 5), (-.545, 22), (-.42, 55), (-.345, 66), (-.23, 62), (-.10, 34), (0, 6), (.08, -16), (.16, -24), (.28, -14), (.46, 0)],
    cyaw=[(-.69, 5), (-.545, 28), (-.42, 72), (-.345, 84), (-.23, 86), (-.11, 58), (-.03, 22), (.02, -4), (.08, -32), (.15, -52), (.26, -36), (.46, -8), (.6, 0)],
    fwd=[(-.69, 5), (-.545, -1), (-.42, -4), (-.345, -5), (-.23, -4), (-.092, 3), (0, 21), (.05, 37), (.10, 58), (.145, 71), (.19, 68), (.26, 55), (.42, 34), (.70, 18), (1.2, 8), (1.75, 4)],
    lat=[(-.69, 0), (-.545, 0), (-.345, 4), (-.23, 5), (-.092, 11), (0, 27), (.06, 23), (.14, 12), (.26, 6), (.5, 2), (.8, 0)],
    bow=[(-.560, (-.24, .80, .55), 96, (-.35, -.1, .9), 70, 0), (-.47, (-.14, .74, .66), 80, (-.5, -.3, .8), 70, -5), (-.41, (.06, .92, .12), 80, (-.45, .1, .85), 70, -5), (-.345, (.42, .52, -.62), 62, (-.1, .75, .65), 60, 0), (-.285, (.38, .14, -.91), 36, (.2, .95, .1), 60, 0),
         (-.23, (.22, -.22, -.95), 20, (.75, .6, .1), 60, -5), (-.16, (.14, -.80, -.58), 9, (.85, .1, .45), 40, -20), (-.092, (.11, -.99, -.03), 5, (.55, 0, .83), 20, -32), (-.055, (.12, -.88, .43), 5, (.32, .35, .85), 8, -40), (-.028, (.12, -.60, .79), 5, (.15, .75, .60), 2, -36), (0, (.09, .06, .994), 4, (.0, 1, -.05), 0, -4), (.022, (.0, .55, .83), 5, (-.1, .75, -.6), 5, 34),
         (.048, (-.18, .93, .30), 8, (-.5, .2, -.8), 20, 40), (.080, (-.42, .84, -.34), 12, (-.8, -.4, -.3), 30, 30), (.115, (-.60, .45, -.66), 18, (-.6, .2, .6), 40, 20), (.16, (-.66, .05, -.75), 26, (-.4, .75, .45), 45, 12), (.25, (-.52, -.05, -.85), 36, (-.3, .9, .3), 50, 8), (.40, (-.12, .20, -.97), 50, (-.2, .9, .3), 70, 5)],
    free=[(-.560, (.28, .62, .73), 104, (.35, -.1, .9), 70, 0), (-.47, (.16, .30, .94), 92, (.5, -.2, .8), 60, 0), (-.40, (.08, .22, .97), 36, (.9, -.1, 0), 40, -5), (-.345, (.0, .12, .99), 12, (.95, .1, 0), 40, -8), (-.23, (-.02, .27, .96), 8, (.9, .2, 0), 40, -8), (-.15, (-.04, .72, .69), 8, (.7, .3, .4), 45, -5), (-.092, (-.06, .995, .03), 10, (.45, .1, .88), 50, 0),
         (-.045, (-.12, .84, -.52), 55, (.35, .35, .85), 60, 5), (0, (-.12, .40, -.90), 104, (.30, .75, .55), 70, 8), (.05, (-.22, -.10, -.97), 100, (.2, .9, .2), 75, 8), (.10, (-.32, -.72, -.62), 66, (.1, .5, -.8), 80, 5), (.16, (-.36, -.93, .10), 36, (.0, -.2, -1), 80, 0), (.24, (-.36, -.84, .40), 26, (.0, -.5, -.85), 80, 0), (.33, (-.42, -.80, -.30), 42, (.0, .3, -.9), 80, 0), (.43, (-.30, -.30, -.90), 72, (.2, .9, -.1), 80, 0)],
    # swing legs: time, thigh forward, knee bend, sideways shift
    bswing=[(-.735, -4, 88, 0), (-.655, 38, 112, 0), (-.565, 74, 92, .02), (-.455, 62, 62, .03)], knee=[(-.092, 9), (-.05, 10), (0, 11), (.06, 20), (.13, 24)], fswing=[(-.475, -26, 62, 0), (-.395, 16, 98, 0), (-.315, 58, 98, .02), (-.235, 70, 66, .02), (-.160, 52, 20, .01)],
    drag=[(-.092, -34, 8, .02), (-.01, -26, 20, .03), (.05, -8, 62, .05), (.12, 32, 98, .03), (.185, 52, 66, 0)], bpitch=[(-.19, 50), (-.09, 74), (0, 78), (.07, 70), (.15, 25), (.225, -4)], tip=-7)

ACT["zayn"] = dict(name="Zayn Bolt", bowls="Right", height=1.77, end=1.75, plat=-.20, run=dict(step=.27, stance=.155, n=9, last=-.610, off=-.440, v=5.3, lean=7, bounce=.020),
    v=[(-.62, 5.3), (-.44, 5.2), (-.365, 5.0), (-.09, 3.7), (0, 2.7), (.10, 1.9), (.25, 1.5), (.42, 1.5), (.9, 1.5), (1.4, 1.2), (1.75, .9)],
    side=[(-.6, 0), (-.05, 0), (.12, -.07), (.30, -.24), (.60, -.62), (1.0, -1.10), (1.75, -1.75)],
    dz=[(-.61, -.05), (-.53, -.065), (-.44, -.042), (-.40, -.012), (-.365, -.02), (-.28, -.075), (-.17, -.07), (-.09, -.08), (0, -.06), (.10, -.04), (.24, -.03), (.40, -.10), (.55, -.10), (.75, -.06), (1.75, -.03)],
    bf=dict(on=-.365, off=-.205, ahead=.21, yaw=42), ff=dict(on=-.092, off=.30, stride=.860, yaw=-4, s=-.07), after=[(.405, .19), (.67, .17), (.94, .18), (1.22, .20), (1.52, .26), (1.88, .3)],
    pyaw=[(-.61, 5), (-.44, 18), (-.365, 38), (-.23, 38), (-.10, 12), (0, -12), (.08, -34), (.16, -54), (.25, -62), (.40, -48), (.70, -28), (1.2, -20)],
    cyaw=[(-.61, 5), (-.44, 18), (-.365, 44), (-.23, 48), (-.10, 14), (-.03, -2), (0, -16), (.06, -44), (.13, -70), (.21, -86), (.32, -76), (.46, -50), (.8, -24), (1.2, -18)],
    fwd=[(-.61, 5), (-.47, 1), (-.365, -10), (-.24, -22), (-.17, -21), (-.092, -7), (0, 15), (.05, 30), (.10, 42), (.14, 46), (.20, 39), (.30, 27), (.42, 25), (.70, 15), (1.2, 7), (1.75, 4)],
    lat=[(-.61, 0), (-.44, 0), (-.365, 3), (-.23, 6), (-.092, 14), (0, 23), (.06, 26), (.14, 18), (.25, 8), (.5, 3), (.8, 0)],
    bow=[(-.460, (-.20, .97, .10), 108, (-.25, .0, .95), 78, 0), (-.415, (-.14, .98, -.10), 102, (-.4, .1, .9), 72, 0), (-.365, (.02, .82, -.55), 80, (-.15, .7, .7), 70, 0), (-.30, (.28, .30, -.90), 46, (.2, .95, .2), 65, 0), (-.23, (.36, -.48, -.80), 22, (.85, .45, .1), 60, -8),
         (-.16, (.40, -.84, -.36), 13, (.75, .15, .6), 45, -20), (-.092, (.30, -.953, .02), 9, (.45, .1, .88), 30, -30), (-.065, (.42, -.87, .25), 22, (.25, .0, .95), 22, -34), (-.040, (.58, -.60, .55), 40, (-.1, -.15, .97), 14, -36), (-.018, (.68, -.12, .71), 26, (-.4, .45, .75), 6, -26), (0, (.68, .20, .705), 9, (-.55, .75, .35), 0, -2), (.020, (.44, .72, .54), 8, (-.75, .3, .1), 6, 34),
         (.045, (.0, .985, .16), 11, (-.9, .0, -.2), 18, 40), (.075, (-.44, .87, -.22), 16, (-.8, -.3, .2), 30, 30), (.110, (-.66, .52, -.54), 22, (-.5, .0, .8), 40, 18), (.150, (-.78, .12, -.60), 32, (.0, .8, .6), 50, 10), (.22, (-.76, -.32, -.55), 48, (.1, .7, .7), 60, 8), (.33, (-.66, -.05, -.75), 60, (.0, .8, .6), 70, 5), (.45, (-.28, .25, -.92), 62, (-.3, .9, .4), 70, 5)],
    free=[(-.460, (.16, .94, .22), 108, (.25, .0, .95), 78, 0), (-.415, (.12, .66, .74), 92, (.5, -.2, .8), 60, 0), (-.365, (.03, .24, .97), 40, (.8, -.2, .1), 50, -5), (-.30, (-.03, .06, .995), 10, (.95, .1, 0), 45, -10), (-.23, (-.05, -.04, .995), 6, (.95, .1, 0), 40, -10), (-.16, (-.12, .42, .90), 8, (.8, .3, .1), 45, -8), (-.092, (-.24, .93, .28), 16, (.5, .1, .8), 50, 0),
         (-.045, (-.36, .70, -.62), 62, (.3, .4, .85), 65, 5), (0, (-.18, .38, -.91), 104, (.35, .75, .5), 75, 8), (.06, (-.38, -.20, -.90), 88, (.2, .9, .1), 80, 5), (.11, (-.42, -.74, -.52), 54, (-.1, .4, -.9), 80, 0), (.17, (-.20, -.95, .22), 26, (-.3, -.2, -.9), 80, -5), (.23, (.10, -.76, .64), 14, (-.4, -.5, -.7), 75, -8), (.30, (.06, -.80, .52), 16, (-.4, -.4, -.8), 75, -5), (.40, (-.28, -.70, -.62), 40, (-.4, .5, -.7), 78, 0), (.52, (-.36, -.10, -.93), 60, (.0, .95, -.1), 78, 0)],
    bswing=[(-.665, -4, 80, 0), (-.590, 28, 100, 0), (-.515, 46, 84, .01), (-.435, 40, 46, .02)], knee=[(-.092, 7), (-.05, 8), (0, 8), (.06, 14), (.13, 22), (.25, 28)], fswing=[(-.375, -14, 76, .01), (-.300, 44, 106, .07), (-.230, 64, 82, .07), (-.155, 50, 24, .02)],
    drag=[(-.13, -30, 22, .02), (-.075, -31, 26, .02), (-.01, -25, 34, .03), (.06, -10, 62, .06), (.125, 16, 100, .14), (.195, 4, 112, .42), (.265, 0, 96, .46), (.345, 20, 50, .20)], bpitch=[(-.205, 48), (-.09, 74), (0, 78), (.10, 66), (.22, 62), (.32, 30), (.385, 0)], tip=-6, headtip=[(-3.5, -3), (-.40, -2), (-.23, 7), (-.09, 2), (0, -6), (.14, -16), (.4, -10), (.8, -5), (2, -4)], aim_s=.25)
# ------------------------------------------------------------------ solve
def solve(who):
    a = ACT[who]; k = a["height"] / 1.845; h = {q: v * k for q, v in H.items()}; r = a["run"]; B = a["bowls"]; F = "Right" if B == "Left" else "Left"; mir = np.array((1. if B == "Left" else -1., -1., 1.)); W = lambda v: v * mir
    t0 = r["last"] - r["step"] * r["n"] + .02; t = np.arange(round(t0 * FPS), round(a["end"] * FPS) + 1) / FPS; n = len(t); key = lambda q, ms=8: smoothkeys(*zip(*([(t[0] - .1, a[q][0][1])] + a[q])), t, ms)
    v = smoothkeys(*zip(*([(t[0] - .1, r["v"])] + a["v"])), t, 12); pf = np.concatenate(([0], np.cumsum((v[1:] + v[:-1]) / 2) / FPS)); pf -= np.interp(0, t, pf); ps = key("side", 20); at = lambda x: np.interp(x, t, pf); ats = lambda x: np.interp(x, t, ps)
    run = 1 - ss(r["last"] - .05, r["last"] + .12, t); steps = [(r["last"] - r["step"] * i, r["last"] - r["step"] * i + r["stance"], "F" if i % 2 == 0 else "B") for i in range(r["n"], 0, -1)]
    late = ss(.42, .62, t); after = a["after"]; ph = np.pi * (t - r["last"]) / r["step"]                      # +cos: front-side foot is landing
    ta = np.array([-.3] + [q[0] for q in after] + [after[-1][0] + .34]); ph2 = np.interp(t, ta, np.pi * np.arange(len(ta)))    # step phase after the ball; 1 = bowling-side foot lands
    osc = np.cos(ph) * run + (np.cos(ph2) * late * np.interp(t, [.6, 1.7], [.8, .35])); dz = key("dz", 12); bounce = r["bounce"] * -np.cos(2 * (ph - .75)) - .045; dz = dz * (1 - run) + bounce * run
    pyaw = key("pyaw", 10) * (1 - run) + 9 * osc; cyaw = key("cyaw", 10) * (1 - run) - 10 * osc; fwd = key("fwd", 8) * (1 - run) + r["lean"] * run; lat = key("lat", 8) + 1.5 * osc
    # ---------------- feet: plants first
    leg = {s: (np.linalg.norm(h[s + "Leg"] - h[s + "UpLeg"]), np.linalg.norm(h[s + "Foot"] - h[s + "Leg"])) for s in (B, F)}; an, bl = h[B + "Foot"], h[B + "ToeBase"]; ah = an[2]; ball_f = an[1] - bl[1]; heel_b = .080 * k; plants = {"B": [], "F": []}
    width = .062 * k; sg = {"B": 1, "F": -1}
    def put(foot, on, off, f=None, yaw=None, s=None): m = on + (off - on) * .50; plants[foot].append(dict(on=on, off=off, f=at(m) + .03 if f is None else f, s=(ats(m) + sg[foot] * width if s is None else s), yaw=sg[foot] * 6 if yaw is None else yaw))
    for on, off, foot in steps: put(foot, on, off)
    put("F", r["last"], r["off"]); bf, ff = a["bf"], a["ff"]; fb = at(bf["on"]) + bf["ahead"]; put("B", bf["on"], bf["off"], fb, bf["yaw"], bf.get("s", .05)); put("F", ff["on"], ff["off"], fb + ff["stride"] * a["height"], ff["yaw"], ff["s"])
    for i, (on, st) in enumerate(after): put("BF"[i % 2], on, on + st if i < len(after) - 1 else 9, yaw=.85 * float(np.interp(on + .06, t, pyaw)) + sg["BF"[i % 2]] * 6)
    up = np.array((0, 0, 1.)); hipc = np.stack((ps, pf, h["Hips"][2] + dz), 1)
    def footpose(p, yaw, pitch):
        """ankle for a planted foot: it rolls over the heel (toe up) or over the ball (heel up)."""
        g = np.stack((np.sin(rad(yaw)), np.cos(rad(yaw)), 0 * yaw), 1); q = rad(pitch); c, s_ = np.cos(q)[:, None], np.sin(q)[:, None]; gf = g * c - up * s_; gu = up * c + g * s_; o = np.array((p["s"], p["f"], 0.))
        j = o + up * bl[2]; return np.where((pitch > 0)[:, None], j - gf * ball_f + gu * (ah - bl[2]), o - g * (ball_f + heel_b) + gf * heel_b + gu * ah)
    T_ = {}
    pel = trunk = None
    def body():
        d = np.stack((-np.tan(rad(lat)), np.tan(rad(fwd)), np.ones(n)), 1); d = unit(d); face = lambda y: np.stack((np.sin(rad(y)), np.cos(rad(y)), 0 * y), 1)
        def lean(dv, y):                                                                     # turn, then tip the whole block
            ax = np.cross(np.tile(up, (n, 1)), dv); s_ = np.linalg.norm(ax, axis=1); R = rotv(unit(ax) * np.arctan2(s_, dv[:, 2])[:, None]); return dv, mv(R, face(y))
        pd = unit(np.stack((-np.tan(rad(lat * a.get("plat", .45))), np.tan(rad(np.minimum(fwd, 75) * .55)), np.ones(n)), 1)); P = lean(pd, pyaw); cd = d.copy(); RP = turn((0, 0, 1), (0, -1, 0), W(P[0]), W(P[1]))
        for _ in range(6):                                                                    # the hips-to-neck line must have the written angle
            C = lean(cd, cyaw); RC = turn((0, 0, 1), (0, -1, 0), W(C[0]), W(C[1])); o = chain(RP, RC)["Neck"]; e = d - unit(W(o)); cd = unit(cd + e * 1.3)
        return RP, RC
    def chain(RP, RC):
        S1, S2, S3 = between(RP, RC, .30), between(RP, RC, .65), RC; p = {}; p["Spine"] = mv(RP, h["Spine"] - h["Hips"]); p["Spine1"] = p["Spine"] + mv(S1, h["Spine1"] - h["Spine"]); p["Spine2"] = p["Spine1"] + mv(S2, h["Spine2"] - h["Spine1"]); p["Neck"] = p["Spine2"] + mv(S3, h["Neck"] - h["Spine2"]); p["R"] = (S1, S2, S3); return p
    RP, RC = body(); hipoff = {s: W(mv(RP, h[s + "UpLeg"] - h["Hips"])) for s in (B, F)}
    pitchkeys = lambda p, last: [(p["on"], -14 if p["on"] < -.2 or p["on"] > .1 else -20), (p["on"] + .035, 0), (p["on"] + (p["off"] - p["on"]) * .42, 0), (p["off"], 52)] if not last else [(p["on"], -10), (p["on"] + .05, 0), (99, 0)]
    planted = {}
    for foot, side in (("B", B), ("F", F)):
        L = plants[foot]; ank = np.zeros((n, 3)); yaw = np.zeros(n); pit = np.zeros(n); on_ = np.zeros(n, bool); lt, ls = leg[side]; pk = {}
        for i, p in enumerate(L):
            pkk = pitchkeys(p, p["off"] > 5)
            if foot == "B" and p["on"] == bf["on"]: pkk = [(p["on"], 14), (p["on"] + .035, 0), (p["on"] + .065, 0), (p["off"], a["bpitch"][0][1])]          # lands on the ball of the foot
            if foot == "F" and p["on"] == ff["on"]: pkk = [(p["on"], -17), (p["on"] + .034, 0), (.125, 0), (p["off"], 50)]
            p["pk"] = pkk; m = (t >= p["on"] - 1e-9) & (t <= p["off"] + 1e-9); on_ |= m; pit[m] = pchip(*zip(*pkk), t[m]); yaw[m] = p["yaw"]; ank[m] = footpose(p, yaw[m], pit[m])
        eps = .004
        def edge(p, x): q = pchip(*zip(*p["pk"]), np.array([x - eps if x == p["off"] else x, x if x == p["off"] else x + eps])); z = footpose(p, np.full(2, float(p["yaw"])), q); return z, (z[1] - z[0]) / eps, q
        for i in range(-1, len(L)):
            p, q = (L[i] if i >= 0 else None), (L[i + 1] if i + 1 < len(L) else None)
            if q is None: continue
            t1, t2 = (p["off"] if p else t[0] - .05), q["on"]; dur = t2 - t1; way = None
            if foot == "B" and q["on"] == bf["on"]: way = a["bswing"]
            elif foot == "F" and q["on"] == ff["on"]: way = a["fswing"]
            elif foot == "B" and p and p["on"] == bf["on"]: way = a["drag"]
            elif t2 < -.3: way = [(t1 + dur * x, th, kn, 0) for x, th, kn in r.get("swing", ((.16, -20, 62), (.36, 8, 112), (.58, 50, 108), (.78, 58, 66), (.92, 42, 28)))]
            else: way = [(t1 + dur * x, th, kn, 0) for x, th, kn in ((.20, -14, 52), (.45, 14, 74), (.72, 36, 56), (.90, 30, 24))]
            if p is None: way = [w for w in way if w[0] > t1 + .3 * dur]
            m = (t > t1) & (t < t2)
            if not m.any(): continue
            tk, vk = [], []; s1 = p["s"] if p else q["s"]
            for (tw, th, kn, sh) in way: hp = np.array([np.interp(tw, t, (hipc + hipoff[side])[:, c]) for c in range(3)]); x1, x2 = rad(th), rad(th - kn); z = hp + np.array((0, np.sin(x1), -np.cos(x1))) * lt + np.array((0, np.sin(x2), -np.cos(x2))) * ls; u_ = ss(t1, t2, np.array(tw)); z[0] = .5 * z[0] + .5 * (s1 * (1 - u_) + q["s"] * u_) + sg[foot] * sh; tk.append(tw); vk.append(z)
            e2 = edge(q, q["on"]); tk = ([t1] if p else []) + tk + [t2]; vk = np.array(([edge(p, p["off"])[0][1]] if p else []) + vk + [e2[0][0]]); hh = np.diff(tk)[:, None]; dd = np.diff(vk, axis=0) / hh; mm = np.vstack((dd[:1], (dd[:-1] * hh[1:] + dd[1:] * hh[:-1]) / (hh[1:] + hh[:-1]), dd[-1:])); mm[-1] = e2[1] * .6 + dd[-1] * .15
            if p: mm[0] = edge(p, p["off"])[1]
            ank[m] = hermite(np.array(tk), vk, mm, t[m]); pp = [(t1, p["pk"][-1][1] if p else 40)] + (a["bpitch"][1:] if way is a["drag"] else [(t1 + dur * .22, 66), (t1 + dur * .5, 42), (t1 + dur * .8, -4)]) + [(t2, q["pk"][0][1])]; pp = [z for z in pp if z[0] < t2 or z[0] == t2]; pit[m] = pchip(*zip(*pp), t[m])
            yaw[m] = (p["yaw"] if p else q["yaw"]) + (q["yaw"] - (p["yaw"] if p else q["yaw"])) * ss(t1 + dur * .1, t2 - dur * .12, t[m])
        T_[side] = dict(ank=ank, yaw=yaw, pit=pit, on=on_); planted[side] = on_
    # hips come down where a planted leg would be too short
    for _ in range(3):
        need = np.zeros(n)
        for s in (B, F): hj = hipc + hipoff[s]; d = T_[s]["ank"] - hj; mx = sum(leg[s]) * .994; hz = np.hypot(d[:, 0], d[:, 1]); lim = T_[s]["ank"][:, 2] + np.sqrt(np.maximum(mx * mx - hz * hz, .04)); need = np.maximum(need, np.where(planted[s], hj[:, 2] - lim, 0))
        if need.max() < 1e-4: break
        w = 6; dil = np.max([np.roll(need, j) for j in range(-w, w + 1)], 0); hipc[:, 2] -= gauss(dil, 16)
    # firm front leg: the hips ride over it at the written knee bend
    s = F; hj = hipc + hipoff[s]; d = T_[s]["ank"] - hj; kk = rad(pchip(*zip(*([(-.3, a["knee"][0][1])] + a["knee"] + [(.4, a["knee"][-1][1])])), t)); l1, l2 = leg[s]; D2 = l1 ** 2 + l2 ** 2 + 2 * l1 * l2 * np.cos(kk); want = T_[s]["ank"][:, 2] + np.sqrt(np.maximum(D2 - d[:, 0] ** 2 - d[:, 1] ** 2, .04)); wn = ss(-.150, -.088, t) * (1 - ss(.10, .20, t)); hipc[:, 2] += gauss((want - hj[:, 2]) * wn, 10)
    R, Q = {}, {"Hips": W(hipc)}; ch = chain(RP, RC); R["Hips"] = RP; R["Spine"], R["Spine1"], R["Spine2"] = ch["R"]
    for q in ("Spine", "Spine1", "Spine2", "Neck"): Q[q] = Q["Hips"] + ch[q]
    for side in (B, F):
        f = T_[side]; hj = Q["Hips"] + mv(RP, h[side + "UpLeg"] - h["Hips"]); ank = W(f["ank"]).copy(); y = rad(f["yaw"]); g = np.stack((np.sin(y), np.cos(y), 0 * y), 1); q = rad(f["pit"])[:, None]
        gf, gu = g * np.cos(q) - up * np.sin(q), up * np.cos(q) + g * np.sin(q); low = np.minimum.reduce([ank[:, 2] + (gf * x + gu * z)[:, 2] for x, z in ((ball_f + .15 * k, -ah), (ball_f, -ah), (-heel_b, -ah))]); toe = ank[:, 2] + (gf * ball_f - gu * ah)[:, 2]; low = np.minimum(low * 0 + toe, ank[:, 2] + (-gf * heel_b - gu * ah)[:, 2]); lift = np.where(f["on"], 0, np.maximum(0, .006 - low)); ank[:, 2] += lift; f["lift"] = lift
        d = ank - hj; L_ = np.linalg.norm(d, axis=1); l1, l2 = leg[side]; Lc = np.clip(L_, abs(l1 - l2) + .02, (l1 + l2) * .9995); f["miss"] = np.maximum(0, L_ - Lc); dn = unit(d); pf_ = unit(mv(RP, np.array((0, -1., 0)))); kn = unit(pf_ * .55 + W(g)); kn = unit(gauss(unit(kn - dn * dot(kn, dn)[:, None]), 14)); kn = unit(kn - dn * dot(kn, dn)[:, None]); ca = np.clip((l1 ** 2 + Lc ** 2 - l2 ** 2) / (2 * l1 * Lc), -1, 1); knee = hj + dn * (l1 * ca)[:, None] + kn * (l1 * np.sqrt(1 - ca ** 2))[:, None]; ank2 = hj + dn * Lc[:, None]
        U0, S0 = h[side + "Leg"] - h[side + "UpLeg"], h[side + "Foot"] - h[side + "Leg"]; R[side + "UpLeg"] = turn(U0, (0, -1, 0), knee - hj, kn); R[side + "Leg"] = turn(S0, (0, -1, 0), ank2 - knee, kn)
        R[side + "Foot"] = turn((0, -1, 0), (0, 0, 1), W(gf), W(gu)); lo = np.maximum.accumulate(np.where(f["on"], t, -9.)); tb = np.maximum(f["pit"], 0) * np.where(f["on"], 1, 1 - .75 * ss(.0, .11, t - lo)); q2 = rad(f["pit"] - tb)[:, None]; R[side + "ToeBase"] = turn((0, -1, 0), (0, 0, 1), W(g * np.cos(q2) - up * np.sin(q2)), W(up * np.cos(q2) + g * np.sin(q2)))
        Q[side + "UpLeg"], Q[side + "Leg"], Q[side + "Foot"] = hj, knee, ank2; f["knee"] = np.degrees(np.arccos(np.clip(dot(unit(knee - hj), unit(ank2 - knee)), -1, 1))); Q[side + "ToeBase"] = ank2 + mv(R[side + "Foot"], h[side + "ToeBase"] - h[side + "Foot"])
    # ---------------- arms
    ra = RUNARM[who]; arms = {}
    for tag, side in (("bow", B), ("free", F)):
        so = 1 if tag == "bow" else -1; K = []
        def pump(x, w, md=ra["med"]):                                                                      # x: -1 arm back .. +1 forward
            be = rad(np.interp(x, [-1, 1], ra["swing"])); fl = ra["flex"] + 8 * x; U = unit(np.array((so * ra["lat"], np.sin(be), -np.cos(be)))); b = unit(np.array((-so * (md + .12 * x), np.cos(be), np.sin(be)))); b = unit(b - U * (b @ U)); al = np.arctan2(np.sin(rad(fl)) * .81, 1 + np.cos(rad(fl)) * .81); return (w, U * np.cos(al) + b * np.sin(al), fl, b, 78, 0)
        tt = r["last"] - r["step"] * r["n"] - .26
        i = -1
        while True:
            tt = r["last"] + r["step"] * (i - r["n"])
            if tt > a[tag][0][0] - .10: break
            e = (r["n"] - i) % 2 == 0; K.append(pump((1 if e else -1) * (1 if tag == "bow" else -1), tt + .02)); i += 1                    # front-side foot lands: bowling arm forward
        K += a[tag]
        for j, (on, st) in enumerate(after):
            if on > .60: z = pump((-1 if j % 2 == 0 else 1) * so * float(np.interp(on, [.6, 1.7], [.75, .25])), on + .02, min(ra["med"], .30)); K.append((z[0], z[1], z[2] - 25, *z[3:]))
        z = K[-1]; K.append((a["end"] + .3, *z[1:]))
        tk = np.array([q[0] for q in K]); di = dirs(tk, [q[1] for q in K], t); fl = smoothkeys(tk, [q[2] for q in K], t, 7); bb = dirs(tk, [q[3] for q in K], t, 8); psi = smoothkeys(tk, [q[4] for q in K], t, 8); om = smoothkeys(tk, [q[5] for q in K], t, 5); di, bb = W(di), W(bb)
        cu, cf = mv(RC, np.array((0, 0, 1.))), mv(RC, np.array((0, -1., 0))); sx = mv(RC, np.array((1. if side == "Left" else -1., 0, 0))); el = dot(di, cu); fo = dot(di, cf)
        e = 4 + 26 * ss(-.2, 1., el) - 4 * ss(-.2, -1, el); pr = 16 * fo; dS = unit(sx + cu * np.tan(rad(e))[:, None] + cf * np.tan(rad(pr))[:, None]); dS = unit(gauss(dS, 14)); R[side + "Shoulder"] = turn((1. if side == "Left" else -1., 0, 0), (0, 0, 1), dS, cu)
        Q[side + "Shoulder"] = Q["Spine2"] + mv(RC, h[side + "Shoulder"] - h["Spine2"]); sh = Q[side + "Shoulder"] + mv(R[side + "Shoulder"], h[side + "Arm"] - h[side + "Shoulder"]); u0, f0, w0 = h[side + "Arm"], h[side + "ForeArm"], h[side + "Hand"]; lu, lf = np.linalg.norm(f0 - u0), np.linalg.norm(w0 - f0)
        th = rad(fl); al = np.arctan2(lf * np.sin(th), lu + lf * np.cos(th)); bp = unit(bb - di * dot(bb, di)[:, None]); U = di * np.cos(al)[:, None] - bp * np.sin(al)[:, None]; Fo = di * np.cos(th - al)[:, None] + bp * np.sin(th - al)[:, None]; hn = np.cross(U, bp); h0 = np.cross(f0 - u0, w0 - f0)
        el_ = sh + U * lu; wr = el_ + Fo * lf; R[side + "Arm"] = turn(f0 - u0, h0, U, hn); bF = np.cross(unit(hn), Fo); med = unit(hn) * (1 if side == "Left" else -1); p = bF * np.cos(rad(psi))[:, None] + med * np.sin(rad(psi))[:, None]; o_ = rad(om)[:, None]; hf, hp = Fo * np.cos(o_) + p * np.sin(o_), p * np.cos(o_) - Fo * np.sin(o_)
        hr = HR(side, h); R[side + "Hand"] = turn(hr[0], hr[2], hf, hp); R0 = turn(w0 - f0, h0, Fo, hn); tw = mv(np.swapaxes(R0, 1, 2) @ R[side + "Hand"], np.array(hr[2])); fr = frame(w0 - f0, hr[2]); ang = np.arctan2(tw @ fr[:, 2], tw @ fr[:, 1]); ang = np.unwrap(ang); R[side + "ForeArm"] = R0 @ rotv(unit(w0 - f0)[None] * (ang * .55)[:, None])
        Q[side + "Arm"], Q[side + "ForeArm"], Q[side + "Hand"] = sh, el_, wr; arms[tag] = dict(dir=W(di), flex=fl, hf=hf, hp=hp, twist=np.degrees(ang))
        cl = CURLS["ball" if tag == "bow" else "open"]; cl2 = CURLS["run"]; w = (ss(.03, .12, t) if tag == "bow" else 1 - ss(-.55, -.45, t) + ss(.0, .08, t))[:, None]; ax = mv(R[side + "Hand"], np.array(hr[1]) * (1 if side == "Right" else -1))
        for fin in ("Index", "Middle", "Ring", "Pinky"):
            for j in range(3): x = rad(cl[fin][j] * (1 - w) + cl2[fin][j] * w); R[f"{side}Hand{fin}{j + 1}"] = rotv(ax * x) @ R[side + "Hand"]
        th_ = [np.array(q, float) for q in (cl["Thumb"], cl2["Thumb"])]; f_, u_, p_ = (mv(R[side + "Hand"], np.array(q)) for q in hr); so2 = 1 if side == "Right" else -1
        for j in range(3): x = th_[0][j] * (1 - w) + th_[1][j] * w; R[f"{side}HandThumb{j + 1}"] = rotv(f_ * rad(x[:, :1]) * so2) @ rotv(p_ * rad(x[:, 1:2]) * so2) @ rotv(u_ * rad(x[:, 2:3]) * so2) @ R[side + "Hand"]
        if tag == "bow":
            for j, g3 in enumerate(thumb_grip(side, h, k)): R[f"{side}HandThumb{j + 1}"] = R[side + "Hand"] @ rotv(logm(np.tile(g3, (n, 1, 1))) * (1 - ss(.01, .09, t))[:, None])
    # ---------------- head stays level, eyes on the target
    cu = mv(RC, np.array((0, 0, 1.))); hu = unit(up + W(np.stack((-np.tan(rad(lat)) * .42, 0 * t, 0 * t), 1))); ax = np.cross(cu, hu); an_ = np.degrees(np.arctan2(np.linalg.norm(ax, axis=1), dot(cu, hu))); k2 = np.minimum(1, 46 / np.maximum(an_, 1e-3)); hu = mv(rotv(unit(ax) * rad(an_ * k2)[:, None]), cu); tp = pchip(*zip(*a.get("headtip", [(t[0] - .1, -3), (-.6, -3), (0, a["tip"]), (.15, -14), (.5, -8), (2, -4)])), t); mxy = np.interp(t, [0, .12], [78, 48]); hy = rad(np.sign(cyaw) * np.maximum(0, np.abs(cyaw) - mxy)); look = W(np.stack((np.sin(hy) * np.cos(rad(tp)), np.cos(hy) * np.cos(rad(tp)), np.sin(rad(tp))), 1))
    fc = mv(RC, np.array((0, -1., 0))); ay = dot(np.cross(fc, look), hu); lk = unit(gauss(look, 10)); R["Head"] = turn((0, 0, 1), (0, -1, 0), hu, lk); R["Neck"] = between(RC, R["Head"], .5); Q["Head"] = Q["Neck"] + mv(R["Neck"], h["Head"] - h["Neck"])
    return dict(who=who, a=a, k=k, h=h, t=t, R=R, Q=Q, feet=T_, arms=arms, B=B, F=F, plants=plants, W=W, fwd=fwd, lat=lat, v=v, steps=steps, Rbody=(RP, RC), rel=int(np.argmin(abs(t))))
def HR(side, h): w = h[side + "Hand"]; f = unit(h[side + "HandMiddle1"] - w); u = h[side + "HandIndex1"] - h[side + "HandPinky1"]; u = unit(u - f * (u @ f)); return f, u, (np.cross(u, f) if side == "Right" else np.cross(f, u))
# finger bends in degrees towards the palm; thumb: roll, swing across, bend
CURLS = dict(ball=dict(Index=(14, 34, 52), Middle=(14, 34, 52), Ring=(48, 92, 128), Pinky=(54, 100, 138), Thumb=((40, -10, 0), (48, -14, 14), (52, -16, 26))), open=dict(Index=(2, 5, 8), Middle=(3, 6, 9), Ring=(6, 10, 14), Pinky=(8, 12, 16), Thumb=((0, 0, 0), (0, 0, 0), (0, 0, 0))), run=dict(Index=(28, 58, 80), Middle=(32, 64, 88), Ring=(36, 70, 94), Pinky=(38, 74, 98), Thumb=((30, -10, 0), (36, -14, 10), (40, -16, 20))))
def thumb_grip(side, h, k):
    """Turns of the three thumb joints that put the thumb tip under the ball, opposite the two fingers, with no part inside it."""
    f, u, p = HR(side, h); o = h[side + "Hand"] + (f * BALL_AT["f"] + u * BALL_AT["u"] + p * BALL_AT["p"]) * k; J = [h[f"{side}HandThumb{j}"] for j in (1, 2, 3, 4)]; tip = o + unit(-.86 * f + .20 * u + .47 * p) * (BALL_R + .0085); rng = np.random.default_rng(1)
    def run(v):
        R1 = rotv(v[:, :3]); R2 = rotv(v[:, 3:6]) @ R1; R3 = rotv(v[:, 6:]) @ R2; a = J[0] + mv(R1, np.tile(J[1] - J[0], (len(v), 1))); b = a + mv(R2, np.tile(J[2] - J[1], (len(v), 1))); c = b + mv(R3, np.tile(J[3] - J[2], (len(v), 1))); e = np.linalg.norm(c - tip, axis=1) ** 2 * 2e5
        for q in (a, (a + b) / 2, b, (b + c) / 2, c): e = e + np.maximum(0, BALL_R + .0085 - np.linalg.norm(q - o, axis=1)) ** 2 * 6e5
        for n_ in (0, 3, 6): m = np.linalg.norm(v[:, n_:n_ + 3], axis=1); e = e + .25 * m ** 2 + 60 * np.maximum(0, m - .95) ** 2
        return e, (R1, R2, R3), np.linalg.norm(c - o, axis=1)
    best = np.zeros((1, 9)); sig = .8
    for _ in range(90): v = best + rng.normal(size=(1200, 9)) * sig; v[0] = best[0]; e = run(v)[0]; best = v[[int(e.argmin())]]; sig = max(.004, sig * .93)
    e, Rs, d = run(best); print("M thumb: tip %.1f mm from the ball surface (skin half-thickness 8.5)" % ((d[0] - BALL_R) * 1000)); return [q[0] for q in Rs]
BALL_R = .0360; BALL_AT = dict(f=.128, u=.012, p=.047)                                     # ball centre from the wrist, along fingers / index side / out of the palm
def ball_path(c):
    t, h, B = c["t"], c["h"], c["B"]; f, u, p = HR(B, h); kk = c["k"]; o = c["Q"][B + "Hand"] + mv(c["R"][B + "Hand"], (f * BALL_AT["f"] + u * BALL_AT["u"] + p * BALL_AT["p"]) * kk); r = c["rel"]; p0 = o[r].copy(); hv = (o[r] - o[r - 1]) * FPS
    dt = (t[r:] - t[r])[:, None]; tgt = c["W"](np.array((c["a"].get("aim_s", -.15), p0[1] * c["W"](np.ones(3))[1] + 16.2, BALL_R))); T = 16.2 / 38.; v0 = (tgt - p0) / T + np.array((0, 0, 4.905 * T)); o[r:] = p0 + v0 * dt + np.array((0, 0, -4.905)) * dt ** 2; o[r:, 2] = np.where(dt[:, 0] > T, BALL_R + np.minimum(.9, (dt[:, 0] - T) * 5.0), o[r:, 2]); return o, hv, v0
def measure(c):
    t, W, Q, F_, B_ = c["t"], c["W"], c["Q"], c["F"], c["B"]; i = lambda x: int(np.argmin(abs(t - x))); deg = np.degrees; a = c["a"]; ff, bf = a["ff"], a["bf"]; sh, wr = W(Q[B_ + "Arm"]), W(Q[B_ + "Hand"]); d = unit(wr - sh); tr = unit(W(Q["Neck"] - Q["Hips"])); r = c["rel"]
    vert = deg(np.arccos(d[:, 2])); tf, tl = deg(np.arctan2(tr[:, 1], tr[:, 2])), deg(np.arctan2(-tr[:, 0], tr[:, 2])); sp = np.linalg.norm(np.gradient(np.unwrap(np.arctan2(d[:, 1], d[:, 2]))) * FPS); print("M", a["name"], "frames", len(t), "release frame", r, "of", FPS, "fps")
    print("M times ms: take-off %d, flight %d, back foot %d, front foot %d" % (a["run"]["off"] * 1000, (bf["on"] - a["run"]["off"]) * 1000, bf["on"] * 1000, ff["on"] * 1000))
    for x in (a["run"]["off"], -.45, bf["on"], -.23, ff["on"], -.04, 0, .06, .14, .24, .42): j = i(x); print("M %5d ms trunk fwd %4.0f side %3.0f | arm from vertical %4.0f (f %.2f s %.2f u %.2f) elbow %3.0f | free arm u %.2f f %.2f | knees back %3.0f front %3.0f | hips %.2f m, speed %.1f" % (x * 1000, tf[j], tl[j], vert[j], d[j, 1], d[j, 0], d[j, 2], c["arms"]["bow"]["flex"][j], c["arms"]["free"]["dir"][j, 2], c["arms"]["free"]["dir"][j, 1], c["feet"][B_]["knee"][j], c["feet"][F_]["knee"][j], W(Q["Hips"])[j, 2], c["v"][j]))
    o, hv, v0 = ball_path(c); print("M release height %.2f m, ball in hand moves %.1f m/s (forward %.1f), arm turns %.0f deg/s" % (o[r, 2], np.linalg.norm(hv), W(hv)[1], deg(np.arccos(np.clip(dot(d[r - 2], d[r + 2]), -1, 1))) * FPS / 4))
    print("M elbow max from arm level to release", c["arms"]["bow"]["flex"][i(ff["on"]):r + 1].max().round(1))
    for s in (B_, F_):
        f = c["feet"][s]; bl = Q[s + "ToeBase"]; ank = Q[s + "Foot"]; sl = 0
        for p in c["plants"]["B" if s == B_ else "F"]:
            m = (t >= p["on"] + .036) & (t <= min(p["off"], a["end"])); q = bl[m]; sl = max(sl, np.linalg.norm(q[:, :2] - q[:1, :2], axis=1).max() if len(q) else 0)
        print("M %s foot: slide %.1f mm, leg too short %.1f mm, lowest ball joint %.1f mm (rest %.1f), lift added %.0f mm" % (s, sl * 1000, f["miss"][f["on"]].max() * 1000, bl[:, 2].min() * 1000, c["h"][s + "ToeBase"][2] * 1000, f["lift"].max() * 1000))
        acc = np.linalg.norm(np.diff(ank, 2, axis=0), axis=1) * FPS ** 2; print("M   ankle peak acceleration %.0f m/s2 at %.0f ms" % (acc.max(), t[1 + acc.argmax()] * 1000))
    st = c["plants"]["F"]; e = {b: np.degrees(np.linalg.norm(logm(np.swapaxes(c["R"][b][:-1], 1, 2) @ c["R"][b][1:]), axis=1)) * FPS for b in c["R"] if "Hand" not in b or b.endswith("Hand")}; print("M fastest turns deg/s:", sorted(((int(v.max()), k, int(t[v.argmax()] * 1000)) for k, v in e.items()), reverse=True)[:8])

# ------------------------------------------------------------------ Blender part
def opt(k, d=None): return A[A.index(k) + 1] if k in A else d
def scene(c):
    import bpy
    from mathutils import Matrix, Vector
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(os.path.dirname(os.path.dirname(HERE)), "Assets/MODELS/Animations/BowlerModel/CricketBowlerModel.fbx")); sc = bpy.context.scene; sc.render.fps = FPS; arm = bpy.data.objects["Armature"]; tex = os.path.join(os.path.dirname(os.path.dirname(HERE)), "Assets/MODELS/Animations/Textures/CricketBowler/")
    for im in list(bpy.data.images): bpy.data.images.remove(im)
    def mat(name, col, rough=.7, img=None, nrm=None):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled"); b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; nt.links.new(b.outputs[0], o.inputs[0])
        if img: x = nt.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(tex + img); nt.links.new(x.outputs[0], b.inputs["Base Color"])
        if nrm: x = nt.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(tex + nrm); x.image.colorspace_settings.name = "Non-Color"; q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(x.outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
        return m
    sk = (.30, .165, .10); mat("BodyMaterial", sk, .55); mat("SkinMaterial", sk, .55, "SkinDiffuse.png"); mat("EyeMaterial", (.8, .8, .8), .3, "EyeDiffuse.png"); mat("HairMaterial", (.02, .015, .012)); mat("BeardMaterial", (.03, .02, .015)); mat("TeethMaterial", (.8, .78, .7)); mat("FootWearMaterial", (.75, .76, .78), .6, None, "FootWearNormal.png"); mat("OutfitTopMaterial", (.62, .66, .70), .8, None, "OutfitTopNormal.png"); mat("OutfitBottomMaterial", (.030, .036, .050), .85, None, "OutfitBottomNormal.png")
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name not in ("HairS", "BeardS"): o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.modifiers.new("Sub", "SUBSURF").render_levels = 1
    k = c["k"]; arm.scale = (k,) * 3; t, n = c["t"], len(c["t"]); act = bpy.data.actions.new(c["a"]["name"].split()[0] + "_Bowl"); act.use_fake_user = True; arm.animation_data_create(); arm.animation_data.action = act; bn = arm.data.bones; WM = {}
    for b in [q.name for q in bn]:
        par = bn[b].parent; rest = np.array(bn[b].matrix_local); loc = np.array(par.matrix_local.inverted() @ bn[b].matrix_local) if par else rest; base = WM[par.name] @ loc if par else np.tile(rest, (n, 1, 1))
        if b not in c["R"]: WM[b] = base; continue
        M = np.tile(np.eye(4), (n, 1, 1)); M[:, :3, :3] = c["R"][b] @ np.array(bn[b].matrix_local.to_3x3().normalized()); M[:, :3, 3] = c["Q"]["Hips"] / k if b == "Hips" else base[:, :3, 3]; WM[b] = M; q = [Matrix(m).to_quaternion() for m in (np.swapaxes(base[:, :3, :3], 1, 2) @ M[:, :3, :3]).tolist()]
        for i in range(1, n):
            if q[i].dot(q[i - 1]) < 0: q[i].negate()
        rows = [("rotation_quaternion", np.array([tuple(v) for v in q]))] + ([("location", (np.linalg.inv(base) @ np.concatenate((M[:, :3, 3], np.ones((n, 1))), 1)[..., None])[:, :3, 0])] if b == "Hips" else [])
        for path, v in rows:
            for j in range(v.shape[1]): fc = act.fcurve_ensure_for_datablock(arm, f'pose.bones["{b}"].{path}', index=j); fc.keyframe_points.add(n); fc.keyframe_points.foreach_set("co", np.stack((np.arange(n), v[:, j]), 1).ravel().astype(np.float32)); fc.keyframe_points.foreach_set("interpolation", [1] * n); fc.update()
    for q in arm.pose.bones: q.rotation_mode = "QUATERNION"
    for nm, x in (("BackFoot", c["a"]["bf"]["on"]), ("FrontFoot", c["a"]["ff"]["on"]), ("OnBallReleased", 0.)):
        f = int(np.argmin(abs(t - x))); m = act.pose_markers.new(nm); m.frame = f; sc.timeline_markers.new(nm, frame=f)
    act["OnBallReleased"] = c["rel"]; act["fps"] = FPS
    # ball with a stitched seam, held seam-up between two fingers
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=BALL_R); ball = bpy.context.object; ball.name = "Ball"; bpy.ops.object.shade_smooth(); ball.data.materials.append(mat("BallRed", (.42, .015, .012), .35)); sm = mat("Seam", (.85, .80, .68), .7)
    for z in (-.0022, .0022): bpy.ops.mesh.primitive_torus_add(major_radius=BALL_R * .996, minor_radius=.0011, major_segments=64, minor_segments=6, location=(0, 0, z)); q = bpy.context.object; q.data.materials.append(sm); q.parent = ball
    o, hv, v0 = ball_path(c); f, u, p = HR(c["B"], c["h"]); Rb = c["R"][c["B"] + "Hand"] @ np.stack((f, p, np.cross(f, p)), -1); r = c["rel"]; ball.rotation_mode = "QUATERNION"; ax = np.cross(f, p); ax = c["R"][c["B"] + "Hand"][r] @ ax; sgn = -1 if ax @ c["W"](np.array((1., 0, 0))) > 0 else 1; last = None
    for i in range(n):
        R_ = Rb[min(i, r)]; R_ = rotv(ax * sgn * rad(9000) * max(0, t[i])) @ R_; q = Matrix(R_.tolist()).to_quaternion()
        if last and q.dot(last) < 0: q.negate()
        last = q; ball.location = o[i]; ball.rotation_quaternion = q; ball.keyframe_insert("location", frame=i); ball.keyframe_insert("rotation_quaternion", frame=i)
    # ground, pitch, creases, stumps
    W = c["W"]; ffp = next(q for q in c["plants"]["F"] if q["on"] == c["a"]["ff"]["on"]); cr = ffp["f"] - .02; st = .62
    def box(name, s0, s1, f0, f1, z0, z1, m): a_, b_ = W(np.array((s0, f0, z0))), W(np.array((s1, f1, z1))); lo, hi = np.minimum(a_, b_), np.maximum(a_, b_); bpy.ops.mesh.primitive_cube_add(size=1, location=(lo + hi) / 2); q = bpy.context.object; q.name = name; q.scale = np.maximum(hi - lo, 1e-4); q.data.materials.append(m); return q
    gm = mat("Grass", (.075, .16, .035), .95); nt = gm.node_tree; nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 220.; mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = (.055, .125, .025, 1); mx.inputs[7].default_value = (.105, .205, .05, 1); nt.links.new(nz.outputs[0], mx.inputs[0]); nt.links.new(mx.outputs[2], nt.nodes["Principled BSDF"].inputs["Base Color"])
    white = mat("White", (.85, .85, .83)); wood = mat("Wood", (.62, .42, .20), .5); box("Ground", -60, 60, -60, 60, -.05, -.004, gm); box("Pitch", st - 1.52, st + 1.52, cr - 2.6, cr + 21.3, -.04, 0, mat("Pitch", (.44, .34, .21), .95)); box("RunUp", st - 1.9, st + 1.2, cr - 60, cr - 2.6, -.04, -.002, mat("Worn", (.12, .17, .055), .95))
    for fc_, sg in ((cr, -1), (cr + 17.68, 1)):
        box("Pop", st - 1.83, st + 1.83, fc_ - .05 * (sg < 0), fc_ + .05 * (sg > 0), 0, .001, white); box("Bowl", st - 1.32, st + 1.32, fc_ + sg * 1.22 - .025, fc_ + sg * 1.22 + .025, 0, .001, white)
        for x in (-1.32, 1.32): box("Ret", st + x - .025, st + x + .025, fc_ + sg * 0, fc_ + sg * 2.44, 0, .001, white)
        for x in (-.095, 0, .095): v = W(np.array((st + x, fc_ + sg * 1.22, .355))); bpy.ops.mesh.primitive_cylinder_add(radius=.018, depth=.71, location=v); bpy.context.object.data.materials.append(wood); bpy.ops.object.shade_smooth()
        for x in (-.048, .048): v = W(np.array((st + x, fc_ + sg * 1.22, .722))); bpy.ops.mesh.primitive_cylinder_add(radius=.011, depth=.092, location=v, rotation=(0, math.pi / 2, 0)); bpy.context.object.data.materials.append(wood)
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.50, .66, .86, 1); bg.inputs[1].default_value = .75; l = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); l.data.energy = 3.6; l.data.angle = .02; l.data.color = (1, .95, .87); sc.collection.objects.link(l); l.rotation_euler = Vector(-W(np.array((.62, .75, 1.35)))).to_track_quat("-Z", "Y").to_euler()
    sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = int(opt("--samples", "8")); sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.frame_start, sc.frame_end = 0, n - 1
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.sensor_width = 36; return bpy, sc, cam, arm, ball
def shoot(c, bpy, sc, cam, view, i, file, wide=1280, high=720, tag="", zoom=1., aimat=None):
    from mathutils import Vector
    W, t = c["W"], c["t"]; hp = c.setdefault("hip", gauss(W(c["Q"]["Hips"])[:, 1], 60)); f = float(hp[i]); sc.render.resolution_x, sc.render.resolution_y = wide, high
    if view == "side": loc, to, ang = (9.0, f + .35, 1.35), (0, f + .35, 1.22), 2.75 / zoom / 9.0
    elif view == "other": loc, to, ang = (-9.0, f + .35, 1.35), (0, f + .35, 1.22), 2.75 / zoom / 9.0
    elif view == "quarter": loc, to, ang = (5.0, f + 7.4, 1.7), (0, f + .1, 1.15), 2.75 / zoom / 8.9
    else: loc, to, ang = (-.75, 17.0, 1.75), (float(W(c["Q"]["Hips"])[i, 0]) * .8, f, 1.18), 2.75 / zoom / (17.0 - f)
    if aimat is not None: loc, to = aimat; ang = .25
    a_, b_ = Vector(W(np.array(loc, float))), Vector(W(np.array(to, float))); cam.location = a_; cam.rotation_euler = (b_ - a_).to_track_quat("-Z", "Y").to_euler(); cam.data.sensor_fit = "VERTICAL"; cam.data.sensor_height = 24; cam.data.lens = 12 / math.tan(ang / 2); cam.data.clip_end = 200
    if tag:
        x = bpy.data.objects.get("Tag")
        if not x: x = bpy.data.objects.new("Tag", bpy.data.curves.new("Tag", "FONT")); sc.collection.objects.link(x); m = bpy.data.materials.new("Ink"); m.use_nodes = True; m.node_tree.nodes.clear(); e = m.node_tree.nodes.new("ShaderNodeEmission"); m.node_tree.links.new(e.outputs[0], m.node_tree.nodes.new("ShaderNodeOutputMaterial").inputs[0]); x.data.materials.append(m); x.parent = cam; x.visible_shadow = False
        hh = math.tan(ang / 2); x.location = (-hh * wide / high * .96, hh * .88, -1); x.data.size = hh * .085; x.data.body = tag
    sc.frame_set(i); sc.render.image_settings.file_format = "PNG"; sc.render.filepath = file; bpy.ops.render.render(write_still=True)
if __name__ == "__main__":
    c = solve(A[0]); measure(c); ix = lambda x: int(np.argmin(abs(c["t"] - x)))
    if len(A) > 1:
        bpy, sc, cam, arm, ball = scene(c); nm = c["a"]["name"].split()[0]
        if opt("--save"): bpy.ops.wm.save_as_mainfile(filepath=opt("--save"), compress=True)
        if opt("--stills"):
            os.makedirs(opt("--stills"), exist_ok=True)
            for x in [float(q) for q in opt("--at", "-.75,-.545,-.45,-.345,-.23,-.092,-.04,0,.06,.14,.24,.45").split(",")]:
                for v in opt("--views", "side,front").split(","): shoot(c, bpy, sc, cam, v, ix(x), "%s/%s_%s_%+05d.png" % (opt("--stills"), nm, v, round(x * 1000)), int(opt("--w", "560")), 720, "%s %+d ms" % (v, round(x * 1000)), float(opt("--zoom", "1")))
        if opt("--grip"):                                                       # the bowling hand close up from three sides
            o, _, _ = ball_path(c)
            for x in (-.23, 0.):
                for j, q in enumerate(((1.2, .3, .1), (-1.2, .3, .1), (0, 1.25, .1), (0, -1.25, .1))):
                    i = ix(x); g = c["W"](o[i]); cam0 = g + np.array(q); shoot(c, bpy, sc, cam, "raw", i, "%s/%s_grip%d_%+05d.png" % (opt("--grip"), nm, j, round(x * 1000)), 480, 480, "%d ms  %s" % (x * 1000, ("arm side", "other side", "batter", "behind")[j]), 1, (cam0, g))
        if opt("--video"):
            d = opt("--video"); os.makedirs(d, exist_ok=True); s4 = FPS // 30; n = len(c["t"]); L = [("side", i, "Side view") for i in range(0, n, s4)] + [("front", i, "Front view") for i in range(0, n, s4)] + [("side", i, "Side view, quarter speed") for i in range(ix(-.72), ix(.50))]
            import time; t0 = time.time()                                          # --secs N stops after N seconds, the next run goes on with the missing frames
            for j, (v, i, tg) in enumerate(L):
                if os.path.exists("%s/%04d.png" % (d, j)) or time.time() - t0 > float(opt("--secs") or 1e9): continue
                shoot(c, bpy, sc, cam, v, i, "%s/%04d.png" % (d, j), 1280, 720, c["a"]["name"] + "  -  " + tg)
            print("FRAMES", len(L))
