# -*- coding: utf-8 -*-
"""Gera LightStudio/dados/catalogo.json (v2): o catálogo de programas do Light Studio (estilo Winhance).

Parte do catálogo v1 (testado em 30/11) e acrescenta categorias e programas.
Campos novos: local (regex do instalador na pasta de instaladores), path (subpastas que vão pro PATH),
atalho (cria atalho na área de trabalho), essencial (aparece no topo da ISO Light).
Desenvolvido por Felipe Indejejczak - QG.Digital
"""
import json
import sys

velho = json.load(open(sys.argv[1], encoding="utf-8"))
destino = sys.argv[2]
itens = {i["id"]: i for i in velho["itens"] if i["id"] not in ("lively", "juliaatendente", "localinsta", "qgsite")}   # sem papel animado; QG.Digital só no rodapé

CATS = ["Navegadores", "Launchers de jogos", "Comunicação", "Programação", "Escritório", "ArtCraft (código aberto)",
        "Mídia", "Criação", "Fotos e PDF", "Calculadora e utilidades", "Compactadores", "Ferramentas", "IA local",
        "Drivers e sistema", "Microsoft Store"]
RECAT = {"Navegador": "Navegadores", "Jogos": "Launchers de jogos", "Escritório": "Escritório",
         "Mídia e criação": "Mídia", "Utilitários": "Ferramentas"}
for i in itens.values():
    i["cat"] = RECAT.get(i["cat"], i["cat"])
    if i["id"].endswith("craft"):
        i["cat"] = "ArtCraft (código aberto)"
        i["atalho"] = True
for i in ("imageglass",):
    itens[i]["cat"] = "Fotos e PDF"
for i in ("7zip", "winrar"):
    itens[i]["cat"] = "Compactadores"
for i in ("obs", "shotcut", "canva", "tiktokstudio"):
    itens[i]["cat"] = "Criação"

# instaladores que já estão na pasta do Felipe (E:\Claude\WindowsCustom\instaladores)
LOCAL = {
    "firefox": r"^FirefoxSetup.*\.exe$", "operagx": r"^OperaGXSetup.*\.exe$", "steam": r"^SteamSetup.*\.exe$",
    "epic": r"^EpicGamesLauncherInstaller.*\.msi$", "battlenet": r"^Battle\.net-Setup.*\.exe$",
    "riot": r"^(LeagueOfLegends_BR|Riot-LoL).*\.exe$", "gdlauncher": r"^GDLauncher-win-setup.*\.exe$",
    "hytale": r"^hytale-launcher-installer.*\.exe$", "geforcenow": r"^GeForceNOW.*\.exe$",
    "artix": r"^ArtixLauncher.*\.exe$", "discord": r"^DiscordSetup.*\.exe$", "betterbird": r"^betterbird-.*\.exe$",
    "python": r"^python-3\.\d+\.\d+-amd64\.exe$", "node": r"^node-v.*-x64\.msi$", "git": r"^Git-.*-64-bit\.exe$",
    "ghcli": r"^gh_.*_windows_amd64\.msi$", "vscode": r"^VSCodeSetup-x64.*\.exe$", "notepadpp": r"^npp\..*\.Installer\.x64\.exe$",
    "vlc": r"^vlc-.*-win64\.exe$", "imageglass": r"^ImageGlass_.*_x64\.msi$", "canva": r"^Canva Setup.*\.exe$",
    "tiktokstudio": r"^tiktok_live_studio.*\.exe$", "7zip": r"^7z\d+-x64\.exe$", "winrar": r"^winrar-x64.*\.exe$",
    "filezilla": r"^FileZilla_.*\.exe$", "bcu": r"^BCUninstaller_.*_setup\.exe$", "syncthing": r"^syncthing-windows-setup.*\.exe$",
    "mcaselector": r"^mcaselector-.*-setup\.exe$", "vcredist": r"^vc_redist\.x64\.exe$", "dotnet8": r"^windowsdesktop-runtime-8.*\.exe$",
    "nvidia": r"^NVIDIA_app.*\.exe$", "mangodisk": r"^MangoDisk-.*-windows\.exe$", "obs": r"^OBS-Studio-.*\.exe$",
    "shotcut": r"^shotcut-win64-.*\.exe$",
}
for k, rx in LOCAL.items():
    if k in itens:
        itens[k]["local"] = rx
