"""Khabar Dono Taraf: news -> Hindi summary -> poster -> Facebook + Instagram.
python bot.py check | preview | run | approve"""
import base64
import hashlib
import html
import json
import math
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

import poster
import writer

HERE = os.path.dirname(os.path.abspath(__file__))
IST = timezone(timedelta(hours=5, minutes=30))
STATE = os.path.join(HERE, "state.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; KhabarDonoTarafBot/1.0)"}
MONTHS = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()


def env(k):
    return os.environ.get(k, "").strip()


def now():
    return datetime.now(IST)


def hindi_date(t):
    return f"{t.day} {MONTHS[t.month - 1]} {t.year}"


def load_cfg():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def load_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"seen": [], "titles": [], "days": {}, "ig_retry": []}


def save_state(s):
    s["seen"], s["titles"] = s["seen"][-3000:], s["titles"][-150:]
    s["days"] = dict(sorted(s["days"].items())[-14:])
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)


# ------------------------------------------------------------ news feeds
def clean(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(t or "")))).strip()


def parse_feed(raw, name):
    out = []
    for el in ET.fromstring(raw).iter("item"):
        g = lambda k: el.findtext(k) or ""
        try:
            d = parsedate_to_datetime(g("pubDate").strip())
            d = d if d.tzinfo else d.replace(tzinfo=IST)
        except (TypeError, ValueError):
            continue  # no date: we cannot tell whether it is old news
        if g("title") and g("link").strip().startswith("http"):
            out.append({"source": name, "title": clean(g("title")), "summary": clean(g("description")),
                        "link": g("link").strip(), "date": d})
    return out


def parse_sitemap(raw, name):
    """A paper's own list of new stories (made for Google News). It is minutes fresh, but has only title, link and time."""
    out = []
    for b in re.findall(r"<url>(.*?)</url>", raw.decode("utf-8", "ignore"), re.S):
        g = lambda k: clean(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(rf"<{k}>(.*?)</{k}>", b, re.S) or ["", ""])[1]))
        try:
            d = datetime.fromisoformat(g("news:publication_date").replace("Z", "+00:00"))
        except ValueError:
            continue
        if g("news:title") and g("loc").startswith("http") and "/videoshow/" not in g("loc"):
            out.append({"source": name, "title": g("news:title"), "summary": "", "link": g("loc"),
                        "date": d if d.tzinfo else d.replace(tzinfo=IST)})
    return out


def key(it):
    return hashlib.sha1(it["link"].split("?")[0].encode()).hexdigest()[:16]


def article_text(link):
    """The article's own text, so the summary can give real details. Empty if the site does not offer it."""
    try:
        r = requests.get(link, headers=UA, timeout=25)
        r.raise_for_status()
        best = ""
        for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', r.text[:3_000_000], re.S | re.I):
            try:
                todo = [json.loads(block, strict=False)]
            except ValueError:
                continue
            while todo:
                x = todo.pop()
                if isinstance(x, list):
                    todo += x
                elif isinstance(x, dict):
                    t = x.get("articleBody")
                    if isinstance(t, str) and len(t) > len(best):
                        best = t
                    todo += [v for v in x.values() if isinstance(v, (dict, list))]
        return clean(best)[:4000]
    except Exception as e:  # noqa: BLE001 - the feed text alone still works
        print("  (article text not available:", str(e)[:80] + ")")
        return ""


def same_story(a, b):
    a, b = set(writer.words(a)), set(writer.words(b))
    return len(a & b) >= 0.55 * max(1, min(len(a), len(b)))


COMMON = set("""का की के को में से पर ने और है हैं था थे थी हुआ हुई हुए होगा होगी होंगे एक दो तीन यह वह इस उस अब तक भी ही तो या कि जो क्या कैसे क्यों
लिए बाद साथ आज कल नया नए नई गया गई गए कर करने किया दिया दी मिली मिला मिलेगा मिलेगी बड़ा बड़ी बड़े लोग लोगों साल दिन news live updates today""".split())


def related(a, b):
    """Two headlines, usually from two papers, about the same event."""
    a, b = set(writer.words(a)) - COMMON, set(writer.words(b)) - COMMON
    return len(a & b) >= 4 and len(a & b) >= 0.5 * min(len(a), len(b))


def age_min(it):
    return (now() - it["date"]).total_seconds() / 60


def official_dates(items, state):
    """RBI writes 12:00 on everything, so its stories count from the moment we first see them."""
    known = state.get("first")
    first = state.setdefault("first", {})
    for it in items:
        k = key(it)
        if k not in first:
            first[k] = (now() if known is not None else now() - timedelta(days=9)).isoformat(timespec="minutes")
        it["date"] = datetime.fromisoformat(first[k])
    keep = {key(it) for it in items}
    state["first"] = {k: v for k, v in first.items() if k in keep}


