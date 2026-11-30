# ============================================================================
#  Light Studio - motor de construção da ISO
#  Desenvolvido por Felipe Indejejczak - https://github.com/ (open source, MIT)
#  Usa só ferramentas oficiais: DISM (já vem no Windows) e oscdimg (Windows ADK).
#  Chamado pelo Light Studio: build_iso.ps1 -Config engine_config.json
# ============================================================================
param([Parameter(Mandatory = $true)][string]$Config)
#Requires -RunAsAdministrator

[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Continue'
$PSDefaultParameterValues = @{ '*:ErrorAction' = 'Stop' }

$cfg     = Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json
$W       = $cfg.trabalho
$isoDir  = Join-Path $W 'iso'
$mount   = Join-Path $W 'mount'
$selWim  = Join-Path $W 'install_sel.wim'
$logFile = Join-Path $W 'log_construcao.txt'
$sel     = @($cfg.remover)
$tw      = @($sel | Where-Object { $_ -like 'tw:*' } | ForEach-Object { $_.Substring(3) })
$TOTAL   = 10
$st      = @{ Hives = @(); T0 = Get-Date }

New-Item -ItemType Directory -Path $W -Force | Out-Null
New-Item -ItemType Directory -Path (Split-Path $cfg.saida) -Force | Out-Null
Set-Content -Path $logFile -Value "Light Studio - log $(Get-Date)" -Encoding UTF8

function Log($m) {
    $l = '[{0}] {1}' -f (Get-Date -Format HH:mm:ss), $m
    Write-Output $l
    Add-Content -Path $logFile -Value $l -Encoding UTF8
}
function Etapa($n, $m) { Log "===== ETAPA $n/${TOTAL}: $m =====" }
function Tem($id) { $tw -contains $id }
function Set-Reg($hive, $path, $name, $val, $type = 'REG_DWORD') {
    & reg.exe add "HKLM\LS_$hive\$path" /v $name /t $type /d $val /f 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { Log "  aviso: falhou $hive\$path\$name" }
}
function Unload-Hives {
    [gc]::Collect(); [gc]::WaitForPendingFinalizers(); Start-Sleep -Seconds 1
    foreach ($h in $st.Hives) {
        for ($i = 0; $i -lt 6; $i++) {
            & reg.exe unload $h 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0) { break }
            Start-Sleep -Seconds 2
        }
    }
    $st.Hives = @()
}
function Get-Oscdimg {
    $p = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\Assessment and Deployment Kit\Deployment Tools\amd64\Oscdimg\oscdimg.exe'
    if (Test-Path $p) { $p } else { $null }
}
function Novo-Atalho($lnk, $alvo, $icone) {
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $s.TargetPath = $alvo; $s.WorkingDirectory = Split-Path $alvo
    if ($icone) { $s.IconLocation = $icone }
    $s.Save()
}
function Baixar($url, $dest) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]3072
    (New-Object Net.WebClient).DownloadFile($url, $dest)
}

