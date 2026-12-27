"""Bowling, second version: real recorded steps (CMU motion capture, mocap/bvh) for the run-up and for the steps after the ball, joined to the written
delivery of motion_kit.solve. Each step is picked so that its speed fits the bowler and its pose fits the step before; cuts are hidden by letting the
difference fade out (inertialisation); then the feet are locked to the ground.
  python bowl_v2.py idris            solve and check
  blender -b --python bowl_v2.py -- idris --model idris --fast --sheet DIR --views side --at ...     (same switches as motion_kit.py)"""
import os, sys, functools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "mocap"))
import numpy as np, motion_kit as mk, bvh
from motion_kit import unit, dot, rad, ss, gauss, turn, rotv, logm, mv, between, HR, FPS
from bowl_styles import ACT
T = lambda M: np.swapaxes(M, -1, -2); AX = np.array(((1., 0, 0), (0, 0, -1.), (0, 1., 0))); UP = np.array((0, 0, 1.))        # CMU (x left, y up, z forward) -> ours (x left, y back, z up)
CORE = ("Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"); SRC = dict(Hips="Hips", Spine="LowerBack", Spine1="Spine", Spine2="Spine1", Neck="Neck1", Head="Head")
LIMB = [s + b for s in ("Left", "Right") for b in ("Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot", "ToeBase")]; BONES = list(CORE) + LIMB
PAR = dict(Spine="Hips", Spine1="Spine", Spine2="Spine1", Neck="Spine2", Head="Neck", **{s + a: (s + b if b not in CORE else b) for s in ("Left", "Right") for a, b in (("Shoulder", "Spine2"), ("Arm", "Shoulder"), ("ForeArm", "Arm"), ("Hand", "ForeArm"), ("UpLeg", "Hips"), ("Leg", "UpLeg"), ("Foot", "Leg"), ("ToeBase", "Foot"))})
MIR = np.diag((-1., 1, 1)); swap = lambda n: n.replace("Left", "#").replace("Right", "Left").replace("#", "Right")

def limbs(h, R, d):
    """Rotations of arms and legs from bone directions, with the same twist rules as the written delivery. d[side] = (thigh, shank, upper arm, forearm)."""
    for side in ("Left", "Right"):
        th, sh, U, Fo = d[side]; k = unit(th + sh); bend = th - k * dot(th, k)[:, None]; face = mv(R["Hips"], np.array((0, -1., 0))) * .5 + mv(R[side + "Foot"], np.array((0, -1., 0))) * .5
        fp = unit(face - k * dot(face, k)[:, None]); bend = bend - fp * np.minimum(0, dot(bend, fp))[:, None]; kn = unit(bend + .05 * fp); kn = unit(kn - k * dot(kn, k)[:, None])
        R[side + "UpLeg"] = turn(h[side + "Leg"] - h[side + "UpLeg"], (0, -1, 0), th, kn); R[side + "Leg"] = turn(h[side + "Foot"] - h[side + "Leg"], (0, -1, 0), sh, kn)
        RC = R["Spine2"]; cu, cf, sx = mv(RC, UP), mv(RC, np.array((0, -1., 0))), mv(RC, np.array((1. if side == "Left" else -1., 0, 0))); di = unit(U + Fo); el, fo = dot(di, cu), dot(di, cf); e = 4 + 26 * ss(-.2, 1., el) - 4 * ss(-.2, -1, el)
        dS = unit(gauss(unit(sx + cu * np.tan(rad(e))[:, None] + cf * np.tan(rad(16 * fo))[:, None]), 14)); R[side + "Shoulder"] = turn((1. if side == "Left" else -1., 0, 0), UP, dS, cu)
        u0, f0, w0 = h[side + "Arm"], h[side + "ForeArm"], h[side + "Hand"]; h0 = np.cross(f0 - u0, w0 - f0); hn = np.cross(U, Fo); fb = np.cross(U, cf + cu * .3); hn = unit(hn + .10 * unit(fb)); hnF = unit(hn - Fo * dot(hn, Fo)[:, None])
        R[side + "Arm"] = turn(f0 - u0, h0, U, unit(hn - U * dot(hn, U)[:, None])); bF = np.cross(hnF, Fo); med = hnF * (1 if side == "Left" else -1); p = bF * np.cos(rad(66)) + med * np.sin(rad(66)); hr = HR(side, h); R[side + "Hand"] = turn(hr[0], hr[2], Fo, p)
        R0 = turn(w0 - f0, h0, Fo, hnF); tw = mv(T(R0) @ R[side + "Hand"], np.array(hr[2])); fr = mk.frame(w0 - f0, hr[2]); ang = np.unwrap(np.arctan2(tw @ fr[:, 2], tw @ fr[:, 1])); R[side + "ForeArm"] = R0 @ rotv(unit(w0 - f0)[None] * (ang * .55)[:, None])
    return R

