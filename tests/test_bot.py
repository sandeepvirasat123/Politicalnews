import json, os, sys, tempfile
from datetime import timedelta
from email.utils import format_datetime
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, writer, poster
cfg = bot.load_cfg() | {"min_gap_minutes": 0, "slow_gap_minutes": 0, "post_hours": [0, 24], "pace": [], "drafts_per_day": 3, "mix": {"politics": 98, "useful": 1, "good_up": 1}}
SAFE = {"headline": "लखनऊ में बारिश से मौसम हुआ सुहाना", "summary": "राजधानी में सुबह से हल्की बारिश हुई और तापमान गिरकर 18 डिग्री पर आ गया। मौसम विभाग ने कल भी बादल रहने का अनुमान दिया है।", "other_side": "", "category": "weather", "sensitive": False, "tags": ["Lucknow Rain"]}
POL = {"headline": "सड़क योजना पर दो दलों में बहस तेज", "summary": "एक दल ने दावा किया कि नई सड़क योजना से गांवों को लाभ मिलेगा। दूसरे दल ने इसके बजट पर सवाल उठाए हैं।", "other_side": "दूसरे दल का कहना है कि पुराने काम अभी अधूरे हैं।", "category": "politics", "sensitive": True, "tags": ["UPNews"]}
def item(title, desc, link, hours=1):
    return f"<item><title>{title}</title><link>{link}</link><description><![CDATA[<p>{desc}</p>]]></description><pubDate>{format_datetime(bot.now()-timedelta(hours=hours))}</pubDate></item>"
LONG = "लखनऊ में गुरुवार सुबह से रिमझिम फुहारें पड़ीं, पारा 18 डिग्री तक लुढ़क गया, विभाग के मुताबिक शुक्रवार को भी आसमान में बादल छाए रह सकते हैं और हवा चलेगी।"
def test_rules():
    assert writer.has("कई मंत्रियों ने कहा", writer.SENSITIVE) and writer.has("भाजपा ने कहा", writer.POLITICAL)
    assert not writer.has("आज बारिश होगी और धूप निकलेगी", writer.SENSITIVE)
    it = {"title": "बारिश", "summary": LONG, "source": "X", "link": "http://x/1"}
    with mock.patch.object(writer, "ask", side_effect=[dict(SAFE), {"ok": True}]):
        s, _ = writer.write_story(cfg, it); assert s and not s["needs_ok"]
    with mock.patch.object(writer, "ask", side_effect=[SAFE | {"summary": SAFE["summary"].replace("18", "२१")}] * 2):
        assert "numbers" in writer.write_story(cfg, it)[1]
    with mock.patch.object(writer, "ask", side_effect=[dict(SAFE), {"ok": False, "problem": "x"}]):
        assert writer.write_story(cfg, it)[0] is None
    with mock.patch.object(writer, "ask", side_effect=[SAFE | {"summary": LONG}] * 2):
        assert "wording" in writer.write_story(cfg, it)[1]
    with mock.patch.object(writer, "ask", side_effect=[SAFE | {"sensitive": None}, {"ok": True}]):
        assert writer.write_story(cfg, it)[0]["needs_ok"]
    c = cfg | {"silence_windows": [{"from": "2027-02-08T18:00:00+05:30", "to": "2027-02-10T18:00:00+05:30"}]}
    from datetime import datetime
    assert bot.silent(c, datetime.fromisoformat("2027-02-09T10:00:00+05:30")) and not bot.silent(c, datetime.fromisoformat("2027-02-11T10:00:00+05:30"))