$codigo = 1
try {
    $livre = (Get-PSDrive ($W.Substring(0, 1))).Free / 1GB
    Log ("ISO original: {0} | edição: {1} | espaço livre: {2:N0} GB" -f $cfg.iso, $cfg.edicao, $livre)
    if ($livre -lt 20) { throw 'Precisa de pelo menos 20 GB livres no disco de trabalho.' }

    # ------------------------------------------------------------------ 1
    Etapa 1 'Preparando a pasta de trabalho'
    if (Get-WindowsImage -Mounted | Where-Object { $_.Path -eq $mount }) {
        Log 'Desmontando imagem antiga que ficou presa...'
        Dismount-WindowsImage -Path $mount -Discard | Out-Null
    }
    & dism.exe /Cleanup-Wim 2>&1 | Out-Null
    foreach ($d in @($isoDir, $mount)) {
        if (Test-Path $d) { Remove-Item $d -Recurse -Force }
        New-Item -ItemType Directory -Path $d | Out-Null
    }
    if (Test-Path $selWim) { Remove-Item $selWim -Force }

    # ------------------------------------------------------------------ 2
    Etapa 2 'Copiando os arquivos da ISO original'
    Dismount-DiskImage -ImagePath $cfg.iso -ErrorAction SilentlyContinue | Out-Null
    Mount-DiskImage -ImagePath $cfg.iso | Out-Null
    Start-Sleep -Seconds 2
    $letra = (Get-DiskImage -ImagePath $cfg.iso | Get-Volume).DriveLetter
    & robocopy.exe "${letra}:\" $isoDir /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
    Dismount-DiskImage -ImagePath $cfg.iso | Out-Null
    & attrib.exe -r "$isoDir\*.*" /s /d
    $srcWim = Join-Path $isoDir 'sources\install.wim'
    if (-not (Test-Path $srcWim)) { throw 'install.wim não encontrado (ISOs com install.esd ainda não são suportadas).' }

    # ------------------------------------------------------------------ 3
    Etapa 3 "Separando a edição $($cfg.edicao)"
    $ed = Get-WindowsImage -ImagePath $srcWim | Where-Object ImageName -eq $cfg.edicao
    if (-not $ed) { throw "A edição '$($cfg.edicao)' não existe nesta ISO." }
    Export-WindowsImage -SourceImagePath $srcWim -SourceIndex $ed.ImageIndex -DestinationImagePath $selWim -CompressionType fast | Out-Null
    Remove-Item $srcWim -Force

    # ------------------------------------------------------------------ 4
    Etapa 4 'Abrindo a imagem do Windows'
    Mount-WindowsImage -ImagePath $selWim -Index 1 -Path $mount | Out-Null

    # ------------------------------------------------------------------ 5
    Etapa 5 'Tirando apps, recursos e drivers'
    $prov = @(Get-AppxProvisionedPackage -Path $mount)
    foreach ($id in ($sel | Where-Object { $_ -like 'app:*' })) {
        $nome = $id.Substring(4)
        foreach ($p in @($prov | Where-Object DisplayName -eq $nome)) {
            try { Remove-AppxProvisionedPackage -Path $mount -PackageName $p.PackageName | Out-Null; Log "  - $nome" }
            catch { Log "  falhou $nome : $($_.Exception.Message)" }
        }
    }
    $caps = @(Get-WindowsCapability -Path $mount | Where-Object State -eq 'Installed')
    foreach ($id in ($sel | Where-Object { $_ -like 'cap:*' })) {
        foreach ($c in @($caps | Where-Object Name -like $id.Substring(4))) {
            try { Remove-WindowsCapability -Path $mount -Name $c.Name | Out-Null; Log "  - $($c.Name)" }
            catch { Log "  falhou $($c.Name) : $($_.Exception.Message)" }
        }
    }
    foreach ($id in ($sel | Where-Object { $_ -like 'feat:*' })) {
        try { Disable-WindowsOptionalFeature -Path $mount -FeatureName $id.Substring(5) -Remove | Out-Null; Log "  - $($id.Substring(5))" }
        catch { Log "  (recurso $($id.Substring(5)) não existe nesta imagem)" }
    }
    if ($cfg.exportarDrivers -and $cfg.drivers) {
        Log '  exportando os drivers deste PC...'
        if (Test-Path $cfg.drivers) { Remove-Item $cfg.drivers -Recurse -Force }
        New-Item -ItemType Directory -Path $cfg.drivers -Force | Out-Null
        & pnputil.exe /export-driver * $cfg.drivers 2>&1 | Select-Object -Last 1 | ForEach-Object { Log "  $_" }
    }
    if ($cfg.drivers -and (Test-Path $cfg.drivers)) {
        Log '  + drivers deste PC'
        try { Add-WindowsDriver -Path $mount -Driver $cfg.drivers -Recurse | Out-Null }
        catch { Log "  alguns drivers não entraram: $($_.Exception.Message)" }
    }

    # ------------------------------------------------------------------ 6
    Etapa 6 'Aplicando os ajustes no registro'
    $H = [ordered]@{
        SOFT = "$mount\Windows\System32\config\SOFTWARE"
        SYS  = "$mount\Windows\System32\config\SYSTEM"
        USER = "$mount\Users\Default\NTUSER.DAT"
    }
    foreach ($k in $H.Keys) {
        & reg.exe load "HKLM\LS_$k" $H[$k] 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Falha ao abrir o registro $k" }
        $st.Hives += "HKLM\LS_$k"
    }
    $CU = 'Software\Microsoft\Windows\CurrentVersion'
    $PW = 'Policies\Microsoft\Windows'

    foreach ($id in ($sel | Where-Object { $_ -like 'svc:*' })) { Set-Reg SYS "ControlSet001\Services\$($id.Substring(4))" Start 4 }
    if (Tem 'cortana') { Set-Reg SOFT "$PW\Windows Search" AllowCortana 0 }
    if (Tem 'bing') {
        Set-Reg SOFT "$PW\Windows Search" DisableWebSearch 1
        Set-Reg SOFT "$PW\Windows Search" ConnectedSearchUseWeb 0
        Set-Reg USER "$CU\Search" BingSearchEnabled 0
        Set-Reg USER "$CU\Search" CortanaConsent 0
    }
    if (Tem 'telemetria') {
        Set-Reg SOFT "$PW\DataCollection" AllowTelemetry 0
        Set-Reg SOFT "$PW\DataCollection" DoNotShowFeedbackNotifications 1
        Set-Reg SOFT "$PW\AdvertisingInfo" DisabledByGroupPolicy 1
    }
    if (Tem 'propaganda') {
        Set-Reg SOFT "$PW\CloudContent" DisableWindowsConsumerFeatures 1
        Set-Reg SOFT "$PW\CloudContent" DisableSoftLanding 1
        foreach ($v in 'SilentInstalledAppsEnabled', 'SystemPaneSuggestionsEnabled', 'PreInstalledAppsEnabled',
                       'PreInstalledAppsEverEnabled', 'OemPreInstalledAppsEnabled', 'SoftLandingEnabled',
                       'SubscribedContent-338388Enabled', 'SubscribedContent-338389Enabled',
                       'SubscribedContent-353694Enabled', 'SubscribedContent-353696Enabled',
                       'SubscribedContent-310093Enabled') { Set-Reg USER "$CU\ContentDeliveryManager" $v 0 }
    }
    if (Tem 'noticias') { Set-Reg SOFT "$PW\Windows Feeds" EnableFeeds 0 }
    if (Tem 'meetnow') { Set-Reg SOFT "$CU\Policies\Explorer" HideSCAMeetNow 1 }
    if (Tem 'barra') {
        Set-Reg USER "$CU\Explorer\Advanced" ShowCortanaButton 0
        Set-Reg USER "$CU\Explorer\Advanced" ShowTaskViewButton 0
        Set-Reg USER "$CU\Search" SearchboxTaskbarMode 1
    }
    if (Tem 'extensoes') { Set-Reg USER "$CU\Explorer\Advanced" HideFileExt 0 }
    if (Tem 'escuro') {
        Set-Reg USER "$CU\Themes\Personalize" AppsUseLightTheme 0
        Set-Reg USER "$CU\Themes\Personalize" SystemUsesLightTheme 0
    }
    if (Tem 'transparencia') {
        Set-Reg USER "$CU\Themes\Personalize" EnableTransparency 0
        Set-Reg USER 'Control Panel\Desktop\WindowMetrics' MinAnimate '0' 'REG_SZ'
    }
    if (Tem 'onedrive') {
        & reg.exe delete "HKLM\LS_USER\$CU\Run" /v OneDriveSetup /f 2>&1 | Out-Null
        Set-Reg SOFT "$PW\OneDrive" DisableFileSyncNGSC 1
        foreach ($f in "$mount\Windows\SysWOW64\OneDriveSetup.exe", "$mount\Windows\System32\OneDriveSetup.exe") {
            if (Test-Path $f) {
                & takeown.exe /f $f /a 2>&1 | Out-Null
                & icacls.exe $f /grant '*S-1-5-32-544:F' 2>&1 | Out-Null
                Remove-Item $f -Force -ErrorAction SilentlyContinue
            }
        }
    }
    if (Tem 'update') {
        Set-Reg SOFT "$PW\WindowsUpdate\AU" NoAutoUpdate 1
        Set-Reg SOFT "$PW\WindowsUpdate\AU" NoAutoRebootWithLoggedOnUsers 1
        Set-Reg SOFT "$PW\DeliveryOptimization" DODownloadMode 0
    }
    if (Tem 'edge') {
        Set-Reg SOFT 'Policies\Microsoft\Edge' StartupBoostEnabled 0
        Set-Reg SOFT 'Policies\Microsoft\Edge' BackgroundModeEnabled 0
        Set-Reg SOFT 'Policies\Microsoft\Edge' HideFirstRunExperience 1
    }
    if (Tem 'gamedvr') {
        Set-Reg USER 'System\GameConfigStore' GameDVR_Enabled 0
        Set-Reg SOFT "$PW\GameDVR" AllowGameDVR 0
    }
    if (Tem 'reservado') { Set-Reg SOFT "$CU\ReserveManager" ShippedWithReserves 0 }

    # identidade + Light Studio dentro do Windows
    Set-Reg SOFT "$CU\OEMInformation" Manufacturer 'Light Windows' 'REG_SZ'
    Set-Reg SOFT "$CU\OEMInformation" Model 'Light Windows 10 - desenvolvido por Felipe Indejejczak' 'REG_SZ'
    $LW = "$mount\LightWindows"
    New-Item -ItemType Directory -Path $LW -Force | Out-Null
    if ($cfg.payload -and (Test-Path $cfg.payload)) {
        Log '  + Light Studio, manifesto e backup'
        & robocopy.exe $cfg.payload $LW /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP /XD visual /XF autounattend.xml | Out-Null
    }
    if ((Tem 'wallpaper') -and (Test-Path "$LW\wallpaper.jpg")) {
        $wpDir = "$mount\Windows\Web\Wallpaper\LightWindows"
        New-Item -ItemType Directory -Path $wpDir -Force | Out-Null
        Copy-Item "$LW\wallpaper.jpg" "$wpDir\light_windows.jpg" -Force
        $wp = 'C:\Windows\Web\Wallpaper\LightWindows\light_windows.jpg'
        Set-Reg USER 'Control Panel\Desktop' Wallpaper $wp 'REG_SZ'
        Set-Reg USER 'Control Panel\Desktop' WallpaperStyle '10' 'REG_SZ'
        Set-Reg USER 'Control Panel\Desktop' JPEGImportQuality 100
        Set-Reg SOFT "$CU\PersonalizationCSP" LockScreenImagePath $wp 'REG_SZ'
        Set-Reg SOFT "$CU\PersonalizationCSP" LockScreenImageUrl $wp 'REG_SZ'
        Set-Reg SOFT "$CU\PersonalizationCSP" LockScreenImageStatus 1
    }
    $VIS = if ($cfg.payload) { Join-Path $cfg.payload 'visual' } else { $null }
    if ($VIS -and (Test-Path $VIS)) {
        Log '  + visual Light Windows (conta, logo, proteção de tela)'
        $fotos = "$mount\ProgramData\Microsoft\User Account Pictures"
        if (Test-Path "$VIS\contas") {
            Get-ChildItem "$VIS\contas" -File | ForEach-Object {
                $dst = Join-Path $fotos $_.Name
                if (Test-Path $dst) {
                    & takeown.exe /f $dst /a 2>&1 | Out-Null
                    & icacls.exe $dst /grant '*S-1-5-32-544:F' 2>&1 | Out-Null
                }
                Copy-Item $_.FullName $dst -Force -ErrorAction SilentlyContinue
            }
            Set-Reg SOFT "$CU\Policies\Explorer" UseDefaultTile 1
        }
        if (Test-Path "$VIS\oem_logo.bmp") {
            Copy-Item "$VIS\oem_logo.bmp" "$mount\Windows\System32\oemlogo.bmp" -Force
            Set-Reg SOFT "$CU\OEMInformation" Logo 'C:\Windows\System32\oemlogo.bmp' 'REG_SZ'
        }
    }
    if (Test-Path "$LW\lively\Lively.scr") {
        Copy-Item "$LW\lively\Lively.scr" "$mount\Windows\Lively.scr" -Force
        Set-Reg USER 'Control Panel\Desktop' 'SCRNSAVE.EXE' 'C:\Windows\Lively.scr' 'REG_SZ'
        Set-Reg USER 'Control Panel\Desktop' ScreenSaveActive '1' 'REG_SZ'
        Set-Reg USER 'Control Panel\Desktop' ScreenSaveTimeOut '600' 'REG_SZ'
        Set-Reg USER 'Control Panel\Desktop' ScreenSaverIsSecure '0' 'REG_SZ'
    }
    Set-Reg SOFT 'Microsoft\Windows NT\CurrentVersion\Winlogon' EnableFirstLogonAnimation 0
    Set-Reg SOFT "$PW\System" EnableFirstLogonAnimation 0
    Set-Reg SOFT "$PW\OOBE" DisablePrivacyExperience 1
    Set-Reg USER "$CU\Explorer\Accent" AccentColorMenu '0xFF4CB8FF'
    Set-Reg USER 'Software\Microsoft\Windows\DWM' AccentColor '0xFF4CB8FF'
    Set-Reg USER 'Software\Microsoft\Windows\DWM' ColorPrevalence 0
    Set-Reg USER "$CU\Themes\Personalize" ColorPrevalence 0
    # WebView2 (a interface do Light Studio precisa): instalador oficial pequeno
    try { Baixar 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' "$LW\MicrosoftEdgeWebview2Setup.exe"; Log '  + instalador do WebView2' }
    catch { Log '  aviso: sem internet pra baixar o WebView2; o Light Studio vai pedir no primeiro login' }
    # Primeiro login: roda o que estiver no pacote (papel de parede animado, Light Studio...)
    $iniciar = @(
        '@echo off',
        'if not "%~1"=="go" (start "Light Windows" /min cmd /c "%~f0" go & exit /b)',
        'title Light Windows - preparando',
        'reg query "HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" /v pv >nul 2>&1',
        'if errorlevel 1 if exist "C:\LightWindows\MicrosoftEdgeWebview2Setup.exe" "C:\LightWindows\MicrosoftEdgeWebview2Setup.exe" /silent /install',
        'if exist "C:\LightWindows\primeiro_login.cmd" call "C:\LightWindows\primeiro_login.cmd"',
        'if exist "C:\LightWindows\LightStudio\LightStudio.exe" powershell -NoProfile -Command "Start-Process ''C:\LightWindows\LightStudio\LightStudio.exe'' -Verb RunAs"'
    )
    [IO.File]::WriteAllLines("$LW\iniciar.cmd", [string[]]$iniciar, [Text.Encoding]::ASCII)
    if (Test-Path "$LW\LightStudio\LightStudio.exe") {
        $ico = 'C:\LightWindows\lightstudio.ico,0'
        Novo-Atalho "$mount\Users\Public\Desktop\Light Studio.lnk" 'C:\LightWindows\iniciar.cmd' $ico
        New-Item -ItemType Directory -Path "$mount\ProgramData\Microsoft\Windows\Start Menu\Programs" -Force | Out-Null
        Novo-Atalho "$mount\ProgramData\Microsoft\Windows\Start Menu\Programs\Light Studio.lnk" 'C:\LightWindows\iniciar.cmd' $ico
    }
    Set-Reg SOFT "$CU\RunOnce" 'LightWindows' 'C:\LightWindows\iniciar.cmd' 'REG_SZ'

    $sc = @('@echo off')
    if (Tem 'hibernacao') { $sc += 'powercfg -h off' }
    if (Tem 'desempenho') { $sc += 'powercfg -setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c' }
    $sc += 'reg query "HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" /v pv >nul 2>&1 || "C:\LightWindows\MicrosoftEdgeWebview2Setup.exe" /silent /install'
    $sc += 'echo Light Windows instalado %date% %time% > C:\LightWindows\instalado.txt'
    New-Item -ItemType Directory -Path "$mount\Windows\Setup\Scripts" -Force | Out-Null
    [IO.File]::WriteAllLines("$mount\Windows\Setup\Scripts\SetupComplete.cmd", [string[]]$sc, [Text.Encoding]::ASCII)
    Unload-Hives
    Log 'Registro salvo.'

    # ------------------------------------------------------------------ 7
    Etapa 7 'Fundo do instalador do Windows'
    if (Tem 'wallpaper') {
        try {
            Add-Type -AssemblyName System.Drawing
            $bmp = Join-Path $W 'setup_fundo.bmp'
            $fonteFundo = if ($VIS -and (Test-Path "$VIS\background.bmp")) { "$VIS\background.bmp" } else { "$LW\wallpaper.jpg" }
            $img = [System.Drawing.Image]::FromFile($fonteFundo)
            $img.Save($bmp, [System.Drawing.Imaging.ImageFormat]::Bmp); $img.Dispose()
            $bootWim = Join-Path $isoDir 'sources\boot.wim'
            $bm = Join-Path $W 'bootmount'
            New-Item -ItemType Directory -Path $bm -Force | Out-Null
            Mount-WindowsImage -ImagePath $bootWim -Index 2 -Path $bm | Out-Null
            $formatos = @{ '.bmp' = [System.Drawing.Imaging.ImageFormat]::Bmp; '.png' = [System.Drawing.Imaging.ImageFormat]::Png; '.jpg' = [System.Drawing.Imaging.ImageFormat]::Jpeg }
            $trocados = 0
            foreach ($alvo in "$bm\sources\background.bmp", "$bm\sources\background_cli.bmp", "$bm\sources\background_cli.png", "$bm\sources\background_svr.bmp",
                              "$bm\Windows\System32\setup.bmp", "$bm\Windows\System32\winpe.jpg", "$bm\Windows\System32\winpe.bmp") {
                if (Test-Path $alvo) {
                    & takeown.exe /f $alvo /a 2>&1 | Out-Null
                    & icacls.exe $alvo /grant '*S-1-5-32-544:F' 2>&1 | Out-Null
                    $img = [System.Drawing.Image]::FromFile($fonteFundo)
                    $img.Save($alvo, $formatos[[IO.Path]::GetExtension($alvo).ToLower()]); $img.Dispose()
                    Log "  trocado: $($alvo.Replace($bm, 'boot.wim'))"
                    $trocados++
                }
            }
            if ($trocados -eq 0) { Log '  nenhuma imagem de fundo conhecida encontrada no boot.wim' }
            # logo do Light Windows dentro da janela do instalador (mesmo tamanho das imagens originais)
            if ($VIS -and -not (Test-Path "$VIS\spwizimg.dll") -and $cfg.python -and (Test-Path "$VIS\patch_spwizimg.py")) {
                & $cfg.python "$VIS\patch_spwizimg.py" "$bm\sources\spwizimg.dll" "$VIS\spwizimg.dll" "$VIS\instalador" 2>&1 | ForEach-Object { Log "  $_" }
            }
            if ($VIS -and (Test-Path "$VIS\spwizimg.dll")) {
                foreach ($alvo in "$bm\sources\spwizimg.dll", (Join-Path $isoDir 'sources\spwizimg.dll')) {
                    if (Test-Path $alvo) {
                        & takeown.exe /f $alvo /a 2>&1 | Out-Null
                        & icacls.exe $alvo /grant '*S-1-5-32-544:F' 2>&1 | Out-Null
                        Copy-Item "$VIS\spwizimg.dll" $alvo -Force
                        Log "  trocado: $(Split-Path $alvo -Leaf) ($(if ($alvo -like "$bm*") {'boot.wim'} else {'ISO'}))"
                    }
                }
            }
            if ($VIS -and (Test-Path "$VIS\background.bmp")) {
                foreach ($alvo in "$bm\sources\background.bmp", (Join-Path $isoDir 'sources\background.bmp')) {
                    if (Test-Path $alvo) {
                        & takeown.exe /f $alvo /a 2>&1 | Out-Null
                        & icacls.exe $alvo /grant '*S-1-5-32-544:F' 2>&1 | Out-Null
                        Copy-Item "$VIS\background.bmp" $alvo -Force
                    }
                }
            }
            Dismount-WindowsImage -Path $bm -Save | Out-Null
            Copy-Item $bmp (Join-Path $isoDir 'sources\background_cli.bmp') -Force -ErrorAction SilentlyContinue
            Log '  fundo do instalador trocado'
        } catch {
            Log "  não deu pra trocar o fundo do instalador: $($_.Exception.Message)"
            try { Dismount-WindowsImage -Path (Join-Path $W 'bootmount') -Discard | Out-Null } catch {}
        }
    }

    # ------------------------------------------------------------------ 8
    Etapa 8 'Limpando backups de atualização (demora)'
    if (Tem 'winsxs') {
        & dism.exe "/Image:$mount" /Cleanup-Image /StartComponentCleanup /ResetBase 2>&1 | Select-Object -Last 2 | ForEach-Object { Log "  $_" }
    } else { Log '  (pulado)' }

    # ------------------------------------------------------------------ 9
    Etapa 9 'Salvando e comprimindo (a parte mais longa)'
    Dismount-WindowsImage -Path $mount -Save | Out-Null
    if (Tem 'esd') { $dest = "$isoDir\sources\install.esd"; $ct = 'recovery' }
    else           { $dest = "$isoDir\sources\install.wim"; $ct = 'max' }
    if (Test-Path $dest) { Remove-Item $dest -Force }
    # o cmdlet Export-WindowsImage nao aceita 'recovery' (ESD); o dism.exe aceita
    & dism.exe /Export-Image "/SourceImageFile:$selWim" /SourceIndex:1 "/DestinationImageFile:$dest" "/Compress:$ct" /CheckIntegrity 2>&1 | Select-Object -Last 1 | ForEach-Object { Log "  $_" }
    if ($LASTEXITCODE -ne 0) { throw "dism /Export-Image falhou (codigo $LASTEXITCODE)" }
    Remove-Item $selWim -Force
    Log ('  {0}: {1:N2} GB' -f (Split-Path $dest -Leaf), ((Get-Item $dest).Length / 1GB))

    # ------------------------------------------------------------------ 10
    Etapa 10 'Gerando a ISO'
    if ($cfg.payload -and (Test-Path (Join-Path $cfg.payload 'autounattend.xml'))) {
        Copy-Item (Join-Path $cfg.payload 'autounattend.xml') (Join-Path $isoDir 'autounattend.xml') -Force
        Log '  + respostas automáticas (pula idioma, contrato, privacidade e o Olá; o disco continua manual)'
    }
    $osc = Get-Oscdimg
    if (-not $osc) {
        Log '  Instalando o oscdimg (Windows ADK, oficial da Microsoft)...'
        $adk = Join-Path $W 'adksetup.exe'
        Baixar 'https://go.microsoft.com/fwlink/?linkid=2289980' $adk
        Start-Process -FilePath $adk -ArgumentList '/quiet /norestart /ceip off /features OptionId.DeploymentTools' -Wait
        $osc = Get-Oscdimg
        if (-not $osc) { throw 'O oscdimg não ficou disponível depois de instalar o ADK.' }
    }
    $etfs = "$isoDir\boot\etfsboot.com"
    $efi  = "$isoDir\efi\microsoft\boot\efisys.bin"
    $oa = @('-m', '-o', '-u2', '-udfver102', "-l$($cfg.rotulo)", "-bootdata:2#p0,e,b`"$etfs`"#pEF,e,b`"$efi`"", "`"$isoDir`"", "`"$($cfg.saida)`"")
    $proc = Start-Process -FilePath $osc -ArgumentList $oa -Wait -PassThru -WindowStyle Hidden
    if ($proc.ExitCode -ne 0 -or -not (Test-Path $cfg.saida)) { throw "oscdimg falhou (código $($proc.ExitCode))" }
    Remove-Item $isoDir, $mount, (Join-Path $W 'bootmount') -Recurse -Force -ErrorAction SilentlyContinue
    $min = [int]((Get-Date) - $st.T0).TotalMinutes
    Log ("Pronto em {0} min: {1:N2} GB" -f $min, ((Get-Item $cfg.saida).Length / 1GB))
    Write-Output "ISO_FINAL=$($cfg.saida)"
    $codigo = 0
}
catch {
    Log "ERRO: $($_.Exception.Message)"
    Log "Linha $($_.InvocationInfo.ScriptLineNumber): $($_.InvocationInfo.Line.Trim())"
}
finally {
    try { if ($st.Hives.Count) { Unload-Hives } } catch {}
    foreach ($m in @($mount, (Join-Path $W 'bootmount'))) {
        try { if (Get-WindowsImage -Mounted | Where-Object { $_.Path -eq $m }) { Dismount-WindowsImage -Path $m -Discard | Out-Null } } catch {}
    }
    try { Dismount-DiskImage -ImagePath $cfg.iso -ErrorAction SilentlyContinue | Out-Null } catch {}
    # avisa o Light Studio que terminou
    @{ codigo = $codigo; iso = $(if ($codigo -eq 0) { $cfg.saida } else { $null }) } | ConvertTo-Json |
        Set-Content -Path (Join-Path $W 'status.json') -Encoding UTF8
}
exit $codigo