# ------------------------------------------------------------------ the library of steps
def clean(M, ms=8):
    """Takes single wrong frames out of a recorded rotation (median of five) and smooths it a little."""
    q = np.concatenate((M[:1], M[:1], M, M[-1:], M[-1:])); m = np.median(np.stack([q[i:len(q) - 4 + i] for i in range(5)]), 0); m = gauss(m.reshape(len(m), -1), ms).reshape(-1, 3, 3); u, _, v = np.linalg.svd(m); return u @ v
def trial(nm, h):
    m = bvh.load(nm); g = lambda v: v @ AX.T; R = {b: AX @ (m["G"][s] @ m["G0"][s].T) @ AX.T for b, s in SRC.items()}
    P = {k: g(v) for k, v in m["P"].items()}
    for s in ("Left", "Right"):
        for b in ("Foot", "ToeBase"): R[s + b] = AX @ (m["G"][s + b] @ m["G0"][s + b].T) @ AX.T
    if nm[:4] == "104_":
        for s in ("Left", "Right"): q = AX @ (m["G"][s + "Leg"] @ m["G0"][s + "Leg"].T) @ AX.T; R[s + "Foot"] = mend(R[s + "Foot"], q); R[s + "ToeBase"] = R[s + "Foot"].copy(); P[s + "ToeBase"] = P[s + "Foot"] + mv(R[s + "Foot"] @ R[s + "Foot"][0].T, P[s + "ToeBase"][0] - P[s + "Foot"][0])
    d = {s: tuple(unit(P[s + b] - P[s + a]) for a, b in (("UpLeg", "Leg"), ("Leg", "Foot"), ("Arm", "ForeArm"), ("ForeArm", "Hand"))) for s in ("Left", "Right")}
    leg = np.mean([np.linalg.norm(P[s + "UpLeg"][0] - P[s + "Leg"][0]) + np.linalg.norm(P[s + "Leg"][0] - P[s + "Foot"][0]) for s in ("Left", "Right")]); leg0 = sum(np.linalg.norm(h[a] - h[b]) for a, b in (("LeftUpLeg", "LeftLeg"), ("LeftLeg", "LeftFoot")))
    R = {b: clean(v) for b, v in R.items()}; d = {k: tuple(unit(gauss(x, 8)) for x in v) for k, v in d.items()}; p = P["Hips"] * leg0 / leg; p = gauss(p, 8)
    return dict(name=nm, R=limbs(h, R, d), p=p, n=m["n"], ct=m["ct"], lo=m["lo"])
def mirror(t):
    R = {swap(b): MIR @ v @ MIR for b, v in t["R"].items()}; return dict(name=t["name"] + "m", R=R, p=t["p"] @ MIR, n=t["n"], ct=[(f, "R" if s == "L" else "L") for f, s in t["ct"]], lo=[(f, "R" if s == "L" else "L") for f, s in t["lo"]])
