"""Draws the colourful 1080x1350 news poster: free-licence illustrations and our own mascot. Never news photos or pictures of real people."""
import io
import math
import os
import re

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, features

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, M = 1080, 1350, 60
INK, YELLOW = "#14213D", "#FFD23F"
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
SERIOUS = ("politics", "election", "religion", "crime", "accident")  # no mascot, no cheerful pictures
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


def make_poster(story, cfg, date_text):
    cat = story["category"] if story["category"] in CATS else "other"
    label, bright, deep, _ = CATS[cat]
    im = background(bright, deep)
    d = ImageDraw.Draw(im)
    pics, serious = choose(story), cat in SERIOUS
    if serious:
        picture(im, pics[1], 250, 400, 230, 8)
        picture(im, pics[2], 830, 400, 230, -8)
        picture(im, pics[0], 540, 370, 380)
    else:
        picture(im, pics[1], 520, 240, 180, 10)
        picture(im, pics[2], 960, 300, 190, -10)
        picture(im, pics[0], 735, 400, 390)
        picture(im, "khabri_talk", 245, 440, 400)
    d.rounded_rectangle([M - 20, 36, M + 390, 120], 42, fill="white")
    d.text((M + 185, 80), "खबर दोनों तरफ", font=font(56, True), fill=INK, anchor="mm")
    f = font(46, True)
    w = d.textlength(label, font=f)
    d.rounded_rectangle([W - M + 20 - w - 64, 36, W - M + 20, 120], 42, fill=YELLOW)
    d.text((W - M + 20 - 32 - w / 2, 80), label, font=f, fill=INK, anchor="mm")

    # headline panel, then the white story card
    other = story.get("other_side", "")
    panel = 632
    d.rounded_rectangle([0, panel, W, H + 60], 48, fill=deep)
    d.rounded_rectangle([W / 2 - 70, panel - 7, W / 2 + 70, panel + 7], 7, fill=YELLOW)
    head = fit(d, story["headline"], W - 2 * M, 285, 104, 50, True, 1.24)
    if not head:
        raise ValueError("headline too long for the poster")
    y = draw_lines(d, M, panel + 26, head, "white", YELLOW) + 26
    bottom, pad = 1256, 34
    room = bottom - y - 2 * pad + 6
    body = fit(d, story["summary"], W - 2 * M - 20, room * (0.56 if other else 1), 58, 31)
    if not body:
        raise ValueError("summary too long for the poster")
    box = None
    if other:
        left = room - len(body[1]) * body[2] - 66
        box = fit(d, other, W - 2 * M - 60, left, 44, 28)
        if not box:
            raise ValueError("other side too long for the poster")
    d.rounded_rectangle([M - 24, y, W - M + 24, bottom], 34, fill="white")
    tone = "#%02X%02X%02X" % tuple((a + b) // 2 for a, b in zip(rgb(bright), rgb(deep)))  # dark enough to read on white
    used = len(body[1]) * body[2] + (66 + len(box[1]) * box[2] if box else 0)
    ty = y + pad - 4 + max(0, (room - used) / 2)
    ty = draw_lines(d, M + 10, ty, body, "#1F2A44", tone)
    if box:
        d.rounded_rectangle([M + 10, ty + 14, M + 20, ty + 62 + len(box[1]) * box[2]], 5, fill=bright)
        d.text((M + 42, ty + 36), "दूसरा पक्ष", font=font(38, True), fill=tone, anchor="lm")
        draw_lines(d, M + 42, ty + 62, box, "#1F2A44")
    d.text((M - 10, 1290), f"स्रोत: {story['source']}", font=font(32), fill="white", anchor="lm")
    d.text((W - M + 10, 1290), "@" + cfg["instagram_username"], font=font(34, True), fill=YELLOW, anchor="rm")
    d.text((M - 10, 1327), "AI की मदद से लिखा सारांश, चित्र प्रतीकात्मक", font=font(24), fill="#E3E7F2", anchor="lm")
    d.text((W - M + 10, 1327), date_text, font=font(26), fill="#E3E7F2", anchor="rm")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return buf.getvalue()
