import sys
import maintenance
if __name__=="__main__" and len(sys.argv)==3 and sys.argv[1]=="--companion":
    import companion
    sys.exit(companion.run(sys.argv[2]))
if __name__=="__main__" and len(sys.argv)==2 and sys.argv[1] in ("--uninstall-keep","--uninstall-full"):
    sys.exit(maintenance.uninstall_cli(sys.argv[1]=="--uninstall-full"))
try:
    import prism_bridge
    import prism_profile
except OSError as exc:
    if __name__=="__main__":maintenance.startup_error(exc);sys.exit(1)
    raise
"""PUNCH Launcher desktop server. Localhost only, no telemetry, no stored credentials."""
import json, os, re, secrets, sys, threading, time, webbrowser, urllib.parse, subprocess
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from engine import *
import feed
import skins
import device_auth as da
import punch_account
import mode_configs
import social_bridge
web_account=punch_account.Account()
active_game=None
social=social_bridge.SocialBridge(web_account)

settings=HOME/"settings.json"
try: cfg=validate(read(settings,{}))
except (ValueError,Problem,TypeError):cfg=validate({})
account=None
job={"busy":False,"status":"Listo","progress":0,"error":False,"rev":0}
guard=threading.RLock()
token=secrets.token_hex(32)
heartbeat=time.monotonic()
origin=""
auth_cancel=threading.Event()
profiles=prism_profile.DisplayCache()
exit_requested=threading.Event()
engine_init={"busy":False,"status":"Sin preparar","progress":0,"progress_known":False,"error":False,"rev":0}

def engine_report(message,n=0,total=0):
    engine_init.update(status=message,progress=min(100,max(0,round(100*n/total))) if total else 0,progress_known=bool(total))

def engine_worker():
    try:
        prism_bridge.ensure(engine_report)
        engine_report("Motor listo")
    except Exception as ex:
        engine_init["error"]=True
        engine_report(str(ex) if isinstance(ex,Problem) else "No se pudo preparar el motor. Revisa Internet y reintenta.")
    finally:
        with guard:engine_init.update(busy=False,rev=engine_init["rev"]+1)

def start_engine():
    with guard:
        if engine_init["busy"]:return
        engine_init.update(busy=True,error=False,status="Preparando motor",progress=0,progress_known=False,rev=engine_init["rev"]+1)
        threading.Thread(target=engine_worker,daemon=True).start()


def report(text,n=0,total=0):
    if text: job["status"]=str(text)[:140]
    job["progress"]=min(100,max(0,round(100*n/total))) if total else 0
    job["progress_known"]=bool(total)

def auth():
    global cfg
    prism_bridge.manager(report)
    try:items=prism_profile.display_profiles(prism_bridge.DATA/"accounts.json")
    except (OSError,ValueError):items=[]
    if not items:
        new=validate({**cfg,"provider":"local","premium_name":""});write(settings,new);cfg=new
        raise Problem("No hay una cuenta Microsoft con Minecraft Java registrada. Puedes seguir en offline.")
    selected=next((a["name"] for a in items if a["active"]),items[0]["name"])
    new=validate({**cfg,"provider":"prism","premium_name":selected})
    write(settings,new);cfg=new

