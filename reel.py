"""Makes a ख़बरी reel from a script file. python reel.py reels/<name>.json out.mp4 | python reel.py reels/<name>.json stills.jpg"""
import json
import math
import os
import random
import re
import subprocess
import sys
from urllib.parse import urlparse

import cairocffi as C
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import poster
from poster import CATS, HERE, INK, YELLOW, font

W, H, FPS = 1080, 1920, 30
N = INK
SIZES = {"big": 140, "mid": 100, "small": 66}
TONES = {"main": INK, "good": "#0B7A5B", "alert": "#B3202E", "soft": "#4A546B"}
RX, RY, RW, RH = 0, 1010, 800, 650


def digits(t):
    return set(re.findall(r"\d+(?:\.\d+)?", (t or "").replace(",", "")))


def check_script(r):
    """Refuses a reel whose facts are not backed by two different websites."""
    bad = []
    if r.get("category") not in ("money", "scheme", "jobs", "education", "tech", "business", "good_news", "weather", "science"):
        bad.append("category not allowed for automatic reels")
    sc = r.get("scenes") or []
    if not 4 <= len(sc) <= 8:
        bad.append("need 4 to 8 scenes")
    facts = r.get("facts") or []
    if not facts:
        bad.append("no facts listed")
    for f in facts:
        hosts = {".".join(urlparse(u).netloc.split(".")[-2:]) if not urlparse(u).netloc.endswith((".gov.in", ".nic.in", ".org.in", ".co.in"))
                 else urlparse(u).netloc for u in f.get("urls", [])}
        if len(hosts) < 2 or not f.get("claim"):
            bad.append(f"fact needs 2 different websites: {f.get('claim')}")
    known = set().union(*[digits(f.get("claim")) for f in facts]) if facts else set()
    for i, s in enumerate(sc, 1):
        shown = " ".join([s.get("label", "")] + [ln[0] for ln in s.get("lines", [])])
        extra = {x for x in digits(re.sub(r"^\s*\d\.\s", "", shown, flags=re.M)) - known if not re.search(rf"(?:^|\s){x}\.\s", shown)}
        if extra:
            bad.append(f"scene {i}: numbers not in the facts: {sorted(extra)}")
        if digits(s.get("say")):
            bad.append(f"scene {i}: write numbers as Hindi words in 'say'")
        if not s.get("say") or not s.get("lines") or s.get("icon") not in poster.ICONS:
            bad.append(f"scene {i}: needs say, lines and a known icon")
        for ln in s.get("lines", []):
            if len(ln) != 3 or ln[1] not in SIZES or ln[2] not in TONES:
                bad.append(f"scene {i}: line must be [text, big|mid|small, main|good|alert|soft]")
    extra = digits(re.sub(r"https?://\S+", "", r.get("caption", ""))) - known
    if not r.get("caption") or extra:
        bad.append(f"caption missing, or has numbers not in the facts: {sorted(extra)}")
    if "AI" not in r.get("caption", ""):
        bad.append("caption must say the video is made with AI")
    if not str(r.get("link", "")).startswith("http"):
        bad.append("link missing")
    return bad


def voice(scenes):
    from kokoro_onnx import Kokoro
    d = os.environ.get("KOKORO_DIR", HERE)
    k = Kokoro(os.path.join(d, "kokoro-v1.0.onnx"), os.path.join(d, "voices-v1.0.bin"))
    parts, times, t, sr = [], [], 0, 24000
    for s in scenes:
        a, sr = k.create(s["say"], voice="hf_alpha", speed=1.0, lang="hi")
        a = np.concatenate([np.zeros(int(sr * .2)), a, np.zeros(int(sr * .25))])
        times.append((t, t + len(a) / sr))
        t += len(a) / sr
        parts.append(a)
    a = np.concatenate(parts)
    return a / np.abs(a).max() * .89, sr, times


def bgr(im):
    return cv2.cvtColor(np.array(im.convert("RGB")), cv2.COLOR_RGB2BGR)