class FakeNet:
    """Stands in for feeds, Facebook, Instagram and GitHub."""
    def __init__(s, ig_ok=True, user="khabardonotaraf"): s.calls, s.ig_ok, s.user, s.comments, s.issue = [], ig_ok, user, [], None
    def get(s, url, **k):
        items = item("लखनऊ मौसम बारिश", LONG, "http://a/1") + item("सड़क योजना पर भाजपा सपा आमने सामने", "सड़क योजना पर भाजपा और सपा के बीच जुबानी जंग छिड़ी, एक ने फायदा गिनाया तो दूसरी ने बजट और अधूरे काम का मुद्दा उठाया, दोनों ने बयान जारी किए।", "http://a/2") + item("एग्जिट पोल", LONG, "http://a/3") + item("पुरानी", LONG, "http://a/4", 40)
        r = mock.Mock(content=f"<rss><channel>{items}</channel></rss>".encode()); r.raise_for_status = lambda: None; return r
    def request(s, m, url, **k):
        s.calls.append((m, url.split("/", 3)[3], k)); j, ok = {}, True; p = k.get("params", {}).get("fields", "")
        if "api.github.com" in url:
            if m == "POST" and url.endswith("/issues"): s.issue = {"body": k["json"]["body"], "state": "open", "user": {"login": "github-actions[bot]"}, "number": 7}; j = s.issue
            elif m == "POST": s.comments.append({"body": k["json"]["body"], "user": {"login": "github-actions[bot]"}})
            elif m == "PATCH": s.issue["state"] = "closed"
            else: j = s.comments if "comments" in url else s.issue
        elif "instagram_business" in p: j = {"id": "PG", "name": "KDT", "instagram_business_account": {"id": "IG", "username": s.user}}
        elif url.endswith("/photos"): j = {"id": "123"}
        elif p == "images": j = {"images": [{"width": 1080, "source": "http://cdn/x.jpg"}]}
        elif p.startswith("status_code"): j = {"status_code": "FINISHED"}
        elif url.endswith("/media") and not s.ig_ok: ok, j = False, {"error": {"message": "bad"}}
        else: j = {"id": "9"}
        return mock.Mock(ok=ok, status_code=200 if ok else 400, json=lambda: j, text="")
    def n(s, end): return sum(m == "POST" and u.endswith(end) for m, u, _ in s.calls)
ENV = dict(FB_PAGE_TOKEN="T", GITHUB_REPOSITORY="o/r", GITHUB_REPOSITORY_OWNER="o", GITHUB_TOKEN="t", ISSUE_NUMBER="7", COMMENT_BY="o")
def fake_ask(c, system, user):
    if system is writer.CHECK: return {"ok": True}
    return dict(POL if "भाजपा" in user else SAFE)
def go(net, fn, comment="", state=None):
    with mock.patch.dict(os.environ, ENV | {"COMMENT": comment}), mock.patch.object(bot.requests, "get", net.get), mock.patch.object(bot.requests, "request", net.request), mock.patch.object(writer, "ask", fake_ask), mock.patch.object(bot, "STATE", state): fn()
def test_flow():
    st = os.path.join(tempfile.mkdtemp(), "s.json"); one = cfg | {"feeds": cfg["feeds"][:1]}
    net = FakeNet(); go(net, lambda: bot.run(one), state=st)
    pub = [k for m, u, k in net.calls if u.endswith("/photos") and "caption" in k["data"]]
    assert len(pub) == 1 and "लखनऊ" in pub[0]["data"]["caption"]      # weather posted by itself
    assert net.n("media_publish") == 1 and net.issue                    # politics only waits
    before = net.n("/photos"); go(net, lambda: bot.run(one), state=st); assert net.n("/photos") == before  # no repeats
    go(net, lambda: bot.approve(one), "ok but change it\n\nok", st); assert net.n("media_publish") == 1
    go(net, lambda: bot.approve(one), "Ok\n\n---\n_sent by email_", st); assert net.n("media_publish") == 2 and net.issue["state"] == "closed"
    go(net, lambda: bot.approve(one), "ok", st); assert net.n("media_publish") == 2
