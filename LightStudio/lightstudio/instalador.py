"""Baixa e instala os programas do catálogo no Windows novo."""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import zipfile

from . import rede, sistema

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LightStudio/1.0"
OK_CODES = {0, 3010, 1641}


# "Pausar total": interrompe o download no meio e mata o instalador que estiver rodando (e os filhos dele)
PARAR = threading.Event()


class Parado(Exception):
    pass


def _matar(proc: subprocess.Popen):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=0x08000000)
    else:
        proc.kill()


def _rodar(cmd, **kw) -> int:
    """subprocess.run que para na hora quando PARAR é ligado."""
    proc = subprocess.Popen(cmd, **kw)
    while proc.poll() is None:
        if PARAR.wait(0.5):
            _matar(proc)
            raise Parado()
    return proc.returncode


def _get(url: str, timeout=60):
    return rede.abrir(url, timeout)


def baixar(url: str, destino: str, progresso) -> str:
    with _get(url) as r:
        total = int(r.headers.get("Content-Length") or 0)
        lido, ultimo = 0, 0.0
        with open(destino, "wb") as f:
            while bloco := r.read(1 << 20):
                if PARAR.is_set():
                    raise Parado()
                f.write(bloco)
                lido += len(bloco)
                if time.time() - ultimo > 0.4:
                    ultimo = time.time()
                    progresso(lido / total if total else None, lido)
    progresso(1.0, lido)
    return destino


def resolver_github(repo: str, padrao: str) -> tuple[str, str]:
    return rede.github_ultimo(repo, padrao)


def resolver_indice(base: str, padrao: str) -> tuple[str, str]:
    with _get(base) as r:
        html = r.read().decode("utf-8", "replace")
    nomes = sorted(set(re.findall(padrao, html)))
    if not nomes:
        raise RuntimeError(f"não achei {padrao} em {base}")
    nome = nomes[-1]
    # usa o link exato da página quando existir (ex.: voidtools lista "/Everything-...exe", na raiz do site)
    m = re.search(r'href="([^"]*' + re.escape(nome) + r')"', html)
    url = urllib.parse.urljoin(base, m.group(1) if m else nome)
    return url, os.path.basename(urllib.parse.urlparse(url).path) or nome


def _executar(arquivo: str, args: str, msi: bool, esperar: bool = True) -> int | None:
    if msi:
        cmd = f'msiexec.exe /i "{arquivo}" {args}'
    else:
        cmd = f'"{arquivo}" {args}'.strip()
    if not esperar:
        subprocess.Popen(cmd, shell=False)
        return None
    return _rodar(cmd, shell=False)


def modelo_ia(ram: int) -> str:
    if ram >= 24:
        return "qwen3:8b"
    if ram >= 12:
        return "qwen3:4b"
    return "qwen3:1.7b"


EXT_LOCAL = (".exe", ".msi", ".zip", ".msix", ".msixbundle", ".7z")


