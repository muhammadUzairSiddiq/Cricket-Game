"""Packs colour and smoothness (alpha) of each bat and ball into tex_phone/*.png, 1024 px, for the game. Run with Blender's Python."""
import glob, os, numpy as np, OpenImageIO as oiio
here = os.path.dirname(os.path.abspath(__file__)); out = os.path.join(here, "tex_phone"); os.makedirs(out, exist_ok=True)
def read(p, ch):
    b = oiio.ImageBuf(p); w = min(1024, b.spec().width); h = min(1024, b.spec().height)
    if w != b.spec().width or h != b.spec().height: b = oiio.ImageBufAlgo.resize(b, roi=oiio.ROI(0, w, 0, h))
    return np.clip(b.get_pixels(oiio.FLOAT)[:, :, :ch], 0, 1)
def write(p, a):
    b = oiio.ImageBuf(oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT8)); b.set_pixels(oiio.ROI(), np.ascontiguousarray(a.astype("f"))); b.write(p)
for c in glob.glob(os.path.join(here, "tex", "*_color.png")):
    n = os.path.basename(c)[:-10]
    write(os.path.join(out, n + ".png"), np.dstack([read(c, 3), 1 - read(c.replace("_color", "_rough"), 1)]))
    write(os.path.join(out, n + "_normal.png"), read(c.replace("_color", "_normal"), 3))
    print(n)