def test_ig_failure_retry():
    st = os.path.join(tempfile.mkdtemp(), "s.json"); one = cfg | {"feeds": cfg["feeds"][:1]}
    net = FakeNet(ig_ok=False); go(net, lambda: bot.run(one), state=st); assert len(json.load(open(st))["ig_retry"]) == 1
    try: go(net, lambda: bot.approve(one), "ok", st); assert False
    except RuntimeError: pass
    n = net.n("/photos"); net.ig_ok = True; go(net, lambda: bot.approve(one), "ok", st)
    assert net.n("/photos") == n and net.issue["state"] == "closed"     # Facebook not posted twice
    go(net, lambda: bot.run(one), state=st); assert json.load(open(st))["ig_retry"] == []
def test_wrong_page():
    net = FakeNet(user="cricketfeverzone")
    try: go(net, lambda: bot.run(cfg), state="/tmp/none.json"); assert False
    except SystemExit as e: assert "STOPPED" in str(e)
    assert net.n("/photos") == 0
def test_link_goes_in_comment():
    st = os.path.join(tempfile.mkdtemp(), "s.json"); one = cfg | {"feeds": cfg["feeds"][:1]}
    net = FakeNet(); go(net, lambda: bot.run(one), state=st)
    cap = [k["data"]["caption"] for m, u, k in net.calls if u.endswith("/photos") and "caption" in k["data"]]
    com = [k["data"]["message"] for m, u, k in net.calls if u.endswith("123/comments")]
    assert "http" not in cap[0] and len(com) == 1 and "http://a/1" in com[0]
    assert "http://a/2" in net.issue["body"]                              # the owner still sees the link
    go(net, lambda: bot.approve(one), "ok", st)
    com = [k["data"]["message"] for m, u, k in net.calls if u.endswith("123/comments")]
    assert len(com) == 2 and "http://a/2" in com[1]
def test_hashtags():
    it = {"title": "बारिश", "summary": LONG, "source": "X", "link": "http://x/1"}
    d = SAFE | {"tags": ["Lucknow", "Viral", "Rain Alert"], "question": "आपके इलाके में मौसम कैसा है?"}
    with mock.patch.object(writer, "ask", side_effect=[d, {"ok": True}]): s, _ = writer.write_story(cfg, it)
    fb, ig = bot.captions(cfg, s)
    assert fb.endswith("#Lucknow #RainAlert #WeatherUpdate #KhabarDonoTaraf") and "💬 आपके" in fb
    assert ig.endswith("#Lucknow #RainAlert #WeatherUpdate #KhabarDonoTaraf") and ig.count("#") <= 5
    with mock.patch.object(writer, "ask", side_effect=[POL | {"question": "आपकी राय क्या है इस पर?"}, {"ok": True}]):
        assert writer.write_story(cfg, it)[0]["question"] == ""
def test_useful_mix():
    assert writer.guess_group("यूपी पुलिस भर्ती के लिए आवेदन शुरू") == "useful"
    assert writer.guess_group("भाजपा की योजना पर सपा का हमला") == "politics"
    it = {"title": "यूपी पुलिस भर्ती", "summary": LONG, "source": "X", "link": "http://x/1"}
    job = SAFE | {"headline": "यूपी पुलिस भर्ती के लिए आवेदन शुरू हुए", "summary": "उत्तर प्रदेश पुलिस में भर्ती के लिए सरकार ने आवेदन शुरू कर दिए हैं। उम्मीदवार ऑनलाइन फॉर्म भर सकते हैं।", "category": "jobs"}
    with mock.patch.object(writer, "ask", side_effect=[job, {"ok": True}]): s, _ = writer.write_story(cfg, it)
    assert not s["needs_ok"] and "आधिकारिक" in bot.captions(cfg, s)[0]
    bad = job | {"summary": "मुख्यमंत्री योगी ने भाजपा की बैठक में पुलिस भर्ती की घोषणा की और विपक्ष पर निशाना साधा।"}
    with mock.patch.object(writer, "ask", side_effect=[bad, {"ok": True}]): assert writer.write_story(cfg, it)[0]["needs_ok"]
