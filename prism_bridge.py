"""Premium hand-off to official Prism Launcher; credentials remain managed by Prism."""
import csv
import hashlib
import io
import os
import platform
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import progress_window
import progress_probe
import zipfile
import urllib.request
import urllib.parse
from pathlib import Path, PurePosixPath

import engine as e
import modpack as mods

RELEASE = 'https://api.github.com/repos/PrismLauncher/PrismLauncher/releases/latest'
MAX_ZIP = 96 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
ENGINE = e.HOME / 'prism-engine'
DATA = e.HOME / 'prism-data'
EXE = ENGINE / 'prismlauncher.exe'
_proc = None
_show_progress=threading.Event()
_quiet_active=False
_ensure_lock=threading.Lock()


def asset_for(release, architecture):
    """Only stable official Windows portable assets with a published SHA-256."""
    e.check(not release.get('draft') and not release.get('prerelease'), 'La versión del motor no es estable.')
    tag = release.get('tag_name', '')
    e.check(isinstance(tag, str) and re.fullmatch(r'v?\d+(?:\.\d+)+', tag), 'Versión del motor inesperada.')
    suffix = '-arm64' if architecture == 'arm64' else ''
    e.check(architecture in ('x64', 'arm64'), 'El modo premium requiere Windows de 64 bits.')
    name = f'PrismLauncher-Windows-MSVC{suffix}-Portable-{tag.lstrip("v")}.zip'
    matches = [a for a in release.get('assets', []) if a.get('name') == name]
    e.check(len(matches) == 1, 'No se encontró el motor oficial para tu equipo.')
    asset = matches[0]
    url = asset.get('browser_download_url', '')
    expected = f'https://github.com/PrismLauncher/PrismLauncher/releases/download/{tag}/{name}'
    e.check(url == expected, 'URL de descarga del motor inesperada.')
    digest = asset.get('digest', '')
    e.check(isinstance(digest, str) and re.fullmatch(r'sha256:[0-9a-fA-F]{64}', digest), 'El motor no publicó un SHA-256 verificable.')
    size = asset.get('size')
    e.check(type(size) is int and 0 < size <= MAX_ZIP, 'Tamaño del motor inesperado.')
    return url, digest[7:].lower(), size, tag


