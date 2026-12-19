[app]

# Name shown under the icon on the phone
title = Calculator
package.name = calculator
package.domain = org.example

source.dir = .
source.include_exts = py,png
# test_logic.py only needs pytest, so keep it out of the app
source.exclude_patterns = test_*.py,.github/*,README.md
version = 1.0.0

requirements = python3,kivy==2.3.0

orientation = portrait
fullscreen = 0

icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/icon.png
android.presplash_color = #171a2b

# VIBRATE is used for the tiny buzz when you press a key
android.permissions = VIBRATE

android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 0
