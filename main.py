import os,sqlite3,time,secrets,hashlib,re,json,asyncio
from fastapi import FastAPI,Request,Header,UploadFile,File,Form
from fastapi.responses import FileResponse,StreamingResponse,JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import httpx
BASE=os.path.dirname(os.path.abspath(__file__));DB=os.path.join(BASE,"talentc.db")
UP=os.path.join(BASE,"uploads");os.makedirs(UP,exist_ok=True)
app=FastAPI(title="TALENTC Tube")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
app.mount("/uploads",StaticFiles(directory=UP),name="uploads")
DEV={"username":"tinashe_chabwinja","name":"Tinashe Chabwinja","bio":"Founder and developer of TALENTC Tube. Building Zimbabwe reels for low-data Africa.","location":"Warren Park, Harare, Zimbabwe","whatsapp":"263777647498","email":"tinashechabwinja@gmail.com","website":"https://talentc-tube-zw.netlify.app"}
def db():
 c=sqlite3.connect(DB,timeout=30,check_same_thread=False);c.row_factory=sqlite3.Row
 c.execute("PRAGMA journal_mode=WAL");c.execute("PRAGMA synchronous=NORMAL");c.execute("PRAGMA busy_timeout=30000");return c
def init():
 c=db();c.executescript("""
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,salt TEXT,passhash TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS tokens(token TEXT PRIMARY KEY,user_id INTEGER);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,username TEXT,ip TEXT,created INTEGER,expires INTEGER);
CREATE TABLE IF NOT EXISTS login_attempts(username TEXT,ip TEXT,attempts INTEGER,locked_until INTEGER,PRIMARY KEY(username,ip));
CREATE TABLE IF NOT EXISTS profiles(username TEXT PRIMARY KEY,display_name TEXT,bio TEXT,location TEXT,website TEXT,avatar TEXT,cover TEXT);
CREATE TABLE IF NOT EXISTS user_contacts(username TEXT PRIMARY KEY,email TEXT,phone TEXT,whatsapp TEXT,city TEXT);
CREATE TABLE IF NOT EXISTS media_posts(id INTEGER PRIMARY KEY,username TEXT,type TEXT,title TEXT,body TEXT,filename TEXT,media_type TEXT,place TEXT,category TEXT,price TEXT,whatsapp TEXT,views INTEGER DEFAULT 0,created INTEGER);
CREATE TABLE IF NOT EXISTS business_ads(id INTEGER PRIMARY KEY,username TEXT,business_name TEXT,title TEXT,description TEXT,category TEXT,price TEXT,whatsapp TEXT,location TEXT,filename TEXT,media_type TEXT,views INTEGER DEFAULT 0,clicks INTEGER DEFAULT 0,created INTEGER);
CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY,video_key TEXT,username TEXT,text TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS video_likes(video_key TEXT,username TEXT,PRIMARY KEY(video_key,username));
CREATE TABLE IF NOT EXISTS follows(follower TEXT,creator TEXT,PRIMARY KEY(follower,creator));
CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,username TEXT,text TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS stories(id INTEGER PRIMARY KEY,username TEXT,text TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS gigs(id INTEGER PRIMARY KEY,username TEXT,title TEXT,price TEXT,whatsapp TEXT,category TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS polls(id INTEGER PRIMARY KEY,username TEXT,question TEXT,option_a TEXT,option_b TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS poll_votes(poll_id INTEGER,username TEXT,choice TEXT,PRIMARY KEY(poll_id,username));
CREATE TABLE IF NOT EXISTS wallet(username TEXT PRIMARY KEY,balance REAL DEFAULT 0,gift_points INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY,username TEXT,amount REAL,note TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS history(username TEXT,video_key TEXT,title TEXT,url TEXT,platform TEXT,created INTEGER,PRIMARY KEY(username,video_key));
CREATE TABLE IF NOT EXISTS blocked(username TEXT,blocked TEXT,PRIMARY KEY(username,blocked));
CREATE TABLE IF NOT EXISTS reports_video(id INTEGER PRIMARY KEY,username TEXT,video_key TEXT,reason TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS live_reports(id INTEGER PRIMARY KEY,type TEXT,place TEXT,message TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS battle_votes(username TEXT,place TEXT,week TEXT,PRIMARY KEY(username,week));
CREATE TABLE IF NOT EXISTS passport(username TEXT PRIMARY KEY,skill TEXT,level TEXT,page_type TEXT);
CREATE TABLE IF NOT EXISTS sounds(id INTEGER PRIMARY KEY,username TEXT,title TEXT,category TEXT,uses INTEGER DEFAULT 0,created INTEGER);
CREATE TABLE IF NOT EXISTS fingerprints(hash TEXT PRIMARY KEY,username TEXT,title TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS lessons_done(username TEXT,lesson TEXT,PRIMARY KEY(username,lesson));
CREATE TABLE IF NOT EXISTS support_logs(id INTEGER PRIMARY KEY,username TEXT,question TEXT,answer TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS shares(id INTEGER PRIMARY KEY,video_key TEXT,username TEXT,created INTEGER);
CREATE TABLE IF NOT EXISTS autosave(username TEXT,key TEXT,value TEXT,updated INTEGER,PRIMARY KEY(username,key));
CREATE TABLE IF NOT EXISTS views_log(video_key TEXT,views INTEGER DEFAULT 0,PRIMARY KEY(video_key));
""");c.commit();c.close()
init()
@app.middleware("http")
async def sec(req,call):
 r=await call(req);r.headers["X-Content-Type-Options"]="nosniff";r.headers["X-Frame-Options"]="SAMEORIGIN"
 r.headers["Cache-Control"]="no-store" if req.url.path.startswith("/api/") else "public";return r
def norm(s):return re.sub(r"[^a-z0-9_.-]","",str(s or "").strip().lower().replace(" ","_"))[:40]
def hp(p,s):return hashlib.sha256((s+p).encode()).hexdigest()
def strong(p):return len(p)>=8 and any(c.isdigit() for c in p) and any(c.isalpha() for c in p)
def ip(req):return req.headers.get("x-forwarded-for","").split(",")[0].strip() or (req.client.host if req.client else "unknown")
def user(auth):
 t=auth.replace("Bearer ","").strip()
 if not t:return None
 c=db();r=c.execute("SELECT users.* FROM tokens JOIN users ON users.id=tokens.user_id WHERE token=?",(t,)).fetchone();c.close();return dict(r) if r else None
