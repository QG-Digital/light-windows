"""Acesso ao Windows: registro, pastas conhecidas, discos, RAM.

Fora do Windows (desenvolvimento) devolve dados de exemplo, pra interface poder ser testada.
"""
from __future__ import annotations

import ctypes
import os
import platform
import re
import string
import subprocess

WINDOWS = platform.system() == "Windows"
if WINDOWS:
    import winreg  # type: ignore

# Variáveis que deixam caminhos portáveis entre PCs/usuários diferentes
TOKENS = ["LOCALAPPDATA", "APPDATA", "USERPROFILE", "PROGRAMDATA", "PUBLIC"]


def expandir(caminho: str) -> str:
    """Expande %VARIAVEL% em qualquer sistema (inclusive %PROGRAMFILES(X86)%)."""
    caminho = re.sub(r"%([A-Za-z_][\w()]*)%", lambda m: os.environ.get(m.group(1), m.group(0)), caminho)
    return os.path.expandvars(caminho)


def tokenizar(caminho: str) -> str:
    """C:\\Users\\voce\\AppData\\Roaming\\x -> %APPDATA%\\x"""
    for t in TOKENS:
        v = os.environ.get(t)
        if v and caminho.lower().startswith(v.lower()):
            return f"%{t}%" + caminho[len(v):]
    return caminho


# ---------------------------------------------------------------- programas
_RE_RUNTIME = re.compile(
    r"(Visual C\+\+|\.NET|Windows Desktop Runtime|Update Health|^Update for|KB\d{6,}|Targeting Pack|"
    r"Driver de|PhysX|FrameView|Maintenance Service|Redistributable|^Microsoft Edge$|Python Launcher)",
    re.I)


def programas_instalados() -> list[dict]:
    if not WINDOWS:
        return _exemplo_programas()
    chaves = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", "maquina"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", "maquina"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", "usuario"),
    ]
    vistos, saida = set(), []
    for raiz, sub, escopo in chaves:
        try:
            k = winreg.OpenKey(raiz, sub)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(k)[0]):
            try:
                sk = winreg.OpenKey(k, winreg.EnumKey(k, i))
            except OSError:
                continue

            def val(n, padrao=None):
                try:
                    return winreg.QueryValueEx(sk, n)[0]
                except OSError:
                    return padrao

            nome = val("DisplayName")
            if not nome or val("SystemComponent") == 1 or val("ParentKeyName"):
                continue
            if nome.lower() in vistos:
                continue
            vistos.add(nome.lower())
            saida.append({
                "nome": str(nome).strip(),
                "versao": str(val("DisplayVersion", "") or ""),
                "fabricante": str(val("Publisher", "") or ""),
                "pasta": str(val("InstallLocation", "") or "").strip('"'),
                "tamanhoMB": round((val("EstimatedSize", 0) or 0) / 1024),
                "escopo": escopo,
                "runtime": bool(_RE_RUNTIME.search(str(nome))),
            })
    return sorted(saida, key=lambda p: p["nome"].lower())


# ---------------------------------------------------------------- pastas do usuário
_PASTAS_USUARIO = [
    ("desktop", "Área de Trabalho", "Desktop"),
    ("documentos", "Documentos", "Personal"),
    ("downloads", "Downloads", "{374DE290-123F-4565-9164-39C4925E467B}"),
    ("imagens", "Imagens", "My Pictures"),
    ("videos", "Vídeos", "My Video"),
    ("musicas", "Músicas", "My Music"),
]


def pastas_usuario() -> list[tuple[str, str, str]]:
    """[(id, nome, caminho real)] respeitando redirecionamento (OneDrive etc.)."""
    saida = []
    for pid, nome, valor in _PASTAS_USUARIO:
        caminho = None
        if WINDOWS:
            try:
                k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                   r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
                caminho = expandir(winreg.QueryValueEx(k, valor)[0])
            except OSError:
                caminho = None
        if not caminho:
            caminho = os.path.join(os.path.expanduser("~"), {"documentos": "Documents", "imagens": "Pictures",
                                                            "videos": "Videos", "musicas": "Music"}.get(pid, nome))
        saida.append((pid, nome, caminho))
    return saida


