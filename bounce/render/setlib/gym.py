"""gym: deadpan training gym with rubber floor mats, center blue exercise mat for knuckle push-ups, dumbbell rack,
barbell squat rack, red hanging punching bag, a freestanding wooden practice door ('KNOCK!'), wall mirrors, and
'GYM' + 'KNOCK HARDER' banners. Indoor: cutaway walls and ceiling.
"""
import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane, cutaway, _noise_mat


def build(rng, lk):
    X0, X1, Y0, Y1, H = -18.0, 18.0, -12.0, 11.0, 12.0
    floor = _noise_mat("gym_floor", "#374151", "#2d3542", scale=14.0, rough=0.72, bump=0.12)
    plane("gym_floor", X0 - 30, Y0 - 30, X1 + 30, Y1 + 30, 0.0, floor)

    M = Batch("gym_mats")
    M.box((0.0, 0.0, 0.06), (8.5, 5.2, 0.12), mat("gym_mat_blue", "#2563eb", 0.78))     # center push-up mat
    M.box((0.0, 0.0, 0.07), (7.8, 4.5, 0.11), mat("gym_mat_blue2", "#1d4ed8", 0.78))
    M.build(shadows=False)

    wall = mat("gym_wall", "#e5e7eb", 0.8)
    stripe = mat("gym_stripe", "#dc2626", 0.55)
    trim = mat("gym_trim", "#1f2937", 0.5)
    mirror = mat("gym_mirror", "#bae6fd", 0.08, spec=0.9)
    steel = mat("gym_steel", "#64748b", 0.3)
    chrome = mat("gym_chrome", "#cbd5e1", 0.2)
    iron = mat("gym_iron", "#111827", 0.55)
    wood = mat("gym_wood", "#8a5a33", 0.65)
    red = mat("gym_red", "#dc2626", 0.5)
    white = mat("gym_white", "#ffffff", 0.55)
    panel = emit_mat("gym_light", "#f8fafc", 2.0)

    def wall_group(name, center, size, p, n, extra=None):
        B = Batch(name)
        cx, cy = center
        B.box((cx, cy, H / 2), (size[0], size[1], H), wall)
        B.box((cx, cy, 4.6), (size[0], size[1] + 0.08, 0.55), stripe)
        if extra:
            extra(B)
        cutaway(B.build(), p, n)

    def back(B):
        # wall mirrors
        for mx in (-9.5, 0.0, 9.5):
            B.box((mx, Y0 + 0.28, 4.8), (6.6, 0.18, 5.4), trim)
            B.box((mx, Y0 + 0.36, 4.8), (6.1, 0.08, 4.9), mirror)
        # GYM banner + KNOCK HARDER poster
        B.box((0.0, Y0 + 0.32, 9.5), (9.5, 0.22, 2.0), trim)
        B.box((9.5, Y0 + 0.32, 9.5), (7.6, 0.2, 1.7), red)

    wall_group("gym_back", (0, Y0 - 0.25), (X1 - X0, 0.5), (0, Y0, 0), (0, 1, 0), back)
    wall_group("gym_front", (0, Y1 + 0.25), (X1 - X0, 0.5), (0, Y1, 0), (0, -1, 0))
    wall_group("gym_left", (X0 - 0.25, (Y0 + Y1) / 2), (0.5, Y1 - Y0), (X0, 0, 0), (1, 0, 0))
    wall_group("gym_right", (X1 + 0.25, (Y0 + Y1) / 2), (0.5, Y1 - Y0), (X1, 0, 0), (-1, 0, 0))

    E = Batch("gym_equip")
    # ---- Dumbbell rack (left back, x = -11..-4, y = -9.5)
    E.box((-8.5, -9.4, 1.3), (7.2, 1.4, 2.6), steel)
    for k in range(5):
        dx = -11.2 + k * 1.35
        for z in (1.7, 2.85):
            E.box((dx, -9.2, z), (0.95, 0.28, 0.28), chrome)
            E.box((dx - 0.42, -9.2, z), (0.28, 0.62, 0.62), iron)
            E.box((dx + 0.42, -9.2, z), (0.28, 0.62, 0.62), iron)

    # ---- Squat rack with loaded barbell (far left, x = -14.5, y = -4.5)
    for sy in (-6.5, -2.5):
        E.box((-14.5, sy, 4.0), (0.45, 0.45, 8.0), steel)
    E.box((-14.5, -4.5, 7.8), (0.45, 4.5, 0.45), steel)
    E.box((-14.5, -4.5, 4.5), (0.22, 6.8, 0.22), chrome)
    for sy in (-7.4, -1.6):
        E.box((-14.5, sy, 4.5), (1.35, 0.45, 1.35), red)
        E.box((-14.5, sy * 0.96, 4.5), (1.1, 0.35, 1.1), iron)

    # ---- Freestanding wooden PRACTICE DOOR on steel stand (x = +5.5, y = -6.8) for knocking practice!
    px, py = 5.5, -6.8
    E.box((px, py, 0.2), (5.2, 2.4, 0.4), steel)                     # heavy steel base
    E.box((px, py, 3.85), (4.2, 0.55, 7.3), trim)                    # door frame
    E.box((px, py + 0.08, 3.8), (3.5, 0.35, 6.8), wood)              # wooden door panel
    E.box((px + 1.2, py + 0.32, 3.4), (0.26, 0.28, 0.26), mat("gym_knob", "#eab308", 0.3))
    # bullseye knock target on the door
    E.box((px, py + 0.30, 4.8), (1.8, 0.08, 1.8), red)
    E.box((px, py + 0.34, 4.8), (1.1, 0.08, 1.1), white)
    E.box((px, py + 0.38, 4.8), (0.5, 0.08, 0.5), red)

    # ---- Red hanging punching bag (x = +12.5, y = -6.0)
    E.box((12.5, -6.0, 9.6), (0.18, 0.18, 4.4), chrome)
    E.cone((12.5, -6.0, 3.2), 1.05, 1.05, 4.6, red, 16)
    E.box((12.5, -6.0, 5.4), (2.15, 2.15, 0.45), iron)
    E.build()

    K.text("GYM", (0.0, Y0 + 0.5, 9.5), 1.4, "#facc15")
    K.text("KNOCK HARDER", (9.5, Y0 + 0.5, 9.5), 0.72, "#ffffff")
    K.text("KNOCK!", (5.5, -6.4, 7.0), 0.58, "#facc15")

    C = Batch("gym_ceiling")
    C.box((0, 0, H + 0.2), (X1 - X0 + 60, Y1 - Y0 + 60, 0.4), mat("gym_ceil", "#d1d5db", 0.8))
    for cx in (-8.0, 0.0, 8.0):
        C.box((cx, -2.0, H - 0.15), (4.5, 1.6, 0.18), panel)
    cutaway(C.build(shadows=False), (0, 0, H), (0, 0, -1))
    K.area_light((0, -2.0, H - 0.4), (14.0, 10.0), 750.0, "#f8fbff", shadow=True, square=False)
    S.point((0, 4.0, 8.0), "#ffffff", 160.0, 1.0)
