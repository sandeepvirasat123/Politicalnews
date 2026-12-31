"""Greeting reel and banner (New Year and such): night sky, fireworks, gold year, confetti, the anchor in a party hat."""
import math
import random

import cairocffi as C
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import poster
from reel import FPS, H, INK, RH, RW, RX, RY, W, YELLOW, Film, bgr, font

COLS = [(80, 200, 255), (140, 110, 255), (255, 190, 90), (150, 255, 170), (255, 130, 230), (120, 235, 255)]  # BGR


def sky(w, h):
    stops = [(0, (18, 10, 58)), (.45, (62, 18, 110)), (.8, (150, 32, 110)), (1, (240, 110, 80))]
    y = np.linspace(0, 1, h)
    im = np.stack([np.interp(y, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)], -1)
    im = np.repeat(im[:, None], w, 1).astype(np.uint8)
    im, rnd = Image.fromarray(im), random.Random(8)
    d = ImageDraw.Draw(im)
    for _ in range(150):
        x, yy, r = rnd.randrange(w), rnd.randrange(int(h * .7)), rnd.choice([1, 1, 2, 3])
        d.ellipse([x - r, yy - r, x + r, yy + r], fill=(255, 240, 220))
    return im


def gold(text, size):
    """Gold letters with a dark edge and a glow, as RGBA."""
    f = font(size, True)
    x0, y0, x1, y1 = ImageDraw.Draw(Image.new("L", (8, 8))).textbbox((0, 0), text, font=f)
    p = 60
    w, h = x1 - x0 + 2 * p, y1 - y0 + 2 * p
    m, edge = Image.new("L", (w, h), 0), Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text((p - x0, p - y0), text, font=f, fill=255)
    ImageDraw.Draw(edge).text((p - x0, p - y0), text, font=f, fill=255, stroke_width=12, stroke_fill=255)
    out = Image.new("RGBA", (w, h), (255, 190, 60, 0))
    out.putalpha(edge.filter(ImageFilter.GaussianBlur(20)).point(lambda v: int(v * .75)))
    out.paste((74, 26, 8, 255), (0, 0), edge)
    ys = np.clip((np.arange(h) - p) / max(1, h - 2 * p), 0, 1)
    st = [(0, (255, 250, 205)), (.45, (255, 205, 60)), (.52, (214, 130, 10)), (.75, (255, 196, 50)), (1, (255, 240, 170))]
    g = np.stack([np.interp(ys, [s[0] for s in st], [s[1][c] for s in st]) for c in range(3)], -1)
    out.paste(Image.fromarray(np.repeat(g[:, None], w, 1).astype(np.uint8)), (0, 0), m)
    return out