def yawm(a): c, s = np.cos(a), np.sin(a); z = 0 * c; return np.stack((np.stack((c, -s, z), -1), np.stack((s, c, z), -1), np.stack((z, z, z + 1), -1)), -2)
@functools.lru_cache(None)
def _lib(key):
    h = _lib.h; out = []; tr = []
    for f in sorted(os.listdir(bvh.D)):
        if f[:-4] in SKIP: continue
        try: a = trial(f[:-4], h)
        except Exception as e: print("skip", f, e); continue
        tr += [a, mirror(a)]
    for ti, a in enumerate(tr):
        c = a["ct"]
        for i in range(len(c) - 1):
            (f0, s0), (f1, s1) = c[i], c[i + 1]
            if s0 == s1 or not 20 <= f1 - f0 <= 90 or f0 < 3 or f1 > a["n"] - 4: continue
            j0, j1 = (c[i - 1][0] if i else f0), (c[i + 2][0] if i + 2 < len(c) and c[i + 2][0] < a["n"] else f1); D = a["p"][j1] - a["p"][j0]; yaw = np.arctan2(D[0], -D[1]); Y = yawm(-yaw)      # travel becomes -y
            v = np.linalg.norm((a["p"][f1] - a["p"][f0])[:2]) / (f1 - f0) * FPS; turnv = abs(np.arctan2(*(lambda q: (q[0] * D[1] - q[1] * D[0], q @ D[:2]))((a["p"][f1] - a["p"][f0])[:2])))
            if turnv > .22: continue
            lo = [x for x, s in a["lo"] if s == s0 and f0 < x]; out.append(dict(t=ti, a=f0, b=f1, lead=s0, v=v, yaw=yaw, Y=Y, lift=(lo[0] if lo else f0 + int(.55 * (f1 - f0)))))
    pose = ("Hips", "Spine2", "LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftArm", "LeftForeArm", "RightArm", "RightForeArm"); w = np.array((2, 2, 2, 1.5, 2, 1.5, .7, .7, .8, .6, .8, .6))
    def feat(a, f, Y): R0 = np.stack([Y @ a["R"][b][f] for b in pose]); R1 = np.stack([Y @ a["R"][b][min(f + 3, a["n"] - 1)] for b in pose]); return np.concatenate(((R0 * w[:, None, None]).ravel(), ((R1 - R0) * w[:, None, None] * 1.6).ravel()))
    for s in out: a = tr[s["t"]]; s["fa"] = feat(a, s["a"], s["Y"]); s["fb"] = feat(a, s["b"], s["Y"])
    _lib.feat = feat; return tr, out
SKIP = {"09_10", "49_04", "49_05", "75_01", "75_02", "124_01", "124_02", "127_25", "127_26", "143_42", "143_04", "113_07"}
def lib(h): _lib.h = h; return _lib(round(h["Hips"][2], 4))
def pick(S, speeds, lead, k, like=None, f0=None, f1=None, seed=0):
    """Cheapest chain of steps: speeds[i] wanted for step i, alternating feet from `lead`; f0 / f1 = pose the chain must start from / end in."""
    rng = np.random.default_rng(seed); FA = np.stack([s["fa"] for s in S]); FB = np.stack([s["fb"] for s in S]); V = np.array([s["v"] for s in S]) * k; L = np.array([s["lead"] == "L" for s in S]); n = len(S)
    D2 = ((FB ** 2).sum(1)[:, None] + (FA ** 2).sum(1)[None] - 2 * FB @ FA.T); J = np.sqrt(np.maximum(D2, 0)) + .5
    for i in range(n):
        for j in range(n):
            if S[i]["t"] == S[j]["t"] and S[i]["b"] == S[j]["a"]: J[i, j] = 0
    st = rng.uniform(0, .5, n) + (0 if like is None else np.array([0 if any(q in S[i]["nm"] for q in like) else 1.1 for i in range(n)])); cost = None; back = []
    for q, v in enumerate(speeds):
        own = 26 * np.abs(np.log(V / v)) ** 1.5 + st + np.where(L == ((lead == "L") == (q % 2 == 0)), 0, 1e6)
        if cost is None: cost = own + (0 if f0 is None else np.linalg.norm(FA - f0, axis=1) * 1.); back.append(None)
        else: M = cost[:, None] + J; b = M.argmin(0); cost = M[b, np.arange(n)] + own; back.append(b)
    if f1 is not None: cost = cost + np.linalg.norm(FB - f1, axis=1)
    i = int(cost.argmin()); out = [i]
    for b in back[:0:-1]: i = int(b[i]); out.append(i)
    return [S[i] for i in out[::-1]], float(cost.min())

# ------------------------------------------------------------------ joining
def mend(R, par):
    """Subject 104: the foot turns over in the air (a fault in the recording). Those frames are filled in from the good ones on either side."""
    n = len(R); w = np.degrees(np.linalg.norm(logm(R[1:] @ T(R[:-1])), axis=1)); lo = T(par) @ R; bad = np.degrees(np.linalg.norm(logm(lo), axis=1)) > 62; bad[1:] |= w > 13; bad[:-1] |= w > 13
    bad = np.max([np.roll(bad, q) for q in range(-4, 5)], 0).astype(bool); i = np.flatnonzero(bad)
    if not len(i): return R
    if len(i) > n - 12: return None
    for g in np.split(i, np.flatnonzero(np.diff(i) > 6) + 1):
        a, b = g[0] - 1, g[-1] + 1
        if a < 0: lo[:b] = lo[b]
        elif b >= n: lo[a:] = lo[a]
        else: u = np.arange(1, b - a) / (b - a); u = u * u * (3 - 2 * u); lo[a + 1:b] = rotv(logm(lo[b] @ lo[a].T) * u[:, None]) @ lo[a]
    return par @ lo