def test_gap_between_timers():
    st = os.path.join(tempfile.mkdtemp(), "s.json"); one = cfg | {"feeds": cfg["feeds"][:1], "min_gap_minutes": 40}
    net = FakeNet(); go(net, lambda: bot.run(one), state=st); n = net.n("/photos"); net.calls.clear()
    go(net, lambda: bot.run(one), state=st); assert n and not net.calls
def test_useful_comes_first():
    st = os.path.join(tempfile.mkdtemp(), "s.json"); one = cfg | {"feeds": cfg["feeds"][:1], "mix": bot.load_cfg()["mix"]}
    net = FakeNet(); go(net, lambda: bot.run(one), state=st)
    assert net.n("media_publish") == 1 and net.issue is None   # everyday story posted, no politics draft yet
@mock.patch.object(bot.os.path, "exists", lambda p: "2026-12-26-" in p)   # the scripts of that day exist
def test_due_reel():
    from datetime import datetime
    t = lambda h, d="2026-12-26": datetime.fromisoformat(f"{d}T{h}:00+05:30")
    c = cfg | {"reel_hours": [9, 13, 19], "reel_gap_minutes": 150}
    full = lambda h: {"facebook": "1", "instagram": "2", "at": t(h).isoformat()}
    assert bot.due_reel(c, {}, t("08:59")) is None
    assert bot.due_reel(c, {}, t("09:20")) == "2026-12-26-1"
    assert bot.due_reel(c, {"2026-12-26-1": full("09:20")}, t("11:00")) is None          # too soon
    assert bot.due_reel(c, {"2026-12-26-1": full("09:20")}, t("12:30")) is None          # second not due yet
    assert bot.due_reel(c, {"2026-12-26-1": full("09:20")}, t("13:20")) == "2026-12-26-2"
    half = {"2026-12-26-1": {"facebook": "1", "at": t("09:20").isoformat()}}
    assert bot.due_reel(c, half, t("10:20")) == "2026-12-26-1"                           # finish a half-posted reel
    assert bot.due_reel(c, {}, t("20:00", "2030-01-01")) is None                         # no script that day
def test_reel_rules():
    import copy, reel
    ex = json.load(open(os.path.join(os.path.dirname(bot.__file__), "reels", "example.json"), encoding="utf-8"))
    assert reel.check_script(ex) == []
    one = copy.deepcopy(ex); one["facts"][0]["urls"] = ["https://www.a.com/1", "https://hindi.a.com/2"]
    assert any("2 different" in x for x in reel.check_script(one))
    num = copy.deepcopy(ex); num["scenes"][2]["lines"][0][0] = "नुकसान का 90%"
    assert any("90" in x for x in reel.check_script(num))
    pol = copy.deepcopy(ex); pol["category"] = "politics"; assert reel.check_script(pol)
def test_serious_posters_stay_serious():
    p = poster.choose({"category": "crime", "icons": ["party-popper", "warning"]}); assert "party-popper" not in p and p[0] == "warning"
def test_long_description():
    s = SAFE | {"category": "scheme", "source": "X", "link": "http://x", "tags": [], "points": ["आवेदन ऑनलाइन होगा और फीस नहीं लगेगी।"]}
    fb, ig = bot.captions(cfg, s)
    assert "मुख्य बातें" in fb and "फॉलो करें" in fb and len(ig) <= 2200
    assert "फॉलो करें" not in bot.captions(cfg, s | {"category": "crime"})[0]
    page = '<script type="application/ld+json">{"@graph":[{"@type":"NewsArticle","articleBody":"<p>पूरा लेख</p>"}]}</script>'
    with mock.patch.object(bot.requests, "get", lambda *a, **k: mock.Mock(text=page, raise_for_status=lambda: None)): assert bot.article_text("http://x") == "पूरा लेख"
def test_copied_point_is_dropped():
    it = {"title": "बारिश", "summary": LONG, "source": "X", "link": "http://x/1"}
    d = SAFE | {"points": [LONG[:120], "बादल अगले दिन भी बने रह सकते हैं, ऐसा अनुमान है।"]}
    with mock.patch.object(writer, "ask", side_effect=[d, {"ok": True}]): s, _ = writer.write_story(cfg, it)
    assert s and len(s["points"]) == 1
