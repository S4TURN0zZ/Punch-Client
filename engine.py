"""Minecraft install/launch. No telemetry; sessions belong to the running process."""
import hashlib, io, json, os, re, shutil, subprocess, sys, uuid, zipfile, urllib.request
from pathlib import Path
import minecraft_launcher_lib as mc
import modpack as mods

APP = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
HOME = Path(os.getenv("PUNCH_HOME") or (Path(os.getenv("LOCALAPPDATA", Path.home())) / "PunchClient"))
MC = HOME / "minecraft"
VERS = MC / "versions"
CHANNEL = json.loads((APP / "channel.json").read_text("utf-8"))
FAVORITES = ["1.8.9","1.12.2","1.16.5","1.20.1","1.21","1.21.1","1.21.4"]
DEFAULT = {"version":"1.21.1","mode":"fabric","modules":["performance"],"name":"","ram":4,"width":1280,"height":720,
           "preset":"fps","repo":CHANNEL.get("repo",""),"branch":CHANNEL.get("branch","main"),
           "client":CHANNEL.get("client",""),"server":"","provider":"local","premium_name":""}
for folder in (VERS, HOME/"logs"):
    folder.mkdir(parents=True,exist_ok=True)

class Problem(Exception): pass

def check(ok, msg):
    if not ok: raise Problem(msg)

def read(p, default):
    try: return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError): return default

write=mods.write