def _compacto(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", t.lower())


def padroes_local(item: dict) -> list[str]:
    """Como reconhecer o instalador do item numa pasta: o campo 'local' do catálogo e, se não tiver, o nome
    do arquivo que ele baixaria (asset do GitHub, regex do índice, nome do arquivo)."""
    if item.get("tipo") in ("store", "comando"):
        return []
    if item.get("local"):
        return [item["local"]]
    pads = []
    for chave in ("asset", "regex"):
        if item.get(chave):
            pads.append(item[chave].lstrip("^"))
    if item.get("arquivo"):
        pads.append("^" + re.escape(item["arquivo"]) + "$")
    return pads


def _casa_nome(item: dict, arquivo: str) -> bool:
    """Plano B: o arquivo começa com o nome do programa (ex.: 'gimp-3.0.4-setup.exe' -> GIMP).
    Só nomes com 4+ letras e o que vem depois não pode ser letra (evita 'Git' casar 'GitHubDesktop')."""
    nome = _compacto(re.sub(r"\(.*?\)", "", item.get("nome", "")))
    if len(nome) < 4 or item.get("tipo") in ("store", "comando"):
        return False
    a = arquivo.lower()
    comp = _compacto(a)
    if not comp.startswith(nome):
        return False
    # acha onde o nome termina no texto original e olha o próximo caractere
    n, pos = 0, 0
    for pos, ch in enumerate(a):
        if ch.isalnum():
            n += 1
        if n == len(nome):
            break
    prox = a[pos + 1:pos + 2]
    return not prox.isalpha() or a[pos + 1:].startswith(("setup", "installer", "install", "win", "x64"))


def achar_local(item: dict, pastas: list[str]) -> str | None:
    """Procura o instalador do item nas pastas de instaladores locais (até 2 níveis de subpasta).
    Se tiver mais de um, fica com o mais novo."""
    pads = []
    for p in padroes_local(item):
        try:
            pads.append(re.compile(p, re.I))
        except re.error:
            pass
    melhor = None
    for p in pastas or []:
        if not p or not os.path.isdir(p):
            continue
        try:
            base_nivel = p.rstrip("\\/").count(os.sep)
            for raiz, dirs, arqs in os.walk(p):
                if raiz.rstrip("\\/").count(os.sep) - base_nivel >= 2:
                    dirs[:] = []
                for a in arqs:
                    if not a.lower().endswith(EXT_LOCAL):
                        continue
                    if any(r.search(a) for r in pads) or (not item.get("local") and _casa_nome(item, a)):
                        c = os.path.join(raiz, a)
                        if not melhor or os.path.getmtime(c) > os.path.getmtime(melhor):
                            melhor = c
        except OSError:
            pass
    return melhor


def reconhecer(itens: list[dict], pastas: list[str]) -> dict:
    """Pra interface: quais itens têm instalador nas pastas e quais arquivos não foram reconhecidos."""
    achados, usados = {}, set()
    for it in itens:
        c = achar_local(it, pastas)
        if c:
            achados[it["id"]] = {"arquivo": c, "nome": os.path.basename(c), "mb": round(os.path.getsize(c) / 1e6)}
            usados.add(os.path.normcase(c))
    soltos = []
    for p in pastas or []:
        if not os.path.isdir(p):
            continue
        try:
            for a in sorted(os.listdir(p)):
                c = os.path.join(p, a)
                if a.lower().endswith(EXT_LOCAL) and os.path.isfile(c) and os.path.normcase(c) not in usados:
                    soltos.append(a)
        except OSError:
            pass
    return {"achados": achados, "soltos": soltos[:60]}


_EXE_NAO = re.compile(r"(cli|console|uninst|unins\d*|setup|update|updater|crash|helper|elevate|notif)", re.I)


def achar_exe_principal(pasta: str, nome: str) -> str | None:
    """O .exe "de janela" do programa num zip portátil. Antes pegava o primeiro que tinha o nome
    (ex.: wordcraft-cli.exe, que abre e fecha na hora). Ordem: nome exato (wordcraft.exe) > sem
    cli/setup/uninstall/updater no nome > o mais raso e de nome mais curto."""
    nome = (nome or "").lower()
    achados = []
    for raiz, _, arqs in os.walk(pasta):
        prof = raiz[len(pasta):].count(os.sep)
        for a in arqs:
            al = a.lower()
            if not al.endswith(".exe") or (nome and nome not in al):
                continue
            exato = al == nome + ".exe"
            ruim = bool(_EXE_NAO.search(al[:-4].replace(nome, "", 1)))
            achados.append((not exato, ruim, prof, len(al), os.path.join(raiz, a)))
    return min(achados)[-1] if achados else None


def _desktop_publico() -> str:
    return os.path.join(os.environ.get("PUBLIC", r"C:\Users\Public"), "Desktop")


def _atalhos(item: dict, exe: str):
    menu = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs",
                        f"{item['nome']}.lnk")
    sistema.criar_atalho(menu, exe)
    if item.get("atalho"):
        sistema.criar_atalho(os.path.join(_desktop_publico(), f"{item['nome']}.lnk"), exe)


def _configurar_path(item: dict, pasta: str | None):
    if not item.get("path") or not pasta:
        return []
    return sistema.garantir_no_path([os.path.join(pasta, s).rstrip("\\") if s else pasta for s in item["path"]])


def instalar(item: dict, pasta: str | None, downloads: str, apagar: bool, ev, locais: list[str] | None = None) -> str:
    """Instala um item. `ev(status, fracao)` recebe atualizações. Devolve o status final.
    `locais`: pastas onde procurar o instalador antes de baixar."""
    st = _instalar(item, pasta, downloads, apagar, ev, locais)
    try:
        add = _configurar_path(item, pasta)
        if add:
            st += " · PATH: " + ", ".join(add)
    except Exception as e:
        st += f" · PATH falhou ({e})"
    return st