def work(action):
    global job,cfg,account,active_game
    try:
        if action=="catalog":catalog()
        elif action=="install":
            if cfg["provider"]=="prism":prism_bridge.ensure(report);prism_bridge.prepare(cfg,report)
            else:
                if (prism_instance(cfg)/"punch-shared.json").is_file():prism_bridge.assert_closed()
                install(cfg,report)
        elif action=="play":
            try:
                # Reset stale display/request before starting a new game.
                game_dir=instance(cfg)/"config"
                for filename in ("punch-social-request.json","punch-social-display.json","punch-social-friends.json","punch-model-preview-request.json","punch-preview-skin.json"):
                    (game_dir/filename).unlink(missing_ok=True)
                active_game=cfg.copy()
                web_account.game_snapshot(instance(active_game),preview_skin(active_game))
                active=mode_configs.active()
                try:
                    profile=mode_configs.get(active)
                    if profile["settings"]["version"]!=cfg["version"] or profile["settings"]["mode"]!=cfg["mode"]:profile={}
                except Exception:profile={}
                write(instance(cfg)/"config"/"punch-mode-display.json",{"name":profile.get("name","")})
                if cfg["provider"]=="prism":prism_bridge.play(cfg,report)
                else:
                    if (prism_instance(cfg)/"punch-shared.json").is_file():prism_bridge.assert_closed()
                    play(cfg,None,report)
            finally:
                active_game=None
                (instance(cfg)/"config"/"punch-social-friends.json").unlink(missing_ok=True)
                pending=instance(cfg)/"config"/"punch-module-request.json"
                if pending.exists() and cfg["mode"]=="fabric":
                    try:
                        selection=read(pending,{}).get("modules",[])
                        new=validate({**cfg,"modules":selection})
                        available=read(instance(cfg)/".punch-compat.json",{})
                        check(all(k in cfg["modules"] or available.get(k)=="available" for k in new["modules"]),"Módulo no confirmado.")
                        cfg=new;write(settings,cfg)
                    finally:pending.unlink(missing_ok=True)
                companion_request=instance(cfg)/"config"/"punch-companion-request.json"
                if companion_request.exists():
                    try:
                        request=read(companion_request,{})
                        new=validate({**cfg,"preset":request.get("preset",cfg["preset"])})
                        cfg=new;write(settings,cfg)
                    finally:companion_request.unlink(missing_ok=True)
                cosmetic_request=instance(cfg)/"config"/"punch-cosmetic-request.json"
                if cosmetic_request.exists():
                    try:
                        request=read(cosmetic_request,{})
                        web_account.equip(request.get("product",""),request.get("slot",""))
                    except Exception:pass
                    finally:cosmetic_request.unlink(missing_ok=True)
                mode_configs.autosave(cfg)
        elif action=="compat":compatibility(cfg,report)
        elif action=="login":auth()
        elif action=="sync":
            try:feed.sync_web(web_account.base,report)
            except Exception:feed.sync(cfg,report)
        report({"catalog":"Catálogo actualizado","install":"Perfil instalado","play":"Juego cerrado","login":"Cuenta Microsoft guardada. Ya puedes jugar","sync":"Contenido actualizado","compat":"Compatibilidad comprobada"}[action])
    except da.Cancelled as e:
        report(str(e))
    except Exception as e:
        job["error"]=True
        if isinstance(e,PermissionError) or getattr(e,"winerror",None) in (5,740): report("No se pudo acceder a un archivo. Revisa los permisos de Punch; si es necesario, reinícialo como administrador.")
        elif isinstance(e,(ValueError,Problem)): report(str(e))
        else:report(type(e).__name__+" · Revisa Internet, Java o la configuración.")
    finally:
        with guard:
            job.update(busy=False,rev=job["rev"]+1)

def content_worker(stop):
    while not stop.is_set():
        try:
            try:feed.sync_web(web_account.base,lambda _:None)
            except Exception:feed.sync(cfg.copy(),lambda _:None)
        except Exception:pass
        stop.wait(30)

def preview_skin(game):
    _,profile=profiles.snapshot()
    return profile.get("skin",{}) if game.get("provider")=="prism" and profile.get("name","").casefold()==game.get("premium_name","").casefold() else {}
def account_worker(stop):
    next_refresh=0
    while not stop.is_set():
        try:
            if time.monotonic()>=next_refresh:
                web_account.refresh()
                web_account.social_refresh()
                next_refresh=time.monotonic()+15
            game=active_game
            if game is not None:
                directory=instance(game)
                web_account.process_game_requests(directory)
                web_account.sync_models()
                if active_game is game:web_account.game_snapshot(directory,preview_skin(game))
        except Exception:pass
        stop.wait(2 if active_game else 5)

