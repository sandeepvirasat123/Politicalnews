"""Draws the 1080x1350 news poster with free-licence illustrations. Never news photos or pictures of real people."""
import io
import math
import os
import re

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, features

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, M = 1080, 1350, 60
INK, YELLOW, PAPER = "#14213D", "#FFD23F", "#FBF7EF"
# label, bright colour, deep colour, default pictures
CATS = {
    "money": ("पैसा", "#12B886", "#04503F", ["rupee-coin", "rupee-notes", "chart-increasing"]),
    "business": ("कारोबार", "#12A5B8", "#063F5C", ["chart-increasing", "office-building", "rupee-coin"]),
    "scheme": ("सरकारी योजना", "#F77F00", "#8A2C02", ["classical-building", "rupee-coin", "clipboard"]),
    "jobs": ("नौकरी", "#3D7BFF", "#14247A", ["briefcase", "memo", "man-office-worker"]),
    "education": ("शिक्षा", "#5B6CFF", "#2A1A86", ["graduation-cap", "books", "pencil"]),
    "tech": ("मोबाइल और टेक", "#8B4DFF", "#33107A", ["mobile-phone", "robot", "gear"]),
    "science": ("विज्ञान", "#0FA3B1", "#0B3C5D", ["rocket", "test-tube", "light-bulb"]),
    "weather": ("मौसम", "#2E9BFF", "#0B3A78", ["cloud-with-rain", "thermometer", "umbrella-with-rain-drops"]),
    "sports": ("खेल", "#FF5A3C", "#8A1230", ["trophy", "cricket-game", "sports-medal"]),
    "good_news": ("अच्छी खबर", "#FF4F8B", "#7A1060", ["party-popper", "star", "sparkles"]),
    "world": ("दुनिया", "#1C9CD8", "#0A2F66", ["globe-showing-asia-australia", "world-map", "newspaper"]),
    "politics": ("राजनीति", "#7C5CFF", "#2B1670", ["microphone", "classical-building", "newspaper"]),
    "election": ("चुनाव", "#7C5CFF", "#2B1670", ["ballot-box-with-ballot", "clipboard", "megaphone"]),
    "religion": ("समाज", "#2F8FA8", "#123F55", ["busts-in-silhouette", "newspaper", "handshake"]),
    "crime": ("अपराध", "#D6404F", "#4A0D1E", ["police-car-light", "balance-scale", "magnifying-glass-tilted-left"]),
    "accident": ("हादसा", "#D6404F", "#4A0D1E", ["warning", "police-car-light", "hospital"]),
    "other": ("देश", "#1C9CD8", "#14247A", ["newspaper", "megaphone", "world-map"]),
}
SERIOUS = ("politics", "election", "religion", "crime", "accident")  # no cheerful pictures
CHEERFUL = {"party-popper", "sparkles", "star", "fireworks", "trophy", "wrapped-gift", "rocket", "baby", "hundred-points", "kite"}
ICONS = sorted(f[:-5] for f in os.listdir(os.path.join(HERE, "assets", "icons")) if f.endswith(".webp"))


def font(size, heavy=False):
    if not features.check("raqm"):
        raise RuntimeError("Pillow has no RAQM here: Hindi letters would be drawn wrongly (install libfribidi0)")
    return ImageFont.truetype(os.path.join(HERE, "fonts", f"Mukta-{'ExtraBold' if heavy else 'Bold'}.ttf"),
                              size, layout_engine=ImageFont.Layout.RAQM)


def wrap(d, text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = f"{cur} {w}".strip()
        if cur and d.textlength(t, font=f) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + ([cur] if cur else [])


def fit(d, text, width, height, big, small, heavy=False, lead=1.32):
    """Largest size at which the whole text fits the box; None if it never does."""
    for size in range(big, small - 1, -2):
        f = font(size, heavy)
        lines = wrap(d, text, f, width)
        if len(lines) * size * lead <= height and all(d.textlength(x, font=f) <= width for x in lines):
            return f, lines, int(size * lead)
    return None


def draw_lines(d, x, y, fitted, fill, accent=None):
    f, lines, step = fitted
    space = d.textlength(" ", font=f)
    for ln in lines:
        cx = x
        for w in ln.split():  # numbers and amounts stand out
            d.text((cx, y), w, font=f, fill=accent if accent and re.search(r"[\d₹%]", w) else fill, anchor="la")
            cx += d.textlength(w, font=f) + space
        y += step
    return y


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def background(bright, deep):
    ramp = Image.linear_gradient("L").resize((W, H))
    im = Image.composite(Image.new("RGB", (W, H), deep), Image.new("RGB", (W, H), bright), ramp)
    rays = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(rays)
    cx, cy = 640, 400
    for k in range(18):
        a, b = math.radians(k * 20), math.radians(k * 20 + 10)
        d.polygon([(cx, cy), (cx + 1700 * math.cos(a), cy + 1700 * math.sin(a)), (cx + 1700 * math.cos(b), cy + 1700 * math.sin(b))], fill=34)
    fade = ImageChops.invert(Image.linear_gradient("L").resize((W, 700)))
    rays.paste(ImageChops.multiply(rays.crop((0, 0, W, 700)), fade), (0, 0))
    rays.paste(0, (0, 700, W, H))
    im.paste((255, 255, 255), (0, 0), rays)
    glow = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(glow).ellipse([(cx - 330) / 4, (cy - 300) / 4, (cx + 330) / 4, (cy + 300) / 4], fill=120)
    im.paste((255, 255, 255), (0, 0), glow.filter(ImageFilter.GaussianBlur(28)).resize((W, H)))
    dots = ImageDraw.Draw(im, "RGBA")
    for r in range(7):
        for c in range(7 - r):
            for x, y in ((24 + c * 26, 170 + r * 26), (W - 24 - c * 26, 560 - r * 26)):
                dots.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 255, 255, 80))
    return im