def notify(u,text):
 if u:c=db();c.execute("INSERT INTO notifications(username,text,created) VALUES(?,?,?)",(u,text[:300],int(time.time())));c.commit();c.close()
def ensure(name):
 name=norm(name);c=db();r=c.execute("SELECT * FROM users WHERE username=?",(name,)).fetchone()
 if r:c.close();return dict(r)
 s=secrets.token_hex(16);cur=c.execute("INSERT INTO users(username,salt,passhash,created) VALUES(?,?,?,?)",(name,s,hp(secrets.token_urlsafe(24),s),int(time.time())))
 c.execute("INSERT OR IGNORE INTO profiles(username,display_name) VALUES(?,?)",(name,name));c.execute("INSERT OR IGNORE INTO wallet(username) VALUES(?)",(name,));c.commit()
 r=c.execute("SELECT * FROM users WHERE id=?",(cur.lastrowid,)).fetchone();c.close();return dict(r)
def token(u,addr=""):
 t=secrets.token_urlsafe(48);c=db();c.execute("INSERT INTO tokens VALUES(?,?)",(t,u["id"]))
 c.execute("INSERT OR REPLACE INTO sessions VALUES(?,?,?,?,?)",(t,u["username"],addr,int(time.time()),int(time.time())+2592000))
 c.execute("INSERT OR IGNORE INTO wallet(username) VALUES(?)",(u["username"],));c.commit();c.close();return t
def followers(name):
 c=db();r=[x["follower"] for x in c.execute("SELECT follower FROM follows WHERE creator=?",(name,))];c.close();return r
@app.get("/")
def home():return FileResponse(os.path.join(BASE,"index.html"))
@app.get("/u/{username}")
def ulink(username:str):return FileResponse(os.path.join(BASE,"index.html"))
@app.get("/v/{video_id}")
def vlink(video_id:int):return FileResponse(os.path.join(BASE,"index.html"))
@app.get("/api/health")
def health():return {"success":True,"online":True,"app":"TALENTC Tube","developer":DEV["name"],"time":int(time.time())}
@app.get("/api/developer")
def developer():return {"success":True,"developer":DEV}
@app.get("/api/database-health")
def dbhealth():
 c=db();d={n:c.execute(f"SELECT COUNT(*) n FROM {n}").fetchone()["n"] for n in ["users","media_posts","business_ads","comments","video_likes","follows","shares"]};c.close()
 return {"success":True,"database":"online","mode":"WAL autosave","counts":d,"time":int(time.time())}
@app.get("/api/stats")
def stats():
 c=db();q=lambda s:c.execute(s).fetchone()["n"];d={"users":q("SELECT COUNT(*) n FROM users"),"uploads":q("SELECT COUNT(*) n FROM media_posts"),"comments":q("SELECT COUNT(*) n FROM comments"),"likes":q("SELECT COUNT(*) n FROM video_likes"),"follows":q("SELECT COUNT(*) n FROM follows"),"online":q(f"SELECT COUNT(*) n FROM sessions WHERE expires>{int(time.time())}")};c.close();return d
@app.post("/api/register")
async def register(req:Request):
 d=await req.json();u=norm(d.get("username",""));p=str(d.get("password",""))
 if len(u)<3:return {"success":False,"error":"Username too short"}
 if not strong(p):return {"success":False,"error":"Password 8+ with letters and numbers"}
 c=db()
 if c.execute("SELECT id FROM users WHERE username=?",(u,)).fetchone():c.close();return {"success":False,"error":"Username taken, log in"}
 s=secrets.token_hex(16);cur=c.execute("INSERT INTO users(username,salt,passhash,created) VALUES(?,?,?,?)",(u,s,hp(p,s),int(time.time())))
 c.execute("INSERT OR IGNORE INTO profiles(username,display_name) VALUES(?,?)",(u,u));c.execute("INSERT OR IGNORE INTO wallet(username) VALUES(?)",(u,));c.commit()
 usr=dict(c.execute("SELECT * FROM users WHERE id=?",(cur.lastrowid,)).fetchone());c.close();return {"success":True,"token":token(usr,ip(req)),"username":u}
@app.post("/api/login")
async def login(req:Request):
 d=await req.json();u=norm(d.get("username",""));p=str(d.get("password",""));a=ip(req);c=db()
 r=c.execute("SELECT * FROM login_attempts WHERE username=? AND ip=?",(u,a)).fetchone()
 if r and r["locked_until"]>int(time.time()):c.close();return {"success":False,"error":"Account locked 15 minutes"}
 usr=c.execute("SELECT * FROM users WHERE username=?",(u,)).fetchone()
 if not usr or hp(p,usr["salt"])!=usr["passhash"]:
  att=(r["attempts"]+1) if r else 1;c.execute("INSERT INTO login_attempts VALUES(?,?,?,?) ON CONFLICT(username,ip) DO UPDATE SET attempts=excluded.attempts,locked_until=excluded.locked_until",(u,a,att,int(time.time())+900 if att>=5 else 0));c.commit();c.close();return {"success":False,"error":"Wrong login"}
 c.execute("DELETE FROM login_attempts WHERE username=? AND ip=?",(u,a));c.commit();usr=dict(usr);c.close();return {"success":True,"token":token(usr,a),"username":u}
@app.post("/api/google-login")
async def google(req:Request):
 cred=(await req.json()).get("credential","")
 try:
  async with httpx.AsyncClient(timeout=10) as cl:info=(await cl.get("https://oauth2.googleapis.com/tokeninfo",params={"id_token":cred})).json()
 except Exception:return {"success":False,"error":"Google login failed"}
 if not info.get("email"):return {"success":False,"error":"Google login failed"}
 name=norm(info["email"].split("@")[0]);usr=ensure(name);c=db()
 c.execute("INSERT INTO profiles(username,display_name,avatar) VALUES(?,?,?) ON CONFLICT(username) DO UPDATE SET display_name=excluded.display_name,avatar=excluded.avatar",(name,info.get("name",name),info.get("picture","")))
 c.execute("INSERT INTO user_contacts(username,email) VALUES(?,?) ON CONFLICT(username) DO UPDATE SET email=excluded.email",(name,info["email"]));c.commit();c.close()
 return {"success":True,"token":token(usr,ip(req)),"username":name,"name":info.get("name",name),"picture":info.get("picture","")}
@app.post("/api/logout-all")
def logout_all(authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False,"error":"Login first"}
 c=db();c.execute("DELETE FROM tokens WHERE user_id=?",(u["id"],));c.execute("DELETE FROM sessions WHERE username=?",(u["username"],));c.commit();c.close();return {"success":True}