def profile_worker(stop):
    while not stop.is_set():
        try:profiles.update(prism_bridge.DATA/"accounts.json",cfg.get("premium_name","") if cfg["provider"]=="prism" else "",True)
        except Exception:pass
        stop.wait(2)

def state():
    p=instance(cfg)
    profile_rev,profile=profiles.snapshot()
    if cfg["provider"]!="prism":profile={**profile,"name":"","skin":{}}
    elif cfg["premium_name"] and profile["name"].casefold()!=cfg["premium_name"].casefold():profile={**profile,"name":"","skin":{}}
    files={d:sorted(x.name for x in (p/d).iterdir() if x.is_file() and x.suffix in (".zip",".jar",".disabled")) for d in ("mods","shaderpacks","resourcepacks")}
    return {"punch_account":web_account.state(),"social_badges_hidden":(instance(active_game or cfg)/"config"/"punch-social-hide").exists(),"mode_configs":mode_configs.list_configs(),"active_mode_config":mode_configs.active(),"cfg":cfg,"account":profile["name"],"profile_rev":profile_rev,"premium_profiles":profile["names"],"premium":cfg["provider"]=="prism","prism_installed":prism_bridge.installed(),"engine_init":engine_init.copy(),"ready":prism_bridge.ready(cfg) if cfg["provider"]=="prism" else ready(cfg),"job":{**job,"engine_active":prism_bridge._quiet_active},"skin":profile["skin"],"compat":read(p/".punch-compat.json",{}),"hud":hud_supported(cfg),"optifine":optifine_file(cfg).is_file() if cfg["mode"]=="optifine" else False,
            "versions":read(HOME/"catalog.json",[]),"files":files,"content":feed.load(),"content_rev":feed.revision,"content_status":feed.status,
            "installed":sorted(x.name for x in (HOME/"profiles").iterdir() if (x/".punch.json").exists())}