class Party(Film):
    def __init__(self, r, a, sr, times):
        super().__init__(r, a, sr, times)
        self.night = bgr(sky(W, H))
        self.label = "नया साल"
        self.head = [self.header(0, "#1A0B3E")]
        rnd = random.Random(27)
        self.bursts, t = [], -1.1
        while t < self.dur:
            self.bursts.append((t, rnd.randrange(110, W - 110), rnd.randrange(170, 900), rnd.uniform(230, 400), rnd.choice(COLS), rnd.randrange(99)))
            t += rnd.uniform(.35, .75)
        self.bits = [(rnd.randrange(W), rnd.randrange(H), rnd.uniform(110, 230), rnd.uniform(0, 6), rnd.choice(COLS), rnd.randrange(9, 17)) for _ in range(46)]

    def desk(self, deep):
        im = Image.new("RGB", (W, H), "#1A0B3E")
        d = ImageDraw.Draw(im)
        d.rectangle([0, 1640, W, 1654], fill=YELLOW)
        d.text((W / 2, 1724), "@khabardonotaraf", font=font(56), fill="white", anchor="mm")
        d.text((W / 2, 1800), "AI से बनाया गया वीडियो  |  AI-GENERATED", font=font(36), fill=YELLOW, anchor="mm")
        return im

    def make_strips(self, i, s):
        big = [ln for ln in s["lines"] if ln[2] == "gold"]
        if not big:
            return super().make_strips(i, s)
        g = gold(big[0][0], 390)
        rest = super().make_strips(i, s | {"lines": [ln for ln in s["lines"] if ln[2] != "gold"]})
        low = min(p[1 + 1] for p in rest)
        return [(self.premult(g), (W - g.width) // 2, 232, 0)] + [(p, x, y - low + 610, w) for p, x, y, w in rest]

    def sparks(self, f, t):
        """Fireworks, drawn small, blurred for the glow, then added to the picture as light."""
        q = np.zeros((H // 2, W // 2, 3), np.uint8)
        for t0, x, y, rad, col, seed in self.bursts:
            u = (t - t0) / 1.7
            if not 0 < u < 1:
                continue
            grow, fade = 1 - (1 - u) ** 3, (1 - u) ** .8 * min(1, u * 5)
            c = tuple(int(v * fade) for v in col)
            for n in range(34):
                an = n * math.tau / 34 + seed
                far = rad * (1 if n % 2 else .68)
                a, b = far * max(0, grow - .2), far * grow
                pt = lambda z: (int((x + math.cos(an) * z) / 2), int((y + math.sin(an) * z + 130 * u * u) / 2))
                cv2.line(q, pt(a), pt(b), c, 2, cv2.LINE_AA)
                cv2.circle(q, pt(b), 3, tuple(int(255 * fade * .6 + v * .4) for v in c), -1, cv2.LINE_AA)
        q = cv2.add(q, cv2.resize(cv2.GaussianBlur(cv2.resize(q, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), (0, 0), 2.5), (W // 2, H // 2)))
        return cv2.add(f, cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR))

    def confetti(self, f, t):
        for x, y, v, ph, col, z in self.bits:
            yy, xx, an = (y + v * t) % (H - 280), x + 30 * math.sin(t * 1.6 + ph), t * 2.4 + ph
            w = z * abs(math.cos(t * 3 + ph)) + 3
            pts = [(xx + a * w * math.cos(an) - b * z * math.sin(an), yy + a * w * math.sin(an) + b * z * math.cos(an)) for a, b in ((-1, -.6), (1, -.6), (1, .6), (-1, .6))]
            cv2.fillConvexPoly(f, np.int32(pts), col, cv2.LINE_AA)

    def hat(self, fr):
        t, m = fr / FPS, self.op[fr]
        s = C.ImageSurface(C.FORMAT_ARGB32, RW, 330)
        c = C.Context(s)
        c.translate(400, 650 + 200 + 7 * math.sin(t * 2.1))  # the same swing as the anchor's body
        c.rotate(.028 * math.sin(t * 1.7) + .012 * math.sin(t * 4.1))
        c.translate(-118, -10 * m - 556)
        c.rotate(-.16)
        c.scale(.68, .68)
        c.move_to(-105, 6), c.line_to(0, -205), c.line_to(105, 6), c.close_path()
        path = c.copy_path()
        c.set_source_rgb(.93, .2, .47), c.fill()
        c.save(), c.append_path(path), c.clip()
        for k in range(5):
            c.move_to(-130, -10 - k * 52), c.line_to(130, -62 - k * 52)
            c.set_source_rgb(1, .82, .25), c.set_line_width(20), c.stroke()
        c.restore()
        c.append_path(path), c.set_source_rgb(*self.hx(INK)), c.set_line_width(10), c.set_line_join(C.LINE_JOIN_ROUND), c.stroke()
        for k in range(9):
            c.arc(-104 + k * 26, 6, 19, 0, math.tau), c.set_source_rgb(1, 1, 1), c.fill()
        for k in range(12):
            c.move_to(0, -205), c.line_to(math.cos(k * math.tau / 12) * 32, -205 + math.sin(k * math.tau / 12) * 32)
            c.set_source_rgb(1, .86, .3), c.set_line_width(9), c.set_line_cap(C.LINE_CAP_ROUND), c.stroke()
        return np.frombuffer(s.get_data(), np.uint8).reshape(330, RW, 4).copy()

    def anchor(self, f, fr, x, y):
        self.blend(f, self.mascot(fr), x, y)
        self.blend(f, self.hat(fr), x, y - 200)

    def frame(self, fr):
        t = fr / FPS
        i, loc = self.scene(t)
        f = self.sparks(self.night, t)
        self.confetti(f, t)
        n = len(self.S)
        for q, (a, b) in enumerate(self.T):
            x0, x1 = 50 + q * (W - 100) // n + 4, 50 + (q + 1) * (W - 100) // n - 4
            cv2.rectangle(f, (x0, 104), (x1, 114), (150, 130, 150), -1)
            part = min(1, max(0, (t - a) / (b - a)))
            if part:
                cv2.rectangle(f, (x0, 104), (x0 + int((x1 - x0) * part), 114), (63, 210, 255), -1)
        self.blend(f, self.head[0], 0, 130)
        for pic, px, py, wait in self.strips[i]:
            p = 1 if i == 0 else min(1, (loc - wait) / .34)
            if p > 0:
                self.blend(f, pic, int(px + (1 - (1 if i == 0 else self.spring(p))) * W * .9), py)
        size = max(8, int(420 * (max(.05, self.spring(loc / .45)) if i else 1)))
        ic = self.icons[i]
        m = cv2.warpAffine(ic, np.float32([[size / ic.shape[1], 0, 0], [0, size / ic.shape[0], 0]]), (size, size), flags=cv2.INTER_LINEAR)
        self.blend(f, m, int(815 - size / 2), int(1385 + 14 * math.sin(t * 1.9) - size / 2))
        self.anchor(f, fr, RX, RY)
        f[1640:] = self.foot
        return f

    def music(self, a, sr):
        """Soft bells under the voice, made here from plain sine waves."""
        n = int(self.dur * sr) + sr
        out = np.zeros(n)
        chords = [(261.6, 329.6, 392, 523.3), (196, 293.7, 392, 493.9), (220, 329.6, 440, 523.3), (174.6, 261.6, 349.2, 440)]
        step, long = .24, int(1.3 * sr)
        tt = np.arange(long) / sr
        for k in range(int(self.dur / step)):
            fq = 2 * chords[(k // 8) % 4][(0, 2, 1, 3, 2, 3, 1, 2)[k % 8]]
            note = np.exp(-4.2 * tt) * (np.sin(math.tau * fq * tt) + .35 * np.sin(math.tau * 2 * fq * tt) + .12 * np.sin(math.tau * 3 * fq * tt)) * np.minimum(1, tt / .004)
            at = int(k * step * sr)
            out[at:at + long] += note[:max(0, min(long, n - at))] * (1 if k % 8 == 0 else .7)
        end = np.minimum(1, np.maximum(0, (self.dur - np.arange(n) / sr) / 1.2))
        out = out / np.abs(out).max() * .13 * end
        mix = np.zeros(n)
        mix[:len(a)] = a[:n]
        mix += out
        return mix / max(1, np.abs(mix).max() / .95)


def banner(film, s):
    """The 1080x1350 picture post."""
    f = np.zeros((H, W, 3), np.uint8)
    f[:1350] = bgr(sky(W, 1350))
    film.bursts = [(0, 190, 250, 400, COLS[1], 1), (.1, 905, 215, 420, COLS[0], 2), (-.1, 540, 120, 330, COLS[2], 3), (.05, 110, 760, 300, COLS[3], 4), (0, 985, 730, 320, COLS[4], 5)]
    f = film.sparks(f, .75)
    film.confetti(f, 1.0)
    im = Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([W / 2 - 215, 38, W / 2 + 215, 118], 40, fill="white")
    d.text((W / 2, 80), "खबर दोनों तरफ", font=font(50, True), fill=INK, anchor="mm")
    g = gold(s["year"], 430)
    im.paste(g, ((W - g.width) // 2, 96), g)
    d = ImageDraw.Draw(im)
    for text, y, z, col in ((s["line1"], 510, 92, "white"), (s["line2"], 624, 104, YELLOW)):
        d.text((W / 2, y + 5), text, font=font(z, True), fill="#1A0B3E", anchor="mm", stroke_width=12, stroke_fill="#1A0B3E")
        d.text((W / 2, y), text, font=font(z, True), fill=col, anchor="mm")
    f = bgr(im)
    small = lambda pic, k: cv2.resize(pic, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    fr = int(FPS * (film.T[0][0] + .9))
    film.blend(f, small(film.mascot(fr), .84), 200, 752)
    film.blend(f, small(film.hat(fr), .84), 200, 752 - 168)
    film.blend(f, small(film.icon("party-popper"), .72), 745, 930)
    film.blend(f, small(film.icon("wrapped-gift"), .66), 56, 942)
    im = Image.fromarray(cv2.cvtColor(f[:1350], cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 1200, W, 1350], fill="#1A0B3E")
    d.rectangle([0, 1200, W, 1210], fill=YELLOW)
    d.text((W / 2, 1256), s["wish"], font=font(46, True), fill="white", anchor="mm")
    d.text((W / 2, 1316), "@khabardonotaraf", font=font(38, True), fill=YELLOW, anchor="mm")
    return im
