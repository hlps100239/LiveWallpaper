"""Draw the AMJ side decal (silver 'PORSCHE' stripe) as alpha textures, traced from the PDF side render.

All sizes in mm, measured on x598 rectified (0.3475 px/mm, decal tilted 2.0 deg, rear up):
s = along the car from the rear tip (front = +s), h = up from the letter centre line.
The PDF side view shows the car's right flank (front to the right).
python decals.py  ->  assets/decals/side_right.png (as in the PDF), side_left.png (mirrored layout), plate_911.png
"""
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).parent.parent / "assets" / "decals"
PX = 6.0                                    # px per mm
S0, S1 = -10.0, 1245.0                      # texture extent in s
H0, H1 = -50.0, 50.0                        # texture extent in h
LM = 1235.0                                 # mirror axis for the right-hand layout
END = 1232.0                                # front end of the stripe
LT, LB, HW = 40.0, -39.2, 3.9               # top / bottom line centres, line half width
TOP, BOT = 23.75, -23.6                     # letter / fill / block band
T, RAD = 8.8, 8.0                           # stroke, outer corner radius
LETTERS = (("P", 265.5, 356.5), ("O", 370.0, 460.0), ("R", 472.5, 564.0), ("S", 578.0, 670.0),
           ("C", 684.0, 771.5), ("H", 785.0, 871.0), ("E", 883.0, 977.0))
DOOR = 1113.75                              # door shut line (s at h = 0)
BLOCKS = ((1008.0, 1125.0), (1100.0, END))  # one block, split by the door cut
FILL_END = 230.7


def rbox(x, y, x0, x1, y0, y1, r=0.0):
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    qx, qy = np.abs(x - cx) - hx + r, np.abs(y - cy) - hy + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def ring(x, y, x0, x1, y0, y1):
    inner = rbox(x, y, x0 + T, x1 - T, y0 + T, y1 - T, max(RAD - T, 0.8))
    return np.maximum(rbox(x, y, x0, x1, y0, y1, RAD), -inner)


def glyph(ch, x, y, x0, x1):
    """Square extended letterforms; P/R bowls close below the centre line, as on the car."""
    a, b, w = BOT, TOP, x1 - x0
    box = lambda u0, u1, v0, v1: rbox(x, y, x0 + u0, x0 + u1, v0, v1, 1.0)
    rng = lambda u0, u1, v0, v1: ring(x, y, x0 + u0, x0 + u1, v0, v1)
    bowl = -10.3                                # bottom of the P/R bowl
    if ch == "P":
        return np.minimum(rng(0, w, bowl, b), box(0, T, a, b))
    if ch == "R":
        return np.minimum(glyph("P", x, y, x0, x1), box(w - T - 2.5, w, a, bowl + T / 2))
    if ch == "O":
        return rng(0, w, a, b)
    if ch == "S":
        up = np.maximum(rng(0, w, -T / 2, b), -box(w - T - 1, w + 1, T / 2, b - T))
        lo = np.maximum(rng(0, w, a, T / 2), -box(-1, T + 1, a + T, -T / 2))
        return np.minimum(up, lo)
    if ch == "C":
        return np.maximum(rng(0, w, a, b), -box(w - T - 1, w + 1, a + T, b - T))
    if ch == "H":
        return np.minimum.reduce([box(0, T, a, b), box(w - T, w, a, b), box(0, w, -T / 2, T / 2)])
    if ch == "E":
        return np.minimum.reduce([box(0, T, a, b), box(0, w, b - T, b), box(0, w, -T / 2, T / 2), box(0, w, a, a + T)])
    raise ValueError(ch)


def outline_c(s):
    """Lower outline centre: sweeps from the rear tip down into the bottom line."""
    q = np.maximum(s, 0) / 95.0
    e = np.exp(-q ** 1.15)
    return LB + 76.0 * e, -76.0 * 1.15 / 95.0 * q ** 0.15 * e        # value, slope dh/ds


