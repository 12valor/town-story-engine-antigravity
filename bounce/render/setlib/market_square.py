"""market_square: town market square with food stalls, flower stand, River Street corridor, old bell tower + rope,
patio coffee table, and a green hill on screen-right (saved set; metadata in market_square.json).

Layout:
- Town square concrete plaza: x = -28..+28, y = -12..+18 (open +y side for camera)
- Food stalls (left behind stage): x = -25..-9, y = -11..-6.5 (FOOD / SNACKS canopies & counters)
- River Street corridor (center behind stage): x = -7..+7, y = -110..-11 with brick buildings along both sides
  and a RIVER ST street sign at (7.4, -10.8) so a flood_wave can surge straight down River Street into the square!
- Flower stall (right behind stage): x = +9..+19, y = -11..-6.5 (FLOWERS canopy + colorful flower buckets)
- Old town bell arch + hanging brass bell + tan pull rope: (-5.5, -3.2), rope hangs to z = 2.0
- Market cafe table: (+2.7, -0.3), top at z = 2.65 (matches propinfo SURFACES market_square.market_table)
- Lush green hill rising on screen-right (+x = 42..115) so pointing/running +x leads straight toward the hill.
"""
import math

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane


def _stall(B, cx, cy, w, d, c1, c2, wood, counter):
    h = 6.2
    # 4 corner posts
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.box((cx + sx * (w / 2 - 0.25), cy + sy * (d / 2 - 0.25), h / 2), (0.38, 0.38, h), wood)
    # front counter & back panel
    B.box((cx, cy + d / 2 - 0.45, 1.35), (w - 0.3, 0.9, 2.7), counter)
    B.box((cx, cy + d / 2 - 0.45, 2.78), (w + 0.1, 1.15, 0.22), wood)
    B.box((cx, cy - d / 2 + 0.2, 2.8), (w - 0.3, 0.3, 5.6), wood)
    # striped canopy roof
    n = max(4, int(w / 1.1))
    sw = (w + 0.8) / n
    for i in range(n):
        ax = (cx - (w + 0.8) / 2) + (i + 0.5) * sw
        B.box((ax, cy + 0.2, h + 0.25), (sw, d + 1.4, 0.32), c1 if i % 2 == 0 else c2)


