# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for TriCoreTool Windows exe."""

a = Analysis(
    ['tricoretool/__main__.py'],
    pathex=['.'],
    binaries=[],
    datas=[],
    hiddenimports=[
        'tricoretool.gui',
        'tricoretool.patch_engine',
        'tricoretool.sgo_unpack',
        'tricoretool.scanner',
        'tricoretool.identify',
        'tricoretool.variants',
        'tricoretool.cal_patches',
        'tricoretool.checksum',
        'tricoretool.checksum_correction',
        'tricoretool.confirmed_profiles',
        'tricoretool.dtc_patches',
        'tricoretool.codewords',
        'tricoretool.tricore_decoder',
        'tricoretool.a2l_parser',
        'tricoretool.xdf_parser',
        'tricoretool.immo_patches',
        'tricoretool.swap_patches',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='TriCoreTool',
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
    icon=None,
)
