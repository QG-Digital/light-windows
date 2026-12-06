# Light Windows - tela de "aguarde" do 1º login (Light Studio)
# Fica por cima de tudo enquanto o Windows termina de se preparar e o Light Studio instala os
# programas automáticos. Troca a mensagem a cada 20 s e fecha sozinha quando:
#   C:\LightWindows\auto_instalado.flag  (o Light Studio terminou a instalação automática)
#   C:\LightWindows\aguarde.fim          (o Light Studio abriu e não tinha nada automático)
#   ou depois de 25 minutos (nunca fica presa). Esc fecha na hora.
# Desenvolvido por Felipe Indejejczak - QG.Digital (MIT)
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$LW = 'C:\LightWindows'
$flags = @("$LW\auto_instalado.flag", "$LW\aguarde.fim")
$maxMin = 25
$trocaSeg = 20

$msgs = @(
    @('Preparando o seu Light Windows', 'Esta etapa demora alguns minutos. Pode deixar o computador ligado e aguardar.'),
    @('Ajustando o Windows', 'Deixando só o essencial pra ele ficar leve e rápido.'),
    @('Instalando os seus programas', 'Os programas escolhidos estão sendo baixados e instalados sozinhos.'),
    @('Quase lá', 'Isso só acontece na primeira vez. Nas próximas, o Windows abre direto.'),
    @('Não desligue o computador', 'Com internet lenta esta etapa pode levar um pouco mais.')
)

$fundoImg = $null
foreach ($c in @('C:\Windows\Web\Wallpaper\LightWindows\light_windows.jpg', "$LW\wallpaper.jpg")) {
    if (Test-Path $c) { try { $fundoImg = [System.Drawing.Image]::FromFile($c); break } catch {} }
}

$corFundo = [System.Drawing.Color]::FromArgb(7, 10, 20)
$corTexto = [System.Drawing.Color]::FromArgb(240, 244, 255)
$corSub = [System.Drawing.Color]::FromArgb(170, 182, 210)
$corAzul = [System.Drawing.Color]::FromArgb(76, 184, 255)

$forms = @()
$principal = $null
foreach ($tela in [System.Windows.Forms.Screen]::AllScreens) {
    $f = New-Object System.Windows.Forms.Form
    $f.FormBorderStyle = 'None'
    $f.StartPosition = 'Manual'
    $f.Bounds = $tela.Bounds
    $f.TopMost = $true
    $f.ShowInTaskbar = $tela.Primary
    $f.BackColor = $corFundo
    $f.Text = 'Light Windows'
    $f.KeyPreview = $true
    $f.Add_Shown({ $this.Activate() })
    $f.Add_KeyDown({ if ($_.KeyCode -eq 'Escape') { foreach ($x in $script:forms) { $x.Close() } } })
    if ($fundoImg) {
        $f.BackgroundImage = $fundoImg
        $f.BackgroundImageLayout = 'Zoom'
    }
    # camada escura por cima da imagem pra o texto ficar legível
    $vel = New-Object System.Windows.Forms.Panel
    $vel.Dock = 'Fill'
    $vel.BackColor = [System.Drawing.Color]::FromArgb(215, 7, 10, 20)
    $f.Controls.Add($vel)
    if ($tela.Primary -or -not $principal) {
        $w = $tela.Bounds.Width
        $h = $tela.Bounds.Height
        $titulo = New-Object System.Windows.Forms.Label
        $titulo.AutoSize = $false
        $titulo.TextAlign = 'MiddleCenter'
        $titulo.ForeColor = $corTexto
        $titulo.BackColor = [System.Drawing.Color]::Transparent
        $titulo.Font = New-Object System.Drawing.Font('Segoe UI Semibold', [Math]::Max(22, [int]($h / 26)))
        $titulo.SetBounds(0, [int]($h * 0.36), $w, [int]($h * 0.11))
        $sub = New-Object System.Windows.Forms.Label
        $sub.AutoSize = $false
        $sub.TextAlign = 'TopCenter'
        $sub.ForeColor = $corSub
        $sub.BackColor = [System.Drawing.Color]::Transparent
        $sub.Font = New-Object System.Drawing.Font('Segoe UI', [Math]::Max(12, [int]($h / 58)))
        $sub.SetBounds([int]($w * 0.15), [int]($h * 0.48), [int]($w * 0.7), [int]($h * 0.1))
        $pontos = New-Object System.Windows.Forms.Label
        $pontos.AutoSize = $false
        $pontos.TextAlign = 'MiddleCenter'
        $pontos.ForeColor = $corAzul
        $pontos.BackColor = [System.Drawing.Color]::Transparent
        $pontos.Font = New-Object System.Drawing.Font('Segoe UI', [Math]::Max(18, [int]($h / 36)))
        $pontos.SetBounds(0, [int]($h * 0.27), $w, [int]($h * 0.08))
        $rodape = New-Object System.Windows.Forms.Label
        $rodape.AutoSize = $false
        $rodape.TextAlign = 'MiddleCenter'
        $rodape.ForeColor = $corSub
        $rodape.BackColor = [System.Drawing.Color]::Transparent
        $rodape.Font = New-Object System.Drawing.Font('Segoe UI', 10)
        $rodape.SetBounds(0, $h - 60, $w, 30)
        $rodape.Text = 'Light Windows  ·  QG.Digital'
        $vel.Controls.AddRange(@($pontos, $titulo, $sub, $rodape))
        if ($tela.Primary) { $principal = @{ titulo = $titulo; sub = $sub; pontos = $pontos; rodape = $rodape } }
        elseif (-not $principal) { $principal = @{ titulo = $titulo; sub = $sub; pontos = $pontos; rodape = $rodape } }
    }
    $forms += $f
}

$script:forms = $forms
$script:i = 0
$script:t0 = Get-Date
$script:ultTroca = Get-Date
$script:passo = 0
function Mostrar($n) {
    $principal.titulo.Text = $msgs[$n][0]
    $principal.sub.Text = $msgs[$n][1]
}
Mostrar 0

$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 400
$timer.Add_Tick({
    $script:passo = ($script:passo + 1) % 4
    $principal.pontos.Text = @('●  ○  ○', '○  ●  ○', '○  ○  ●', '○  ●  ○')[$script:passo]
    if (((Get-Date) - $script:ultTroca).TotalSeconds -ge $trocaSeg) {
        $script:i = ($script:i + 1) % $msgs.Count
        Mostrar $script:i
        $script:ultTroca = Get-Date
    }
    $min = ((Get-Date) - $script:t0).TotalMinutes
    if ($min -ge 1) { $principal.rodape.Text = 'Light Windows  ·  QG.Digital      (Esc fecha esta tela)' }
    $acabou = $false
    foreach ($fl in $flags) { if (Test-Path $fl) { $acabou = $true } }
    if ($acabou -or $min -ge $maxMin) {
        $timer.Stop()
        foreach ($x in $script:forms) { $x.Close() }
    }
})
$timer.Start()
foreach ($x in $forms) { if ($x -ne $forms[0]) { $x.Show() } }
[System.Windows.Forms.Application]::Run($forms[0])
