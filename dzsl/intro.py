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
    if w <= 0:
        return False
    d = abs(x + 0.5 - CX)
    if d > w - 1.5 and _hash(x, y, 77) > 0.72:
        return False
    if x > CX and 14 <= y <= 16 and d > w - 1.2:
        return False
    return d <= w


def build_head(jaw=0, dead=0.0):
    px = {}
    for y in range(SH):
        for x in range(SW):
            sy = y
            if y >= 31:
                sy = y - jaw
            inside = in_head(x, sy)
            neck = 35 <= y <= 41 and abs(x + 0.5 - CX) <= 6 - (1 if y < 37 else 0)
            if y >= 40:
                if abs(x + 0.5 - CX) <= min(16.5, 9 + (y - 40) * 2.2):
                    v = abs(x + 0.5 - CX) <= 2 + (44 - y) * 0.6 and y < 44
                    if v:
                        c = mul(SKIN_B, 0.55)
                    else:
                        n = fbm(x, y, 41)
                        c = mix(CLOTH, CLOTH_D, n * 1.4 - 0.2)
                        if _hash(x, y, 5) > 0.88:
                            c = mul(c, 0.6)
                    px[(x, y)] = c
                    continue
            if not inside and not neck:
                continue
            if neck and not inside:
                n = fbm(x, y, 3)
                c = mix(SKIN_B, ROT, n - 0.2)
                if (x - CX) in (-3, 2) and y < 40:
                    c = mul(c, 0.7)
                px[(x, y)] = mul(c, 0.65)
                continue

            nx = (x + 0.5 - CX) / 13.0
            ny = (sy - 18) / 19.0
            light = 0.78 - 0.32 * nx - 0.28 * ny
            w = half_width(sy)
            edge = w - abs(x + 0.5 - CX)
            if edge < 1.2:
                light *= 0.62
            elif edge < 2.4:
                light *= 0.82
            n = fbm(x, sy, 1)
            c = mix(SKIN_A, SKIN_B, n * 1.5 - 0.2)
            c = mix(c, (118, 110, 70), max(0.0, fbm(x, sy, 31) - 0.5) * 2)
            r = fbm(x + 40, sy, 2)
            if r > 0.5:
                c = mix(c, BRUISE, (r - 0.5) * 3.5)
            if r > 0.62:
                c = mix(c, ROT, (r - 0.62) * 5)
            if r > 0.7 and 6 < sy < 34:
                c = WOUND if _hash(x, sy, 3) > 0.4 else mul(WOUND, 0.55)
            v = noise(x * 1.0, sy * 3.0, 2.5, 55)
            if abs(v - 0.5) < 0.035 and r > 0.4:
                c = mul(BRUISE, 0.6)
            if _hash(x, sy, 61) > 0.93:
                c = mul(c, 0.7)
            c = mul(c, light)

            dx, dy = x + 0.5 - 10.5, sy - 8.5
            dd = dx * dx / 22 + dy * dy / 12
            if dd < 1:
                c = BONE if _hash(x, sy, 9) > 0.18 else BONE_D
                c = mul(c, 0.85 + 0.25 * (-dx / 5))
                if (x, sy) in ((9, 7), (10, 8), (11, 8), (12, 9), (10, 10)):
                    c = mul(BONE_D, 0.55)
            elif dd < 1.7:
                c = WOUND if _hash(x, sy, 11) > 0.45 else ROT

            for ex in (11.0, 23.0):
                ddx, ddy = (x + 0.5 - ex) / 3.6, (sy - 19.5) / 2.4
                d2 = ddx * ddx + ddy * ddy
                if d2 < 1.0:
                    c = SOCKET
                    if d2 < 0.45:
                        lid = 19.5 - 1.6 + dead * 1.4
                        if sy + 0.5 >= lid:
                            c = mix(EYE_W, (120, 120, 100), (x + 0.5 - ex + 1) / 3)
                            if dead < 0.5 and abs(x + 0.5 - ex - 0.3) < 0.9 and sy == 20:
                                c = EYE_P
                elif d2 < 1.6:
                    c = mix(c, SOCKET, 0.55)
                if 16 <= sy <= 17 and abs(x + 0.5 - ex) < 4.2:
                    c = mul(c, 0.7)

            if 24 <= sy <= 27:
                hw = 0.5 + (27 - sy) * -0.3 + 1.6
                if abs(x + 0.5 - CX) <= hw:
                    c = MOUTH if sy > 24 else mul(c, 0.6)
                    if sy >= 26 and x + 0.5 == CX:
                        c = BONE_D

            mw = 6.5
            if abs(x + 0.5 - CX) <= mw:
                if y == 29:
                    c = mul(c, 0.55)
                elif y == 30:
                    c = (TOOTH if (x % 2 == 0) else TOOTH_D) if _hash(x, 1, 4) > 0.25 else MOUTH
                elif 31 <= y < 31 + jaw + 1:
                    c = MOUTH
                elif y == 31 + jaw + 1 and abs(x + 0.5 - CX) <= mw - 1:
                    c = (TOOTH_D if (x % 2) else TOOTH) if _hash(x, 2, 4) > 0.3 else MOUTH
            hx, hy = (x + 0.5 - 25.0) / 3.2, (y - 29.5) / 2.6
            if hx * hx + hy * hy < 1 and y >= 27:
                if y in (29, 30):
                    c = BONE if x % 2 else BONE_D
                elif y == 31 + jaw + 1:
                    c = TOOTH_D if x % 2 else TOOTH
                else:
                    c = MOUTH
            elif hx * hx + hy * hy < 1.6 and y >= 26:
                c = WOUND if _hash(x, y, 13) > 0.4 else ROT
            if x == 22 and 32 + jaw <= y <= 36 + jaw and in_head(x, y - jaw):
                c = BLOOD_D

            px[(x, y)] = c

    for x in range(SW):
        if _hash(x, 0, 21) > 0.55 and abs(x + 0.5 - CX) < 12:
            top = 3
            while top < SH and not in_head(x, top):
                top += 1
            ln = 1 + int(_hash(x, 1, 22) * 3)
            for k in range(-1, ln):
                yy = top + k
                if 0 <= yy < SH and not (6 <= yy <= 11 and 6 <= x <= 15):
                    px[(x, yy)] = HAIR
    for (x, y) in [(3, 18), (3, 19), (3, 20), (3, 21), (4, 22), (2, 19), (2, 20)]:
        px[(x, y)] = mul(SKIN_B, 0.6)
    for (x, y) in [(31, 19), (31, 20), (32, 20)]:
        px[(x, y)] = mul(WOUND, 0.7)
    return px


