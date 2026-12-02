"""apartment_hall: 5th-floor apartment hallway with numbered doors (501, 502, 503), a visible under-door gap on
door 502, a '5TH FLOOR' sign, red carpet runner, warm sconces, and cutaway walls/ceiling (saved set).
"""
import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane, cutaway, _noise_mat


def build(rng, lk):
    X0, X1, Y0, Y1, H = -22.0, 22.0, -7.5, 7.5, 11.0
    floor = _noise_mat("ah_floor", "#9a7b5a", "#8a6d4e", scale=12.0, rough=0.5, bump=0.06)
    plane("ah_floor", X0 - 30, Y0 - 30, X1 + 30, Y1 + 30, 0.0, floor)
    R = Batch("ah_runner")
    R.box((0, 0.0, 0.03), (X1 - X0 - 2.0, 5.4, 0.06), mat("ah_carpet", "#8b2635", 0.9))
    R.box((0, 2.35, 0.045), (X1 - X0 - 2.0, 0.25, 0.04), mat("ah_gold", "#d4a84b", 0.7))
    R.box((0, -2.35, 0.045), (X1 - X0 - 2.0, 0.25, 0.04), mat("ah_gold", "#d4a84b", 0.7))
    R.build(shadows=False)

    wall = mat("ah_wall", "#e9dfc8", 0.82)
    low = mat("ah_low", "#5c4a3a", 0.72)
    trim = mat("ah_trim", "#f8f4ea", 0.55)
    door = mat("ah_door", "#7c4a24", 0.6)
    dark = mat("ah_gap", "#090a0e", 0.95)
    brass = mat("ah_brass", "#eab308", 0.3)
    sconce = emit_mat("ah_sconce", "#ffe099", 2.2)
    green = mat("ah_sign", "#1f4e3d", 0.6)
    leaf = mat("ah_leaf", "#2f7d3a", 0.8)

    def wall_group(name, center, size, p, n, extra=None):
        B = Batch(name)
        cx, cy = center
        B.box((cx, cy, 1.7), (size[0], size[1], 3.4), low)
        B.box((cx, cy, 3.4 + (H - 3.4) / 2), (size[0], size[1], H - 3.4), wall)
        B.box((cx, cy, 3.45), (size[0], size[1] + 0.08, 0.22), trim)
        if extra:
            extra(B)
        cutaway(B.build(), p, n)

    def back(B):
        # 3 apartment doors along the back wall (501, 502, 503) — door 502 has a clear shadow gap underneath!
        for dx in (-12.0, 0.0, 12.0):
            B.box((dx, Y0 + 0.28, 3.8), (4.6, 0.22, 7.6), trim)              # frame
            B.box((dx, Y0 + 0.36, 4.05), (3.8, 0.22, 6.75), door)            # door raised 0.65 studs for gap
            B.box((dx, Y0 + 0.32, 0.34), (3.8, 0.16, 0.68), dark)            # visible dark under-door gap!
            B.box((dx + 1.35, Y0 + 0.52, 3.4), (0.28, 0.28, 0.28), brass)    # doorknob
            B.box((dx, Y0 + 0.48, 6.1), (1.35, 0.08, 0.65), brass)           # door number plaque
            B.box((dx, 0.0 - 4.2, 0.05), (3.6, 1.8, 0.08), mat("ah_mat", "#4b382a", 0.92))  # doormat
        # wall sconces between doors
        for sx in (-6.0, 6.0, -18.0, 18.0):
            B.box((sx, Y0 + 0.35, 6.8), (0.55, 0.35, 1.15), brass)
            B.box((sx, Y0 + 0.45, 7.25), (0.7, 0.45, 0.75), sconce)
        # 5TH FLOOR hallway sign
        B.box((-6.0, Y0 + 0.32, 9.1), (6.4, 0.22, 1.45), green)
        # potted plants flanking center door
        for px in (-4.4, 4.4):
            B.box((px, Y0 + 1.1, 0.7), (1.1, 1.1, 1.4), mat("ah_pot", "#a35b3c", 0.8))
            B.box((px, Y0 + 1.1, 2.0), (1.45, 1.45, 1.5), leaf)

    wall_group("ah_back", (0, Y0 - 0.25), (X1 - X0, 0.5), (0, Y0, 0), (0, 1, 0), back)
    wall_group("ah_front", (0, Y1 + 0.25), (X1 - X0, 0.5), (0, Y1, 0), (0, -1, 0))
    wall_group("ah_left", (X0 - 0.25, 0), (0.5, Y1 - Y0), (X0, 0, 0), (1, 0, 0))
    wall_group("ah_right", (X1 + 0.25, 0), (0.5, Y1 - Y0), (X1, 0, 0), (-1, 0, 0))

    K.text("501", (-12.0, Y0 + 0.58, 6.1), 0.42, "#1f2937")
    K.text("502", (0.0, Y0 + 0.58, 6.1), 0.42, "#1f2937")
    K.text("503", (12.0, Y0 + 0.58, 6.1), 0.42, "#1f2937")
    K.text("5TH FLOOR", (-6.0, Y0 + 0.48, 9.1), 0.78, "#fde68a")

    C = Batch("ah_ceiling")
    C.box((0, 0, H + 0.2), (X1 - X0 + 60, Y1 - Y0 + 60, 0.4), mat("ah_ceil", "#efe8da", 0.8))
    for cx in (-10.0, 0.0, 10.0):
        C.box((cx, 0, H - 0.12), (2.2, 2.2, 0.18), sconce)
    cutaway(C.build(shadows=False), (0, 0, H), (0, 0, -1))
    K.area_light((0, 0.0, H - 0.4), (18.0, 6.0), 550.0, "#ffefd2", shadow=True, square=False)
    S.point((0, 2.5, 7.5), "#fff2d6", 140.0, 1.0)
