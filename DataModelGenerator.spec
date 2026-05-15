# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:\\Users\\joao.wenginovicz\\Desktop\\ARQUIVOS\\PRICING\\DataModelGenerator\\app.py'],
    pathex=[],
    binaries=[],
    datas=[('C:\\Users\\joao.wenginovicz\\Desktop\\ARQUIVOS\\PRICING\\DataModelGenerator\\generate.py', '.'), ('C:\\Users\\joao.wenginovicz\\Desktop\\ARQUIVOS\\PRICING\\DataModelGenerator\\patch_field.py', '.'), ('C:\\Users\\joao.wenginovicz\\Desktop\\ARQUIVOS\\PRICING\\DataModelGenerator\\example_input.json', '.')],
    hiddenimports=[],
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
    name='DataModelGenerator',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