def pasta_documentos() -> str:
    return dict((p[0], p[2]) for p in pastas_usuario())["documentos"]


# ---------------------------------------------------------------- discos / RAM / PC
def discos() -> list[dict]:
    if not WINDOWS:
        return [{"letra": "A:", "nome": "SSD", "totalGB": 477, "livreGB": 157, "sistema": False},
                {"letra": "C:", "nome": "", "totalGB": 119, "livreGB": 7, "sistema": True},
                {"letra": "E:", "nome": "HD", "totalGB": 932, "livreGB": 749, "sistema": False},
                {"letra": "F:", "nome": "HD EXTERNO", "totalGB": 466, "livreGB": 462, "sistema": False}]
    saida = []
    sistema = os.environ.get("SystemDrive", "C:").upper()
    bits = ctypes.windll.kernel32.GetLogicalDrives()
    for i, letra in enumerate(string.ascii_uppercase):
        if not bits & (1 << i):
            continue
        raiz = f"{letra}:\\"
        if ctypes.windll.kernel32.GetDriveTypeW(raiz) not in (2, 3):  # removível ou fixo
            continue
        livre, total = ctypes.c_ulonglong(), ctypes.c_ulonglong()
        if not ctypes.windll.kernel32.GetDiskFreeSpaceExW(raiz, None, ctypes.byref(total), ctypes.byref(livre)):
            continue
        nome = ctypes.create_unicode_buffer(261)
        ctypes.windll.kernel32.GetVolumeInformationW(raiz, nome, 261, None, None, None, None, 0)
        saida.append({"letra": f"{letra}:", "nome": nome.value, "totalGB": round(total.value / 1e9),
                      "livreGB": round(livre.value / 1e9), "sistema": f"{letra}:" == sistema})
    return saida


def ram_gb() -> int:
    if not WINDOWS:
        return 16

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MEMORYSTATUSEX()
    m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return round(m.ullTotalPhys / 1024 ** 3)


def nome_pc() -> str:
    return os.environ.get("COMPUTERNAME") or platform.node()


def eh_admin() -> bool:
    if not WINDOWS:
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def executar_como_admin(exe: str, args: str) -> bool:
    """Abre `exe` pedindo administrador (aviso do UAC). Devolve False se a pessoa recusar."""
    if not WINDOWS:
        return False
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, args, None, 0)
    return int(r) > 32


def rodar(cmd: list[str] | str, **kw) -> subprocess.CompletedProcess:
    flags = 0x08000000 if WINDOWS else 0  # CREATE_NO_WINDOW
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", creationflags=flags, **kw)


def criar_atalho(lnk: str, alvo: str, icone: str | None = None) -> None:
    if not WINDOWS:
        return
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
          f"$s.TargetPath='{alvo}';$s.WorkingDirectory='{os.path.dirname(alvo)}';")
    if icone:
        ps += f"$s.IconLocation='{icone}';"
    ps += "$s.Save()"
    rodar(["powershell", "-NoProfile", "-Command", ps])


# ---------------------------------------------------------------- exemplo (fora do Windows)
def _exemplo_programas() -> list[dict]:
    nomes = ["AION 2", "Battle.net", "BCUninstaller 6.2.0.0", "Betterbird (x64 en-US)", "Canva", "Discord",
             "Epic Games Launcher", "FileZilla 3.71.1", "GDLauncher 2.0.40", "Git", "GitHub CLI", "Hytale Launcher",
             "Júlia Atendente", "League of Legends", "LocalInsta 1.5.4_Definitive_Edition", "MangoDisk",
             "Microsoft Visual Studio Code (User)", "Mozilla Firefox (x64 pt-BR)", "Node.js", "Notepad++ (64-bit x64)",
             "OBS Studio", "Opera GX Stable 140.0.6074.48", "Palworld", "Python 3.12.8 (64-bit)", "Riot Client",
             "Shotcut", "Steam", "Syncthing (Current user)", "TikTok LIVE Studio", "VLC media player",
             "Warcraft III", "WinRAR 7.13 (64-bit)", "WorldBox - God Simulator", "Norland", "Spore",
             "Microsoft Visual C++ v14 Redistributable (x64) - 14.51.36247", "NVIDIA App 11.0.5.420",
             "Artix Game Launcher 2.2.0", "spacedesk Windows DRIVER", "Settlement Survival", "StarCraft"]
    return [{"nome": n, "versao": "", "fabricante": "", "pasta": "", "tamanhoMB": 0, "escopo": "maquina",
             "runtime": bool(_RE_RUNTIME.search(n))} for n in nomes]


