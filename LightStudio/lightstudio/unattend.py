"""Light Studio - gera o autounattend.xml (respostas automáticas da instalação).

Pula idioma, chave, contrato, região, rede, conta Microsoft e privacidade. Opcional: cria um
usuário local sozinho (sem senha) e entra direto. NUNCA escolhe o disco: a tela de onde instalar
continua manual, pra ninguém formatar o HD errado.
Desenvolvido por Felipe Indejejczak - QG.Digital
"""
from __future__ import annotations

from xml.sax.saxutils import escape

# Chaves GENÉRICAS públicas de instalação (só escolhem a edição; não ativam o Windows)
CHAVES = {"Windows 10 Pro": "VK7JG-NPHTM-C97JM-9MPGT-3V66T", "Windows 10 Home": "YTMG3-N6DKC-DKB77-7M9GH-8HVX7",
          "Windows 10 Education": "YNMGQ-8RYV3-4PGQ3-C8XTP-7CFBY", "Windows 10 Pro Education": "8PTT6-RNW4C-6V7J2-C2D3X-MHBPB",
          "Windows 10 Pro for Workstations": "DXG7C-N36C4-C4HTG-X4T3X-2YV77"}
_A = 'processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS"'


def gerar(edicao: str = "Windows 10 Pro", usuario: str | None = None, senha: str = "", nome_pc: str | None = None) -> str:
    chave = CHAVES.get(edicao, CHAVES["Windows 10 Pro"])
    especializar = ""
    oobe_contas = ""
    if usuario:
        u = escape(usuario.strip()[:20] or "Light")
        p = escape(senha or "")
        # a conta é criada no 'specialize' por C:\\LightWindows\\criar_usuario.ps1 (escrito por script_usuario()),
        # que independe do nome do grupo Administradores em pt-BR e se apaga depois de rodar
        cria = r"powershell -NoProfile -ExecutionPolicy Bypass -File C:\LightWindows\criar_usuario.ps1"
        especializar = f"""
    <component name="Microsoft-Windows-Deployment" {_A}>
      <RunSynchronous>
        <RunSynchronousCommand wcm:action="add"><Order>1</Order><Path>{escape(cria)}</Path></RunSynchronousCommand>
        <RunSynchronousCommand wcm:action="add"><Order>2</Order><Path>reg add HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\OOBE /v BypassNRO /t REG_DWORD /d 1 /f</Path></RunSynchronousCommand>
      </RunSynchronous>
    </component>"""
        oobe_contas = f"""
      <AutoLogon>
        <Enabled>true</Enabled>
        <Username>{u}</Username>
        <Password><Value>{p}</Value><PlainText>true</PlainText></Password>
        <LogonCount>9999999</LogonCount>
      </AutoLogon>"""
        hide_local = "<HideLocalAccountScreen>true</HideLocalAccountScreen>"
    else:
        hide_local = ""
    nome = f"<ComputerName>{escape(nome_pc)}</ComputerName>" if nome_pc else ""
    return f"""<?xml version="1.0" encoding="utf-8"?>
<!--
  Light Windows - respostas automáticas da instalação (gerado pelo Light Studio).
  O disco continua manual. A chave é a GENÉRICA pública da edição (não ativa o Windows).
  Desenvolvido por Felipe Indejejczak - QG.Digital
-->
<unattend xmlns="urn:schemas-microsoft-com:unattend" xmlns:wcm="http://schemas.microsoft.com/WMIConfig/2002/State">
  <settings pass="windowsPE">
    <component name="Microsoft-Windows-International-Core-WinPE" {_A}>
      <SetupUILanguage><UILanguage>pt-BR</UILanguage></SetupUILanguage>
      <InputLocale>0416:00010416</InputLocale>
      <SystemLocale>pt-BR</SystemLocale>
      <UILanguage>pt-BR</UILanguage>
      <UserLocale>pt-BR</UserLocale>
    </component>
    <component name="Microsoft-Windows-Setup" {_A}>
      <UserData>
        <AcceptEula>true</AcceptEula>
        <ProductKey><Key>{chave}</Key><WillShowUI>OnError</WillShowUI></ProductKey>
      </UserData>
      <DynamicUpdate><Enable>false</Enable><WillShowUI>OnError</WillShowUI></DynamicUpdate>
      <ImageInstall><OSImage><WillShowUI>Always</WillShowUI></OSImage></ImageInstall>
    </component>
  </settings>
  <settings pass="specialize">
    <component name="Microsoft-Windows-Shell-Setup" {_A}>
      {nome}
      <TimeZone>E. South America Standard Time</TimeZone>
      <OEMInformation>
        <Manufacturer>Light Windows - QG.Digital</Manufacturer>
        <Model>Light Windows 10 - desenvolvido por Felipe Indejejczak</Model>
        <SupportURL>https://felqgdigital.com.br/</SupportURL>
        <Logo>C:\\Windows\\System32\\oemlogo.bmp</Logo>
      </OEMInformation>
    </component>{especializar}
  </settings>
  <settings pass="oobeSystem">
    <component name="Microsoft-Windows-International-Core" {_A}>
      <InputLocale>0416:00010416</InputLocale>
      <SystemLocale>pt-BR</SystemLocale>
      <UILanguage>pt-BR</UILanguage>
      <UserLocale>pt-BR</UserLocale>
    </component>
    <component name="Microsoft-Windows-Shell-Setup" {_A}>
      <OOBE>
        <HideEULAPage>true</HideEULAPage>
        <HideOEMRegistrationScreen>true</HideOEMRegistrationScreen>
        <HideOnlineAccountScreens>true</HideOnlineAccountScreens>
        <HideWirelessSetupInOOBE>true</HideWirelessSetupInOOBE>
        {hide_local}
        <ProtectYourPC>3</ProtectYourPC>
      </OOBE>{oobe_contas}
      <TimeZone>E. South America Standard Time</TimeZone>
    </component>
  </settings>
</unattend>
"""


def script_usuario(usuario: str, senha: str = "") -> str:
    """Conteúdo de C:\\LightWindows\\criar_usuario.ps1 (vai no pacote da ISO)."""
    u = (usuario.strip()[:20] or "Light").replace("'", "")
    p = (senha or "").replace("'", "''")
    return f"""$ErrorActionPreference = 'Continue'
$u = '{u}'
$p = '{p}'
if ($p) {{ New-LocalUser -Name $u -Password (ConvertTo-SecureString $p -AsPlainText -Force) -PasswordNeverExpires }}
else {{ New-LocalUser -Name $u -NoPassword }}
Add-LocalGroupMember -SID 'S-1-5-32-544' -Member $u
Set-LocalUser -Name $u -PasswordNeverExpires $true
# entra direto toda vez (sem tela de login); quem quiser senha muda depois em Configurações > Contas
$wl = 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Winlogon'
Set-ItemProperty $wl AutoAdminLogon '1'
Set-ItemProperty $wl DefaultUserName $u
Set-ItemProperty $wl DefaultPassword $p
Set-ItemProperty $wl DefaultDomainName $env:COMPUTERNAME
Remove-ItemProperty $wl AutoLogonCount -ErrorAction SilentlyContinue
New-Item 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\PasswordLess\\Device' -Force | Out-Null
Set-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\PasswordLess\\Device' DevicePasswordLessBuildVersion 0 -Type DWord
Remove-Item -LiteralPath $MyInvocation.MyCommand.Path -Force
"""