for c in ("wordcraft", "gridcraft", "deckcraft", "pdfcraft", "photocraft", "lightcraft", "vectorcraft", "filmcraft",
          "effectcraft", "anicraft", "designcraft", "figcraft", "cadcraft", "soundcraft", "texturecraft", "materialcraft"):
    if c in itens:
        itens[c]["local"] = rf"^{c}-[0-9.]+-windows-x64-portable\.zip$"

# Os instaladores com 'pagina' viram silenciosos quando há o arquivo local
for k, args in {"gdlauncher": "/S /D={DIR}", "hytale": "", "artix": "/S", "betterbird": "/S /InstallDirectoryPath=\"{DIR}\"",
                "filezilla": "/S /user=all /D={DIR}", "canva": "/S", "tiktokstudio": ""}.items():
    if k in itens:
        itens[k]["argsLocal"] = args

itens["python"]["path"] = ["", "Scripts"]
itens["node"]["path"] = [""]
itens["git"]["path"] = ["cmd"]
itens["python"]["nome"] = "Python 3.13"

novos = [
    # ---------------- navegadores
    {"id": "chrome", "nome": "Google Chrome", "cat": "Navegadores", "detect": "^Google Chrome", "tipo": "url", "msi": True,
     "url": "https://dl.google.com/dl/chrome/install/googlechromestandaloneenterprise64.msi", "arquivo": "chrome64.msi",
     "args": "/qn /norestart", "escolhePasta": False, "desc": "Navegador do Google"},
    {"id": "brave", "nome": "Brave", "cat": "Navegadores", "detect": "^Brave", "tipo": "github", "repo": "brave/brave-browser",
     "asset": "^BraveBrowserStandaloneSetup\\.exe$", "args": "--system-level --do-not-launch-chrome", "escolhePasta": False,
     "desc": "Chromium com bloqueador de anúncios"},
    {"id": "opera", "nome": "Opera", "cat": "Navegadores", "detect": "^Opera Stable", "tipo": "url",
     "url": "https://net.geo.opera.com/opera/stable/windows", "arquivo": "OperaSetup.exe",
     "args": "--silent --allusers=1 --launchopera=0 --setdefaultbrowser=0 --installfolder=\"{DIR}\"", "pasta": "Opera", "escolhePasta": True,
     "desc": "Navegador com VPN grátis"},
    {"id": "vivaldi", "nome": "Vivaldi", "cat": "Navegadores", "detect": "^Vivaldi", "tipo": "pagina", "pagina": "https://vivaldi.com/pt-br/download/",
     "desc": "Navegador cheio de opções"},
    {"id": "librewolf", "nome": "LibreWolf", "cat": "Navegadores", "detect": "^LibreWolf", "tipo": "pagina",
     "pagina": "https://librewolf.net/installation/windows/", "desc": "Firefox focado em privacidade"},
    {"id": "edge", "nome": "Microsoft Edge", "cat": "Navegadores", "detect": "^Microsoft Edge$", "tipo": "url", "msi": True,
     "url": "https://go.microsoft.com/fwlink/?LinkID=2093437", "arquivo": "MicrosoftEdgeEnterpriseX64.msi", "args": "/qn /norestart",
     "escolhePasta": False, "desc": "Pra quem quer o Edge de volta"},
    # ---------------- launchers
    {"id": "gog", "nome": "GOG Galaxy", "cat": "Launchers de jogos", "detect": "^GOG GALAXY", "tipo": "url", "esperar": False,
     "url": "https://webinstallers.gog-statics.com/download/GOG_Galaxy_2.0.exe", "arquivo": "GOG_Galaxy_2.0.exe", "args": "",
     "escolhePasta": False, "desc": "Loja da GOG"},
    {"id": "eaapp", "nome": "EA app", "cat": "Launchers de jogos", "detect": "^EA app", "tipo": "url", "esperar": False,
     "url": "https://origin-a.akamaihd.net/EA-Desktop-Client-Download/installer-releases/EAappInstaller.exe",
     "arquivo": "EAappInstaller.exe", "args": "", "escolhePasta": False, "desc": "Jogos da EA (FIFA, Battlefield...)"},
    {"id": "ubisoft", "nome": "Ubisoft Connect", "cat": "Launchers de jogos", "detect": "^Ubisoft Connect", "tipo": "url",
     "url": "https://ubi.li/4vxt9", "arquivo": "UbisoftConnectInstaller.exe", "args": "/S", "escolhePasta": False,
     "desc": "Jogos da Ubisoft"},
    {"id": "prism", "nome": "Prism Launcher", "cat": "Launchers de jogos", "detect": "^Prism Launcher", "tipo": "github",
     "repo": "PrismLauncher/PrismLauncher", "asset": "^PrismLauncher-Windows-MSVC-Setup-[0-9.]+\\.exe$", "args": "/S /D={DIR}",
     "pasta": "PrismLauncher", "escolhePasta": True, "desc": "Minecraft com mods, open source"},
    {"id": "heroic", "nome": "Heroic Games Launcher", "cat": "Launchers de jogos", "detect": "^Heroic", "tipo": "github",
     "repo": "Heroic-Games-Launcher/HeroicGamesLauncher", "asset": "^Heroic-[0-9.]+-Setup-x64\\.exe$", "args": "/S",
     "escolhePasta": False, "desc": "Epic e GOG num launcher open source"},
    # ---------------- comunicação
    {"id": "telegram", "nome": "Telegram", "cat": "Comunicação", "detect": "^Telegram Desktop", "tipo": "github",
     "repo": "telegramdesktop/tdesktop", "asset": "^tsetup-x64\\.[0-9.]+\\.exe$", "args": "/VERYSILENT /NORESTART /DIR=\"{DIR}\"",
     "pasta": "Telegram", "escolhePasta": True, "desc": "Mensageiro"},
    {"id": "whatsapp", "nome": "WhatsApp", "cat": "Comunicação", "detect": "WhatsApp", "tipo": "store", "productid": "9NKSQGP7F2NH",
     "desc": "Pela Microsoft Store"},
    {"id": "thunderbird", "nome": "Thunderbird", "cat": "Comunicação", "detect": "^Mozilla Thunderbird", "tipo": "url",
     "url": "https://download.mozilla.org/?product=thunderbird-latest-ssl&os=win64&lang=pt-BR", "arquivo": "ThunderbirdSetup.exe",
     "args": "/S /InstallDirectoryPath=\"{DIR}\"", "pasta": "Thunderbird", "escolhePasta": True, "desc": "Email"},
    {"id": "zoom", "nome": "Zoom", "cat": "Comunicação", "detect": "^Zoom", "tipo": "url", "msi": True,
     "url": "https://zoom.us/client/latest/ZoomInstallerFull.msi?archType=x64", "arquivo": "ZoomInstallerFull.msi",
     "args": "/qn /norestart", "escolhePasta": False, "desc": "Reuniões"},
    # ---------------- programação
    {"id": "uv", "nome": "uv (Python)", "cat": "Programação", "detect": "^uv$", "tipo": "comando",
     "comando": "irm https://astral.sh/uv/install.ps1 | iex", "desc": "Gerenciador rápido de Python"},
    {"id": "nsis", "nome": "NSIS", "cat": "Programação", "detect": "^Nullsoft Install System", "tipo": "url",
     "url": "https://prdownloads.sourceforge.net/nsis/nsis-3.11-setup.exe?download", "arquivo": "nsis-3.11-setup.exe",
     "args": "/S /D={DIR}", "pasta": "NSIS", "escolhePasta": True, "path": [""], "desc": "Cria instaladores .exe (makensis no PATH)"},
    {"id": "java", "nome": "Java 21 (Temurin)", "cat": "Programação", "detect": "^Eclipse Temurin JDK", "tipo": "github", "msi": True,
     "repo": "adoptium/temurin21-binaries", "asset": "^OpenJDK21U-jdk_x64_windows_hotspot_.*\\.msi$",
     "args": "/qn ADDLOCAL=FeatureMain,FeatureEnvironment,FeatureJarFileRunWith,FeatureJavaHome INSTALLDIR=\"{DIR}\"",
     "pasta": "Java21", "escolhePasta": True, "desc": "Java (Minecraft mods, ferramentas)"},
    {"id": "terminal", "nome": "Windows Terminal", "cat": "Programação", "detect": "Windows Terminal", "tipo": "store",
     "productid": "9N0DX20HK701", "desc": "Terminal com abas"},
    # ---------------- escritório
    {"id": "office365", "nome": "Microsoft 365 (Office oficial)", "cat": "Escritório", "detect": "^Microsoft 365|^Microsoft Office",
     "tipo": "url", "esperar": False,
     "url": "https://c2rsetup.officeapps.live.com/c2r/download.aspx?ProductreleaseID=O365ProPlusRetail&platform=x64&language=pt-br&version=O16GA",
     "arquivo": "OfficeSetup.exe", "args": "", "escolhePasta": False,
     "desc": "Word, Excel, PowerPoint oficiais (precisa de licença/assinatura da Microsoft)"},
    {"id": "onlyoffice", "nome": "ONLYOFFICE", "cat": "Escritório", "detect": "^ONLYOFFICE", "tipo": "github",
     "repo": "ONLYOFFICE/DesktopEditors", "asset": "^DesktopEditors_x64\\.exe$", "args": "/VERYSILENT /NORESTART /DIR=\"{DIR}\"",
     "pasta": "ONLYOFFICE", "escolhePasta": True, "desc": "Office grátis e compatível com .docx/.xlsx"},
    {"id": "libreoffice", "nome": "LibreOffice", "cat": "Escritório", "detect": "^LibreOffice", "tipo": "pagina",
     "pagina": "https://pt-br.libreoffice.org/baixe-ja/libreoffice-novo/", "desc": "Office livre"},
    # ---------------- mídia
    {"id": "mpchc", "nome": "MPC-HC", "cat": "Mídia", "detect": "^MPC-HC", "tipo": "github", "repo": "clsid2/mpc-hc",
     "asset": "^MPC-HC\\.[0-9.]+\\.x64\\.exe$", "args": "/VERYSILENT /NORESTART /DIR=\"{DIR}\"", "pasta": "MPC-HC",
     "escolhePasta": True, "desc": "Player de vídeo leve"},
    {"id": "spotify", "nome": "Spotify", "cat": "Mídia", "detect": "^Spotify", "tipo": "url", "url": "https://download.scdn.co/SpotifySetup.exe",
     "arquivo": "SpotifySetup.exe", "args": "/silent", "escolhePasta": False, "desc": "Música"},
    {"id": "audacity", "nome": "Audacity", "cat": "Mídia", "detect": "^Audacity", "tipo": "github", "repo": "audacity/audacity",
     "asset": "^audacity-win-[0-9.]+-64bit\\.exe$", "args": "/VERYSILENT /NORESTART /DIR=\"{DIR}\"", "pasta": "Audacity",
     "escolhePasta": True, "desc": "Editor de áudio"},
    # ---------------- criação
    {"id": "sharex", "nome": "ShareX", "cat": "Criação", "detect": "^ShareX", "tipo": "github", "repo": "ShareX/ShareX",
     "asset": "^ShareX-[0-9.]+-setup\\.exe$", "args": "/VERYSILENT /NORESTART /DIR=\"{DIR}\"", "pasta": "ShareX",
     "escolhePasta": True, "desc": "Print e gravação de tela"},
    {"id": "krita", "nome": "Krita", "cat": "Criação", "detect": "^Krita", "tipo": "pagina", "pagina": "https://krita.org/pt-br/download/",
     "desc": "Desenho digital"},
    {"id": "gimp", "nome": "GIMP", "cat": "Criação", "detect": "^GIMP", "tipo": "pagina", "pagina": "https://www.gimp.org/downloads/",
     "desc": "Editor de imagens"},
    {"id": "inkscape", "nome": "Inkscape", "cat": "Criação", "detect": "^Inkscape", "tipo": "pagina", "pagina": "https://inkscape.org/release/",
     "desc": "Vetores"},
    {"id": "blender", "nome": "Blender", "cat": "Criação", "detect": "^Blender", "tipo": "pagina", "pagina": "https://www.blender.org/download/",
     "desc": "3D"},
    # ---------------- fotos e pdf
    {"id": "sumatra", "nome": "SumatraPDF", "cat": "Fotos e PDF", "detect": "^SumatraPDF", "tipo": "indice",
     "indice": "https://www.sumatrapdfreader.org/download-free-pdf-viewer", "regex": "/dl/rel/[0-9.]+/SumatraPDF-[0-9.]+-64-install\\.exe",
     "args": "-s -d \"{DIR}\"", "pasta": "SumatraPDF", "escolhePasta": True, "desc": "Leitor de PDF levíssimo"},
    {"id": "jpegview", "nome": "JPEGView", "cat": "Fotos e PDF", "detect": "^JPEGView", "tipo": "github", "msi": True,
     "repo": "sylikc/jpegview", "asset": "^JPEGView64_en-us_[0-9.]+\\.msi$", "args": "/qn /norestart", "escolhePasta": False,
     "desc": "Visualizador de fotos minúsculo"},
    {"id": "fotos_ms", "nome": "Fotos (Microsoft)", "cat": "Fotos e PDF", "detect": "^Microsoft Photos", "tipo": "store",
     "productid": "9WZDNCRFJBH4", "desc": "O app Fotos de volta (precisa da Store)"},
    # ---------------- calculadora e utilidades
    {"id": "qalculate", "nome": "Qalculate!", "cat": "Calculadora e utilidades", "detect": "^Qalculate", "tipo": "github", "msi": True,
     "repo": "Qalculate/libqalculate", "asset": "^qalculate-[0-9.]+-x64\\.msi$", "args": "/qn /norestart", "escolhePasta": False,
     "desc": "Calculadora poderosa (científica, unidades, moedas)"},
    {"id": "calc_ms", "nome": "Calculadora (Microsoft)", "cat": "Calculadora e utilidades", "detect": "Windows Calculator", "tipo": "store",
     "productid": "9WZDNCRFHVN5", "desc": "A calculadora do Windows de volta (precisa da Store)"},
    {"id": "everything", "nome": "Everything", "cat": "Calculadora e utilidades", "detect": "^Everything", "tipo": "indice",
     "indice": "https://www.voidtools.com/downloads/", "regex": "Everything-[0-9.]+\\.x64-Setup\\.exe", "args": "/S /D={DIR}",
     "pasta": "Everything", "escolhePasta": True, "desc": "Acha qualquer arquivo na hora (troca a busca do Windows)"},
    {"id": "powertoys", "nome": "PowerToys", "cat": "Calculadora e utilidades", "detect": "^PowerToys", "tipo": "github",
     "repo": "microsoft/PowerToys", "asset": "^PowerToysSetup-[0-9.]+-x64\\.exe$", "args": "/quiet /norestart", "escolhePasta": False,
     "desc": "Ferramentas da Microsoft (seletor de cor, renomear em massa...)"},
    {"id": "eartrumpet", "nome": "EarTrumpet", "cat": "Calculadora e utilidades"},
    # ---------------- compactadores
    {"id": "peazip", "nome": "PeaZip", "cat": "Compactadores", "detect": "^PeaZip", "tipo": "github", "repo": "peazip/PeaZip",
     "asset": "^peazip-[0-9.]+\\.WIN64\\.exe$", "args": "/VERYSILENT /NORESTART /DIR=\"{DIR}\"", "pasta": "PeaZip",
     "escolhePasta": True, "desc": "Abre tudo, open source"},
    # ---------------- ferramentas
    {"id": "rufus", "nome": "Rufus", "cat": "Ferramentas", "detect": "^Rufus", "tipo": "portatil", "repo": "pbatard/rufus",
     "asset": "^rufus-[0-9.]+\\.exe$", "pasta": "Rufus", "escolhePasta": True, "atalho": True, "desc": "Grava ISO no pendrive"},
    {"id": "ventoy", "nome": "Ventoy", "cat": "Ferramentas", "detect": "^Ventoy", "tipo": "github-zip", "repo": "ventoy/Ventoy",
     "asset": "^ventoy-[0-9.]+-windows\\.zip$", "exe": "Ventoy2Disk", "pasta": "Ventoy", "escolhePasta": True, "atalho": True,
     "desc": "Pendrive com várias ISOs"},
    {"id": "cpuz", "nome": "CPU-Z", "cat": "Ferramentas", "detect": "^CPUID CPU-Z", "tipo": "pagina", "pagina": "https://www.cpuid.com/softwares/cpu-z.html",
     "desc": "Detalhes do processador e memória"},
    {"id": "hwinfo", "nome": "HWiNFO", "cat": "Ferramentas", "detect": "^HWiNFO", "tipo": "pagina", "pagina": "https://www.hwinfo.com/download/",
     "desc": "Sensores e temperaturas"},
    {"id": "crystaldisk", "nome": "CrystalDiskInfo", "cat": "Ferramentas", "detect": "^CrystalDiskInfo", "tipo": "pagina",
     "pagina": "https://crystalmark.info/en/software/crystaldiskinfo/", "desc": "Saúde do HD/SSD"},
    {"id": "qbittorrent", "nome": "qBittorrent", "cat": "Ferramentas", "detect": "^qBittorrent", "tipo": "pagina",
     "pagina": "https://www.qbittorrent.org/download", "desc": "Torrent sem propaganda"},
    {"id": "anydesk", "nome": "AnyDesk", "cat": "Ferramentas", "detect": "^AnyDesk", "tipo": "url", "url": "https://download.anydesk.com/AnyDesk.exe",
     "arquivo": "AnyDesk.exe", "args": "--install \"{DIR}\" --start-with-win --silent --create-shortcuts --create-desktop-icon",
     "pasta": "AnyDesk", "escolhePasta": True, "desc": "Acesso remoto"},
    # ---------------- drivers e sistema
    {"id": "directx", "nome": "DirectX (runtime antigo)", "cat": "Drivers e sistema", "detect": "^DirectX", "tipo": "url",
     "url": "https://download.microsoft.com/download/1/7/1/1718CCC4-6315-4D8E-9543-8E28A4E18C4C/dxwebsetup.exe",
     "arquivo": "dxwebsetup.exe", "args": "/Q", "escolhePasta": False, "desc": "Jogos antigos pedem (d3dx9...)"},
    {"id": "webview2", "nome": "WebView2", "cat": "Drivers e sistema", "detect": "WebView2 Runtime", "tipo": "url",
     "url": "https://go.microsoft.com/fwlink/p/?LinkId=2124703", "arquivo": "MicrosoftEdgeWebview2Setup.exe", "args": "/silent /install",
     "escolhePasta": False, "desc": "Muitos apps modernos precisam (o Light Studio também)"},
    {"id": "intel", "nome": "Intel Driver & Support", "cat": "Drivers e sistema", "detect": "^Intel.*Driver.*Support", "tipo": "pagina",
     "pagina": "https://www.intel.com.br/content/www/br/pt/support/detect.html", "desc": "Drivers Intel"},
    {"id": "store_volta", "nome": "Microsoft Store (reinstalar)", "cat": "Microsoft Store", "detect": "^$", "tipo": "comando",
     "comando": "wsreset -i", "desc": "Traz a Store de volta (precisa de internet)"},
]
for n in novos:
    if n["id"] in itens:
        itens[n["id"]].update({k: v for k, v in n.items() if k in ("cat",)})
        continue
    n.setdefault("padrao", False)
    n.setdefault("desc", "")
    itens[n["id"]] = n

# o que vem marcado no perfil "essencial" (sugestão da ISO Light)
ESSENCIAL = {"firefox", "7zip", "vlc", "imageglass", "sumatra", "notepadpp", "qalculate", "vcredist", "dotnet8", "directx"}
for i in itens.values():
    i["essencial"] = i["id"] in ESSENCIAL
    if i["tipo"] in ("github-zip", "portatil"):
        i["atalho"] = True

ordem = {c: n for n, c in enumerate(CATS)}
lista = sorted(itens.values(), key=lambda i: (ordem.get(i["cat"], 99), i["nome"].lower()))
cats = [c for c in CATS if any(i["cat"] == c for i in lista)]
json.dump({"versao": 2, "categorias": cats, "itens": lista}, open(destino, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(lista), "programas em", len(cats), "categorias")
for c in cats:
    print(" ", c, sum(i["cat"] == c for i in lista))

# a QG.Digital fica só no link do rodapé do Light Studio (não é programa do catálogo)
