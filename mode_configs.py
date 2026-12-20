"""Portable settings, isolated per Minecraft version and engine. No credentials or worlds."""
import json,re,uuid,time,shutil
from pathlib import Path
from engine import HOME,validate,instance,check,read,write,Problem,DEFAULT
ROOT=HOME/"mode-configs"
ROOT.mkdir(parents=True,exist_ok=True)
IDS=("fps","keys","cps","ping","xyz","armor","effects","direction","memory","clock","session","held","biome","scoreboard","waypoint","crosshair")
KEYS=("version","mode","modules","preset","ram","width","height")
DISPLAY={"fullscreen":("true","false"),"enableVsync":("true","false"),"maxFps":(10,260),"renderDistance":(2,32),"particles":(0,2),"entityShadows":("true","false"),"mipmapLevels":(0,4),"biomeBlendRadius":(0,7),"simulationDistance":(5,32),"fancyGraphics":("true","false"),"graphicsMode":(0,2)}
def hud_valid(k,v):
    if k in ("theme","crosshair"):return v in ("0","1","2")
    if k=="background":return v in ("true","false")
    if k=="preset":return v in ("fps","balanced","quality","unchanged")
    if k=="language":return v in ("en","es")
    if k=="cosmeticsKey":return v in ("67","75","79")
    a,_,b=k.partition(".")
    if b not in IDS:return False
    if a=="on":return v in ("true","false")
    if a in ("x","y","scale"):
        return bool(re.fullmatch(r"-?\d{1,5}",v)) and (-4096<=int(v)<=4096 if a!="scale" else 75<=int(v)<=150)
    return False
def hud_file(path):
    result={}
    if path.is_file() and path.stat().st_size<=65536:
        for line in path.read_text("iso-8859-1").splitlines():
            k,eq,v=line.partition("=")
            if eq and hud_valid(k,v):result[k]=v
    return result
def valid_display(k,v):
    if k not in DISPLAY or not isinstance(v,str):return False
    a=DISPLAY[k]
    return v in a if isinstance(a[0],str) else bool(re.fullmatch(r"\d{1,3}",v)) and a[0]<=int(v)<=a[1]
def display_file(game):
    result={};p=game/"options.txt"
    if p.is_file() and p.stat().st_size<=262144:
        for line in p.read_text("utf-8",errors="replace").splitlines():
            k,_,v=line.partition(":")
            if valid_display(k,v):result[k]=v
    return result
def validate_profile(p):
    check(isinstance(p,dict) and p.get("schema")==1,"Unsupported PunchConfig format.")
    name=str(p.get("name","")).strip();mode=str(p.get("game_mode","")).strip();tags=p.get("tags",[])
    check(1<=len(name)<=60 and 1<=len(mode)<=40 and isinstance(tags,list) and len(tags)<=8 and all(isinstance(x,str) and len(x)<=24 for x in tags),"Invalid configuration name or tags.")
    s=p.get("settings");check(isinstance(s,dict) and all(k in s for k in KEYS),"Invalid game settings.")
    check(isinstance(s["version"],str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,40}",s["version"]),"Invalid Minecraft version.")
    c=validate({k:s[k] for k in KEYS})
    h=p.get("hud",{});dis=p.get("display",{})
    check(isinstance(h,dict) and len(h)<=100 and all(isinstance(k,str) and isinstance(v,str) and hud_valid(k,v) for k,v in h.items()),"Invalid HUD configuration.")
    check(isinstance(dis,dict) and len(dis)<=len(DISPLAY) and all(valid_display(k,v) for k,v in dis.items()),"Invalid display configuration.")
    return {"schema":1,"name":name,"game_mode":mode,"tags":tags,"settings":{k:c[k] for k in KEYS},"hud":h,"display":dis}
def safe_id(ident):
    check(isinstance(ident,str) and re.fullmatch(r"[a-f0-9]{32}",ident),"Invalid config identifier.");return ident
def path(ident):return ROOT/(safe_id(ident)+".json")
def get(i):
    p=read(path(i),{});check(p,"Configuration not found.")
    return {**validate_profile(p),"id":i}
def list_configs():
    result=[]
    for f in ROOT.glob("*.json"):
        try:result.append(get(f.stem))
        except Exception:pass
    return sorted(result,key=lambda x:(x["settings"]["version"],x["name"].casefold()))
def create(c,name,mode,tags=None,template="Custom"):
    game=instance(c);s={k:c[k] for k in KEYS};h=hud_file(game/"config"/"punch-core.properties");dis=display_file(game)
    if template in ("Default","Competitive","Performance","Quality"):
        s["preset"]={"Default":"balanced","Competitive":"fps","Performance":"fps","Quality":"quality"}[template]
        h={};ons={"fps","ping","scoreboard"} if template=="Performance" else {"fps","keys","cps","ping","armor","effects","scoreboard"} if template=="Competitive" else {"fps","xyz","ping","scoreboard"}
        for i in IDS:h["on."+i]=str(i in ons).lower()
        dis={}
    return save({"schema":1,"name":name,"game_mode":mode,"tags":tags or [],"settings":s,"hud":h,"display":dis})
def save(data,ident=None):
    p=validate_profile(data);i=safe_id(ident) if ident else uuid.uuid4().hex
    check(ident or len(list(ROOT.glob("*.json")))<100,"Maximum 100 configurations.")
    write(path(i),p);return i
def apply(c,ident):
    p=get(ident);n=validate({**c,**p["settings"]})
    game=instance(n);compat=read(game/".punch-compat.json",{})
    omitted=[m for m in n["modules"] if compat.get(m)=="unavailable"]
    n["modules"]=[m for m in n["modules"] if m not in omitted]
    h=game/"config"/"punch-core.properties"
    if h.is_file():shutil.copy2(h,h.with_suffix(".properties.punch-backup"))
    # Retain world-specific waypoints and death location: only settings from the imported profile change.
    existing=h.read_text("iso-8859-1").splitlines() if h.is_file() else []
    lines=[line for line in existing if not hud_valid(*line.partition("=")[::2])]
    lines += [k+"="+v for k,v in p["hud"].items()]
    tmp=h.with_suffix(".tmp");tmp.write_text("\n".join(lines)+"\n",encoding="iso-8859-1");tmp.replace(h)
    write(game/"config"/"punch-display.json",p["display"])
    write(ROOT/"active.json",{"id":ident})
    return n,omitted
def update_current(c,i,name=None,mode=None,tags=None):
    p=get(i);check(p["settings"]["version"]==c["version"] and p["settings"]["mode"]==c["mode"],"Switch to the profile's version and engine before capturing it.")
    game=instance(c)
    p.update(name=name or p["name"],game_mode=mode or p["game_mode"],tags=tags if tags is not None else p["tags"],settings={k:c[k] for k in KEYS},hud=hud_file(game/"config"/"punch-core.properties"),display=display_file(game))
    save(p,i)
def autosave(c):
    i=read(ROOT/"active.json",{}).get("id")
    if i:
        try:update_current(c,i)
        except Exception:pass
def edit(i,name,mode,tags):
    p=get(i);p.update(name=name,game_mode=mode,tags=tags);return save(p,i)
def duplicate(i):
    p=get(i);p["name"]=(p["name"]+" copy")[:60];return save(p)
def delete(i):
    path(i).unlink(missing_ok=True)
    if read(ROOT/"active.json",{}).get("id")==i:(ROOT/"active.json").unlink(missing_ok=True)
def active():
    i=read(ROOT/"active.json",{}).get("id","");return i if isinstance(i,str) else ""
