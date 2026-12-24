"""Draws the 1080x1350 news poster. Text only: no news photos (copyright) and no AI pictures of people."""
import io
import os
from PIL import Image, ImageDraw, ImageFont, features

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, M = 1080, 1350, 72
INK, PAPER, MUTED = "#14213D", "#FBF8F1", "#5B6478"
CATS = {
    "money": ("पैसा", "#0B7A5B"), "scheme": ("सरकारी योजना", "#1E7F3C"), "jobs": ("नौकरी", "#2F5FC4"), "tech": ("मोबाइल और टेक", "#0E7C86"),
    "politics": ("राजनीति", "#6A3FB5"), "election": ("चुनाव", "#6A3FB5"), "crime": ("अपराध", "#A3262A"),
    "religion": ("समाज", "#2F6F8F"), "accident": ("हादसा", "#A3262A"), "weather": ("मौसम", "#1272B6"),
    "sports": ("खेल", "#B4470F"), "business": ("कारोबार", "#0B7A5B"), "education": ("शिक्षा", "#2F5FC4"),
    "science": ("विज्ञान", "#0E7C86"), "good_news": ("अच्छी खबर", "#1E7F3C"), "world": ("दुनिया", "#2F6F8F"),
    "other": ("देश", "#14213D"),
}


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


def draw_lines(d, x, y, fitted, fill):
    f, lines, step = fitted
    for ln in lines:
        d.text((x, y), ln, font=f, fill=fill, anchor="la")
        y += step
    return y


def make_poster(story, cfg, date_text):
    label, color = CATS.get(story["category"], CATS["other"])
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    # masthead: the brand's two halves, one dark and one in the category colour
    d.rectangle([0, 0, W // 2, 150], fill=INK)
    d.rectangle([W // 2, 0, W, 150], fill=color)
    d.text((W // 2 - 18, 75), "खबर दोनों", font=font(76, True), fill="white", anchor="rm")
    d.text((W // 2 + 18, 75), "तरफ", font=font(76, True), fill="white", anchor="lm")
    f = font(38)
    d.text((M, 218), label, font=font(44, True), fill=color, anchor="lm")
    d.text((W - M, 218), date_text, font=f, fill=MUTED, anchor="rm")
    d.line([M, 262, W - M, 262], fill=INK, width=4)

    other = story.get("other_side", "")
    head = fit(d, story["headline"], W - 2 * M, 500, 128, 52, True, 1.25)
    if not head:
        raise ValueError("headline too long for the poster")
    y = draw_lines(d, M, 285, head, INK) + 30
    bottom = 1215
    room = bottom - y
    body = fit(d, story["summary"], W - 2 * M, room * (0.58 if other else 1), 66, 32)
    if not body:
        raise ValueError("summary too long for the poster")
    y = draw_lines(d, M, y, body, "#2B344B")
    if other:
        y += 40
        box = fit(d, other, W - 2 * M - 40, bottom - y - 62, 54, 30)
        if not box:
            raise ValueError("other side too long for the poster")
        end = y + 58 + len(box[1]) * box[2]
        d.rectangle([M, y, M + 10, end], fill=color)
        d.text((M + 40, y + 24), "दूसरा पक्ष", font=font(40, True), fill=color, anchor="lm")
        draw_lines(d, M + 40, y + 54, box, "#2B344B")
    d.rectangle([0, 1240, W, H], fill=INK)
    d.text((M, 1280), f"स्रोत: {story['source']}", font=font(36), fill="white", anchor="lm")
    d.text((W - M, 1280), "@" + cfg["instagram_username"], font=font(36), fill="white", anchor="rm")
    d.text((M, 1322), "AI की मदद से लिखा गया सारांश", font=font(28), fill="#C9D0E0", anchor="lm")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=93)
    return buf.getvalue()
