@echo off
rem Light Studio v2 - gera dist\LightStudio\LightStudio.exe e "LightStudio Creator.exe"
rem Feito pela QG.Digital - desenvolvido por Felipe Indejejczak
cd /d "%~dp0"
echo Gerando o Light Studio... (a primeira vez demora uns minutos)
del build_exe.ok 2>nul
echo build %date% %time% > build_exe.log
where py python >> build_exe.log 2>&1
set VOK=0
if exist .venv\Scripts\python.exe (.venv\Scripts\python.exe -c "print(12345)" 2>nul | find "12345" >nul && set VOK=1)
if exist .venv if "%VOK%"=="0" (
  echo venv antigo quebrado, movendo pra _to_delete >> build_exe.log
  if not exist "..\_to_delete" mkdir "..\_to_delete"
  move .venv "..\_to_delete\venv_antigo_%RANDOM%" >> build_exe.log 2>&1
)
if not exist .venv\Scripts\python.exe (
  py -3.13 -m venv .venv >> build_exe.log 2>&1 || py -3.12 -m venv .venv >> build_exe.log 2>&1 || py -3 -m venv .venv >> build_exe.log 2>&1
)
rem Python instalado fora do PATH e sem o "py" (ex.: direto no A:\): tenta os lugares conhecidos
for %%P in ("A:\python.exe" "A:\Python313\python.exe" "A:\Programas\Python313\python.exe" "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" "%ProgramFiles%\Python313\python.exe") do (
  if not exist .venv\Scripts\python.exe if exist %%P %%P -m venv .venv >> build_exe.log 2>&1
)
if not exist .venv\Scripts\python.exe python -m venv .venv >> build_exe.log 2>&1
if not exist .venv\Scripts\python.exe (
  echo.
  echo  ERRO: nao achei o Python 3.13 neste PC.
  echo  Instale o E:\Claude\WindowsCustom\instaladores\python-3.13.17-amd64.exe marcando "Add python.exe to PATH".
  echo  Detalhes em LightStudio\build_exe.log
  echo ERRO: sem Python >> build_exe.log
  exit /b 1
)
.venv\Scripts\python -c "import sys;print(sys.version)" >> build_exe.log 2>&1
.venv\Scripts\python -m pip install --disable-pip-version-check -q -r requirements.txt >> build_exe.log 2>&1
if exist dist\LightStudio rd /s /q dist\LightStudio
set "VIS="
if exist "..\iso_final\payload_base\visual\spwizimg.dll" set VIS=--add-data "..\iso_final\payload_base\visual;visual"
rem versão pública (release no GitHub): leva as artes, mas NUNCA o spwizimg.dll (arquivo da Microsoft)
if "%LS_PUBLICO%"=="1" if exist "..\iso_final\payload_base\visual" (
  if exist build\visual_publico rd /s /q build\visual_publico
  robocopy "..\iso_final\payload_base\visual" build\visual_publico /E /XF spwizimg.dll /NFL /NDL /NJH /NJS >nul
  set VIS=--add-data "build\visual_publico;visual"
)
.venv\Scripts\pyinstaller --noconfirm --clean --windowed --uac-admin --hidden-import pycdlib --collect-submodules pycdlib --hidden-import certifi --collect-data certifi --name LightStudio --icon ui\assets\lightstudio.ico --add-data "ui;ui" --add-data "dados;dados" --add-data "engine;engine" %VIS% main.py >> build_exe.log 2>&1
if exist dist\LightStudio\LightStudio.exe copy /y dist\LightStudio\LightStudio.exe "dist\LightStudio\LightStudio Creator.exe" >> build_exe.log 2>&1
if exist "dist\LightStudio\LightStudio Creator.exe" (echo ok> build_exe.ok & echo Pronto: dist\LightStudio) else (echo Deu erro, veja build_exe.log)
