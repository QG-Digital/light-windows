"""Descobre o que vale salvar (pastas, saves, mods, mapas, logins) e faz/restaura o backup.

Os saves de jogos vêm de duas fontes:
  1. regras próprias (GDLauncher, Hytale, Warcraft III...);
  2. o manifesto do Ludusavi (MIT, github.com/mtkennerly/ludusavi-manifest), que mapeia milhares de jogos.
"""
from __future__ import annotations

import fnmatch
import glob
import json
import os
import re
import time
import urllib.request
import zipfile

from . import sistema

# --------------------------------------------------------------------------- regras próprias
# (id, nome, grupo, caminhos possíveis, padrão, sensivel)
REGRAS = [
    ("gdlauncher", "GDLauncher: instâncias, mods e mundos", "Jogos e mods",
     [r"%APPDATA%\gdlauncher_carbon\data\instances", r"%APPDATA%\gdlauncher_next\instances"], True, False),
    ("minecraft", "Minecraft (oficial, TLauncher, SKLauncher, Forge): mundos, mods e packs", "Jogos e mods",
     [r"%APPDATA%\.minecraft\saves", r"%APPDATA%\.minecraft\mods", r"%APPDATA%\.minecraft\resourcepacks",
      r"%APPDATA%\.minecraft\shaderpacks", r"%APPDATA%\.minecraft\config", r"%APPDATA%\.minecraft\screenshots",
      r"%APPDATA%\.minecraft\options.txt", r"%APPDATA%\.minecraft\servers.dat"], True, False),
    ("curseforge", "CurseForge: instâncias de Minecraft", "Jogos e mods",
     [r"%USERPROFILE%\curseforge\minecraft\Instances"], True, False),
    ("prism", "Prism Launcher: instâncias", "Jogos e mods",
     [r"%APPDATA%\PrismLauncher\instances", r"%APPDATA%\PolyMC\instances"], True, False),
    ("modrinth", "Modrinth App: perfis", "Jogos e mods",
     [r"%APPDATA%\ModrinthApp\profiles", r"%APPDATA%\com.modrinth.theseus\profiles"], True, False),
    ("atlauncher", "ATLauncher: instâncias", "Jogos e mods",
     [r"%APPDATA%\ATLauncher\instances"], True, False),
    ("technic", "Technic Launcher: modpacks", "Jogos e mods",
     [r"%APPDATA%\.technic\modpacks"], True, False),
    ("ftb", "FTB App: instâncias", "Jogos e mods",
     [r"%LOCALAPPDATA%\.ftba\instances", r"%USERPROFILE%\.ftba\instances"], True, False),
    ("bedrock", "Minecraft Bedrock: mundos", "Jogos e mods",
     [r"%LOCALAPPDATA%\Packages\Microsoft.MinecraftUWP_8wekyb3d8bbwe\LocalState\games\com.mojang"], True, False),
    ("lunar", "Lunar Client: configurações", "Jogos e mods",
     [r"%USERPROFILE%\.lunarclient\settings"], True, False),
    ("tlauncher_contas", "TLauncher: contas e configurações", "Contas e logins",
     [r"%APPDATA%\.tlauncher"], False, True),
    ("hytale", "Hytale: mundos e configurações", "Jogos e mods",
     [r"%APPDATA%\Hytale\UserData"], True, False),
    ("wc3", "Warcraft III: mapas, replays e dados", "Jogos e mods",
     [r"{DOCS}\Warcraft III"], True, False),
    ("starcraft", "StarCraft: mapas e replays", "Jogos e mods",
     [r"{DOCS}\StarCraft"], True, False),
    ("palworld", "Palworld: saves", "Jogos e mods",
     [r"%LOCALAPPDATA%\Pal\Saved\SaveGames"], True, False),
    ("spore", "Spore: suas criações", "Jogos e mods",
     [r"{DOCS}\My Spore Creations", r"%APPDATA%\Spore"], True, False),
    ("steamconfig", "Steam: configurações e capturas de tela", "Jogos e mods",
     [r"%PROGRAMFILES(X86)%\Steam\userdata"], False, False),
    ("localinsta_dados", "LocalInsta: dados e mídias", "Seus programas",
     [r"%LOCALAPPDATA%\LocalInsta", r"{DOCS}\LocalInsta_Midias"], True, False),
    ("julia_dados", "Júlia Atendente: configurações e dados", "Seus programas",
     [r"%LOCALAPPDATA%\JuliaAtendente\config.json", r"%LOCALAPPDATA%\JuliaAtendente\dados",
      r"%LOCALAPPDATA%\JuliaAtendente\marca"], True, False),
    ("mangodisk_dados", "MangoDisk: configurações", "Seus programas",
     [r"%APPDATA%\MangoDisk", r"%LOCALAPPDATA%\MangoDisk\config"], True, False),
    ("vscode_cfg", "VS Code: configurações e atalhos", "Seus programas",
     [r"%APPDATA%\Code\User\settings.json", r"%APPDATA%\Code\User\keybindings.json", r"%APPDATA%\Code\User\snippets"],
     True, False),
    ("obs_cfg", "OBS: cenas e perfis", "Seus programas",
     [r"%APPDATA%\obs-studio\basic"], True, False),
    ("firefox", "Firefox: perfil completo (favoritos, senhas, sessões)", "Contas e logins",
     [r"%APPDATA%\Mozilla\Firefox"], False, True),
    ("operagx", "Opera GX: perfil completo", "Contas e logins",
     [r"%APPDATA%\Opera Software\Opera GX Stable"], False, True),
    ("julia_auth", "Júlia Atendente: login do WhatsApp", "Contas e logins",
     [r"%LOCALAPPDATA%\JuliaAtendente\auth_julia"], False, True),
]

