"""Light Studio - gera o autounattend.xml (respostas automáticas da instalação).

Pula idioma, chave, contrato, região, rede, conta Microsoft e privacidade. Opcional: cria o
usuário local sozinho; a tela de login já mostra ele e pede pra criar a senha no 1º login. NUNCA escolhe o disco: a tela de onde instalar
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
        # Conta declarada no próprio oobeSystem (jeito oficial), SEM entrar sozinho. Antes ela era criada
        # por script no 'specialize' + autologon com senha vazia: a troca do defaultuser0 pra ela falhava e o
        # Windows caía em "Por que meu computador foi reiniciado?". Agora a tela de login mostra o usuário e,
        # sem senha escolhida no Creator, o Windows pede pra criar a senha já no 1º login (o SetupComplete
        # marca "precisa trocar a senha", ver script_usuario()).
        p = escape(senha or "")
        especializar = f"""
    <component name="Microsoft-Windows-Deployment" {_A}>
      <RunSynchronous>
        <RunSynchronousCommand wcm:action="add"><Order>1</Order><Path>reg add HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\OOBE /v BypassNRO /t REG_DWORD /d 1 /f</Path></RunSynchronousCommand>
      </RunSynchronous>
    </component>"""
        oobe_contas = f"""
      <UserAccounts>
        <LocalAccounts>
          <LocalAccount wcm:action="add">
            <Name>{u}</Name>
            <DisplayName>{u}</DisplayName>
            <Group>Administrators</Group>
            <Password><Value>{p}</Value><PlainText>true</PlainText></Password>
          </LocalAccount>
        </LocalAccounts>
      </UserAccounts>"""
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
    """Conteúdo de C:\\LightWindows\\conta_light.ps1. Roda no SetupComplete (SYSTEM), depois que o Windows
    criou a conta e antes da tela de login. Garante administrador (pelo SID, vale em qualquer idioma) e, se
    não teve senha escolhida no Creator, marca "precisa criar a senha": no 1º login a tela já pede."""
    u = (usuario.strip()[:20] or "Light").replace("'", "")
    trocar = "0" if senha else "1"
    return f"""$ErrorActionPreference = 'Continue'
$u = '{u}'
Add-LocalGroupMember -SID 'S-1-5-32-544' -Member $u -ErrorAction SilentlyContinue
net accounts /maxpwage:unlimited | Out-Null      # a senha que a pessoa criar não vence (padrão do Windows: 42 dias)
New-Item 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\PasswordLess\\Device' -Force | Out-Null
Set-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\PasswordLess\\Device' DevicePasswordLessBuildVersion 0 -Type DWord
if ('{trocar}' -eq '1') {{
  # senha vazia + "precisa trocar": na tela de login o Windows pede a senha nova (a atual fica em branco)
  $x = [ADSI]"WinNT://./$u,user"
  $x.SetPassword('')
  $x.UserFlags.Value = $x.UserFlags.Value -band (-bnot 0x10000)   # tira "a senha nunca expira" (bloqueia a troca)
  $x.Put('PasswordExpired', 1)
  $x.SetInfo()
}}
# garante que ninguém entra sozinho
$wl = 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Winlogon'
Set-ItemProperty $wl AutoAdminLogon '0' -ErrorAction SilentlyContinue
Remove-ItemProperty $wl DefaultPassword -ErrorAction SilentlyContinue
Remove-ItemProperty $wl AutoLogonCount -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $MyInvocation.MyCommand.Path -Force -ErrorAction SilentlyContinue
"""