def action(a,d):
    global cfg,account
    if a=="state":return state()
    if a=="exit":
        check(not job["busy"] and not engine_init["busy"],"Espera a que terminen las tareas antes de cerrar Punch.")
        exit_requested.set();return {"closed":True}
    if a=="prepare_engine":
        start_engine();return state()
    if a=="punch-model":return web_account.model(d.get("id",""))
    if a=="social-action":
        action_name=d.get("action")
        check(action_name in ("enable","disable","request","accept","remove"),"Invalid social action.")
        web_account.social_refresh({"action":action_name,"id":d.get("id",""),"username":d.get("username","")})
        return state()
    if a=="social-manage":
        web_account.open("/social");return state()
    if a=="social-badges":
        p=instance(active_game or cfg)/"config"/"punch-social-hide"
        if d.get("hide") is True:p.touch()
        else:p.unlink(missing_ok=True)
        return state()
    if a=="punch-disconnect":
        web_account.logout()
        for game in (active_game,cfg):
            if game:
                for filename in ("punch-social-display.json","punch-social-friends.json","punch-account-display.json"):
                    try:(instance(game)/"config"/filename).unlink(missing_ok=True)
                    except OSError:pass
        return state()
    check(not job["busy"],"Espera a que termine el proceso actual.")
    job["error"]=False
    if a=="punch-connect":web_account.start()
    elif a=="punch-open":web_account.open(d.get("path","/account"))
    elif a=="punch-equip":
        web_account.equip(d.get("product",""),d.get("slot",""));web_account.game_snapshot(instance(cfg))
    elif a=="punch-refresh":
        threading.Thread(target=web_account.refresh,daemon=True).start()
    elif a=="config-create":
        mode_configs.create(cfg,d.get("name",""),d.get("game_mode",""),d.get("tags",[]),d.get("template","Custom"))
    elif a=="config-apply":
        cfg,omitted=mode_configs.apply(cfg,d.get("id",""));write(settings,cfg)
        report("Configuration applied"+(" · incompatible modules omitted: "+", ".join(omitted) if omitted else ""))
    elif a=="config-capture":mode_configs.update_current(cfg,d.get("id",""))
    elif a=="config-edit":mode_configs.edit(d.get("id",""),d.get("name",""),d.get("game_mode",""),d.get("tags",[]))
    elif a=="config-duplicate":mode_configs.duplicate(d.get("id",""))
    elif a=="config-delete":mode_configs.delete(d.get("id",""))
    elif a=="config-import":mode_configs.save(d.get("profile",{}))
    elif a=="config-export":
        p=mode_configs.get(d.get("id",""));p.pop("id",None);return {"profile":p}
    elif a=="save":
        updated=validate({**cfg,**{k:v for k,v in d.items() if k in DEFAULT}})
        if cfg["client"]!=updated["client"]:account=None
        # Account name and tokens are never written; local nickname/preferences are local disk only.
        write(settings,updated);cfg=updated;mode_configs.autosave(cfg)
    elif a=="local":
        updated=validate({**cfg,"name":d.get("name",""),"provider":"local"})
        check(updated["name"],"Introduce tu nombre de jugador.")
        write(settings,updated);cfg=updated;account=None
    elif a=="forget-microsoft":
        check(d.get("confirm") is True,"Confirma el cierre de las cuentas Microsoft guardadas.")
        prism_bridge.forget_local_accounts()
        account=None;cfg=validate({**cfg,"provider":"local","premium_name":""});write(settings,cfg)
        profiles.update(prism_bridge.DATA/"accounts.json","",True)
        report("Cuentas Microsoft eliminadas de Punch. Vuelve a iniciar sesión para jugar en premium.")
    elif a=="logout":
        account=None;cfg=validate({**cfg,"provider":"local"});write(settings,cfg);report("Modo offline seleccionado. Tu cuenta guardada sigue disponible.")
    elif a=="premium":
        name=d.get("premium_name","")
        names=profiles.snapshot()[1]["names"]
        check(bool(names) and (not name or name in names),"Agrega primero una cuenta Microsoft válida.")
        cfg=validate({**cfg,"provider":"prism","premium_name":name or profiles.snapshot()[1]["name"] or names[0]});write(settings,cfg);report("Modo premium seleccionado")
    elif a=="open":
        p=instance(cfg)
        options={"game":p,"logs":HOME/"logs","versions":VERS,"mods":p/"mods","shaderpacks":p/"shaderpacks","resourcepacks":p/"resourcepacks"}
        check(d.get("path") in options,"Carpeta desconocida.");open_folder(options[d["path"]])
    elif a=="toggle":toggle_mod(cfg,d["name"])
    elif a in ("catalog","install","play","login","sync","compat"):
        job.update(busy=True,error=False,status="Preparando…",progress=0,progress_known=False)
        threading.Thread(target=work,args=(a,),daemon=True).start()
    else:raise Problem("Acción desconocida.")
    return state()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def send(self,data,mime="application/json"):
        if mime=="application/json":data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(200);self.send_header("Content-Type",mime);self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("Content-Length",str(len(data)))
        self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers();self.wfile.write(data)
    def do_GET(self):
        path=self.path.split("?")[0]
        mapping={"/":"index.html","/app.js":"app.js","/model-viewer.js":"model-viewer.js","/style.css":"style.css","/logo.png":"logo.png","/favicon.ico":"favicon.ico","/skin.svg":"skin.svg","/preview-skin.png":"preview-skin.png"}
        mime={"index.html":"text/html; charset=utf-8","app.js":"text/javascript; charset=utf-8","model-viewer.js":"text/javascript; charset=utf-8","style.css":"text/css; charset=utf-8","logo.png":"image/png","favicon.ico":"image/x-icon","skin.svg":"image/svg+xml","preview-skin.png":"image/png"}
        if path=="/privacy":
            f=APP/"PRIVACY.md";return self.send(f.read_bytes() if f.is_file() else b"Consulta PRIVACY.md en el paquete fuente de Punch.","text/plain; charset=utf-8")
        if path=="/logo.png" and (feed.CACHE/"brand.png").is_file():return self.send((feed.CACHE/"brand.png").read_bytes(),"image/png")
        if path in mapping:
            f=mapping[path];return self.send((APP/"ui"/f).read_bytes(),mime[f])
        if path.startswith("/icons/") and re.fullmatch(r"/icons/[a-z-]+\.svg",path):
            f=APP/"ui"/"icons"/path.split("/")[-1]
            if f.is_file():return self.send(f.read_bytes(),"image/svg+xml")
        if path.startswith("/content/"):
            try:
                f=feed.image(path[9:]);return self.send(f.read_bytes(),"image/webp" if f.suffix==".webp" else "image/png")
            except Exception:return self.send_error(404)
        self.send_error(404)
    def do_POST(self):
        global heartbeat
        if self.headers.get("Origin")!=origin or self.headers.get("X-PUNCH")!=token:return self.send_error(403)
        heartbeat=time.monotonic()
        try:
            if self.path=="/poll":return self.send({**job,"punch_rev":web_account.state()["rev"],"engine_active":prism_bridge._quiet_active,"profile_rev":profiles.snapshot()[0],"engine_init":engine_init.copy(),"content_rev":feed.revision,"content_status":feed.status})
            size=int(self.headers.get("Content-Length","0"))
            check(0<=size<=(268435456 if self.path=="/upload" else 131072),"Archivo demasiado grande.")
            body=self.rfile.read(size)
            with guard:
                if self.path=="/upload":
                    check(not job["busy"],"Espera a que termine el proceso.")
                    folder=self.headers["Folder"];name=urllib.parse.unquote(self.headers["Filename"])
                    if folder=="optifine":import_optifine(cfg,name,body)
                    else:import_zip(cfg,folder,name,body)
                    result=state()
                else:result=action(self.path[1:],json.loads(body))
            return self.send(result)
        except FileExistsError:return self.send({"error":"Ese archivo ya existe."})
        except (Problem,ValueError) as e:return self.send({"error":str(e)})
        except Exception as e:return self.send({"error":"Operación fallida: "+type(e).__name__})