def candidates(cfg, state, log=True, pool=None):
    """Usable stories. pool, if given, is filled with every recent story, used to see what other papers report."""
    per_feed = []
    for f in cfg["feeds"]:
        try:
            r = requests.get(f["url"], headers=UA, timeout=30)
            r.raise_for_status()
            items = (parse_sitemap if f.get("sitemap") else parse_feed)(r.content, f["name"])
            if f.get("only"):
                items = [it for it in items if re.search(f["only"], it["title"], re.I)]
            if f.get("official"):
                official_dates(items, state)
            items = [it | {"wide": bool(f.get("sitemap")), "official": bool(f.get("official"))} for it in items
                     if it["date"] <= now() + timedelta(minutes=5)]  # a time in the future is a mistake
        except Exception as e:  # noqa: BLE001 - one broken feed must not stop the others
            print(f"  feed problem: {f['url']}: {str(e)[:120]}")
            continue
        good, why = [], {"old": 0, "short": 0, "skipped word": 0, "seen": 0}
        newest = max((it["date"] for it in items), default=None)
        for it in sorted(items, key=lambda x: x["date"], reverse=True):
            text = f"{it['title']} {it['summary']}".lower()
            if pool is not None and age_min(it) < 360:
                pool.append(it)
            bad = ("old" if now() - it["date"] > timedelta(hours=cfg["max_age_hours"]) else
                   "short" if not it["wide"] and len(it["summary"]) < cfg["min_source_chars"] else
                   "skipped word" if any(w in text for w in cfg["always_skip"]) else
                   "seen" if key(it) in state["seen"] or any(same_story(it["title"], t) for t in state["titles"])
                   or any(related(it["title"], t) for t in state["titles"][-30:]) else "")
            if bad:
                why[bad] += 1
                continue
            good.append(it)
        if log:
            print(f"  {f['url']}: {len(items)} items, {len(good)} usable, "
                  f"newest {newest.astimezone(IST):%d %b %H:%M}, left out {why}" if newest else f"  {f['url']}: empty")
        per_feed.append(good)
    # take turns between feeds so one subject does not fill the page
    out, i = [], 0
    while any(i < len(g) for g in per_feed):
        out += [g[i] for g in per_feed if i < len(g)]
        i += 1
    return out


def choose(cfg, state, mix, items, pool, slow_ok):
    """The order to try. First the fast lane: just published and reported by several papers (or by RBI itself).
    Then, only when the page has been quiet for a while (slow_ok), the best of the last hours."""
    done, fast, slow = set(), [], []
    order = sorted(cfg["mix"], key=lambda k: (mix.get(k, 0) + 0.5) / cfg["mix"][k])
    for it in items:
        if key(it) in done:
            continue
        done.add(key(it))
        it["group"] = writer.guess_group(f"{it['title']} {it['summary']}")
        fresh = age_min(it) <= cfg["fast_minutes"]
        if not fresh and not slow_ok:
            continue
        it["others"] = [o for o in pool if o["source"] != it["source"] and related(it["title"], o["title"])]
        n = 1 + len({o["source"] for o in it["others"]})
        local = it["wide"] and re.match(r"[A-Za-z-]+( [A-Za-z-]+)? News\b", it["title"])  # a town page
        strong = n >= 2 or it["official"]
        if it["wide"] and not strong and (local or it["group"] != "useful"):
            continue
        # crime, party politics, deaths: only big stories, and after the useful ones (they wait for the owner's OK anyway)
        heavy = writer.has(it["title"], [w for w in writer.SENSITIVE if w not in writer.ROUTINE + writer.GOVT_FINE] + writer.CRIME)
        if heavy and n < 3 and (fresh or it["wide"]):
            continue
        if fresh and strong:  # few posters a day, so a single paper's story waits for the quiet-time pick
            it["lane"] = "fast"
            fast.append((heavy, -(2 * min(n - 1, 2) + 2 * (it["group"] == "useful") + 2 * it["official"]), age_min(it), it))
        elif slow_ok:
            it["lane"] = "slow"
            slow.append((order.index(it["group"]), -min(n, 3), age_min(it), it))
    pick = lambda x: x[:-1]
    return [x[-1] for x in sorted(fast, key=pick)] + [x[-1] for x in sorted(slow, key=pick)]


def allowed_now(cfg, limit, t=None):
    """Part of the day's limit that may be used by this hour, so the evening always has posts left."""
    h = (t or now()).hour
    return math.ceil(limit * next((p for until, p in cfg["pace"] if h < until), 1))


def silent(cfg, t=None):
    t = t or now()
    return any(datetime.fromisoformat(w["from"]) <= t <= datetime.fromisoformat(w["to"]) for w in cfg["silence_windows"])


# ------------------------------------------------------------ Facebook + Instagram
class Unsure(Exception):
    """Instagram gave an error on the last step, so the post may be up already. Never tried again by itself."""