# Subpastas que nunca entram (cache, lixo) quando se copia um perfil inteiro.
# Compara só o NOME da subpasta, nunca o caminho inteiro.
IGNORAR_NOMES = {"cache", "cache2", "code cache", "gpucache", "shadercache", "dawncache", "grshadercache",
                 "crashes", "crashpad", "temp", "tmp", "node_modules", "__pycache__"}


def _ignorar(nome: str) -> bool:
    return nome.lower() in IGNORAR_NOMES


def _expandir(c: str) -> str:
    return sistema.expandir(c.replace("{DOCS}", sistema.pasta_documentos()))


def tamanho(caminho: str, limite_s: float = 20.0) -> int:
    """Tamanho em bytes (para de contar depois de limite_s pra não travar em HD gigante)."""
    if os.path.isfile(caminho):
        return os.path.getsize(caminho)
    total, t0 = 0, time.time()
    pilha = [caminho]
    while pilha:
        d = pilha.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if not _ignorar(e.name):
                                pilha.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        pass
        except OSError:
            pass
        if time.time() - t0 > limite_s:
            return -total  # negativo = "pelo menos isso"
    return total


# --------------------------------------------------------------------------- descoberta
def descobrir(programas: list[dict], cache_dir: str) -> list[dict]:
    itens = []
    for pid, nome, caminho in sistema.pastas_usuario():
        if os.path.isdir(caminho):
            itens.append({"id": f"pasta_{pid}", "nome": nome, "grupo": "Suas pastas", "caminhos": [caminho],
                          "padrao": pid != "downloads", "sensivel": False})
    for rid, nome, grupo, caminhos, padrao, sens in REGRAS:
        achados = [c for c in map(_expandir, caminhos) if os.path.exists(c)]
        if achados:
            itens.append({"id": rid, "nome": nome, "grupo": grupo, "caminhos": achados,
                          "padrao": padrao, "sensivel": sens})
    try:
        itens += _minecraft_generico(programas, [c for i in itens for c in i["caminhos"]])
    except Exception as e:
        print("minecraft:", e)
    try:
        itens += _ludusavi(programas, cache_dir, {i["id"] for i in itens}, {c for i in itens for c in i["caminhos"]})
    except Exception as e:  # sem internet ou manifesto mudou: segue sem ele
        print("ludusavi:", e)
    try:
        itens += _projetos({c for i in itens for c in i["caminhos"]})
    except Exception as e:
        print("projetos:", e)
    itens.append({"id": "drivers", "nome": "Drivers deste PC (vídeo, áudio, rede, chipset)", "grupo": "Drivers",
                  "caminhos": [], "padrao": True, "sensivel": False, "especial": "drivers",
                  "nota": "Vão direto pra dentro da ISO e o Windows novo já instala com eles."})
    return itens


