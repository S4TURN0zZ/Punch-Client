"use strict";
const $=id=>document.getElementById(id), page=$("page");
const key=location.hash.slice(1)||sessionStorage.punchKey;
if(key)sessionStorage.punchKey=key;
// Closing the Punch window asks the local launcher process to shut down.
// keepalive lets the request finish while Edge/WebView is closing.
let punchExitRequested=false;
window.addEventListener("pagehide",()=>{
 if(punchExitRequested||!key)return;
 punchExitRequested=true;
 try{fetch("/exit",{method:"POST",headers:{"X-PUNCH":key,"Content-Type":"application/json"},body:"{}",keepalive:true,credentials:"same-origin"}).catch(()=>{});}catch{}
});
history.replaceState({},"","/");
let S,tab="Inicio",timer,requesting=false,rev=-1,contentRev=0,lastTab="";
const paths={
 Inicio:"M3 10 12 3 21 10V21H15V14H9V21H3Z",
 Versiones:"M3 6 12 2 21 6 12 10Z M3 11l9 4 9-4 M3 16l9 4 9-4",
 Mods:"M8 2h8v5h5v8h-5v7H8v-7H3V7h5Z",
 Shaders:"M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2 M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z",
 Cosméticos:"M8 3 2 6l2 6 3-1v10h10V11l3 1 2-6-6-3a4 4 0 0 1-8 0Z",
 Novedades:"M3 4h18v16H3Z M7 8h10 M7 12h10 M7 16h6",
 Cuenta:"M8 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M4 21a8 7 0 0 1 16 0Z",
 Ajustes:"M3 7h4m4 0h10M3 17h10m4 0h4M7 5h4v4H7Z M13 15h4v4h-4Z",
 play:"M7 4 20 12 7 20Z",folder:"M3 5h7l3 3h8v12H3Z",
 arrow:"M5 12h14m-6-6 6 6-6 6",down:"M6 9l6 6 6-6",
 up:"M6 15l6-6 6 6",
 refresh:"M20 7a9 9 0 1 0 1 7 M20 2v6h-6",
 check:"m4 12 5 5L20 6",zap:"m13 2-9 12h7l-1 8 10-13h-7Z",
 zoom:"M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14 M15 15l6 6 M7 10h6 M10 7v6",
 hud:"M3 4h18v16H3Z M7 14v3 M12 10v7 M17 7v10",
 server:"M3 3h18v8H3Z M3 13h18v8H3Z M6 7h.1 M6 17h.1",
 lock:"M5 10h14v11H5Z M8 10V6a4 4 0 0 1 8 0v4"};
