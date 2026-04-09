@echo off
echo TriCoreTool EXE Builder
echo =======================
echo.

REM Check Python
python --version 2>nul
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.10+ from python.org
    pause
    exit /b 1
)

REM Install dependencies
echo Installing dependencies...
pip install PyQt5 pyinstaller

REM Build exe
echo.
echo Building TriCoreTool.exe...
pyinstaller --onefile --windowed --name TriCoreTool ^
    --hidden-import tricoretool.gui ^
    --hidden-import tricoretool.patch_engine ^
    --hidden-import tricoretool.scanner ^
    --hidden-import tricoretool.identify ^
    --hidden-import tricoretool.variants ^
    --hidden-import tricoretool.checksum_correction ^
    --hidden-import tricoretool.checksum ^
    --hidden-import tricoretool.confirmed_profiles ^
    --hidden-import tricoretool.cal_patches ^
    --hidden-import tricoretool.sgo_unpack ^
    --hidden-import tricoretool.dtc_patches ^
    --hidden-import tricoretool.cli ^
    --hidden-import tricoretool.codewords ^
    --hidden-import tricoretool.swap_patches ^
    --hidden-import tricoretool.immo_patches ^
    --hidden-import tricoretool.a2l_parser ^
    --hidden-import tricoretool.xdf_parser ^
    --hidden-import tricoretool.tricore_decoder ^
    tricoretool/__main__.py

echo.
if exist dist\TriCoreTool.exe (
    echo SUCCESS! EXE at: dist\TriCoreTool.exe
    echo Size: 
    dir dist\TriCoreTool.exe | findstr TriCoreTool
) else (
    echo BUILD FAILED — check output above for errors
)
echo.
pause
