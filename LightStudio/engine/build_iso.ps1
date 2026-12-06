# ============================================================================
#  Light Studio - motor de construção da ISO (v2)
#  Desenvolvido por Felipe Indejejczak - QG.Digital - open source (MIT)
#  github.com/QG-Digital/light-windows
#  Usa só ferramentas oficiais: DISM (já vem no Windows) e oscdimg (Windows ADK).
#  Chamado pelo Light Studio Creator: build_iso.ps1 -Config engine_config.json
#
#  engine_config.json:
#   iso, edicao, trabalho, saida, rotulo, leveza (caminho do leveza.json), remover[] (ids),
#   payload (pasta que vira C:\LightWindows), drivers, exportarDrivers, modo ('pronta'|'compilador'),
#   usuario {nome}, python (opcional, pra pintar o spwizimg.dll)
# ============================================================================
param([Parameter(Mandatory = $true)][string]$Config)
#Requires -RunAsAdministrator

try { [Console]::OutputEncoding = [Text.Encoding]::GetEncoding([Globalization.CultureInfo]::CurrentCulture.TextInfo.OEMCodePage) } catch {}
$ErrorActionPreference = 'Continue'
$PSDefaultParameterValues = @{ '*:ErrorAction' = 'Stop' }

$cfg     = Get-Content $Config -Raw -Encoding UTF8 | ConvertFrom-Json
$W       = $cfg.trabalho
$isoDir  = Join-Path $W 'iso'
$mount   = Join-Path $W 'mount'
$selWim  = Join-Path $W 'install_sel.wim'
$logFile = Join-Path $W 'log_construcao.txt'
$sel     = @($cfg.remover)
$TOTAL   = 10
$st      = @{ Hives = @(); T0 = Get-Date }

New-Item -ItemType Directory -Path $W -Force | Out-Null
New-Item -ItemType Directory -Path (Split-Path $cfg.saida) -Force | Out-Null
# fechar a janela do Light Studio NÃO para o motor (ele roda em outra janela, como administrador).
# Se ainda tem outro motor trabalhando, não mexe em nada (nem no log): avisa e sai.
$outros = Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -like '*build_iso.ps1*' }
if ($outros) {
    Write-Host "Já tem uma construção da ISO rodando (PID $(@($outros)[0].ProcessId)). Espere ela terminar: o andamento está no log."
    exit 3
}
Set-Content -Path $logFile -Value "Light Studio v2 - log $(Get-Date)" -Encoding UTF8

# ---------------------------------------------------------------- catálogo
$itens = @{}
if ($cfg.leveza -and (Test-Path $cfg.leveza)) {
    $lev = Get-Content $cfg.leveza -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($g in $lev.grupos) { foreach ($i in $g.itens) { $itens[$i.id] = $i } }
}
$selItens = @($sel | Where-Object { $itens.ContainsKey($_) } | ForEach-Object { $itens[$_] })
function Tem($id) { $sel -contains $id }
function Especial($nome) { @($selItens | Where-Object { $_.especial -eq $nome }).Count -gt 0 }

