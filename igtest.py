import subprocess,time,bot
def enc(o,*a): subprocess.run(["ffmpeg","-y","-loglevel","error","-i","reel_out.mp4",*a,"-movflags","+faststart",o],check=True)
V=["-c:v","libx264","-preset","veryfast","-profile:v","main","-level","4.0","-b:v","5M","-maxrate","6M","-bufsize","10M","-g","60","-sc_threshold","0","-flags","+cgop","-pix_fmt","yuv420p"]
A=["-c:a","aac","-b:a","128k","-ar","48000","-ac","2"]
sp=lambda k:["-filter_complex",f"[0:v]setpts=PTS/{k},fps=30[v];[0:a]atempo={k}[a]","-map","[v]","-map","[a]"]
def go(g):
    L=lambda w,h,b,r=30:["-vf",f"scale={w}:{h}:flags=lanczos,setsar=1","-r",str(r),"-c:v","libx264","-preset","slow","-profile:v","main","-level","3.1","-b:v",b,"-maxrate",b,"-bufsize","4M","-g","60","-sc_threshold","0","-flags","+cgop","-pix_fmt","yuv420p"]
    enc("p720.mp4",*L(720,1280,"2M"),*A); enc("p720r24.mp4",*L(720,1280,"1500k",24),*A); enc("p720x128.mp4",*sp(1.28),"-s","720x1280",*V[:2],"-preset","slow","-profile:v","main","-b:v","2M","-g","60","-pix_fmt","yuv420p",*A)
    for rnd in (1,2,3,4):
        for f in ("p720.mp4","p720r24.mp4","p720x128.mp4"):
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
