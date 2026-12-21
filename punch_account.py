"""Separate Punch Account integration. The Minecraft/Prism session is never shared."""
import base64,ctypes,json,os,re,secrets,threading,time,urllib.parse,urllib.request,urllib.error,webbrowser
from pathlib import Path
from engine import HOME,CHANNEL,read,write,Problem,check
from ctypes import wintypes
CONFIG=HOME/"punch-web.json"
SESSION=HOME/"punch-account.dpapi"
CATEGORIES=("Wings","Headbands","Capes","Fist Effects","Emotes","Animations","Auras","Trails","Particles","Other")
def origin(value):
    value=str(value).strip().rstrip("/")
    if not value:return ""
    u=urllib.parse.urlsplit(value)
    check(u.hostname and not u.username and not u.password and not u.path and not u.query and not u.fragment and (u.scheme=="https" or (u.scheme=="http" and u.hostname in ("127.0.0.1","localhost"))),"Use your website HTTPS origin, for example https://punch.example.com.")
    check(u.port is None or 1<=u.port<=65535,"Invalid port.")
    return value
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def request(base,path,data=None,token=None,limit=512*1024,raw=False):
    base=origin(base);check(base,"Set the Punch website address first.")
    check(path.startswith("/") and not path.startswith("//"),"Invalid API path.")
    headers={"User-Agent":"PunchLauncher/0.1","Accept":"application/json"}
    if token:headers["Authorization"]="Bearer "+token
    b=None
    if data is not None:b=json.dumps(data).encode();headers["Content-Type"]="application/json"
    req=urllib.request.Request(base+path,b,headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as f:
            v=f.read(limit+1);check(len(v)<=limit,"Server response too large.")
            return v if raw else json.loads(v)
    except urllib.error.HTTPError as e:
        try:o=json.loads(e.read(4096))
        except Exception:o={}
        err=str(o.get("error","Request rejected"))[:160]
        if raw:raise Problem("Image request rejected.")
        return {"error":err,"http_status":e.code}
    except (OSError,ValueError):raise Problem("Punch website is unavailable.")
class Blob(ctypes.Structure):
    _fields_=[("cbData",wintypes.DWORD),("pbData",ctypes.POINTER(ctypes.c_ubyte))]
def dpapi(data,protect):
    check(os.name=="nt","Persistent account storage is available only through Windows DPAPI.")
    inp=ctypes.create_string_buffer(data);a=Blob(len(data),ctypes.cast(inp,ctypes.POINTER(ctypes.c_ubyte)));out=Blob()
    crypto=ctypes.windll.crypt32;kernel=ctypes.windll.kernel32
    kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
    func=crypto.CryptProtectData if protect else crypto.CryptUnprotectData
    func.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    func.restype=wintypes.BOOL
    if not func(ctypes.byref(a),None,None,None,None,1,ctypes.byref(out)):raise OSError("DPAPI failed")
    try:return ctypes.string_at(out.pbData,out.cbData)
    finally:kernel.LocalFree(ctypes.cast(out.pbData,ctypes.c_void_p))
def persist(base,token):
    if os.name=="nt":
        encrypted=dpapi(json.dumps({"origin":base,"token":token}).encode(),True)
        temp=SESSION.with_suffix(".tmp");temp.write_bytes(encrypted);temp.replace(SESSION)
def load_token(base):
    if os.name!="nt" or not SESSION.is_file():return ""
    try:
        o=json.loads(dpapi(SESSION.read_bytes(),False));return o["token"] if o["origin"]==base and re.fullmatch(r"[A-Za-z0-9_-]{40,70}",o["token"]) else ""
    except Exception:return ""
class Account:
    def __init__(self):
        self.lock=threading.RLock()
        self.base="https://punchclient.redhosting.xyz"
        self.token=load_token(self.base);self.rev=0;self.profile={};self.social={};self.pending={};self.status="Not connected";self.busy=False;self.cancel=threading.Event();self.model_cache={};self.preview_model=""
    def change(self,**kw):
        with self.lock:
            changed=any(getattr(self,k)!=v for k,v in kw.items())
            for k,v in kw.items():setattr(self,k,v)
            if changed:self.rev+=1
    def state(self):
        with self.lock:return {"origin":self.base,"profile":self.profile.copy(),"social":self.social.copy(),"pending":self.pending.copy(),"status":self.status,"busy":self.busy,"rev":self.rev,"connected":bool(self.profile) and bool(self.token)}
    def logout(self):
        self.cancel.set()
        with self.lock:
            t=self.token;b=self.base;self.token="";self.model_cache.clear();self.preview_model=""
            try:SESSION.unlink(missing_ok=True)
            except OSError:
                # Never silently claim a persistent sign-out if Windows denied deleting it.
                self.change(profile={},social={},pending={},status="Signed out locally · session file could not be removed",busy=False)
            else:self.change(profile={},social={},pending={},status="Signed out",busy=False)
        if t and b:
            def revoke():
                try:request(b,"/api/v1/logout",{},t)
                except Exception:pass
            threading.Thread(target=revoke,daemon=True).start()
    def start(self):
        check(self.base,"Set the Punch website address first.")
        check(not self.busy,"Authorization is already running.")
        self.logout();self.cancel=threading.Event();cancel=self.cancel;base=self.base
        self.change(busy=True,status="Preparing browser authorization")
        def worker():
            try:
                x=request(base,"/api/v1/device/start",{"name":"Punch Launcher"})
                check(not x.get("error"),x.get("error","Unable to connect."))
                code=x["device_code"];human=x["user_code"];uri=x["verification_uri"]
                check(uri==base+"/device" and re.fullmatch(r"[A-Z2-9]{4}-[A-Z2-9]{4}",human) and re.fullmatch(r"[A-Za-z0-9_-]{40,70}",code),"Unexpected device authorization response.")
                interval=max(5,min(30,int(x["interval"])));deadline=time.monotonic()+max(1,min(600,int(x["expires_in"])))
                with self.lock:
                    if cancel.is_set() or self.cancel is not cancel:return
                    self.change(pending={"code":human,"url":uri},status="Approve the code in your browser")
                if not cancel.is_set():webbrowser.open(uri)
                while not cancel.wait(interval) and time.monotonic()<deadline:
                    r=request(base,"/api/v1/device/token",{"device_code":code})
                    t=r.get("access_token")
                    if isinstance(t,str) and re.fullmatch(r"[A-Za-z0-9_-]{40,70}",t):
                        if cancel.is_set():
                            try:request(base,"/api/v1/logout",{},t)
                            except Exception:pass
                            return
                        with self.lock:
                            if cancel.is_set() or self.cancel is not cancel:
                                threading.Thread(target=lambda:request(base,"/api/v1/logout",{},t),daemon=True).start()
                                return
                            self.token=t
                            try:persist(base,t)
                            except OSError:pass # Continues in memory; never saves plaintext.
                        self.refresh();return
                    if r.get("error")=="slow_down":interval=min(30,interval+5)
                    elif r.get("error")!="authorization_pending":raise Problem("Authorization expired or rejected.")
                if not cancel.is_set():self.change(status="Authorization expired")
            except Exception as exc:
                if not cancel.is_set():self.change(status=str(exc)[:150] if isinstance(exc,Problem) else "Unable to authorize account")
            finally:
                if self.cancel is cancel:self.change(busy=False,pending={})
        threading.Thread(target=worker,daemon=True).start()
    def refresh(self):
        with self.lock:t=self.token;b=self.base
        if not t or not b:return
        try:
            p=request(b,"/api/v1/me",token=t)
            if p.get("http_status") in (401,403):
                with self.lock:
                    if t==self.token and b==self.base:self.logout();self.change(status="Session revoked or expired")
                return
            check(not p.get("error") and isinstance(p.get("username"),str) and isinstance(p.get("plan"),dict) and isinstance(p.get("inventory"),dict),"Invalid account response.")
            # Explicit public DTO. No access token or provider secrets returned to the browser or game.
            clean={"id":str(p.get("id",""))[:64],"username":p["username"][:40],"plan":{"name":"Premium" if p["plan"].get("name")=="Premium" else "Free","expires":int(p["plan"].get("expires") or 0)},"minecraft":{k:str(p["minecraft"].get(k,""))[:64] for k in ("uuid","name")} if isinstance(p.get("minecraft"),dict) else None,"inventory":{"items":[],"equipped":{}}}
            for i in p["inventory"].get("items",[])[:300]:
                if isinstance(i,dict) and re.fullmatch(r"[a-f0-9]{32}",str(i.get("id",""))) and i.get("category") in CATEGORIES:
                    clean["inventory"]["items"].append({k:str(i.get(k,""))[:600] for k in ("id","name","description","category","versions","access")}|{"model_available":i.get("model_available") is True})
            ids={i["id"] for i in clean["inventory"]["items"]}
            clean["inventory"]["equipped"]={k:v for k,v in p["inventory"].get("equipped",{}).items() if k in CATEGORIES and v in ids}
            with self.lock:
                if t==self.token and b==self.base:self.change(profile=clean,status="Connected")
        except Exception:
            with self.lock:
                if t==self.token:self.change(profile={},social={"unavailable":True},status="Offline · account not verified")
    def social_refresh(self,action=None):
        with self.lock:t=self.token;b=self.base
        if not t:return
        try:
            x=request(b,"/api/v1/social",action,t)
            check(not x.get("error"),x.get("error","Social unavailable"))
            clean={"enabled":x.get("enabled") is True,"minecraft_linked":x.get("minecraft_linked") is True,"online":x.get("online") is True,"friends":[]}
            for f in x.get("friends",[])[:100]:
                if isinstance(f,dict) and re.fullmatch(r"[0-9a-f]{32}",str(f.get("id",""))) and f.get("status") in ("friend","incoming","outgoing"):
                    clean["friends"].append({"id":f["id"],"username":str(f.get("username",""))[:24],"status":f["status"],"online":f.get("online") is True})
            with self.lock:
                if t==self.token:self.change(social=clean)
        except Exception:
            with self.lock:
                if t==self.token:self.change(social={"unavailable":True})
            if action is not None:raise
    def model(self,pid):
        check(isinstance(pid,str) and re.fullmatch(r"[a-f0-9]{32}",pid),"Invalid cosmetic.")
        with self.lock:t=self.token;b=self.base
        check(t,"Sign in to your Punch account.")
        r=request(b,"/api/v1/models/"+pid,token=t,limit=32768)
        check(not r.get("error") and r.get("schema")==1 and isinstance(r.get("parts"),list) and 1<=len(r["parts"])<=32,"Model unavailable.")
        with self.lock:check(t==self.token,"Session ended.")
        return r
    def equip(self,pid,slot):
        check(slot in CATEGORIES and (not pid or re.fullmatch(r"[a-f0-9]{32}",pid)),"Invalid cosmetic.")
        with self.lock:t=self.token;b=self.base
        check(t,"Sign in to your Punch account.")
        r=request(b,"/api/v1/equip",{"product":pid,"slot":slot},t);check(not r.get("error"),r.get("error","Unable to equip."));self.refresh()
    def open(self,path):
        check(self.base,"Configure the website first.")
        check(path in ("/","/account","/store","/subscriptions","/device","/download","/social"),"Invalid page.")
        webbrowser.open(self.base+path)
    def worker(self,stop):
        while not stop.is_set():
            self.refresh();stop.wait(15)
    def process_game_requests(self,game):
        # Move each request out of the writer's path first, so a later click cannot be lost.
        for name,action in (("punch-cosmetic-request.json","equip"),("punch-model-preview-request.json","preview")):
            src=game/"config"/name;claim=src.with_suffix(".processing")
            try:src.replace(claim)
            except OSError:continue
            try:
                check(claim.stat().st_size<=1024,"Request too large.")
                data=json.loads(claim.read_text(encoding="utf-8"))
                if action=="equip":self.equip(data.get("product",""),data.get("slot",""))
                else:
                    pid=data.get("product","")
                    with self.lock:
                        allowed={i["id"] for i in self.profile.get("inventory",{}).get("items",[]) if i.get("model_available")}
                        self.preview_model=pid if pid in allowed else ""
            except Exception:pass
            finally:claim.unlink(missing_ok=True)
    def sync_models(self):
        with self.lock:
            t=self.token; inv=self.profile.get("inventory",{})
            allowed={i["id"] for i in inv.get("items",[]) if i.get("model_available")}
            ids=list(dict.fromkeys([self.preview_model,*inv.get("equipped",{}).values()]))
            ids=[i for i in ids if i in allowed][:10]
            self.model_cache={i:v for i,v in self.model_cache.items() if i in ids}
            now=time.monotonic();pending=[i for i in ids if i not in self.model_cache or now-self.model_cache[i][0]>120][:2]
        if not t:return
        for i in pending:
            try:r=self.model(i)
            except Exception:continue
            with self.lock:
                if t==self.token:self.model_cache[i]=(time.monotonic(),r)
    def game_snapshot(self,game,skin=None):
        # Cosmetic display only; this isn't a grant or a server authorization token.
        p=self.state()["profile"]
        file=game/"config"/"punch-account-display.json"
        social=self.state()["social"]
        display={"expires":int(time.time())+35 if social and not social.get("unavailable") else 0,"enabled":social.get("enabled") is True,"minecraft_linked":social.get("minecraft_linked") is True,"friends":[{k:f[k] for k in ("username","status","online")} for f in social.get("friends",[])]}
        write(game/"config"/"punch-social-friends.json",display)
        with self.lock:
            allowed={i["id"] for i in p.get("inventory",{}).get("items",[]) if i.get("model_available")}
            shapes={i:v[1] for i,v in self.model_cache.items() if i in allowed and time.monotonic()-v[0]<180}
        write(file,{"username":p.get("username",""),"plan":p.get("plan",{}),"inventory":p.get("inventory",{}),"models":shapes,"verified_at":int(time.time()) if p else 0})
        if skin is not None:
            texture=skin.get("texture","")
            write(game/"config"/"punch-preview-skin.json",{"texture":texture if isinstance(texture,str) and len(texture)<=45000 and texture.startswith("data:image/png;base64,") else "","slim":bool(skin.get("slim"))})