def run():
    global origin
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        origin="http://127.0.0.1:"+str(server.server_port); address=origin+"/#"+token
        write(HOME/"window.json",{"address":address})
        if "--test" in sys.argv:print(address,flush=True)
        else:
            for var in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA"):
                edge=Path(os.environ.get(var,""))/"Microsoft/Edge/Application/msedge.exe"
                if edge.is_file():
                    subprocess.Popen([str(edge),"--app="+address,"--window-size=1260,820"]);break
            else:webbrowser.open(address)
        server.timeout=1
        stop=threading.Event()
        if "--test" not in sys.argv:
            threading.Thread(target=content_worker,args=(stop,),daemon=True).start()
            threading.Thread(target=profile_worker,args=(stop,),daemon=True).start()
            threading.Thread(target=account_worker,args=(stop,),daemon=True).start()
            threading.Thread(target=social.run,args=(stop,lambda:active_game,instance),daemon=True).start()
            if os.name=="nt":start_engine()
        try:
            while not exit_requested.is_set() and (time.monotonic()-heartbeat<12 or job["busy"] or engine_init["busy"]):server.handle_request()
        finally:stop.set()
if __name__=="__main__":
    try:
        with maintenance.instance_lock(HOME):
            try:run()
            finally:(HOME/"window.json").unlink(missing_ok=True)
    except Exception as exc:
        maintenance.startup_error(exc);sys.exit(1)