def build(rng, lk):
    grass = S.grass_mat("ms_grass")
    plaza = S.concrete_mat("ms_plaza", "#d8d1c2")
    trim_stone = S.concrete_mat("ms_trim", "#b8afa0")
    asph = S.asphalt_mat("ms_river_st")
    plane("ms_grass", -900, -900, 900, 900, 0.0, grass)

    G = Batch("ms_ground")
    G.box((0, 3.0, 0.04), (58.0, 32.0, 0.08), plaza)                 # town square plaza y = -13 .. +19
    G.box((0, -60.0, 0.03), (14.5, 96.0, 0.06), asph)                # River Street running north-south (-y)
    for sx in (-8.2, 8.2):
        G.box((sx, -60.0, 0.06), (2.2, 96.0, 0.12), trim_stone)      # River Street sidewalks
    G.box((28.0, 2.0, 0.05), (42.0, 9.0, 0.08), trim_stone)          # path leading east (+x) toward the hill
    G.build(shadows=False)

    wood = mat("ms_wood", "#7c4a24", 0.68)
    darkw = mat("ms_darkw", "#4a2c16", 0.72)
    cream = mat("ms_cream", "#f8f0df", 0.65)
    red = mat("ms_red", "#dc2626", 0.55)
    orange = mat("ms_orange", "#ea580c", 0.55)
    teal = mat("ms_teal", "#0d9488", 0.55)
    pink = mat("ms_pink", "#ec4899", 0.55)
    green = mat("ms_green", "#15803d", 0.6)
    brass = mat("ms_brass", "#eab308", 0.28)
    rope = mat("ms_rope", "#d6b57c", 0.8)
    stone = mat("ms_stone", "#8c887e", 0.85)
    slate = mat("ms_slate", "#1f2937", 0.7)
    bulb = emit_mat("ms_bulb", "#ffe49e", 2.0)
    brick1 = mat("ms_brick1", "#b86b52", 0.82)
    brick2 = mat("ms_brick2", "#c79a6b", 0.82)
    brick3 = mat("ms_brick3", "#7e9bb8", 0.82)
    win = emit_mat("ms_win", "#ffe5b0", 0.8)
    leaf = mat("ms_leaf", "#3a8f41", 0.85)
    trunk = mat("ms_trunk", "#6e4729", 0.8)

    B = Batch("ms_structures")
    # ---- Food stalls on screen-left (x = -23 .. -9.5, y = -9.5)
    _stall(B, -13.0, -9.2, 6.2, 3.8, red, cream, wood, mat("ms_cnt1", "#9a5b2c", 0.65))
    _stall(B, -20.5, -9.2, 6.2, 3.8, orange, cream, wood, mat("ms_cnt2", "#b45309", 0.65))
    # food pans / warm trays on the food stall counters
    for fx in (-14.8, -13.0, -11.2, -22.0, -20.5, -19.0):
        B.box((fx, -7.7, 3.05), (1.1, 0.8, 0.35), mat("ms_pan", "#e2e8f0", 0.35))
        B.box((fx, -7.7, 3.25), (0.85, 0.6, 0.12), orange if fx < -16 else red)

    # ---- Flower stall on screen-right (x = +10 .. +18, y = -9.2)
    _stall(B, 14.0, -9.2, 7.6, 3.8, pink, cream, wood, mat("ms_cnt_fl", "#6b8f5e", 0.7))
    fl_cols = [mat("ms_fl_%d" % i, c, 0.55) for i, c in enumerate(("#f472b6", "#facc15", "#ef4444", "#a855f7", "#ffffff"))]
    for i, fx in enumerate((11.0, 12.2, 13.4, 14.6, 15.8, 17.0)):
        B.box((fx, -7.6, 3.15), (0.85, 0.75, 0.65), green)           # bucket
        B.box((fx, -7.6, 3.72), (0.95, 0.85, 0.55), fl_cols[i % len(fl_cols)])  # blossoms
        B.box((fx, -6.5, 0.65), (0.9, 0.9, 1.25), stone)             # ground flower pot
        B.box((fx, -6.5, 1.55), (1.1, 1.1, 0.7), fl_cols[(i + 2) % len(fl_cols)])

    # ---- Old town bell tower / timber arch + brass bell + rope at (-6.8, -5.0)
    bx, by = -6.8, -5.0
    B.box((bx, by, 0.35), (3.8, 2.2, 0.7), stone)                    # stone base plinth
    for sx in (-1.35, 1.35):
        B.box((bx + sx, by, 4.7), (0.55, 0.55, 8.2), darkw)          # timber posts
    B.box((bx, by, 8.9), (4.0, 1.2, 0.65), darkw)                    # crossbeam
    B.box((bx, by, 9.75), (4.6, 2.6, 0.95), red)                     # pitched cap roof
    # big brass bell suspended from crossbeam (z = 6.5 .. 8.3)
    B.box((bx, by, 8.2), (0.55, 0.55, 0.8), darkw)                   # yoke
    B.cone((bx, by, 6.45), 1.15, 0.45, 1.75, brass, 14)              # bell body
    B.box((bx, by, 6.25), (0.38, 0.38, 0.38), slate)                 # clapper
    B.box((bx, by, 4.15), (0.18, 0.18, 4.2), rope)                   # hanging pull rope down to z = 2.05

    # ---- River Street sign post at (+8.0, -10.8)
    B.box((8.0, -10.8, 3.5), (0.28, 0.28, 7.0), slate)
    B.box((8.0, -10.65, 6.8), (4.2, 0.2, 1.15), green)

    # ---- Market cafe table at (+5.5, -1.5) for Mr. Reyes's coffee (matches SURFACES market_table)
    tx, ty = 5.5, -1.5
    B.box((tx, ty, 2.55), (2.4, 2.4, 0.22), wood)                    # top at z = 2.66
    B.box((tx, ty, 1.25), (0.4, 0.4, 2.5), slate)
    B.box((tx, ty, 0.12), (1.4, 1.4, 0.24), slate)

    # ---- Festival string lights overhead (z = 11.2, clear of actors)
    for px in (-24.0, 22.0):
        B.box((px, -4.5, 5.8), (0.4, 0.4, 11.6), darkw)
    for i in range(13):
        lx = -22.0 + i * 3.5
        sag = 1.2 * (1.0 - ((lx + 1.0) / 23.0) ** 2)
        B.box((lx, -4.5, 11.2 - sag), (0.42, 0.42, 0.42), bulb)

    # ---- Brick town buildings lining BOTH sides of River Street (-y corridor)
    for k, y in enumerate((-22.0, -38.0, -54.0, -70.0)):
        cL = (brick1, brick2, brick3)[k % 3]
        cR = (brick2, brick3, brick1)[k % 3]
        B.box((-17.5, y, 7.0), (16.0, 14.0, 14.0), cL)
        B.box((17.5, y, 7.5), (16.0, 14.0, 15.0), cR)
        for wz in (4.5, 9.5):
            B.box((-9.4, y, wz), (0.2, 3.2, 2.6), win)
            B.box((9.4, y, wz), (0.2, 3.2, 2.6), win)
    # flanking town walls left (-x) and behind camera far (+y)
    B.box((-36.0, 2.0, 6.5), (14.0, 28.0, 13.0), brick2)
    B.box((-18.0, 54.0, 6.5), (24.0, 12.0, 13.0), brick1)
    B.box((14.0, 54.0, 6.5), (24.0, 12.0, 13.0), brick3)

    # ---- Lush green hill on screen-right (+x = 46..120) so running +x leads straight up the hill
    hill = mat("ms_hill", "#4d9c3d", 0.88)
    hill2 = mat("ms_hill2", "#3e8532", 0.9)
    B.cone((74.0, -4.0, 0.0), 40.0, 10.0, 24.0, hill, 16)
    B.cone((96.0, -26.0, 0.0), 48.0, 12.0, 30.0, hill2, 16)
    B.cone((88.0, 26.0, 0.0), 36.0, 8.0, 20.0, hill, 14)
    B.build()

    # Crisp signs
    K.text("FOOD", (-13.0, -6.5, 6.9), 1.3, "#fde047", emit=0.8)
    K.text("SNACKS", (-20.5, -6.5, 6.9), 1.15, "#ffffff", emit=0.8)
    K.text("FLOWERS", (14.0, -6.5, 6.9), 1.2, "#ffffff", emit=0.8)
    K.text("RIVER ST", (8.0, -10.52, 6.8), 0.72, "#ffffff")

    # Trees on the hill and plaza edges
    Tr = Batch("ms_trees")
    for (tx, ty, s) in ((44.0, -12.0, 1.2), (52.0, 10.0, 1.3), (60.0, -4.0, 1.5), (-27.0, 14.0, 1.1), (26.0, 15.0, 1.2)):
        K._round_tree(Tr, tx, ty, s, leaf, trunk, rng)
    Tr.build()