class Film:
    def __init__(self, r, a, sr, times):
        self.r, self.S, self.T = r, r["scenes"], times
        self.dur = times[-1][1] + .8
        self.nf = int(self.dur * FPS)
        label, bright, deep, _ = CATS[r["category"]]
        self.bg = self.background(bright, deep, label)
        self.cards = [bgr(self.card(s)) for s in self.S]
        self.foot = bgr(self.desk(deep))[1640:]
        self.icons = [self.icon(s["icon"]) for s in self.S]
        rms = np.zeros(self.nf)
        for i in range(self.nf):
            x = a[int(max(0, i / FPS - .02) * sr):int((i / FPS + .035) * sr)]
            rms[i] = np.sqrt(np.mean(x ** 2)) if len(x) else 0
        self.op = np.clip(rms / np.percentile(rms, 92), 0, 1)
        for i in range(1, self.nf):
            self.op[i] = .35 * self.op[i - 1] + .65 * self.op[i]
        rnd, t, self.blinks = random.Random(4), 1.5, []
        while t < self.dur:
            self.blinks.append(t)
            t += rnd.uniform(2.2, 4.3)
        im = Image.new("RGBA", (600, 150))
        ImageDraw.Draw(im).text((300, 75), "ख़बरी", font=font(82, True), fill="white", anchor="mm")
        b = np.array(im).astype(np.float32)
        o = np.dstack([b[..., 2], b[..., 1], b[..., 0], b[..., 3]])
        o[..., :3] *= b[..., 3:] / 255
        self.mast_data = bytearray(o.astype(np.uint8).tobytes())
        self.mast = C.ImageSurface.create_for_data(self.mast_data, C.FORMAT_ARGB32, 600, 150)

    def background(self, bright, deep, label):
        im = poster.background(bright, deep).resize((W, H), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 250], fill=deep)
        d.text((60, 170), "खबर दोनों तरफ", font=font(76, True), fill="white", anchor="lm")
        f = font(50, True)
        w = d.textlength(label, font=f)
        d.rounded_rectangle([W - 60 - w - 60, 122, W - 60, 214], 46, fill=YELLOW)
        d.text((W - 90 - w / 2, 170), label, font=f, fill=INK, anchor="mm")
        return im

    def card(self, s):
        im = self.bg.copy()
        sh = Image.new("L", (W, H), 0)
        ImageDraw.Draw(sh).rounded_rectangle([60, 350, W - 60, 1030], 40, fill=110)
        im.paste((8, 12, 32), (0, 0), sh.filter(ImageFilter.GaussianBlur(18)))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([60, 330, W - 60, 1010], 40, fill="white")
        f = font(56, True)
        w = d.textlength(s["label"], font=f)
        d.rounded_rectangle([W / 2 - w / 2 - 44, 284, W / 2 + w / 2 + 44, 380], 48, fill=INK)
        d.text((W / 2, 335), s["label"], font=f, fill=YELLOW, anchor="mm")
        sized = []
        for text, size, tone in s["lines"]:
            z = SIZES[size]
            while z > 40 and d.textlength(text, font=font(z, True)) > W - 190:
                z -= 2
            sized.append((text, z, TONES[tone]))
        y = 695 - sum(z * 1.3 for _, z, _ in sized) / 2
        for text, z, col in sized:
            d.text((W / 2, y + z * .65), text, font=font(z, True), fill=col, anchor="mm")
            y += z * 1.3
        return im

    def desk(self, deep):
        im = Image.new("RGB", (W, H), deep)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 1640, W, 1654], fill=YELLOW)
        d.text((W / 2, 1712), "@khabardonotaraf", font=font(50), fill="white", anchor="mm")
        d.text((W / 2, 1778), "AI से बनाया गया वीडियो  |  AI-GENERATED", font=font(36), fill=YELLOW, anchor="mm")
        src, z = "स्रोत: " + self.r["source"], 32
        while z > 20 and d.textlength(src, font=font(z)) > W - 120:
            z -= 1
        d.text((W / 2, 1832), src, font=font(z), fill="#E3E7F2", anchor="mm")
        return im

    def icon(self, name):
        p = Image.open(os.path.join(HERE, "assets", "icons", name + ".webp")).convert("RGBA").resize((360, 360), Image.LANCZOS)
        a = np.array(p).astype(np.float32)
        a[..., :3] *= a[..., 3:] / 255
        return a[..., [2, 1, 0, 3]].astype(np.uint8)

    def scene(self, t):
        i = next((i for i, (_, e) in enumerate(self.T) if t < e), len(self.T) - 1)
        return i, t - self.T[i][0]

    @staticmethod
    def blend(f, m, x, y):
        h, w = m.shape[:2]
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        m = np.ascontiguousarray(m[y0 - y:y1 - y, x0 - x:x1 - x])
        r = np.ascontiguousarray(f[y0:y1, x0:x1])
        al = cv2.bitwise_not(cv2.extractChannel(m, 3))
        r = cv2.multiply(r, cv2.merge([al, al, al]), scale=1 / 255)
        f[y0:y1, x0:x1] = cv2.add(r, cv2.cvtColor(m, cv2.COLOR_BGRA2BGR))

    @staticmethod
    def hx(c):
        return [int(c[i:i+2],16)/255 for i in (1,3,5)]

    def mascot(self, fr):
        t=fr/FPS; s=C.ImageSurface(C.FORMAT_ARGB32,RW,RH); c=C.Context(s); m=self.op[fr]
        sc,loc=self.scene(t)
        c.translate(400,650+7*math.sin(t*2.1)); c.rotate(.028*math.sin(t*1.7)+.012*math.sin(t*4.1)); c.translate(0,-10*m)
        def st(col,w): c.set_source_rgb(*self.hx(col)); c.set_line_width(w); c.set_line_cap(C.LINE_CAP_ROUND); c.set_line_join(C.LINE_JOIN_ROUND); c.stroke()
        def fl(col,ol=None,w=8):
            c.set_source_rgb(*self.hx(col)); (c.fill_preserve if ol else c.fill)()
            if ol: st(ol,w)
        def limb(p): 
            for col,w in((N,44),("#FFFFFF",28)): c.move_to(*p[0]); c.curve_to(*p[1],*p[2],*p[3]); st(col,w)
        def ell(x,y,rx,ry): c.save(); c.translate(x,y); c.scale(rx,ry); c.new_path(); c.arc(0,0,1,0,2*math.pi); c.restore()
        # pointing arm rises when a new card appears
        k=min(1,loc/.35); k=k*k*(3-2*k); up=(1-min(1,max(0,(loc-2.4)/.6))) 
        e=k*up; hxx=245+45*e+8*math.sin(t*3); hy=-230-250*e+10*math.sin(t*3.3)
        limb([(170,-250),(260,-190),(285,-260),(hxx,hy)])
        ell(hxx,hy,34,34); fl("#FFFFFF",N,8)
        if e>.3: c.move_to(hxx+4,hy-26); c.line_to(hxx-6,hy-72); st(N,34); c.move_to(hxx+4,hy-24); c.line_to(hxx-6,hy-70); st("#FFFFFF",18)
        # body: folded newspaper
        c.move_to(-196,20); c.line_to(-206,-520); c.curve_to(-206,-545,-190,-552,-175,-552); c.line_to(130,-552); c.line_to(206,-478); c.line_to(196,20); c.close_path(); fl("#FFFFFF",N,10)
        c.move_to(130,-552); c.line_to(136,-482); c.line_to(206,-478); c.close_path(); fl("#D9DEEA",N,8)
        c.save(); c.translate(-20,-0); c.restore()
        c.rectangle(-180,-540,296,84); fl(N); c.save(); c.translate(-32-300,-498-78); c.set_source_surface(self.mast,0,0); c.paint(); c.restore()
        for i in range(5):
            yy=-150+i*34
            for x0,x1 in((-168,-14),(14,168 if i%2 else 130)): c.move_to(x0,yy); c.line_to(x1,yy); st("#C3CADB",9)
        # face
        bl=any(0<=t-b<.13 for b in self.blinks); lx=9*math.sin(t*.9)
        for sx in(-1,1):
            x=sx*76; ell(x,-345,60,60 ); fl("#FFFFFF",N,10)
            if bl: c.move_to(x-30,-343); c.curve_to(x-12,-330,x+12,-330,x+30,-343); st(N,9)
            else:
                ell(x+lx,-342,26,30); fl(N); ell(x+lx+9,-354,9,10); fl("#FFFFFF")
            br=-420-7*m; c.move_to(x-38,br+(8 if sx<0 else 0)); c.curve_to(x-14,br-14,x+14,br-14,x+38,br+(0 if sx<0 else 8)); st(N,12)
            ell(sx*146,-262,24,15); fl("#F7B9A8")
        c.move_to(-17,-350); c.curve_to(-8,-362,8,-362,17,-350); st(N,10)
        mw=46+8*math.sin(t*9)*m; mh=6+44*m; y0=-262
        if m<.1: c.move_to(-46,y0-4); c.curve_to(-22,y0+20,22,y0+20,46,y0-4); st(N,10)
        else:
            c.new_path(); c.move_to(-mw,y0-8); c.curve_to(-mw*.5,y0-16,mw*.5,y0-16,mw,y0-8); c.curve_to(mw*.9,y0+mh*1.25,-mw*.9,y0+mh*1.25,-mw,y0-8); c.close_path(); pa=c.copy_path(); fl("#6B1420")
            c.save(); c.append_path(pa); c.clip(); ell(0,y0+mh*.95,mw*.6,mh*.42); fl("#E8697A"); c.rectangle(-mw,y0-20,2*mw,13+mh*.12); fl("#FFFFFF"); c.restore(); c.append_path(pa); st(N,8)
        # tie and mic arm
        c.move_to(-26,-218); c.line_to(26,-218); c.line_to(12,-192); c.line_to(30,-110); c.line_to(0,-78); c.line_to(-30,-110); c.line_to(-12,-192); c.close_path(); fl("#F5B81F",N,7)
        mx,my=-112+4*math.sin(t*2.6),-178
        c.move_to(mx-26,my+34); c.line_to(mx-62,my+120); st(N,34); ell(mx,my,40,44); fl("#F5B81F",N,8)
        for q in(-16,0,16): c.move_to(mx-30,my+q); c.line_to(mx+30,my+q); st("#C98F0C",4)
        limb([(-178,-230),(-300,-170),(-250,-40),(mx-58,my+104)]); ell(mx-52,my+98,34,32); fl("#FFFFFF",N,8)
        return np.frombuffer(s.get_data(),np.uint8).reshape(RH,s.get_stride(),order='C')[:,:RW*4].reshape(RH,RW,4).copy()

    def frame(self, fr):
        t = fr / FPS
        i, loc = self.scene(t)
        if i and loc < .3:
            k = loc / .3
            f = cv2.addWeighted(self.cards[i], k, self.cards[i - 1], 1 - k, 0)
        else:
            f = self.cards[i].copy()
        f[250:262, :int(W * min(1, t / self.dur))] = (63, 210, 255)
        k = min(1, loc / .45)
        z = max(.05, 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2)  # small pop when a picture arrives
        size = max(8, int(360 * z))
        m = cv2.warpAffine(self.icons[i], np.float32([[size / 360, 0, 0], [0, size / 360, 0]]), (size, size), flags=cv2.INTER_AREA if size < 360 else cv2.INTER_LINEAR)
        self.blend(f, m, int(840 - size / 2), int(1330 - size / 2 + 12 * math.sin(t * 1.9)))
        self.blend(f, self.mascot(fr), RX, RY)
        f[1640:] = self.foot
        return f


