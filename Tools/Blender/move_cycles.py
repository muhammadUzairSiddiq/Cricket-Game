"""Bakes walk, jog and run cycles from the recorded steps (mocap/bvh) for everybody on the field: fielders, umpires and running batters.
  python move_cycles.py        writes Assets/Resources/Motion/cycles.txt
Every value is a turn of a bone away from the rest pose in the player's own space (Unity axes), so it fits every body with this skeleton."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, bowl_v2 as b2, motion_kit as mk
from motion_kit import logm, rotv
T = lambda M: np.swapaxes(M, -1, -2); M = np.array(((-1., 0, 0), (0, 0, 1.), (0, -1., 0))); N = 32
def quat(R):
    q = np.empty((len(R), 4))
    for i, m in enumerate(R):
        K = np.array(((m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0), (m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0), (m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0), (m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m.trace())))
        w, v = np.linalg.eigh(K, "L"); q[i] = v[:, -1]
        if i and q[i] @ q[i - 1] < 0: q[i] = -q[i]
    return q
def cycle(nm, a, b, h):
    t = b2.trial(nm, h); D = t["p"][b] - t["p"][a]; Y = b2.yawm(-np.arctan2(D[0], -D[1])); x = np.linspace(a, b, N + 1); i = np.minimum(x.astype(int), t["n"] - 2); f = (x - i)[:, None]; out = {}
    for k in b2.BONES:
        R = Y @ t["R"][k]; r = rotv(logm(R[i + 1] @ T(R[i])) * f) @ R[i]; e = logm(r[:1] @ T(r[-1:]))[0]; r = rotv(e[None] * np.linspace(0, 1, N + 1)[:, None]) @ r; out[k] = quat(M @ r[:N] @ M.T)      # the last frame meets the first
    p = t["p"]; p = p[i] * (1 - f) + p[i + 1] * f; z = p[:, 2].copy(); RY = {k: (Y @ t["R"][k])[i] for k in b2.BONES}; Q = b2.fk(h, RY, p @ Y.T); z -= np.min([Q[s_ + b_][:, 2] - h[s_ + b_][2] for s_ in ("Left", "Right") for b_ in ("Foot", "ToeBase")]); z /= h["Hips"][2]   # the lowest foot touches the grass
    z -= np.linspace(0, 1, N + 1) * (z[-1] - z[0]); s = (p @ Y.T)[:, 0]; s = (s - np.linspace(s[0], s[-1], N + 1)); s -= s.mean()
    along = -(p @ Y.T)[:, 1]; along = along - np.linspace(along[0], along[-1], N + 1); along -= along.mean()
    L = np.hypot(*D[:2]) / h["Hips"][2]; print(nm, "frames", b - a, "speed %.2f m/s stride %.2f hips %.3f..%.3f end gap %.1f deg" % (np.hypot(*D[:2]) / (b - a) * 120, L, z.min(), z.max(), max(np.degrees(np.linalg.norm(logm(t["R"][k][b:b + 1] @ T(t["R"][k][a:a + 1])))) for k in b2.BONES)))
    return out, z[:N], -s[:N] / h["Hips"][2], along[:N] / h["Hips"][2], L, (b - a) / 120.
if __name__ == "__main__":
    h = mk.H
    lines = ["%d %s" % (N, " ".join(b2.BONES))]
    for name, nm, a, b in (("walk", "35_01", 3, 139), ("jog", "09_11", 4, 99), ("run", "143_01", 24, 69)):
        q, y, x, z, L, sec = cycle(nm, a, b, h); lines.append("%s %.4f %.4f" % (name, L, sec))
        for i in range(N): lines.append(" ".join("%.4f" % v for v in [x[i], y[i], z[i]] + [c for k in b2.BONES for c in q[k][i]]))
    out = os.path.join(H, "..", "..", "Assets", "Resources", "Motion"); os.makedirs(out, exist_ok=True); open(os.path.join(out, "cycles.txt"), "w").write("\n".join(lines) + "\n"); print("ok")
