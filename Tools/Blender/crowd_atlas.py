"""Packs crowd_people.py frames into one 2048 x 4096 atlas (cells 128 x 256, 16 across). Blender's own Python."""
import sys, os, glob
import numpy as np, OpenImageIO as o
src, out = sys.argv[1], sys.argv[2]
FR, CW, CH = 10, 128, 256
at, n = np.zeros((4096, 2048, 4), "f"), 0
for p in range(24):
    for f in range(FR):
        q = os.path.join(src, "p%02d_f%d.png" % (p, f))
        if not os.path.exists(q):
            continue
        b = o.ImageBuf(q)
        if (b.spec().width, b.spec().height) != (CW, CH):
            s = o.ImageBuf(o.ImageSpec(CW, CH, 4, "float")); o.ImageBufAlgo.resize(s, b); b = s
        a = b.get_pixels(o.FLOAT)[:, :, :4].copy()                 # colour is premultiplied by the image library
        rgb = np.where(a[:, :, 3:] > .02, a[:, :, :3] / np.maximum(a[:, :, 3:], .02), 0)
        m = (a[:, :, 3:] > .02).astype("f")
        for _ in range(10):                                        # bleed colour outwards so mip levels have no dark rim
            c, k = np.zeros_like(rgb), np.zeros_like(m)
            for ax in (0, 1):
                for d in (-1, 1):
                    c += np.roll(rgb * m, d, ax); k += np.roll(m, d, ax)
            new = (m == 0) & (k > 0)
            rgb = np.where(new, c / np.maximum(k, 1), rgb); m = np.maximum(m, new)
        i = p * FR + f
        y, x = i // 16 * CH, i % 16 * CW
        at[y:y + CH, x:x + CW] = np.concatenate([rgb, a[:, :, 3:]], 2); n += 1
b = o.ImageBuf(o.ImageSpec(2048, 4096, 4, "uint8"))
sp = o.ImageSpec(2048, 4096, 4, "uint8"); sp.attribute("oiio:UnassociatedAlpha", 1)
w = o.ImageOutput.create(out); w.open(out, sp); w.write_image(np.clip(at, 0, 1)); w.close()
print("cells", n)
