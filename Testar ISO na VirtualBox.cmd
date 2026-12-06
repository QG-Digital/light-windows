@echo off
chcp 65001 >nul
title Light Studio - testar a ISO na VirtualBox
rem Cria (uma vez) a VM "LightWindows Teste" e liga com a ISO Light. Feito pela QG.Digital - Felipe Indejejczak
cd /d "%~dp0"
set "VBM=A:\New Folder\VBoxManage.exe"
if not exist "%VBM%" set "VBM=%ProgramFiles%\Oracle\VirtualBox\VBoxManage.exe"
set "VM=LightWindows Teste"
set "ISO=%~1"
if "%ISO%"=="" set "ISO=%~dp0saida\LightWindows_Light.iso"
set "PASTA=%~dp0vm"
echo VBoxManage: %VBM% > vm_log.txt
echo ISO: %ISO% >> vm_log.txt
"%VBM%" showvminfo "%VM%" >/dev/null 2>&1
if not errorlevel 1 goto :existe
if not exist "%PASTA%" mkdir "%PASTA%"
"%VBM%" createvm --name "%VM%" --ostype Windows10_64 --register --basefolder "%PASTA%" >> vm_log.txt 2>&1
"%VBM%" modifyvm "%VM%" --memory 4096 --cpus 2 --vram 128 --firmware efi --graphicscontroller vboxsvga --audio-driver none --nic1 nat --mouse usbtablet --usb-xhci on >> vm_log.txt 2>&1
"%VBM%" createmedium disk --filename "%PASTA%\LightWindowsTeste.vdi" --size 40960 --format VDI >> vm_log.txt 2>&1
"%VBM%" storagectl "%VM%" --name SATA --add sata --controller IntelAhci --portcount 2 >> vm_log.txt 2>&1
"%VBM%" storageattach "%VM%" --storagectl SATA --port 0 --device 0 --type hdd --medium "%PASTA%\LightWindowsTeste.vdi" >> vm_log.txt 2>&1
:existe
"%VBM%" storageattach "%VM%" --storagectl SATA --port 1 --device 0 --type dvddrive --medium "%ISO%" >> vm_log.txt 2>&1
"%VBM%" modifyvm "%VM%" --boot1 dvd --boot2 disk >> vm_log.txt 2>&1
"%VBM%" startvm "%VM%" --type gui >> vm_log.txt 2>&1
echo fim >> vm_log.txt