_MARCAS_PROJETO = {".git", "package.json", "pyproject.toml", "requirements.txt", "setup.py", "Cargo.toml", "go.mod",
                   ".sln", "pom.xml", "build.gradle", "CMakeLists.txt", "composer.json", "index.html", ".nsi"}
_PULAR_PROJ = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "appdata",
               "system volume information", "node_modules", ".venv", "venv", "site-packages", "steamapps",
               "riot games", "lightbackup", "recovery", "msocache", "$windows.~bt", "$windows.~ws",
               # pastas de programas instalados (não são projetos seus)
               "programas", "programas teste", "programs", "lightwindows", "steam", "epic games", "games",
               "_internal", "dist", "build", "__pycache__", "_to_delete"}
# subpastas típicas de dentro de um projeto: se o "projeto" achado é uma delas, o projeto é a pasta-mãe
_SUBPASTA_PROJ = {"templates", "static", "html", "doc", "docs", "arquivos", "public", "assets", "ui", "web", "www",
                  "site", "src", "frontend", "backend", "legacy", "app"}


def _eh_projeto(pasta: str) -> bool:
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return False
    return any(n in _MARCAS_PROJETO or n.endswith((".sln", ".nsi", ".csproj")) for n in nomes)


def _projetos(ja_cobertos: set, limite_s: float = 10.0) -> list[dict]:
    """Acha pastas de projeto (git, Node, Python, C#, sites...) na pasta do usuário e nos outros HDs.

    Agrupa por pasta-mãe: se E:\\Projetos tem 12 projetos, vira um item só 'E:\\Projetos'."""
    raizes = [os.path.expanduser("~")] + [d["letra"] + "\\" for d in sistema.discos()]
    cobertos = [c.lower().rstrip("\\") for c in ja_cobertos]
    achados = []
    t0 = time.time()
    for raiz in raizes:
        fila = [(raiz, 0)]
        while fila and time.time() - t0 < limite_s:
            pasta, nivel = fila.pop(0)
            try:
                with os.scandir(pasta) as it:
                    subs = [e.path for e in it if e.is_dir(follow_symlinks=False)
                            and e.name.lower() not in _PULAR_PROJ and not e.name.startswith((".", "$"))]
            except OSError:
                continue
            for sp in subs:
                if any(sp.lower().startswith(c) for c in cobertos):
                    continue
                if _eh_projeto(sp):
                    if os.path.basename(sp).lower() in _SUBPASTA_PROJ or os.path.basename(sp).startswith("_gist"):
                        sp = os.path.dirname(sp)
                    if sp not in achados and not any(sp.lower().startswith(a.lower() + os.sep) for a in achados):
                        achados.append(sp)
                elif nivel < 3:
                    fila.append((sp, nivel + 1))
    achados = [a for a in achados if not any(a.lower().startswith(b.lower() + os.sep) for b in achados if b != a)]
    grupos: dict[str, list[str]] = {}
    for a in achados:
        grupos.setdefault(os.path.dirname(a), []).append(a)
    saida = []
    for mae, lista in sorted(grupos.items()):
        if len(lista) >= 3:
            saida.append({"id": "proj_" + re.sub(r"\W+", "_", mae)[-40:], "nome": f"{mae} ({len(lista)} projetos)",
                          "grupo": "Projetos", "caminhos": [mae], "padrao": True, "sensivel": False})
        else:
            for a in lista:
                saida.append({"id": "proj_" + re.sub(r"\W+", "_", a)[-40:], "nome": a, "grupo": "Projetos",
                              "caminhos": [a], "padrao": True, "sensivel": False})
    return saida[:60]


