import math
import random
import sys
import time

W, H = 80, 48
FPS = 24

HX, HY = 6, 2
SW, SH = 34, 46
CX = 17


def _hash(x, y, s):
    n = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def noise(x, y, scale, seed):
    fx, fy = x / scale, y / scale
    x0, y0 = int(math.floor(fx)), int(math.floor(fy))
    tx, ty = fx - x0, fy - y0
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    a = _hash(x0, y0, seed)
    b = _hash(x0 + 1, y0, seed)
    c = _hash(x0, y0 + 1, seed)
    d = _hash(x0 + 1, y0 + 1, seed)
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def fbm(x, y, seed):
    return 0.6 * noise(x, y, 6, seed) + 0.3 * noise(x, y, 3, seed + 7) + 0.1 * noise(x, y, 1.5, seed + 13)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def mul(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


SKIN_A = (112, 124, 80)
SKIN_B = (86, 92, 62)
BRUISE = (92, 62, 70)
ROT = (70, 44, 40)
WOUND = (120, 22, 20)
BONE = (214, 204, 172)
BONE_D = (150, 140, 112)
SOCKET = (18, 10, 10)
EYE_W = (196, 196, 168)
EYE_P = (220, 200, 60)
MOUTH = (34, 8, 8)
TOOTH = (200, 184, 120)
TOOTH_D = (140, 120, 70)
HAIR = (40, 34, 24)
CLOTH = (62, 64, 44)
CLOTH_D = (40, 42, 28)
BLOOD = (150, 10, 12)
BLOOD_D = (90, 6, 8)


def half_width(y):
    if y < 3:
        return -1
    if y <= 17:
        t = (y - 17) / 14.5
        return 13.2 * math.sqrt(max(0.0, 1 - t * t))
    t = (y - 17) / 20.0
    w = 13.2 * (1 - t ** 2.4) ** (1 / 2.4) if t < 1 else -1
    if 25 <= y <= 30:
        w -= 1.2 * math.sin((y - 25) / 5 * math.pi)
    return w


def in_head(x, y):
    w = half_width(y)
    return w > 0 and abs(x + 0.5 - CX) <= w


SKIN_P = (186, 178, 168)
SKIN_S = (142, 134, 128)
VEIN = (110, 96, 112)
HAIR_D = (34, 28, 24)
HAIR_L = (62, 52, 44)
LIP = (110, 40, 40)
STRIPES = [(156, 54, 46), (156, 54, 46), (200, 180, 146), (88, 74, 104), (200, 180, 146), (120, 44, 40)]


def hairline(x):
    d = abs(x + 0.5 - CX) / 13.0
    return 8.5 + 0.6 * math.sin(x * 0.9) + (5.5 * d ** 3 if d < 0.85 else 2.0)


def build_head(jaw=0, dead=0.0):
    px = {}
    for y in range(SH):
        for x in range(SW):
            sy = y - jaw if y >= 31 else y
            inside = in_head(x, sy)
            neck = 34 <= y <= 41 and abs(x + 0.5 - CX) <= 6 - (1 if y < 37 else 0)
            if y >= 40 and abs(x + 0.5 - CX) <= min(16.5, 9 + (y - 40) * 2.2):
                vneck = abs(x + 0.5 - CX) <= 2.5 + (44 - y) * 0.7 and y < 45
                if vneck:
                    c = mul(SKIN_S, 0.6)
                else:
                    c = STRIPES[(x // 2) % len(STRIPES)]
                    c = mix(c, (70, 62, 50), fbm(x, y, 41) * 0.7)
                    if abs(abs(x + 0.5 - CX) - (3 + (44 - y) * 0.7)) < 1.2 and y < 45:
                        c = mix(c, (230, 220, 200), 0.3)
                    if _hash(x, y, 5) > 0.86:
                        c = mix(c, BLOOD_D, 0.6)
                px[(x, y)] = c
                continue
            if not inside and not neck:
                continue
            if neck and not inside:
                c = mix(SKIN_S, (100, 92, 88), fbm(x, y, 3))
                if (x - CX) in (-3, 2):
                    c = mul(c, 0.8)
                px[(x, y)] = mul(c, 0.7)
                continue

            nx = (x + 0.5 - CX) / 13.0
            ny = (sy - 18) / 19.0
            light = 0.86 - 0.3 * nx - 0.22 * ny
            w = half_width(sy)
            edge = w - abs(x + 0.5 - CX)
            if edge < 1.2:
                light *= 0.66
            elif edge < 2.4:
                light *= 0.85
            c = mix(SKIN_P, SKIN_S, fbm(x, sy, 1) * 1.4 - 0.2)
            m = fbm(x + 40, sy, 2)
            if m > 0.62:
                c = mix(c, (150, 128, 120), (m - 0.62) * 3)
            v = noise(x * 1.0, sy * 3.0, 2.5, 55)
            if abs(v - 0.5) < 0.03 and m > 0.45:
                c = mix(c, VEIN, 0.6)
            if 26 <= sy <= 33 and abs(x + 0.5 - CX) > 7:
                c = mul(c, 0.86)
            c = mul(c, light)

            if sy < hairline(x):
                c = HAIR_L if _hash(x, sy, 17) > 0.75 else HAIR_D
                if edge < 1.2:
                    c = mul(c, 0.7)

            for ex in (11.0, 23.0):
                ddx, ddy = (x + 0.5 - ex) / 3.8, (sy - 19.5) / 2.6
                d2 = ddx * ddx + ddy * ddy
                if d2 < 1.0:
                    c = (52, 36, 38)
                    if d2 < 0.42:
                        lid = 19.5 - 1.2 + dead * 1.6
                        if sy + 0.5 >= lid:
                            c = mix((178, 150, 140), (150, 70, 66), abs(x + 0.5 - ex) / 2.5)
                            if dead < 0.5 and abs(x + 0.5 - ex) < 0.9 and sy == 20:
                                c = (36, 22, 22)
                elif d2 < 1.9:
                    c = mix(c, (70, 52, 56), 0.5)
                if 16 <= sy <= 17 and abs(x + 0.5 - ex) < 4.0 and sy >= hairline(x):
                    c = HAIR_D if sy == 16 else mul(c, 0.7)

            if 20 <= sy <= 26 and x == CX + 1:
                c = mul(c, 0.78)
            if sy == 26 and x in (CX - 2, CX + 2):
                c = (60, 36, 34)
            if sy == 25 and x in (CX - 1, CX):
                c = mix(c, (220, 210, 200), 0.3)

            mw = 4.5
            if abs(x + 0.5 - CX) <= mw + 1:
                if y == 29:
                    c = LIP
                elif abs(x + 0.5 - CX) <= mw:
                    if y == 30:
                        c = (204, 190, 150) if _hash(x, 1, 4) > 0.2 else (40, 10, 10)
                    elif 31 <= y < 31 + jaw + 1:
                        c = (40, 10, 10)
                    elif y == 31 + jaw + 1:
                        c = (176, 160, 124) if _hash(x, 2, 4) > 0.3 else (40, 10, 10)
                    elif y == 32 + jaw + 1:
                        c = LIP
            if y > 32 + jaw and in_head(x, y - jaw) and abs(x + 0.5 - CX) < 6 and _hash(x, 0, 81) > 0.72 and y < 35 + jaw + int(_hash(x, 0, 84) * 3):
                c = BLOOD_D if _hash(x, y, 82) > 0.5 else BLOOD
            if 27 <= y <= 30 and abs(x + 0.5 - CX) <= 6.5 and _hash(x, y, 83) > 0.6:
                c = mix(c, BLOOD, 0.6)
            px[(x, y)] = c

    for (x, y) in [(3, 18), (3, 19), (3, 20), (3, 21), (4, 22), (31, 18), (31, 19), (31, 20), (31, 21), (30, 22)]:
        px[(x, y)] = mul(SKIN_S, 0.8)
    return px


def blank():
    return [[None] * W for _ in range(H)]


def stamp(buf, sprite, ox, oy, mask=None):
    for (x, y), c in sprite.items():
        X, Y = x + ox, y + oy
        if 0 <= X < W and 0 <= Y < H:
            if mask and not mask(X, Y):
                continue
            buf[Y][X] = c


def rotate(buf, ang, px_, py_):
    out = blank()
    ca, sa = math.cos(-ang), math.sin(-ang)
    for Y in range(H):
        for X in range(W):
            dx, dy = X + 0.5 - px_, Y + 0.5 - py_
            sx = dx * ca - dy * sa + px_
            sy = dx * sa + dy * ca + py_
            ix, iy = int(math.floor(sx)), int(math.floor(sy))
            if 0 <= ix < W and 0 <= iy < H:
                out[Y][X] = buf[iy][ix]
    return out


class Particle:
    def __init__(self, x, y, vx, vy, c):
        self.x, self.y, self.vx, self.vy, self.c = x, y, vx, vy, c

    def step(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.35
        self.vx *= 0.96


def ease_in(t):
    return t * t * t


BRAIN = (206, 122, 132)
BRAIN_D = (150, 70, 84)
WOOD = (122, 74, 40)
WOOD_D = (84, 50, 26)
WOOD_L = (156, 102, 60)
GUN = (58, 60, 66)
GUN_L = (110, 114, 122)
GUN_D = (32, 33, 36)


def build_rifle():
    px = {}
    for x in range(0, 26):
        px[(x, 0)] = GUN_L
        px[(x, 1)] = GUN
    px[(0, 0)] = GUN_D
    px[(0, 1)] = GUN_D
    for x in range(2, 5):
        px[(x, -1)] = GUN
        px[(x, -2)] = GUN_D if x in (2, 4) else None
        px[(x, -3)] = GUN
    px[(3, -2)] = GUN_L
    for x in range(10, 13):
        for y in range(-1, 5):
            px[(x, y)] = GUN if x != 12 else GUN_D
    for x in range(12, 46):
        for y in range(2, 6):
            c = WOOD_L if y == 2 else (WOOD_D if y == 5 else WOOD)
            if _hash(x, y, 71) > 0.8:
                c = mul(c, 0.85)
            px[(x, y)] = c
    for x in range(24, 26):
        for y in range(-1, 6):
            px[(x, y)] = GUN
    for x in range(26, 46):
        px[(x, 0)] = GUN_L
        px[(x, 1)] = GUN
    for x in range(30, 34):
        px[(x, -1)] = GUN_D
    return {k: v for k, v in px.items() if v}


RIFLE = build_rifle()


def crater(sprite, cx, cy, r):
    out = {}
    for (x, y), c in sprite.items():
        d = math.hypot(x + 0.5 - cx, y + 0.5 - cy) + _hash(x, y, 41) * 1.6
        if d < r:
            continue
        if d < r + 1.6 and in_head(x, y):
            q = _hash(x, y, 31)
            c = BONE if q > 0.72 else (BRAIN if q > 0.38 else (BRAIN_D if q > 0.18 else BLOOD))
        out[(x, y)] = c
    return out


def frames():
    rnd = random.Random(11)
    heads = {}

    def head(jaw, dead):
        key = (jaw, round(dead, 1))
        if key not in heads:
            heads[key] = build_head(jaw, dead)
        return heads[key]

    ey = HY + 16
    entry_x = int(HX + CX + half_width(16))
    exit_l = (CX - 11, 13)
    muzzle_rest = 54
    idle, aim, after, fall = 14, 8, 18, 16
    shot = idle + aim
    total = shot + after + fall
    behind, front, smoke, decals = [], [], [], {}

    for f in range(total):
        buf = blank()
        h = f - shot
        jaw = [0, 1, 2, 2, 1, 0][(f // 2) % 6] if h < 0 else 2
        sway = round(math.sin(f * 0.45)) if h < 0 else 0
        dead = 0.0 if h < 0 else min(1.0, h / 3)
        jerk = 0
        if 0 <= h < 5:
            jerk = (-3, -2, -1, -1, 0)[h]

        if f < 6:
            mx = None
        elif f < idle:
            t = (f - 5) / (idle - 5)
            mx = int(W + 2 + (muzzle_rest - W - 2) * (1 - (1 - t) ** 3))
        else:
            mx = muzzle_rest
        if 0 <= h < 4:
            mx = muzzle_rest + (4, 3, 2, 1)[h]

        if h == 0:
            for _ in range(150):
                a = rnd.uniform(math.pi * 0.55, math.pi * 1.4)
                sp = rnd.uniform(1.2, 6.0)
                q = rnd.random()
                c = BLOOD if q < 0.42 else (BLOOD_D if q < 0.6 else (BRAIN if q < 0.8 else (BONE if q < 0.93 else BRAIN_D)))
                p = Particle(HX + exit_l[0] + rnd.uniform(-2, 2), HY + exit_l[1] + rnd.uniform(-3, 3),
                             math.cos(a) * sp, math.sin(a) * sp - 1.0, c)
                p.big = c in (BONE, BRAIN) and rnd.random() > 0.45
                (behind if rnd.random() < 0.3 else front).append(p)
            for _ in range(18):
                a = rnd.uniform(-0.8, 0.8)
                sp = rnd.uniform(0.6, 2.2)
                p = Particle(entry_x + 1, ey + rnd.uniform(-1, 1), math.cos(a) * sp, math.sin(a) * sp - 0.8, BLOOD)
                p.big = False
                front.append(p)
            for _ in range(40):
                dx, dy = rnd.randint(-9, 2), rnd.randint(-3, 8)
                decals[(CX + 6 + dx, 16 + dy)] = BLOOD if rnd.random() > 0.4 else BLOOD_D
            for _ in range(8):
                smoke.append([muzzle_rest - 1 + rnd.uniform(-1, 1), ey + rnd.uniform(-1, 1), rnd.uniform(-0.3, 0.1), rnd.uniform(-0.6, -0.2), 1.0])

        ox, oy = HX + sway + jerk, HY

        def draw_parts(ps):
            for p in ps:
                X, Y = int(p.x), int(p.y)
                for dx in range(2 if p.big else 1):
                    for dy in range(2 if p.big else 1):
                        if 0 <= X + dx < W and 0 <= Y + dy < H:
                            buf[Y + dy][X + dx] = p.c

        draw_parts(behind)
        sprite = dict(head(jaw, dead))
        if h >= 0:
            sprite = crater(sprite, exit_l[0], exit_l[1], min(7.0, 3.5 + h * 1.5))
            for k, c in decals.items():
                if k in sprite:
                    sprite[k] = c
            for k in range(min(h, 16)):
                for xx in (CX + 10, CX + 11, CX + 8):
                    yy = 18 + k
                    if (xx, yy) in sprite:
                        sprite[(xx, yy)] = BLOOD if k % 3 else BLOOD_D
            ex = int(CX + half_width(16)) - 1
            for k in ((ex, 15), (ex, 16), (ex - 1, 15), (ex - 1, 16)):
                sprite[k] = (30, 0, 0)
        stamp(buf, sprite, ox, oy)
        draw_parts(front)
        for p in behind + front:
            p.step()
        behind[:] = [p for p in behind if p.y < H + 2]
        front[:] = [p for p in front if p.y < H + 2]

        fs = f - (shot + after)
        if fs >= 0:
            t = fs / (fall - 1)
            e = t * t
            buf = rotate(buf, -e * 0.5, HX + CX, HY + 44)
            drop = int(e * 16)
            if drop:
                buf = [[None] * W for _ in range(drop)] + buf[:H - drop]
            buf = [[mul(c, 1 - 0.75 * t) if c else None for c in row] for row in buf]

        for sm in smoke:
            X, Y = int(sm[0]), int(sm[1])
            if 0 <= X < W and 0 <= Y < H:
                buf[Y][X] = mul((150, 150, 150), sm[4])
            sm[0] += sm[2]
            sm[1] += sm[3]
            sm[4] *= 0.9
        smoke[:] = [sm for sm in smoke if sm[4] > 0.15]

        if mx is not None:
            stamp(buf, RIFLE, mx, ey - 1)
        if h == -1 or h == 0:
            for dx, dy, c in ((-1, 0, (255, 250, 210)), (-2, 0, (255, 220, 120)), (-3, 0, (255, 180, 60)), (-1, -1, (255, 220, 120)),
                              (-1, 1, (255, 220, 120)), (-2, -2, (255, 160, 40)), (-2, 2, (255, 160, 40)), (-4, 0, (240, 140, 40))):
                X, Y = muzzle_rest + dx, ey + dy
                if 0 <= X < W and 0 <= Y < H and h == -1:
                    buf[Y][X] = c
            if h == -1:
                for X in range(entry_x + 1, muzzle_rest - 5):
                    if (X - entry_x) % 3:
                        buf[ey][X] = (255, 230, 150)

        yield buf


def to_ansi(buf):
    lines = []
    for y in range(0, H, 2):
        parts = []
        for x in range(W):
            t, b = buf[y][x], buf[y + 1][x]
            if t and b:
                parts.append(f"\033[38;2;{t[0]};{t[1]};{t[2]}m\033[48;2;{b[0]};{b[1]};{b[2]}m▀")
            elif t:
                parts.append(f"\033[49m\033[38;2;{t[0]};{t[1]};{t[2]}m▀")
            elif b:
                parts.append(f"\033[49m\033[38;2;{b[0]};{b[1]};{b[2]}m▄")
            else:
                parts.append("\033[49m ")
        lines.append("".join(parts) + "\033[0m")
    return lines


def play():
    rows = H // 2
    out = sys.stdout
    out.write("\033[?25l" + "\n" * rows)
    try:
        for buf in frames():
            out.write(f"\033[{rows}F" + "\n".join(to_ansi(buf)) + "\n")
            out.flush()
            time.sleep(1 / FPS)
        time.sleep(0.25)
    finally:
        out.write(f"\033[0m\033[{rows}F\033[J\033[?25h")
        out.flush()
