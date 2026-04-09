# -*- mode: python ; coding: utf-8 -*-
# TriCoreTool PyInstaller spec — single-file Windows exe

import sys
import os

block_cipher = None

a = Analysis(
    ['tricoretool/__main__.py'],
    pathex=['.'],
    binaries=[],
    datas=[],
    hiddenimports=[
        'tricoretool.gui',
        'tricoretool.patch_engine',
        'tricoretool.scanner',
        'tricoretool.identify',
        'tricoretool.variants',
        'tricoretool.checksum_correction',
        'tricoretool.checksum',
        'tricoretool.confirmed_profiles',
        'tricoretool.cal_patches',
        'tricoretool.sgo_unpack',
        'tricoretool.dtc_patches',
        'tricoretool.cli',
        'tricoretool.codewords',
        'tricoretool.swap_patches',
        'tricoretool.immo_patches',
        'tricoretool.a2l_parser',
        'tricoretool.xdf_parser',
        'tricoretool.tricore_decoder',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='TriCoreTool',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # windowed mode (no console)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
