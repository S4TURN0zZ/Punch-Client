"""Local Windows companion for versions without a native HUD. No injection, hooks or telemetry.
Only observes Right Shift while the Minecraft window of the current launch has focus.
The window is separate from the game renderer, and is intended for windowed play.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

def start(cfg, game, game_pid, enabled):
    if not enabled or os.name != "nt":
        return None
    try:
        payload={"pid":game_pid,"game":str(game),"version":cfg["version"],"mode":cfg["mode"],
                 "preset":cfg["preset"],"modules":cfg["modules"]}
        argv=[sys.executable] if getattr(sys,"frozen",False) else [sys.executable,str(Path(__file__).with_name("main.py"))]
        return subprocess.Popen([*argv,"--companion",json.dumps(payload)],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except OSError:
        return None

def descendants(rows,root):
    found={root}
    while True:
        expanded=found|{pid for pid,parent in rows if parent in found}
        if expanded==found:return found
        found=expanded

def run(payload):
    if os.name!="nt":return 0
    import ctypes as C
    from ctypes import wintypes as W
    import tkinter as tk
    import modpack
    data=json.loads(payload);game=Path(data["game"]);pid=int(data["pid"])
    # Only per-profile local game settings and module requests are read/written.
    cfg=game/"config";cfg.mkdir(parents=True,exist_ok=True)
    user=C.WinDLL("user32",use_last_error=True);kernel=C.WinDLL("kernel32",use_last_error=True)
    class Entry(C.Structure):
        _fields_=[("dwSize",W.DWORD),("cntUsage",W.DWORD),("th32ProcessID",W.DWORD),("th32DefaultHeapID",C.c_size_t),("th32ModuleID",W.DWORD),("cntThreads",W.DWORD),("th32ParentProcessID",W.DWORD),("pcPriClassBase",W.LONG),("dwFlags",W.DWORD),("szExeFile",W.WCHAR*260)]
    kernel.CreateToolhelp32Snapshot.argtypes=[W.DWORD,W.DWORD];kernel.CreateToolhelp32Snapshot.restype=W.HANDLE
    kernel.Process32FirstW.argtypes=[W.HANDLE,C.POINTER(Entry)];kernel.Process32NextW.argtypes=kernel.Process32FirstW.argtypes
    kernel.CloseHandle.argtypes=[W.HANDLE]
    user.GetForegroundWindow.restype=W.HWND
    user.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
    user.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
    user.GetAsyncKeyState.argtypes=[C.c_int];user.GetAsyncKeyState.restype=C.c_short
    user.GetWindowRect.argtypes=[W.HWND,C.POINTER(W.RECT)]
    user.SetForegroundWindow.argtypes=[W.HWND]
    def processes():
        snap=kernel.CreateToolhelp32Snapshot(2,0);rows=[]
        if snap==C.c_void_p(-1).value or not snap:return rows
        try:
            item=Entry();item.dwSize=C.sizeof(item)
            more=kernel.Process32FirstW(snap,C.byref(item))
            while more:
                rows.append((item.th32ProcessID,item.th32ParentProcessID));more=kernel.Process32NextW(snap,C.byref(item))
        finally:kernel.CloseHandle(snap)
        return rows
    def focus():
        hwnd=user.GetForegroundWindow()
        p=W.DWORD();user.GetWindowThreadProcessId(hwnd,C.byref(p))
        buf=C.create_unicode_buffer(128);user.GetClassNameW(hwnd,buf,len(buf))
        return hwnd,p.value,buf.value
    try:available=json.loads((game/".punch-compat.json").read_text("utf-8"))
    except (OSError,ValueError):available={}
    root=tk.Tk();root.withdraw();root.title("Punch Client · Módulos");root.geometry("460x475")
    root.resizable(False,False);root.configure(bg="#16181e");root.attributes("-topmost",True)
    root.protocol("WM_DELETE_WINDOW",lambda:hide())
    root.bind("<Escape>",lambda _:hide())
    preset=tk.StringVar(value=data["preset"]);selected={k:tk.BooleanVar(value=k in data["modules"]) for k in modpack.MODULES}
    fg="#f1f1f5"; muted="#a0a4ae"
    def label(t,size=10,color=fg):
        return tk.Label(root,text=t,bg="#16181e",fg=color,font=("Segoe UI",size),anchor="w")
    label("PUNCH CLIENT",18).pack(fill="x",padx=22,pady=(17,0))
    label("Minecraft "+data["version"]+"  ·  Panel complementario",10,muted).pack(fill="x",padx=22,pady=(2,12))
    label("Rendimiento",12).pack(fill="x",padx=22)
    for k,t in [("fps","FPS"),("balanced","Equilibrado"),("quality","Calidad"),("unchanged","Conservar ajustes")]:
        tk.Radiobutton(root,text=t,variable=preset,value=k,bg="#16181e",fg=fg,selectcolor="#31343d",activebackground="#16181e",activeforeground=fg,font=("Segoe UI",10)).pack(anchor="w",padx=24)
    if data["mode"]=="fabric":
        label("Módulos · disponibles en este perfil",11).pack(fill="x",padx=22,pady=(7,0))
        grid=tk.Frame(root,bg="#16181e");grid.pack(fill="x",padx=22)
        shown=[k for k in selected if available.get(k)=="available"]
        for i,k in enumerate(shown):
            tk.Checkbutton(grid,text=modpack.MODULES[k][0],variable=selected[k],bg="#16181e",fg=fg,selectcolor="#31343d",activebackground="#16181e",activeforeground=fg,font=("Segoe UI",9)).grid(row=i//2,column=i%2,sticky="w")
        if not shown:label("Comprueba compatibilidad desde el launcher.",9,muted).pack(fill="x",padx=22)
    label("Los cambios se aplican al próximo inicio.",9,muted).pack(fill="x",padx=22,pady=(7,5))
    def open_dir(name):
        folder=game/name;folder.mkdir(exist_ok=True);os.startfile(str(folder))
    row=tk.Frame(root,bg="#16181e");row.pack(fill="x",padx=22,pady=6)
    def button(parent,t,command,accent=False):
        return tk.Button(parent,text=t,command=command,bg="#e52c44" if accent else "#2a2d35",fg=fg,activebackground="#414450",activeforeground=fg,relief="flat",font=("Segoe UI",10),padx=8,pady=6)
    button(row,"Texture packs",lambda:open_dir("resourcepacks")).pack(side="left",padx=(0,7))
    button(row,"Shaders",lambda:open_dir("shaderpacks")).pack(side="left")
    status=label("",9,muted)
    def save():
        modpack.write(cfg/"punch-companion-request.json",{"preset":preset.get()})
        if data["mode"]=="fabric":
            modpack.write(cfg/"punch-module-request.json",{"modules":[k for k,v in selected.items() if v.get()]})
        status.config(text="Guardado para el siguiente inicio.")
        hide()
    button(root,"Guardar y volver al juego",save,True).pack(fill="x",padx=22,pady=(9,0))
    status.pack(fill="x",padx=22)
    root.update_idletasks()
    root.geometry("460x"+str(max(475,root.winfo_reqheight()+12)))
    active=False;previous=False;game_window=None;owned={pid};ticks=0
    def hide():
        nonlocal active
        active=False;root.withdraw()
        if game_window:user.SetForegroundWindow(game_window)
    def tick():
        nonlocal active,previous,game_window,owned,ticks
        ticks+=1
        if ticks%10==1:owned=descendants(processes(),pid)
        hwnd,focused,cls=focus()
        is_game=focused in owned and cls.lower() in ("lwjgl","glfw30","glfw")
        ours=focused==os.getpid()
        down=bool(user.GetAsyncKeyState(0xA1)&0x8000) if is_game or (active and ours) else False
        if down and not previous:
            if active:hide()
            elif is_game:
                game_window=hwnd
                rect=W.RECT()
                if user.GetWindowRect(hwnd,C.byref(rect)):
                    x=max(0,rect.left+(rect.right-rect.left-460)//2);y=max(0,rect.top+70)
                    root.geometry("+%d+%d"%(x,y))
                active=True;root.deiconify();root.lift();root.focus_force()
        elif active and not ours and not is_game:
            active=False;root.withdraw()
        previous=down
        root.after(80,tick)
    root.after(100,tick)
    root.mainloop()
    return 0
