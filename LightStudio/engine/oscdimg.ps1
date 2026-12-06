# Light Studio - garante o oscdimg (Windows ADK, ferramenta oficial da Microsoft) e gera a ISO a partir de uma pasta.
# Uso: oscdimg.ps1 -Pasta <pasta com os arquivos da ISO> -Saida <arquivo.iso> [-Rotulo LIGHT_WINDOWS] [-Log arquivo]
# Feito pela QG.Digital - Felipe Indejejczak (MIT)
param([Parameter(Mandatory = $true)][string]$Pasta, [Parameter(Mandatory = $true)][string]$Saida,
      [string]$Rotulo = 'LIGHT_WINDOWS', [string]$Log, [string]$AppExe, [string]$Python)
$ErrorActionPreference = 'Continue'
function L($m) { $l = '[{0}] {1}' -f (Get-Date -Format HH:mm:ss), $m; Write-Output $l; if ($Log) { Add-Content -Path $Log -Value $l -Encoding UTF8 } }
function Achar {
    foreach ($b in ${env:ProgramFiles(x86)}, $env:ProgramFiles) {
        $p = Join-Path $b 'Windows Kits\10\Assessment and Deployment Kit\Deployment Tools\amd64\Oscdimg\oscdimg.exe'
        if (Test-Path $p) { return $p }
    }
    $null
}
$osc = Achar
if (-not $osc) {
    L '  Baixando o Windows ADK (só a parte Deployment Tools, oficial da Microsoft)...'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]3072
    $adk = Join-Path $env:TEMP 'adksetup_light.exe'
    try { (New-Object Net.WebClient).DownloadFile('https://go.microsoft.com/fwlink/?linkid=2289980', $adk) }
    catch { L "  não baixou o ADK: $($_.Exception.Message)" }
    if (Test-Path $adk) {
        $adkLog = Join-Path $env:TEMP 'adk_light_log.txt'
        L '  Instalando o Deployment Tools (pode levar uns minutos)...'
        Start-Process -FilePath $adk -ArgumentList "/quiet /norestart /ceip off /features OptionId.DeploymentTools /log `"$adkLog`"" -Wait
        # o adksetup às vezes se reabre e sai antes de terminar: espera o oscdimg aparecer (até 20 min)
        for ($i = 0; $i -lt 96 -and -not ($osc = Achar); $i++) { Start-Sleep -Seconds 5 }
    }
}
if (-not $osc) {
    # plano B: gera a ISO em Python puro (pycdlib), sem o ADK
    L '  Sem oscdimg: gerando a ISO com o plano B (pycdlib)...'
    if ($AppExe -and (Test-Path $AppExe)) {
        # o próprio Light Studio Creator.exe sabe gerar a ISO
        $pr = Start-Process -FilePath $AppExe -ArgumentList "--criar-iso `"$Pasta`" `"$Saida`" $Rotulo" -Wait -PassThru -WindowStyle Hidden
        $global:LASTEXITCODE = $pr.ExitCode
    } else {
        $py = if ($Python -and (Test-Path $Python)) { $Python } else { Join-Path $PSScriptRoot '..\.venv\Scripts\python.exe' }
        if (-not (Test-Path $py)) { $py = 'python' }
        & $py -m pip install --disable-pip-version-check -q pycdlib 2>&1 | Out-Null
        & $py (Join-Path $PSScriptRoot 'criar_iso.py') $Pasta $Saida $Rotulo 2>&1 | ForEach-Object { L "  $_" }
    }
    if ($LASTEXITCODE -eq 0 -and (Test-Path $Saida)) { L ('Pronto: {0} ({1:N2} GB)' -f $Saida, ((Get-Item $Saida).Length / 1GB)); Write-Output "ISO_FINAL=$Saida"; exit 0 }
    L 'ERRO: não deu pra gerar a ISO. Instale o Windows ADK (Deployment Tools) e rode de novo.'; exit 1
}
L "  oscdimg: $osc"
$etfs = Join-Path $Pasta 'boot\etfsboot.com'
$efi  = Join-Path $Pasta 'efi\microsoft\boot\efisys_noprompt.bin'
if (-not (Test-Path $efi)) { $efi = Join-Path $Pasta 'efi\microsoft\boot\efisys.bin' }
if (Test-Path $Saida) { Remove-Item $Saida -Force }
New-Item -ItemType Directory -Path (Split-Path $Saida) -Force | Out-Null
$oa = @('-m', '-o', '-u2', '-udfver102', "-l$Rotulo", "-bootdata:2#p0,e,b`"$etfs`"#pEF,e,b`"$efi`"", "`"$Pasta`"", "`"$Saida`"")
$p = Start-Process -FilePath $osc -ArgumentList $oa -Wait -PassThru -WindowStyle Hidden
if ($p.ExitCode -ne 0 -or -not (Test-Path $Saida)) { L "ERRO: oscdimg falhou (código $($p.ExitCode))"; exit 1 }
L ('Pronto: {0} ({1:N2} GB)' -f $Saida, ((Get-Item $Saida).Length / 1GB))
Write-Output "ISO_FINAL=$Saida"
exit 0