def untwist(R, ax, t):
    """An arm that passes through dead straight can turn over along its own length in one frame. The turn is spread over a quarter of a second (never near release)."""
    r = logm(R[1:] @ T(R[:-1])); d = mv(R[1:], np.asarray(unit(ax))); an = np.linalg.norm(r, axis=1); tw = 2 * np.arctan2(np.sin(an / 2) * dot(r, d) / np.maximum(an, 1e-9), np.cos(an / 2)); q = np.concatenate((tw[:1].repeat(6), tw, tw[-1:].repeat(6))); tw = tw - np.median(np.stack([q[k:len(q) - 12 + k] for k in range(13)]), 0)
    for i in np.flatnonzero((abs(tw) > .09) & ((t[1:] < -.20) | (t[1:] > .30))):
        n = len(R); q = np.arange(n) - i - .5; u = np.clip(q / 30 + .5, 0, 1); u = u ** 3 * (10 - 15 * u + 6 * u * u); off = tw[i] * (u - (q > 0)); R = rotv(mv(R, np.asarray(unit(ax))) * off[:, None]) @ R
    return R
def local(R): return {b: (R[b] if b not in PAR else T(R[PAR[b]]) @ R[b]) for b in BONES}
def glob(L):
    R = {}
    for b in BONES: R[b] = L[b] if b not in PAR else R[PAR[b]] @ L[b]
    return R
def fade(w0, v0, n, half):
    """offset that starts at w0 with speed v0 (per second) and dies away smoothly"""
    y = 1.678 / half; t = (np.arange(n) / FPS)[:, None]; return (w0 + (v0 + y * w0) * t) * np.exp(-y * t)
HALF = dict(Hips=.10, Spine=.10, Spine1=.10, Spine2=.10, Neck=.10, Head=.10)
def join(A, B, half=1.):
    """A and B: dict(L=local rotations, z / s = hip height and sideways place, f = forward place). B goes on after the last frame of A."""
    n = len(B["p"]); L = {}
    for b in BONES:
        a, q = A["L"][b], B["L"][b]; w0 = logm(a[-1] @ q[0].T); wa = logm(a[-1] @ a[-2].T) * FPS; wb = logm(q[min(1, n - 1)] @ q[0].T) * FPS; dv = wa - wb; dv *= min(1, 15 / max(1e-6, np.linalg.norm(dv))); o = fade(w0, dv, n, HALF.get(b, .075) * half); L[b] = np.concatenate((a, (rotv(o) @ q)[1:]))
    p = B["p"].copy(); va = (A["p"][-1] - A["p"][-3]) / 2 * FPS; vb = (p[2] - p[0]) / 2 * FPS; o = A["p"][-1] - p[0]; keep = np.array((1., 1, 0)); p = p + o * keep; e = fade(o * (1 - keep), (va - vb) * np.array((.95, .95, 1)), n, .11 * half); return dict(L=L, p=np.concatenate((A["p"], (p + e)[1:])))
def chain(tr, steps, speeds, k, cap=.13):
    """The picked steps in a row, travelling along -y. Returns the motion, contacts [(on, off, side)] in frames, and the frame each step starts."""
    out = None; ct = []; on = []
    i = 0
    while i < len(steps):
        j = i
        while j + 1 < len(steps) and steps[j + 1]["t"] == steps[j]["t"] and steps[j + 1]["a"] == steps[j]["b"]: j += 1
        a = tr[steps[i]["t"]]; f0 = steps[i]["a"]; f1 = steps[j]["b"]; idx = []; base = 0 if out is None else len(out["p"]) - 1; yaw = []
        for q in range(i, j + 1):
            s = steps[q]; w = np.clip(speeds[q] / (s["v"] * k), 1 - cap, 1 + cap); m = max(8, int(round((s["b"] - s["a"]) / w))); on.append(base + len(idx)); ct.append((base + len(idx), base + len(idx) + int(round((s["lift"] - s["a"]) / w)), s["lead"])); idx += list(np.linspace(s["a"], s["b"], m, endpoint=False)); yaw += [s["yaw"]] * m
        idx.append(float(f1)); yaw.append(yaw[-1]); idx = np.array(idx); lo = np.clip(idx.astype(int), 0, a["n"] - 2); fr = idx - lo; yaw = gauss(np.unwrap(yaw), 60); Y = yawm(-yaw)
        R = {b: between(a["R"][b][lo], a["R"][b][lo + 1], fr[:, None]) for b in BONES}; R = {b: Y @ v for b, v in R.items()}; p = a["p"][lo] * (1 - fr[:, None]) + a["p"][lo + 1] * fr[:, None]; dp = mv(Y[:-1], np.diff(p, axis=0)) * k; z = p[:, 2:] * k; p = np.concatenate((np.zeros((1, 3)), np.cumsum(dp, 0))); p[:, 2:] = z
        p[:, 0] -= (p[:, 0] - gauss(p[:, 0], 5)) * 0
        seg = dict(L=local(R), p=p); out = seg if out is None else join(out, seg); i = j + 1
    return out, ct, on
