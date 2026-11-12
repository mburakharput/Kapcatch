@echo off
setlocal
chcp 65001 >nul
title Kapcatch 0.4 - Baslat

rem Always run relative to this .bat file, even when launched by double-click.
cd /d "%~dp0"
if errorlevel 1 (
    echo HATA: Kapcatch klasorune gecilemedi.
    pause
    exit /b 1
)

if not exist "installer\test-windows.ps1" (
    echo HATA: installer\test-windows.ps1 bulunamadi.
    echo Baslat.bat dosyasini Kapcatch proje ana klasorunde calistirin.
    pause
    exit /b 1
)

echo.
echo ===============================================
echo   Kapcatch 0.4 - Windows kaynak modu
echo ===============================================
echo.

if /I "%~1"=="/test" (
    echo Tam kaynak testleri ve ardindan Kapcatch baslatiliyor...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\test-windows.ps1"
) else (
    echo Kapcatch baslatiliyor...
    echo Tam testler icin: Baslat.bat /test
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\test-windows.ps1" -SkipSourceTests -SkipDependencyInstall
)

set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
    echo.
    echo HATA: Kapcatch baslatilamadi. Kod: %RESULT%
    echo Ilk kurulum veya bagimlilik sorunu varsa Baslat.bat /test calistirin.
    pause
)
exit /b %RESULT%