# ---------------------------------------------------------------- bibliotecas de programação
def _json_de(cmd: list[str] | str, timeout=90, shell=False):
    import json as _json
    try:
        r = rodar(cmd, timeout=timeout, shell=shell)
        texto = r.stdout.strip()
        inicio = min([i for i in (texto.find("["), texto.find("{")) if i >= 0], default=-1)
        return _json.loads(texto[inicio:]) if inicio >= 0 else None
    except Exception:
        return None


def pythons_instalados() -> list[str]:
    """Todos os python.exe que o lançador `py` conhece (ou o do PATH)."""
    achados = []
    r = None
    try:
        r = rodar(["py", "-0p"], timeout=20)
    except Exception:
        pass
    if r and r.returncode == 0:
        for linha in r.stdout.splitlines():
            m = re.search(r"([A-Za-z]:\\.+?python(w)?\.exe)", linha, re.I)
            if m and os.path.isfile(m.group(1)):
                achados.append(m.group(1))
    if not achados:
        for exe in ("python", "python3"):
            caminho = shutil_which(exe)
            if caminho and "WindowsApps" not in caminho:
                achados.append(caminho)
                break
    return achados


def shutil_which(exe):
    import shutil
    return shutil.which(exe)


def bibliotecas() -> dict:
    """{'python': [{nome, versao}], 'node': [{nome, versao}]} só com o que foi instalado por você
    (pacotes que são dependência de outro voltam sozinhos)."""
    ignorar_py = {"pip", "setuptools", "wheel", "pip-review"}
    py, vistos = [], set()
    for exe in pythons_instalados()[:4]:
        lista = _json_de([exe, "-m", "pip", "list", "--not-required", "--format=json",
                          "--disable-pip-version-check"]) or []
        for p in lista:
            n = p.get("name", "")
            if n and n.lower() not in ignorar_py and n.lower() not in vistos:
                vistos.add(n.lower())
                py.append({"nome": n, "versao": p.get("version", "")})
    node = []
    if shutil_which("npm") or shutil_which("npm.cmd"):
        dados = _json_de("npm ls -g --depth=0 --json", shell=True) or {}
        for n, info in (dados.get("dependencies") or {}).items():
            if n not in ("npm", "corepack"):
                node.append({"nome": n, "versao": (info or {}).get("version", "")})
    if not WINDOWS and not py:   # dados de exemplo pra testar a interface fora do Windows
        py = [{"nome": n, "versao": v} for n, v in [("requests", "2.32.3"), ("pywebview", "6.2.1"), ("pandas", "2.2.3"),
              ("openpyxl", "3.1.5"), ("flask", "3.1.0"), ("selenium", "4.27.1"), ("openai", "1.59.0"), ("pyinstaller", "6.11.1")]]
        node = [{"nome": "wrangler", "versao": "4.1.0"}, {"nome": "typescript", "versao": "5.7.2"}]
    return {"python": sorted(py, key=lambda p: p["nome"].lower()), "node": sorted(node, key=lambda p: p["nome"].lower())}


def garantir_no_path(pastas: list[str]) -> list[str]:
    """Põe as pastas no PATH do sistema (se faltarem) e avisa o Windows. Devolve o que foi adicionado."""
    if not WINDOWS:
        return []
    chave = r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"
    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chave, 0, winreg.KEY_READ | winreg.KEY_WRITE)
    atual, tipo = winreg.QueryValueEx(k, "Path")
    partes = [p for p in atual.split(";") if p]
    normal = {os.path.normcase(os.path.normpath(os.path.expandvars(p))) for p in partes}
    novas = [p for p in pastas if os.path.isdir(p) and os.path.normcase(os.path.normpath(p)) not in normal]
    if novas:
        winreg.SetValueEx(k, "Path", 0, tipo, ";".join(novas + partes))
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None)
    return novas