def fk(h, R, hips):
    Q = {"Hips": hips}
    for b in BONES[1:]: Q[b] = Q[PAR[b]] + mv(R[PAR[b]], h[b] - h[PAR[b]])
    return Q
STYLE = {}                                                                        # filled by bowl_v2_styles.py
try: from bowl_v2_styles import STYLE
except ImportError: pass

def solve(who, verbose=True):
    c = mk.solve(who); a = c["a"]; h = c["h"]; W = c["W"]; B, F = c["B"], c["F"]; sty = STYLE.get(who, {}); tr, S = lib(h)
    for s in S: s["nm"] = tr[s["t"]]["name"]
    t = c["t"]; tj = a["run"]["last"]; j0 = int(np.argmin(abs(t - tj))); after = a["after"]; ka = sty.get("after_from", 1); te = after[ka][0]; j1 = int(np.argmin(abs(t - te))); lead_e = (B, F)[ka % 2][0]
    au = dict(L=local({b: v[j0:j1 + 1] for b, v in c["R"].items()}), p=c["Q"]["Hips"][j0:j1 + 1].copy()); feat = _lib.feat; full = dict(R={b: c["R"][b] for b in BONES}, n=len(t)); I = np.eye(3)
    for sd in ("Left", "Right"):
        if "calm" in sty:                                                         # a stretch where the written arm moves too suddenly
            x0, x1, ms = sty["calm"]; w = np.clip(np.minimum((t - x0) / .08, (x1 - t) / .08), 0, 1); w = w * w * (3 - 2 * w)
            for b in ("Shoulder", "Arm", "ForeArm", "Hand"): M = c["R"][sd + b]; c["R"][sd + b] = between(M, clean(M, ms), w[:, None])
        for b, e in (("Arm", "ForeArm"), ("ForeArm", "Hand"), ("Hand", None)): c["R"][sd + b] = untwist(c["R"][sd + b], h[sd + (e or "Hand")] - h[sd + (b if e else "ForeArm")], t)
    au["L"] = local({b: v[j0:j1 + 1] for b, v in c["R"].items()})
    # ---- run-up: the last picked step ends as the front foot lands before the jump
    vs = list(sty.get("vs", a["run"]["vs"]))[::-1]; lead = (F if len(vs) % 2 == 0 else B)[0]; st, cost = pick(S, vs, lead, 1., sty.get("run"), f1=feat(full, j0, I), seed=sum(map(ord, who)))
    run, ct, on = chain(tr, st, vs, 1.)
    # ---- the steps after the ball, slowing down to a walk
    dn = list(sty.get("down", [float(np.interp(x[0] + .12, t, c["v"])) for x in after[ka:] if x[0] < 2.9])); sa, cost2 = pick(S, dn, lead_e, 1., sty.get("stop"), f0=feat(full, j1, I), seed=7 + sum(map(ord, who))); end, ct2, on2 = chain(tr, sa, dn, 1.)
    if verbose: print("V run-up", " ".join("%s:%d@%.1f>%.1f" % (tr[s["t"]]["name"], s["a"], s["v"], v) for s, v in zip(st, vs)), "cost %.1f" % cost); print("V after ", " ".join("%s:%d@%.1f>%.1f" % (tr[s["t"]]["name"], s["a"], s["v"], v) for s, v in zip(sa, dn)), "cost %.1f" % cost2)
    n0 = len(run["p"]) - 1; m = join(run, au, sty.get("half", 1.1)); n1 = len(m["p"]) - 1
    side_v = (au["p"][-1] - au["p"][-7])[0] / (au["p"][-1] - au["p"][-7])[1]; dr = np.arctan(side_v) * np.exp(-np.arange(len(end["p"])) / FPS / .9); Y = yawm(-dr * 1.); end["p"] = np.concatenate((end["p"][:1], end["p"][:1] + np.cumsum(mv(Y[:-1], np.diff(end["p"], axis=0)), 0))); end["L"]["Hips"] = Y @ end["L"]["Hips"]
    for b in ("Spine", "Spine1", "Spine2", "Hips"): HALF[b] = .22
    m = join(m, end, 1.); 
    for b in ("Spine", "Spine1", "Spine2", "Hips"): HALF[b] = .10
    n = len(m["p"]); tn = tj + (np.arange(n) - n0) / FPS; Rn = glob(m["L"]); hips = m["p"]
    # ---- put the delivery back on its own marks: the hips of the written part keep their place
    hips[:, :2] += (c["Q"]["Hips"][j0 + 60] - hips[n0 + 60])[:2]
    # ---- feet: contacts of all three parts
    P = [(x, min(y, n - 1), {"L": "Left", "R": "Right"}[s], None) for x, y, s in ct]
    for tag, sd in (("B", B), ("F", F)):
        for p in c["plants"][tag]:
            if tj - .01 <= p["on"] < te - .01: P.append((n0 + int(round((p["on"] - tj) * FPS)), n0 + int(round((p["off"] - tj) * FPS)), sd, p))
    P += [(n1 + x, min(n1 + y, n - 1), {"L": "Left", "R": "Right"}[s], None) for x, y, s in ct2]
    last = {}
    for x, y, s in ct2: last[s] = max(last.get(s, 0), y)
    P.sort(key=lambda q: q[0]); feet = {}; rest = h["LeftToeBase"][2]; Q = fk(h, Rn, hips)
    # height first: the ball of a planted foot is on the ground
    want = np.zeros(n); wt = np.zeros(n)
    for x, y, sd, p in P:
        q = np.arange(x + 4, max(x + 5, y - 3)); q = q[q < n]; want[q] += rest - Q[sd + "ToeBase"][q, 2]; wt[q] += 1
    g = wt > 0; dz = np.interp(np.arange(n), np.flatnonzero(g), (want[g] / wt[g])); mask = np.zeros(n); mask[n0 + 8:n1 - 8] = 1; dz = gauss(dz, 45) * (1 - gauss(mask, 50)); hips = hips + UP * dz[:, None]; w = (1 - gauss(mask, 40))[:, None]; hips = hips * (1 - w) + gauss(hips, 20) * w; Q = fk(h, Rn, hips)
    for sd in ("Left", "Right"):
        L = [p for p in P if p[2] == sd]; tb = Q[sd + "ToeBase"]; cor = np.zeros((n, 3)); keys = []; on_ = np.zeros(n, bool)
        for x, y, _, p in L:
            y = min(y, n - 1); x = min(x, n - 2); on_[x:y + 1] = True; q0, q1 = min(x + 5, y), max(min(x + 5, y), y - 2); mid = tb[q0:q1 + 1].mean(0); mid[2] = rest
            if p is not None: mid[:2] = c["Q"][sd + "ToeBase"][int(np.argmin(abs(t - (p["on"] + p["off"]) / 2))), :2]; mid[:2] = mid[:2]
            keys.append((x, y, mid))
        for x, y, mid in keys: q = np.arange(x, y + 1); r_ = np.minimum(1, (q - x + 1) / 5.); tgt = np.tile(mid, (len(q), 1)); cor[q] = tgt - tb[q]; cor[q, 2] = np.where(q - x < 5, np.maximum(rest * 1. - tb[q, 2], cor[q, 2] * r_), cor[q, 2])
        fr = np.flatnonzero(~on_); kn = np.flatnonzero(on_)                              # between the plants the correction glides from one to the next
        tk = np.concatenate(([0], *[[x, y] for x, y, _ in keys], [n - 1])); 
        for (x0, y0, _), (x1, y1, _) in zip(keys[:-1], keys[1:]):
            if x1 <= y0 + 1: continue
            q = np.arange(y0 + 1, x1); u = (q - y0) / (x1 - y0); u = (u * u * (3 - 2 * u))[:, None]; cor[q] = cor[y0] * (1 - u) + cor[x1] * u
        if keys: cor[:keys[0][0]] = cor[keys[0][0]]; cor[keys[-1][1]:] = cor[keys[-1][1]]
        cor = gauss(cor, 11)
        feet[sd] = dict(ank=Q[sd + "Foot"] + cor, on=on_, cor=cor, keys=keys)
    # hips come down where a planted leg would be too short
    l1, l2 = np.linalg.norm(h["LeftLeg"] - h["LeftUpLeg"]), np.linalg.norm(h["LeftFoot"] - h["LeftLeg"]); top = (l1 + l2) * .996
    for _ in range(4):
        need = np.zeros(n)
        for sd in ("Left", "Right"): hj = hips + mv(Rn["Hips"], h[sd + "UpLeg"] - h["Hips"]); d = feet[sd]["ank"] - hj; hz = np.hypot(d[:, 0], d[:, 1]); lim = feet[sd]["ank"][:, 2] + np.sqrt(np.maximum(top ** 2 - hz ** 2, .04)); need = np.maximum(need, np.where(feet[sd]["on"], hj[:, 2] - lim, 0))
        if need.max() < 2e-4: break
        dil = np.max([np.roll(need, q) for q in range(-10, 11)], 0); hips = hips - UP * gauss(dil, 34)[:, None]
    for sd in ("Left", "Right"):
        f = feet[sd]; hj = hips + mv(Rn["Hips"], h[sd + "UpLeg"] - h["Hips"]); ank = f["ank"].copy(); RF, RT = Rn[sd + "Foot"], Rn[sd + "ToeBase"]
        fr_ = np.minimum((ank + mv(RF, h[sd + "ToeBase"] - h[sd + "Foot"]))[:, 2] - rest, (ank + mv(RF, np.array((0, .06, -h[sd + "Foot"][2])) * 1.))[:, 2]); tip = (ank + mv(RF, h[sd + "ToeBase"] - h[sd + "Foot"]) + mv(RT, h[sd + "Toe_End"] - h[sd + "ToeBase"]))[:, 2] - h[sd + "Toe_End"][2]; lift = np.where(f["on"], 0, np.maximum(0, -np.minimum(fr_, tip))); lift = gauss(np.max([np.roll(lift, q) for q in range(-5, 6)], 0), 14) * np.clip(gauss((~f["on"]).astype(float), 22) * 1.6 - .6, 0, 1); ank[:, 2] += lift
        d = ank - hj; Ln = np.linalg.norm(d, axis=1); mx = (l1 + l2) * .9985; Lc = np.clip(Ln, abs(l1 - l2) + .02, mx); f["miss"] = np.maximum(0, Ln - Lc); dn_ = unit(d); th, sh = mv(Rn[sd + "UpLeg"], h[sd + "Leg"] - h[sd + "UpLeg"]), mv(Rn[sd + "Leg"], h[sd + "Foot"] - h[sd + "Leg"]); k0 = unit(th) - unit(sh); face = mv(Rn["Hips"], np.array((0, -1., 0))) * .5 + mv(RF, np.array((0, -1., 0))) * .5; kn = unit(k0 + .05 * face); kn = unit(gauss(unit(kn - dn_ * dot(kn, dn_)[:, None]), 16)); kn = unit(kn - dn_ * dot(kn, dn_)[:, None])
        ca = np.clip((l1 ** 2 + Lc ** 2 - l2 ** 2) / (2 * l1 * Lc), -1, 1); knee = hj + dn_ * (l1 * ca)[:, None] + kn * (l1 * np.sqrt(1 - ca ** 2))[:, None]; ank2 = hj + dn_ * Lc[:, None]; Rn[sd + "UpLeg"] = turn(h[sd + "Leg"] - h[sd + "UpLeg"], (0, -1, 0), knee - hj, kn); Rn[sd + "Leg"] = turn(h[sd + "Foot"] - h[sd + "Leg"], (0, -1, 0), ank2 - knee, kn); f["knee"] = np.degrees(np.arccos(np.clip(dot(unit(knee - hj), unit(ank2 - knee)), -1, 1)))
    # ---- hands stay outside the shirt: the whole arm swings away from the trunk where it would go in
    k = c["k"]
    for sd in ("Left", "Right"):
        for _ in range(9):
            Q = fk(h, Rn, hips); C1 = T(Rn["Spine1"]); need = np.zeros(n); nrm = np.zeros((n, 3)); nrm[:, 2] = 1e-9; best = np.full(n, 9.)
            for tipd in (0., .09):
                pt = Q[sd + "Hand"] + mv(Rn[sd + "Hand"], HR(sd, h)[0] * tipd * k)
                for b0, b1, rx, ry in (("Hips", "Spine1", .175, .125), ("Spine1", "Neck", .175, .130)):
                    ax = Q[b1] - Q[b0]; L_ = np.linalg.norm(ax, axis=1); z = dot(pt - Q[b0], unit(ax)); q = mv(C1, pt - Q[b0] - unit(ax) * np.clip(z, 0, L_)[:, None]); r2 = np.array((rx, ry, .12)) * k * 1.11; e_ = np.sqrt(((q / r2) ** 2).sum(1)); m_ = e_ < best; best = np.where(m_, e_, best); g_ = unit(q / r2 ** 2); nrm = np.where(m_[:, None], mv(Rn["Spine1"], g_), nrm); need = np.where(m_, np.maximum(0, 1 - e_) * np.linalg.norm(q, axis=1) / np.maximum(e_, .2), need)
            if need.max() < .002: break
            nd = gauss(np.max([np.roll(need, q) for q in range(-14, 15)], 0), 40); arm_ = Q[sd + "Hand"] - Q[sd + "Arm"]; v_ = np.cross(arm_, unit(gauss(nrm * (need[:, None] + 1e-6), 60))); v_ = v_ / np.maximum(1e-6, dot(arm_, arm_))[:, None] * nd[:, None]; v_ = gauss(v_, 25); dR = rotv(v_)
            for b in ("Arm", "ForeArm", "Hand"): Rn[sd + b] = dR @ Rn[sd + b]
    # ---- fingers and the rest keep their written pose inside the hand
    ia = np.clip(np.round((np.clip(tn, t[0], t[-1]) - t[0]) * FPS).astype(int), 0, len(t) - 1)
    for b, v in c["R"].items():
        if b in BONES: continue
        par = next((s + "Hand" for s in ("Left", "Right") if b.startswith(s + "Hand")), "Head"); Rn[b] = Rn[par] @ (T(c["R"][par]) @ v)[ia]
    Q = fk(h, Rn, hips); out = dict(c, t=tn, R=Rn, Q=Q, feet=feet, rel=int(np.argmin(abs(tn))), contacts=P, n0=n0, n1=n1); out["hip"] = gauss(W(Q["Hips"])[:, 1], 60); return out

