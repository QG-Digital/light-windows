@echo off
rem Light Windows - primeiro login: papel de parede animado (Lively, open source, GPL-3.0)
set "LW=C:\LightWindows"
set "LOG=%LW%\primeiro_login.log"
echo inicio %date% %time% > "%LOG%"
echo Instalando o papel de parede animado...
"%LW%\lively\lively_setup.exe" /VERYSILENT /NORESTART /SUPPRESSMSGBOXES /SP- >> "%LOG%" 2>&1
set "LIVELY="
for %%P in ("%LOCALAPPDATA%\Programs\Lively Wallpaper\Lively.exe" "%ProgramFiles%\Lively Wallpaper\Lively.exe" "%ProgramFiles(x86)%\Lively Wallpaper\Lively.exe") do if exist "%%~P" set "LIVELY=%%~P"
if not defined LIVELY for /f "delims=" %%F in ('where /r "%LOCALAPPDATA%\Programs" Lively.exe 2^>nul') do set "LIVELY=%%F"
if not defined LIVELY for /f "delims=" %%F in ('where /r "%ProgramFiles%" Lively.exe 2^>nul') do set "LIVELY=%%F"
echo Lively: "%LIVELY%" >> "%LOG%"
if not defined LIVELY (echo Lively nao encontrado depois de instalar >> "%LOG%" & goto fim)
start "" "%LIVELY%"
timeout /t 20 /nobreak >nul
set "CU="
for /f "delims=" %%F in ('where /r "%LW%\lively\livelycu" livelycu.exe 2^>nul') do set "CU=%%F"
echo livelycu: "%CU%" >> "%LOG%"
if defined CU "%CU%" setwp --file "%LW%\wallpaper_animado" >> "%LOG%" 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v Lively /t REG_SZ /d "\"%LIVELY%\"" /f >> "%LOG%" 2>&1
:fim
echo fim %date% %time% >> "%LOG%"