def make(r, out):
    import soundfile as sf
    a, sr, times = voice(r["scenes"])
    film = Film(r, a, sr, times)
    if not 15 <= film.dur <= 75:
        raise SystemExit(f"Reel is {film.dur:.0f} seconds; it must be 15 to 75")
    if out.endswith(".jpg"):
        fs = [int((s + min(1.2, (e - s) * .6)) * FPS) for s, e in times]
        ims = [cv2.resize(film.frame(x), (432, 768), interpolation=cv2.INTER_AREA) for x in fs]
        ims += [np.full_like(ims[0], 255)] * (-len(ims) % 4)
        cv2.imwrite(out, np.vstack([np.hstack(ims[i:i + 4]) for i in range(0, len(ims), 4)]))
        return film.dur
    sf.write("voice_tmp.wav", a, sr)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", "voice_tmp.wav", "-af", "loudnorm=I=-15:TP=-1.5,aresample=48000,apad", "-t", f"{film.nf / FPS:.3f}",
                          # Instagram is strict: standard colours, closed groups of frames, stereo 48 kHz sound
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-profile:v", "high", "-level", "4.0", "-g", "60",
                          "-sc_threshold", "0", "-flags", "+cgop", "-maxrate", "8M", "-bufsize", "16M", "-color_range", "tv",
                          "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                          "-c:a", "aac", "-profile:a", "aac_low", "-ac", "2", "-ar", "48000", "-b:a", "128k",
                          "-movflags", "+faststart", "tmp_reel.mp4"], stdin=subprocess.PIPE)
    for i in range(film.nf):
        p.stdin.write(film.frame(i).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.replace("tmp_reel.mp4", out)
    print(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,profile,level,pix_fmt,width,height,avg_frame_rate,"
                          "duration,sample_rate,channels:format=duration,size,bit_rate", "-of", "compact", out], capture_output=True, text=True).stdout)
    return film.dur


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        script = json.load(f)
    problems = check_script(script)
    print("\n".join(problems) or "script ok")
    if problems:
        sys.exit(1)
    if len(sys.argv) > 2:
        print(f"{make(script, sys.argv[2]):.1f} seconds")
