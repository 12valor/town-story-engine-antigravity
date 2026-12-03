"""police_station: exterior town police station plaza & street (saved set; metadata in police_station.json).

Actors stand on the wide concrete sidewalk/plaza (y = -4..+4). Directly behind them (-y) is the civic
POLICE STATION building (limestone & navy trim, glass double doors, glowing blue beacon lamps, gold star
emblem, bold POLICE STATION sign) with a parked blocky police cruiser on screen-left (-x) and neighboring
town buildings so every angle has full urban context. Camera lane (+y) stays completely clear.
"""
import math

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane


def _neighbor(B, x0, x1, y0, y1, h, wall_m, trim_m, win_m):
    cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    B.box((cx, cy, h / 2), (w, d, h), wall_m)
    B.box((cx, y1 + 0.15, h + 0.35), (w + 0.6, 0.7, 0.7), trim_m)
    n = max(1, int(w // 6))
    for i in range(n):
        wx = x0 + (i + 0.5) * w / n
        B.box((wx, y1 + 0.08, 4.4), (3.2, 0.25, 3.6), trim_m)
        B.box((wx, y1 + 0.18, 4.4), (2.7, 0.12, 3.1), win_m)
        if h > 11:
            B.box((wx, y1 + 0.08, 9.6), (2.4, 0.25, 2.8), trim_m)
            B.box((wx, y1 + 0.18, 9.6), (1.9, 0.12, 2.3), win_m)


def _cruiser(B, cx, cy):
    """Parked blocky police cruiser facing +y at (cx, cy), clear of the central stage."""
    white = mat("ps_car_w", "#f1f5f9", 0.3)
    navy = mat("ps_car_n", "#1e3a8a", 0.35)
    glass = mat("ps_car_g", "#38bdf8", 0.18)
    tire = mat("ps_car_t", "#111827", 0.8)
    chrome = mat("ps_car_c", "#cbd5e1", 0.25)
    red_l = emit_mat("ps_red", "#ef4444", 3.2)
    blue_l = emit_mat("ps_blue", "#3b82f6", 3.2)
    head_l = emit_mat("ps_head", "#fef08a", 1.8)
    # lower body (width 4.4 along x, length 8.6 along y)
    B.box((cx, cy, 1.5), (4.4, 8.6, 1.8), white)
    B.box((cx, cy, 1.45), (4.5, 3.4, 1.85), navy)                     # navy doors band
    B.box((cx, cy + 4.35, 1.15), (4.2, 0.25, 0.65), chrome)           # front bumper
    B.box((cx, cy - 4.35, 1.15), (4.2, 0.25, 0.65), chrome)           # rear bumper
    for sx in (-1.4, 1.4):
        B.box((cx + sx, cy + 4.34, 1.75), (0.85, 0.12, 0.45), head_l) # headlights
    # cabin
    B.box((cx, cy - 0.3, 3.1), (3.8, 4.4, 1.6), white)
    B.box((cx, cy + 1.92, 3.1), (3.3, 0.12, 1.2), glass)              # windshield
    B.box((cx, cy - 2.52, 3.1), (3.3, 0.12, 1.2), glass)              # rear window
    for sx in (-1.92, 1.92):
        B.box((cx + sx, cy - 0.3, 3.1), (0.12, 3.6, 1.15), glass)     # side windows
    # roof lightbar
    B.box((cx, cy - 0.1, 4.05), (2.4, 0.6, 0.32), chrome)
    B.box((cx - 0.65, cy - 0.1, 4.12), (0.95, 0.52, 0.38), red_l)
    B.box((cx + 0.65, cy - 0.1, 4.12), (0.95, 0.52, 0.38), blue_l)
    # wheels
    for sx in (-2.25, 2.25):
        for sy in (-2.6, 2.6):
            B.box((cx + sx, cy + sy, 0.78), (0.55, 1.5, 1.5), tire)


def build(rng, lk):
    grass = S.grass_mat("ps_grass")
    conc = S.concrete_mat("ps_sidewalk", "#d1d5db")
    curb = S.concrete_mat("ps_curb", "#9ca3af")
    asph = S.asphalt_mat("ps_road")
    stripe = mat("ps_stripe", "#facc15", 0.55)
    plane("ps_grass", -900, -900, 900, 900, 0.0, grass)

    G = Batch("ps_ground")
    G.box((0, -3.5, 0.04), (240.0, 16.0, 0.08), conc)                 # main plaza/sidewalk y = -11.5 .. +4.5
    G.box((0, 4.5, 0.12), (240.0, 0.45, 0.24), curb)                  # front curb
    G.box((0, 11.0, 0.02), (240.0, 12.6, 0.04), asph)                 # asphalt road y = +4.7 .. +17.3
    for x in range(-96, 100, 8):
        G.box((x, 11.0, 0.05), (4.2, 0.28, 0.02), stripe)             # road dashes
    G.box((0, 21.0, 0.04), (240.0, 7.2, 0.08), conc)                  # far sidewalk
    G.build(shadows=False)

    stone = mat("ps_stone", "#cbd5e1", 0.78)
    stone_dk = mat("ps_stone_dk", "#64748b", 0.75)
    navy = mat("ps_navy", "#1e3a8a", 0.55)
    navy_dk = mat("ps_navy_dk", "#0f172a", 0.55)
    white = mat("ps_white", "#f8fafc", 0.5)
    gold = mat("ps_gold", "#facc15", 0.3)
    glass = emit_mat("ps_glass", "#bae6fd", 0.9)
    blue_lamp = emit_mat("ps_lamp", "#3b82f6", 3.0)
    sky_win = mat("ps_sky_win", "#93c5fd", 0.25)
    leaf = mat("ps_leaf", "#2f8540", 0.82)
    trunk = mat("ps_trunk", "#6e4729", 0.8)

    B = Batch("ps_buildings")
    # ---- Central POLICE STATION building (x = -16 .. +16, y = -25 .. -10.2, h = 16.4)
    B.box((0, -17.6, 8.2), (32.0, 14.8, 16.4), stone)
    B.box((0, -10.1, 1.5), (32.4, 0.45, 3.0), stone_dk)               # stone base plinth
    B.box((0, -10.05, 8.3), (32.4, 0.4, 0.9), navy)                   # horizontal navy police band
    B.box((0, -10.0, 16.5), (33.0, 1.1, 0.9), navy)                   # roof cornice
    # Entrance columns & steps (centered at x = -4.0 so right facade has room for notice board / poster)
    B.box((-4.0, -9.6, 0.3), (9.2, 1.8, 0.6), stone_dk)               # wide entrance step
    for px in (-8.2, 0.2):
        B.box((px, -9.5, 4.4), (1.1, 1.1, 8.2), white)                # entrance columns
    B.box((-4.0, -9.4, 8.6), (10.4, 1.6, 0.9), navy)                  # entrance lintel canopy
    # Glass double doors
    B.box((-4.0, -10.1, 3.9), (6.0, 0.35, 7.2), navy_dk)              # door frame
    for dx in (-5.35, -2.65):
        B.box((dx, -9.98, 3.7), (2.4, 0.2, 6.6), navy)
        B.box((dx, -9.85, 4.4), (1.7, 0.1, 3.6), glass)               # door glass
    B.box((-4.4, -9.8, 3.2), (0.18, 0.25, 0.8), gold)                 # handles
    B.box((-3.6, -9.8, 3.2), (0.18, 0.25, 0.8), gold)
    # Glowing blue police globe lamps flanking doors
    for lx in (-8.2, 0.2):
        B.box((lx, -8.85, 5.2), (0.35, 0.4, 0.35), navy_dk)
        B.box((lx, -8.75, 5.75), (0.75, 0.75, 0.85), blue_lamp)
    # Upper-floor windows & right-wing windows
    for wx in (-12.5, 5.5, 11.5):
        B.box((wx, -10.1, 5.2), (3.8, 0.3, 4.0), navy_dk)
        B.box((wx, -9.98, 5.2), (3.2, 0.14, 3.4), glass)
    for wx in (-12.5, -4.0, 5.5, 11.5):
        B.box((wx, -10.1, 10.6), (3.4, 0.3, 2.6), navy_dk)
        B.box((wx, -9.98, 10.6), (2.8, 0.14, 2.0), sky_win)
    # Prominent roof/facade POLICE STATION signboard (well above upper windows)
    B.box((0.0, -9.65, 14.3), (21.5, 0.55, 2.7), navy)
    B.box((0.0, -9.75, 14.3), (22.1, 0.35, 3.1), gold)
    # Gold shield emblem above canopy
    B.box((-4.0, -8.55, 9.8), (1.7, 0.3, 1.9), gold)
    B.box((-4.0, -8.4, 9.8), (1.1, 0.18, 1.3), navy)

    # Parked police cruiser on screen-left curb/lot (x = -22.5, y = -3.8 -> never blocks central +y camera)
    _cruiser(B, -22.5, -3.8)

    # Neighboring civic buildings left & right
    _neighbor(B, -58.0, -30.0, -25.0, -10.5, 13.0, mat("ps_n_l", "#94a3b8", 0.82), white, sky_win)
    _neighbor(B, 18.0, 42.0, -25.0, -10.5, 13.5, mat("ps_n_r1", "#b48a78", 0.82), white, sky_win)
    _neighbor(B, 44.0, 68.0, -25.0, -10.8, 11.5, mat("ps_n_r2", "#7c9cb5", 0.82), white, sky_win)

    # Far buildings across the street (y = 54, well behind wide camera shots)
    for (x0, x1, col) in ((-48, -20, "#9aa7b8"), (-16, 14, "#b8a99a"), (18, 48, "#8fa4b8")):
        B.box(((x0 + x1) / 2, 54.0, 6.5), (x1 - x0, 14.0, 13.0), mat("ps_far_" + col, col, 0.85))
    B.build()

    K.text("POLICE STATION", (0.0, -9.32, 14.3), 1.75, "#ffffff", emit=0.8)

    # Streetlamps & leafy trees out wide (clear of central acting stage x = -14..+14)
    for lx in (-18.0, 18.0, -40.0, 40.0):
        K.place("lamp", (lx, 3.8, 0.08), yaw=180, scale=0.95, occ=True)
    Tr = Batch("ps_trees")
    for (tx, ty, s) in ((-28.0, -6.5, 1.05), (20.0, -6.5, 1.05), (-38.0, 21.5, 1.2), (38.0, 21.5, 1.2)):
        K._round_tree(Tr, tx, ty, s, leaf, trunk, rng)
    Tr.build()
