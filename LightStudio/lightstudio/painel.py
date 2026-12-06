"""Light Studio - o painel do Windows instalado (estilo Winhance).

Aplica e desfaz os itens do catálogo de leveza no Windows que está rodando, mexe em discos
desativados, PATH, desinstala programas e tem as ferramentas de manutenção.
Desenvolvido por Felipe Indejejczak - QG.Digital
"""
from __future__ import annotations

import json
import os
import re
import subprocess

from . import sistema

WINDOWS = os.name == "nt"
if WINDOWS:
    import winreg

NOWIN = 0x08000000


def ps(script: str, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                          capture_output=True, text=True, errors="replace", creationflags=NOWIN if WINDOWS else 0,
                          timeout=timeout)


def ps_json(script: str, timeout: int = 300):
    if not WINDOWS:
        return None
    r = ps(script + " | ConvertTo-Json -Depth 4 -Compress", timeout)
    try:
        return json.loads(r.stdout.strip() or "null")
    except ValueError:
        return None


def _lista(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


# ------------------------------------------------------------------ registro
def _raiz(hive: str, path: str):
    if hive == "SOFT":
        return winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\" + path
    if hive == "SYS":
        if path.startswith(("Control\\", "Services\\")):
            return winreg.HKEY_LOCAL_MACHINE, "SYSTEM\\CurrentControlSet\\" + path
        return winreg.HKEY_LOCAL_MACHINE, "SYSTEM\\" + path
    return winreg.HKEY_CURRENT_USER, path


def _tipo(t):
    return {"SZ": winreg.REG_SZ, "EXPAND": winreg.REG_EXPAND_SZ, "BINARY": winreg.REG_BINARY,
            "QWORD": winreg.REG_QWORD}.get(t, winreg.REG_DWORD)


def _conv(val, t):
    if t in ("DWORD", "QWORD", None):
        if isinstance(val, str):
            return int(val, 16) if val.lower().startswith("0x") else int(val)
        return int(val)
    if t == "BINARY":
        return bytes.fromhex(str(val))
    return str(val)


def reg_ler(hive, path, nome):
    raiz, sub = _raiz(hive, path)
    try:
        with winreg.OpenKey(raiz, sub, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return winreg.QueryValueEx(k, nome)[0]
    except OSError:
        return None


def reg_gravar(hive, path, nome, val, t):
    raiz, sub = _raiz(hive, path)
    if t == "DEL":
        try:
            with winreg.OpenKey(raiz, sub, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
                winreg.DeleteValue(k, nome)
        except OSError:
            pass
        return
    with winreg.CreateKeyEx(raiz, sub, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
        winreg.SetValueEx(k, nome, 0, _tipo(t), _conv(val, t))


def reg_apagar(hive, path, nome):
    reg_gravar(hive, path, nome, None, "DEL")


def _svc_start(nome):
    return reg_ler("SYS", f"Services\\{nome}", "Start")


def _svc_set(nome, start):
    try:
        reg_gravar("SYS", f"Services\\{nome}", "Start", int(start), "DWORD")
        if int(start) == 4:
            subprocess.run(["sc.exe", "stop", nome], capture_output=True, creationflags=NOWIN)
        return True
    except OSError:
        return False


# ------------------------------------------------------------------ estado
def estado(leveza: dict) -> dict:
    """{id: 'sim' | 'nao' | 'parcial' | 'ausente' | 'iso'} de cada item do catálogo."""
    if not WINDOWS:
        return {i["id"]: ("sim" if "lite" in i["perfis"] else "nao") for g in leveza["grupos"] for i in g["itens"]}
    pacotes = set(n.lower() for n in _lista(ps_json(
        "Get-AppxPackage -AllUsers -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name -Unique")))
    caps = {c["Name"]: c["State"] for c in _lista(ps_json(
        "Get-WindowsCapability -Online -ErrorAction SilentlyContinue | Select-Object Name,@{n='State';e={[string]$_.State}}", 300))}
    feats = {f["FeatureName"]: f["State"] for f in _lista(ps_json(
        "Get-WindowsOptionalFeature -Online -ErrorAction SilentlyContinue | Select-Object FeatureName,@{n='State';e={[string]$_.State}}", 300))}
    sysapps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "SystemApps")
    saida = {}
    for g in leveza["grupos"]:
        for i in g["itens"]:
            iid = i["id"]
            if i.get("soIso"):
                saida[iid] = "iso"
            elif iid.startswith("app:"):
                saida[iid] = "nao" if iid[4:].lower() in pacotes else "sim"
            elif iid.startswith("sys:"):
                saida[iid] = "nao" if os.path.isdir(os.path.join(sysapps, iid[4:])) else "sim"
            elif iid.startswith("cap:"):
                pad = re.compile("^" + re.escape(iid[4:]).replace(r"\*", ".*") + "$", re.I)
                est = [s for n, s in caps.items() if pad.match(n)]
                saida[iid] = "ausente" if not est else ("nao" if any(s == "Installed" for s in est) else "sim")
            elif iid.startswith("feat:"):
                s = feats.get(iid[5:])
                saida[iid] = "ausente" if s is None else ("nao" if s.startswith("Enabled") else "sim")
            else:
                saida[iid] = _estado_x(i)
    return saida


def _estado_x(i: dict) -> str:
    total, ok = 0, 0
    for r in i.get("reg") or []:
        total += 1
        atual = reg_ler(r[0], r[1], r[2])
        if r[4] == "DEL":
            ok += atual is None
        else:
            try:
                ok += atual is not None and _conv(atual, r[4]) == _conv(r[3], r[4])
            except (ValueError, TypeError):
                ok += str(atual) == str(r[3])
    for s in i.get("svc") or []:
        st = _svc_start(s[0])
        if st is None:
            continue
        total += 1
        ok += st == 4
    if i.get("especial") == "onedrive":
        total += 1
        ok += not os.path.exists(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\OneDrive\OneDrive.exe"))
    if i.get("especial") == "objetos3d":
        total += 1
        ok += reg_ler("SOFT", r"Microsoft\Windows\CurrentVersion\Explorer\MyComputer\NameSpace\{0DB7E03F-FC29-4DC6-9020-FF41B59E513A}", "") is None \
            and not _chave_existe("SOFT", r"Microsoft\Windows\CurrentVersion\Explorer\MyComputer\NameSpace\{0DB7E03F-FC29-4DC6-9020-FF41B59E513A}")
    if total == 0:
        return "nao" if (i.get("pos") or i.get("tarefas")) else "ausente"
    return "sim" if ok == total else ("nao" if ok == 0 else "parcial")


def _chave_existe(hive, path):
    raiz, sub = _raiz(hive, path)
    try:
        winreg.OpenKey(raiz, sub, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY).Close()
        return True
    except OSError:
        return False


# ------------------------------------------------------------------ aplicar / desfazer
def aplicar(i: dict, desfazer: bool = False) -> tuple[bool, str]:
    iid = i["id"]
    if i.get("soIso"):
        return False, "Só dá pra fazer na hora de gerar a ISO"
    if not WINDOWS:
        return True, "simulado"
    if iid.startswith("app:"):
        if desfazer:
            return False, "Reinstale pela Microsoft Store (ou pelo winget)"
        nome = iid[4:]
        r = ps(f"Get-AppxPackage -AllUsers -Name '{nome}' | Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue;"
               f"Get-AppxProvisionedPackage -Online | Where-Object DisplayName -eq '{nome}' | Remove-AppxProvisionedPackage -Online -ErrorAction SilentlyContinue | Out-Null")
        return r.returncode == 0, "Removido" if r.returncode == 0 else (r.stderr.strip()[:200] or "falhou")
    if iid.startswith("sys:"):
        return False, "App de sistema: só sai pela ISO"
    if iid.startswith("cap:"):
        cmd = "Add-WindowsCapability" if desfazer else "Remove-WindowsCapability"
        filtro = "NotPresent" if desfazer else "Installed"
        r = ps(f"Get-WindowsCapability -Online | Where-Object {{ $_.Name -like '{iid[4:]}' -and [string]$_.State -eq '{filtro}' }} | "
               f"ForEach-Object {{ {cmd} -Online -Name $_.Name | Out-Null }}", 1800)
        return r.returncode == 0, ("Reinstalado" if desfazer else "Removido") if r.returncode == 0 else r.stderr.strip()[:200]
    if iid.startswith("feat:"):
        cmd = "Enable-WindowsOptionalFeature" if desfazer else "Disable-WindowsOptionalFeature"
        r = ps(f"{cmd} -Online -FeatureName '{iid[5:]}' -NoRestart -ErrorAction Stop | Out-Null", 1800)
        return r.returncode == 0, ("Ligado (reinicie)" if desfazer else "Desligado (reinicie)") if r.returncode == 0 else r.stderr.strip()[:200]
    if iid.startswith("svc:"):
        return _svc_set(iid[4:], 3 if desfazer else 4), "ok"

    msgs = []
    for r in i.get("reg") or []:
        hive, path, nome, val, t = r[0], r[1], r[2], r[3], r[4]
        rev = r[5] if len(r) > 5 else None
        try:
            if desfazer:
                if rev is None:
                    reg_apagar(hive, path, nome)
                else:
                    reg_gravar(hive, path, nome, rev, "SZ" if t in ("SZ", "DEL") else t)
            else:
                reg_gravar(hive, path, nome, val, t)
        except OSError as e:
            msgs.append(f"{nome}: {e.strerror}")
    for s in i.get("svc") or []:
        if not _svc_set(s[0], s[1] if desfazer else 4):
            msgs.append(f"serviço {s[0]}")
    for t in i.get("tarefas") or []:
        acao = "/Enable" if desfazer else "/Disable"
        nome_t = "\\" + t.lstrip("\\")
        r = subprocess.run(["schtasks", "/Change", "/TN", nome_t, acao], capture_output=True, creationflags=NOWIN)
        if r.returncode != 0 and "\\" not in t:   # tarefas do Edge têm sufixo no nome
            ps(f"Get-ScheduledTask -TaskName '{t}*' -ErrorAction SilentlyContinue | "
               f"{'Enable' if desfazer else 'Disable'}-ScheduledTask | Out-Null")
    for c in (i.get("pos_rev") if desfazer else i.get("pos")) or []:
        subprocess.run(c, shell=True, capture_output=True, creationflags=NOWIN)
    esp = i.get("especial")
    if esp == "onedrive" and not desfazer:
        for exe in (r"%SystemRoot%\SysWOW64\OneDriveSetup.exe", r"%SystemRoot%\System32\OneDriveSetup.exe"):
            exe = os.path.expandvars(exe)
            if os.path.exists(exe):
                subprocess.run([exe, "/uninstall"], capture_output=True, creationflags=NOWIN)
                break
    if esp == "objetos3d":
        guid = r"Microsoft\Windows\CurrentVersion\Explorer\MyComputer\NameSpace\{0DB7E03F-FC29-4DC6-9020-FF41B59E513A}"
        for base in ("", "WOW6432Node\\"):
            sub = "SOFTWARE\\" + base + guid
            try:
                if desfazer:
                    winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, sub, 0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY).Close()
                else:
                    winreg.DeleteKeyEx(winreg.HKEY_LOCAL_MACHINE, sub, winreg.KEY_WOW64_64KEY, 0)
            except OSError:
                pass
    if esp == "edge" and not desfazer:
        msgs.append("o Edge em si só sai pela ISO; aqui ele foi bloqueado de reinstalar")
    if esp == "defender":
        msgs.append("se a Proteção contra Adulteração estiver ligada, desligue ela na Segurança do Windows antes")
    return not [m for m in msgs if m.startswith("serviço")], ("Desfeito" if desfazer else "Aplicado") + (" - " + "; ".join(msgs) if msgs else "")


# ------------------------------------------------------------------ conta (1º uso da ISO pronta)
_NOME_PROIBIDO = re.compile(r'[\\/\[\]:;|=,+*?<>@"]')


def conta_validar(nome: str) -> str:
    """Devolve o motivo se o nome não serve pro Windows; '' se está ok."""
    nome = (nome or "").strip()
    if not nome:
        return "Escreva um nome."
    if len(nome) > 20:
        return "O nome pode ter no máximo 20 letras."
    if _NOME_PROIBIDO.search(nome):
        return 'O nome não pode ter estes sinais: \\ / [ ] : ; | = , + * ? < > @ "'
    if nome.endswith(".") or nome.strip(". ") == "":
        return "O nome não pode terminar com ponto."
    return ""


def conta_definir(nome: str, senha: str = "") -> tuple[bool, str]:
    """Renomeia a conta em uso (a 'Light' da ISO pronta) e, se vier senha, grava a senha.
    Nome e senha vão por variável de ambiente, nunca colados no comando."""
    nome = (nome or "").strip()
    erro = conta_validar(nome)
    if erro:
        return False, erro
    if not WINDOWS:
        return True, "simulado"
    atual = os.environ.get("USERNAME", "")
    script = r"""$ErrorActionPreference = 'Stop'
$a = $env:LS_ATUAL; $n = $env:LS_NOME; $s = $env:LS_SENHA
if ($s) { $x = [ADSI]"WinNT://./$a,user"; $x.SetPassword($s); $x.SetInfo() }
if ($n -ne $a) { Rename-LocalUser -Name $a -NewName $n }
Set-LocalUser -Name $n -FullName $n
"""
    env = dict(os.environ, LS_ATUAL=atual, LS_NOME=nome, LS_SENHA=senha or "")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                       capture_output=True, text=True, errors="replace", creationflags=NOWIN, timeout=120, env=env)
    if r.returncode != 0:
        msg = r.stderr.strip().splitlines()
        return False, (msg[0][:200] if msg else "Não consegui mudar a conta.")
    return True, "Pronto"


# ------------------------------------------------------------------ discos
def discos_detalhe() -> list[dict]:
    if not WINDOWS:
        return [{"numero": 0, "nome": "KINGSTON SA400", "gb": 120, "offline": False, "somenteLeitura": False, "estilo": "GPT",
                 "doWindows": True, "vazio": False, "particoes": [{"numero": 2, "letra": "C", "gb": 119, "rotulo": ""}]},
                {"numero": 2, "nome": "ST1000DM010", "gb": 1000, "offline": False, "somenteLeitura": False, "estilo": "RAW",
                 "doWindows": False, "vazio": True, "particoes": []},
                {"numero": 1, "nome": "WDC WD10EZEX", "gb": 1000, "offline": True, "somenteLeitura": False, "estilo": "GPT",
                 "particoes": [{"numero": 1, "letra": "", "gb": 999, "rotulo": "HD"}]}]
    d = ps_json(r"""
Get-Disk | ForEach-Object {
  $n = $_.Number
  [pscustomobject]@{ numero = $n; nome = $_.FriendlyName; gb = [math]::Round($_.Size/1e9); offline = [bool]$_.IsOffline
    somenteLeitura = [bool]$_.IsReadOnly; estilo = [string]$_.PartitionStyle; motivo = [string]$_.OfflineReason
    doWindows = [bool]($_.IsSystem -or $_.IsBoot)
    vazio = (-not ($_.IsSystem -or $_.IsBoot)) -and (@(Get-Partition -DiskNumber $n -ErrorAction SilentlyContinue | Where-Object { $_.Type -ne 'Reserved' }).Count -eq 0)
    particoes = @(Get-Partition -DiskNumber $n -ErrorAction SilentlyContinue | Where-Object { $_.Type -notin 'Reserved','System','Recovery' } | ForEach-Object {
      $v = $_ | Get-Volume -ErrorAction SilentlyContinue
      [pscustomobject]@{ numero = $_.PartitionNumber; letra = [string]$_.DriveLetter; gb = [math]::Round($_.Size/1e9); rotulo = [string]$v.FileSystemLabel; fs = [string]$v.FileSystem } }) }
}""")
    out = _lista(d)
    for x in out:
        x["particoes"] = _lista(x.get("particoes"))
        for p in x["particoes"]:
            p["letra"] = (p.get("letra") or "").strip("\x00 ")
    # leitor de cartão vazio aparece como disco de 0 GB "offline": não é HD, esconde
    return sorted([x for x in out if (x.get("gb") or 0) > 0], key=lambda x: x.get("numero", 0))


def ativar_disco(numero: int) -> tuple[bool, str]:
    """Põe o disco online, tira o 'somente leitura' e dá letra pras partições sem letra. NUNCA formata."""
    r = ps(f"""
$ErrorActionPreference = 'Stop'
Set-Disk -Number {int(numero)} -IsOffline $false
Set-Disk -Number {int(numero)} -IsReadOnly $false
Get-Partition -DiskNumber {int(numero)} | Where-Object {{ -not $_.DriveLetter -and $_.Type -notin 'Reserved','System','Recovery','Unknown' }} |
  ForEach-Object {{ Add-PartitionAccessPath -DiskNumber {int(numero)} -PartitionNumber $_.PartitionNumber -AssignDriveLetter }}
'ok'""", 120)
    return r.returncode == 0, "Disco ativado" if r.returncode == 0 else r.stderr.strip()[:300]


def letras_livres() -> list[str]:
    """Letras de unidade sem uso, a partir do D:."""
    if not WINDOWS:
        return ["D", "E", "F"]
    import ctypes
    usadas = ctypes.windll.kernel32.GetLogicalDrives()
    return [chr(65 + i) for i in range(3, 26) if not usadas & (1 << i)]


def preparar_disco(numero: int, letra: str, rotulo: str = "Dados") -> tuple[bool, str]:
    """Disco "não alocado" (sem partição nenhuma): cria uma partição do tamanho todo, formata em NTFS e dá a
    letra. Recusa o disco do Windows e qualquer disco que já tenha partição (aí pode ter arquivo)."""
    letra = (letra or "").strip(": ").upper()[:1]
    if not re.fullmatch(r"[D-Z]", letra or ""):
        return False, "Escolha uma letra de D a Z."
    if letra not in letras_livres():
        return False, f"A letra {letra}: já está em uso."
    rotulo = re.sub(r"[^\w \-]", "", rotulo or "Dados", flags=re.UNICODE).strip()[:32] or "Dados"
    if not WINDOWS:
        return True, "simulado"
    n = int(numero)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", f"""
$ErrorActionPreference = 'Stop'
$d = Get-Disk -Number {n}
if ($d.IsSystem -or $d.IsBoot) {{ throw 'Esse é o disco do Windows: não mexo nele.' }}
$dados = @(Get-Partition -DiskNumber {n} -ErrorAction SilentlyContinue | Where-Object {{ $_.Type -ne 'Reserved' }})
if ($dados.Count) {{ throw 'Esse disco já tem partição (pode ter arquivos): não mexo nele.' }}
if ($d.IsOffline) {{ Set-Disk -Number {n} -IsOffline $false }}
if ($d.IsReadOnly) {{ Set-Disk -Number {n} -IsReadOnly $false }}
if ([string]$d.PartitionStyle -eq 'RAW') {{ Initialize-Disk -Number {n} -PartitionStyle GPT }}
$p = New-Partition -DiskNumber {n} -UseMaximumSize -DriveLetter $env:LS_LETRA
Format-Volume -Partition $p -FileSystem NTFS -NewFileSystemLabel $env:LS_ROTULO -Confirm:$false | Out-Null
'ok'"""], capture_output=True, text=True, errors="replace", creationflags=NOWIN, timeout=900,
                       env=dict(os.environ, LS_LETRA=letra, LS_ROTULO=rotulo))
    if r.returncode != 0:
        linhas = [l for l in r.stderr.strip().splitlines() if l.strip()]
        return False, (linhas[0][:300] if linhas else "Não consegui preparar o disco.")
    return True, f"Disco pronto como {letra}: ({rotulo})"


# ------------------------------------------------------------------ programas instalados / desinstalar
def instalados_com_desinstalador() -> list[dict]:
    if not WINDOWS:
        return [{"nome": "Exemplo", "versao": "1.0", "fabricante": "", "chave": "x", "silencioso": True}]
    saida, vistos = [], set()
    for raiz, sub in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                      (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")):
        try:
            k = winreg.OpenKey(raiz, sub)
        except OSError:
            continue
        for n in range(winreg.QueryInfoKey(k)[0]):
            try:
                nome_k = winreg.EnumKey(k, n)
                sk = winreg.OpenKey(k, nome_k)
            except OSError:
                continue

            def v(x):
                try:
                    return winreg.QueryValueEx(sk, x)[0]
                except OSError:
                    return None
            nome = v("DisplayName")
            un = v("QuietUninstallString") or v("UninstallString")
            if not nome or not un or v("SystemComponent") == 1 or v("ParentKeyName") or nome.lower() in vistos:
                continue
            vistos.add(nome.lower())
            saida.append({"nome": nome.strip(), "versao": v("DisplayVersion") or "", "fabricante": v("Publisher") or "",
                          "tamanhoMB": round((v("EstimatedSize") or 0) / 1024),
                          "desinstalar": un, "silencioso": bool(v("QuietUninstallString")) or "msiexec" in un.lower()})
    return sorted(saida, key=lambda p: p["nome"].lower())


def desinstalar(prog: dict) -> tuple[bool, str]:
    un = prog["desinstalar"].strip()
    m = re.search(r"\{[0-9A-F-]{36}\}", un, re.I)
    if "msiexec" in un.lower() and m:
        cmd = f"msiexec.exe /x {m.group(0)} /qn /norestart"
    elif re.search(r"unins\d{3}\.exe", un, re.I):
        cmd = f"{un} /VERYSILENT /NORESTART /SUPPRESSMSGBOXES"
    elif re.search(r"uninst(all)?\.exe", un, re.I) and "/S" not in un:
        cmd = f"{un} /S"
    else:
        cmd = un
    r = subprocess.run(cmd, shell=True, capture_output=True, creationflags=NOWIN, timeout=1800)
    return r.returncode in (0, 3010, 1641), f"código {r.returncode}"


# ------------------------------------------------------------------ PATH
def path_lista() -> dict:
    out = {"maquina": [], "usuario": []}
    if not WINDOWS:
        return {"maquina": [r"C:\Windows\system32", r"A:\Programas\Python313"], "usuario": []}
    for chave, raiz, sub in (("maquina", winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                             ("usuario", winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(raiz, sub) as k:
                out[chave] = [p for p in winreg.QueryValueEx(k, "Path")[0].split(";") if p]
        except OSError:
            pass
    return out


def path_sugestoes(bases: list[str]) -> list[dict]:
    """Procura ferramentas que costumam precisar do PATH (Python, Node, Git, NSIS, Java...) nas pastas base."""
    alvos = [("Python", r"python\.exe$", ["", "Scripts"]), ("Node.js", r"node\.exe$", [""]),
             ("Git", r"git\.exe$", [""]), ("NSIS", r"makensis\.exe$", [""]), ("Java", r"java\.exe$", [""]),
             ("7-Zip", r"7z\.exe$", [""]), ("GitHub CLI", r"gh\.exe$", [""]), ("Ollama", r"ollama\.exe$", [""]),
             ("FFmpeg", r"ffmpeg\.exe$", [""])]
    atuais = set(p.lower().rstrip("\\") for v in path_lista().values() for p in v)
    achados = []
    for base in bases:
        if not base or not os.path.isdir(base):
            continue
        for raiz, dirs, arqs in os.walk(base):
            if raiz[len(base):].count(os.sep) > 3:
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if d.lower() not in ("node_modules", "lib", "site-packages", "__pycache__", ".git")]
            for nome, rx, extras in alvos:
                if any(re.search(rx, a, re.I) for a in arqs):
                    for e in extras:
                        p = os.path.join(raiz, e).rstrip("\\") if e else raiz
                        if os.path.isdir(p):
                            achados.append({"nome": nome, "pasta": p, "noPath": p.lower() in atuais})
    vistos, out = set(), []
    for a in achados:
        if a["pasta"].lower() not in vistos:
            vistos.add(a["pasta"].lower())
            out.append(a)
    return out


# ------------------------------------------------------------------ ferramentas
FERRAMENTAS = {
    "temp": ("Limpar arquivos temporários", "Remove-Item (Join-Path $env:TEMP '*'),(Join-Path $env:SystemRoot 'Temp\\*') -Recurse -Force -ErrorAction SilentlyContinue; 'ok'"),
    "lixeira": ("Esvaziar a lixeira", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue; 'ok'"),
    "dns": ("Limpar cache de DNS", "ipconfig /flushdns"),
    "explorer": ("Reiniciar o Explorer", "Stop-Process -Name explorer -Force; 'ok'"),
    "ponto": ("Criar ponto de restauração", "Enable-ComputerRestore -Drive ($env:SystemDrive + '\\'); Checkpoint-Computer -Description 'Light Studio' -RestorePointType MODIFY_SETTINGS; 'ok'"),
    "sfc": ("Verificar arquivos do sistema (SFC)", "sfc /scannow"),
    "dism": ("Reparar a imagem do Windows (DISM)", "DISM /Online /Cleanup-Image /RestoreHealth"),
    "limpeza": ("Limpeza de disco do Windows", "Start-Process cleanmgr -ArgumentList '/sagerun:1'; 'ok'"),
    "store": ("Reinstalar a Microsoft Store", "Start-Process wsreset -ArgumentList '-i'; 'ok'"),
    "energia": ("Plano Desempenho Máximo", "powercfg -duplicatescheme e9a42b02-d5df-448d-aa00-03f14749eb61"),
}


def ferramenta(fid: str) -> tuple[bool, str]:
    nome, cmd = FERRAMENTAS[fid]
    if not WINDOWS:
        return True, "simulado"
    r = ps(cmd, 3600)
    saida = (r.stdout or r.stderr or "").strip().splitlines()
    return r.returncode == 0, (saida[-1] if saida else "ok")[:300]