const kit={Inicio:"home",Versiones:"versions",Cosméticos:"cosmetics",Servidores:"servers",Novedades:"news",Cuenta:"account",Seguridad:"shield",Ajustes:"settings",play:"play",folder:"folder",down:"chevron",up:"chevron",refresh:"refresh",check:"check",server:"servers",lock:"shield"};
const icon=n=>kit[n]?'<span class="kit-icon '+(n==="up"?"rotate-icon":"")+'" style="--glyph:url(/icons/'+kit[n]+'.svg)" aria-hidden="true"></span>':'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[n]+'"/></svg>';
const esc=x=>String(x??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
paths["Punch Account"]=paths.Cuenta;paths["Mode Configs"]=paths.Ajustes;
const tabs=["Inicio","Versiones","Mods","Shaders","Cosméticos","Servidores","Novedades","Cuenta","Punch Account","Mode Configs","Seguridad"];
const navIcons={};
const fav=["1.8.9","1.12.2","1.16.5","1.21","1.21.1"];
const modules=[
 ["performance","Rendimiento","Sodium y Lithium. Optimizaciones compatibles con tu versión.","zap"],
 ["shaders","Shaders","Iris. Compatible con paquetes de shaders externos.","Shaders"],
 ["hud","HUD de información","BetterF3: información del juego más organizada.","hud"],
 ["zoom","Zoom","Zoomify: acercamiento visual configurable.","zoom"],
 ["cosmetics","Skin 3D","3D Skin Layers: volumen en la capa exterior de la skin.","Cosméticos"],
 ["fps_extra","FerriteCore","Reduce el consumo de memoria.","zap"],
 ["entity_culling","Entity Culling","Oculta entidades no visibles para reducir renderizado.","zap"],
 ["dynamic_fps","Dynamic FPS","Reduce consumo cuando Minecraft está en segundo plano.","zap"],
 ["emotes","Emotecraft","Emotes compatibles; visibles para otros con el mod.","Cosméticos"],
 ["menu","Mod Menu","Configuración de mods compatibles dentro del juego.","Ajustes"]];
const btn=(a,t,cls="outline",v="")=>'<button class="'+cls+'" data-act="'+a+'" data-val="'+esc(v)+'">'+t+'</button>';
const navbtn=(n,t,cls="ghost")=>'<button class="'+cls+'" data-tab="'+n+'">'+t+'</button>';
const img=n=>"/content/"+encodeURIComponent(n)+"?v="+contentRev;
function notice(t,error=false){
 const el=$("notice");el.hidden=false;el.classList.toggle("notice-error",error);
 el.innerHTML='<span class="notice-glyph">'+icon(error?"lock":"check")+'</span><div><b>'+(error?"No se completó la operación":"Punch Client")+'</b><p>'+esc(t)+'</p></div><button data-act="dismiss-notice" aria-label="Cerrar">×</button>';
 clearTimeout(timer);timer=setTimeout(()=>el.hidden=true,error?9500:4500)
}
function errorDialog(t){
 const d=$("message-dialog");d.innerHTML='<div class="message-heading"><span class="message-symbol">'+icon("lock")+'</span><div><h2>No se pudo completar</h2><p>'+esc(t)+'</p></div></div><div class="message-actions">'+btn("close-message","Entendido","primary")+'</div>';if(!d.open)d.showModal();
}
async function api(a,body={},headers={}){
 const res=await fetch("/"+a,{method:"POST",headers:{"X-PUNCH":key,...headers},body:a==="upload"?body:JSON.stringify(body)});
 if(!res.ok)throw Error("No se pudo conectar. Vuelve a abrir PUNCH CLIENT.");
 const j=await res.json();if(j.error&&a!=="poll")throw Error(j.error);return j
}
async function update(a="state",body={},headers={}){
 if(requesting)return false;
 requesting=true;
 try{S=await api(a,body,headers);rev=S.job.rev;contentRev=S.content_rev;render();renderDevice();return true}
 catch(e){errorDialog(e.message);return false}finally{requesting=false}
}
function title(a,b="",right=""){return '<div class="page-title"><div><h1>'+a+'</h1>'+(b?'<p>'+b+'</p>':'')+'</div>'+right+'</div>'}
function field(k,t,type="text"){return '<label class="form-field">'+t+'<input name="'+k+'" type="'+type+'" value="'+esc(S.cfg[k])+'" '+(type==="number"?'min="1"':'')+'></label>'}
const modeName=c=>c.mode==="optifine"?"OptiFine · Independiente":c.mode==="fabric"?"Optimizado · Fabric":"Clásico · Vanilla";
const currentName=()=>S.premium?(S.account||S.cfg.premium_name||"Minecraft Premium"):S.cfg.name||"Sin cuenta";
function newsCards(list,full=false){return '<div class="news-grid '+(full?"news-full":"")+'">'+list.map(n=>{const center=n.image_center||n.image,complete=n.image_full||n.image;return '<article class="news-card '+(full?"image-complete":"")+'"><button class="news-image" data-act="news-image" data-val="'+esc(complete)+'" aria-label="Ver imagen completa"><img src="'+img(full?complete:center)+'" alt="'+esc(n.title)+'"></button><div class="news-copy"><span class="kicker">'+esc(n.category)+'</span><h3>'+esc(n.title)+'</h3><p>'+esc(n.description)+'</p></div></article>'}).join("")+'</div>'}
function launchBtn(cls="primary"){return btn("play",icon("play")+(S.ready?"JUGAR":"INSTALAR Y JUGAR"),cls)}
function renderDock(){
 const j=S.job,init=S.engine_init||{},preparing=init.busy&&(!j.busy||j.status==="Preparando…"),shown=preparing?init:j,busy=j.busy,loading=busy||preparing,known=Boolean(shown.progress_known),percent=Math.max(0,Math.min(100,shown.progress||0)),desc=loading||j.error?shown.status:(!S.prism_installed&&init.error?"Motor premium pendiente · reintentar en Cuenta":(S.ready?"Perfil preparado":"Primera instalación requerida"));
 const dock=$("dock"),stamp=[S.cfg.version,modeName(S.cfg),busy,loading,S.ready,j.engine_active].join("|");
 if(dock.dataset.layout!==stamp){
 dock.dataset.layout=stamp;
 dock.innerHTML='<div class="dock-info"><span class="mini-icon '+(loading?'busy-glyph':'')+'">'+icon(loading?"refresh":"Versiones")+'</span><div style="min-width:0;flex:1"><b>Java '+esc(S.cfg.version)+' <span style="color:#a6a8ad;font-weight:400">· '+esc(modeName(S.cfg))+'</span></b><div class="dock-progress-copy"><small id="dock-status"></small>'+(loading?'<span id="dock-percent"></span>':'')+'</div>'+(loading?'<div id="dock-track" class="track"><i></i></div>':'')+'</div></div><div class="dock-actions">'+navbtn("Versiones","Versión "+icon("down"),"outline")+navbtn("Mods","Mods "+icon("up"),"outline")+launchBtn()+'</div>';
 }
 $("dock-status").textContent=desc;$("dock-status").className=j.error?"error":"";
 const track=$("dock-track");if(track){track.classList.toggle("indeterminate",!known);track.firstElementChild.style.width=known?percent+"%":"";$("dock-percent").textContent=known?percent+"%":"";track.setAttribute("role","progressbar");track.setAttribute("aria-label","Progreso de la tarea");if(known)track.setAttribute("aria-valuenow",String(percent));else track.removeAttribute("aria-valuenow")}
 document.querySelectorAll('[data-act="play"],[data-act="install"]').forEach(x=>x.disabled=busy)
}
function moduleCard(m){const [key,name,desc,symbol]=m;const on=S.cfg.modules.includes(key),availability=S.compat?.[key];return '<article class="module"><div class="module-icon">'+icon(symbol)+'</div><div class="module-content"><h3>'+name+'</h3><p>'+desc+'</p><small class="compat">'+(availability==="available"?"Compatible":availability==="unavailable"?"No disponible":"Por comprobar")+'</small></div><button type="button" aria-label="'+esc((on?"Desactivar ":"Activar ")+name)+'" aria-pressed="'+on+'" class="toggle '+(on?"on":"")+'" data-act="module" data-val="'+key+'" '+(S.cfg.mode!=="fabric"||(availability==="unavailable"&&!on)?"disabled":"")+'></button></article>'}
function optifinePanel(){
 if(S.cfg.version!=="1.8.9")return "";
 if(S.cfg.mode!=="optifine")return '<section class="panel optifine"><div><h3>OptiFine 1.8.9</h3><p>Perfil independiente, sin Forge ni Fabric.</p></div>'+btn("mode","Usar OptiFine","primary","optifine")+'</section>';
 return '<section class="panel optifine"><div><h3>OptiFine HD U M5</h3><p>1.8.9 · independiente · shaders y texture packs</p><p class="optifine-status">'+(S.optifine?"JAR importado":"Pendiente de importar")+'</p></div><div class="row">'+(S.optifine?folders("game","Archivos"):btn("optifine-guide","Instalar OptiFine","primary"))+btn("mode","Volver a Vanilla","outline","classic")+'</div></section>'
}
function optifineGuide(){
 const d=$("message-dialog");d.innerHTML='<h2>Instalar OptiFine</h2><p>Descarga el JAR original HD U M5 y selecciónalo aquí. Punch prepara el perfil 1.8.9 sin Forge. No se distribuye OptiFine dentro de Punch.</p><div class="install-steps"><a class="outline" href="https://optifine.net/adloadx?f=OptiFine_1.8.9_HD_U_M5.jar" target="_blank" rel="noopener noreferrer">1. Descargar en OptiFine.net ↗</a>'+btn("zip","2. Seleccionar JAR descargado","primary","optifine")+'</div><div class="message-actions">'+btn("close-message","Cancelar")+'</div>';if(!d.open)d.showModal()
}
const securityRoot="https://github.com/S4TURN0zZ/Punch-Content";
const sourceRoot="https://github.com/S4TURN0zZ/Punch-Client";
function securityPage(){
 return title("Punch Security","Información de la compilación v0.1 y cómo verificarla.")+
 '<section class="panel security-list"><article><div><h3>Código fuente</h3><p>El código fuente del launcher y Punch Core está disponible en repositorios públicos. La compilación v0.1 sigue en pruebas privadas.</p></div><a class="outline" href="'+sourceRoot+'" target="_blank" rel="noopener noreferrer">Launcher ↗</a><a class="outline" href="https://github.com/S4TURN0zZ/Punch-Core" target="_blank" rel="noopener noreferrer">Core ↗</a></article><article><div><h3>Integridad de archivos</h3><p>Compara el SHA-256 del ejecutable con SHA256SUMS.txt de su distribución.</p></div><div class="row">'+btn("verify-file","Calcular SHA-256","primary")+'<a class="outline" href="https://github.com/S4TURN0zZ/Punch-Releases" target="_blank" rel="noopener noreferrer">SHA-256 oficiales ↗</a></div></article><article><div><h3>Análisis antivirus</h3><p>Sin resultado independiente publicado. Los ejecutables sin firma pueden ser bloqueados por Windows.</p></div></article><article><div><h3>Privacidad y datos locales</h3><p>Punch no solicita contraseñas de Microsoft. Las sesiones de Minecraft se administran localmente. El desinstalador elimina sus cuentas guardadas. El panel complementario usa Shift derecho solo mientras el juego está en primer plano.</p></div><a class="outline" href="/privacy" target="_blank" rel="noopener noreferrer">Política ↗</a></article></section>'
}
function folders(k,t){return btn("open",icon("folder")+t,"outline",k)}
function files(k){return S.files[k].length?S.files[k].map(n=>'<div class="file-row"><span>'+esc(n)+'</span>'+(k==="mods"?btn("toggle",n.endsWith(".disabled")?"Activar":"Cambiar","ghost",n):'')+'</div>').join(""):'<div class="empty">No hay archivos importados.</div>'}
function inventoryPanel(){
 const a=S.punch_account||{},p=a.profile||{},inv=p.inventory||{},items=inv.items||[],equipped=inv.equipped||{};
 if(!a.connected)return '<section class="panel"><h3>Punch inventory</h3><p>Connect your Punch Account to sync your cosmetics and subscription.</p>'+navbtn("Punch Account","Connect account","primary")+'</section>';
 return '<section class="panel"><div class="row between"><div><h2>Your inventory</h2><p>Tus cosméticos y modelos. Vista previa 3D interactiva.</p></div>'+btn("punch-open","Browse store","outline","/store")+'</div><div class="inventory-list">'+(items.length?items.map(i=>'<div class="inventory-row"><div><b>'+esc(i.name)+'</b><small>'+esc(i.category)+' · '+esc(i.versions||"Account item")+'</small></div>'+(i.model_available?btn("punch-model","Vista 3D","outline",i.id):"")+btn("punch-equip",equipped[i.category]===i.id?"Unequip":"Equip",equipped[i.category]===i.id?"ghost":"outline",JSON.stringify({product:equipped[i.category]===i.id?"":i.id,slot:i.category}))+'</div>').join(""):'<p>No cosmetics in your inventory yet.</p>')+'</div></section>';
}
function socialPanel(){const a=S.punch_account||{},s=a.social||{},friends=s.friends||[];if(!a.connected)return "";return '<section class="panel"><div class="row between"><div><h2>Punch Social</h2><p>'+esc(s.unavailable?"Social unavailable":s.enabled?"Presence enabled · "+(s.minecraft_linked?"Minecraft linked":"Link Minecraft on the web"):"Private · not sharing presence")+'</p></div>'+btn("social-manage","Friends on web","outline")+'</div><div class="row">'+btn("social-action",s.enabled?"Disable presence":"Enable social",s.enabled?"outline":"primary",s.enabled?"disable":"enable")+btn("social-badges",S.social_badges_hidden?"Show game badges":"Hide game badges","outline")+(s.enabled?btn("social-request","Add friend","outline"):"")+'</div><div class="inventory-list">'+friends.map(f=>'<div class="inventory-row"><div><b>'+esc(f.username)+'</b><small>'+esc(f.status==="friend"?(f.online?"In game":"Offline"):f.status==="incoming"?"Incoming request":"Request sent")+'</small></div>'+(f.status==="incoming"?btn("social-friend","Accept","primary","accept:"+f.id):"")+btn("social-friend","Remove","outline","remove:"+f.id)+'</div>').join("")+'</div></section>'}
function punchPage(){const a=S.punch_account||{},p=a.profile||{},plan=p.plan||{};return title("Punch Account","Your account, membership and inventory. Separate from Minecraft login.")+ '<section class="panel"><div class="row between"><div><h2>'+esc(a.connected?p.username:"Connect your account")+'</h2><p>'+esc(a.status)+'</p></div>'+(a.connected?'<span class="account-plan">'+esc(plan.name||"Free")+'</span>':'')+'</div><div class="row">'+(a.connected?btn("punch-open","Manage account","primary","/account")+btn("punch-disconnect","Sign out","outline"):a.busy?btn("punch-disconnect","Cancel authorization","outline"):btn("punch-connect","Connect in browser","primary"))+btn("punch-open","Membership","outline","/subscriptions")+btn("punch-refresh","Refresh","ghost")+'</div>'+(a.pending?.code?'<div class="pair-code"><small>Enter this code on the website</small><strong>'+esc(a.pending.code)+'</strong>'+btn("punch-open","Open verification","outline","/device")+'</div>':'')+(plan.expires?'<p>Expires: '+esc(new Date(plan.expires*1000).toLocaleString())+'</p>':'')+'</section>'+socialPanel()+inventoryPanel()}
function configPage(){const items=S.mode_configs||[];return title("Mode Configs","Independent profiles for each version and play style.",btn("config-import","Import .punchconfig"))+'<section class="panel"><h2>Create a configuration</h2><form id="config-create-form"><div class="config-fields"><label class="form-field">Name<input name="name" maxlength="60" required placeholder="My PvP profile"></label><label class="form-field">Game mode<input name="game_mode" maxlength="40" required placeholder="PvP / Survival"></label><label class="form-field">Template<select name="template">'+["Custom","Default","Competitive","Performance","Quality"].map(x=>'<option>'+x+'</option>').join("")+'</select></label><label class="form-field">Tags (comma separated)<input name="tags" maxlength="190"></label></div><small>Current version: '+esc(S.cfg.version)+' · '+esc(modeName(S.cfg))+'</small><button type="submit" class="primary">Create configuration</button></form></section><h2>Saved configurations</h2>'+ (items.length?items.map(p=>'<section class="panel config-list"><div class="row between"><div><h3>'+esc(p.name)+(p.id===S.active_mode_config?' <span class="account-plan">Active</span>':'')+'</h3><p>'+esc(p.game_mode)+' · '+esc(p.settings.version)+' · '+esc(modeName(p.settings))+' · '+esc(p.tags.join(", "))+'</p></div>'+btn("config-apply","Apply","primary",p.id)+'</div><div class="row">'+btn("config-capture","Capture current","outline",p.id)+btn("config-edit","Edit","ghost",p.id)+btn("config-duplicate","Duplicate","ghost",p.id)+btn("config-export","Export","ghost",p.id)+btn("config-delete","Delete","ghost",p.id)+'</div><small>HUD, modules, graphics and memory · no accounts or world data</small></section>').join(""):'<section class="panel"><p>No saved configurations.</p></section>')}
function render(){
 if(!S)return;const c=S.cfg,v=c.version,j=S.job,content=S.content;
 const changed=lastTab!==tab;lastTab=tab;
 $("nav").innerHTML=tabs.map(n=>'<button data-tab="'+n+'" title="'+n+'" aria-label="'+n+'" class="navitem '+(tab===n?"active":"")+'">'+(navIcons[n]?'<img class="nav-glyph" src="/icons/'+navIcons[n]+'.svg" alt="">':icon(n))+'<span>'+n+'</span></button>').join("");
 $("versions-top").innerHTML='<div class="version-chips">'+[...new Set([...fav,v])].map(x=>'<button class="vchip '+(x===v?"active":"")+'" data-act="version" data-val="'+esc(x)+'">'+esc(x)+'</button>').join("")+navbtn("Versiones",icon("down"),"vchip")+'</div>';
 $("account-chip").innerHTML='<span class="avatar">'+(S.skin?.head?'<img src="'+esc(S.skin.head)+'" alt="Cabeza de tu skin">':esc(currentName()[0].toUpperCase()))+'</span><span><b>'+esc(currentName())+'</b><small>'+ (S.premium?"Cuenta Microsoft":c.name?"Perfil local":"Seleccionar cuenta")+'</small></span>'+icon("down");
 switch(tab){
 case "Inicio":
 page.innerHTML='<div class="moon-home"><section class="moon-hero"><img class="hero-bg '+(content.hero.image_mode==="contain"?"hero-contain":"")+'" src="'+img(content.hero.image)+'" alt=""><div class="moon-content"><div class="hero-small">PUNCH CLIENT</div><h1>'+esc(content.hero.title)+'</h1><p>'+esc(content.hero.subtitle)+'</p><div class="row">'+navbtn("Mods","Configurar módulos "+icon("arrow"),"outline")+'</div></div><div class="skin-feature"><img class="skin-display" src="'+(S.skin?.body?esc(S.skin.body):'/skin.svg')+'" alt="'+(S.skin?.body?'Tu skin de Minecraft':'Vista de ejemplo')+'"><div class="skin-name">'+esc(currentName())+'<small>'+(S.premium?(S.account?'Perfil Microsoft guardado':'Selecciona tu cuenta Microsoft'):c.name?'Perfil offline · vista de ejemplo':'Vista de ejemplo')+'</small></div></div><div class="moon-news"><div class="section-heading"><h2>Últimas novedades</h2>'+navbtn("Novedades","Ver todas "+icon("arrow"))+'</div>'+newsCards(content.news.slice(0,3))+'</div></section></div>';break;
 case "Servidores":
 page.innerHTML=title("Servidores","Guarda una dirección para jugar con amigos.")+'<section class="panel"><form id="server-form">'+field("server","Dirección del servidor")+'<button class="primary" type="submit">Guardar servidor</button></form>'+(c.server?btn("copy","Copiar IP","outline",c.server):'')+'<p>Entra desde Multijugador de Minecraft. El acceso premium requiere Microsoft; offline funciona únicamente en LAN o servidores que lo permitan.</p></section>';break;
 case "Versiones":
 page.innerHTML=title("Versiones","Elige Minecraft y el modo de juego.",btn("catalog",icon("refresh")+" Actualizar catálogo"))+
 '<section class="panel"><div class="row between"><div><span class="kicker">PERFIL ACTIVO</span><h2 style="margin:5px 0">Minecraft '+esc(v)+'</h2><p>'+esc(modeName(c))+' · '+(S.ready?"Instalado":"Pendiente de instalación")+'</p></div><div class="row">'+btn("install",S.ready?"Verificar y reparar":"Instalar","primary")+folders("game","Archivos")+'</div></div><div class="divider"></div><div class="row"><label class="form-field">Motor<select id="mode"><option value="classic" '+(c.mode==="classic"?"selected":"")+'>Clásico / Punch Legacy</option><option value="fabric" '+(c.mode==="fabric"?"selected":"")+' '+(v==="1.8.9"?"disabled":"")+'>Optimizado (Fabric)</option>'+(v==="1.8.9"?'<option value="optifine" '+(c.mode==="optifine"?"selected":"")+'>OptiFine independiente</option>':"")+'</select></label><label class="form-field">Buscar versión<input id="version-search" placeholder="1.21.1"></label></div><div id="version-list" class="version-list"></div></section><p style="color:var(--muted)">1.8.9 admite OptiFine independiente. Los mods Java modernos requieren un cargador compatible.</p>';versionList("");break;
 case "Mods":
 if(c.mode==="optifine"){page.innerHTML=title("Módulos · "+esc(v),"OptiFine independiente · Punch Core nativo.")+'<div class="message-box">OptiFine sin Forge. Abre Punch Mods desde el menú de Minecraft o con Shift derecho.</div>'+optifinePanel()+'<h2>Archivos instalados</h2><section class="panel">'+files("mods")+'</section>';break;}
 page.innerHTML=title("Módulos · "+esc(v),"Selecciona mods compatibles. Se aplican al próximo inicio.",btn("compat",icon("refresh")+" Comprobar compatibilidad","outline")+folders("mods","Carpeta de mods"))+optifinePanel()+(c.mode==="classic"?'<div class="message-box">Los mods externos necesitan un cargador compatible. '+btn("mode","Usar modo optimizado","ghost",v==="1.8.9"?"optifine":"fabric")+'</div>':'')+
 (S.hud?'<div class="message-box">Punch Core incluido · Abre Punch Mods desde el menú principal, pausa o Shift derecho. Edita el HUD, mira, FPS, waypoints y perfiles.</div>':'<div class="message-box">Shift derecho abre el panel complementario en modo ventana. El HUD nativo está disponible en 1.8.9, 1.12.2, 1.16.5, 1.20.1, 1.21 y 1.21.1 (perfil compatible).</div>')+'<div class="module-grid">'+modules.map(moduleCard).join("")+'</div><h2>Archivos instalados</h2><section class="panel">'+files("mods")+'</section>';break;
 case "Shaders":
 page.innerHTML=title("Shaders y recursos","Personaliza el aspecto de Minecraft.")+
 (c.mode==="optifine"?optifinePanel():c.mode==="classic"?'<div class="message-box">Activa el modo optimizado y el módulo Iris para utilizar shaders.</div>':'<div class="module-grid">'+moduleCard(modules[1])+'</div>')+
 '<h2>Shaderpacks</h2><section class="panel"><div class="row">'+btn("zip","Importar shader ZIP","primary","shaderpacks")+folders("shaderpacks","Abrir carpeta")+'</div><p>Selecciona el shader desde las opciones de vídeo con Iris u OptiFine instalado.</p>'+files("shaderpacks")+'</section><h2>Paquetes de recursos</h2><section class="panel"><div class="row">'+btn("zip","Importar textura ZIP","primary","resourcepacks")+folders("resourcepacks","Abrir carpeta")+'</div>'+files("resourcepacks")+'</section>';break;
 case "Punch Account":page.innerHTML=punchPage();break;
 case "Mode Configs":page.innerHTML=configPage();break;
 case "Cosméticos":
 page.innerHTML=title("Cosméticos","Personalización local y de tu cuenta.",btn("punch-model","Ver personaje","primary",""))+inventoryPanel()+
 '<div class="module-grid">'+modules.filter(m=>["cosmetics","emotes"].includes(m[0])).map(moduleCard).join("")+'</div><section class="panel" style="margin-top:16px"><h3>Skin y capa oficiales</h3><p>Modifica los cosméticos vinculados a tu cuenta Minecraft en el sitio oficial. PUNCH no guarda credenciales ni dispone de una red propia de capas o alas en esta beta.</p><a class="outline" href="https://www.minecraft.net/msaprofile/mygames/editskin" target="_blank" rel="noopener noreferrer">Gestionar skin en Minecraft.net ↗</a></section>';break;
 case "Novedades":
 page.innerHTML=title("Novedades",esc(S.content_status),btn("sync",icon("refresh")+" Actualizar contenido","primary"))+newsCards(content.news,true)+'<div class="panel" style="margin-top:17px"><h3>Canal de contenido</h3><p>'+esc(c.repo||"Sin repositorio configurado")+' · '+esc(c.branch)+'. El manifiesto y las imágenes PNG se descargan desde el repositorio público. Si el repositorio es privado se usa el contenido incluido.</p>'+navbtn("Ajustes","Configurar canal","outline")+'</div>';break;
 case "Cuenta":
 page.innerHTML=title("Cuenta","Selecciona cómo quieres entrar.")+
 '<div class="panel-grid"><section class="panel"><span class="pill gold">MICROSOFT</span><h2>'+(S.premium?(S.account||"Modo premium"):"Cuenta premium")+'</h2><p>Conecta tu cuenta Microsoft. Completa el acceso de Microsoft en la ventana de autorización para volver a Punch.</p><div class="row">'+btn("login",S.premium_profiles?.length?"Gestionar cuentas Microsoft":"Conectar Microsoft","primary")+(S.premium?btn("logout","Cambiar a offline","outline"):"")+'</div>'+engineStatus()+premiumForm()+'<p>Quitar las cuentas guardadas no borra tus mundos ni tu licencia.</p>'+btn("forget-microsoft","Cerrar sesión Microsoft y quitar cuentas","outline")+'</section><section class="panel"><span class="pill">OFFLINE</span><h2>Perfil local</h2><p>Juega singleplayer, LAN o servidores que admitan offline con un nombre válido.</p><form id="local-form">'+field("name","Nombre de jugador")+'<button class="primary" type="submit">Usar perfil local</button></form></section></div><div class="panel" style="margin-top:15px"><h3>'+icon("lock")+' Privacidad</h3><p>Punch muestra el nombre y la skin de las cuentas guardadas sin copiar ni enviar tokens. Las preferencias y mundos permanecen localmente.</p></div>' ;break;
 case "Seguridad":
 page.innerHTML=securityPage();break;
 case "Ajustes":
 page.innerHTML=title("Ajustes","Configuración local del launcher.")+
 '<form id="settings-form"><section class="panel"><h3>Juego</h3><div class="row">'+field("ram","Memoria RAM (GB)","number")+field("width","Ancho (px)","number")+field("height","Alto (px)","number")+'</div><div style="margin-top:13px"><label class="form-field">Gráficos<select name="preset">'+[["unchanged","Conservar ajustes"],["fps","Rendimiento"],["balanced","Equilibrado"],["quality","Calidad"]].map(([k,t])=>'<option value="'+k+'" '+(k===c.preset?"selected":"")+'>'+t+'</option>').join("")+'</select></label></div></section><section class="panel"><h3>Canal de contenido GitHub</h3><div class="row">'+field("repo","Usuario/repositorio público")+field("branch","Rama")+'</div><p>Usa PUNCH-LAUNCHER/content/manifest.json y sus archivos PNG.</p></section><button class="primary" type="submit">Guardar ajustes</button></form><h2>Archivos locales</h2><div class="row">'+folders("game","Perfil de juego")+folders("logs","Registros")+folders("versions","Versiones")+btn("exit","Cerrar Punch","outline")+'</div>';break;
 }if(changed&&page.animate&&!matchMedia("(prefers-reduced-motion: reduce)").matches)page.animate([{opacity:.65,transform:"translateY(7px)"},{opacity:1,transform:"translateY(0)"}],{duration:220,easing:"ease-out"});renderDock();
}
function versionList(query){const node=$("version-list");if(!node)return;const all=[...new Set([...fav,S.cfg.version,...S.versions])];node.innerHTML=all.filter(x=>x.includes(query)).slice(0,60).map(x=>'<button class="version-choice '+(x===S.cfg.version?"active":"")+'" data-act="version" data-val="'+esc(x)+'"><b>'+esc(x)+'</b><small>'+(x===S.cfg.version?"Seleccionado":"Java Edition")+'</small></button>').join("")||'<p>No hay resultados. Actualiza el catálogo.</p>'}
function desiredMode(v){return v==="1.8.9"?"optifine":/^1\.(?:[0-9]|1[0-3])(?:\.|$)/.test(v)?"classic":"fabric"}
function renderDevice(){}
function engineStatus(){
 const i=S.engine_init||{};
 if(i.busy)return '<p class="engine-state">Preparando motor oficial… '+(i.progress_known?esc(i.progress)+"%":"")+'</p>';
 if(S.prism_installed&&!i.error)return '<p class="engine-state">Motor preparado.</p>';
 if(i.error)return '<p class="engine-state">'+esc(i.status)+'</p>'+btn("prepare_engine","Reintentar preparación","outline");
 return '<p class="engine-state">Preparación automática del motor.</p>';
}
function premiumForm(){
 const names=S.premium_profiles||[];
 if(!names.length)return "";
 const selector=names.length?'<label class="form-field">Cuenta Java<select name="premium_name"><option value="">Cuenta predeterminada</option>'+names.map(n=>'<option value="'+esc(n)+'" '+(S.cfg.premium_name===n?'selected':'')+'>'+esc(n)+'</option>').join("")+'</select></label>':field("premium_name","Nombre de perfil Java (opcional)");
 return '<form id="premium-form">'+selector+'<button class="outline" type="submit">Seleccionar perfil premium</button></form>'
}
function accountDialog(){
 const d=$("account-dialog");
 d.innerHTML='<h2>Cuenta</h2><p>Elige cómo quieres jugar.</p><button class="account-option" data-act="login"><b>Cuenta Microsoft</b><small>Conectar o gestionar cuenta Microsoft</small></button>'+premiumForm()+'<form id="local-form">'+field("name","Nombre offline")+'<button class="primary" type="submit">Jugar offline</button></form>'+(S.premium?btn("logout","Cambiar a offline","outline"):'')+btn("close-dialog","Cancelar","outline");
 d.showModal();
}
document.addEventListener("click",async e=>{
 const b=e.target.closest("button");if(!b||!S)return;
 if(b.dataset.tab){tab=b.dataset.tab;render();if(["Inicio","Novedades"].includes(tab))await update();window.scrollTo(0,0);return}
 const a=b.dataset.act,v=b.dataset.val;if(!a)return;
 if(a==="social-request"){const username=prompt("Exact Punch username");if(username)await update("social-action",{action:"request",username});return}
 if(a==="social-action"){if(v==="enable"&&!confirm("Enable discoverability by your Punch username and verified game presence? No server address or chat is shared."))return;await update(a,{action:v});return}
 if(a==="social-friend"){const [action,id]=v.split(":");await update("social-action",{action,id});return}
 if(a==="social-badges"){await update(a,{hide:!S.social_badges_hidden});return}
 if(a==="social-manage"){await update(a);return}
 if(a==="punch-open"){await update(a,{path:v});return}
 if(a==="forget-microsoft"){if(confirm("¿Quitar todas las cuentas Microsoft guardadas únicamente en Punch? No se borrarán partidas ni cuentas de otros launchers."))await update(a,{confirm:true});return}
 if(a==="punch-model"){
  try{let model=v?await api(a,{id:v}):{schema:1,parts:[]};
  if(!v){const inv=S.punch_account.profile?.inventory||{},available=new Set((inv.items||[]).filter(x=>x.model_available).map(x=>x.id));const ids=Object.values(inv.equipped||{}).filter(id=>available.has(id)).slice(0,8);const results=await Promise.allSettled(ids.map(id=>api(a,{id})));model.parts=results.flatMap(r=>r.status==="fulfilled"?r.value.parts||[]:[]).slice(0,96)}
  const d=$("message-dialog");
  d.innerHTML='<div class="model-dialog"><h2>Vestidor Punch</h2><canvas id="model-canvas" width="520" height="390" tabindex="0" aria-label="Visor 3D. Usa las flechas y la rueda para mover el personaje."></canvas><div class="row"><button id="model-left" class="outline">Girar izquierda</button><button id="model-right" class="outline">Girar derecha</button><button id="model-zoom-out" class="outline">−</button><button id="model-zoom-in" class="outline">+</button><button id="model-reset" class="outline">Restablecer</button></div><p>Arrastra para girar, botón derecho para mover y rueda para acercar. Los modelos equipados se sincronizan mientras juegas.</p>'+btn("close-message","Cerrar","primary")+'</div>';d.showModal();
  const viewer=window.PunchModelViewer($("model-canvas"),S.skin,model);
  $("model-left").onclick=()=>viewer.rotate(-.35);$("model-right").onclick=()=>viewer.rotate(.35);$("model-zoom-out").onclick=()=>viewer.zoom(-.15);$("model-zoom-in").onclick=()=>viewer.zoom(.15);$("model-reset").onclick=()=>viewer.reset();
  }catch(e){errorDialog(e.message)}return;
 }
 if(a==="punch-equip"){await update(a,JSON.parse(v));return}
 if(a==="config-edit"){const p=S.mode_configs.find(x=>x.id===v);if(!p)return;const d=$("message-dialog");d.innerHTML='<h2>Edit configuration</h2><form id="config-edit-form"><input type="hidden" name="id" value="'+esc(v)+'"><label class="form-field">Name<input required name="name" maxlength="60" value="'+esc(p.name)+'"></label><label class="form-field">Game mode<input required name="game_mode" maxlength="40" value="'+esc(p.game_mode)+'"></label><label class="form-field">Tags<input name="tags" value="'+esc(p.tags.join(", "))+'"></label><button class="primary" type="submit">Save</button></form>'+btn("close-message","Cancel");d.showModal();return}
 if(a==="config-import"){const f=document.createElement("input");f.type="file";f.accept=".punchconfig,.json";f.onchange=async()=>{try{const file=f.files[0];if(!file)return;if(file.size>131072)throw Error("Configuration too large");await update(a,{profile:JSON.parse(await file.text())})}catch(e){errorDialog(e.message)}};f.click();return}
 if(a==="config-export"){try{const j=await api(a,{id:v});const u=URL.createObjectURL(new Blob([JSON.stringify(j.profile,null,2)],{type:"application/json"}));const link=document.createElement("a");link.href=u;link.download=(j.profile.name.replace(/[^a-zA-Z0-9_-]/g,"_")||"profile")+".punchconfig";link.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}catch(e){errorDialog(e.message)}return}
 if(a==="config-delete"&&!confirm("Delete this configuration?"))return;
 if(["config-apply","config-capture","config-duplicate","config-delete"].includes(a)){await update(a,{id:v});return}
 if(a==="dismiss-notice"){$("notice").hidden=true;return}
 if(a==="close-message"){$("message-dialog").close();return}
 if(a==="news-image"){const d=$("message-dialog");d.innerHTML='<div class="full-news-modal"><img src="'+img(v)+'" alt="Imagen completa"></div><div class="message-actions">'+btn("close-message","Cerrar","primary")+'</div>';d.showModal();return}
 if(a==="optifine-guide"){optifineGuide();return}
 if(a==="exit"){try{await api("exit");document.body.innerHTML='<main class="closed-page"><h2>Punch Client cerrado</h2><p>Ya puedes cerrar esta ventana.</p></main>';S=null}catch(e){errorDialog(e.message)}return}
 if(a==="verify-file"){const f=document.createElement("input");f.type="file";f.accept=".exe,.zip";f.onchange=async()=>{try{const file=f.files[0];if(!file)return;if(file.size>128*1024*1024)throw Error("Selecciona un archivo de distribución de Punch (máximo 128 MiB).");const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",await file.arrayBuffer())),b=>b.toString(16).padStart(2,"0")).join("");const d=$("message-dialog");d.innerHTML='<h2>Huella SHA-256</h2><p>'+esc(file.name)+'</p><input readonly value="'+hash+'" aria-label="SHA-256"><p>Compara este valor con los hashes publicados. El archivo se leyó únicamente en tu equipo.</p><div class="message-actions">'+btn("copy", "Copiar SHA-256","outline",hash)+btn("close-message","Cerrar","primary")+'</div>';d.showModal()}catch(e){errorDialog(e.message)}};f.click();return}
 if(a==="account-dialog"){accountDialog();return}
 if(a==="close-dialog"){$("account-dialog").close();return}
 if(a==="login"){
   if(S.job.busy){notice("Espera a que termine el proceso actual.");return}
   if($("account-dialog").open)$("account-dialog").close();
   await update("login");return
 }
 if(a==="logout"){if(await update("logout")){const d=$("account-dialog");if(d.open)d.close();accountDialog();notice("Modo offline seleccionado")}return}
 if(a==="premium"){if(await update("premium")){const d=$("account-dialog");if(d.open)d.close();notice("Modo premium seleccionado")}return}
 if((a==="play"||a==="install")&&S.cfg.mode==="optifine"&&!S.optifine){optifineGuide();return}
 if(a==="play"&&S.premium&&!S.account){accountDialog();notice("Selecciona o conecta una cuenta Microsoft guardada.");return}
 if(a==="play"&&!S.premium&&!S.cfg.name){accountDialog();notice("Selecciona un perfil antes de jugar.");return}
 if(a==="version"){await update("save",{version:v,mode:desiredMode(v),modules:desiredMode(v)==="fabric"?(S.cfg.modules.length?S.cfg.modules:["performance"]):[]});return}
 if(a==="mode"){await update("save",{mode:v});return}
 if(a==="module"){const list=S.cfg.modules.includes(v)?S.cfg.modules.filter(x=>x!==v):[...S.cfg.modules,v];if(await update("save",{modules:list}))notice("Módulos guardados. Instala para aplicar los cambios.");return}
 if(a==="open"){await update(a,{path:v});return}
 if(a==="toggle"){await update(a,{name:v});return}
 if(a==="copy"){try{await navigator.clipboard.writeText(v);notice("Dirección copiada")}catch{notice(v)}return}
 if(a==="zip"){const f=document.createElement("input");f.type="file";f.accept=v==="optifine"?".jar":".zip";f.onchange=async()=>{const file=f.files[0];if(file&&await update("upload",file,{Filename:encodeURIComponent(file.name),Folder:v})){if($("message-dialog").open)$("message-dialog").close();notice(v==="optifine"?"OptiFine instalado. Inicia Minecraft para aplicarlo.":"Paquete importado")}};f.click();return}
 await update(a)
});
document.addEventListener("change",e=>{if(e.target.id==="mode")update("save",{mode:e.target.value})});
document.addEventListener("input",e=>{if(e.target.id==="version-search")versionList(e.target.value.trim())});
document.addEventListener("submit",async e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
 if(["config-create-form","config-edit-form"].includes(e.target.id)){d.tags=d.tags.split(",").map(x=>x.trim()).filter(Boolean);if(await update(e.target.id==="config-create-form"?"config-create":"config-edit",d)){if($("message-dialog").open)$("message-dialog").close();notice("Configuration saved")}return}
 if(e.target.id==="settings-form"){for(const k of ["ram","width","height"])d[k]=Number(d[k]);if(await update("save",d))notice("Ajustes guardados")}
 if(e.target.id==="premium-form"){if(await update("premium",d)){const modal=$("account-dialog");if(modal.open)modal.close();notice("Perfil premium seleccionado")}}
 if(e.target.id==="local-form"){if(await update("local",d)){if($("account-dialog").open)$("account-dialog").close();tab="Inicio";render();notice("Perfil local seleccionado")}}
 if(e.target.id==="server-form"){if(await update("save",d))notice("Servidor guardado localmente")}
});
update().then(()=>{if(S&&!S.cfg.name&&!S.premium_profiles?.length&&!S.premium)accountDialog();return setInterval(async()=>{if(!S||requesting)return;try{
 requesting=true; let j; try{j=await api("poll")}finally{requesting=false} const initChanged=j.engine_init?.rev!==S.engine_init?.rev;S.job=j;S.engine_init=j.engine_init;if(j.rev!==rev){await update();if(j.error)errorDialog(j.status);else notice(j.status)}else if(j.punch_rev!==S.punch_account?.rev&&["Punch Account","Cosméticos"].includes(tab)&&!document.activeElement?.matches("input,select,textarea")){await update()}else if(initChanged&&!document.activeElement?.matches("input,select,textarea")){await update()}else if(j.profile_rev!==S.profile_rev && !document.activeElement?.matches("input,select,textarea")){await update()}else if(j.content_rev!==S.content_rev || j.content_status!==S.content_status){if(["Inicio","Novedades"].includes(tab))await update();else {renderDock();renderDevice()}}else {renderDock();renderDevice()}
 }catch(e){notice(e.message)}},1500)});
