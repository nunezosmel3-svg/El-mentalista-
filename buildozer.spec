[app]
title = El Mentalista
package.name = elmentalista
package.domain = org.mentalista
source.dir = .
source.include_exts = py,png,jpg,jpeg,mp3,ogg,wav,json,txt,ttf
source.exclude_dirs = Screenshots,output,__pycache__,.github,bin,.buildozer
source.exclude_patterns = Untitled-1.py,aseprite.jpeg,x.jpeg,c.jpeg,savegame.json
version = 1.0
requirements = python3==3.11.5,hostpython3==3.11.5,pygame
orientation = landscape
fullscreen = 1
android.permissions =
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
