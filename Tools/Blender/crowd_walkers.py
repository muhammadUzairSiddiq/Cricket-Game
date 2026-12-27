"""
Layer C: who walks where. Plain Python 3 + numpy, reads stadium_tex/seats.json, writes stadium_tex/walkers.json.
A walker gets up from a seat next to an aisle, climbs the aisle to the gangway behind the last row, is out of sight for
12-26 seconds, comes back (half of them carrying a drink) by the same aisle and sits down again. Paths only use aisles and
that gangway, so they never cross a seat; two walkers never share an aisle at the same time.
Stewards (yellow bibs) stand at the foot of the aisles, inside the fence, facing the crowd.
"""
import json, math, os, random, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "stadium_tex")
D = json.load(open(os.path.join(TEX, "seats.json"))); random.seed(11)
WANT, STEWARDS, V_FLAT, V_STAIR = 48, 14, 1.15, .62
name = {int(k): v for k, v in D["sections"].items()}
seats = np.array([s[:5] for s in D["seats"]]); meta = np.array([s[5:8] for s in D["seats"]], int)
ais = {(a["sec"], a["block"]): np.array(a["path"]) for a in D["aisles"]}
count = {}
for s, b in ais: count[s] = max(count.get(s, 0), b + 1)
tiers = [s for s in count if name[s].split("_")[1] in ("low", "up") and not name[s].startswith("pav")]
free, walkers = {}, []
T = 120.0                                                          # the whole plan repeats after two minutes


def length(p): return float(sum(math.dist(a, b) for a, b in zip(p, p[1:])))


def min_gap(p, sec):
    """Smallest flat distance from the path to a seat of that tier, leaving out the walker's own seat."""
    S = seats[meta[:, 0] == sec]; best = 9
    for a, b in zip(p[1:], p[2:]):
        a, b = np.array(a), np.array(b); n = max(2, int(np.linalg.norm(b - a) / .3))
        for t in np.linspace(0, 1, n):
            q = a + (b - a) * t
            d = np.hypot(S[:, 0] - q[0], S[:, 1] - q[1]); near = np.abs(S[:, 2] - .42 - q[2]) < .5
            if near.any(): best = min(best, float(d[near].min()))
    return best


tries = 0
while len(walkers) < WANT and tries < 6000:
    tries += 1
    sec = random.choice(tiers); blk = random.randrange(count[sec])
    if (sec, blk) not in ais: continue
    lo, hi = ais[(sec, blk)]
    m = np.where((meta[:, 0] == sec) & (meta[:, 1] >= 3))[0]
    d = np.hypot(seats[m, 0] - lo[0], seats[m, 1] - lo[1]) * 0
    ax = (hi - lo)[:2] / np.linalg.norm((hi - lo)[:2])
    rel = seats[m, :2] - lo[:2]; along = rel @ ax; side = rel @ np.array((-ax[1], ax[0]))
    ok = m[(np.abs(side) < 1.05) & (along > 0)]
    if not len(ok): continue
    k = int(random.choice(ok)); seat = seats[k]
    al = float((seat[:2] - lo[:2]) @ ax); L = float(np.linalg.norm((hi - lo)[:2]))
    foot = lambda t: [round(float(c), 2) for c in (*(lo[:2] + ax * t), lo[2] + (hi[2] - lo[2]) * min(1, max(0, t / L)))]
    rows = meta[(meta[:, 0] == sec) & (meta[:, 2] == meta[k][2]), 1].max()
    if "compton" in name[sec] or "edrich" in name[sec]:            # these tiers have fewer rows near the media centre
        L = L * rows / meta[meta[:, 0] == sec, 1].max()
        if L < 4: continue
    else: L = L
    if any(abs(t0 - 0) < 0 for t0 in ()): continue
    top = foot(L + .55)
    up = [[round(float(c), 2) for c in (seat[0], seat[1], seat[2] - .42)], foot(al - .15), foot(L), top]
    t_up = length(up[1:]) / V_STAIR
    busy = free.setdefault((sec, blk), [])
    t0 = random.uniform(0, T - 40); away = random.uniform(12, 26); t1 = t0 + 1.5 + t_up + away; t2 = t1 + t_up + 1.5
    if t2 > T or any(not (t2 < a or t0 > b) for a, b in busy): continue
    gap = min_gap(up, sec)
    if gap < .34: continue
    busy.append((t0, t2))
    walkers.append(dict(section=name[sec], block=blk, seat=k, person=random.randrange(23), leave=round(t0, 1), back=round(t1, 1), carry=random.random() < .5, path=up, gap=round(gap, 2)))
st = []
for (s, b), p in random.sample([(q, v) for q, v in ais.items() if name[q[0]].endswith("low") and q[1] > 0], STEWARDS):
    a = p[0] - (p[1] - p[0]) * np.array((1, 1, 0)) * (.9 / np.linalg.norm((p[1] - p[0])[:2])); f = (p[1] - p[0])[:2]; f = f / np.linalg.norm(f)
    st.append(dict(pos=[round(float(a[0]), 2), round(float(a[1]), 2), .02], face=[round(float(f[0]), 3), round(float(f[1]), 3)], person=23))
json.dump(dict(loop_seconds=T, speed_flat=V_FLAT, speed_stairs=V_STAIR, walkers=walkers, stewards=st), open(os.path.join(TEX, "walkers.json"), "w"), indent=0)
print("WALKERS", len(walkers), "stewards", len(st), "smallest gap to a seat centre", min(w["gap"] for w in walkers), "tiers", sorted({w["section"] for w in walkers}))