function Log($m) {
    $l = '[{0}] {1}' -f (Get-Date -Format HH:mm:ss), $m
    Write-Output $l
    Add-Content -Path $logFile -Value $l -Encoding UTF8
}
function Etapa($n, $m) { Log "===== ETAPA $n/${TOTAL}: $m =====" }
function Set-Reg($hive, $path, $name, $val, $type = 'REG_DWORD') {
    & reg.exe add "HKLM\LS_$hive\$path" /v $name /t $type /d $val /f 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { Log "  aviso: falhou $hive\$path\$name" }
}
function Del-RegValue($hive, $path, $name) { & reg.exe delete "HKLM\LS_$hive\$path" /v $name /f 2>&1 | Out-Null }
function Del-RegKey($hive, $path) { & reg.exe delete "HKLM\LS_$hive\$path" /f 2>&1 | Out-Null }
function Posse($alvo, [switch]$Pasta) {
    if ($Pasta) {
        & takeown.exe /f $alvo /a /r /d s 2>&1 | Out-Null
        & takeown.exe /f $alvo /a /r /d y 2>&1 | Out-Null
        & icacls.exe $alvo /grant '*S-1-5-32-544:F' /t /c /q 2>&1 | Out-Null
    } else {
        & takeown.exe /f $alvo /a 2>&1 | Out-Null
        & icacls.exe $alvo /grant '*S-1-5-32-544:F' /c /q 2>&1 | Out-Null
    }
}
function Apagar($alvo) {
    if (-not (Test-Path -LiteralPath $alvo)) { return $false }
    $ehPasta = (Get-Item -LiteralPath $alvo -Force).PSIsContainer
    Posse $alvo -Pasta:$ehPasta
    Remove-Item -LiteralPath $alvo -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $alvo) { & cmd.exe /c "rd /s /q `"$alvo`"" 2>&1 | Out-Null; & cmd.exe /c "del /f /q `"$alvo`"" 2>&1 | Out-Null }
    return -not (Test-Path -LiteralPath $alvo)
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
    foreach ($p in @(
        (Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\Assessment and Deployment Kit\Deployment Tools\amd64\Oscdimg\oscdimg.exe'),
        (Join-Path $env:ProgramFiles 'Windows Kits\10\Assessment and Deployment Kit\Deployment Tools\amd64\Oscdimg\oscdimg.exe'))) {
        if (Test-Path $p) { return $p }
    }
    $null
}
function Novo-Atalho($lnk, $alvo, $icone, $argumentos) {
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $s.TargetPath = $alvo; $s.WorkingDirectory = Split-Path $alvo
    if ($argumentos) { $s.Arguments = $argumentos }
    if ($icone) { $s.IconLocation = $icone }
    $s.Save()
}
function Baixar($url, $dest) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]3072
    (New-Object Net.WebClient).DownloadFile($url, $dest)
}
function Tipo-Reg($t) {
    switch ($t) { 'SZ' { 'REG_SZ' } 'EXPAND' { 'REG_EXPAND_SZ' } 'BINARY' { 'REG_BINARY' } 'QWORD' { 'REG_QWORD' } default { 'REG_DWORD' } }
}
function Hive-Path($h, $p) { if ($h -eq 'SYS' -and ($p -like 'Control\*' -or $p -like 'Services\*')) { "ControlSet001\$p" } else { $p } }
function Remover-Tarefa($caminho) {
    # caminho relativo a \  (ex.: Microsoft\Windows\Maps\MapsUpdateTask). Também aceita prefixo (tarefas do Edge).
    $base = "$mount\Windows\System32\Tasks"
    $pai = Split-Path $caminho -Parent; $folha = Split-Path $caminho -Leaf
    $dir = if ($pai) { Join-Path $base $pai } else { $base }
    $n = 0
    if (-not (Test-Path -LiteralPath $dir)) { return 0 }
    if (Test-Path -LiteralPath $dir) {
        foreach ($f in @(Get-ChildItem -LiteralPath $dir -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $folha -or $_.Name -like "$folha*" })) {
            $rel = if ($pai) { "$pai\$($f.Name)" } else { $f.Name }
            $tree = "Microsoft\Windows NT\CurrentVersion\Schedule\TaskCache\Tree\$rel"
            $id = $null
            try { $id = (Get-ItemProperty -LiteralPath "Registry::HKEY_LOCAL_MACHINE\LS_SOFT\$tree" -Name Id -ErrorAction Stop).Id } catch {}
            if ($id) {
                foreach ($k in 'Tasks', 'Plain', 'Logon', 'Boot', 'Maintenance') { Del-RegKey SOFT "Microsoft\Windows NT\CurrentVersion\Schedule\TaskCache\$k\$id" }
            }
            Del-RegKey SOFT $tree
            if (Apagar $f.FullName) { $n++ }
        }
    }
    $n
}