STEEL_D = (44, 46, 52)
STEEL = (70, 74, 82)
BEVEL = (130, 136, 146)
EDGE = (210, 216, 224)
GUARD = (58, 60, 64)
GRIP = (36, 38, 30)
GRIP_L = (62, 64, 50)
POMMEL = (80, 82, 86)

def build_knife():
    px = {}
    for x in range(0, 30):
        top = 4.5 - x * 3.5 / 10 if x < 10 else 1
        bot = 7 if x >= 4 else 5.2 + x * 0.45
        for y in range(int(math.ceil(top)), int(bot) + 1):
            depth = bot - y
            if depth < 0.6:
                c = EDGE
            elif depth < 2.0:
                c = BEVEL
            elif y == int(math.ceil(top)):
                c = STEEL_D
            else:
                c = STEEL
            if x < 10 and y == int(math.ceil(top)):
                c = BEVEL
            if 20 <= x <= 24 and 3 <= y <= 4 and not (x in (20, 24) and y in (3, 4)):
                c = None
            if c:
                px[(x, y)] = c
        if 12 <= x <= 25 and x % 2 == 0:
            px[(x, 0)] = STEEL_D
    for y in range(-1, 10):
        px[(30, y)] = GUARD
        px[(31, y)] = mul(GUARD, 0.75)
    for (x, y) in [(29, -2), (29, -3), (30, -4), (31, -4), (32, -3), (32, -2)]:
        px[(x, y)] = POMMEL
    for x in range(32, 46):
        for y in range(2, 7):
            c = GRIP if (x - 32) % 3 == 0 else (GRIP_L if y == 3 else mix(GRIP, GRIP_L, 0.45))
            if y in (2, 6):
                c = mul(c, 0.7)
            px[(x, y)] = c
    for y in range(1, 8):
        px[(46, y)] = POMMEL
        px[(47, y)] = mul(POMMEL, 0.7)
    px[(47, 3)] = STEEL_D
    px[(47, 4)] = STEEL_D
    return px


