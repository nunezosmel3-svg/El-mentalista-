[app]
title = El Mentalista
package.name = elmentalista
package.domain = org.mentalista
source.dir = .
source.include_exts = py,png,jpg,jpeg,mp3,ogg,wav,json,txt,ttf
source.exclude_dirs = Screenshots,__pycache__,.github,bin,.buildozer,respaldo_reemplazados,herramientas
source.exclude_patterns = Untitled-1.py,aseprite.jpeg,x.jpeg,c.jpeg,savegame.json
version = 1.0
icon.filename = %(source.dir)s/elementos/icono_app.png
requirements = python3==3.10.12,hostpython3==3.10.12,pygame
orientation = landscape
fullscreen = 1
android.permissions =
android.api = 33
android.minapi = 26
android.archs = arm64-v8a
android.accept_sdk_license = True
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
