import re,requests,bot,html
from datetime import datetime
S={"Dainik Jagran":"https://www.jagran.com/news-sitemap.xml","Navbharat Times":"https://navbharattimes.indiatimes.com/staticsitemap/nbt/news/sitemap-48hours.xml","NBT2":"https://navbharattimes.indiatimes.com/news-sitemap.xml","Aaj Tak":"https://www.aajtak.in/rssfeeds/news-sitemap.xml","Amar Ujala":"https://www.amarujala.com/sitemap-news-v1.xml","Live Hindustan":"https://www.livehindustan.com/news-sitemap.xml"}
def go():
    al=[]
    for n,u in S.items():
        try:
            r=requests.get(u,headers=bot.UA,timeout=25); t=r.content.decode("utf-8","ignore"); it=[]
            for b in re.findall(r"<url>(.*?)</url>",t,re.S):
                g=lambda k:html.unescape(re.sub(r"<!\[CDATA\[|\]\]>","",(re.search(rf"<{k}>(.*?)</{k}>",b,re.S) or [0,""])[1])).strip()
                try: d=datetime.fromisoformat(g("news:publication_date").replace("Z","+00:00"))
                except ValueError: continue
                d=d if d.tzinfo else d.replace(tzinfo=bot.IST); it.append((int((bot.now()-d).total_seconds()/60),g("news:title"),g("loc")))
            it.sort(); al+=[(n,)+x for x in it if 0<=x[0]<240]
            print("P",r.status_code,n,len(it),"newest",[x[0] for x in it[:8]],"<30",sum(0<=x[0]<30 for x in it), t[:60].replace("\n"," ") if not it else "")
            for a,ti,l in [x for x in it if x[0]>=0][:4]: print("P   ",a,ti[:90],l[-60:],"BODY",len(bot.article_text(l)))
        except Exception as e: print("P ERR",n,str(e)[:90])
    for i,a in enumerate(al):
        for b in al[i+1:]:
            if a[0]!=b[0]:
                x,y=set(bot.writer.words(a[2])),set(bot.writer.words(b[2])); s=len(x&y)/max(1,min(len(x),len(y)))
                if s>=.4: print(f"P M {s:.2f}",a[0],a[2][:80],"||",b[0],b[2][:80])
