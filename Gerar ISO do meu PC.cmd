@echo off
chcp 65001 >nul
title Light Studio - ISO do meu PC
rem Backup + drivers + programas deste PC. Pra escolher item por item, use o LightStudio Creator.exe
cd /d "%~dp0"
set "LS_SELF=%~f0"
net session >nul 2>&1
if not errorlevel 1 goto :admin
echo Pedindo permissao de administrador... clique em SIM.
powershell -NoProfile -Command "Start-Process -FilePath $env:LS_SELF -Verb RunAs"
exit /b
:admin
if not exist "LightStudio\build_exe.ok" call "LightStudio\build_exe.bat"
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
"LightStudio\.venv\Scripts\python.exe" "LightStudio\main.py" --construir "iso_final\meu_pc_compilador.json"
if not errorlevel 1 explorer /select,"%~dp0saida\LightWindows.iso"
echo.
pause
