@echo off
chcp 65001 >nul
title Light Windows - gerar a ISO final
rem Light Windows - um clique: backup, pacote e ISO. Desenvolvido por Felipe Indejejczak
cd /d "%~dp0"
echo.
echo   Light Windows - gerando a ISO final
echo   -----------------------------------
echo   1. backup do que importa (SSD A: e dados do C:)
echo   2. pacote: Light Studio, papel de parede animado, seus programas
echo   3. Windows leve + telas novas + ISO  (uns 60-90 min)
echo.
echo [1/3] Backup importante...
if exist "backup\Fazer backup importante.bat" (call "backup\Fazer backup importante.bat" auto) else (echo       sem backup extra configurado - pulei)
echo.
echo [2/3] Preparando o pacote...
call "LightStudio\build_exe.bat"
cd /d "%~dp0"
if not exist "LightStudio\build_exe.ok" (echo   O Light Studio nao compilou. & pause & exit /b 1)
"LightStudio\.venv\Scripts\python.exe" "iso_final\preparar.py"
if errorlevel 1 (echo. & echo   Deu erro na preparacao. Me manda o que apareceu acima. & pause & exit /b 1)
echo.
echo [3/3] Construindo a ISO. Clique em SIM no aviso de administrador.
echo       Uma janela azul vai mostrar as etapas. Pode usar o PC enquanto isso.
del "trabalho_iso\status.json" 2>nul
powershell -NoProfile -Command "try { Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \"%~dp0iso_final\rodar_motor.ps1\" -Config \"%~dp0trabalho_iso\engine_config.json\"' } catch { Write-Host ('Nao abriu como administrador: ' + $_.Exception.Message) -ForegroundColor Red }"
echo.
findstr /c:"\"codigo\":  0" "trabalho_iso\status.json" >nul 2>&1
if errorlevel 1 (
  echo   Nao terminou. As ultimas linhas do registro:
  powershell -NoProfile -Command "Get-Content '%~dp0trabalho_iso\log_construcao.txt' -Tail 8"
  echo.
  echo   Me manda print disso que eu resolvo.
) else (
  echo   PRONTO! Sua ISO: %~dp0saida\LightWindows.iso
  explorer /select,"%~dp0saida\LightWindows.iso"
)
echo.
pause
