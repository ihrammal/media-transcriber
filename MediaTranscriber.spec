# -*- mode: python ; coding: utf-8 -*-
# Accessible Media Transcriber application (folder build, windowed).
#
#   pyinstaller --noconfirm MediaTranscriber.spec
#
# Entry point: media_transcriber_app.py -- shows the welcome screen, then the
# application itself.  The splash is drawn by the bootloader, so the branded
# screen is on screen while the large payload is prepared; that is why the
# splash is attached to the executable.
#
# The result is a FOLDER build: dist\AccessibleMediaTranscriber\ holds
# AccessibleMediaTranscriber.exe, the _internal folder with Python, Whisper,
# every library and the help folder, plus ffmpeg.exe and models\ copied
# beside it at the end of this file.  installer.iss packs exactly that
# folder, so the two names must stay identical.
#
# Two things are deliberately copied in as plain files and not collected:
# ffmpeg.exe and models\.  Both are large, neither is Python, and a user
# must be able to see and replace them.

import glob
import os
import shutil
import sysconfig

from PyInstaller.utils.hooks import collect_data_files, collect_submodules
from PySide6.QtCore import QLibraryInfo
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

# The release version of the program, written into the properties of the
# executable.  It must match update_checker.APP_VERSION, installer.iss and
# vt_bootstrap.APP_VERSION.
VERSION = (1, 4, 0, 0)
VERSION_INFO = VSVersionInfo(
    ffi=FixedFileInfo(
        filevers=VERSION,
        prodvers=VERSION,
        mask=0x3F,
        flags=0x0,
        OS=0x40004,
        fileType=0x1,
        subtype=0x0,
        date=(0, 0),
    ),
    kids=[
        StringFileInfo(
            kids=[
                StringTable(
                    name="040904B0",
                    kids=[
                        StringStruct("CompanyName", "Iman Rammal"),
                        StringStruct("FileDescription", "Accessible Media Transcriber and Translator"),
                        StringStruct("FileVersion", "1.4.0.0"),
                        StringStruct("InternalName", "AccessibleMediaTranscriber"),
                        StringStruct("LegalCopyright", "Copyright (c) Iman Rammal. Noncommercial use only."),
                        StringStruct("OriginalFilename", "AccessibleMediaTranscriber.exe"),
                        StringStruct("ProductName", "Accessible Media Transcriber"),
                        StringStruct("ProductVersion", "1.4.0.0"),
                    ],
                )
            ]
        ),
        VarFileInfo(kids=[VarStruct(name="Translation", kids=[1033, 1200])]),
    ],
)

# Several runtime packages read their own version through importlib.metadata at
# import time (imageio does it unconditionally).  Without the *.dist-info
# metadata next to them they raise PackageNotFoundError and moviepy dies as soon
# as it is imported, so every installed distribution metadata folder is shipped
# with the executable.
_PURELIB = sysconfig.get_paths()["purelib"]
DIST_INFOS = [
    (path, os.path.basename(path))
    for path in sorted(glob.glob(os.path.join(_PURELIB, "*.dist-info")))
    if "yqt" not in os.path.basename(path).lower()
]

# faster-whisper keeps its speech-activity model as a data file.  Analysis only
# follows imports, so the .onnx would silently vanish and every transcription
# with vad_filter=True would fail on the user's machine while working fine here.
FASTER_WHISPER_DATA = collect_data_files("faster_whisper")
FASTER_WHISPER_MODULES = collect_submodules("faster_whisper")

a = Analysis(
    ['media_transcriber_app.py'],
    pathex=[],
    binaries=[],
    datas=DIST_INFOS
    + [('resources', 'resources')]
    + [('help', 'help')]  # the combined help guide (--add-data "help;help")
    + [(os.path.join(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath), 'qtbase_ar.qm'), 'PySide6/translations')]
    + FASTER_WHISPER_DATA,
    hiddenimports=[
        'vt_setup',
        'vt_bootstrap',
        'vt_i18n',
        'vt_install',
        'vt_render',
        'vt_workers',
        'vt_batch',
        'vt_session',
        # Imported with a plain "import ..." inside functions, so the
        # module graph cannot see them on its own.
        'vt_prefs',
        'vt_api',
        'vt_settings',
        'vt_a11y',
        'vt_secrets',
        'vt_e2e',
        'vt_help',
        'vt_help_pages',
        # Pro edition: licence check, trial, Pro features and their strings.
        'vt_ed25519',
        'vt_license',
        'vt_pro',
        'vt_pro_ui',
        'vt_i18n_pro',
        'help_menu',
        'update_checker',
        'winsound',
        'onnxruntime',
    ] + FASTER_WHISPER_MODULES,
    hookspath=['installer/hooks'],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PyQt6', 'PyQt5'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

# Windows 11 supplies the ICU API used by Qt. A build runtime can contribute
# another icuuc.dll with version-suffixed exports; shipping it shadows
# Windows' copy and prevents QtCore from loading.
a.binaries = [entry for entry in a.binaries if os.path.basename(entry[0]).lower() != 'icuuc.dll']

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AccessibleMediaTranscriber',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['app-icon.ico'],
    version=VERSION_INFO,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='AccessibleMediaTranscriber',
)

# ---------------------------------------------------------------- payload
# Everything below runs after dist\AccessibleMediaTranscriber exists.  The
# installer packs this folder as it is, so what lands here is what the user
# gets, and the running program finds both pieces next to its own executable.
DIST = os.path.abspath(os.path.join(DISTPATH, 'AccessibleMediaTranscriber'))

_ffmpeg_src = os.path.join(SPECPATH, "bin", "ffmpeg.exe")
if not os.path.isfile(_ffmpeg_src):
    # bin\ffmpeg.exe is a local folder and may be absent (it is not kept in
    # the repository).  The imageio-ffmpeg package ships the identical binary,
    # and a frozen build must have a standalone copy beside the executable.
    try:
        import imageio_ffmpeg

        _ffmpeg_src = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        _ffmpeg_src = ""
if _ffmpeg_src and os.path.isfile(_ffmpeg_src):
    shutil.copy2(_ffmpeg_src, os.path.join(DIST, "ffmpeg.exe"))

_models_src = os.path.join(SPECPATH, "models")
for model in ("tiny", "base", "small"):
    for required in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt"):
        if not os.path.isfile(os.path.join(_models_src, model, required)):
            raise RuntimeError("Release requires bundled Whisper " + model + ": " + required)
_models_dst = os.path.join(DIST, "models")
if os.path.isdir(_models_dst):
    shutil.rmtree(_models_dst)
for model in ("tiny", "base", "small"):
    shutil.copytree(os.path.join(_models_src, model), os.path.join(_models_dst, model))
