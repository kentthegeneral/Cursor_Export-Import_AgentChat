# PyInstaller spec for a single .exe (run: pyinstaller build_exe.spec)
# Requires: pip install pyinstaller
# Then: pyinstaller build_exe.spec  -> dist/CursorExport_Import_AgentChat.exe

import os
spec_dir = os.path.dirname(os.path.abspath(SPEC))

a = Analysis(
    ['run_app.py'],
    pathex=[spec_dir],
    binaries=[],
    datas=[],
    hiddenimports=['cursor_chat_core', 'app_ui'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='CursorExport_Import_AgentChat',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # No console window for GUI app
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