def extract_portable(blob, destination):
    """Reject traversal, symlinks, duplicate paths, devices and archive bombs."""
    root = Path(destination).resolve()
    seen, total = set(), 0
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        for item in archive.infolist():
            name = item.orig_filename
            raw = name.rstrip('/')
            parts = raw.split('/')
            e.check(raw and '\\' not in raw and '\x00' not in raw and all(p not in ('', '.', '..') and ':' not in p and not p.endswith((' ', '.')) and not re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?', p, re.I) for p in parts), 'Ruta insegura en Prism.')
            e.check(not stat.S_ISLNK(item.external_attr >> 16), 'Enlace no permitido en el ZIP de Prism.')
            key = raw.casefold()
            e.check(key not in seen, 'Archivo duplicado en Prism.')
            seen.add(key)
            total += item.file_size
            e.check(total <= MAX_EXPANDED, 'El ZIP de Prism es demasiado grande al extraerlo.')
            path = root.joinpath(*PurePosixPath(raw).parts)
            if item.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as src, path.open('xb') as out:
                    shutil.copyfileobj(src, out)
    e.check((root / 'prismlauncher.exe').is_file() and (root / 'portable.txt').is_file(), 'ZIP portable de Prism incompleto.')


def installed():
    return EXE.is_file() and (ENGINE / 'portable.txt').is_file() and (ENGINE / 'punch-verified.json').is_file()


def download_asset(url, size, report):
    """Use the signed release metadata length, not an invented progress number."""
    data=bytearray()
    request=urllib.request.Request(url,headers={'User-Agent':'PunchClient/0.1'})
    with urllib.request.urlopen(request,timeout=45) as response:
        e.check(urllib.parse.urlsplit(response.geturl()).scheme=='https','Redirección insegura de Prism.')
        while True:
            chunk=response.read(256*1024)
            if not chunk:break
            data.extend(chunk)
            e.check(len(data)<=size,'La descarga excede el tamaño oficial.')
            report('Descargando motor oficial · primera vez',len(data),size)
    e.check(len(data)==size,'Descarga del motor incompleta.')
    return data


def ensure(report):
    # First-open preparation and the login/play buttons share one downloader.
    with _ensure_lock:
        return _ensure(report)


def _ensure(report):
    if os.name != 'nt':
        raise e.Problem('El modo premium requiere Windows 10/11 de 64 bits.')
    if installed():
        marker = e.read(ENGINE / 'punch-verified.json', {})
        e.check(marker.get('exe_sha256') == hashlib.sha256(EXE.read_bytes()).hexdigest(), 'El motor de juego no superó la verificación de integridad. Consulta los registros de Punch.')
        return EXE
    arch = platform.machine().lower()
    arch = 'arm64' if arch in ('arm64', 'aarch64') else 'x64' if arch in ('amd64', 'x86_64') else arch
    report('Comprobando motor de juego')
    url, digest, size, tag = asset_for(mods.api(RELEASE), arch)
    report('Descargando componentes de juego · primera vez')
    blob = download_asset(url, size, report)
    e.check(len(blob) == size and hashlib.sha256(blob).hexdigest() == digest, 'La descarga del motor no coincide con el SHA-256 oficial.')
    e.HOME.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='prism-stage-', dir=e.HOME) as stage:
        target = Path(stage) / 'engine'
        target.mkdir()
        report('Verificando componentes de juego')
        extract_portable(blob, target)
        e.write(target / 'punch-verified.json', {'release': tag, 'zip_sha256': digest, 'exe_sha256': hashlib.sha256((target / 'prismlauncher.exe').read_bytes()).hexdigest()})
        # Never remove an existing, potentially user-managed directory.
        e.check(not ENGINE.exists(), 'La instalación del motor está incompleta. Consulta los registros de Punch.')
        target.rename(ENGINE)
    return EXE


def processes():
    if os.name != 'nt':
        return set()
    # Windows process names only. Do not inspect command lines or account files.
    system = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'tasklist.exe'
    proc = subprocess.run([str(system), '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace', timeout=15, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    e.check(proc.returncode == 0, 'No se pudo comprobar si Prism o Minecraft están abiertos.')
    return {r[0].casefold() for r in csv.reader(proc.stdout.splitlines()) if r}


def assert_closed():
    e.check(not (_proc and _proc.poll() is None) and not (processes() & {'prismlauncher.exe', 'javaw.exe'}), 'Cierra Prism Launcher y Minecraft antes de preparar o jugar otro perfil.')


def command(exe, ident=None, profile=""):
    args = [str(exe), '--dir', str(DATA)]
    if ident is not None:
        args += ['--launch', ident]
        if profile:args += ['--profile',profile]
    return args


def forget_local_accounts():
    """Clear only Punch's dedicated Minecraft account stores. No third-party launcher files."""
    assert_closed()
    for root in (DATA,ENGINE):
        for name in ("accounts.json","accounts.json.bak","accounts.json.backup"):
            path=root/name
            if path.is_symlink():raise e.Problem("Unexpected account file link.")
            path.unlink(missing_ok=True)

def manager(report):
    global _proc
    exe = ensure(report)
    if (_proc and _proc.poll() is None) or 'prismlauncher.exe' in processes():
        raise e.Problem('Prism ya está abierto. Cierra la otra ventana de Prism y vuelve a abrir la gestión de cuentas desde Punch.')
    DATA.mkdir(parents=True, exist_ok=True)
    _proc = subprocess.Popen(command(exe), cwd=exe.parent)
    report('Completa la gestión de cuentas en la ventana oficial y ciérrala para volver a Punch.')
    code=_proc.wait()
    e.check(code==0,'No se completó la gestión de cuentas. Intenta de nuevo.')


def component(uid, version, **flags):
    return {'uid': uid, 'version': version, **flags}


def fabric_loader(base):
    rows = mods.api(f'{mods.FABRIC}/{base}')
    # Choose the official stable loader. Prism will resolve the components itself.
    loader = next((r['loader']['version'] for r in rows if r['loader']['stable']), None)
    e.check(loader, 'No hay Fabric estable para la versión seleccionada. Usa Clásico.')
    return mods.safe_id(loader)


def components(c, loader=None):
    base = c['version']
    out = [component('net.minecraft', base, important=True)]
    if c['mode'] == 'fabric':
        e.check(loader, 'Falta Fabric Loader.')
        out.extend([component('net.fabricmc.intermediary', base, dependencyOnly=True), component('net.fabricmc.fabric-loader', loader)])
    elif c['mode'] == 'optifine':
        e.check(base == '1.8.9', 'OptiFine independiente disponible para 1.8.9.')
        out.append(component('optifine.OptiFine', e.OPTIFINE_VERSION, cached=True))
    if e.legacy_hud(c):out.append(component('punch.core',base,cached=True))
    return {'formatVersion': 1, 'components': out}


def config_instance(c, game):
    """Update our keys only; preserve Prism/user's other settings."""
    file = game.parent / 'instance.cfg'
    values = {'InstanceType': 'OneSix', 'name': 'Punch Client - ' + c['version'] + ' (' + c['mode'] + ')', 'iconKey': 'default', 'OverrideMemory': 'true', 'MinMemAlloc': str(min(c['ram'] * 1024, 512)), 'MaxMemAlloc': str(c['ram'] * 1024), 'OverrideWindow': 'true', 'LaunchMaximized': 'false', 'MinecraftWinWidth': str(c['width']), 'MinecraftWinHeight': str(c['height']), 'OverrideMiscellaneous':'true', 'CloseAfterLaunch':'true', 'QuitAfterGameStop':'true', 'OverrideConsole':'true', 'ShowConsole':'false', 'AutoCloseConsole':'true', 'ShowConsoleOnError':'true'}
    lines = file.read_text('utf-8-sig').splitlines() if file.is_file() else []
    updated, seen = [], set()
    for line in lines:
        k, sep, _ = line.partition('=')
        if sep and k in values:
            if k not in seen: updated.append(k + '=' + values[k]); seen.add(k)
        else: updated.append(line)
    updated += [k + '=' + v for k, v in values.items() if k not in seen]
    tmp = file.with_suffix('.punch-tmp')
    tmp.write_text('\n'.join(updated) + '\n', 'utf-8')
    tmp.replace(file)


def shared_game(c,report):
    """Stage a one-time copy of existing game data; never delete the original."""
    dest=e.prism_instance(c)
    if e.read(dest/'punch-shared.json',{}).get('schema')==1 and (dest/'.minecraft').is_dir():
        return dest/'.minecraft'
    e.check(not dest.exists(),'Ya existe una instancia compartida sin registro. Se conservó para evitar pérdida de datos.')
    source=e.instance(c)
    dest.parent.mkdir(parents=True,exist_ok=True)
    report('Preparando una copia de seguridad del perfil para ambos modos')
    with tempfile.TemporaryDirectory(prefix='punch-transfer-',dir=dest.parent) as tmp:
        stage=Path(tmp)/'instance'
        stage.mkdir()
        shutil.copytree(source,stage/'.minecraft',symlinks=True)
        e.write(stage/'punch-shared.json',{'schema':1})
        stage.rename(dest)
    return dest/'.minecraft'

def ready(c):
    root=e.prism_instance(c)
    game=root/'.minecraft'
    receipt=e.read(root/'punch-prism.json',{})
    return bool(e.read(root/'punch-shared.json',{}).get('schema')==1 and
                (root/'mmc-pack.json').is_file() and (root/'instance.cfg').is_file() and
                receipt.get('modules')==c['modules'] and (c['mode']!='optifine' or (e.optifine_file(c).is_file() and receipt.get('optifine')==e.optifine_hash(c) and (root/'patches'/'optifine.OptiFine.json').is_file())) and (not e.hud_supported(c) or
                (e.core_intact(c) and receipt.get('hud')==e.hud_revision(c) and (not e.legacy_hud(c) or ((root/'patches'/'punch.core.json').is_file() and (root/'libraries'/e.hud_jar(c).name).is_file())))) and
                receipt.get('ledger')==e.read(game/'.punch-mods.json',{}))

def prepare(c, report):
    e.check(c['provider'] == 'prism', 'Selecciona Microsoft con Prism.')
    assert_closed()
    base, game = c['version'], shared_game(c,report)
    report('Preparando perfil premium de Punch')
    versions = e.read(e.HOME / 'catalog.json', [])
    if base not in versions: versions = e.catalog()
    e.check(base in versions, 'Versión no disponible en el catálogo oficial.')
    loader = fabric_loader(base) if c['mode'] == 'fabric' else None
    pack = components(c, loader)
    if c['mode']=='optifine':
        src=e.optifine_file(c)
        e.check(src.is_file(),'Importa primero OptiFine HD U M5 desde Mods.')
        lib=game.parent/'libraries'/e.OPTIFINE_NAME
        lib.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,lib)
        e.write(game.parent/'patches'/'optifine.OptiFine.json',{
            'formatVersion':1,'uid':'optifine.OptiFine','fileId':'optifine.OptiFine',
            'name':'OptiFine','version':e.OPTIFINE_VERSION,
            'requires':[{'uid':'net.minecraft','equals':'1.8.9'}],
            '+libraries':[*e.OPTIFINE_LIBRARIES,{'name':e.OPTIFINE_COORD,'MMC-hint':'local','MMC-filename':e.OPTIFINE_NAME}],
            '+tweakers':['optifine.OptiFineTweaker'],'mainClass':'net.minecraft.launchwrapper.Launch'
        })
    if c['mode'] == 'fabric':
        projects = [p for key in c['modules'] for p in mods.MODULES[key][1]]
        wanted = mods.resolve_mods(base, 'fabric', projects, report) if projects else {}
        mods.sync_mods(game, wanted, report)
    else:
        mods.sync_mods(game, {}, report)
    if e.hud_supported(c):
        e.install_core(c,report)
        if e.legacy_hud(c):
            lib=game.parent/'libraries'/e.hud_jar(c).name
            lib.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(e.hud_jar(c),lib)
            requires=[{'uid':'net.minecraft','equals':base}]
            if c['mode']=='optifine':requires.append({'uid':'optifine.OptiFine','equals':e.OPTIFINE_VERSION})
            e.write(game.parent/'patches'/'punch.core.json',{
                'formatVersion':1,'uid':'punch.core','fileId':'punch.core','name':'Punch Core',
                'version':base,'requires':requires,
                '+libraries':[*e.OPTIFINE_LIBRARIES,{'name':e.core_coordinate(c),'MMC-hint':'local','MMC-filename':lib.name}],
                '+tweakers':['punch.bootstrap.PunchTweaker'],'mainClass':'net.minecraft.launchwrapper.Launch'
            })
    if c['mode']=='fabric': e.compatibility(c, report)
    mods.options(game, c['preset'], base)
    e.write(game.parent / 'mmc-pack.json', pack)
    config_instance(c, game)
    # The separate direct launch receipt still represents its own installed libraries.
    old=e.read(game/'.punch.json',{})
    if old and old.get('modules')!=c['modules']:
        old['modules']=None
        e.write(game/'.punch.json',old)
    e.write(game.parent/'punch-prism.json',{'modules':c['modules'],'ledger':e.read(game/'.punch-mods.json',{}),'hud':e.hud_revision(c),'optifine':e.optifine_hash(c) if c['mode']=='optifine' else ''})
    return game


def show_progress():
    _show_progress.set()

def play(c, report):
    global _proc,_quiet_active
    exe = ensure(report)
    assert_closed()
    game = e.instance(c) if ready(c) else prepare(c, report)
    config_instance(c, game)
    mods.options(game, c['preset'], c['version'])
    if e.modern_hud(c):
        available = e.read(game / '.punch-compat.json', {})
        e.write(game / 'config' / 'punch-modules.json', {'modules': c['modules'], 'available': [k for k, v in available.items() if v == 'available']})
        (game / 'config' / 'punch-module-request.json').unlink(missing_ok=True)
    report('Preparando Minecraft · espera mientras se descargan los archivos')
    # No --offline, credential flags, account-file reads or ownership bypass.
    _show_progress.clear()
    _proc = subprocess.Popen(command(exe, game.parent.name,c["premium_name"]), cwd=exe.parent)
    _quiet_active=True
    from companion import start
    panel=start(c,game,_proc.pid,not e.hud_supported(c))
    monitor=None;probe=None;last_progress=object();last_dialog=time.monotonic();probe_failed=False
    try:
        try:monitor=progress_window.windows_monitor(_proc.pid)
        except Exception:pass # The game must remain usable even if Win32 monitoring fails.
        while _proc.poll() is None:
            if monitor:
                try:
                    monitor.tick(_show_progress.is_set())
                    now=time.monotonic()
                    if monitor.progress_handle is not None:
                        last_dialog=now
                        if not probe and not probe_failed:
                            try:probe=progress_probe.Probe(_proc.pid)
                            except Exception:probe_failed=True
                    elif probe and now-last_dialog>10:
                        probe.close();probe=None
                    value=probe.tick(monitor.progress_handle) if probe else None
                    if value!=last_progress:
                        last_progress=value
                        if value is None:report("Preparando Minecraft · esperando datos del motor")
                        else:report("Preparando Minecraft · progreso de la tarea",value,100)
                except Exception:
                    try:monitor.tick(True);monitor.close()
                    except Exception:pass
                    monitor=None
            time.sleep(.20 if time.monotonic()-last_dialog<10 else .65)
        code=_proc.wait()
    finally:
        _quiet_active=False
        if panel:panel.terminate();panel.wait()
        if probe:probe.close()
        if monitor:
            try:monitor.tick(True);monitor.close()
            except Exception:pass
    e.check(code == 0, 'El juego terminó con un error. Consulta los registros o vuelve a conectar tu cuenta Microsoft.')