def side_decal(sl, h, shift):
    """Signed distance (mm, <0 inside) in layout coords sl (0 = rear tip); letters drawn at sl + shift."""
    span = np.maximum(6.0 - sl, 0)                                      # rounded rear tip, square front ends
    top = np.maximum(np.hypot(span, h - LT) - HW, sl - (END + 2.0))
    c, dc = outline_c(sl)
    bot = np.maximum(np.hypot(span, (h - c) / np.sqrt(1 + dc * dc)) - HW, sl - (END - 4.0))
    cut = np.abs(sl - (DOOR + 0.11 * h)) - 3.75                        # door shut line gap, leaning like the door edge
    d = np.maximum(np.minimum(top, bot), -cut)
    fill = np.maximum.reduce([h - TOP, BOT - h, sl - FILL_END, (c - HW) - h, 6.0 - sl])
    d = np.minimum(d, fill)
    for a0, a1 in BLOCKS:
        d = np.minimum(d, np.maximum(rbox(sl, h, a0, a1, BOT, TOP, 1.0), -cut))
    xs = sl + shift
    for ch, x0, x1 in LETTERS:
        d = np.minimum(d, glyph(ch, xs, h, x0, x1))
    return d


def render(mirror):
    s = S0 + (np.arange(int((S1 - S0) * PX)) + 0.5) / PX                # texture column -> s (viewer's left = 0)
    h = H1 - (np.arange(int((H1 - H0) * PX)) + 0.5) / PX                # row 0 = top
    S, Hh = np.meshgrid(s, h)
    return mirrored(S, Hh) if mirror else side_decal(S, Hh, 0.0)


def mirrored(S, Hh):
    """Stripe geometry mirrored about LM; the word keeps its reading order and sits over the mirrored band."""
    d = side_decal(LM - S, Hh, 1e6)                                     # stripe only (letters pushed away)
    shift = LETTERS[0][1] - (LM - LETTERS[-1][2])                       # word starts where E ended, mirrored
    for ch, x0, x1 in LETTERS:
        d = np.minimum(d, glyph(ch, S + shift, Hh, x0, x1))
    return d


def plate():
    """Silver '911' centred on the 300 x 150 mm plate recess (PDF rear view: 94 x 30 mm, bold, rounded)."""
    px = 8.0
    x = (np.arange(int(300 * px)) + 0.5) / px - 150
    y = 75 - (np.arange(int(150 * px)) + 0.5) / px
    X, Y = np.meshgrid(x, y)
    hh, t, r = 15.0, 7.0, 6.0                                          # half height, stroke, corner radius
    box = lambda x0, x1, y0, y1, rr=1.0: rbox(X, Y, x0, x1, y0, y1, rr)
    def ring_(x0, x1, y0, y1):
        return np.maximum(box(x0, x1, y0, y1, r), -box(x0 + t, x1 - t, y0 + t, y1 - t, max(r - t, 0.8)))
    x9 = -47.0                                                          # 9: 40 wide, 1s: 24 wide, gaps 3
    d = np.minimum.reduce([ring_(x9, x9 + 40, -t / 2 + 1, hh), box(x9 + 40 - t, x9 + 40, -hh, hh, r),
                           box(x9, x9 + 40, -hh, -hh + t, r)])
    for x1 in (-4.0, 23.0):
        d = np.minimum.reduce([d, box(x1, x1 + 24, hh - t, hh, 1.5), box(x1 + 24 - t - 1, x1 + 24, -hh, hh, 1.5)])
    return d, px


def to_rgba(d, PX=PX):
    a = np.clip(0.5 - d * PX, 0, 1)                                     # 1 px anti-aliased edge
    img = np.full(d.shape + (4,), 255, np.uint8)
    img[..., 3] = (a * 255 + 0.5).astype(np.uint8)
    return img


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, mirror in (("side_right.png", False), ("side_left.png", True)):
        img = to_rgba(render(mirror))
        cv2.imwrite(str(OUT / name), img)
        a = img[..., 3]
        assert a.mean() > 10 and a[:, :20].max() == 0 and a[:, -20:].max() == 0, name + ": empty or touching the edge"
    d, ppm = plate()
    cv2.imwrite(str(OUT / "plate_911.png"), to_rgba(d, ppm))
    L = cv2.imread(str(OUT / "side_left.png"), cv2.IMREAD_UNCHANGED)[..., 3].astype(int)
    R = cv2.imread(str(OUT / "side_right.png"), cv2.IMREAD_UNCHANGED)[..., 3].astype(int)
    assert abs(L.sum() - R.sum()) / L.sum() < 0.01, "left/right coverage differs"
    print("decals written", L.shape)
