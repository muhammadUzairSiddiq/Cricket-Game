"""Paints the emblem out of the four T-shirt textures (own copy of the MPFB data only): python crowd_clean_shirts.py <profile folder>"""
import sys, os
import numpy as np, OpenImageIO as o
D = sys.argv[1] + "/extensions/.user/user_default/mpfb/data/clothes/"
for name, cx, cy, sx, sy in (("female_casualsuit01", .790, .229, -.165, 0), ("female_casualsuit02", .790, .229, -.165, 0), ("male_casualsuit02", .5585, .1675, -.385, 0), ("male_casualsuit04", .5585, .1675, -.385, 0)):
    f = D + "%s/%s_diffuse.png" % (name, name)
    a = o.ImageBuf(f).get_pixels(o.FLOAT); n = a.shape[0]
    y, x = np.mgrid[0:n, 0:n] / n
    m = np.clip((.083 - np.hypot(x - cx, y - cy)) / .008, 0, 1)[:, :, None]
    src = np.roll(a, (-int(sy * n), -int(sx * n)), (0, 1))
    a = a * (1 - m) + src * m
    b = o.ImageBuf(o.ImageSpec(n, n, a.shape[2], "uint8")); b.set_pixels(b.roi, a.astype("f")); b.write(f)
    print("cleaned", name)