def story(title, mins, src, wide=True, official=False, link=None):
    return {"title": title, "summary": "", "source": src, "link": link or f"http://{src}/{abs(hash(title))}", "date": bot.now() - timedelta(minutes=mins), "wide": wide, "official": official}
A1 = story("सुप्रीम कोर्ट के रिटायर्ड जज पंकज मित्थल बने उत्तर प्रदेश के नए लोकायुक्त", 12, "Dainik Jagran")
A2 = story("सुप्रीम कोर्ट के रिटायर्ड जज पंकज मित्थल बने यूपी के नए लोकायुक्त, आदेश जारी", 50, "Navbharat Times")
def test_related_headlines():
    assert bot.related(A1["title"], A2["title"])
    assert not bot.related("छत्तीसगढ़ के बिलासपुर में दर्दनाक हादसा, पानी की बाल्टी में डूबने से एक साल की बच्ची की मौत", "Ghazipur News पिकअप की चपेट में आने से बालक की मौत")
    assert not bot.related("पुरानी पेंशन के लंबित मामलों पर 15 दिन में होगा फैसला", "Jalaun News कुत्तों ने एक दिन में 15 को काटा")
def test_fast_lane_choice():
    use = story("बिजली बिल समाधान योजना 1 जनवरी से लागू होगी", 20, "Dainik Jagran")
    town = story("Mau News कबड्डी में मधुबन की छात्राओं की टीम जीती", 3, "Amar Ujala")
    lone = story("मेले में पहुंचे हजारों पर्यटक, बाजार सजे", 5, "Aaj Tak")
    old = story("पीएफ खाते पर ब्याज की नई दर घोषित हुई", 200, "Dainik Jagran")
    items = [town, lone, old, use, A1]; pool = items + [A2]
    got = bot.choose(cfg, {}, {}, [dict(x) for x in items], pool, False)
    assert [g["title"] for g in got] == [A1["title"]]                          # a single paper's story waits for a quiet time
    got = bot.choose(cfg, {}, {}, [dict(x) for x in items], pool, True)
    assert got[-1]["title"] == old["title"] and got[-1]["lane"] == "slow" and len(got) == 3   # town page and lone story never
def test_pace_and_night():
    from datetime import datetime
    c = bot.load_cfg(); t = lambda h: datetime(2026, 12, 27, h, 5, tzinfo=bot.IST)
    assert [bot.allowed_now(c, 10, t(h)) for h in (7, 11, 15, 20)] == [3, 5, 8, 10] and [bot.allowed_now(c, c["auto_posts_per_day"], t(h)) for h in (7, 11, 15, 20)] == [1, 2, 3, 4] and bot.allowed_now(c, 3, t(7)) == 1
    net = FakeNet(); st = os.path.join(tempfile.mkdtemp(), "s.json")
    with mock.patch.object(bot, "now", lambda: t(3)): go(net, lambda: bot.run(c), state=st)
    assert not net.calls
def test_sitemap_and_rbi():
    x = '<urlset><url><loc>http://j/1.html</loc><news:news><news:publication_date>2026-12-27T01:10:00+05:30</news:publication_date><news:title><![CDATA[नई खबर &amp; काम]]></news:title></news:news></url><url><loc>http://j/videoshow/2</loc><news:publication_date>2026-12-27T01:10:00+05:30</news:publication_date><news:title>x</news:title></url></urlset>'
    got = bot.parse_sitemap(x.encode(), "J"); assert len(got) == 1 and got[0]["title"] == "नई खबर & काम"
    st, a, b = {}, story("RBI UPI rule", 900, "RBI", link="http://r/1"), story("RBI KYC rule", 900, "RBI", link="http://r/2")
    bot.official_dates([a], st); assert bot.age_min(a) > 1000                 # what was already there is old
    bot.official_dates([a, b], st); assert bot.age_min(b) < 2 and bot.age_min(a) > 1000