KNIFE = build_knife()
KNIFE_Y = 12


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


def frames():
    rnd = random.Random(7)
    heads = {}

    def head(jaw, dead):
        key = (jaw, round(dead, 1))
        if key not in heads:
            heads[key] = build_head(jaw, dead)
        return heads[key]

    def head_right_edge(y):
        sy = y - HY
        w = half_width(sy)
        return HX + CX + w

    entry_x = int(head_right_edge(KNIFE_Y + 4))
    tip_rest = entry_x - 9
    decals = {}
    particles = []
    drips = []

    idle = 18
    fly = 7
    after = 10
    fall = 16
    total = idle + fly + after + fall

    for f in range(total):
        buf = blank()
        sway = round(math.sin(f * 0.45) * 1.0)
        jaw = [0, 1, 2, 2, 1, 0][(f // 2) % 6] if f < idle + fly else 2
        dead = 0.0
        knife_x = None
        shake = (0, 0)

        if f < idle:
            pass
        elif f < idle + fly:
            t = (f - idle + 1) / fly
            knife_x = int(W + 2 + (tip_rest - W - 2) * ease_in(t))
            if f == idle + fly - 1:
                knife_x = tip_rest
        else:
            knife_x = tip_rest
            dead = min(1.0, (f - idle - fly) / 4)
            sway = 0

        if f == idle + fly - 1:
            ex, ey = entry_x, KNIFE_Y + 4
            for _ in range(70):
                a = rnd.uniform(-2.4, 0.9)
                s = rnd.uniform(0.6, 3.6)
                particles.append(Particle(ex + 1, ey + rnd.uniform(-1.5, 1.5), math.cos(a) * s + 0.8, math.sin(a) * s - 1.2,
                                          BLOOD if rnd.random() > 0.35 else BLOOD_D))
            for _ in range(26):
                dx = rnd.randint(-7, 1)
                dy = rnd.randint(-5, 5)
                if dx * dx / 2 + dy * dy < 22:
                    decals[(ex + dx - HX, ey + dy - HY)] = BLOOD if rnd.random() > 0.4 else BLOOD_D
            drips.extend([[ex - HX - 1, ey - HY + 2, 0.0], [ex - HX - 3, ey - HY + 3, 0.0], [ex - HX, ey - HY + 1, 0.0]])

        hit = f - (idle + fly - 1)
        if 0 <= hit < 4:
            shake = (rnd.choice((-1, 1)), rnd.choice((-1, 0, 1)))
            sway = -1 if hit < 2 else 0

        for d in drips:
            if hit >= 1:
                d[2] += 0.5
            for k in range(int(d[2])):
                xx, yy = d[0], d[1] + k
                if 0 <= yy < SH and in_head(xx, yy):
                    decals[(xx, yy)] = BLOOD_D if k % 3 else BLOOD

        hsprite = dict(head(jaw, dead))
        for k, c in decals.items():
            if k in hsprite:
                hsprite[k] = c

        ox = HX + sway + shake[0]
        oy = HY + shake[1]
        stamp(buf, hsprite, ox, oy)

        if knife_x is not None:
            def outside(X, Y, ox=ox, oy=oy):
                sx, sy = X - ox, Y - oy
                return not (in_head(sx, sy) and sx < CX + half_width(sy) - 0.2) or knife_x > entry_x
            stamp(buf, KNIFE, knife_x + sway + shake[0], KNIFE_Y + shake[1], outside)
            if knife_x == tip_rest:
                for dy in (2, 3, 4, 5, 6):
                    X = entry_x + sway + shake[0]
                    if 0 <= X < W:
                        buf[KNIFE_Y + dy + shake[1]][X] = BLOOD_D

        fs = f - (idle + fly + after)
        if fs >= 0:
            t = fs / (fall - 1)
            e = t * t
            ang = -e * 0.45
            buf = rotate(buf, ang, HX + CX, HY + 44)
            drop = int(e * 14)
            if drop:
                buf = [[None] * W for _ in range(drop)] + buf[:H - drop]
            dim = 1 - 0.75 * t
            buf = [[mul(c, dim) if c else None for c in row] for row in buf]

        for p in particles:
            X, Y = int(p.x), int(p.y)
            if 0 <= X < W and 0 <= Y < H:
                buf[Y][X] = p.c
            p.step()
        particles[:] = [p for p in particles if p.y < H + 2]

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
