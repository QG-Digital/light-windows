@echo off
rem Light Studio - gera o LightStudio.exe (pasta dist\LightStudio)
rem Desenvolvido por Felipe Indejejczak
cd /d "%~dp0"
echo Gerando o Light Studio... (a primeira vez demora uns minutos)
del build_exe.ok 2>nul
(
if not exist .venv py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --disable-pip-version-check -q -r requirements.txt
.venv\Scripts\pyinstaller --noconfirm --clean --windowed --uac-admin --name LightStudio --icon ui\assets\lightstudio.ico --add-data "ui;ui" --add-data "dados;dados" --add-data "engine;engine" main.py
) > build_exe.log 2>&1
if exist dist\LightStudio\LightStudio.exe (echo ok > build_exe.ok & echo Pronto: dist\LightStudio\LightStudio.exe) else (echo Deu erro, veja build_exe.log & pause)
