# PUNCH CLIENT v0.1
Primera versión con la nueva numeración. Launcher original de Minecraft Java para Windows 10/11 de 64 bits. No está afiliado a Mojang, Microsoft, Prism ni a otros clientes.

## Inicio
- **Para jugadores:** abre Punch-Client-Setup.exe (generado en dist) o Punch Client.exe portable. El ejecutable PyInstaller `--onefile` incluye el runtime de Python 3.12 y sus dependencias: el jugador NO instala Python. El instalador es por usuario y no requiere administrador. Los binarios no están firmados; SmartScreen puede mostrar una advertencia. Nunca pidas desactivar Defender.
- **Para desarrollar:** instala Python 3.12 desde python.org y ejecuta INICIAR-PUNCH.bat. Este BAT es solo para desarrollo; no es el método de distribución.
- **Para distribuir:** instala Python 3.12 y NSIS, ejecuta EMPAQUETAR-PUNCH.bat. Compila los EXE, ejecuta las pruebas y crea SHA256SUMS.txt. Comparte el Setup, no el entorno de desarrollo.

## Cuentas
Punch admite una sesión Microsoft legítima a través de Prism Launcher oficial, descargado y verificado automáticamente. El gestor de cuentas oficial aparece durante la autorización inicial o al gestionar cuentas; luego vuelve a Punch. Offline permite singleplayer y servidores que acepten perfiles locales, para usuarios con Minecraft adquirido. Los tokens quedan bajo la gestión de Prism, nunca se envían al servidor de Punch. La cuenta se cambia desde el selector de Punch. La desinstalación elimina las cuentas de Punch, con opción de conservar mundos o eliminar sus datos por completo. No elimina sesiones del navegador ni otras instalaciones.

## Minecraft y Punch Core
| Versión | Perfil con Punch Mods nativo |
|---|---|
| 1.8.9 | Clásico / OptiFine independiente (sin Forge) |
| 1.12.2 | Clásico (sin Forge) |
| 1.16.5, 1.20.1, 1.21, 1.21.1 | Optimizado (Fabric) |

Punch Core se instala automáticamente en esos perfiles, con un botón **Punch Mods**
en el menú principal y pausa, y acceso mediante Shift derecho. Incluye HUD de FPS,
teclas, CPS estimado, ping, coordenadas, brújula, armadura, pociones, memoria, hora,
sesión, objeto, bioma, scoreboard, waypoint y mira. Editor con arrastre, tamaños,
perfiles PvP/Survival/Minimal, temas, muestras de FPS y presets gráficos. Las opciones
se guardan por perfil. Los mods externos disponibles se eligen en Mods o Add-ons
y se instalan al siguiente arranque. Emotes y skins 3D dependen de mods compatibles.