GOV = {"headline": "यूपी सरकार ने बिजली बिल में छूट की तारीख तय की", "summary": "उत्तर प्रदेश सरकार ने बताया कि बिजली बिल में छूट का लाभ अगले महीने से मिलेगा। उपभोक्ता केंद्र पर पंजीकरण करा सकेंगे।", "other_side": "", "category": "politics", "sensitive": True, "routine_government": True, "tags": ["UttarPradesh"]}
def gov_run(d, agree, others=True):
    body = "बिजली विभाग के मुताबिक पुराने बकाये वाले परिवारों के लिए राहत अगले माह शुरू की जाएगी और शिविर लगाए जाएंगे। " * 6
    it = story("बिजली बिल बकाये पर राहत का ऐलान, शिविर लगेंगे", 9, "Dainik Jagran"); o = story("बिजली बिल बकाये पर राहत का ऐलान हुआ, शिविर तय", 30, "Amar Ujala")
    def ask(c, system, user): return {"ok": True} if system is writer.CHECK else {"ok": agree} if system is writer.AGREE else dict(d)
    def cand(c, s, log=True, pool=None): pool += [it, o] if others else [it]; return [dict(it)]
    net = FakeNet(); st = os.path.join(tempfile.mkdtemp(), "s.json")
    with mock.patch.object(bot, "candidates", cand), mock.patch.object(bot, "article_text", lambda l: body), mock.patch.dict(os.environ, ENV), mock.patch.object(bot.requests, "request", net.request), mock.patch.object(writer, "ask", ask), mock.patch.object(bot, "STATE", st): bot.run(cfg)
    return net.n("media_publish"), bool(net.issue)
def test_routine_government():
    assert gov_run(GOV, True) == (1, False)                                   # confirmed by a second paper: goes out
    assert gov_run(GOV, False) == (0, True) and gov_run(GOV, True, False) == (0, False)   # not confirmed: waits; one paper only: not even tried
    assert gov_run(GOV | {"summary": GOV["summary"] + " भाजपा ने इसे सराहा।"}, True) == (0, True)       # any party: waits
    assert gov_run(GOV | {"summary": GOV["summary"] + " समाजवादी पार्टी ने सवाल उठाए।"}, True) == (0, True)
    assert gov_run(GOV | {"summary": GOV["summary"] + " एक आरोपी गिरफ्तार हुआ।"}, True) == (0, True)
    assert gov_run(GOV | {"category": "crime"}, True) == (0, True) and gov_run(GOV | {"routine_government": False}, True) == (0, True)
def test_crime_needs_three_papers():
    a, b, c3 = (story("मॉल में पार्टी के दौरान मारपीट, युवक घायल अस्पताल पहुंचा", m, src) for m, src in ((5, "Aaj Tak"), (9, "Dainik Jagran"), (12, "Amar Ujala")))
    use = story("बिजली बिल समाधान योजना 1 जनवरी से लागू होगी", 28, "Dainik Jagran")
    use2 = story("बिजली बिल समाधान योजना 1 जनवरी से लागू, जानें नियम", 40, "Amar Ujala")
    pick = lambda pool: [x["title"] for x in bot.choose(cfg, {}, {}, [dict(a), dict(use)], pool, False)]
    assert pick([a, b, use, use2]) == [use["title"]] and pick([a, b, c3, use, use2]) == [use["title"], a["title"]]