_RE_LAUNCHER = re.compile(r"minecraft|launcher|forge|curse|prism|multimc|polymc|atlauncher|modrinth|technic|"
                          r"gdlauncher|sklauncher|lunar|feather|badlion", re.I)
_PULAR_MC = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "node_modules",
             "system volume information", "microsoft", "google", "mozilla", "packages", "steamapps", "riot games",
             "cache", "temp", "tmp", ".git", "assets", "libraries", "versions", "natives"}


def _minecraft_generico(programas, ja_cobertos, limite_s: float = 12.0) -> list[dict]:
    """Acha instâncias de Minecraft com mods em QUALQUER launcher: procura pastas "mods" com .jar dentro.

    Olha AppData, a pasta do usuário, as pastas onde launchers foram instalados e a raiz dos HDs.
    """
    raizes = [(os.environ.get("APPDATA", ""), 6), (os.environ.get("LOCALAPPDATA", ""), 4),
              (os.path.expanduser("~"), 6)]
    for p in programas:
        if p.get("pasta") and _RE_LAUNCHER.search(p["nome"]):
            raizes.append((p["pasta"], 6))
    for d in sistema.discos():
        raizes.append((d["letra"] + "\\", 3))
    cobertos = [os.path.normcase(c) for c in ja_cobertos]
    grupos: dict[str, int] = {}
    vistos, t0 = set(), time.time()
    for raiz, prof_max in raizes:
        if not raiz or not os.path.isdir(raiz):
            continue
        fila = [(raiz, 0)]
        while fila and time.time() - t0 < limite_s:
            pasta, prof = fila.pop(0)
            chave = os.path.normcase(pasta)
            if chave in vistos or any(chave.startswith(c) for c in cobertos):
                continue
            vistos.add(chave)
            try:
                with os.scandir(pasta) as it:
                    subs = [e for e in it if e.is_dir(follow_symlinks=False)]
            except OSError:
                continue
            for e in subs:
                if e.name.lower() == "mods":
                    try:
                        tem_jar = any(f.name.lower().endswith(".jar") for f in os.scandir(e.path))
                    except OSError:
                        tem_jar = False
                    if tem_jar:
                        inst = pasta
                        if os.path.basename(inst).lower() in (".minecraft", "minecraft"):
                            inst = os.path.dirname(inst)          # instances/<pack>/.minecraft/mods
                        pai = os.path.dirname(inst)
                        grupo = pai if os.path.basename(pai).lower() in ("instances", "profiles", "modpacks") else inst
                        grupos[grupo] = grupos.get(grupo, 0) + 1
                elif prof < prof_max and e.name.lower() not in _PULAR_MC and not e.name.startswith("$"):
                    fila.append((e.path, prof + 1))
    saida = []
    for grupo, n in grupos.items():
        nome_launcher = os.path.basename(os.path.dirname(grupo)) if os.path.basename(grupo).lower() in (
            "instances", "profiles", "modpacks") else os.path.basename(grupo)
        saida.append({"id": "mc_" + re.sub(r"[^a-z0-9]", "", grupo.lower())[-24:], "grupo": "Jogos e mods",
                      "nome": f"Minecraft ({nome_launcher}): {n} instância{'s' if n > 1 else ''} com mods",
                      "caminhos": [grupo], "padrao": True, "sensivel": False, "fonte": "busca"})
    return saida