$codigo = 1
try {
    $livre = (Get-PSDrive ($W.Substring(0, 1))).Free / 1GB
    Log ("ISO original: {0} | edição: {1} | modo: {2} | itens: {3} | livre: {4:N0} GB" -f $cfg.iso, $cfg.edicao, $cfg.modo, $sel.Count, $livre)
    if ($livre -lt 20) { throw 'Precisa de pelo menos 20 GB livres no disco de trabalho.' }

    # ------------------------------------------------------------------ 1
    Etapa 1 'Preparando a pasta de trabalho'
    # sem outro motor vivo, um DISM que sobrou de uma construção interrompida está preso: encerra
    # só os DISM que mexem na pasta de trabalho do Light Studio
    $presos = Get-CimInstance Win32_Process -Filter "Name='dism.exe' OR Name='DismHost.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -like "*$W*" }
    foreach ($p in $presos) {
        Log "Encerrando o DISM que ficou preso de uma construção anterior (PID $($p.ProcessId))..."
        Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    }
    if ($presos) { Start-Sleep -Seconds 3 }
    foreach ($m in @($mount, (Join-Path $W 'bootmount'))) {
        if (Get-WindowsImage -Mounted | Where-Object { $_.Path -eq $m }) {
            Log 'Desmontando imagem antiga que ficou presa...'
            Dismount-WindowsImage -Path $m -Discard | Out-Null
        }
    }
    & dism.exe /Cleanup-Wim 2>&1 | Out-Null
    foreach ($h in 'LS_SOFT', 'LS_SYS', 'LS_USER', 'LS_BOOTSYS') { & reg.exe unload "HKLM\$h" 2>&1 | Out-Null }
    foreach ($d in @($isoDir, $mount)) {
        if (Test-Path $d) {
            for ($t = 1; $t -le 5; $t++) {
                try { Remove-Item $d -Recurse -Force -ErrorAction Stop; break }
                catch {
                    if ($t -eq 5) { throw "Um arquivo em $d está em uso por outro programa. Reinicie o PC e rode de novo. ($($_.Exception.Message))" }
                    Log "  arquivo em uso, tentando de novo em 5 s..."; Start-Sleep -Seconds 5
                }
            }
        }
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
    if (-not (Test-Path $srcWim)) { $srcWim = Join-Path $isoDir 'sources\install.esd' }
    if (-not (Test-Path $srcWim)) { throw 'Não achei install.wim nem install.esd na ISO.' }

    # ------------------------------------------------------------------ 3
    Etapa 3 "Separando a edição $($cfg.edicao)"
    $ed = Get-WindowsImage -ImagePath $srcWim | Where-Object ImageName -eq $cfg.edicao
    if (-not $ed) { throw "A edição '$($cfg.edicao)' não existe nesta ISO." }
    & dism.exe /Export-Image "/SourceImageFile:$srcWim" "/SourceIndex:$($ed.ImageIndex)" "/DestinationImageFile:$selWim" /Compress:fast 2>&1 | Select-Object -Last 1 | ForEach-Object { Log "  $_" }
    if ($LASTEXITCODE -ne 0) { throw "dism /Export-Image falhou (código $LASTEXITCODE)" }
    Remove-Item $srcWim -Force

    # ------------------------------------------------------------------ 4
    Etapa 4 'Abrindo a imagem do Windows'
    Mount-WindowsImage -ImagePath $selWim -Index 1 -Path $mount | Out-Null

    # ------------------------------------------------------------------ 5
    Etapa 5 'Tirando apps, recursos e pacotes'
    $prov = @(Get-AppxProvisionedPackage -Path $mount)
    foreach ($id in ($sel | Where-Object { $_ -like 'app:*' })) {
        $nome = $id.Substring(4)
        foreach ($p in @($prov | Where-Object DisplayName -eq $nome)) {
            try { Remove-AppxProvisionedPackage -Path $mount -PackageName $p.PackageName | Out-Null; Log "  - app $nome" }
            catch { Log "  falhou $nome : $($_.Exception.Message)" }
        }
    }
    $caps = @(Get-WindowsCapability -Path $mount | Where-Object State -eq 'Installed')
    foreach ($id in ($sel | Where-Object { $_ -like 'cap:*' })) {
        foreach ($c in @($caps | Where-Object Name -like $id.Substring(4))) {
            try { Remove-WindowsCapability -Path $mount -Name $c.Name | Out-Null; Log "  - recurso $($c.Name)" }
            catch { Log "  falhou $($c.Name) : $($_.Exception.Message)" }
        }
    }
    foreach ($id in ($sel | Where-Object { $_ -like 'feat:*' })) {
        $f = $id.Substring(5)
        try { Disable-WindowsOptionalFeature -Path $mount -FeatureName $f -Remove -NoRestart | Out-Null; Log "  - opcional $f" }
        catch { Log "  (opcional $f não existe ou já está desligado)" }
    }
    $pkgsSel = @($sel | Where-Object { $_ -like 'pkg:*' })
    if ($pkgsSel.Count) {
        $pkgs = @(Get-WindowsPackage -Path $mount)
        foreach ($id in $pkgsSel) {
            foreach ($p in @($pkgs | Where-Object PackageName -like $id.Substring(4))) {
                try { Remove-WindowsPackage -Path $mount -PackageName $p.PackageName -NoRestart | Out-Null; Log "  - pacote $($p.PackageName)" }
                catch { Log "  falhou pacote $($p.PackageName) : $($_.Exception.Message)" }
            }
        }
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
    Etapa 6 'Ajustes, apps escondidos, serviços e tarefas'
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
    $CUS = 'Microsoft\Windows\CurrentVersion'
    $PW = 'Policies\Microsoft\Windows'

    # 6a. apps escondidos (Windows\SystemApps)
    $inbox = 'Microsoft\Windows\CurrentVersion\Appx\AppxAllUserStore\InboxApplications'
    $inboxKeys = @()
    try { $inboxKeys = @(Get-ChildItem "Registry::HKEY_LOCAL_MACHINE\LS_SOFT\$inbox" -ErrorAction Stop | ForEach-Object { $_.PSChildName }) } catch {}
    foreach ($id in ($sel | Where-Object { $_ -like 'sys:*' })) {
        $pasta = $id.Substring(4)
        $nome, $pub = $pasta -split '_', 2
        foreach ($k in @($inboxKeys | Where-Object { $_ -like "${nome}_*" -and $_ -like "*_$pub" })) { Del-RegKey SOFT "$inbox\$k" }
        & reg.exe add "HKLM\LS_SOFT\Microsoft\Windows\CurrentVersion\Appx\AppxAllUserStore\Deprovisioned\$pasta" /f 2>&1 | Out-Null
        $ok = Apagar "$mount\Windows\SystemApps\$pasta"
        Log ("  - sistema {0}{1}" -f $nome, $(if ($ok) { '' } else { ' (pasta não estava lá)' }))
    }

    # 6b. registro, serviços e tarefas de cada item do catálogo
    $tasksDir = "$mount\Windows\System32\Tasks"
    Posse $tasksDir -Pasta
    $nReg = 0; $nSvc = 0; $nTf = 0; $pos = New-Object System.Collections.ArrayList
    foreach ($i in $selItens) {
        foreach ($r in @($i.reg)) {
            if (-not $r) { continue }
            $hive, $path, $name, $val, $tipo = $r[0], $r[1], $r[2], $r[3], $r[4]
            $path = Hive-Path $hive $path
            if ($tipo -eq 'DEL') { Del-RegValue $hive $path $name }
            else { Set-Reg $hive $path $name $val (Tipo-Reg $tipo) }
            $nReg++
        }
        foreach ($s in @($i.svc)) {
            if (-not $s) { continue }
            & reg.exe add "HKLM\LS_SYS\ControlSet001\Services\$($s[0])" /v Start /t REG_DWORD /d 4 /f 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0) { [void]$pos.Add("reg add HKLM\SYSTEM\CurrentControlSet\Services\$($s[0]) /v Start /t REG_DWORD /d 4 /f") }
            $nSvc++
        }
        foreach ($t in @($i.tarefas)) {
            if (-not $t) { continue }
            $nTf += [int](Remover-Tarefa $t | Select-Object -Last 1)
            # garantia: desliga de novo no fim da instalação (se a tarefa existir)
            if ($t -like '*\*') { [void]$pos.Add("schtasks /Change /TN `"\$t`" /Disable") }
        }
        foreach ($c in @($i.pos)) { if ($c) { [void]$pos.Add($c) } }
    }
    foreach ($id in ($sel | Where-Object { $_ -like 'svc:*' })) { Set-Reg SYS "ControlSet001\Services\$($id.Substring(4))" Start 4; $nSvc++ }
    Log "  $nReg valores de registro, $nSvc serviços desligados, $nTf tarefas apagadas"

    # 6c. especiais
    if (Especial 'onedrive') {
        Del-RegValue USER "$CU\Run" OneDriveSetup
        foreach ($f in "$mount\Windows\SysWOW64\OneDriveSetup.exe", "$mount\Windows\System32\OneDriveSetup.exe") { [void](Apagar $f) }
        Del-RegKey SOFT 'Classes\CLSID\{018D5C66-4533-4307-9B53-224DE2ED1FE6}'
        Log '  - OneDrive'
    }
    if (Especial 'edge') {
        foreach ($d in 'Edge', 'EdgeUpdate', 'EdgeCore') { [void](Apagar "$mount\Program Files (x86)\Microsoft\$d") }
        foreach ($l in "$mount\Users\Public\Desktop\Microsoft Edge.lnk",
                       "$mount\ProgramData\Microsoft\Windows\Start Menu\Programs\Microsoft Edge.lnk",
                       "$mount\Users\Default\AppData\Roaming\Microsoft\Internet Explorer\Quick Launch\Microsoft Edge.lnk",
                       "$mount\Users\Default\AppData\Roaming\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar\Microsoft Edge.lnk") { [void](Apagar $l) }
        foreach ($k in 'Microsoft\Windows\CurrentVersion\Uninstall\Microsoft Edge', 'WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Microsoft Edge',
                       'WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Microsoft Edge Update', 'WOW6432Node\Microsoft\EdgeUpdate', 'Microsoft\EdgeUpdate\Clients') { Del-RegKey SOFT $k }
        & reg.exe add 'HKLM\LS_SOFT\Microsoft\EdgeUpdate' /v DoNotUpdateToEdgeWithChromium /t REG_DWORD /d 1 /f 2>&1 | Out-Null
        Log '  - Microsoft Edge (o WebView2 será instalado à parte pro Light Studio)'
    }
    if (Especial 'defender') {
        Del-RegValue SOFT 'Microsoft\Windows\CurrentVersion\Run' SecurityHealth
        Del-RegKey SOFT 'Classes\*\shellex\ContextMenuHandlers\EPP'
        Del-RegKey SOFT 'Classes\Directory\shellex\ContextMenuHandlers\EPP'
        Del-RegKey SOFT 'Classes\Drive\shellex\ContextMenuHandlers\EPP'
        Log '  - Windows Defender desligado (serviços, políticas, tarefas, menu do botão direito)'
    }
    if (Especial 'defender_arquivos') {
        foreach ($d in "$mount\Program Files\Windows Defender", "$mount\Program Files (x86)\Windows Defender",
                       "$mount\Program Files\Windows Defender Advanced Threat Protection", "$mount\ProgramData\Microsoft\Windows Defender\Platform") {
            if (Apagar $d) { Log "  - $($d.Replace($mount, ''))" }
        }
    }
    if (Especial 'objetos3d') {
        foreach ($k in 'Microsoft\Windows\CurrentVersion\Explorer\MyComputer\NameSpace\{0DB7E03F-FC29-4DC6-9020-FF41B59E513A}',
                       'WOW6432Node\Microsoft\Windows\CurrentVersion\Explorer\MyComputer\NameSpace\{0DB7E03F-FC29-4DC6-9020-FF41B59E513A}') { Del-RegKey SOFT $k }
    }
    if (Especial 'layout') {
        $shell = "$mount\Users\Default\AppData\Local\Microsoft\Windows\Shell"
        New-Item -ItemType Directory -Path $shell -Force | Out-Null
        $xml = @'
<LayoutModificationTemplate xmlns="http://schemas.microsoft.com/Start/2014/LayoutModification" xmlns:defaultlayout="http://schemas.microsoft.com/Start/2014/FullDefaultLayout" xmlns:start="http://schemas.microsoft.com/Start/2014/StartLayout" xmlns:taskbar="http://schemas.microsoft.com/Start/2014/TaskbarLayout" Version="1">
  <LayoutOptions StartTileGroupCellWidth="6" />
  <DefaultLayoutOverride>
    <StartLayoutCollection>
      <defaultlayout:StartLayout GroupCellWidth="6" />
    </StartLayoutCollection>
  </DefaultLayoutOverride>
  <CustomTaskbarLayoutCollection PinListPlacement="Replace">
    <defaultlayout:TaskbarLayout>
      <taskbar:TaskbarPinList>
        <taskbar:DesktopApp DesktopApplicationLinkPath="%APPDATA%\Microsoft\Windows\Start Menu\Programs\System Tools\File Explorer.lnk" />
        <taskbar:DesktopApp DesktopApplicationLinkPath="%ALLUSERSPROFILE%\Microsoft\Windows\Start Menu\Programs\Light Studio.lnk" />
      </taskbar:TaskbarPinList>
    </defaultlayout:TaskbarLayout>
  </CustomTaskbarLayoutCollection>
</LayoutModificationTemplate>
'@
        [IO.File]::WriteAllText("$shell\LayoutModification.xml", $xml, (New-Object Text.UTF8Encoding $false))
        Log '  + Iniciar e barra zerados'
    }

    # 6d. identidade + Light Studio dentro do Windows
    Set-Reg SOFT "$CUS\OEMInformation" Manufacturer 'Light Windows - QG.Digital' 'REG_SZ'
    Set-Reg SOFT "$CUS\OEMInformation" Model 'Light Windows 10 - desenvolvido por Felipe Indejejczak' 'REG_SZ'
    Set-Reg SOFT "$CUS\OEMInformation" SupportURL 'https://felqgdigital.com.br/' 'REG_SZ'
    $LW = "$mount\LightWindows"
    New-Item -ItemType Directory -Path $LW -Force | Out-Null
    if ($cfg.payload -and (Test-Path $cfg.payload)) {
        Log '  + Light Studio e pacote'
        & robocopy.exe $cfg.payload $LW /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP /XD visual lively wallpaper_animado /XF autounattend.xml primeiro_login.cmd | Out-Null
    }
    if ((Especial 'wallpaper') -and (Test-Path "$LW\wallpaper.jpg")) {
        $wpDir = "$mount\Windows\Web\Wallpaper\LightWindows"
        New-Item -ItemType Directory -Path $wpDir -Force | Out-Null
        Copy-Item "$LW\wallpaper.jpg" "$wpDir\light_windows.jpg" -Force
        $wp = 'C:\Windows\Web\Wallpaper\LightWindows\light_windows.jpg'
        Set-Reg USER 'Control Panel\Desktop' Wallpaper $wp 'REG_SZ'
        Set-Reg USER 'Control Panel\Desktop' WallpaperStyle '10' 'REG_SZ'
        Set-Reg USER 'Control Panel\Desktop' JPEGImportQuality 100
        Set-Reg SOFT "$CUS\PersonalizationCSP" LockScreenImagePath $wp 'REG_SZ'
        Set-Reg SOFT "$CUS\PersonalizationCSP" LockScreenImageUrl $wp 'REG_SZ'
        Set-Reg SOFT "$CUS\PersonalizationCSP" LockScreenImageStatus 1
        Set-Reg SOFT "$CUS\PersonalizationCSP" DesktopImagePath $wp 'REG_SZ'
        Set-Reg SOFT "$CUS\PersonalizationCSP" DesktopImageUrl $wp 'REG_SZ'
        Set-Reg SOFT "$CUS\PersonalizationCSP" DesktopImageStatus 1
        Log '  + papel de parede fixo (sem animação)'
    }
    $VIS = if ($cfg.payload) { Join-Path $cfg.payload 'visual' } else { $null }
    if ($VIS -and (Test-Path $VIS)) {
        $fotos = "$mount\ProgramData\Microsoft\User Account Pictures"
        if (Test-Path "$VIS\contas") {
            Get-ChildItem "$VIS\contas" -File | ForEach-Object {
                $dst = Join-Path $fotos $_.Name
                if (Test-Path $dst) { Posse $dst }
                Copy-Item $_.FullName $dst -Force -ErrorAction SilentlyContinue
            }
            Set-Reg SOFT "$CUS\Policies\Explorer" UseDefaultTile 1
        }
        if (Test-Path "$VIS\oem_logo.bmp") {
            Copy-Item "$VIS\oem_logo.bmp" "$mount\Windows\System32\oemlogo.bmp" -Force
            Set-Reg SOFT "$CUS\OEMInformation" Logo 'C:\Windows\System32\oemlogo.bmp' 'REG_SZ'
        }
    }
    Set-Reg USER "$CU\Explorer\Accent" AccentColorMenu '0xFF4CB8FF'
    Set-Reg USER 'Software\Microsoft\Windows\DWM' AccentColor '0xFF4CB8FF'
    Set-Reg USER 'Software\Microsoft\Windows\DWM' ColorPrevalence 0

    # WebView2: a interface do Light Studio precisa (independe do navegador Edge)
    $wv = "$LW\MicrosoftEdgeWebView2RuntimeInstallerX64.exe"
    if (-not (Test-Path $wv)) {
        try { Baixar 'https://go.microsoft.com/fwlink/?linkid=2124701' $wv; Log '  + WebView2 (instalador offline)' }
        catch {
            Log '  aviso: sem o WebView2 offline; tentando o instalador pequeno'
            try { Baixar 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' "$LW\MicrosoftEdgeWebview2Setup.exe" } catch {}
        }
    }

    # primeiro login: abre o Light Studio
    $iniciar = @(
        '@echo off',
        'title Light Windows',
        'echo [%time%] iniciar.cmd inicio >> C:\LightWindows\iniciar.log',
        'echo.> C:\LightWindows\logou.flag',
        'if exist "C:\LightWindows\aguarde.ps1" if not exist "C:\LightWindows\auto_instalado.flag" start "" powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "C:\LightWindows\aguarde.ps1"',
        'echo [%time%] checando WebView2 >> C:\LightWindows\iniciar.log',
        'reg query "HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" /v pv >nul 2>&1 || (',
        '  if exist "C:\LightWindows\MicrosoftEdgeWebView2RuntimeInstallerX64.exe" "C:\LightWindows\MicrosoftEdgeWebView2RuntimeInstallerX64.exe" /silent /install',
        '  if exist "C:\LightWindows\MicrosoftEdgeWebview2Setup.exe" "C:\LightWindows\MicrosoftEdgeWebview2Setup.exe" /silent /install',
        ')',
        $(if (@($pos | Where-Object { $_ -like 'compact *' }).Count) { 'if not exist "C:\LightWindows\compactos.ok" (echo.> "C:\LightWindows\compactos.ok" & start "Light Windows - comprimindo" /min /low cmd /c compact /compactos:always)' } else { 'rem' }),
        'echo [%time%] abrindo Light Studio >> C:\LightWindows\iniciar.log',
        'if exist "C:\LightWindows\LightStudio\LightStudio.exe" powershell -NoProfile -WindowStyle Hidden -Command "Start-Process ''C:\LightWindows\LightStudio\LightStudio.exe'' -Verb RunAs"'
    )
    [IO.File]::WriteAllLines("$LW\iniciar.cmd", [string[]]$iniciar, [Text.Encoding]::ASCII)
    # vigia do 1º uso (v2.0.3): se o "Um momento..." travar (conta temporária defaultuser0 presa), reinicia
    # o PC UMA vez, que é o que destrava. Depois do 1º login apaga o defaultuser0 que sobrar e se apaga.
    # Só é agendado com usuário automático (ver o SetupComplete): sem ele a pessoa digita nome e senha
    # nas telas do Windows e um reinício no meio atrapalharia.
    $vigia = @(
        '# Light Windows - vigia do primeiro uso (gerado pelo Light Studio). QG.Digital - Felipe Indejejczak',
        '$LW = ''C:\LightWindows''',
        'function L($t) { Add-Content -Path "$LW\vigia.log" -Value ("[{0}] {1}" -f (Get-Date -Format ''dd/MM HH:mm:ss''), $t) }',
        'function Limpar {',
        '  Start-Sleep -Seconds 60',
        '  $d = Get-LocalUser -Name ''defaultuser0'' -ErrorAction SilentlyContinue',
        '  if ($d) {',
        '    $emUso = Get-CimInstance Win32_Process -Filter "Name=''explorer.exe''" -ErrorAction SilentlyContinue | Where-Object { (Invoke-CimMethod -InputObject $_ -MethodName GetOwner -ErrorAction SilentlyContinue).User -eq ''defaultuser0'' }',
        '    if (-not $emUso) {',
        '      Remove-LocalUser -Name ''defaultuser0'' -ErrorAction SilentlyContinue',
        '      Get-CimInstance Win32_UserProfile -ErrorAction SilentlyContinue | Where-Object { $_.LocalPath -like ''*\defaultuser0*'' -and -not $_.Loaded } | Remove-CimInstance -ErrorAction SilentlyContinue',
        '      L ''defaultuser0 apagado''',
        '    }',
        '  }',
        '  & schtasks.exe /Delete /TN ''LightWindows\Vigia'' /F | Out-Null',
        '  L ''vigia terminou e se apagou''',
        '}',
        'L ''vigia inicio''',
        '$fim = (Get-Date).AddMinutes(12)',
        'while ((Get-Date) -lt $fim) {',
        '  if (Test-Path "$LW\logou.flag") { L ''alguem entrou no Windows''; Limpar; exit }',
        '  Start-Sleep -Seconds 15',
        '}',
        'if (Test-Path "$LW\vigia_reiniciou.flag") { L ''12 min sem login, mas ja reiniciou uma vez: nao reinicia de novo''; exit }',
        'New-Item "$LW\vigia_reiniciou.flag" -ItemType File -Force | Out-Null',
        'L ''12 min sem login (provavel trava no Um momento): reiniciando''',
        '& shutdown.exe /r /f /t 10 /c "Light Windows: terminando a instalacao, o PC vai reiniciar."'
    )
    [IO.File]::WriteAllLines("$LW\vigia.ps1", [string[]]$vigia, (New-Object Text.UTF8Encoding $true))
    if (Test-Path "$LW\LightStudio\LightStudio.exe") {
        $ico = 'C:\LightWindows\LightStudio\LightStudio.exe,0'
        Novo-Atalho "$mount\Users\Public\Desktop\Light Studio.lnk" 'C:\LightWindows\LightStudio\LightStudio.exe' $ico
        New-Item -ItemType Directory -Path "$mount\ProgramData\Microsoft\Windows\Start Menu\Programs" -Force | Out-Null
        Novo-Atalho "$mount\ProgramData\Microsoft\Windows\Start Menu\Programs\Light Studio.lnk" 'C:\LightWindows\LightStudio\LightStudio.exe' $ico
    }
    Set-Reg SOFT "$CUS\RunOnce" 'LightWindows' 'C:\LightWindows\iniciar.cmd' 'REG_SZ'

    # SetupComplete: roda como SYSTEM no fim da instalação, antes do primeiro login
    $sc = @('@echo off', 'set LOG=C:\LightWindows\setupcomplete.log', 'echo Light Windows %date% %time% > %LOG%')
    # WebView2 NAO fica aqui (v2.0.3): quem instala e o iniciar.cmd, depois da tela de aguarde
    $n = 0
    foreach ($c in $pos) { if ($c -like 'compact *') { continue }; $n++; $sc += "echo [%time%] passo $n inicio >> %LOG%"; $sc += "$c >> %LOG% 2>&1"; $sc += "echo [%time%] passo $n fim >> %LOG%" }
    # conta do usuário automático: administrador, senha que não vence e o acerto do 1º login (ver lightstudio\unattend.py)
    # vigia do 1º uso: só com usuário automático (o conta_light.ps1 existe e ainda não rodou)
    $sc += 'if exist "C:\LightWindows\conta_light.ps1" schtasks /Create /TN "LightWindows\Vigia" /SC ONSTART /RU SYSTEM /RL HIGHEST /F /TR "powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\LightWindows\vigia.ps1" >> %LOG% 2>&1'
    $sc += 'if exist "C:\LightWindows\conta_light.ps1" schtasks /Run /TN "LightWindows\Vigia" >> %LOG% 2>&1'
    $sc += 'echo [%time%] inicio conta >> %LOG%'
    $sc += 'if exist "C:\LightWindows\conta_light.ps1" powershell -NoProfile -ExecutionPolicy Bypass -File "C:\LightWindows\conta_light.ps1" >> %LOG% 2>&1'
    $sc += 'echo [%time%] fim conta >> %LOG%'
    $sc += 'echo pronto %date% %time% >> %LOG%'
    New-Item -ItemType Directory -Path "$mount\Windows\Setup\Scripts" -Force | Out-Null
    [IO.File]::WriteAllLines("$mount\Windows\Setup\Scripts\SetupComplete.cmd", [string[]]$sc, [Text.Encoding]::ASCII)

    # o que foi tirado (o painel mostra e não oferece de novo o que já não existe)
    @{ criado = (Get-Date).ToString('s'); modo = $cfg.modo; perfil = $cfg.perfil; removidos = $sel } | ConvertTo-Json -Depth 3 |
        Set-Content -Path "$LW\iso_info.json" -Encoding UTF8
    Unload-Hives
    Log 'Registro salvo.'

    # ------------------------------------------------------------------ 7
    Etapa 7 'Instalador: visual e requisitos'
    $bm = Join-Path $W 'bootmount'
    $bootWim = Join-Path $isoDir 'sources\boot.wim'
    try {
        New-Item -ItemType Directory -Path $bm -Force | Out-Null
        Mount-WindowsImage -ImagePath $bootWim -Index 2 -Path $bm | Out-Null
        if (Especial 'requisitos') {
            & reg.exe load 'HKLM\LS_BOOTSYS' "$bm\Windows\System32\config\SYSTEM" 2>&1 | Out-Null
            foreach ($v in 'BypassTPMCheck', 'BypassSecureBootCheck', 'BypassRAMCheck', 'BypassStorageCheck', 'BypassCPUCheck') {
                & reg.exe add 'HKLM\LS_BOOTSYS\Setup\LabConfig' /v $v /t REG_DWORD /d 1 /f 2>&1 | Out-Null
            }
            [gc]::Collect(); Start-Sleep -Seconds 1
            & reg.exe unload 'HKLM\LS_BOOTSYS' 2>&1 | Out-Null
            Log '  + sem checagem de TPM/Secure Boot'
        }
        if ($VIS -and (Test-Path $VIS)) {
            Add-Type -AssemblyName System.Drawing
            $fonteFundo = if (Test-Path "$VIS\background.bmp") { "$VIS\background.bmp" } elseif (Test-Path "$LW\wallpaper.jpg") { "$LW\wallpaper.jpg" } else { $null }
            if ($fonteFundo) {
                $formatos = @{ '.bmp' = [System.Drawing.Imaging.ImageFormat]::Bmp; '.png' = [System.Drawing.Imaging.ImageFormat]::Png; '.jpg' = [System.Drawing.Imaging.ImageFormat]::Jpeg }
                foreach ($alvo in "$bm\sources\background.bmp", "$bm\sources\background_cli.bmp", "$bm\sources\background_cli.png",
                                  "$bm\Windows\System32\setup.bmp", "$bm\Windows\System32\winpe.jpg", "$bm\Windows\System32\winpe.bmp") {
                    if (Test-Path $alvo) {
                        Posse $alvo
                        $img = [System.Drawing.Image]::FromFile($fonteFundo)
                        $img.Save($alvo, $formatos[[IO.Path]::GetExtension($alvo).ToLower()]); $img.Dispose()
                    }
                }
            }
            if (-not (Test-Path "$VIS\spwizimg.dll") -and $cfg.python -and (Test-Path "$VIS\patch_spwizimg.py")) {
                & $cfg.python "$VIS\patch_spwizimg.py" "$bm\sources\spwizimg.dll" "$VIS\spwizimg.dll" "$VIS\instalador" 2>&1 | ForEach-Object { Log "  $_" }
            }
            if (Test-Path "$VIS\spwizimg.dll") {
                foreach ($alvo in "$bm\sources\spwizimg.dll", (Join-Path $isoDir 'sources\spwizimg.dll')) {
                    if (Test-Path $alvo) { Posse $alvo; Copy-Item "$VIS\spwizimg.dll" $alvo -Force }
                }
            }
            if (Test-Path "$VIS\background.bmp") { Copy-Item "$VIS\background.bmp" (Join-Path $isoDir 'sources\background.bmp') -Force -ErrorAction SilentlyContinue }
            Log '  + telas do instalador com a cara do Light Windows'
        }
        Dismount-WindowsImage -Path $bm -Save | Out-Null
    } catch {
        Log "  não deu pra mexer no instalador: $($_.Exception.Message)"
        try { & reg.exe unload 'HKLM\LS_BOOTSYS' 2>&1 | Out-Null } catch {}
        try { Dismount-WindowsImage -Path $bm -Discard | Out-Null } catch {}
    }

    # ------------------------------------------------------------------ 8
    Etapa 8 'Limpando backups de atualização (demora)'
    if (Especial 'winsxs') {
        & dism.exe "/Image:$mount" /Cleanup-Image /StartComponentCleanup /ResetBase 2>&1 | Select-Object -Last 2 | ForEach-Object { Log "  $_" }
    } else { Log '  (pulado)' }

    # ------------------------------------------------------------------ 9
    Etapa 9 'Salvando e comprimindo (a parte mais longa)'
    Dismount-WindowsImage -Path $mount -Save | Out-Null
    if (Especial 'esd') { $dest = "$isoDir\sources\install.esd"; $ct = 'recovery' }
    else                { $dest = "$isoDir\sources\install.wim"; $ct = 'max' }
    foreach ($v in "$isoDir\sources\install.esd", "$isoDir\sources\install.wim") { if (Test-Path $v) { Remove-Item $v -Force } }
    & dism.exe /Export-Image "/SourceImageFile:$selWim" /SourceIndex:1 "/DestinationImageFile:$dest" "/Compress:$ct" /CheckIntegrity 2>&1 | Select-Object -Last 1 | ForEach-Object { Log "  $_" }
    if ($LASTEXITCODE -ne 0) { throw "dism /Export-Image falhou (código $LASTEXITCODE)" }
    Remove-Item $selWim -Force
    Log ('  {0}: {1:N2} GB' -f (Split-Path $dest -Leaf), ((Get-Item $dest).Length / 1GB))

    # ------------------------------------------------------------------ 10
    Etapa 10 'Gerando a ISO'
    $un = if ($cfg.payload) { Join-Path $cfg.payload 'autounattend.xml' } else { $null }
    if ($un -and (Test-Path $un)) {
        Copy-Item $un (Join-Path $isoDir 'autounattend.xml') -Force
        Log '  + respostas automáticas (o disco continua manual: ninguém formata o HD errado)'
    }
    # o PowerShell 5 some com argumento vazio ("") ao chamar outro programa: só passa -AppExe/-Python se tiver valor
    $oArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'oscdimg.ps1'),
               '-Pasta', $isoDir, '-Saida', $cfg.saida, '-Rotulo', $cfg.rotulo, '-Log', $logFile)
    if ($cfg.appExe) { $oArgs += @('-AppExe', $cfg.appExe) }
    if ($cfg.python) { $oArgs += @('-Python', $cfg.python) }
    & powershell.exe @oArgs | Out-Null
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $cfg.saida)) { throw 'Não deu pra gerar a ISO (oscdimg). Rode "Continuar ISO.cmd" depois de instalar o Windows ADK.' }
    Remove-Item $isoDir, $mount, $bm -Recurse -Force -ErrorAction SilentlyContinue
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
    @{ codigo = $codigo; iso = $(if ($codigo -eq 0) { $cfg.saida } else { $null }) } | ConvertTo-Json |
        Set-Content -Path (Join-Path $W 'status.json') -Encoding UTF8
}
exit $codigo