def picture(im, name, cx, cy, size, angle=0):
    folder = "" if name.startswith("khabri") else "icons"
    p = Image.open(os.path.join(HERE, "assets", folder, name + ".webp")).convert("RGBA")
    p = p.resize((size, round(size * p.height / p.width)), Image.LANCZOS)
    if angle:
        p = p.rotate(angle, Image.BICUBIC, expand=True)
    x, y = round(cx - p.width / 2), round(cy - p.height / 2)
    pad = Image.new("L", (p.width + 80, p.height + 80), 0)
    pad.paste(p.getchannel("A").point(lambda v: v * 90 // 255), (40, 40))
    im.paste((8, 12, 32), (x - 40, y - 18), pad.filter(ImageFilter.GaussianBlur(14)))
    im.paste(p, (x, y), p)


def choose(story):
    """Up to 3 pictures: what the writer picked, then the category's own ones."""
    cat = story["category"] if story["category"] in CATS else "other"
    ok = [n for n in story.get("icons") or [] if n in ICONS and not (cat in SERIOUS and n in CHEERFUL)]
    return list(dict.fromkeys(ok + CATS[cat][3]))[:3]


def balance(d, text, fitted, width):
    """Same size and number of lines, but no lonely last word."""
    f, lines, step = fitted
    best, w = lines, width - 20
    while w > width * .5:
        t = wrap(d, text, f, w)
        if len(t) != len(lines) or any(d.textlength(x, font=f) > w for x in t):
            break
        best, w = t, w - 20
    return f, best, step


def fit_points(d, text, width, height, big, small):
    """One point per sentence, at the largest size that fits; None if it never does."""
    parts = [s.strip() for s in re.findall(r"[^।?!]+[।?!]*[\"'”’)]*", text) if s.strip()]
    for size in range(big, small - 1, -2):
        f = font(size)
        pts = [wrap(d, s, f, width) for s in parts]
        step, gap = int(size * 1.3), int(size * .45)
        total = sum(map(len, pts)) * step + gap * (len(pts) - 1)
        if total <= height and all(d.textlength(x, font=f) <= width for p in pts for x in p):
            return f, pts, step, gap, total
    return None


def mix(a, b, k):
    return tuple(round(x * (1 - k) + y * k) for x, y in zip(rgb(a) if isinstance(a, str) else a, rgb(b) if isinstance(b, str) else b))


def sunny(story, cat):
    """Two looks take turns so the page does not repeat itself. Serious news always gets the calm dark one."""
    return cat not in SERIOUS and sum(map(ord, story["headline"])) % 2 == 0


def stage(bright, deep, sun):
    """The coloured upper part: slanting bands of colour, a big disc for the pictures, soft dots."""
    lo, hi = ("#FFC21A", "#FFE169") if sun else (deep, mix(deep, bright, .55))
    ramp = Image.linear_gradient("L").rotate(35, Image.BICUBIC, expand=True).crop((95, 95, 253, 253)).resize((W, H), Image.BICUBIC)
    im = Image.composite(Image.new("RGB", (W, H), hi), Image.new("RGB", (W, H), lo), ramp)
    layer = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(-2, 9):
        x = k * 420
        d.polygon([(x, 0), (x + 190, 0), (x - 760, 1900), (x - 950, 1900)], fill=(255, 255, 255, 60 if sun else 16))
    disc = rgb(bright) if sun else mix(bright, "#FFFFFF", .12)
    d.ellipse([1256, 1096, 1904, 1744], fill=disc + (255,))
    d.ellipse([1228, 1068, 1932, 1772], outline=(255, 255, 255, 150 if sun else 90), width=10)
    for r in range(6):
        for c in range(9):
            x, y = 90 + c * 52, 1230 + r * 52
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(rgb(deep) + (45,)) if sun else (255, 255, 255, 45))
    layer = layer.resize((W, H), Image.LANCZOS)
    im.paste(layer, (0, 0), layer)
    return im


def make_poster(story, cfg, date_text):
    """Full colour top with a big headline and large pictures, then a white sheet with numbered points."""
    cat = story["category"] if story["category"] in CATS else "other"
    label, bright, deep, _ = CATS[cat]
    tone = "#%02X%02X%02X" % mix(bright, deep, .6)  # dark enough to read on white
    sun = sunny(story, cat)
    im = stage(bright, deep, sun)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([M - 16, 40, M + 386, 118], 39, fill=INK if sun else "white")
    d.text((M + 185, 81), "खबर दोनों तरफ", font=font(48, True), fill="white" if sun else INK, anchor="mm")
    f = font(42, True)
    w = d.textlength(label, font=f)
    d.rounded_rectangle([W - M - w - 44, 40, W - M + 16, 118], 39, fill=deep if sun else YELLOW)
    d.text((W - M - 14 - w / 2, 81), label, font=f, fill="white" if sun else INK, anchor="mm")

    # headline: numbers and amounts in a coloured box
    head = fit(d, story["headline"], W - 2 * M, 384, 120, 50, True, 1.2)
    if not head:
        raise ValueError("headline too long for the poster")
    f, lines, step = balance(d, story["headline"], head, W - 2 * M)
    y, space = 138 + (384 - len(lines) * step) / 2, d.textlength(" ", font=f)
    for ln in lines:
        x = M
        for word in ln.split():
            ww, num = d.textlength(word, font=f), re.search(r"[\d₹%]", word)
            if num:
                d.rounded_rectangle([x - 8, y + step * .17, x + ww + 8, y + step * 1.0], 14, fill=deep if sun else YELLOW)
            d.text((x, y), word, font=f, fill=("white" if sun else INK) if num else (INK if sun else "white"), anchor="la")
            x += ww + space
        y += step

    # white sheet, then the pictures standing on its edge
    shade = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shade).rounded_rectangle([0, 806, W, H + 80], 60, fill=120)
    im.paste((8, 12, 32), (0, 0), shade.filter(ImageFilter.GaussianBlur(16)))
    pics = choose(story)
    picture(im, pics[1], 180, 694, 206, 9)
    picture(im, pics[2], 446, 680, 186, -7)
    picture(im, pics[0], 790, 688, 290, -4)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 822, W, H + 80], 60, fill="white")
    d.rounded_rectangle([W / 2 - 70, 838, W / 2 + 70, 848], 5, fill=bright)

    top, bottom, other = 862, 1246, story.get("other_side", "")
    if other:
        box = next((x for x in (fit(d, other, W - 2 * M - 40, h, 42, 28) for h in (105, 135, 165)) if x), None)
        if not box:
            raise ValueError("other side too long for the poster")
        y = bottom - 80 - len(box[1]) * box[2]
        d.rounded_rectangle([M - 20, y, W - M + 20, bottom], 28, fill=mix("#FFFFFF", bright, .15))
        d.rounded_rectangle([M - 20, y, M - 6, bottom], 7, fill=bright)
        d.text((M + 20, y + 36), "दूसरा पक्ष", font=font(36, True), fill=tone, anchor="lm")
        draw_lines(d, M + 20, y + 60, box, "#1F2A44")
        bottom = y - 6
    body = fit_points(d, story["summary"], W - 2 * M - 72, bottom - top, 50, 27)
    if not body:
        raise ValueError("summary too long for the poster")
    f, pts, step, gap, total = body
    y = top + (bottom - top - total) / 2
    for n, p in enumerate(pts, 1):
        cy = y + step / 2
        d.ellipse([M - 14, cy - 27, M + 40, cy + 27], fill=tone)
        d.text((M + 13, cy + 1), str(n), font=font(36, True), fill="white", anchor="mm")
        y = draw_lines(d, M + 72, y, (f, p, step), "#1F2A44", tone) + gap

    d.rectangle([0, 1262, W, H], fill=deep)
    d.text((M, 1292), f"स्रोत: {story['source']}", font=font(30), fill="white", anchor="lm")
    d.text((W - M, 1292), "@" + cfg["instagram_username"], font=font(34, True), fill=YELLOW, anchor="rm")
    d.text((M, 1328), "AI की मदद से लिखा सारांश, चित्र प्रतीकात्मक", font=font(24), fill="#E3E7F2", anchor="lm")
    d.text((W - M, 1328), date_text, font=font(26), fill="#E3E7F2", anchor="rm")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return buf.getvalue()