@app.post("/api/change-password")
async def changepw(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json()
 if not u:return {"success":False,"error":"Login first"}
 if hp(str(d.get("old","")),u["salt"])!=u["passhash"]:return {"success":False,"error":"Old password wrong"}
 if not strong(str(d.get("new",""))):return {"success":False,"error":"Password 8+ letters and numbers"}
 s=secrets.token_hex(16);c=db();c.execute("UPDATE users SET salt=?,passhash=? WHERE id=?",(s,hp(str(d["new"]),s),u["id"]));c.commit();c.close();return {"success":True}
@app.get("/api/profile-full/{username}")
def profile(username:str):
 username=norm(username);ensure(username);c=db();p=c.execute("SELECT * FROM profiles WHERE username=?",(username,)).fetchone()
 d={"followers":c.execute("SELECT COUNT(*) n FROM follows WHERE creator=?",(username,)).fetchone()["n"],"following":c.execute("SELECT COUNT(*) n FROM follows WHERE follower=?",(username,)).fetchone()["n"],"likes":c.execute("SELECT COUNT(*) n FROM video_likes WHERE video_key IN (SELECT 'talentc:'||id FROM media_posts WHERE username=?)",(username,)).fetchone()["n"]};c.close()
 return {"success":True,"profile":dict(p) if p else {"username":username},**d}
@app.post("/api/profile/update")
async def pupdate(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json()
 if not u:return {"success":False,"error":"Login first"}
 c=db();c.execute("INSERT INTO profiles(username,display_name,bio,location,website) VALUES(?,?,?,?,?) ON CONFLICT(username) DO UPDATE SET display_name=excluded.display_name,bio=excluded.bio,location=excluded.location,website=excluded.website",(u["username"],str(d.get("display_name",""))[:60],str(d.get("bio",""))[:300],str(d.get("location",""))[:80],str(d.get("website",""))[:160]));c.commit();c.close();return {"success":True}
@app.post("/api/profile/avatar")
async def avatar(file:UploadFile=File(...),kind:str=Form("avatar"),authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False,"error":"Login first"}
 ext=os.path.splitext(file.filename or "")[1].lower()
 if ext not in [".jpg",".jpeg",".png",".webp"]:return {"success":False,"error":"Image only"}
 name=f"{u['username']}_{kind}_{int(time.time())}{ext}"
 with open(os.path.join(UP,name),"wb") as f:f.write(await file.read())
 col="cover" if kind=="cover" else "avatar";c=db();c.execute(f"INSERT INTO profiles(username,{col}) VALUES(?,?) ON CONFLICT(username) DO UPDATE SET {col}=excluded.{col}",(u["username"],"/uploads/"+name));c.commit();c.close();return {"success":True,"url":"/uploads/"+name}
@app.post("/api/contact/save")
async def contact(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json()
 if not u:return {"success":False,"error":"Login first"}
 c=db();c.execute("INSERT INTO user_contacts VALUES(?,?,?,?,?) ON CONFLICT(username) DO UPDATE SET email=excluded.email,phone=excluded.phone,whatsapp=excluded.whatsapp,city=excluded.city",(u["username"],str(d.get("email",""))[:120],str(d.get("phone",""))[:30],str(d.get("whatsapp",""))[:30],str(d.get("city",""))[:60]));c.commit();c.close();return {"success":True}
@app.get("/api/contact/me")
def mycontact(authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False}
 c=db();r=c.execute("SELECT * FROM user_contacts WHERE username=?",(u["username"],)).fetchone();c.close();return {"success":True,"contact":dict(r) if r else {}}
@app.post("/api/autosave")
async def autosave(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json()
 if not u:return {"success":False}
 c=db();c.execute("INSERT INTO autosave VALUES(?,?,?,?) ON CONFLICT(username,key) DO UPDATE SET value=excluded.value,updated=excluded.updated",(u["username"],str(d.get("key","draft"))[:40],str(d.get("value",""))[:2000],int(time.time())));c.commit();c.close();return {"success":True}
@app.get("/api/autosave/{key}")
def getauto(key:str,authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False}
 c=db();r=c.execute("SELECT * FROM autosave WHERE username=? AND key=?",(u["username"],key)).fetchone();c.close();return {"success":True,"value":r["value"] if r else ""}
def media_obj(r):return {"platform":"talentc","id":r["id"],"post_type":r["type"],"title":r["title"],"body":r["body"],"channel":r["username"],"media_type":r["media_type"],"thumbnail":"/uploads/"+r["filename"] if r["media_type"]=="image" else "","place":r["place"],"category":r["category"],"price":r["price"],"whatsapp":r["whatsapp"],"views":r["views"],"created":r["created"],"url":"/uploads/"+r["filename"],"share_path":f"/v/{r['id']}"}
@app.post("/api/media-post")
async def mediapost(title:str=Form(...),body:str=Form(""),type:str=Form("reel"),place:str=Form(""),category:str=Form("General"),price:str=Form(""),whatsapp:str=Form(""),file:UploadFile=File(...),authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False,"error":"Login first"}
 ext=os.path.splitext(file.filename or "")[1].lower();mt="video" if ext in [".mp4",".webm",".mov"] else "image" if ext in [".jpg",".jpeg",".png",".webp"] else ""
 if not mt:return {"success":False,"error":"Video or picture only"}
 data=await file.read()
 if len(data)>80*1024*1024:return {"success":False,"error":"Under 80MB"}
 fp=hashlib.sha256(data).hexdigest();c=db();old=c.execute("SELECT * FROM fingerprints WHERE hash=?",(fp,)).fetchone()
 if old:c.close();return {"success":False,"error":f"Content Shield: already posted by @{old['username']}"}
 name=f"{u['username']}_{type}_{int(time.time())}{ext}"
 with open(os.path.join(UP,name),"wb") as f:f.write(data)
 c.execute("INSERT INTO fingerprints VALUES(?,?,?,?)",(fp,u["username"],title[:160],int(time.time())))
 cur=c.execute("INSERT INTO media_posts(username,type,title,body,filename,media_type,place,category,price,whatsapp,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(u["username"],type,title[:200],body[:600],name,mt,place[:60],category[:40],price[:40],whatsapp[:30],int(time.time())));c.commit();pid=cur.lastrowid;c.close()
 for f in followers(u["username"]):notify(f,f"@{u['username']} posted {type}: {title[:80]}")
 return {"success":True,"id":pid,"url":"/uploads/"+name,"share_path":f"/v/{pid}","media_type":mt,"time":int(time.time())}
@app.get("/api/media-feed")
def mediafeed(type:str="",since:int=0,q:str=""):
 c=db();rows=c.execute("SELECT * FROM media_posts WHERE created>? AND (?='' OR type=?) AND (title LIKE ? OR body LIKE ? OR place LIKE ?) ORDER BY created DESC LIMIT 50",(since,type,type,"%"+q+"%","%"+q+"%","%"+q+"%")).fetchall();c.close()
 return {"success":True,"time":int(time.time()),"results":[media_obj(r) for r in rows]}
@app.post("/api/upload")
async def upload(title:str=Form(...),public:str=Form("yes"),file:UploadFile=File(...),authorization:str=Header(default="")):
 return await mediapost(title=title,type="reel",file=file,authorization=authorization)
@app.get("/api/my-videos")
def myvideos(authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False,"results":[]}
 c=db();rows=c.execute("SELECT * FROM media_posts WHERE username=? ORDER BY created DESC",(u["username"],)).fetchall();c.close();return {"success":True,"results":[media_obj(r) for r in rows]}
@app.get("/api/creator/{username}")
def creator(username:str):
 c=db();rows=c.execute("SELECT * FROM media_posts WHERE username=? ORDER BY created DESC",(norm(username),)).fetchall();c.close();return {"success":True,"results":[media_obj(r) for r in rows]}
@app.get("/api/download-my/{video_id}")
def download(video_id:int,authorization:str=Header(default="")):
 u=user(authorization);c=db();r=c.execute("SELECT * FROM media_posts WHERE id=?",(video_id,)).fetchone();c.close()
 if not u or not r or r["username"]!=u["username"]:return JSONResponse({"success":False},status_code=403)
 return FileResponse(os.path.join(UP,r["filename"]))
@app.post("/api/business-ad")
async def bad(business_name:str=Form(...),title:str=Form(...),description:str=Form(""),category:str=Form("Business"),price:str=Form(""),whatsapp:str=Form(...),location:str=Form(""),file:UploadFile=File(None),authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False,"error":"Login first"}
 filename="";mt=""
 if file and file.filename:
  ext=os.path.splitext(file.filename)[1].lower();mt="video" if ext in [".mp4",".webm",".mov"] else "image" if ext in [".jpg",".jpeg",".png",".webp"] else ""
  if not mt:return {"success":False,"error":"Advert video or picture only"}
  filename=f"{u['username']}_ad_{int(time.time())}{ext}"
  with open(os.path.join(UP,filename),"wb") as f:f.write(await file.read())
 c=db();cur=c.execute("INSERT INTO business_ads(username,business_name,title,description,category,price,whatsapp,location,filename,media_type,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(u["username"],business_name[:80],title[:160],description[:600],category[:40],price[:40],whatsapp[:30],location[:60],filename,mt,int(time.time())));c.commit();i=cur.lastrowid;c.close();return {"success":True,"id":i}
@app.get("/api/business-ads")
def bads(q:str=""):
 c=db();rows=c.execute("SELECT * FROM business_ads WHERE title LIKE ? OR business_name LIKE ? OR location LIKE ? OR category LIKE ? ORDER BY created DESC LIMIT 100",("%"+q+"%",)*4).fetchall();c.close();return {"success":True,"ads":[dict(r) for r in rows],"time":int(time.time())}
@app.post("/api/business-ads/{ad_id}/click")
def bclick(ad_id:int):
 c=db();c.execute("UPDATE business_ads SET clicks=clicks+1,views=views+1 WHERE id=?",(ad_id,));c.commit();c.close();return {"success":True}
async def remote(q):
 out=[]
 async with httpx.AsyncClient(timeout=8,headers={"User-Agent":"Mozilla/5.0"}) as cl:
  for base in ["https://inv.nadeko.net","https://invidious.nerdvpn.de"]:
   try:
    data=(await cl.get(base+"/api/v1/search",params={"q":q,"type":"video"})).json()
    for v in data[:25]:
     if v.get("videoId"):out.append({"platform":"youtube","id":v["videoId"],"title":v.get("title","Video"),"channel":v.get("author","Creator"),"thumbnail":f"https://i.ytimg.com/vi/{v['videoId']}/hqdefault.jpg","views":v.get("viewCount",0),"url":f"https://youtube.com/watch?v={v['videoId']}","media_type":"remote"})
    if out:break
   except Exception:continue
 return out
@app.get("/api/search")
async def search(q:str="Zimbabwe trending music"):
 local=mediafeed(q=q if q!="Zimbabwe trending music" else "")["results"];res=local+await remote(q)
 return {"success":True,"count":len(res),"results":res,"time":int(time.time())}
@app.get("/api/suggest")
def suggest(q:str=""):return {"success":True,"suggestions":[q+" Zimbabwe",q+" music",q+" comedy",q+" football"] if q else []}
@app.get("/api/link")
async def link(url:str):
 try:
  async with httpx.AsyncClient(timeout=10,headers={"User-Agent":"Mozilla/5.0"}) as cl:
   if "youtube" in url or "youtu.be" in url:
    vid=re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{6,})",url).group(1);d=(await cl.get("https://www.youtube.com/oembed",params={"url":url,"format":"json"})).json()
    return {"success":True,"platform":"youtube","id":vid,"title":d.get("title","Video"),"author":d.get("author_name",""),"embed":f"https://www.youtube-nocookie.com/embed/{vid}?autoplay=1"}
   if "tiktok" in url:
    d=(await cl.get("https://www.tiktok.com/oembed",params={"url":url})).json();return {"success":True,"platform":"tiktok","id":url,"title":d.get("title","TikTok"),"author":d.get("author_name",""),"embed_html":d.get("html","")}
   if "instagram" in url:return {"success":True,"platform":"instagram","id":url,"title":"Instagram reel","author":"instagram","embed":url.rstrip("/")+"/embed"}
 except Exception:pass
 return {"success":False,"error":"Link could not open"}
@app.post("/api/like")
async def like(req:Request,authorization:str=Header(default="")):
 u=user(authorization);key=str((await req.json()).get("video_key",""))[:200]
 if not u:return {"success":False,"error":"Login first"}
 c=db();old=c.execute("SELECT * FROM video_likes WHERE video_key=? AND username=?",(key,u["username"])).fetchone()
 if old:c.execute("DELETE FROM video_likes WHERE video_key=? AND username=?",(key,u["username"]));liked=False
 else:c.execute("INSERT INTO video_likes VALUES(?,?)",(key,u["username"]));liked=True
 n=c.execute("SELECT COUNT(*) n FROM video_likes WHERE video_key=?",(key,)).fetchone()["n"];c.commit();c.close();return {"success":True,"liked":liked,"count":n}
@app.get("/api/like-count")
def likecount(video_key:str):
 c=db();n=c.execute("SELECT COUNT(*) n FROM video_likes WHERE video_key=?",(video_key,)).fetchone()["n"];c.close();return {"success":True,"count":n}
@app.post("/api/view")
async def view(req:Request):
 key=str((await req.json()).get("video_key",""))[:200];c=db();c.execute("INSERT INTO views_log VALUES(?,1) ON CONFLICT(video_key) DO UPDATE SET views=views+1",(key,))
 if key.startswith("talentc:"):
  try:c.execute("UPDATE media_posts SET views=views+1 WHERE id=?",(int(key.split(":")[1]),))
  except Exception:pass
 c.commit();c.close();return {"success":True}
@app.post("/api/share")
async def share(req:Request,authorization:str=Header(default="")):
 u=user(authorization);key=str((await req.json()).get("video_key",""))[:200];c=db()
 c.execute("INSERT INTO shares(video_key,username,created) VALUES(?,?,?)",(key,u["username"] if u else "guest",int(time.time())))
 n=c.execute("SELECT COUNT(*) n FROM shares WHERE video_key=?",(key,)).fetchone()["n"];c.commit();c.close()
 return {"success":True,"shares":n,"share_path":f"/v/{key.split(':')[1]}" if key.startswith("talentc:") else ""}
@app.get("/api/comments")
def comments(video_key:str):
 c=db();rows=c.execute("SELECT * FROM comments WHERE video_key=? ORDER BY created ASC LIMIT 300",(video_key,)).fetchall();c.close()
 return {"success":True,"comments":[dict(r) for r in rows],"time":int(time.time())}
@app.post("/api/comments")
async def addcomment(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json();key=str(d.get("video_key",""))[:200];text=str(d.get("text","")).strip()[:500]
 if not u:return {"success":False,"error":"Login first"}
 if not text:return {"success":False,"error":"Write comment"}
 now=int(time.time());c=db();cur=c.execute("INSERT INTO comments(video_key,username,text,created) VALUES(?,?,?,?)",(key,u["username"],text,now));c.commit();owner=None
 if key.startswith("talentc:"):
  r=c.execute("SELECT username FROM media_posts WHERE id=?",(key.split(":")[1],)).fetchone();owner=r["username"] if r else None
 c.close()
 if owner and owner!=u["username"]:notify(owner,f"@{u['username']} commented: {text[:80]}")
 return {"success":True,"comment":{"id":cur.lastrowid,"video_key":key,"username":u["username"],"text":text,"created":now}}
@app.delete("/api/comments/{cid}")
def delcomment(cid:int,authorization:str=Header(default="")):
 u=user(authorization);c=db();c.execute("DELETE FROM comments WHERE id=? AND username=?",(cid,u["username"] if u else ""));c.commit();c.close();return {"success":True}
@app.post("/api/follow")
async def follow(req:Request,authorization:str=Header(default="")):
 u=user(authorization);creator=norm((await req.json()).get("creator",""));ensure(creator)
 if not u:return {"success":False,"error":"Login first"}
 if creator==u["username"]:return {"success":False,"error":"Cannot follow yourself"}
 c=db();old=c.execute("SELECT * FROM follows WHERE follower=? AND creator=?",(u["username"],creator)).fetchone()
 if old:c.execute("DELETE FROM follows WHERE follower=? AND creator=?",(u["username"],creator));f=False
 else:c.execute("INSERT INTO follows VALUES(?,?)",(u["username"],creator));f=True;notify(creator,f"@{u['username']} followed you")
 c.commit();c.close();return {"success":True,"following":f}
@app.get("/api/feed/following")
def feedfollowing(authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False,"results":[]}
 c=db();rows=c.execute("SELECT media_posts.* FROM media_posts JOIN follows ON follows.creator=media_posts.username WHERE follows.follower=? ORDER BY created DESC LIMIT 50",(u["username"],)).fetchall();c.close();return {"success":True,"results":[media_obj(r) for r in rows]}
@app.get("/api/notifications")
def notifications(authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False,"notifications":[]}
 c=db();rows=c.execute("SELECT * FROM notifications WHERE username=? ORDER BY created DESC LIMIT 100",(u["username"],)).fetchall();c.close();return {"success":True,"notifications":[dict(r) for r in rows]}
@app.get("/api/users")
def users(q:str=""):
 c=db();rows=c.execute("SELECT username FROM users WHERE username LIKE ? LIMIT 100",("%"+norm(q)+"%",)).fetchall();c.close();return {"success":True,"users":[dict(r) for r in rows]}
@app.get("/api/leaderboard")
def leaderboard():
 c=db();rows=c.execute("SELECT users.username,(SELECT COUNT(*) FROM follows WHERE creator=users.username) followers,(SELECT COUNT(*) FROM media_posts WHERE username=users.username) videos,(SELECT COUNT(*) FROM video_likes WHERE video_key IN (SELECT 'talentc:'||id FROM media_posts WHERE username=users.username)) likes FROM users ORDER BY followers DESC,videos DESC LIMIT 50").fetchall();c.close();return {"success":True,"creators":[dict(r) for r in rows]}
@app.post("/api/gift")
async def gift(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json();creator=norm(d.get("creator",""));points=max(1,min(100,int(d.get("points",10))));ensure(creator)
 if not u:return {"success":False,"error":"Login first"}
 c=db();c.execute("INSERT OR IGNORE INTO wallet(username) VALUES(?)",(creator,));c.execute("UPDATE wallet SET gift_points=gift_points+?,balance=balance+? WHERE username=?",(points,points*.01,creator));c.execute("INSERT INTO transactions(username,amount,note,created) VALUES(?,?,?,?)",(creator,points*.01,f"Gift from @{u['username']}",int(time.time())));c.commit();c.close();notify(creator,f"@{u['username']} sent {points} gift points");return {"success":True,"points":points}
@app.post("/api/block")
async def block(req:Request,authorization:str=Header(default="")):
 u=user(authorization);t=norm((await req.json()).get("username",""));c=db();old=c.execute("SELECT * FROM blocked WHERE username=? AND blocked=?",(u["username"],t)).fetchone()
 if old:c.execute("DELETE FROM blocked WHERE username=? AND blocked=?",(u["username"],t));b=False
 else:c.execute("INSERT INTO blocked VALUES(?,?)",(u["username"],t));b=True
 c.commit();c.close();return {"success":True,"blocked":b}
@app.get("/api/blocked")
def blocked(authorization:str=Header(default="")):
 u=user(authorization);c=db();r=[x["blocked"] for x in c.execute("SELECT blocked FROM blocked WHERE username=?",(u["username"] if u else "",))];c.close();return {"success":True,"blocked":r}
@app.post("/api/report-video")
async def reportvideo(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json();c=db();c.execute("INSERT INTO reports_video(username,video_key,reason,created) VALUES(?,?,?,?)",(u["username"] if u else "guest",str(d.get("video_key","")),str(d.get("reason",""))[:300],int(time.time())));c.commit();c.close();return {"success":True}
@app.post("/api/history")
async def addhist(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json()
 if not u:return {"success":False}
 c=db();c.execute("INSERT OR REPLACE INTO history VALUES(?,?,?,?,?,?)",(u["username"],str(d.get("video_key","")),str(d.get("title",""))[:200],str(d.get("url",""))[:500],str(d.get("platform","")),int(time.time())));c.commit();c.close();return {"success":True}
@app.get("/api/history")
def hist(authorization:str=Header(default="")):
 u=user(authorization);c=db();rows=c.execute("SELECT * FROM history WHERE username=? ORDER BY created DESC",(u["username"] if u else "",)).fetchall();c.close();return {"success":True,"results":[dict(r) for r in rows]}
@app.get("/api/liked")
def liked(authorization:str=Header(default="")):
 u=user(authorization);c=db();rows=c.execute("SELECT media_posts.* FROM media_posts JOIN video_likes ON video_likes.video_key='talentc:'||media_posts.id WHERE video_likes.username=?",(u["username"] if u else "",)).fetchall();c.close();return {"success":True,"results":[media_obj(r) for r in rows]}
@app.get("/api/stories")
def stories():
 c=db();rows=c.execute("SELECT * FROM stories WHERE created>? ORDER BY created DESC",(int(time.time())-86400,)).fetchall();c.close();return {"success":True,"stories":[dict(r) for r in rows]}
@app.post("/api/story")
async def story(req:Request,authorization:str=Header(default="")):
 u=user(authorization);text=str((await req.json()).get("text",""))[:200]
 if not u:return {"success":False,"error":"Login first"}
 c=db();c.execute("INSERT INTO stories(username,text,created) VALUES(?,?,?)",(u["username"],text,int(time.time())));c.commit();c.close();return {"success":True}
@app.get("/api/gigs")
def gigs(q:str=""):
 c=db();rows=c.execute("SELECT * FROM gigs WHERE title LIKE ? OR category LIKE ? ORDER BY created DESC",("%"+q+"%","%"+q+"%")).fetchall();c.close();return {"success":True,"gigs":[dict(r) for r in rows]}
@app.post("/api/gig")
async def gig(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json()
 if not u:return {"success":False,"error":"Login first"}
 c=db();c.execute("INSERT INTO gigs(username,title,price,whatsapp,category,created) VALUES(?,?,?,?,?,?)",(u["username"],str(d.get("title",""))[:120],str(d.get("price","")),str(d.get("whatsapp","")),str(d.get("category","Service")),int(time.time())));c.commit();c.close();return {"success":True}
@app.get("/api/polls")
def polls():
 c=db();rows=c.execute("SELECT polls.*,(SELECT COUNT(*) FROM poll_votes WHERE poll_id=polls.id AND choice='a') votes_a,(SELECT COUNT(*) FROM poll_votes WHERE poll_id=polls.id AND choice='b') votes_b FROM polls ORDER BY created DESC").fetchall();c.close();return {"success":True,"polls":[dict(r) for r in rows]}
@app.post("/api/poll")
async def poll(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json();c=db();c.execute("INSERT INTO polls(username,question,option_a,option_b,created) VALUES(?,?,?,?,?)",(u["username"] if u else "guest",str(d.get("question",""))[:200],str(d.get("option_a","")),str(d.get("option_b","")),int(time.time())));c.commit();c.close();return {"success":True}
@app.post("/api/poll/vote")
async def pollvote(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json();c=db();c.execute("INSERT OR REPLACE INTO poll_votes VALUES(?,?,?)",(int(d.get("poll_id",0)),u["username"] if u else "guest",str(d.get("choice","a"))));c.commit();c.close();return {"success":True}
@app.get("/api/hashtags")
def hashtags():
 c=db();out=[{"tag":t,"count":c.execute("SELECT COUNT(*) n FROM media_posts WHERE title LIKE ?",("%#"+t+"%",)).fetchone()["n"]} for t in ["HarareTalent","WarrenParkComedy","ZimMusic","SuburbBattles"]];c.close();return {"success":True,"hashtags":out}
@app.get("/api/challenges")
def challenges():return {"success":True,"challenges":[{"title":"Best Warren Park Comedy","hashtag":"WarrenParkComedy","prize":"Featured + gift points"},{"title":"Best Harare Talent","hashtag":"HarareTalent","prize":"Featured creator"}]}
@app.get("/api/dashboard")
def dashboard(authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False}
 c=db();name=u["username"];q=lambda s:c.execute(s,(name,)).fetchone()["n"]
 d={"videos":q("SELECT COUNT(*) n FROM media_posts WHERE username=?"),"views":c.execute("SELECT COALESCE(SUM(views),0) n FROM media_posts WHERE username=?",(name,)).fetchone()["n"],"likes":q("SELECT COUNT(*) n FROM video_likes WHERE video_key IN (SELECT 'talentc:'||id FROM media_posts WHERE username=?)"),"shares":q("SELECT COUNT(*) n FROM shares WHERE video_key IN (SELECT 'talentc:'||id FROM media_posts WHERE username=?)"),"comments":q("SELECT COUNT(*) n FROM comments WHERE video_key IN (SELECT 'talentc:'||id FROM media_posts WHERE username=?)"),"followers":q("SELECT COUNT(*) n FROM follows WHERE creator=?"),"following":q("SELECT COUNT(*) n FROM follows WHERE follower=?")}
 w=c.execute("SELECT * FROM wallet WHERE username=?",(name,)).fetchone();ct=c.execute("SELECT * FROM user_contacts WHERE username=?",(name,)).fetchone();ps=c.execute("SELECT * FROM passport WHERE username=?",(name,)).fetchone();top=[dict(r) for r in c.execute("SELECT title,views FROM media_posts WHERE username=? ORDER BY views DESC LIMIT 5",(name,))];c.close()
 return {"success":True,**d,"gift_points":w["gift_points"] if w else 0,"wallet_balance":w["balance"] if w else 0,"contact":dict(ct) if ct else {},"passport":dict(ps) if ps else {},"top":top,"time":int(time.time())}
@app.get("/api/wallet")
def wallet(authorization:str=Header(default="")):
 u=user(authorization)
 if not u:return {"success":False}
 c=db();c.execute("INSERT OR IGNORE INTO wallet(username) VALUES(?)",(u["username"],));c.commit();w=c.execute("SELECT * FROM wallet WHERE username=?",(u["username"],)).fetchone();tx=[dict(r) for r in c.execute("SELECT * FROM transactions WHERE username=? ORDER BY created DESC",(u["username"],))];c.close()
 return {"success":True,"balance":w["balance"],"gift_points":w["gift_points"],"transactions":tx,"note":"Request EcoCash payout from Tinashe Chabwinja."}
@app.get("/api/battles")
def battles():
 week=time.strftime("%Y-%W");c=db();m={r["place"]:r["votes"] for r in c.execute("SELECT place,COUNT(*) votes FROM battle_votes WHERE week=? GROUP BY place",(week,))};c.close()
 return {"success":True,"battles":sorted([{"place":p,"votes":m.get(p,0)} for p in ["Warren Park","Mbare","Chitungwiza","Budiriro","Bulawayo","Harare","Glen View","Epworth"]],key=lambda x:x["votes"],reverse=True)}
@app.post("/api/battles/vote")
async def battlevote(req:Request,authorization:str=Header(default="")):
 u=user(authorization);place=str((await req.json()).get("place","Harare"));c=db();c.execute("INSERT OR REPLACE INTO battle_votes VALUES(?,?,?)",(u["username"] if u else "guest",place,time.strftime("%Y-%W")));c.commit();c.close();return {"success":True}
@app.post("/api/passport")
async def savepass(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json();c=db();c.execute("INSERT INTO passport VALUES(?,?,?,?) ON CONFLICT(username) DO UPDATE SET skill=excluded.skill,level=excluded.level,page_type=excluded.page_type",(u["username"],str(d.get("skill","Creator")),str(d.get("level","Bronze")),str(d.get("page_type","Creator"))));c.commit();c.close();return {"success":True}
@app.get("/api/passport/{username}")
def getpass(username:str):
 c=db();r=c.execute("SELECT * FROM passport WHERE username=?",(norm(username),)).fetchone();c.close();return {"success":True,"passport":dict(r) if r else {"skill":"Creator","level":"Bronze","page_type":"Creator"}}
@app.get("/api/sounds")
def sounds():
 c=db()
 if c.execute("SELECT COUNT(*) n FROM sounds").fetchone()["n"]==0:c.executemany("INSERT INTO sounds(username,title,category,uses,created) VALUES(?,?,?,?,?)",[("tinashe_chabwinja",t,cat,0,int(time.time())) for t,cat in [("Mbira Sunrise Loop","Traditional"),("Zimdancehall Street Beat","Zimdancehall"),("Gospel Choir Lift","Gospel"),("Kombi Conductor Sound","Comedy")]]);c.commit()
 rows=c.execute("SELECT * FROM sounds ORDER BY uses DESC").fetchall();c.close();return {"success":True,"sounds":[dict(r) for r in rows]}
@app.post("/api/sounds")
async def addsound(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json();c=db();c.execute("INSERT INTO sounds(username,title,category,uses,created) VALUES(?,?,?,?,?)",(u["username"] if u else "guest",str(d.get("title","My Sound")),str(d.get("category","Original")),0,int(time.time())));c.commit();c.close();return {"success":True}
@app.post("/api/sounds/use/{sid}")
def usesound(sid:int):
 c=db();c.execute("UPDATE sounds SET uses=uses+1 WHERE id=?",(sid,));c.commit();c.close();return {"success":True}
@app.get("/api/school")
def school(authorization:str=Header(default="")):
 lessons=[{"id":"hook","title":"Hook in 3 Seconds","text":"Face, question, surprise first."},{"id":"light","title":"Phone Lighting","text":"Face window, clean lens."},{"id":"caption","title":"Caption That Sells","text":"Place + skill + price + WhatsApp."},{"id":"time","title":"Best Post Time","text":"Test 7am, 1pm, 7pm."},{"id":"money","title":"EcoCash Pricing","text":"Show result first."}]
 u=user(authorization);done=[]
 if u:c=db();done=[r["lesson"] for r in c.execute("SELECT lesson FROM lessons_done WHERE username=?",(u["username"],))];c.close()
 return {"success":True,"lessons":lessons,"done":done}
@app.post("/api/school/done")
async def schooldone(req:Request,authorization:str=Header(default="")):
 u=user(authorization);d=await req.json();c=db();c.execute("INSERT OR IGNORE INTO lessons_done VALUES(?,?)",(u["username"],str(d.get("lesson",""))));n=c.execute("SELECT COUNT(*) n FROM lessons_done WHERE username=?",(u["username"],)).fetchone()["n"];c.commit();c.close();return {"success":True,"done_count":n,"badge":"Creator School Star" if n>=5 else "Learning"}
@app.get("/api/football")
def football():return {"success":True,"zones":[{"team":t,"tag":t.replace(" ",""),"color":c} for t,c in [("Dynamos","Blue"),("Highlanders","Black White"),("CAPS United","Green"),("Man United","Red"),("Arsenal","Red White"),("Warriors","Gold Green")]]}
clients=[]
@app.get("/api/live")
async def live():
 q=asyncio.Queue();clients.append(q)
 async def gen():
  c=db();rows=[dict(r) for r in c.execute("SELECT * FROM live_reports ORDER BY created DESC LIMIT 20")];c.close();yield f"event: hello\ndata: {json.dumps({'reports':rows})}\n\n"
  try:
   while True:
    try:item=await asyncio.wait_for(q.get(),25);yield f"event: report\ndata: {json.dumps(item)}\n\n"
    except asyncio.TimeoutError:yield ": ping\n\n"
  finally:
   if q in clients:clients.remove(q)
 return StreamingResponse(gen(),media_type="text/event-stream")
@app.post("/api/report")
async def report(req:Request):
 d=await req.json();item={"type":str(d.get("type","news")),"place":str(d.get("place","")),"message":str(d.get("message",""))[:300],"created":int(time.time())}
 c=db();c.execute("INSERT INTO live_reports(type,place,message,created) VALUES(?,?,?,?)",(item["type"],item["place"],item["message"],item["created"]));c.commit();c.close()
 for q in list(clients):q.put_nowait(item)
 return {"success":True,"report":item}
MODULES=["Reels","Suburb Battles","City Battles","Talent Passport","Gig Reels","Shop Reels","Sound Library","Remix Chain","Duet Battles","Live Zimbabwe","Football Zones","Church Pages","School Pages","Business Pages","Creator School","Challenges","Polls","Stories","Leaderboard","Wallet","Dashboard","Hashtags","Collections","History","Liked","Offline","Low-Data Audio","Voice Search","Captions","Content Shield","Watermark","Profile Studio","Verified Local","Events","Jobs","Market Prices","Safety","Admin","Kombi Routes","Data Bundle Deals","EcoCash Services","Hair and Beauty","Barbers","Food Spots","Music Producers","Dancers","Comedians","Gospel Choirs","School Sports","University Life","Farming","Mining Towns","Tourism Zim","Victoria Falls","Kariba","Great Zimbabwe","Fashion","Sneakers","Phones and Repair","Cars","Houses and Rooms","Weddings","Birthdays","Fitness","Boxing","Athletics","Netball","Cricket","Rugby","Gaming","Movies","News","Weather","ZESA Schedule","Fuel Queues","Exchange Rate","Jobs Abroad","Diaspora","Remittance","Charity","Lost and Found","Community Notices","Police Alerts","Health Tips","Clinic Info","Exam Help","Homework","Languages","Shona Proverbs","Ndebele Culture","Traditional Music","Mbira","Zimdancehall","Sungura","Amapiano Zim","Hip Hop Zim","Poetry","Photography","Video Editing","Creator Marketplace"]
PLACES0=["Harare","Bulawayo","Chitungwiza","Mbare","Budiriro","Glen View","Borrowdale","Epworth","Ruwa","Norton","Mutare","Gweru","Kwekwe","Kadoma","Masvingo","Victoria Falls","Hwange","Kariba","Bindura","Marondera","Chinhoyi","Rusape","Chipinge","Beitbridge","Plumtree","Gwanda","Zvishavane","Redcliff","Chegutu","Karoi","Warren Park","Highfield","Kuwadzana","Dzivarasekwa","Hatcliffe","Mabvuku","Tafara","Sunningdale","Waterfalls","Southerton","Graniteside","Msasa","Eastlea","Avondale","Mount Pleasant","Greendale","Chisipite","Newlands","Belvedere","Milton Park"]
PLACES=PLACES0+[p+" North" for p in PLACES0]
TASKS0=["Watch","Upload","Search","Follow","Like","Comment","Gift","Share WhatsApp","QR Share","Save Offline","Low-Data Listen","Book","Buy","Sell","Hire","Apply Job","RSVP Event","Vote Poll","Join Challenge","Report ZESA","Report Fuel","Check Rate","Find Kombi","Find Barber","Find Food","Learn Lesson","Earn Badge","Check Wallet","Verify Creator","Block","Report Content","Remix","Duet","Use Sound","Add Caption","Translate Shona","Translate Ndebele","Voice Search","View Leaderboard","View Dashboard","Post Story","Create Gig","Create Poll","Edit Profile","Upload Picture","Upload Cover","Check Alerts","View Hashtags","Save Collection","View History"]
TASKS=TASKS0+[t+" Nearby" for t in TASKS0]
def feat(mid,pid,tid):
 m,p,t=MODULES[mid-1],PLACES[pid-1],TASKS[tid-1];s=f"{p} {m} {t} Zimbabwe";low=s.lower()
 route="gigs" if any(x in low for x in ["gig","shop","book","buy","hire"]) else "live" if any(x in low for x in ["live","zesa","fuel","rate"]) else "polls" if "poll" in low else "challenges" if "challenge" in low else "wallet" if "wallet" in low else "dashboard" if "dashboard" in low else "upload" if "upload" in low else "search"
 return {"id":f"TC-{mid:03d}-{pid:03d}-{tid:03d}","module":m,"place":p,"task":t,"job":f"{m} for {p}","title":f"{p} {m}: {t}","search":s,"route":route}
@app.get("/api/features/meta")
def fmeta():return {"success":True,"total_possible":1000000,"modules":MODULES,"places":PLACES,"tasks":TASKS}
@app.get("/api/features")
def features(q:str="",page:int=1,limit:int=30):
 words=[w.lower() for w in q.split() if len(w)>2];matched=[]
 for mid,m in enumerate(MODULES,1):
  for pid,p in enumerate(PLACES,1):
   for tid,t in enumerate(TASKS,1):
    if not words or all(w in f"{p} {m} {t}".lower() for w in words):matched.append((mid,pid,tid))
    if len(matched)>page*limit+200:break
   if len(matched)>page*limit+200:break
  if len(matched)>page*limit+200:break
 return {"success":True,"page":page,"total_possible":1000000,"features":[feat(*x) for x in matched[(page-1)*limit:page*limit]]}
@app.post("/api/support")
async def support(req:Request,authorization:str=Header(default="")):
 q=str((await req.json()).get("question",""));low=q.lower();u=user(authorization)
 rules=[("upload","Tap Create, post video/picture/news/business. It appears live on Home.","upload"),("money","Profile, Wallet. Gifts/gigs build record, request EcoCash payout.","wallet"),("wallet","Profile, Wallet. Gifts/gigs build record, request EcoCash payout.","wallet"),("password","Strong password, 5 wrong tries lock 15 minutes, Privacy logout all.","privacy"),("zesa","Live Zimbabwe, report ZESA place and message, everyone sees live.","live"),("battle","Search, Suburb Battles, vote weekly.","battles"),("sound","Search, Sound Library, Use This Sound.","sounds"),("developer","Tinashe Chabwinja, Warren Park. Open Developer Profile.","developer"),("business","Search, Business Ads, WhatsApp seller, or Create advert.","business"),("news","Create, News Post, headline, place, video/picture.","upload"),("dashboard","Dashboard updates videos, views, likes, shares, comments, wallet.","dashboard")]
 answer,route="Ask upload, wallet, ZESA, business, news, dashboard, developer.","features"
 for k,a,r in rules:
  if k in low:answer,route=a,r;break
 c=db();c.execute("INSERT INTO support_logs(username,question,answer,created) VALUES(?,?,?,?)",(u["username"] if u else "guest",q[:300],answer,int(time.time())));c.commit();c.close()
 return {"success":True,"answer":answer,"route":route,"features":features(q=q,limit=5)["features"]}