def validate(raw):
    c={**DEFAULT,**raw}
    mods.safe_id(c["version"])
    if c["version"]=="1.8.9" and c["mode"] in ("fabric","forge"):c["mode"]="optifine"
    if c["mode"] in ("forge","optifine") and c["version"]!="1.8.9":c["mode"]="classic"
    if (c["repo"],c["branch"])==("S4TURN0zZ/KO-Client","punch-launcher-beta"):c.update(repo=CHANNEL["repo"],branch=CHANNEL["branch"])
    check(c["provider"] in ("local","prism"),"Modo de cuenta inválido.")
    check(isinstance(c["premium_name"],str) and (not c["premium_name"] or re.fullmatch(r"[A-Za-z0-9_]{3,16}",c["premium_name"])),"Nombre premium inválido.")
    check(c["mode"] in ("classic","fabric","optifine"),"Motor desconocido.")
    check(isinstance(c["modules"],list) and len(c["modules"])<=len(mods.MODULES) and all(k in mods.MODULES for k in c["modules"]),"Módulos inválidos.")
    c["modules"]=sorted(set(c["modules"])) if c["mode"]=="fabric" else []
    check(isinstance(c["name"],str) and (not c["name"] or re.fullmatch(r"[A-Za-z0-9_]{3,16}",c["name"])),"Nombre de 3–16 letras, números o guion bajo.")
    for k,lo,hi in [("ram",1,32),("width",640,7680),("height",480,4320)]:
        check(type(c[k]) is int and lo<=c[k]<=hi,"RAM o resolución inválida.")
    check(c["preset"] in ("fps","balanced","quality","unchanged"),"Preajuste inválido.")
    check(isinstance(c["repo"],str) and (not c["repo"] or re.fullmatch(r"[\w-]+/[\w.-]+",c["repo"])),"Repositorio inválido.")
    check(isinstance(c["branch"],str) and re.fullmatch(r"[A-Za-z0-9_.-]+",c["branch"]),"Rama inválida.")
    check(isinstance(c["client"],str) and (not c["client"] or re.fullmatch(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}",c["client"])),"Client ID inválido.")
    check(isinstance(c["server"],str) and (not c["server"] or re.fullmatch(r"[A-Za-z0-9.-]+(:[0-9]{1,5})?",c["server"])),"Dirección de servidor inválida.")
    if CHANNEL.get("client"):c["client"]=CHANNEL["client"]
    return {k:c[k] for k in DEFAULT}

def prism_instance(c):
    return HOME/"prism-data"/"instances"/(mods.profile_id(c["version"],c["mode"])+"-shared")

def instance(c):
    original=HOME/"profiles"/mods.profile_id(c["version"],c["mode"])
    shared=prism_instance(c)
    p=shared/".minecraft" if read(shared/"punch-shared.json",{}).get("schema")==1 and (shared/".minecraft").is_dir() else original
    for d in ("mods","shaderpacks","resourcepacks","config"):
        (p/d).mkdir(parents=True,exist_ok=True)
    return p

def meta(v):
    return VERS/v/(v+".json")

def catalog():
    values=mods.catalog()
    write(HOME/"catalog.json",values)
    return values

def record(c):
    return read(instance(c)/".punch.json",{})

CORE_MANIFEST=read(APP/"bundled"/"core-manifest.json",{})

def core_entry(c):
    item=CORE_MANIFEST.get("versions",{}).get(c["version"],{})
    return item if c["mode"] in item.get("modes",[]) else {}

def modern_hud(c):return bool(core_entry(c)) and c["mode"]=="fabric"
def legacy_hud(c):return bool(core_entry(c)) and c["mode"] in ("classic","optifine")
def hud_supported(c):return bool(core_entry(c))
def hud_revision(c):return core_entry(c).get("sha256","")
def core_coordinate(c):return "punch:core:"+c["version"]
def core_library(c):return "punch/core/"+c["version"]+"/core-"+c["version"]+".jar"

def hud_jar(c):
    return instance(c)/("mods" if modern_hud(c) else "core")/("punch-core-"+c["version"]+".jar")

def core_intact(c):
    if not hud_supported(c):return False
    f=hud_jar(c)
    return f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==hud_revision(c)

def install_core(c,report):
    if not hud_supported(c):return
    report("Instalando Punch Core nativo")
    target=hud_jar(c);src=APP/"bundled"/target.name
    check(src.is_file() and hashlib.sha256(src.read_bytes()).hexdigest()==hud_revision(c),"Punch Core dañado. Reinstala el launcher oficial.")
    # Replace only Punch's known previous managed JAR, never an unrelated mod.
    old=instance(c)/"mods"/("punch-hud-"+c["version"]+".jar")
    original=APP/"bundled"/old.name
    if old.is_file():
        check(original.is_file() and old.read_bytes()==original.read_bytes(),"Hay un HUD Punch modificado. Retíralo de mods antes de continuar.")
        old.unlink()
    target.parent.mkdir(parents=True,exist_ok=True)
    tmp=target.with_suffix(".tmp");shutil.copy2(src,tmp);tmp.replace(target)

def compatibility(c,report):
    from concurrent.futures import ThreadPoolExecutor
    if c["mode"]!="fabric":return {}
    def one(item):
        key,(_,projects)=item
        try:
            ok=all(any(r.get("version_type")=="release" for r in mods.project_versions(p,c["version"],"fabric")) for p in projects)
            return key, "available" if ok else "unavailable"
        except Exception:return key,"unknown"
    report("Comprobando módulos de la versión")
    with ThreadPoolExecutor(max_workers=4) as ex:result=dict(ex.map(one,mods.MODULES.items()))
    write(instance(c)/".punch-compat.json",result)
    return result

def ready(c):
    r=record(c); v=r.get("launch","")
    return bool((c["mode"]!="optifine" or (optifine_file(c).is_file() and r.get("optifine")==optifine_hash(c))) and (not hud_supported(c) or (core_intact(c) and r.get("hud")==hud_revision(c) and (not legacy_hud(c) or (MC/"libraries"/core_library(c)).is_file()))) and v and r.get("modules")==c["modules"] and meta(v).is_file() and (VERS/c["version"]/(c["version"]+".jar")).is_file())

def callbacks(report):
    maximum=[0]
    return {"setStatus": lambda x: report({"Download Libraries":"Bibliotecas","Download Assets":"Recursos de Minecraft","Install java runtime":"Instalando Java"}.get(x,x)),
            "setMax":lambda n:maximum.__setitem__(0,n),"setProgress":lambda n:report(None,n,maximum[0])}

OPTIFINE_NAME="OptiFine_1.8.9_HD_U_M5.jar"
OPTIFINE_VERSION="1.8.9_HD_U_M5"
OPTIFINE_COORD="optifine:OptiFine:"+OPTIFINE_VERSION
OPTIFINE_LIB="optifine/OptiFine/"+OPTIFINE_VERSION+"/OptiFine-"+OPTIFINE_VERSION+".jar"
OPTIFINE_LIBRARIES=[{"name":"net.minecraft:launchwrapper:1.12"},{"name":"org.ow2.asm:asm-all:5.0.3"}]

def optifine_file(c):return instance(c)/"optifine"/OPTIFINE_NAME
def optifine_hash(c):
    f=optifine_file(c)
    return hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else ""

def import_optifine(c,name,data):
    check(c["mode"]=="optifine" and c["version"]=="1.8.9","Selecciona 1.8.9 con OptiFine independiente.")
    check(name==OPTIFINE_NAME,"Descarga OptiFine 1.8.9 HD U M5 desde el sitio oficial.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            check("optifine/OptiFineTweaker.class" in z.namelist(),"Se necesita el JAR original de OptiFine con su tweaker.")
    except zipfile.BadZipFile:raise Problem("JAR de OptiFine dañado.")
    target=optifine_file(c);target.parent.mkdir(parents=True,exist_ok=True)
    with target.open("xb") as f:f.write(data)

def local_library(coord,rel,src):
    lib=MC/"libraries"/rel
    lib.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,lib)
    return {"name":coord,"downloads":{"artifact":{"path":rel,"sha1":hashlib.sha1(src.read_bytes()).hexdigest(),"size":src.stat().st_size,"url":""}}}

def install_legacy_core(c,report,callback):
    report("Preparando Punch Legacy nativo (sin Forge)")
    base=read(meta(c["version"]),{})
    check(isinstance(base.get("minecraftArguments"),str),"La versión vanilla no contiene argumentos Legacy.")
    launch=mods.profile_id(c["version"],c["mode"])
    libs=list(OPTIFINE_LIBRARIES);args=base["minecraftArguments"]
    if c["mode"]=="optifine":
        src=optifine_file(c)
        check(src.is_file(),"Importa primero OptiFine HD U M5 desde Mods.")
        libs.append(local_library(OPTIFINE_COORD,OPTIFINE_LIB,src))
        args+=" --tweakClass optifine.OptiFineTweaker"
    if legacy_hud(c):
        install_core(c,report)
        libs.append(local_library(core_coordinate(c),core_library(c),hud_jar(c)))
        args+=" --tweakClass punch.bootstrap.PunchTweaker"
    profile={"id":launch,"inheritsFrom":c["version"],"jar":c["version"],"type":"release",
             "time":base.get("time",mods.now()),"releaseTime":base.get("releaseTime",mods.now()),
             "mainClass":"net.minecraft.launchwrapper.Launch","minecraftArguments":args,"libraries":libs}
    write(meta(launch),profile)
    mc.install.install_minecraft_version(launch,str(MC),callback=callback)
    return launch

def install_optifine(c,report,callback):
    return install_legacy_core(c,report,callback)

def install(c,report):
    base=c["version"]; game=instance(c)
    report("Comprobando versión de Minecraft")
    values=read(HOME/"catalog.json",[])
    if base not in values: values=catalog()
    check(base in values,"Versión no disponible en el catálogo oficial.")
    callback=callbacks(report)
    mc.install.install_minecraft_version(base,str(MC),callback=callback)
    launch=base
    if c["mode"]=="optifine" or legacy_hud(c):
        launch=install_legacy_core(c,report,callback)
        mods.sync_mods(game,{},report)
    elif c["mode"]=="fabric":
        report("Consultando capa de compatibilidad")
        launch=mods.profile_id(base,"fabric")
        profile=mods.fabric_profile(base,launch)
        write(meta(launch),profile)
        mc.install.install_minecraft_version(launch,str(MC),callback=callback)
        projects=[p for key in c["modules"] for p in mods.MODULES[key][1]]
        wanted=mods.resolve_mods(base,"fabric",projects,report) if projects else {}
        mods.sync_mods(game,wanted,report)
        if modern_hud(c):install_core(c,report)
        compatibility(c,report)
    else:
        mods.sync_mods(game,{},report)
    mods.options(game,c["preset"],base)
    write(game/".punch.json",{"launch":launch,"modules":c["modules"],"version":base,"mode":c["mode"],"hud":hud_revision(c) if hud_supported(c) else "","optifine":optifine_hash(c) if c["mode"]=="optifine" else ""})

def java_command(c,account):
    check(ready(c),"Instala o repara el perfil primero.")
    check(account or c["name"],"Elige un nombre local o inicia sesión Microsoft.")
    name=account["name"] if account else c["name"]
    uid=account["id"] if account else uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:"+name).encode()).digest(),version=3).hex
    token=account["access_token"] if account else "0"
    options={"username":name,"uuid":uid,"token":token,"gameDirectory":str(instance(c)), "launcherName":"PUNCH",
             "launcherVersion":"0.1","enableLoggingConfig":True,"customResolution":True,"resolutionWidth":str(c["width"]),"resolutionHeight":str(c["height"]),
             "jvmArguments":["-Xms512M",f"-Xmx{c['ram']}G"]}
    if account:
        options["clientId"]=c["client"]
    cmd=mc.command.get_minecraft_command(record(c)["launch"],str(MC),options)
    if "--userType" in cmd: cmd[cmd.index("--userType")+1]="msa" if account else "legacy"
    for i,s in enumerate(cmd):
        cmd[i]=s.replace("${clientid}",c["client"]).replace("${auth_xuid}",account.get("xuid","0") if account else "0")
    return cmd

def play(c,account,report):
    check(account or c["name"],"Abre Cuenta para seleccionar un nombre local o entrar con Microsoft.")
    if not ready(c): install(c,report)
    mods.options(instance(c),c["preset"],c["version"])
    if modern_hud(c):
        compatibility_state=read(instance(c)/".punch-compat.json",{})
        write(instance(c)/"config"/"punch-modules.json",{"modules":c["modules"],"available":[k for k,v in compatibility_state.items() if v=="available"]})
        (instance(c)/"config"/"punch-module-request.json").unlink(missing_ok=True)
    cmd=java_command(c,account)
    check(shutil.which(cmd[0]),"Java no disponible. Repara el perfil o instala el Java adecuado.")
    report("Minecraft en ejecución")
    # No command or account token is logged by the launcher. Game logs may contain user/chat information.
    with (HOME/"logs"/"juego.log").open("wb") as f:
        process=subprocess.Popen(cmd,cwd=instance(c),stdout=f,stderr=f,stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        from companion import start
        panel=start(c,instance(c),process.pid,not hud_supported(c))
        try:code=process.wait()
        finally:
            if panel:panel.terminate();panel.wait()
    check(code==0,"Minecraft se cerró con un error. Consulta los registros locales.")

def import_zip(c,folder,name,data):
    check(folder in ("resourcepacks","shaderpacks") and re.fullmatch(r"[\w .()+\[\]-]{1,130}\.zip",name,re.I) and not name.startswith("."),"ZIP o destino inválido.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names=z.namelist()
            check("pack.mcmeta" in names if folder=="resourcepacks" else any(n.startswith("shaders/") for n in names),"Estructura del ZIP incorrecta.")
    except zipfile.BadZipFile: raise Problem("ZIP dañado.")
    with (instance(c)/folder/name).open("xb") as f:f.write(data)

def toggle_mod(c,name):
    check(c["mode"] in ("fabric",),"Los JAR necesitan un cargador compatible.")
    check(re.fullmatch(r"[A-Za-z0-9_.+() -]+\.(jar|disabled)",name) and not name.startswith("."),"Nombre inválido.")
    folder=instance(c)/"mods"
    path=folder/name
    # Managed jars must be toggled using module settings, not renamed manually.
    ledger=read(instance(c)/".punch-mods.json",{})
    original=name[:-9] if name.endswith(".disabled") else name
    check(not original.startswith(("punch-hud-","punch-core-")),"El HUD integrado se gestiona desde el panel dentro del juego.")
    check(original not in ledger,"Desactiva este mod desde su módulo para gestionar dependencias.")
    other=folder/(original if name.endswith(".disabled") else name+".disabled")
    check(path.is_file() and not other.exists(),"Archivo no disponible.")
    path.rename(other)

def open_folder(path):
    path.mkdir(parents=True,exist_ok=True)
    if os.name=="nt":os.startfile(str(path))
    else:subprocess.Popen(["open" if sys.platform=="darwin" else "xdg-open",str(path)])