def _instalar(item: dict, pasta: str | None, downloads: str, apagar: bool, ev, locais) -> str:
    tipo = item["tipo"]
    args = item.get("args", "") or ""
    arq_local = achar_local(item, locais or [])
    if arq_local:
        if tipo == "pagina":
            args = item.get("argsLocal", "")
            tipo = "url"
        elif "argsLocal" in item:
            args = item["argsLocal"]
    if pasta:
        os.makedirs(pasta, exist_ok=True)
        args = args.replace("{DIR}", pasta)
    else:
        args = re.sub(r'\s*\S*="?\{DIR\}"?', "", args).replace("{DIR}", "")

    def prog(frac, lido):
        ev(f"Baixando {lido / 1e6:,.0f} MB".replace(",", "."), frac)

    if tipo == "pagina":
        webbrowser.open(item["pagina"])
        return "Página aberta no navegador"
    if tipo == "store":
        try:
            os.startfile(f"ms-windows-store://pdp/?productid={item['productid']}")  # type: ignore[attr-defined]
        except OSError:
            raise RuntimeError("precisa da Microsoft Store: instale antes 'Microsoft Store (reinstalar)'")
        return "Aberto na Microsoft Store"
    if tipo == "comando":
        ev("Instalando...", None)
        codigo = _rodar(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", item["comando"]])
        return "Instalado" if codigo in OK_CODES else f"Terminou com código {codigo}"
    if tipo == "pacote":
        arq = item.get("arquivoLocal") or ""
        if not os.path.isfile(arq):
            raise RuntimeError("instalador do pacote não está na ISO")
        ev("Instalando...", None)
        codigo = _executar(arq, args, arq.lower().endswith(".msi"))
        return "Instalado" if codigo in OK_CODES else f"Terminou com código {codigo}"

    if tipo == "multi":
        for parte in item["partes"]:
            destino = baixar(parte["url"], os.path.join(downloads, parte["arquivo"]), prog)
            ev("Instalando...", None)
            _executar(destino, parte["args"], False)
            if apagar:
                os.remove(destino)
        return "Instalado"

    # tipos que baixam um arquivo (ou usam o instalador que já está na pasta de instaladores)
    if arq_local:
        destino, nome, apagar = arq_local, os.path.basename(arq_local), False
        ev("Usando o instalador da sua pasta", None)
    else:
        if tipo in ("github", "github-zip", "portatil"):
            url, nome = resolver_github(item["repo"], item["asset"])
        elif tipo == "indice":
            url, nome = resolver_indice(item["indice"], item["regex"])
        else:  # url, ollama
            url, nome = item["url"], item["arquivo"]
        destino = baixar(url, os.path.join(downloads, nome), prog)

    if tipo == "portatil":
        alvo = pasta or os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), item["nome"])
        os.makedirs(alvo, exist_ok=True)
        exe = os.path.join(alvo, nome)
        import shutil
        shutil.copy2(destino, exe)
        _atalhos(item, exe)
        if apagar:
            os.remove(destino)
        return "Instalado (portátil)"

    if tipo == "github-zip":
        ev("Extraindo...", None)
        alvo = pasta or os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), item["nome"])
        with zipfile.ZipFile(destino) as z:
            z.extractall(alvo)
        exe = achar_exe_principal(alvo, item.get("exe", ""))
        if exe:
            _atalhos(item, exe)
        if apagar:
            os.remove(destino)
        return "Instalado" if exe else "Extraído (sem atalho)"

    ev("Instalando...", None)
    esperar = item.get("esperar", True)
    codigo = _executar(destino, args, item.get("msi", False) or nome.lower().endswith(".msi"), esperar)
    if not esperar:
        return "Instalador aberto: continue nele"
    if tipo == "ollama" and codigo in OK_CODES:
        modelo = modelo_ia(sistema.ram_gb())
        ev(f"Baixando o modelo {modelo}...", None)
        exe = os.path.join(pasta or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama"), "ollama.exe")
        _rodar([exe if os.path.exists(exe) else "ollama", "pull", modelo])
    if apagar:
        try:
            os.remove(destino)
        except OSError:
            pass
    return "Instalado" if codigo in OK_CODES else f"Terminou com código {codigo}"
