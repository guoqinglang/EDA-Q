@echo off
REM ================================================================
REM  GJ-QEDA Installer Build Script
REM  Creates a Windows installer using Inno Setup
REM ================================================================
REM
REM  Prerequisites:
REM    1. Run build.bat first to create the PyInstaller distribution
REM    2. Install Inno Setup 6 from: https://jrsoftware.org/isinfo.php
REM
REM  Output:
REM    installer_output\GJ-QEDA-Setup-1.0.0.exe
REM ================================================================

echo.
echo ============================================
echo    GJ-QEDA Installer Builder
echo ============================================
echo.

REM ── Check PyInstaller output exists ──
if not exist "dist\GJ-QEDA\GJ-QEDA.exe" (
    echo [ERROR] dist\GJ-QEDA\GJ-QEDA.exe not found.
    echo         Please run build.bat first to build the application.
    pause
    exit /b 1
)
echo [OK] PyInstaller distribution found.

REM ── Find Inno Setup ──
set "ISCC="

REM Try common installation paths
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
)
if exist "C:\Program Files\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
)

if "%ISCC%"=="" (
    echo.
    echo [ERROR] Inno Setup 6 not found.
    echo         Please install from: https://jrsoftware.org/isinfo.php
    echo         Or open installer.iss directly in the Inno Setup Compiler.
    pause
    exit /b 1
)
echo [OK] Inno Setup found: %ISCC%

REM ── Create output directory ──
if not exist "installer_output" mkdir "installer_output"

REM ── Build installer ──
echo.
echo Building installer...
echo.
"%ISCC%" installer.iss
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Installer build failed.
    pause
    exit /b 1
)

echo.
echo ============================================
echo    INSTALLER BUILD SUCCESSFUL!
echo ============================================
echo.
echo    Installer: installer_output\GJ-QEDA-Setup-1.0.0.exe
echo.
echo    Distribute this file to end users.
echo ============================================
echo.
pause
