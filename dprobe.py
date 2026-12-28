S=[dict(headline="1 जनवरी से बिजली बिल समाधान योजना, सरचार्ज में 100% छूट",summary="बिजली बिल के बकायेदारों के लिए 1 जनवरी से योजना शुरू होगी। पहले चरण में 31 जनवरी तक भुगतान पर सरचार्ज में 100% छूट मिलेगी। पंजीकरण बिजली दफ्तर या ऐप से होगा।",category="scheme",source="Amar Ujala",icons=["light-bulb","rupee-notes","spiral-calendar"]),
dict(headline="जियो ने पेश किए नए रिचार्ज और डेटा पैक",summary="कंपनी ने नए प्लान जारी किए हैं। ग्राहक ऐप और वेबसाइट से रिचार्ज कर सकते हैं।",category="tech",source="TV9 Hindi",icons=[]),
dict(headline="12वीं पास के लिए सिपाही के 2,954 पदों पर भर्ती शुरू",summary="उत्तर प्रदेश में सिपाही के 2,954 पदों पर आवेदन चल रहे हैं। आवेदन की आखिरी तारीख 10 जनवरी 2027 है। आवेदन से पहले OTR करना जरूरी है।",category="jobs",source="Live Hindustan",icons=["briefcase","clipboard","alarm-clock"]),
dict(headline="संसदीय समिति ने चुनाव आयोग से मतदाता सूची पर जवाब मांगा",summary="समिति ने मतदाता सूची की निजता और सुरक्षा पर सवाल पूछे। आयोग को लिखित जवाब देने के लिए कहा गया है।",other_side="आयोग का कहना है कि वह इन सवालों का जवाब देने के लिए बाध्य नहीं है।",category="politics",source="Dainik Jagran",icons=[])]
def go():
    import bot,poster,os,requests,time
    c=bot.load_cfg()
    for s in S: print("D",s["category"],len(poster.make_poster(s,c,"28 दिसंबर 2026")))
    h={"x-goog-api-key":os.environ["GEMINI_API_KEY"].strip()}; u="https://generativelanguage.googleapis.com/v1beta/"
    m=[x["name"][7:] for x in requests.get(u+"models?pageSize=200",headers=h,timeout=30).json().get("models",[]) if "generateContent" in x.get("supportedGenerationMethods",[])]
    m=[x for x in m if ("flash" in x or "gemma" in x) and not any(k in x for k in ("image","tts","audio","live","robot","computer"))]; print("D models",m)
    for x in m:
        t=time.time()
        try:
            r=requests.post(u+f"models/{x}:generateContent",headers=h,timeout=40,json={"contents":[{"parts":[{"text":"Return only JSON with one key ok = true"}]}],"generationConfig":{"responseMimeType":"application/json"}}); print("D",x,r.status_code,round(time.time()-t,1),r.text[:90].replace("\n"," ") if not r.ok else "")
        except Exception as e: print("D",x,type(e).__name__)
