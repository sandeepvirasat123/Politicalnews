import requests
def go(g):
    out,url,p=[],f"{g.base}/{g.ig}/media",{"fields":"id,timestamp,media_type,permalink,caption","limit":50}
    while url:
        r=requests.get(url,headers=g.h,params=p,timeout=60); j=r.json()
        if "error" in j: print("Q ERR",j["error"].get("message")); break
        out+=j["data"]; url=(j.get("paging") or {}).get("next"); p=None
    print("Q usage",r.headers.get("x-app-usage"),"|",(r.headers.get("x-business-use-case-usage") or "")[:300]); print("Q total",len(out))
    by={}
    for m in out[::-1]: by.setdefault((m["media_type"],(m.get("caption") or "")[:120]),[]).append(m)
    for (t,c),v in by.items():
        if len(v)>1: print("Q DUP",t,c[:45].replace("\n"," "),"|",len(v)," ".join(x["timestamp"][5:16]+"="+x["permalink"].rstrip("/").split("/")[-1]+"="+x["id"] for x in v))
