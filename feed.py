"""Public GitHub content, safe relative PNG names; nothing is uploaded."""
import hashlib,json,re,urllib.parse,urllib.error,urllib.request,threading,time
from pathlib import Path
from engine import APP,HOME,check,read,write,Problem
from modpack import request

LOCAL=APP/"content"
CACHE=HOME/"content"
def name(value):
    check(isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}\.(?:png|webp)",value),"Usa nombres PNG simples.")
    return value

def string(x,n):
    check(isinstance(x,str) and 0<len(x)<=n,"Contenido inválido.")
    return x

def validate(obj):
    h=obj["hero"]
    out={"hero":{"image":name(h.get("launcher_image") or h["image"]),"image_mode":h.get("launcher_image_mode",h.get("image_mode","cover")),"title":string(h["title"],72),"subtitle":string(h["subtitle"],180)},"news":[]}
    rows=obj["news"]; check(isinstance(rows,list) and len(rows)<=12,"Máximo 12 noticias.")
    for n in rows:
        out["news"].append({"title":string(n["title"],80),"category":string(n["category"],30),
                             "description":string(n["description"],400),"image":name(n.get("image") or n.get("image_center") or n["image_full"]),"image_center":name(n.get("launcher_image_center") or n.get("launcherImage") or n.get("image_center") or n.get("image") or n["image_full"]),"image_full":name(n.get("launcher_image_full") or n.get("launcherImage") or n.get("image_full") or n.get("image") or n["image_center"]),"image_mode":n.get("image_mode","cover")})
    check(out["hero"]["image_mode"] in ("cover","contain") and all(n["image_mode"] in ("cover","contain") for n in out["news"]),"Modo de imagen inválido.")
    return out

def files(obj):
    return set([obj["hero"]["image"]]+[x[k] for x in obj["news"] for k in ("image","image_center","image_full")])

def load():
    try:
        o=validate(read(CACHE/"manifest.json",{}))
        if all((CACHE/n).is_file() for n in files(o)):return o
    except Exception: pass
    return validate(read(LOCAL/"manifest.json",{}))

def image(n):
    n=name(n)
    p=CACHE/n
    return p if p.is_file() and (CACHE/"manifest.json").exists() else LOCAL/n

def png(data):
    check(data[:8]==b"\x89PNG\r\n\x1a\n" and len(data)>=24 and data[12:16]==b"IHDR","Imagen PNG inválida.")
    w=int.from_bytes(data[16:20],"big"); h=int.from_bytes(data[20:24],"big")
    check(0<w<=4096 and 0<h<=4096,"Imagen superior a 4096px.")
    return data

def verify_image(n,data):
    if n.endswith(".png"):return png(data)
    from PIL import Image
    import io
    with Image.open(io.BytesIO(data)) as im:
        check(im.format=="WEBP" and 0<im.width<=4096 and 0<im.height<=4096 and im.width*im.height<=16_000_000,"Invalid WebP.")
        im.verify()
    return data

# Separate from install/auth jobs. ETags avoid transferring unchanged images.
lock=threading.Lock()
etags={}
revision=0
status="Esperando conexión"
last_success=None

def fetch(url,limit,old_etag):
    headers={"User-Agent":"PunchClient/0.1","Cache-Control":"no-cache"}
    if old_etag:headers["If-None-Match"]=old_etag
    req=urllib.request.Request(url,headers=headers)
    try:
        with urllib.request.urlopen(req,timeout=15) as source:
            check(urllib.parse.urlsplit(source.geturl()).scheme=="https","Respuesta insegura.")
            data=source.read(limit+1)
            check(len(data)<=limit,"Archivo demasiado grande.")
            return data,source.headers.get("ETag")
    except urllib.error.HTTPError as err:
        if err.code==304:return None,old_etag
        raise Problem(f"GitHub respondió {err.code}. Verifica el canal público.") from None

