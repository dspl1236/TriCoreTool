# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the TriCoreTool Windows exes.

Builds two files:
  TriCoreTool.exe      desktop app (windowed, no console output)
  TriCoreTool-cli.exe  command line (console; no PyQt, so much smaller)
"""

HIDDEN = [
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
        'tricoretool.cli',
        'tricoretool.codewords',
        'tricoretool.tricore_decoder',
        'tricoretool.frf_extract',
        'tricoretool.fr_database',
        'tricoretool.swap_profiles',
        'tricoretool.a2l_parser',
        'tricoretool.xdf_parser',
        'tricoretool.immo_patches',
        'tricoretool.swap_patches',
        'tricoretool.standalone_presets',
        'tricoretool.preset_engine',
]

a = Analysis(
    ['tricoretool/__main__.py'],
    pathex=['.'],
    binaries=[],
    datas=[('data/frf.key', 'data')],
    hiddenimports=['tricoretool.gui'] + HIDDEN,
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
    icon='assets/icon.ico',
)

# Command-line build: same entry point, console subsystem, GUI left out
# (running it with no arguments prints the help instead of opening the app).
cli = Analysis(
    ['tricoretool/__main__.py'],
    pathex=['.'],
    binaries=[],
    datas=[('data/frf.key', 'data')],
    hiddenimports=HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PyQt5', 'tricoretool.gui'],
    noarchive=False,
)

cli_pyz = PYZ(cli.pure)

cli_exe = EXE(
    cli_pyz,
    cli.scripts,
    cli.binaries,
    cli.datas,
    [],
    name='TriCoreTool-cli',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/icon.ico',
)
