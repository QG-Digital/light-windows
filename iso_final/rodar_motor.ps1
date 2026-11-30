# Light Windows - roda o motor como administrador e guarda tudo que aparecer na tela
param([string]$Config)
$pasta = Split-Path $Config
$saida = Join-Path $pasta 'motor_tela.txt'
try { Start-Transcript -Path $saida -Force | Out-Null } catch {}
Write-Host 'Light Windows - construindo a ISO (pode minimizar esta janela)' -ForegroundColor Yellow
try {
    & (Join-Path $PSScriptRoot '..\LightStudio\engine\build_iso.ps1') -Config $Config
} catch {
    Write-Host "ERRO: $($_.Exception.Message)" -ForegroundColor Red
}
try { Stop-Transcript | Out-Null } catch {}
$st = Join-Path $pasta 'status.json'
if (-not (Test-Path $st) -or -not ((Get-Content $st -Raw) -match '"codigo":\s*0')) {
    Write-Host ''
    Write-Host 'Algo deu errado. Tire um print desta janela e mande pra Sol.' -ForegroundColor Red
    Read-Host 'Enter pra fechar'
}
