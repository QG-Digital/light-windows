"""Baixa e instala os programas do catálogo no Windows novo."""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
import webbrowser
import zipfile

from . import sistema

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LightStudio/1.0"
OK_CODES = {0, 3010, 1641}


def _get(url: str, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)


def baixar(url: str, destino: str, progresso) -> str:
    with _get(url) as r:
        total = int(r.headers.get("Content-Length") or 0)
        lido, ultimo = 0, 0.0
        with open(destino, "wb") as f:
            while bloco := r.read(1 << 20):
                f.write(bloco)
                lido += len(bloco)
                if time.time() - ultimo > 0.4:
                    ultimo = time.time()
                    progresso(lido / total if total else None, lido)
    progresso(1.0, lido)
    return destino


def resolver_github(repo: str, padrao: str) -> tuple[str, str]:
    with _get(f"https://api.github.com/repos/{repo}/releases/latest") as r:
        dados = json.load(r)
    for a in dados.get("assets", []):
        if re.search(padrao, a["name"]):
            return a["browser_download_url"], a["name"]
    raise RuntimeError(f"nenhum arquivo do release {dados.get('tag_name')} combina com {padrao}")


def resolver_indice(base: str, padrao: str) -> tuple[str, str]:
    with _get(base) as r:
        html = r.read().decode("utf-8", "replace")
    nomes = sorted(set(re.findall(padrao, html)))
    if not nomes:
        raise RuntimeError(f"não achei {padrao} em {base}")
    return urllib.parse.urljoin(base, nomes[-1]), nomes[-1]


def _executar(arquivo: str, args: str, msi: bool, esperar: bool = True) -> int | None:
    if msi:
        cmd = f'msiexec.exe /i "{arquivo}" {args}'
    else:
        cmd = f'"{arquivo}" {args}'.strip()
    if not esperar:
        subprocess.Popen(cmd, shell=False)
        return None
    return subprocess.run(cmd, shell=False).returncode


def modelo_ia(ram: int) -> str:
    if ram >= 24:
        return "qwen3:8b"
    if ram >= 12:
        return "qwen3:4b"
    return "qwen3:1.7b"


def achar_local(item: dict, pastas: list[str]) -> str | None:
    """Procura o instalador do item nas pastas de instaladores locais (campo 'local' = regex do nome do arquivo)."""
    rx = item.get("local")
    if not rx:
        return None
    melhor = None
    for p in pastas or []:
        try:
            for raiz, _, arqs in os.walk(p):
                for a in arqs:
                    if re.search(rx, a, re.I):
                        c = os.path.join(raiz, a)
                        if not melhor or os.path.getmtime(c) > os.path.getmtime(melhor):
                            melhor = c
                if raiz[len(p):].count(os.sep) >= 2:
                    break
        except OSError:
            pass
    return melhor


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
        codigo = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", item["comando"]]).returncode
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
        exe = None
        for raiz, _, arqs in os.walk(alvo):
            for a in arqs:
                if a.lower().endswith(".exe") and item.get("exe", "").lower() in a.lower():
                    exe = os.path.join(raiz, a)
                    break
            if exe:
                break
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
        subprocess.run([exe if os.path.exists(exe) else "ollama", "pull", modelo])
    if apagar:
        try:
            os.remove(destino)
        except OSError:
            pass
    return "Instalado" if codigo in OK_CODES else f"Terminou com código {codigo}"