def sync(c,report):
    global revision,status,last_success
    with lock:
        try:
            check(c["repo"],"Configura un repositorio público.")
            url="https://raw.githubusercontent.com/"+c["repo"]+"/"+c["branch"]+"/PUNCH-LAUNCHER/content/"
            report("Consultando contenido de GitHub")
            manifest_url=url+"manifest.json"
            old=load()
            data,tag=fetch(manifest_url,256*1024,etags.get(manifest_url) if (CACHE/"manifest.json").is_file() else None)
            obj=validate(json.loads(data)) if data is not None else old
            new_tags={manifest_url:tag}
            images={}
            for n in files(obj):
                image_url=url+urllib.parse.quote(n)
                data,tag=fetch(image_url,8*1024*1024,etags.get(image_url) if (CACHE/n).is_file() else None)
                new_tags[image_url]=tag
                if data is not None:
                    data=verify_image(n,data)
                    if not (CACHE/n).is_file() or (CACHE/n).read_bytes()!=data:images[n]=data
            changed=bool(images) or obj!=old or not (CACHE/"manifest.json").is_file()
            CACHE.mkdir(parents=True,exist_ok=True)
            for n,data in images.items():
                tmp=CACHE/(n+".part");tmp.write_bytes(data);tmp.replace(CACHE/n)
            if changed:
                write(CACHE/"manifest.json",obj)
                revision+=1
            etags.clear();etags.update(new_tags)
            status="Conectado · actualización automática"
            last_success=time.time()
            return obj
        except Exception:
            status="Sin conexión al canal · contenido guardado"
            raise


def sync_web(base,report):
    """Public announcements from the configured Punch website. No account token is sent."""
    from punch_account import request,origin
    global revision,status,last_success
    with lock:
        try:
            base=origin(base);report("Consultando novedades")
            data=request(base,"/api/v1/news")
            check(not data.get("error"),"Website news unavailable.")
            hero=data.get("hero",{});news=data.get("news",[])[:12];images={};seen={}
            def asset(url):
                check(isinstance(url,str) and url.startswith(base+"/") and not urllib.parse.urlsplit(url).query,"Unexpected image origin.")
                if url in seen:return seen[url]
                path=url[len(base):];check(re.fullmatch(r"/(?:static/images|media)/[A-Za-z0-9_-]+\.(?:png|webp)",path),"Invalid image path.")
                ext=path.rsplit(".",1)[-1];n=hashlib.sha256(url.encode()).hexdigest()[:32]+"."+ext
                if path.startswith("/media/") and (CACHE/n).is_file():seen[url]=n;return n
                raw=request(base,path,limit=8*1024*1024,raw=True)
                check(isinstance(raw,bytes),"Invalid image.")
                verify_image(n,raw)
                if not (CACHE/n).is_file() or (CACHE/n).read_bytes()!=raw:images[n]=raw
                seen[url]=n;return n
            obj=validate({"hero":{"title":str(hero["title"])[:72],"subtitle":str(hero["subtitle"] or "Minecraft, your way.")[:180],"image":asset(hero.get("launcher_image") or hero["image"]),"image_mode":hero.get("launcher_image_mode",hero.get("image_mode","cover"))},
                        "news":[{"title":str(n["title"])[:80],"category":str(n["category"])[:30],"description":str(n["description"])[:400],"image":asset(n.get("image") or n["image_center"]),"image_center":asset(n.get("launcher_image_center") or n.get("launcherImage") or n.get("image_center") or n["image"]),"image_full":asset(n.get("launcher_image_full") or n.get("launcherImage") or n.get("image_full") or n["image"])} for n in news]})
            if data.get("logo"):
                logo=asset(data["logo"])
                if logo.endswith(".png") and (logo in images or not (CACHE/"brand.png").exists()): images["brand.png"]=images.get(logo) or (CACHE/logo).read_bytes()
            old=load();CACHE.mkdir(parents=True,exist_ok=True)
            for n,image_data in images.items():
                tmp=CACHE/(n+".part");tmp.write_bytes(image_data);tmp.replace(CACHE/n)
            if images or obj!=old or not (CACHE/"manifest.json").is_file():
                write(CACHE/"manifest.json",obj);revision+=1
            status="Punch · actualización automática";last_success=time.time()
            return obj
        except Exception:
            status="Sin conexión · contenido guardado"
            raise