def test_instagram_reel_tries_again_but_publishes_once():
    g = bot.Graph.__new__(bot.Graph); g.ig, g.page, g.cfg = "IG", "PG", cfg; calls = []; refuse = [2]
    def call(m, path, what, **k): calls.append(path); return {"uri": "u", "id": "9", "status_code": "FINISHED"}
    def send(u, f, w):
        assert f == "light.mp4"
        if refuse[0]: refuse[0] -= 1; raise RuntimeError("ProcessingFailedError")
    g.call, g._send_file = call, send
    with mock.patch.object(bot, "light_copy", lambda p: "light.mp4"), mock.patch.object(bot.time, "sleep", lambda s: None):
        assert g._ig_direct("r.mp4", "c") == "9" and calls.count("IG/media") == 3 and calls.count("IG/media_publish") == 1
        refuse[0], calls[:] = 9, []
        try: g._ig_direct("r.mp4", "c"); assert False
        except RuntimeError: assert "IG/media_publish" not in calls
def test_every_moment_of_a_reel_can_be_drawn():
    import numpy as np, reel
    ex = json.load(open(os.path.join(os.path.dirname(bot.__file__), "reels", "example.json"), encoding="utf-8")); n, sr = len(ex["scenes"]), 24000
    film = reel.Film(ex, np.random.RandomState(1).rand(int(n * 1.6 * sr)) * .5, sr, [(i * 1.6, i * 1.6 + 1.6) for i in range(n)])
    assert all(film.frame(i).shape == (1920, 1080, 3) for i in range(film.nf))
def test_five_reels_a_day():
    c, t, done, went = bot.load_cfg(), lambda h, m: bot.datetime(2026, 12, 30, h, m, tzinfo=bot.IST), {}, []
    with mock.patch.object(bot.os.path, "exists", lambda p: True):
        for h, m in ((7, 7), (9, 7), (12, 7), (15, 7), (18, 7), (20, 7), (22, 7)):
            n = bot.due_reel(c, done, t(h, m))
            if n: went.append(f"{h}:{n[-1]}"); done[n] = {"facebook": "1", "instagram": "1", "at": t(h, m).isoformat()}
    assert went == ["9:1", "12:2", "15:3", "18:4", "20:5"] and c["reels_per_day"] == 5
def limit_net(status):
    net = FakeNet(); old = net.request
    def request(m, url, **k):
        if url.endswith("/media_publish"): net.calls.append((m, url, k)); return mock.Mock(ok=False, status_code=403, json=lambda: {"error": {"message": "Application request limit reached"}}, text="")
        if (k.get("params") or {}).get("fields") == "status_code": return mock.Mock(ok=True, status_code=200, json=lambda: {"status_code": status}, text="")
        return old(m, url, **k)
    net.request = request; return net
def test_instagram_error_never_posts_twice():
    one = cfg | {"feeds": cfg["feeds"][:1]}
    for status in ("PUBLISHED", "FINISHED"):
        st = os.path.join(tempfile.mkdtemp(), "s.json"); net = limit_net(status)
        with mock.patch.object(bot.time, "sleep", lambda s: None):
            go(net, lambda: bot.run(one), state=st); go(net, lambda: bot.run(one), state=st)
            assert net.n("media_publish") == 1 and json.load(open(st))["ig_retry"] == []
            go(net, lambda: bot.approve(one), "ok", st); go(net, lambda: bot.approve(one), "ok", st)
            assert net.n("media_publish") == 2 and net.issue["state"] == "closed"
def test_greeting():
    import reel
    r = json.load(open(os.path.join(os.path.dirname(bot.__file__), "reels", "new-year-2027.json"), encoding="utf-8"))
    assert reel.check_script(r) == []
    assert reel.check_script(r | {"caption": r["caption"] + " ₹500"}) and reel.check_script(r | {"caption": "नमस्ते"})
    t = bot.datetime(2026, 12, 31, 20, 7, tzinfo=bot.IST)
    with mock.patch.object(bot.os.path, "exists", lambda p: True):
        four = {f"2026-12-31-{n}": {"facebook": "1", "instagram": "1", "at": "2026-12-31T09:00:00+05:30"} for n in (1, 2, 3, 4)}
        ny = {"new-year-2027": {"extra": True, "facebook": "1", "instagram": "1", "at": "2026-12-31T19:00:00+05:30"}}
        assert bot.due_reel(bot.load_cfg(), four | ny, t) == "2026-12-31-5"