_LUDU_URL = "https://raw.githubusercontent.com/mtkennerly/ludusavi-manifest/master/data/manifest.yaml"


def _ludusavi(programas, cache_dir, ids_existentes, caminhos_existentes):
    import yaml  # pyyaml

    os.makedirs(cache_dir, exist_ok=True)
    arq = os.path.join(cache_dir, "ludusavi_manifest.yaml")
    rapido = os.path.join(cache_dir, "ludusavi_manifest.json")   # YAML é lento de ler; guarda em JSON
    if not os.path.exists(arq) or time.time() - os.path.getmtime(arq) > 7 * 86400:
        req = urllib.request.Request(_LUDU_URL, headers={"User-Agent": "LightStudio"})
        with urllib.request.urlopen(req, timeout=60) as r, open(arq, "wb") as f:
            f.write(r.read())
    if os.path.exists(rapido) and os.path.getmtime(rapido) >= os.path.getmtime(arq):
        with open(rapido, encoding="utf-8") as f:
            manifesto = json.load(f)
    else:
        with open(arq, encoding="utf-8") as f:
            bruto = yaml.load(f, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        manifesto = {k: {"files": v.get("files") or {}} for k, v in bruto.items() if isinstance(v, dict) and v.get("files")}
        with open(rapido, "w", encoding="utf-8") as f:
            json.dump(manifesto, f, default=str)

    def norm(s):
        return re.sub(r"[^a-z0-9]", "", s.lower())

    nomes = {norm(p["nome"]): p for p in programas if not p.get("runtime")}
    docs = sistema.pasta_documentos()
    subst = {
        "<home>": os.path.expanduser("~"), "<winAppData>": os.environ.get("APPDATA", ""),
        "<winLocalAppData>": os.environ.get("LOCALAPPDATA", ""), "<winDocuments>": docs,
        "<winPublic>": os.environ.get("PUBLIC", ""), "<winProgramData>": os.environ.get("PROGRAMDATA", ""),
        "<winDir>": os.environ.get("WINDIR", ""), "<storeUserId>": "*",
        "<winLocalAppDataLow>": os.path.join(os.path.expanduser("~"), "AppData", "LocalLow"),
    }
    saida = []
    for jogo, dados in manifesto.items():
        if norm(jogo) not in nomes or not isinstance(dados, dict):
            continue
        prog = nomes[norm(jogo)]
        achados = []
        for caminho, info in (dados.get("files") or {}).items():
            tags = (info or {}).get("tags") or []
            if tags and not ({"save", "config"} & set(tags)):
                continue
            whens = (info or {}).get("when") or [{}]
            if not any(w.get("os") in (None, "windows") for w in whens):
                continue
            p = caminho
            if "<base>" in p or "<root>" in p or "<game>" in p:
                if not prog.get("pasta"):
                    continue
                p = p.replace("<base>", prog["pasta"]).replace("<root>", "*").replace("<game>", "*")
            for k, v in subst.items():
                p = p.replace(k, v)
            if "<" in p:
                continue
            p = p.replace("/", os.sep)
            for g in glob.glob(p)[:20]:
                if g not in caminhos_existentes and g not in achados:
                    achados.append(g)
        if achados:
            gid = "jogo_" + norm(jogo)[:30]
            if gid not in ids_existentes:
                saida.append({"id": gid, "nome": f"{jogo}: saves", "grupo": "Jogos e mods", "caminhos": achados,
                              "padrao": True, "sensivel": False, "fonte": "ludusavi"})
    return saida


# --------------------------------------------------------------------------- execução
def _iter_arquivos(caminho):
    if os.path.isfile(caminho):
        yield caminho, os.path.basename(caminho)
        return
    base = os.path.dirname(caminho.rstrip("\\/"))
    for raiz, dirs, arqs in os.walk(caminho):
        dirs[:] = [d for d in dirs if not _ignorar(d)]
        for a in arqs:
            cheio = os.path.join(raiz, a)
            yield cheio, os.path.relpath(cheio, base)


def fazer_backup(itens: list[dict], destino: str, senha: str | None, progresso) -> list[dict]:
    """Cria um .zip por item em `destino`. Itens sensíveis vão criptografados (AES) se houver senha."""
    os.makedirs(destino, exist_ok=True)
    registros = []
    for n, item in enumerate(itens, 1):
        zipnome = f"{item['id']}.zip"
        zcaminho = os.path.join(destino, zipnome)
        cripto = bool(item.get("sensivel") and senha)
        progresso(f"Salvando {item['nome']}", n, len(itens))
        if cripto:
            import pyzipper
            zf = pyzipper.AESZipFile(zcaminho, "w", compression=zipfile.ZIP_DEFLATED, encryption=pyzipper.WZ_AES)
            zf.setpassword(senha.encode())
        else:
            zf = zipfile.ZipFile(zcaminho, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True)
        origens = []
        with zf:
            for ci, caminho in enumerate(item["caminhos"]):
                origens.append({"pasta": f"{ci}", "original": sistema.tokenizar(caminho)})
                for cheio, rel in _iter_arquivos(caminho):
                    try:
                        zf.write(cheio, os.path.join(str(ci), rel))
                    except (OSError, PermissionError) as e:
                        progresso(f"  pulei (em uso): {rel} ({e.__class__.__name__})", n, len(itens))
        registros.append({"id": item["id"], "nome": item["nome"], "grupo": item["grupo"], "zip": zipnome,
                          "origens": origens, "criptografado": cripto,
                          "bytes": os.path.getsize(zcaminho)})
    return registros


def restaurar(registro: dict, pasta_backup: str, senha: str | None, progresso) -> None:
    zcaminho = os.path.join(pasta_backup, registro["zip"])
    if registro.get("criptografado"):
        import pyzipper
        zf = pyzipper.AESZipFile(zcaminho)
        zf.setpassword((senha or "").encode())
    else:
        zf = zipfile.ZipFile(zcaminho)
    mapa = {o["pasta"]: sistema.expandir(o["original"]) for o in registro["origens"]}
    with zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            # dentro do zip o separador é sempre "/": "<n>/<nome_da_pasta>/..."
            idx, _, rel = info.filename.replace("\\", "/").partition("/")
            original = mapa.get(idx)
            if not original or not rel or ".." in rel.split("/"):
                continue
            base = os.path.dirname(original.rstrip("\\/"))
            alvo = os.path.join(base, *rel.split("/"))
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            with zf.open(info) as src, open(alvo, "wb") as dst:
                while bloco := src.read(1 << 20):
                    dst.write(bloco)
    progresso(f"Restaurado: {registro['nome']}", 1, 1)


def exportar_drivers(destino: str) -> bool:
    os.makedirs(destino, exist_ok=True)
    r = sistema.rodar(["pnputil", "/export-driver", "*", destino])
    return r.returncode == 0


def procurar_instalador(palavra: str) -> list[str]:
    """Procura instaladores (.exe/.msi) com a palavra no nome em Downloads, Desktop e raízes dos HDs."""
    achados = []
    locais = [p[2] for p in sistema.pastas_usuario() if p[0] in ("downloads", "desktop", "documentos")]
    for d in sistema.discos():
        if not d["sistema"]:
            locais.append(d["letra"] + "\\")
    for local in locais:
        for prof in ("*", os.path.join("*", "*")):
            for ext in ("exe", "msi"):
                for c in glob.glob(os.path.join(local, prof + f".{ext}")):
                    if palavra.lower() in os.path.basename(c).lower() and c not in achados:
                        achados.append(c)
        if len(achados) > 8:
            break
    return sorted(achados, key=lambda c: -os.path.getmtime(c))[:8]