Para OptiFine, descarga el JAR original HD U M5 desde optifine.net e impórtalo desde
Mods. No redistribuimos Minecraft ni OptiFine. Otros perfiles tienen el panel
complementario Windows en modo ventana, no HUD nativo. Los mundos y recursos existentes
se conservan; las versiones y motores mantienen perfiles independientes.
Los presets gráficos no garantizan FPS. Consulta [la arquitectura de Core](https://github.com/S4TURN0zZ/Punch-Core/blob/main/core/README.md).

## Novedades
Portada: imagen recortada como antes. Novedades: imagen completa sin recortar. También puedes pulsar cualquier imagen para abrirla completa. Opcionalmente agrega "image_mode": "contain" a cada anuncio para mostrar la imagen completa incluso en la portada. El valor predeterminado es "cover".
La consulta al canal público se realiza al abrir y cada 30 segundos (sujeta a cachés de GitHub y conexión); no requiere pulsar refrescar. Edición: https://github.com/S4TURN0zZ/Punch-Content/tree/main/PUNCH-LAUNCHER/content — modifica manifest.json y sube los PNG referenciados. Cada noticia usa title, category, description, image e image_mode opcional. No publiques secretos. 

## Pruebas y límites
Pruebas Python: python -m unittest discover -p "test*.py". Verificación de JS: node --check ui/app.js (opcional). Los seis módulos compilan contra las clases oficiales remapeadas de cada versión. Las pruebas de perfiles OptiFine utilizan un JAR de prueba estructural; no sustituyen una sesión real de Minecraft. Se necesita confirmar la carga en Windows con el JAR real y una cuenta Microsoft antes de distribuir ampliamente. El panel complementario necesita una prueba interactiva en Windows con distintas versiones, escalas y modo ventana. Los binarios no tienen firma Authenticode ni análisis antivirus independiente.

## Código y seguridad
Consulta PRIVACY.md. El instalador solo instala Punch en LocalAppData; no cambia la configuración de seguridad de Windows. El motor Prism portable oficial se obtiene de https://github.com/PrismLauncher/PrismLauncher (GPL-3.0-or-later). Las fuentes vigentes del menú nativo están en Punch-Core/core; ingame conserva los adaptadores anteriores como referencia para migración. Los JAR nativos tienen comprobación SHA-256.

## Punch Platform v0.1 — Website and Mode Configs
The Punch Account tab is distinct from the original offline/Microsoft game
login. Enter the official HTTPS origin of the self-hosted website, save,
and connect using the browser pairing code. On Windows, the revocable
Punch device token is encrypted by DPAPI for the current user; the
Minecraft session is not sent to the website. For distribution, set
`"website": "https://YOUR_DOMAIN"` in channel.json before running
EMPAQUETAR-PUNCH.bat. The news channel polls the website automatically
every 30 seconds, otherwise it uses the original public GitHub channel.
The website's admin panel manages news, hero, subscriptions, catalog and
release metadata. Membership and cosmetic ownership are server-owned.

Mode Configs can create, apply, capture, edit, duplicate, export and import
profiles. Each stores version, engine, RAM/window resolution, supported
graphics overrides, HUD settings, preset and mod selection; no credentials
or worlds. Profiles save local HUD/graphics changes after gameplay. Applying
a profile with an incompatible module omits known unavailable modules.
Core was compiled for 1.8.9 (Vanilla/OptiFine), 1.12.2 (Vanilla), 1.16.5,
1.20.1, 1.21 and 1.21.1 (Fabric); other versions retain the original
companion fallback. Right Shift opens the redesigned native categories
and HUD editor. The default Cosmetics key is C (change to K/O in Settings
if another mod uses it). The cosmetics panel reads the last verified
account snapshot, and equips/unequips via the launcher after game exit.
Actual custom 3D model and cross-player rendering are **not included**.
No paid entitlement grants a Minecraft Java license. The full official
vanilla options remain accessible; performance profiles apply real
settings and compatible mods on next launch. No FPS improvement is guaranteed.


## Runtime y cierre de procesos — revisión
El EXE generado por PyInstaller `--onefile` lleva el intérprete Python y las bibliotecas necesarias dentro del paquete; no instala Python globalmente ni requiere que el jugador lo tenga instalado. Al cerrar la ventana de Punch, la UI envía una solicitud local autenticada de cierre (`pagehide`, `keepalive`). Si el navegador cierra sin entregar ese evento, el servidor local termina por inactividad tras 12 segundos, siempre que no haya una tarea de instalación/lanzamiento en curso. El proceso de Minecraft/Prism y el panel auxiliar se mantienen durante la sesión de juego y se limpian cuando termina el juego.

No se desactiva Windows Defender ni SmartScreen. Para reducir alertas de reputación, firma Authenticode el instalador y el EXE con un certificado legítimo de firma de código, publica SHA-256 y analiza cada build. La firma no garantiza ausencia de detecciones ni elimina inmediatamente todas las advertencias SmartScreen.

## Repositorios oficiales

- Launcher: https://github.com/S4TURN0zZ/Punch-Client
- Core: https://github.com/S4TURN0zZ/Punch-Core
- Noticias: https://github.com/S4TURN0zZ/Punch-Content
- Sumas de verificación: https://github.com/S4TURN0zZ/Punch-Releases

La primera distribución sigue siendo privada para pruebas. El canal de noticias sigue usando la ruta pública PUNCH-LAUNCHER/content/manifest.json del repositorio Punch-Content. La web y el bot se administran por separado. Las compilaciones de prueba se generan en Actions del repositorio privado Punch-Web.

### Punch Social (v0.1)
Connect Punch Account, link your licensed Minecraft identity on the official web and enable Social.
Open Punch Account to send, accept or remove friend requests. Right Shift → Social shows friend
status and toggles client badges. Badges are shown on TAB and existing player labels in the six
supported Core versions. Opt-in and verified Minecraft UUID are checked by the server; offline
accounts can manage friends but do not advertise a verified badge. No server address is sent.

The local player's own Punch badge is rendered independently of account linking or API
availability. Remote badges still require verified presence. Update the launcher and select
the supported profile to replace its bundled Core automatically; worlds are preserved.