def check(c):
    t, Q, R, h = c["t"], c["Q"], c["R"], c["h"]; bad = []; ok = lambda n, v, g: (print("C %-36s %s %s" % (n, v, "ok" if g else "<<< FAIL")), None if g else bad.append(n)); hp = Q["Hips"]; v = gauss(np.linalg.norm(np.gradient(hp[:, :2], axis=0), axis=1) * FPS, 60)
    ok("length s, release s", (round(float(t[-1] - t[0]), 2), round(float(-t[0]), 2)), t[-1] - t[0] < 9); ok("speed each .4 s", [round(float(x), 1) for x in v[::48]], True)
    for sd in ("Left", "Right"):
        sl = 0; hi = 0
        for x, y, s, p in c["contacts"]:
            if s != sd or y - x < 9: continue
            q = Q[sd + "ToeBase"][x + 6:y - 1]
            if len(q): sl = max(sl, float(np.linalg.norm(q[:, :2] - q.mean(0)[:2], axis=1).max())); hi = max(hi, float(abs(q[:, 2] - h[sd + "ToeBase"][2]).max()))
        ok(sd + " foot slide / height mm", (round(sl * 1000, 1), round(hi * 1000, 1)), sl < .012 and hi < .012); ok(sd + " deepest toe mm", round(float((Q[sd + "ToeBase"][:, 2] - h[sd + "ToeBase"][2]).min() * 1000), 1), Q[sd + "ToeBase"][:, 2].min() > h[sd + "ToeBase"][2] - .012)
        k = c["feet"][sd]["knee"]; ok(sd + " knee range", (round(float(k.min())), round(float(k.max()))), k.max() < 150)
    for b in ("Hips", "Spine2", "Head", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm"):
        w = logm(R[b][1:] @ T(R[b][:-1])) * FPS; ac = np.linalg.norm(np.diff(w, axis=0), axis=1) * FPS; i = int(ac.argmax()); lim = 700 if b in ("Hips", "Spine2", "Head") else 3200; out = (t[1:-1] < c["a"]["bf"]["on"]) | (t[1:-1] > .3); j = int(np.where(out, ac, 0).argmax()); ok(b + " jerkiest rad/s2, ms", (int(ac[j]), int(t[j] * 1000), "delivery", int(ac[i]), int(t[i] * 1000)), ac[j] < lim)
    print("C RESULT", "PASS" if not bad else "FAIL: " + ", ".join(bad)); return not bad
if __name__ == "__main__":
    A = mk.A; c = solve(A[0]); good = check(c)
    if "--export" in A:
        if not good: sys.exit("check failed: nothing exported")
        mk.export(c, A[0])
    elif len(A) > 1: mk.play(c, A)
