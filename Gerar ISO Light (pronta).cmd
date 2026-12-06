@echo off
chcp 65001 >nul
title Light Studio - ISO Light (pronta)
rem Gera o Windows Light cru (sem nada deste PC). Feito pela QG.Digital - Felipe Indejejczak
cd /d "%~dp0"
set "LS_SELF=%~f0"
net session >nul 2>&1
if not errorlevel 1 goto :admin
echo Pedindo permissao de administrador... clique em SIM.
powershell -NoProfile -Command "Start-Process -FilePath $env:LS_SELF -Verb RunAs"
exit /b
:admin
echo.
echo   Light Studio - gerando a ISO Light (pronta, crua)
echo   Clique em SIM no aviso de administrador. Leva de 1 a 2 horas.
echo   O andamento fica em trabalho_iso\log_construcao.txt
echo.
if not exist "LightStudio\build_exe.ok" call "LightStudio\build_exe.bat"
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
"LightStudio\.venv\Scripts\python.exe" "LightStudio\main.py" --construir "iso_final\pronta.json"
if not errorlevel 1 explorer /select,"%~dp0saida\LightWindows_Light.iso"
echo.
pause