class Graph:
    def __init__(self, cfg):
        self.base = f"https://graph.facebook.com/{cfg['graph_version']}"
        self.page, self.ig, self.cfg = "", "", cfg
        self.h = {"Authorization": f"Bearer {env('FB_PAGE_TOKEN')}"}
        if not env("FB_PAGE_TOKEN"):
            raise SystemExit("Missing secret: FB_PAGE_TOKEN (see SETUP.md)")

    def call(self, method, path, what, **kw):
        r = requests.request(method, f"{self.base}/{path}", headers=self.h, timeout=120, **kw)
        try:
            j = r.json()
        except ValueError:
            j = {}
        if not r.ok or "error" in j:
            raise RuntimeError(f"{what} failed ({r.status_code}): {(j.get('error') or {}).get('message', r.text[:200])}")
        return j

    def verify(self):
        """Refuse to post anywhere except this brand's own page and Instagram."""
        try:  # a page token knows its own page, so no ID numbers are needed
            p = self.call("GET", "me", "Facebook page check", params={"fields": "id,name,instagram_business_account{id,username}"})
        except RuntimeError as e:
            raise SystemExit(f"STOPPED: {e}. FB_PAGE_TOKEN must be the token of the page, not of your own profile.") from None
        ig = p.get("instagram_business_account") or {}
        want = self.cfg["instagram_username"].lower()
        if not ig:
            raise SystemExit(f"STOPPED: page '{p.get('name')}' has no Instagram connected that this token may use. Nothing was posted.")
        if ig.get("username", "").lower() != want:
            raise SystemExit(f"STOPPED: this token is for page '{p.get('name')}' with Instagram '{ig.get('username')}', "
                             f"not '{want}'. Nothing was posted.")
        self.page, self.ig = p["id"], ig["id"]
        print(f"Accounts OK: Facebook '{p['name']}' + Instagram @{ig['username']}")

    def photo(self, jpeg, caption="", preview=False):
        data = {"published": "false", "temporary": "true"} if preview else {"caption": caption}
        return self.call("POST", f"{self.page}/photos", "Facebook photo", data=data,
                         files={"source": ("poster.jpg", jpeg, "image/jpeg")})["id"]

    def comment(self, pid, s):
        """The page puts the news link in the first comment, not in the post text."""
        self.call("POST", f"{pid}/comments", "Facebook link comment", data={"message": f"पूरी खबर यहां पढ़ें 👇\n{s['link']}"})

    def token_report(self):
        """What the token may do and when it ends. Sent in the body, so the token is never in a web address."""
        d = self.call("POST", "debug_token", "Token check", data={"method": "get", "input_token": env("FB_PAGE_TOKEN")})["data"]
        end = d.get("expires_at") or 0
        print("  token ends:", datetime.fromtimestamp(end, IST).strftime("%d %b %Y %H:%M") if end else "never")
        pages = {g["scope"]: g.get("target_ids") for g in d.get("granular_scopes", [])}
        for scope in ("pages_manage_posts", "pages_manage_engagement", "instagram_content_publish"):
            t = pages.get(scope)
            ok = scope in d.get("scopes", []) and (not t or self.page in t or self.ig in t)
            print(f"  {scope}: {'yes' if ok else 'NO'}")

    def photo_url(self, pid):
        ims = self.call("GET", pid, "Facebook photo link", params={"fields": "images"})["images"]
        return max(ims, key=lambda x: x["width"])["source"]

    def _send_file(self, url, path, what):
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            r = requests.post(url, data=f, timeout=600, headers={
                "Authorization": f"OAuth {env('FB_PAGE_TOKEN')}", "offset": "0", "file_size": str(size)})
        if not r.ok or not r.json().get("success"):
            raise RuntimeError(f"{what} failed ({r.status_code}): {r.text[:300]}")

    def fb_reel(self, path, caption):
        p = f"{self.page}/video_reels"
        s = self.call("POST", p, "Facebook reel start", data={"upload_phase": "start"})
        self._send_file(s["upload_url"], path, "Facebook reel upload")
        self.call("POST", p, "Facebook reel publish", data={"upload_phase": "finish", "video_id": s["video_id"],
                                                             "video_state": "PUBLISHED", "description": caption})
        for _ in range(60):  # wait until it is really public
            st = self.call("GET", s["video_id"], "Facebook reel status", params={"fields": "status"})["status"]
            if (st.get("publishing_phase") or {}).get("status") == "complete" or st.get("video_status") == "ready":
                break
            if st.get("video_status") == "error":
                raise RuntimeError(f"Facebook could not process the reel: {st}")
            time.sleep(6)
        return s["video_id"]

    def ig_reel(self, path, caption, fb_video=None):
        """Direct upload first; if Instagram refuses the file, it fetches the same video from Facebook."""
        try:
            return self._ig_direct(path, caption)
        except RuntimeError as e:
            if not fb_video:
                raise
            print("  Instagram direct upload failed, using the Facebook copy:", str(e)[:150])
        url = self.call("GET", fb_video, "Facebook video link", params={"fields": "source"}).get("source")
        if not url:
            raise RuntimeError("Facebook gave no link to the video")
        cid = self.call("POST", f"{self.ig}/media", "Instagram reel from link", data={
            "media_type": "REELS", "video_url": url, "caption": caption[:2200], "share_to_feed": "true"})["id"]
        return self._ig_publish(cid, 60)

    def _ig_direct(self, path, caption):
        """Instagram gives up on videos that take it too long to process (28 Dec 2026: the full 49 s file 0 of 6 accepted,
        this lighter copy 4 of 4), so it gets a 720p copy, up to 3 times. Publishing itself is done once only."""
        light = light_copy(path)
        for n in (1, 2, 3):
            try:
                c = self.call("POST", f"{self.ig}/media", "Instagram reel start", data={
                    "media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200], "share_to_feed": "true"})
                self._send_file(c["uri"], light, "Instagram reel upload")
                self._ig_wait(c["id"], 60)
                break
            except RuntimeError as e:
                if n == 3:
                    raise
                print(f"  Instagram try {n} refused, trying again:", str(e)[:120])
                time.sleep(10)
        return self._ig_send(c["id"])

    def instagram(self, image_url, caption):
        cid = self.call("POST", f"{self.ig}/media", "Instagram upload", data={"image_url": image_url, "caption": caption})["id"]
        return self._ig_publish(cid, 20)

    def _ig_publish(self, cid, tries):
        self._ig_wait(cid, tries)
        return self._ig_send(cid)

    def _ig_send(self, cid):
        """Publishes once. Instagram can answer "limit reached" although the post went up (29 and 30 Dec 2026: the same
        posters went out several times), so after an error it is asked what really happened."""
        try:
            return self.call("POST", f"{self.ig}/media_publish", "Instagram publish", data={"creation_id": cid})["id"]
        except (RuntimeError, requests.RequestException) as e:
            why = str(e)[:150]
        for pause in (10, 20, 40):
            time.sleep(pause)
            try:
                if self.call("GET", cid, "Instagram status", params={"fields": "status_code"}).get("status_code") == "PUBLISHED":
                    print("  Instagram gave an error, but the post is up:", why)
                    return "published"
            except (RuntimeError, requests.RequestException):
                pass
        raise Unsure(f"{why}. It may be up already: look at Instagram before posting it again")

    def _ig_wait(self, cid, tries):
        for _ in range(tries):
            info = self.call("GET", cid, "Instagram status", params={"fields": "status_code,status"})
            st = info.get("status_code")
            if st == "FINISHED":
                break
            if st in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram could not read the file ({st}: {info.get('status')})")
            time.sleep(5)
        else:
            raise RuntimeError("Instagram took too long")


def light_copy(path):
    out = path.replace(".mp4", "_ig.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-vf", "scale=720:1280:flags=lanczos,setsar=1", "-r", "24",
                    "-c:v", "libx264", "-preset", "slow", "-profile:v", "main", "-level", "3.1", "-b:v", "1500k", "-maxrate", "1500k",
                    "-bufsize", "4M", "-g", "60", "-sc_threshold", "0", "-flags", "+cgop", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", out], check=True)
    return out


def captions(cfg, s):
    body = f"{s['headline']}\n\n{s['summary']}"
    if s.get("other_side"):
        body += f"\n\nदूसरा पक्ष: {s['other_side']}"
    note = "AI की मदद से लिखा गया सारांश"
    if s["category"] in ("scheme", "jobs"):
        note = "⚠️ आवेदन करने या पैसे देने से पहले आधिकारिक वेबसाइट पर जांच लें।\n" + note
    ask = f"\n\n💬 {s['question']}" if s.get("question") else ""
    brand, seen, own = cfg["brand_tag"], set(), []
    for t in s["tags"]:
        if t.lower() not in seen and t.lower() != brand.lower():
            seen.add(t.lower())
            own.append(t)
    extra = cfg["category_tags"].get(s["category"], cfg["category_tags"]["other"])
    insta = own + ([extra] if extra.lower() not in seen else [])

    points = "\n\n📌 मुख्य बातें\n" + "\n".join("▪️ " + p for p in s["points"]) if s.get("points") else ""
    follow = "\n\n" + cfg["follow_line"] if s["category"] in writer.USEFUL or s["category"] == "good_news" else ""
    # 5 is Instagram's limit; the same 5 searchable tags go on Facebook
    tags = " ".join(insta[:4] + [brand])
    text = f"{body}{points}{ask}{follow}\n\nस्रोत: {s['source']}\n{note}\n\n{tags}"
    return text, text if len(text) <= 2200 else text.replace(points, "")[:2200]


# ------------------------------------------------------------ approval on the phone (GitHub issues)
def gh(method, path, **kw):
    r = requests.request(method, f"https://api.github.com/repos/{env('GITHUB_REPOSITORY')}/{path}", timeout=60, headers={
        "Authorization": f"Bearer {env('GITHUB_TOKEN')}", "Accept": "application/vnd.github+json"}, **kw)
    if not r.ok:
        raise RuntimeError(f"GitHub {path} failed ({r.status_code}): {r.text[:200]}")
    return r.json()


def confirmed(cfg, s, it):
    """Routine government news goes out alone only if a second paper's article says the same."""
    for o in sorted(it["others"], key=lambda o: o["date"], reverse=True)[:2]:
        text = f"{o['title']}\n{o['summary']}\n{article_text(o['link'])}"
        if len(text) < 300:
            continue
        try:
            ok, why = writer.agrees(cfg, s, text)
        except Exception as e:  # noqa: BLE001 - no answer means no: the owner decides
            print("  second source check failed:", e)
            return False
        print(f"  second source {o['source']}: {'agrees' if ok else 'does not confirm: ' + why}")
        if ok:
            s["source"] += f", {o['source']}"
            return True
    return False


def open_draft(cfg, g, s, jpeg):
    fb, _ = captions(cfg, s)
    img = ""
    try:
        img = f"![poster]({g.photo_url(g.photo(jpeg, preview=True))})\n\n"
    except Exception as e:  # noqa: BLE001 - text alone is still enough to decide
        print("  no poster preview:", e)
    blob = base64.b64encode(json.dumps(s | {"made": now().isoformat()}, ensure_ascii=False).encode()).decode()
    owner = env("GITHUB_REPOSITORY_OWNER")
    j = gh("POST", "issues", json={"title": f"OK? {s['headline']}", "assignees": [owner], "body":
           f"@{owner} Reply **ok** to post on Facebook + Instagram, or **no** to drop it. "
           f"Valid for {cfg['draft_valid_hours']} hours. Open the source link and check it first.\n\n{img}{fb}\n\nSource (goes in the first comment): {s['link']}\n\n<!--draft:{blob}-->"})
    print(f"  waiting for your OK: issue #{j['number']}")


def approve(cfg):
    n, by = env("ISSUE_NUMBER"), env("COMMENT_BY")
    word = re.sub(r"[^a-z\u0900-\u097F]", "", (os.environ.get("COMMENT", "").strip().splitlines() or [""])[0].lower())
    if by != env("GITHUB_REPOSITORY_OWNER"):
        return print("Not the owner: ignored")
    iss = gh("GET", f"issues/{n}")
    m = re.search(r"<!--draft:([A-Za-z0-9+/=]+)-->", iss.get("body") or "")
    if iss["state"] != "open" or iss["user"]["login"] != "github-actions[bot]" or not m:
        return print("Not an open draft: ignored")

    def say(t, close=False):
        gh("POST", f"issues/{n}/comments", json={"body": t})
        if close:
            gh("PATCH", f"issues/{n}", json={"state": "closed"})

    if word in ("no", "नहीं", "nahi", "reject"):
        return say("Dropped. Nothing was posted.", True)
    if word not in ("ok", "okay", "yes", "haan", "हां", "हाँ", "ओके"):
        return print("Not ok / no: ignored")
    s = json.loads(base64.b64decode(m.group(1)))
    made = datetime.fromisoformat(s["made"])
    if now() - made > timedelta(hours=cfg["draft_valid_hours"]):
        return say("Too old now, so it was not posted.", True)
    if s["political"] and silent(cfg):
        return say("Election silence period is on, so political news was not posted.", True)
    g = Graph(cfg)
    g.verify()
    fb_cap, ig_cap = captions(cfg, s)
    bot = [c["body"] for c in gh("GET", f"issues/{n}/comments?per_page=100") if c["user"]["login"] == "github-actions[bot]"]
    done = re.search(r"<!--fbphoto:(\d+)-->", "\n".join(bot))
    try:
        pid = done.group(1) if done else g.photo(poster.make_poster(s, cfg, hindi_date(made)), fb_cap)
    except Exception as e:  # noqa: BLE001
        say(f"Not posted. {e}\n\nCheck the page first, then reply **ok** to try again.")
        raise
    if not done:
        say(f"Posted on Facebook.<!--fbphoto:{pid}-->")
        try:
            g.comment(pid, s)
        except Exception as e:  # noqa: BLE001 - the post itself is fine
            say(f"The link comment did not go up: {e}\n\nAdd it by hand: {s['link']}")
    try:
        g.instagram(g.photo_url(pid), ig_cap)
    except Unsure as e:
        return say(f"Posted on Facebook. Instagram gave an error, so please look there: {e}", True)
    except Exception as e:  # noqa: BLE001
        say(f"Instagram did not post: {e}\n\nReply **ok** to retry Instagram only.")
        raise
    say("Posted on Instagram.", True)


# ------------------------------------------------------------ main jobs
def run(cfg, preview=False):
    state = load_state()
    day = state["days"].setdefault(now().strftime("%Y-%m-%d"), {"auto": 0, "drafts": 0})
    last = state.get("last_story")
    if not preview and last and now() - datetime.fromisoformat(last) < timedelta(minutes=cfg["min_gap_minutes"]):
        return print(f"Last story was at {last[11:16]}, less than {cfg['min_gap_minutes']} minutes ago: nothing to do.")
    if not preview and not cfg["post_hours"][0] <= now().hour < cfg["post_hours"][1]:
        return print("Night: nothing is posted now.")
    mix = day.setdefault("mix", {})
    g = None
    if not preview:
        g = Graph(cfg)
        g.verify()
        keep = []
        for r in state["ig_retry"]:
            try:
                g.instagram(g.photo_url(r["photo"]), r["caption"])
                print("Instagram retry worked")
            except Unsure as e:
                print("Instagram retry not sure, not repeated:", e)
            except Exception as e:  # noqa: BLE001
                print("Instagram retry failed:", e)
                r["tries"] += 1
                if r["tries"] < 3:
                    keep.append(r)
        state["ig_retry"] = keep
        keep = []
        for r in state.get("link_retry", []):
            try:
                g.comment(r["photo"], r)
                print("Link comment retry worked")
            except Exception as e:  # noqa: BLE001
                print("Link comment retry failed:", e)
                r["tries"] += 1
                if r["tries"] < 3:
                    keep.append(r)
        state["link_retry"] = keep
    room = {"auto": min(cfg["auto_posts_per_run"], allowed_now(cfg, cfg["auto_posts_per_day"]) - day["auto"]),
            "drafts": min(cfg["drafts_per_run"], allowed_now(cfg, cfg["drafts_per_day"]) - day["drafts"])}
    if preview:
        room = {"auto": 1, "drafts": 1}  # a preview posts nothing, so the day's limit does not matter
    tries, failed = 0, False
    slow_ok = preview or not last or now() - datetime.fromisoformat(last) >= timedelta(minutes=cfg["slow_gap_minutes"])
    pool, todo = [], []
    if room["auto"] > 0:
        items = candidates(cfg, state, pool=pool)
        todo = choose(cfg, state, mix, items, pool, slow_ok)
    else:
        print("The posts for this part of the day are used up.")
    print(f"To try: {sum(x['lane'] == 'fast' for x in todo)} fast, {sum(x['lane'] == 'slow' for x in todo)} normal")
    for it in todo:
        if tries >= cfg["tries_per_run"] or room["auto"] <= 0:
            break
        # do not spend an AI call on a story there is no room for
        raw = f"{it['title']} {it['summary']}"
        if room["drafts"] <= 0 and writer.has(raw, [w for w in writer.SENSITIVE if w not in writer.ROUTINE]):
            continue
        if any(same_story(it["title"], t) for t in state["titles"]):
            continue
        tries += 1
        print(f"- [{it['lane']}, {age_min(it):.0f} min old, {it['source']} + {len({o['source'] for o in it['others']})} more] {it['title'][:90]}")
        it["body"] = article_text(it["link"])
        print(f"  article text: {len(it['body'])} letters")
        if it["wide"] and len(it["body"]) < 200:  # a sitemap story has nothing else to go on
            print("  skipped: the paper gives too little text")
            state["seen"].append(key(it))
            continue
        try:
            s, why = writer.write_story(cfg, it)
        except Exception as e:  # noqa: BLE001 - AI down or limit reached: stop, try again next hour
            print("  AI problem:", e)
            failed = True
            break
        if not s:
            print("  skipped:", why)
            state["seen"].append(key(it))
            continue
        if s["needs_ok"] and s.get("routine_gov") and day.get("govt", 0) < cfg["auto_govt_per_day"] and confirmed(cfg, s, it):
            s["needs_ok"], s["govt"] = False, True
        if s["needs_ok"] and s["category"] == "other" and not s["political"]:
            print("  skipped: gossip or unclear subject")
            state["seen"].append(key(it))
            continue
        kind = "drafts" if s["needs_ok"] else "auto"
        if s["political"] and silent(cfg):
            print("  skipped: election silence period")
            state["seen"].append(key(it))
            continue
        if room[kind] <= 0:
            state["seen"].append(key(it))  # or the next run would pay for the same AI answer again
            continue
        try:
            jpeg = poster.make_poster(s, cfg, hindi_date(now()))
        except ValueError as e:
            print("  skipped:", e)
            state["seen"].append(key(it))
            continue
        room[kind] -= 1
        if preview:
            os.makedirs(os.path.join(HERE, "preview"), exist_ok=True)
            with open(os.path.join(HERE, "preview", f"{kind}-{key(it)}.jpg"), "wb") as f:
                f.write(jpeg)
            print(f"  [{kind}] {captions(cfg, s)[0]}\n")
            continue
        # remembered BEFORE posting: after a timeout we would rather miss a post than post twice
        state["seen"].append(key(it))
        state["titles"] += [it["title"], s["headline"]]
        day[kind] += 1
        if s.get("govt"):
            day["govt"] = day.get("govt", 0) + 1
        g_name = writer.group_of(s["category"], s["political"])
        mix[g_name] = mix.get(g_name, 0) + 1
        if kind == "auto":
            state["last_story"] = now().isoformat()
            day.setdefault("minutes_old", []).append(round(age_min(it)))
        save_state(state)
        try:
            if kind == "drafts":
                open_draft(cfg, g, s, jpeg)
                continue
            fb_cap, ig_cap = captions(cfg, s)
            pid = g.photo(jpeg, fb_cap)
            print("  Facebook posted")
            try:
                g.comment(pid, s)
                print("  Link comment added")
            except Exception as e:  # noqa: BLE001
                print("  Link comment failed, will retry next run:", e)
                state.setdefault("link_retry", []).append({"photo": pid, "link": s["link"], "tries": 0})
            try:
                g.instagram(g.photo_url(pid), ig_cap)
                print("  Instagram posted")
            except Unsure as e:
                print("  Instagram not sure, not repeated:", e)
            except Exception as e:  # noqa: BLE001
                print("  Instagram failed, will retry next run:", e)
                state["ig_retry"].append({"photo": pid, "caption": ig_cap, "tries": 0})
        except Exception as e:  # noqa: BLE001
            print("  ERROR:", e)
            failed = True
    if not preview:
        save_state(state)
    if failed:
        sys.exit(1)


def manual(cfg):
    """Posts one checked item from manual/<name>.json. Each part (poster, reel) goes out only once, ever."""
    name, part = env("MANUAL_NAME"), env("MANUAL_PART")
    if not re.fullmatch(r"[a-z0-9_-]+", name) or part != "poster":
        raise SystemExit("Give a name such as rbi, and part poster")
    with open(os.path.join(HERE, "manual", name + ".json"), encoding="utf-8") as f:
        item = json.load(f)
    state = load_state()
    done = state.setdefault("manual", {}).setdefault(f"{name}-{part}", {})
    g = Graph(cfg)
    g.verify()
    failed = []

    def step(key, fn):
        if key in done:
            return print(f"  {key}: already done")
        try:
            done[key] = fn() or "yes"
            print(f"  {key}: done")
        except Exception as e:  # noqa: BLE001
            print(f"  {key}: FAILED {e}")
            failed.append(key)
        save_state(state)

    if part == "poster":
        s = item["poster"]
        if not s.get("link"):
            hit = [x for x in candidates(cfg, {"seen": [], "titles": []}, False) if same_story(x["title"], item["feed_title"])]
            if not hit:
                raise SystemExit("The story is no longer in the feeds, so there is no link. Nothing posted.")
            s["link"] = hit[0]["link"]
            state["seen"].append(key(hit[0]))
        fb_cap, ig_cap = captions(cfg, s)
        step("facebook", lambda: g.photo(poster.make_poster(s, cfg, hindi_date(now())), fb_cap))
        if "facebook" in done:
            step("comment", lambda: g.comment(done["facebook"], s))
            step("instagram", lambda: g.instagram(g.photo_url(done["facebook"]), ig_cap))
    if done and item.get("feed_title") and item["feed_title"] not in state["titles"]:
        state["titles"].append(item["feed_title"])  # the hourly job must not post the same story again
    if "facebook" in done:
        state["last_story"] = now().isoformat()
    save_state(state)
    if failed:
        sys.exit(1)


def due_reel(cfg, done, t):
    """The first of today's reels whose time has come and is not fully posted yet, or None. Used by outside timers (name = auto)."""
    if any(v.get("at") and not v.get("extra") and t - datetime.fromisoformat(v["at"]) < timedelta(minutes=cfg["reel_gap_minutes"])
           and v.get("facebook") and v.get("instagram") for v in done.values()):
        return None
    for n, hour in enumerate(cfg["reel_hours"], 1):
        name = f"{t:%Y-%m-%d}-{n}"
        mine = done.get(name, {})
        if t.hour >= hour and not (mine.get("facebook") and mine.get("instagram")) and os.path.exists(os.path.join(HERE, "reels", name + ".json")):
            return name
    return None


def reel_job(cfg):
    """Makes reels/<name>.json into a video. REEL_MODE=post also posts it: once per name, a few reels a day."""
    import reel
    name, post = env("REEL_NAME"), env("REEL_MODE") == "post"
    if name == "auto":
        book = os.path.join(HERE, "reels", "done.json")
        name = due_reel(cfg, json.load(open(book, encoding="utf-8")) if os.path.exists(book) else {}, now())
        if not name:
            return print("No reel is due now: nothing to do")
        print("Due now:", name)
    if not re.fullmatch(r"[a-z0-9_-]+", name):
        raise SystemExit("Give the script's name, such as 2026-12-25")
    with open(os.path.join(HERE, "reels", name + ".json"), encoding="utf-8") as f:
        r = json.load(f)
    bad = reel.check_script(r)
    if bad:
        raise SystemExit("REFUSED, nothing posted:\n- " + "\n- ".join(bad))
    book = os.path.join(HERE, "reels", "done.json")
    done = json.load(open(book, encoding="utf-8")) if os.path.exists(book) else {}
    today = now().strftime("%Y-%m-%d")
    mine = done.get(name, {})
    if post and mine.get("facebook") and mine.get("instagram") and (r.get("kind") != "greeting" or mine.get("banner_instagram")):
        return print("Already posted: nothing to do")
    extra = r.get("kind") == "greeting"  # a greeting goes out on top of the day's reels and does not hold them up
    others = [] if extra else [v for k, v in done.items() if k != name and not v.get("extra")]
    if post and sum(v.get("day") == today for v in others) >= cfg["reels_per_day"]:
        raise SystemExit("Today's reels are already posted. Nothing posted.")
    if post and any(now() - datetime.fromisoformat(v["at"]) < timedelta(minutes=cfg["reel_gap_minutes"]) for v in others if v.get("at")):
        raise SystemExit("Another reel went out a short time ago. Nothing posted.")
    print(f"Video: {reel.make(r, 'reel_out.mp4'):.0f} seconds")
    if not post:
        return None
    g = Graph(cfg)
    g.verify()
    if extra:
        mine = mine | {"extra": True}
    done[name] = mine = mine | {"day": mine.get("day", today), "at": mine.get("at", now().isoformat())}
    failed = []
    steps = []
    if extra:
        with open("banner_out.jpg", "rb") as f:
            picture = f.read()
        steps = [("banner_facebook", lambda: g.photo(picture, r["banner_caption"])),
                 ("banner_instagram", lambda: g.instagram(g.photo_url(mine["banner_facebook"]), r["banner_caption"]))]
    for key, fn in (*steps, ("facebook", lambda: g.fb_reel("reel_out.mp4", r["caption"])),
                    ("comment", lambda: "none" if extra else g.comment(mine["facebook"], r)),
                    ("instagram", lambda: g.ig_reel("reel_out.mp4", r["caption"], mine.get("facebook")))):
        if mine.get(key):
            continue
        try:
            mine[key] = fn() or "yes"
            print(f"  {key}: done")
        except Unsure as e:
            mine[key] = "unsure"  # counts as posted, so it can never go out twice
            print(f"  {key}: UNSURE {e}")
        except Exception as e:  # noqa: BLE001
            print(f"  {key}: FAILED {e}")
            failed.append(key)
        with open(book, "w", encoding="utf-8") as f:
            json.dump(done, f, indent=1)
    if failed:
        sys.exit(1)


def stats(cfg):
    """Read only: followers, and how each recent post did on Facebook and Instagram."""
    g = Graph(cfg)
    g.verify()

    def tell(what, fn):
        try:
            print(what, fn())
        except Exception as e:  # noqa: BLE001 - one missing number must not hide the others
            print(what, "not available:", str(e)[:160])
    tell("Facebook followers:", lambda: g.call("GET", g.page, "page", params={"fields": "followers_count,fan_count"}))
    tell("Instagram:", lambda: g.call("GET", g.ig, "ig", params={"fields": "followers_count,media_count"}))
    try:
        posts = g.call("GET", f"{g.page}/posts", "posts", params={
            "limit": 25, "fields": "id,created_time,message,shares,comments.summary(true).limit(0),reactions.summary(true).limit(0)"})["data"]
    except RuntimeError as e:
        print("posts not available:", str(e)[:200])
        posts = []
    for p in posts:
        views = ""
        for m in ("post_media_view", "post_total_media_view_unique", "post_impressions_unique"):
            try:
                v = g.call("GET", f"{p['id']}/insights", m, params={"metric": m})["data"]
                views += f" {m}={v[0]['values'][0]['value'] if v else '-'}"
            except (RuntimeError, KeyError, IndexError) as e:
                views += f" {m}=?" if "metric" in str(e) else f" {m}: {str(e)[:60]}"
        print(p["created_time"][5:16], (p.get("message") or "")[:48].replace("\n", " "), "| like", p["reactions"]["summary"]["total_count"],
              "comment", p["comments"]["summary"]["total_count"], "share", (p.get("shares") or {}).get("count", 0), views)

    def reels():
        return "".join(f"\n  {v['created_time'][5:16]} {(v.get('description') or '')[:40]!r} views={v.get('views')}" for v in g.call(
            "GET", f"{g.page}/video_reels", "reels", params={"fields": "id,created_time,description,views", "limit": 10})["data"])
    tell("Reels:", reels)
    for m in g.call("GET", f"{g.ig}/media", "ig media", params={"limit": 25, "fields": "id,timestamp,media_type,caption,like_count,comments_count"})["data"]:
        try:
            ins = {x["name"]: x["values"][0]["value"] for x in g.call("GET", f"{m['id']}/insights", "ig insights", params={"metric": "reach,views"})["data"]}
        except RuntimeError as e:
            ins = str(e)[:90]
        print("IG", m["timestamp"][5:16], m["media_type"], (m.get("caption") or "")[:40].replace("\n", " "), "| like", m.get("like_count"), "comment", m.get("comments_count"), ins)


def check(cfg):
    print("News feeds:")
    n = len(candidates(cfg, {"seen": [], "titles": []}))
    print(f"  {n} usable stories now")
    print("AI writer:")
    a = writer.ask(cfg, 'Return ONLY JSON {"ok": true}', "test")
    print("  answers" if isinstance(a, dict) else f"  odd answer {a}")
    g = Graph(cfg)
    g.verify()
    try:
        g.token_report()
    except Exception as e:  # noqa: BLE001
        print("  token details not available:", e)
    if not n:
        raise SystemExit("No usable stories: check the feeds in config.json")
    print("ALL GOOD")


if __name__ == "__main__":
    c, mode = load_cfg(), (sys.argv[1:] or ["check"])[0]
    {"check": check, "preview": lambda x: run(x, True), "run": run, "approve": approve, "manual": manual, "reel": reel_job, "stats": stats}[mode](c)
