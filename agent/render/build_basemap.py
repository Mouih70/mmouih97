#!/usr/bin/env python3
"""Builds agent/render/assets/basemap.jpg, the satellite map of the map cards of reel2.py ("card" in a scene).

Sources, both public domain: NASA Blue Marble Next Generation (colours) and the Natural Earth shaded relief of
shadedrelief.com (relief detail), as shipped in the basemap-data package (pip, MIT licence for the packaging).
Output: Mercator, the same units as assets/map.json (x = lon * 10, y = -mercY(lat) * 10), 6 pixels per unit,
30°W to 16°E and 10°N to 58°N (BASEMAP in reel2.py must match the printed numbers).

Usage:  python3 agent/render/build_basemap.py
"""
import math
import pathlib
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image, ImageFilter

OUT = pathlib.Path(__file__).resolve().parent / "assets" / "basemap.jpg"
LON0, LON1, LAT0, LAT1 = -30.0, 16.0, 10.0, 58.0
PPD = 60  # output pixels per degree of longitude (6 per map unit)


def merc_y(lat):
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def inv_merc_y(m):
    return math.degrees(2 * math.atan(math.exp(math.radians(m))) - math.pi / 2)


def sample(im, ppd_src, w_out, h_out, my0):
    """Equirectangular source -> Mercator crop of the output size."""
    w, h = im.size
    x0, x1 = (LON0 + 180) / 360 * w, (LON1 + 180) / 360 * w
    y0, y1 = int((90 - (LAT1 + 0.5)) / 180 * h), int(math.ceil((90 - (LAT0 - 0.5)) / 180 * h))
    crop = im.crop((int(x0), y0, int(math.ceil(x1)), y1))
    lat_top, lat_per_px = 90 - y0 / h * 180, 180 / h
    fine_h = int(crop.size[1] * PPD / ppd_src)
    a = np.asarray(crop.resize((w_out, fine_h), Image.BICUBIC)).astype(np.float32)
    rows = np.array([(lat_top - inv_merc_y(my0 - (v + 0.5) / PPD)) / lat_per_px * (fine_h / (y1 - y0))
                     for v in range(h_out)])
    rows = np.clip(rows, 0, fine_h - 1.001)
    r0 = np.floor(rows).astype(int)
    f = (rows - r0)[:, None, None]
    return a[r0] * (1 - f) + a[r0 + 1] * f


def main():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "pip", "download", "basemap-data==2.0.0", "--no-deps", "-d", tmp],
                       check=True)
        whl = next(pathlib.Path(tmp).glob("basemap_data-*.whl"))
        with zipfile.ZipFile(whl) as z:
            for name in ("bmng.jpg", "shadedrelief.jpg"):
                (pathlib.Path(tmp) / name).write_bytes(z.read(f"mpl_toolkits/basemap_data/{name}"))
        my0, my1 = merc_y(LAT1), merc_y(LAT0)
        w_out, h_out = int(round((LON1 - LON0) * PPD)), int(round((my0 - my1) * PPD))
        base = sample(Image.open(pathlib.Path(tmp) / "bmng.jpg").convert("RGB"), 15, w_out, h_out, my0)
        rel = sample(Image.open(pathlib.Path(tmp) / "shadedrelief.jpg").convert("RGB"), 30, w_out, h_out, my0)
    g = rel.mean(axis=2)
    blur = np.asarray(Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)))
    out = base + (g - blur.astype(np.float32))[:, :, None] * 0.85
    m = out.mean(axis=2, keepdims=True)
    out = (m + (out - m) * 1.18 - 128) * 1.06 + 128 + 4
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    img.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2)).save(OUT, quality=86)
    print({"file": str(OUT), "w": w_out, "h": h_out, "x0": LON0 * 10, "y0": -my0 * 10, "pxu": PPD / 10})


if __name__ == "__main__":
    main()
