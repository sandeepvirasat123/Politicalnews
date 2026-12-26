import re,requests,bot
from datetime import datetime,timedelta
F="""https://rbi.org.in/pressreleases_rss.xml
https://rbi.org.in/notifications_rss.xml
https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=2&Regid=1
https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1
https://pib.gov.in/RssMain.aspx?ModId=6&Lang=2&Regid=3
https://www.amarujala.com/rss/breaking-news.xml
https://www.aajtak.in/rssfeeds/?id=home
https://rss.jagran.com/rss/news/national.xml
https://www.jagran.com/rss/news-national.xml
https://navbharattimes.indiatimes.com/rssfeedsdefault.cms
https://hindi.economictimes.com/rssfeedsdefault.cms
https://www.bhaskar.com/rss-v1--category-1061.xml
https://www.bhaskar.com/rss-v1--category-7911.xml
https://zeenews.india.com/hindi/india.xml
https://hindi.news18.com/commonfeeds/v1/hin/rss/business/business.xml
https://hindi.news18.com/commonfeeds/v1/hin/rss/nation/nation.xml
https://www.abplive.com/business/feed
https://www.abplive.com/news/india/feed
https://www.tv9hindi.com/india/feed
https://www.tv9hindi.com/feed
https://api.livehindustan.com/feeds/rss/national/rssfeed.xml
https://api.livehindustan.com/feeds/rss/news/rssfeed.xml
https://api.livehindustan.com/feeds/rss/india-news/rssfeed.xml
https://feeds.feedburner.com/ndtvkhabar-india
https://www.indiatv.in/rssnews/topstory-business.xml
https://www.indiatv.in/rssnews/topstory.xml
https://www.livehindustan.com/news-sitemap.xml
https://www.jagran.com/news-sitemap.xml
https://www.amarujala.com/news-sitemap.xml
https://www.tv9hindi.com/news-sitemap.xml""".split()
def ages(raw):
    try:
        it=bot.parse_feed(raw,"x")
        if it: return [bot.now()-i["date"] for i in it],it[0]["title"][:50]+" | "+str(len(it[0]["summary"]))
    except Exception: pass
    t=raw.decode("utf-8","ignore"); d=re.findall(r"<news:publication_date>\s*(?:<!\[CDATA\[)?([^<\]]+)",t); out=[]
    for x in d:
        try:
            z=datetime.fromisoformat(x.strip().replace("Z","+00:00")); out.append(bot.now()-(z if z.tzinfo else z.replace(tzinfo=bot.IST)))
        except ValueError: pass
    return out,"SITEMAP" if out else t[:80].replace("\n"," ")
def go():
    for u in F+[f["url"] for f in bot.load_cfg()["feeds"]]:
        try:
            r=requests.get(u,headers=bot.UA,timeout=20); a,x=ages(r.content)
            m=sorted(int(i.total_seconds()/60) for i in a); print("P",r.status_code,u,"n",len(m),"newest",m[:5],"<30:",sum(i<30 for i in m),"<60:",sum(i<60 for i in m),"|",x)
        except Exception as e: print("P ERR",u,str(e)[:80])
    for h in ("www.livehindustan.com","www.jagran.com","www.amarujala.com","ndtv.in","www.aajtak.in","navbharattimes.indiatimes.com","www.pib.gov.in"):
        try: print("R",h,re.findall(r"(?i)sitemap:\s*(\S*news\S*)",requests.get(f"https://{h}/robots.txt",headers=bot.UA,timeout=20).text)[:6])
        except Exception as e: print("R ERR",h,str(e)[:60])
