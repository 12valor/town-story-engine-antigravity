"""cafe_street: town sidewalk and street outside a cozy neighborhood cafe (saved set; metadata in cafe_street.json).

Actors stand on the wide concrete sidewalk (y = -3..+3.5). Directly behind them (-y) is the town CAFE storefront
with a green-and-cream striped awning, warm windows, chalkboard menu, outdoor patio tables, and neighboring town
shops. Along +y is the curb and asphalt street (y = +4.2..+15) where bikes can zip past, with buildings and trees
well across the street (y > 24) so the camera lane stays clear.
"""
import math

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane


def _shop(B, x0, x1, y0, y1, h, wall_m, trim_m, win_m, stripe1, stripe2, awning=True):
    cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    B.box((cx, cy, h / 2), (w, d, h), wall_m)
    B.box((cx, y1 + 0.15, h + 0.35), (w + 0.6, 0.7, 0.7), trim_m)
    # windows
    n = max(1, int(w // 6))
    for i in range(n):
        wx = x0 + (i + 0.5) * w / n
        B.box((wx, y1 + 0.08, 4.4), (3.4, 0.25, 3.8), trim_m)
        B.box((wx, y1 + 0.18, 4.4), (2.9, 0.12, 3.3), win_m)
        if h > 11:
            B.box((wx, y1 + 0.08, 9.5), (2.4, 0.25, 2.8), trim_m)
            B.box((wx, y1 + 0.18, 9.5), (1.9, 0.12, 2.3), win_m)
    if awning:
        k = max(4, int(w / 1.2))
        sw = (w - 1.0) / k
        for i in range(k):
            ax = x0 + 0.5 + (i + 0.5) * sw
            B.box((ax, y1 + 1.35, 6.9), (sw, 2.7, 0.28), stripe1 if i % 2 == 0 else stripe2)


def build(rng, lk):
    grass = S.grass_mat("cs_grass")
    conc = S.concrete_mat("cs_sidewalk", "#d5d3cc")
    curb = S.concrete_mat("cs_curb", "#bab7ae")
    asph = S.asphalt_mat("cs_road")
    stripe = mat("cs_stripe", "#facc15", 0.55)
    plane("cs_grass", -900, -900, 900, 900, 0.0, grass)

    G = Batch("cs_ground")
    G.box((0, -3.0, 0.04), (240.0, 14.5, 0.08), conc)                # main sidewalk y = -10.25 .. +4.25
    G.box((0, 4.15, 0.12), (240.0, 0.45, 0.24), curb)                # front curb
    G.box((0, 10.6, 0.02), (240.0, 12.6, 0.04), asph)                # asphalt road y = +4.3 .. +16.9
    for x in range(-96, 100, 8):
        G.box((x, 10.6, 0.05), (4.2, 0.28, 0.02), stripe)            # center road dashes
    G.box((0, 20.5, 0.04), (240.0, 7.2, 0.08), conc)                 # far sidewalk across street
    G.build(shadows=False)

    # ---- Center CAFE storefront (x = -11 .. +11, y = -24 .. -9.5)
    brick = mat("cs_brick", "#c86d51", 0.82)
    cream = mat("cs_cream", "#f8ecd7", 0.72)
    green = mat("cs_green", "#1f6b45", 0.55)
    darkw = mat("cs_darkwood", "#4a2e1b", 0.65)
    wood = mat("cs_wood", "#8a5a33", 0.65)
    white = mat("cs_white", "#ffffff", 0.55)
    warm_win = emit_mat("cs_warm_win", "#ffe2a8", 1.1)
    sky_win = mat("cs_sky_win", "#93c5fd", 0.25)
    slate = mat("cs_slate", "#1f2937", 0.7)
    brass = mat("cs_brass", "#eab308", 0.3)
    leaf = mat("cs_leaf", "#2f8540", 0.82)
    trunk = mat("cs_trunk", "#6e4729", 0.8)

    B = Batch("cs_buildings")
    # Cafe main body
    B.box((0, -16.8, 6.2), (22.0, 14.6, 12.4), cream)
    B.box((0, -9.45, 1.3), (22.2, 0.35, 2.6), brick)                 # brick wainscot
    B.box((0, -9.35, 12.6), (22.8, 1.0, 0.8), green)                 # cornice
    # Warm cafe windows + center door
    for wx in (-6.5, 6.5):
        B.box((wx, -9.4, 4.8), (6.0, 0.35, 4.6), darkw)
        B.box((wx, -9.28, 4.8), (5.3, 0.15, 4.0), warm_win)
    B.box((0, -9.4, 3.8), (3.8, 0.35, 7.4), darkw)                   # doorway frame
    B.box((0, -9.25, 3.6), (3.1, 0.2, 6.9), wood)                    # door
    B.box((0, -9.12, 4.9), (2.2, 0.1, 2.8), warm_win)                # door glass
    B.box((1.1, -9.05, 3.2), (0.2, 0.25, 0.55), brass)               # handle
    # Striped green-and-cream cafe awning (y = -9.4 .. -6.4)
    for i in range(16):
        ax = -10.1 + i * 1.35
        B.box((ax, -7.8, 7.6), (1.35, 3.2, 0.32), green if i % 2 == 0 else white)
    # Cafe roof sign board
    B.box((0, -9.1, 10.6), (12.5, 0.45, 2.6), green)
    B.box((0, -9.2, 10.6), (13.0, 0.3, 3.0), cream)
    # Sidewalk patio tables (left table at (-3.3, -4.6) matches propinfo SURFACES cafe_table)
    for (tx, ty) in ((-3.3, -4.6), (6.5, -5.0)):
        B.box((tx, ty, 2.55), (2.4, 2.4, 0.22), wood)                # tabletop (top z = 2.66)
        B.box((tx, ty, 1.25), (0.4, 0.4, 2.5), slate)                # pedestal
        B.box((tx, ty, 0.12), (1.4, 1.4, 0.24), slate)               # base
        for sx in (-1.6, 1.6):
            B.box((tx + sx, ty, 1.35), (1.0, 1.0, 0.18), darkw)      # chair seat
            B.box((tx + sx, ty, 0.68), (0.8, 0.8, 1.25), slate)      # chair legs
            B.box((tx + sx * 1.28, ty, 2.15), (0.18, 1.0, 1.6), darkw)  # chair back
    # Chalkboard menu A-frame outside cafe door
    B.box((2.8, -6.2, 1.4), (1.4, 0.6, 2.6), wood)
    B.box((2.8, -5.88, 1.5), (1.1, 0.08, 2.0), slate)
    # Potted shrubs flanking door
    for px in (-2.4, 2.4):
        B.box((px, -8.5, 0.65), (1.1, 1.1, 1.3), brick)
        B.box((px, -8.5, 1.75), (1.4, 1.4, 1.3), leaf)

    # Neighboring shops on the same street (left & right)
    _shop(B, -35.0, -12.0, -24.0, -9.8, 13.5, mat("cs_shop_l1", "#d97757", 0.8), cream, sky_win,
          mat("cs_aw_l1", "#b91c1c", 0.6), white)
    _shop(B, -60.0, -36.0, -24.0, -10.2, 11.5, mat("cs_shop_l2", "#7aa0c4", 0.8), white, sky_win,
          mat("cs_aw_l2", "#1d4ed8", 0.6), white)
    _shop(B, 12.0, 35.0, -24.0, -9.8, 14.0, mat("cs_shop_r1", "#e2b87b", 0.8), darkw, sky_win,
          mat("cs_aw_r1", "#0f766e", 0.6), white)
    _shop(B, 36.0, 62.0, -24.0, -10.2, 12.0, mat("cs_shop_r2", "#c48a78", 0.8), cream, sky_win,
          mat("cs_aw_r2", "#9a3412", 0.6), white)

    # Buildings across the street (far +y, well behind even wide camera shots)
    for (x0, x1, col) in ((-45, -20, "#c89f7c"), (-16, 12, "#8eaec7"), (16, 44, "#d48c74")):
        B.box(((x0 + x1) / 2, 54.0, 6.5), (x1 - x0, 14.0, 13.0), mat("cs_far_" + col, col, 0.85))
    B.build()

    K.text("CAFE", (0.0, -8.82, 10.6), 1.85, "#fde68a", emit=0.9)
    K.text("BAKERY", (-23.5, -9.55, 11.4), 1.35, "#ffffff")
    K.text("BOOKS", (23.5, -9.55, 11.4), 1.35, "#fde68a")

    # Streetlamps & leafy street trees (clear of central acting stage x = -18..+18)
    for lx in (-22.0, 22.0, -44.0, 44.0):
        K.place("lamp", (lx, 3.6, 0.08), yaw=180, scale=0.95, occ=True)
    Tr = Batch("cs_trees")
    for (tx, ty, s) in ((-20.0, -5.5, 1.0), (20.0, -5.5, 1.0), (-38.0, 21.0, 1.2), (38.0, 21.0, 1.2),
                        (-56.0, 22.0, 1.3), (56.0, 22.0, 1.3)):
        K._round_tree(Tr, tx, ty, s, leaf, trunk, rng)
    Tr.build()
