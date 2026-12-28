import subprocess,time,bot
def enc(o,*a): subprocess.run(["ffmpeg","-y","-loglevel","error","-i","reel_out.mp4",*a,"-movflags","+faststart",o],check=True)
V=["-c:v","libx264","-preset","veryfast","-profile:v","main","-level","4.0","-b:v","5M","-maxrate","6M","-bufsize","10M","-g","60","-sc_threshold","0","-flags","+cgop","-pix_fmt","yuv420p"]
A=["-c:a","aac","-b:a","128k","-ar","48000","-ac","2"]
sp=lambda k:["-filter_complex",f"[0:v]setpts=PTS/{k},fps=30[v];[0:a]atempo={k}[a]","-map","[v]","-map","[a]"]
def go(g):
    enc("safe.mp4",*V,*A); enc("t43.mp4","-t","43",*V,*A); enc("t38.mp4","-t","38",*V,*A); enc("t30.mp4","-t","30",*V,*A); enc("x115.mp4",*sp(1.15),*V,*A); enc("x128.mp4",*sp(1.28),*V,*A)
    for rnd in (1,2,3):
        for f in ("reel_out.mp4","safe.mp4","t43.mp4","x115.mp4","t38.mp4","x128.mp4","t30.mp4"):
            d=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration,size","-of","csv=p=0",f],capture_output=True,text=True).stdout.strip()
            try:
                c=g.call("POST",f"{g.ig}/media","start",data={"media_type":"REELS","upload_type":"resumable","caption":"test, never published","share_to_feed":"true"})
                g._send_file(c["uri"],f,"up"); st="?"
                for _ in range(40):
                    st=g.call("GET",c["id"],"st",params={"fields":"status_code,status"})
                    if st.get("status_code")!="IN_PROGRESS": break
                    time.sleep(4)
                print("T",rnd,f,d,"->",st.get("status_code"),str(st.get("status"))[:60])
            except Exception as e: print("T",rnd,f,d,"-> REFUSED",str(e)[:120])
