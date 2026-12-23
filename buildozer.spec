[app]

# (str) Title of your application
title = Dead Block 3D

# (str) Package name
package.name = deadblock3d

# (str) Package domain (needed for android/ios packaging)
package.domain = org.bonblon

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,ttf,wav,json

# (list) Source files to exclude (let empty to not exclude anything)
source.exclude_exts = spec,md,pyc

# (list) List of directories to exclude
source.exclude_dirs = tests, bin, .buildozer, .git, scripts, __pycache__

# (str) Application versioning
version = 1.0.0

# (list) Application requirements
# Pure Python stdlib + Kivy for fast, rock-solid Android OpenGL ES 2.0 builds
requirements = python3,kivy

# (str) Presplash of the application
presplash.filename = %(source.dir)s/assets/presplash.png

# (str) Icon of the application
icon.filename = %(source.dir)s/assets/icon.png

# (str) Supported orientation
orientation = landscape

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 1

# (list) Permissions — fully offline single-player game, no network or private data access needed
android.permissions = VIBRATE

# (int) Target Android API
android.api = 35

# (int) Minimum API your APK/AAB will support
android.minapi = 24

# (str) Android NDK directory
android.ndk_path = /opt/android-sdk/ndk/28.2.13676358

# (str) Android SDK directory
android.sdk_path = /opt/android-sdk

# (bool) Accept SDK license automatically
android.accept_sdk_license = True

# (bool) Skip Buildozer legacy tools/bin/sdkmanager auto-update (SDK/NDK already installed)
android.skip_update = True

# (str) Android NDK version
android.ndk = 28c

# (str) Android logcat filters to use
android.logcat_filters = *:S python:D

# (list) The Android archs to build for
android.archs = arm64-v8a

# (bool) Enable AndroidX support
android.enable_androidx = True

# (bool) Allow backup
android.allow_backup = True

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug)
log_level = 2

# (int) Display warning if buildozer is run as root
warn_on_root = 0
