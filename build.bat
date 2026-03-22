@echo off
REM ================================================================
REM  GJ-QEDA Build Script
REM  Builds a standalone Windows application using PyInstaller
REM ================================================================
REM
REM  Usage:
REM    1. Open a terminal (cmd or PowerShell) in the project root
REM    2. Activate your conda environment:
REM         conda activate qeda_env
REM    3. Run this script:
REM         build.bat
REM
REM  Output:
REM    dist\GJ-QEDA\             — One-folder distribution
REM    dist\GJ-QEDA\GJ-QEDA.exe — Main executable
REM ================================================================

echo.
echo ============================================
echo    GJ-QEDA Build System
echo    Quantum Chip Design Automation Platform
echo ============================================
echo.

REM ── Step 0: Check Python ──
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python not found. Please activate your conda environment first.
    echo         conda activate qeda_env
    pause
    exit /b 1
)
echo [OK] Python found.

REM ── Step 1: Ensure PyInstaller is installed ──
echo.
echo [1/5] Checking PyInstaller...
pip show pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo      Installing PyInstaller...
    pip install pyinstaller
    if %ERRORLEVEL% neq 0 (
        echo [ERROR] Failed to install PyInstaller.
        pause
        exit /b 1
    )
)
echo      PyInstaller is ready.

REM ── Step 2: Clean previous build ──
echo.
echo [2/5] Cleaning previous build artifacts...
if exist "build" rmdir /s /q "build"
if exist "dist\GJ-QEDA" rmdir /s /q "dist\GJ-QEDA"
echo      Clean.

REM ── Step 3: Run PyInstaller ──
echo.
echo [3/5] Building GJ-QEDA executable...
echo      This may take several minutes...
echo.
pyinstaller gj_qeda.spec --noconfirm
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] PyInstaller build failed. Check the output above for details.
    pause
    exit /b 1
)

REM ── Step 4: Copy missing runtime DLLs ──
echo.
echo [4/5] Copying runtime DLLs...

REM Detect conda environment Library\bin path
for /f "delims=" %%i in ('python -c "import sys; import os; print(os.path.join(os.path.dirname(sys.executable), 'Library', 'bin'))"') do set CONDA_BIN=%%i

if exist "%CONDA_BIN%" (
    REM ffi.dll (critical for _ctypes)
    if exist "%CONDA_BIN%\ffi.dll" (
        copy /Y "%CONDA_BIN%\ffi.dll" "dist\GJ-QEDA\_internal\" >nul 2>&1
        echo      Copied ffi.dll [critical]
    )

    REM Image/DB DLLs
    for %%D in (sqlite3.dll freetype.dll jpeg8.dll tiff.dll openjp2.dll libwebp.dll libwebpmux.dll libwebpdemux.dll qhull_r.dll zlib.dll) do (
        if exist "%CONDA_BIN%\%%D" (
            copy /Y "%CONDA_BIN%\%%D" "dist\GJ-QEDA\" >nul 2>&1
            echo      Copied %%D
        )
    )

    REM Qt5 conda DLLs
    for %%D in (Qt5Core_conda.dll Qt5Gui_conda.dll Qt5Widgets_conda.dll Qt5PrintSupport_conda.dll Qt5Svg_conda.dll Qt5Network_conda.dll Qt5Xml_conda.dll) do (
        if exist "%CONDA_BIN%\%%D" (
            copy /Y "%CONDA_BIN%\%%D" "dist\GJ-QEDA\" >nul 2>&1
            echo      Copied %%D
        )
    )
) else (
    echo      [WARN] Conda Library\bin not found. Some DLLs may be missing.
)
echo      DLLs copied.

REM ── Step 5: Verify output ──
echo.
echo [5/5] Verifying build...
if exist "dist\GJ-QEDA\GJ-QEDA.exe" (
    echo.
    echo ============================================
    echo    BUILD SUCCESSFUL!
    echo ============================================
    echo.
    echo    Output directory:  dist\GJ-QEDA\
    echo    Executable:        dist\GJ-QEDA\GJ-QEDA.exe
    echo.
    echo    To run the application:
    echo      dist\GJ-QEDA\GJ-QEDA.exe
    echo.
    echo    To create a Windows installer, run:
    echo      build_installer.bat
    echo ============================================
) else (
    echo.
    echo [ERROR] Build completed but GJ-QEDA.exe was not found.
    echo         Check the dist\ directory manually.
)

echo.
pause
