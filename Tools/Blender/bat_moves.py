"""Batsman moves without a shot, bat in the right hand only: Run, Turn, Dive, Celebrate (and the timing of Tap_Guard). Used by build_batting.py.
Cricket space: +x off side, +y up, +z towards the bowler; seconds. Arms are written in the chest's own axes (outward, forward, up).
Run is one loop of two steps; Turn, Dive start in its first pose (left foot landing). Turn ends in that pose too, facing the other way."""
import sys
import numpy as np
import motion_kit as K
MOVES = ("Run", "Turn", "Dive", "Celebrate"); V = 4.6; CY = .60; ST = .165; LAND = .33
TAP_GUARD = dict(D=2.3, taps=((.18, .46, .62, .105), (.72, .96, 1.11, .095), (1.30, 1.50, 1.63, .050)))
RUNSW = [(.14, -.60, .34, 72), (.36, -.45, .53, 98), (.60, .10, .43, 62), (.82, .47, .27, 12)]          # share of the swing, ankle from the hips, height, heel up
ARM_F, ARM_B = ((.10, .52, -.85), 92, (-.35, .85, .40)), ((.24, -.52, -.82), 78, (-.15, .85, .50))
def build(g, name):
    N = type("N", (), g); S = N.SIDES; HZ = float(N.NH["Hips"][2]); F = N.FPS; key = lambda k, t, s=1.2: N.gauss(K.pchip(*zip(*k), t), s)
    ph = 2 * np.pi / CY; sg = dict(Left=1, Right=-1); L0 = [(0, ST, LAND)]
    B = dict(px=[(0, 0), (9, 0)], pside=[(0, 0), (9, 0)], cside=[(0, 0), (9, 0)]); H = dict(yaw=[(0, 0), (9, 0)], pit=[(0, 4), (9, 4)]); extra = {}; sw = {s: {} for s in S}; end_dir = 1
    if name == "Run":
        T = np.arange(round(3 * CY * F) + 1) / F; pz = V * T; cs = np.cos(ph * T)
        b = dict(px=.012 * np.sin(ph * T), py=HZ - .075 - .028 * np.cos(2 * ph * (T - .085)), pz=pz, pyaw=9 * cs, plean=13 + 1.5 * np.cos(2 * ph * T), pside=3 * np.sin(ph * T), cyaw=-13 * np.cos(ph * (T - .02)), clean=17 + 1.5 * np.cos(2 * ph * (T - .03)), cside=-2 * np.sin(ph * T))
        P = {s: [(k * CY + o, k * CY + o + ST, x, None, 0, -9, 50) for k in range(-1, 5)] for s, o, x in (("Left", 0, -.075), ("Right", CY / 2, .075))}
        A = {s: [(k * CY / 2, *((ARM_B if (k % 2 == 0) == (s == "Left") else ARM_F))) for k in range(-1, 8)] for s in S}; hand = {s: [(0, (14 if s == "Right" else 6), (28 if s == "Right" else 8)), (9, (14 if s == "Right" else 6), (28 if s == "Right" else 8))] for s in S}
    if name in ("Turn", "Dive", "Celebrate"):
        T = np.arange(round(dict(Turn=1.25, Dive=2.0, Celebrate=3.2)[name] * F) + 1) / F; r0 = dict(py=HZ - .075 - .028 * np.cos(2 * ph * .085), pyaw=9, plean=14.5, cyaw=-13, clean=18)
        A0 = dict(Left=(0, *ARM_B), Right=(0, *ARM_F))
    if name == "Turn":
        v = [(0, V), (.12, 4.3), (.33, 2.5), (.50, .35), (.56, -.05), (.72, -1.6), (.95, -3.3), (1.25, -V)]
        k = dict(px=[(0, 0), (.5, -.04), (1.25, 0)], py=[(0, r0["py"]), (.16, HZ - .10), (.36, HZ - .24), (.50, HZ - .325), (.70, HZ - .28), (.95, HZ - .12), (1.10, HZ - .05), (1.25, r0["py"])],
            pyaw=[(0, 9), (.14, -8), (.34, -62), (.50, -84), (.62, -98), (.80, -142), (.98, -172), (1.25, -171)], plean=[(0, 14.5), (.33, 22), (.50, 30), (.70, 32), (.95, 24), (1.25, 14.5)], pside=[(0, 0), (.30, -9), (.50, -20), (.68, -4), (.85, 8), (1.25, 0)],
            cyaw=[(0, -13), (.16, -18), (.34, -46), (.50, -66), (.62, -84), (.78, -136), (.95, -178), (1.10, -186), (1.25, -193)], clean=[(0, 18), (.33, 32), (.50, 42), (.70, 40), (.95, 28), (1.25, 18)], cside=[(0, 0), (.28, -18), (.50, -52), (.64, -28), (.85, 6), (1.25, 0)])
        P = dict(Left=[(0, ST, -.075, LAND, 0, -9, 50), (.45, .985, .02, 1.02, -100, 8, 52), (1.25, 9, .075, None, -180, -9, 50)], Right=[(.33, .70, .04, 1.80, -72, -8, 58), (.95, 1.12, -.075, None, -180, -6, 50), (1.25 + CY / 2, 9, -.075, None, -180, -9, 50)])
        sw = dict(Left={0: [(.24, -.07, .50, .30, 62), (.35, -.03, .80, .27, 34)]}, Right={-1: "run", 0: [(.80, -.02, 1.55, .30, 72), (.87, -.06, 1.02, .34, 38)]}); end_dir = -1
        A = dict(Left=[A0["Left"], (.20, (.30, .40, -.86), 70, (-.3, .85, .4)), (.42, (.72, -.30, -.62), 58, (.0, .9, .4)), (.56, (.74, -.42, -.52), 62, (.0, .9, .4)), (.76, (.25, .50, -.83), 92, (-.3, .85, .4)), (.95, (.10, .52, -.85), 92, (-.35, .85, .4)), (1.25, *ARM_B)],
            Right=[A0["Right"], (.20, (.42, .52, -.74), 60, (-.3, .6, .7)), (.38, (.82, .36, -.44), 24, (-.2, .4, .9)), (.50, (.86, .30, -.52), 10, (-.2, .4, .9)), (.58, (.88, .28, -.38), 16, (-.2, .4, .9)), (.76, (.40, .30, -.86), 72, (-.3, .8, .5)), (.95, *ARM_B), (1.25, *ARM_F)])
        hand = dict(Left=[(0, 6, 8), (9, 6, 8)], Right=[(0, 14, 28), (.20, 30, 10), (.42, 58, -12), (.56, 58, -12), (.80, 22, 20), (1.0, 14, 28), (9, 14, 28)]); H = dict(yaw=[(0, 0), (.2, -8), (.45, -40), (.60, -110), (.80, -170), (1.25, -180)], pit=[(0, 4), (.30, 24), (.48, 26), (.70, 10), (1.25, 4)])
    if name == "Dive":
        v = [(0, V), (.30, 4.7), (.50, 5.0), (.78, 4.5), (.84, 3.9), (1.05, 1.7), (1.25, .45), (1.42, 0), (2.0, 0)]
        k = dict(px=[(0, 0), (2, 0)], py=[(0, r0["py"]), (.16, HZ - .10), (.32, HZ - .20), (.42, HZ - .27), (.52, HZ - .27), (.64, HZ - .42), (.76, .27), (.84, .195), (.96, .188), (1.4, .186), (2, .186)], pyaw=[(0, 9), (.30, -9), (.6, 0), (2, 0)], plean=[(0, 14.5), (.18, 18), (.32, 32), (.46, 56), (.60, 78), (.76, 92), (.90, 94), (1.3, 91), (2, 90)], pside=[(0, 0), (2, 0)],
            cyaw=[(0, -13), (.30, 10), (.55, -8), (.8, -4), (2, -3)], clean=[(0, 18), (.18, 24), (.32, 40), (.46, 58), (.60, 72), (.76, 82), (.90, 80), (1.3, 80), (1.7, 79), (2, 78)], cside=[(0, 0), (2, 0)])
        P = dict(Left=[(0, ST, -.075, LAND, 0, -9, 50)], Right=[(.30, .52, .06, None, 0, -8, 62)]); sw = dict(Right={-1: "run"})
        tail = lambda x, d, h_: [(.70 + d, x, -.74, .44 + h_, 128), (.84 + d, x, -.82, .27 + h_, 146), (.98 + d, x, -.91, .17, 158), (1.15 + d, x, -.93, .165, 160), (2.0, x, -.93, .165, 160)]
        extra = dict(Left=[(.24, -.08, -.60, .36, 72), (.36, -.08, -.54, .60, 96), (.52, -.09, -.60, .72, 108)] + tail(-.12, 0, .10), Right=[(.60, .08, -.70, .46, 98)] + tail(.13, .02, 0))
        A = dict(Left=[A0["Left"], (.24, *ARM_F), (.44, (.30, .72, .20), 78, (-.3, .3, .9)), (.62, (.30, .62, .72), 52, (-.4, -.4, .8)), (.80, (.40, .42, .82), 40, (-.5, -.5, .6)), (1.1, (.46, .36, .82), 50, (-.6, -.5, .5)), (2, (.46, .40, .80), 58, (-.6, -.5, .5))],
            Right=[A0["Right"], (.24, *ARM_B), (.44, (.24, .80, -.10), 60, (-.3, .4, .9)), (.62, (.16, .58, .80), 46, (-.7, -.2, .6)), (.80, (.10, .34, .93), 56, (-.95, -.1, .1)), (1.1, (.08, .30, .95), 60, (-.95, -.1, .1)), (2, (.09, .32, .94), 62, (-.95, -.1, .1))])
        hand = dict(Left=[(0, 6, 8), (.5, 20, 10), (.8, 60, 18), (9, 60, 12)], Right=[(0, 14, 28), (.44, 40, 10), (.66, 84, 0), (9, 84, 0)]); H = dict(yaw=[(0, 0), (2, 0)], pit=[(0, 4), (.35, 14), (.62, 26), (.84, 44), (1.05, 40), (1.5, 30), (2, 24)])
    if name == "Celebrate":
        v = [(0, 0), (3.2, 0)]; k = dict(px=[(0, -.02), (.5, -.03), (1.4, .02), (2.2, -.02), (3.2, 0)], py=[(0, HZ - .030), (.30, HZ - .085), (.62, HZ + .030), (.86, HZ + .012), (1.05, HZ - .018), (2.4, HZ - .020), (3.2, HZ - .025)], pyaw=[(0, 42), (.4, 40), (.8, 24), (1.5, 10), (2.3, 30), (3.2, 34)], plean=[(0, 4), (.32, 13), (.68, -2), (1.2, 0), (3.2, 3)], pside=[(0, 0), (.7, -2), (1.5, 2), (2.3, -2), (3.2, 0)],
            cyaw=[(0, 40), (.36, 48), (.78, 8), (1.5, -20), (2.3, 34), (3.2, 36)], clean=[(0, 6), (.36, 22), (.74, -9), (1.3, -6), (2.4, -4), (3.2, 5)], cside=[(0, 0), (.4, -4), (.8, 6), (1.5, 4), (2.3, 2), (3.2, 0)])
        P = dict(Left=[(-1, 9, -.02, .17, 40, 0, 0)], Right=[(-1, 9, .03, -.17, 74, 0, 0)]); extra = dict(heel=[(0, 0), (.36, 0), (.62, 26), (.80, 20), (1.02, 0), (3.3, 0)])
        up, dn = ((.26, .20, .945), 12, (-.6, .5, -.3)), ((.20, .10, -.97), 26, (-.3, .9, .2))
        A = dict(Right=[(0, *dn), (.32, (.20, .34, -.92), 62, (-.3, .9, .3)), (.56, (.44, .84, .30), 52, (-.5, .3, .8)), (.76, *up), (1.15, (.32, .12, .94), 16, up[2]), (1.55, (.40, .14, .90), 20, up[2]), (1.95, (.24, .24, .94), 12, up[2]), (2.35, (.34, .16, .93), 18, up[2]), (2.72, (.46, .72, -.10), 46, (-.5, .5, .7)), (3.2, *dn)],
            Left=[(0, *dn), (.34, (.24, -.10, -.96), 96, (-.3, .9, .3)), (.60, (.34, .70, .30), 92, (-.4, .2, .9)), (.78, (.36, .34, .87), 34, (-.5, .3, .3)), (1.1, (.42, .30, .85), 46, (-.5, .3, .3)), (1.45, (.52, .36, .50), 96, (-.4, .2, .9)), (1.9, (.36, .16, -.90), 60, (-.4, .9, .3)), (3.2, *dn)])
        hand = dict(Left=[(0, 6, 6), (9, 6, 6)], Right=[(0, 14, 20), (.4, 14, 24), (.76, 20, 6), (2.35, 20, 6), (2.9, 14, 20), (9, 14, 20)]); H = dict(yaw=[(0, 30), (.4, 24), (.8, 4), (1.5, -26), (2.3, 34), (3.2, 24)], pit=[(0, 4), (.35, 12), (.75, -14), (1.4, -10), (2.4, -8), (3.2, 2)])
    n = len(T)
    if name != "Run":
        vz = K.pchip(*zip(*v), T); pz = np.concatenate(([0], np.cumsum((vz[1:] + vz[:-1]) / 2) / F)); b = {q: key(k[q], T) for q in k}; b["pz"] = pz
        for q in ("plean", "pyaw", "cyaw", "clean", "cside", "pside", "py"): b[q][0] = k[q][0][1]
    at = lambda q, t: float(np.interp(t, T, b[q])) + (0 if 0 <= t <= T[-1] or q != "pz" else (t - np.clip(t, 0, T[-1])) * (V if t < 0 or name == "Run" else V * end_dir))
    heelz = lambda sd, x, z, yaw, t, pk: (lambda f: (f["ank"], f["Rf"], f["toe"]))(N.feet_motion(sd, dict(start=(x, z, yaw, 0), steps=[], heel=[], pivot=[]) , t) if pk is None else feet_at(N, sd, x, z, yaw, t, pk))
    feet = {}; slide = 0.
    for sd in S:
        L = [(on, off, x, (at("pz", on) + LAND * (end_dir if name == "Turn" and on > .5 else 1)) if z is None else z, yw, h0, h1) for on, off, x, z, yw, h0, h1 in P[sd]]; ank = np.zeros((n, 3)); pit = np.zeros(n); yaw = np.zeros(n); on_ = np.zeros(n, bool)
        pk = lambda p: extra["heel"] if "heel" in extra else [(p[0], p[5]), (p[0] + .035, 0), (p[0] + (p[1] - p[0]) * .5, 0), (p[1], p[6])]
        for p in L: m = (T >= p[0] - 1e-9) & (T <= p[1] + 1e-9); on_ |= m; ank[m] = N.nbc(heelz(sd, p[2], p[3], p[4], T[m], pk(p))[0]) if m.any() else 0; pit[m] = K.pchip(*zip(*pk(p)), T[m]) if m.any() else 0; yaw[m] = p[4]
        for i in range(-1, len(L)):
            p, q = L[i] if i >= 0 else None, L[i + 1] if i + 1 < len(L) else None; t1, t2 = p[1] if p else -(CY / 2 - ST), q[0] if q else T[-1] + .05
            m = (T > t1) & (T < t2) & ~on_
            if not m.any(): continue
            way = sw.get(sd, {}).get(i, "run"); d = -1 if p and p[4] < -90 and q else 1
            e = lambda p_, t: N.nbc(heelz(sd, p_[2], p_[3], p_[4], np.array([t]), pk(p_))[0])[0]
            if q is None: K_ = [(t, x, at("pz", t) + z, y, a) for t, x, z, y, a in extra[sd]]
            elif way == "run": K_ = [(t1 + (t2 - t1) * u, (p or q)[2] * (1 - u) + q[2] * u, at("pz", t1 + (t2 - t1) * u) + z * d, y, a) for u, z, y, a in RUNSW]
            else: K_ = way
            tk = [k_[0] for k_ in K_]; vk = [(k_[1], k_[3], k_[2]) for k_ in K_]; ak = [k_[4] for k_ in K_]
            if p: tk = [t1] + tk; vk = [e(p, t1)] + vk; ak = [p[6]] + ak
            else: t0_ = t1; tk = [t1] + tk; o = (q[2], .16, at("pz", t1) - .43); vk = [o] + vk; ak = [50] + ak
            if q: tk += [t2]; vk += [e(q, t2)]; ak += [q[5]]
            tk = np.array(tk); vk = np.array(vk, float); h_ = np.diff(tk)[:, None]; dd = np.diff(vk, axis=0) / h_; mm = np.vstack((dd[:1] * .5, (dd[:-1] * h_[1:] + dd[1:] * h_[:-1]) / (h_[1:] + h_[:-1]), dd[-1:] * (.25 if q else 1.)))
            ank[m] = K.hermite(tk, vk, mm, T[m]); pit[m] = K.pchip(tk, ak, T[m]); y0, y1 = (p or q)[4], (q or p)[4]; yaw[m] = y0 + (y1 - y0) * N.mj((T[m] - t1) / (t2 - t1))
        Bz = N.Rz(np.radians(-yaw)); feet[sd] = dict(ank=N.ncb(ank), Rf=Bz @ N.Rx(np.radians(pit)), toe=Bz @ N.Rx(np.radians(np.where(on_, np.minimum(pit, 0) + np.maximum(0, pit - 55), pit * .82))), yaw=yaw, moving=~on_, drag=np.zeros(n, bool), heel=pit, on=on_)
        if not on_.all(): feet[sd]["toe"] = Bz @ N.Rx(np.radians(N.gauss(np.where(on_, np.maximum(0, pit - 55) + np.minimum(pit, 0), pit * .82), 1.0)))
    # trunk, then legs with the knees where the pelvis and the foot point
    hip = N.ncb(np.stack((b["px"], b["py"], b["pz"]), 1)); Rh = N.body_rot(b["pyaw"], b["plean"], b["pside"]); C = N.body_rot(b["cyaw"], b["clean"], b["cside"]); off = {s: N.mv(Rh, np.tile(N.NH[s + "UpLeg"] - N.NH["Hips"], (n, 1))) for s in S}
    for _ in range(4):
        need = np.zeros(n)
        for s in S: d = feet[s]["ank"] - hip - off[s]; mx = (N.LEN[s + "T"] + N.LEN[s + "S"]) * .985; hz = np.hypot(d[:, 0], d[:, 1]); need = np.maximum(need, np.where(feet[s]["on"], -d[:, 2] - np.sqrt(np.maximum(.01, mx * mx - hz * hz)), 0))
        if need.max() < 1e-3: break
        m = np.array([need[max(0, i - 4):i + 5].max() for i in range(n)]); hip[:, 2] -= N.gauss(m, 2.)
    R = {"Hips": Rh, "Spine": N.mixr(Rh, C, .28), "Spine1": N.mixr(Rh, C, .64), "Spine2": C}; Q = {"Hips": hip}; reach = {}
    for a, c in (("Hips", "Spine"), ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Spine2", "Neck")): Q[c] = Q[a] + N.mv(R[a], np.tile(N.NH[c] - N.NH[a], (n, 1)))
    for s in S:
        f = feet[s]; j = hip + off[s]; d = f["ank"] - j; l1, l2 = N.LEN[s + "T"], N.LEN[s + "S"]; Ln = np.linalg.norm(d, axis=1); top = (l1 + l2) * .9985; sf = .012; soft = top * .985 - sf * np.log1p(np.exp(np.clip((top * .985 - Ln) / sf, -50, 50))); air = N.gauss((~f["on"]).astype(float), 1.5); Lc = np.clip(Ln + (np.minimum(soft, Ln) - Ln) * air, abs(l1 - l2) + .02, top); reach[s] = np.where(f["on"], Ln, Lc) / (l1 + l2)
        ud = d / Ln[:, None]; ank = j + ud * Lc[:, None]; y = np.radians(f["yaw"]); fw = N.ncb(np.stack((np.sin(y), 0 * y, np.cos(y)), 1)); pole = fw * .35 * (1 - N.mj((b["plean"] - 40) / 35))[:, None] + N.mv(Rh, np.tile((0., -1, 0), (n, 1))) * .65; pole = N.unit(pole - ud * N.dot(pole, ud)[:, None]); x = (l1 * l1 - l2 * l2 + Lc * Lc) / (2 * Lc); kn = j + ud * x[:, None] + pole * np.sqrt(np.maximum(1e-8, l1 * l1 - x * x))[:, None]; hg = -np.cross(ud, pole); X = np.array((1., 0, 0))
        R[s + "UpLeg"] = N.frame_np(kn - j, hg) @ N.frame_np(N.DIR[s + "T"], X).T; R[s + "Leg"] = N.frame_np(ank - kn, hg) @ N.frame_np(N.DIR[s + "S"], X).T; R[s + "Foot"], R[s + "ToeBase"] = f["Rf"], f["toe"]; Q[s + "UpLeg"], Q[s + "Leg"], Q[s + "Foot"] = j, kn, ank
    R["Head"] = N.body_rot(key(H["yaw"], T), key(H["pit"], T), 0 * T); R["Neck"] = N.mixr(C, R["Head"], .45); Q["Head"] = Q["Neck"] + N.mv(R["Neck"], np.tile(N.NH["Head"] - N.NH["Neck"], (n, 1)))
    # arms
    for s in S:
        so = sg[s]; tk = [q[0] for q in A[s]]; vec = lambda v_: np.array((so * v_[0], -v_[1], v_[2])); D = N.unit(N.mv(C, K.dirs(tk, [vec(q[1]) for q in A[s]], T, 14))); fl = np.radians(N.gauss(K.pchip(tk, [q[2] for q in A[s]], T), 1.2)); bb = N.unit(N.mv(C, K.dirs(tk, [vec(q[3]) for q in A[s]], T, 16)))
        aim = dict(Turn=(.50, (.42, .56)), Dive=(1.1, (.66, 9))).get(name) if s == "Right" else None          # turn the wrist so that the bat's toe comes down on the ground ahead
        psi, om = (np.radians(N.gauss(K.pchip([q[0] for q in hand[s]], [q[j] for q in hand[s]], T), 1.5)) for j in (1, 2)); cu, cf, cx = N.mv(C, np.tile((0., 0, 1), (n, 1))), N.mv(C, np.tile((0., -1, 0), (n, 1))), N.mv(C, np.tile((float(so), 0, 0), (n, 1)))
        el, fo = N.dot(D, cu), N.dot(D, cf); dS = N.unit(cx + cu * np.tan(np.radians(4 + 26 * K.ss(-.2, 1., el) - 4 * K.ss(-.2, -1, el)))[:, None] + cf * np.tan(np.radians(16 * fo))[:, None]); R[s + "Shoulder"] = K.turn((float(so), 0, 0), (0, 0, 1), dS, cu)
        Q[s + "Shoulder"] = Q["Spine2"] + N.mv(C, np.tile(N.NH[s + "Shoulder"] - N.NH["Spine2"], (n, 1))); sh = Q[s + "Shoulder"] + N.mv(R[s + "Shoulder"], np.tile(N.NH[s + "Arm"] - N.NH[s + "Shoulder"], (n, 1))); u0, f0, w0 = (N.NH[s + q] for q in ("Arm", "ForeArm", "Hand")); lu, lf = N.LEN[s + "U"], N.LEN[s + "F"]
        al = np.arctan2(lf * np.sin(fl), lu + lf * np.cos(fl)); bp = N.unit(bb - D * N.dot(bb, D)[:, None]); U = D * np.cos(al)[:, None] - bp * np.sin(al)[:, None]; Fo = D * np.cos(fl - al)[:, None] + bp * np.sin(fl - al)[:, None]; hn = np.cross(U, bp); h0 = np.cross(f0 - u0, w0 - f0); elb = sh + U * lu; wr = elb + Fo * lf
        if aim:
            i = int(round(aim[0] * F)); hr_ = [np.array(v_) for v_ in N.HR[s]]; bt = -np.array(N.BAT_REST.to_3x3())[:, 1]; P_, O_ = (q.ravel() for q in np.meshgrid(np.radians(np.arange(-95, 96, 3.)), np.radians(np.arange(-45, 58, 3.)))); m_ = len(P_); bF_ = np.cross(N.unit(hn[i]), Fo[i]); me_ = N.unit(hn[i]) * so
            p_ = bF_ * np.cos(P_)[:, None] + me_ * np.sin(P_)[:, None]; hf_ = Fo[i] * np.cos(O_)[:, None] + p_ * np.sin(O_)[:, None]; hp_ = p_ * np.cos(O_)[:, None] - Fo[i] * np.sin(O_)[:, None]; t_ = N.mv(K.turn(hr_[0], hr_[2], hf_, hp_), np.tile(bt, (m_, 1))); ty = -max(.05, wr[i, 2] - .075) / .80
            want = N.ncb(N.unit(np.array((.05, ty, np.sqrt(max(.05, 1 - ty * ty)))))); j_ = int(np.argmax(t_ @ want - .03 * (P_ / 1.6) ** 2 - .03 * (O_ / .8) ** 2)); a_, w_ = np.degrees(P_[j_]), np.degrees(O_[j_]); print("AIM", name, "palm", round(a_), "wrist", round(w_), "off by deg", round(float(np.degrees(np.arccos(np.clip(t_[j_] @ want, -1, 1))))))
            hk = [(q[0], a_, w_) if aim[1][0] <= q[0] <= aim[1][1] else q for q in hand[s]]; psi, om = (np.radians(N.gauss(K.pchip([q[0] for q in hk], [q[c_] for q in hk], T), 1.5)) for c_ in (1, 2))
        R[s + "Arm"] = K.turn(f0 - u0, h0, U, hn); bF = np.cross(N.unit(hn), Fo); med = N.unit(hn) * so; p = bF * np.cos(psi)[:, None] + med * np.sin(psi)[:, None]; o_ = om[:, None]; hf, hp = Fo * np.cos(o_) + p * np.sin(o_), p * np.cos(o_) - Fo * np.sin(o_); hr = [np.array(v_) for v_ in N.HR[s]]
        R[s + "Hand"] = K.turn(hr[0], hr[2], hf, hp); R0 = K.turn(w0 - f0, h0, Fo, hn); fr = K.frame(w0 - f0, hr[2]); tw = N.mv(N.mT(R0) @ R[s + "Hand"], np.tile(hr[2], (n, 1))); an = np.unwrap(np.arctan2(tw @ fr[:, 2], tw @ fr[:, 1])); R[s + "ForeArm"] = R0 @ N.rotvec(N.unit(w0 - f0)[None] * (an * .55)[:, None])
        Q[s + "Arm"], Q[s + "ForeArm"], Q[s + "Hand"] = sh, elb, wr
        if s == "Right": N.fingers(R, s, R[s + "Hand"], np.full(n, N.GRIP_ALPHA))
        else:
            sgn, curl = N.CURL[s]; ax = N.unit(N.mv(np.tile(np.eye(3), (n, 1, 1)), np.tile(hr[1], (n, 1)))); f_ = .85 if name == "Celebrate" else .55
            for fin, angs in curl.items():
                for j, a in enumerate(angs): R[f"{s}Hand{fin}{j + 1}"] = R[s + "Hand"] @ N.rotvec(ax * (sgn * np.radians(a * f_)))
            for j in (1, 2, 3): R[f"{s}HandThumb{j}"] = R[s + "Hand"]
    M = N.BAT_REST; g0 = np.array(M.translation); bx = np.array(M.to_3x3()); Rr = R["RightHand"]; grip = Q["RightHand"] + N.mv(Rr, np.tile(g0 - N.NH["RightHand"], (n, 1))); t = N.mv(Rr, np.tile(-bx[:, 1], (n, 1))); nn = N.mv(Rr, np.tile(bx[:, 2], (n, 1)))
    if name == "Run":
        a = round(CY * F); cut = slice(a, 2 * a + 1); z0 = hip[a].copy(); z0[[0, 2]] = 0; R = {q: v_[cut] for q, v_ in R.items()}; Q = {q: v_[cut] - z0 for q, v_ in Q.items()}; T = T[:a + 1]; grip, t, nn = grip[cut] - z0, t[cut], nn[cut]; reach = {s: v_[cut] for s, v_ in reach.items()}; feet = {s: {q: (v_[cut] - z0 if q == "ank" else v_[cut]) for q, v_ in f.items()} for s, f in feet.items()}
    low = N.toe_low(grip, np.stack((t, nn, np.cross(t, nn)), -1)); bs = np.array([[float(np.linalg.norm(np.diff(Q[s + "Foot"][feet[s]["on"]], axis=0), axis=1).max(initial=0)) for s in S]])
    j6 = {s[0] + q: round(float(np.linalg.norm(np.diff(Q[s + q] - Q["Hips"], 3, axis=0), axis=1).max() * 100), 1) for s in S for q in ("Leg", "Foot", "Hand")}
    print("CLIP", name, "frames", len(T), "bat low cm %.1f at %.2f" % (low.min() * 100, T[low.argmin()]), "leg reach", {s[0]: round(float(v_[feet[s]["on"]].max(initial=0)), 3) for s, v_ in reach.items()}, "jump cm", j6, "hips z %.2f" % N.nbc(Q["Hips"])[-1, 2], "toe y", [round(float(np.interp(x_, T, low)), 2) for x_ in (.42, .5, .56, .8, 1.1, 1.9)], "knee min y", {s[0]: round(float(Q[s + "Leg"][:, 2].min()), 2) for s in S}, "wrist min y", {s[0]: round(float(Q[s + "Hand"][:, 2].min()), 2) for s in S})
    return dict(name=name, T=T, R=R, Q=Q, o=dict(cost=0, it=0), x=None, feet=feet, ic=-1, info={}, b=b, drop=0, reach=reach, caps=None, sh={}, loop=name == "Run", h=None, follow=True)
def feet_at(N, sd, x, z, yaw, t, pk):
    """a planted foot rolling over heel or ball: same rule as feet_motion, with free pitch keys"""
    o = N.track; f = K.pchip(*zip(*pk), t); g = dict(start=(x, z, yaw, 0), steps=[], heel=[], pivot=[]); N.feet_motion.__globals__["track"] = lambda T, v0, mv_: f if mv_ is g["heel"] else o(T, v0, mv_)
    try: return N.feet_motion(sd, g, t)
    finally: N.feet_motion.__globals__["track"] = o
