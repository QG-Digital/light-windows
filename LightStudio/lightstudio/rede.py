"""Light Studio - acesso à internet que funciona até num Windows recém-instalado.

Num Windows novo os certificados raiz ainda não foram baixados pelo Windows Update, e o Python do EXE
dava "CERTIFICATE_VERIFY_FAILED" em todo download. Aqui juntamos os certificados do Windows com o
pacote do certifi (vai dentro do EXE) e ativamos isso pra todo o urllib do programa.
Desenvolvido por Felipe Indejejczak - QG.Digital
"""
from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LightStudio/2.0"
_ativo = False


def contexto() -> ssl.SSLContext:
    ctx = ssl.create_default_context()          # certificados do Windows
    try:
        import certifi                          # + certificados da Mozilla (embutidos no EXE)
        ctx.load_verify_locations(certifi.where())
    except Exception:
        pass
    return ctx


def ativar():
    """Chamado uma vez ao abrir o programa: todo urllib.request.urlopen passa a usar o contexto acima."""
    global _ativo
    if _ativo:
        return
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=contexto())))
    _ativo = True


def abrir(url: str, timeout=60):
    ativar()
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)


def github_ultimo(repo: str, padrao: str) -> tuple[str, str]:
    """Acha o arquivo do último release. Usa a API e, se ela recusar (limite de 60 consultas por hora
    sem login), cai pra página do release, que não tem esse limite."""
    erro_api = None
    try:
        with abrir(f"https://api.github.com/repos/{repo}/releases/latest", 30) as r:
            dados = json.load(r)
        for a in dados.get("assets", []):
            if re.search(padrao, a["name"]):
                return a["browser_download_url"], a["name"]
        erro_api = f"nenhum arquivo do release {dados.get('tag_name')} combina com {padrao}"
    except (urllib.error.HTTPError, urllib.error.URLError, ValueError, TimeoutError) as e:
        erro_api = str(e)
    # plano B: página /releases/latest -> tag -> lista de arquivos
    try:
        with abrir(f"https://github.com/{repo}/releases/latest", 30) as r:
            tag = r.geturl().rstrip("/").rsplit("/", 1)[-1]
        with abrir(f"https://github.com/{repo}/releases/expanded_assets/{urllib.parse.quote(tag)}", 30) as r:
            html = r.read().decode("utf-8", "replace")
        for href in re.findall(r'href="(/[^"]+/releases/download/[^"]+)"', html):
            nome = urllib.parse.unquote(href.rsplit("/", 1)[-1])
            if re.search(padrao, nome):
                return "https://github.com" + href, nome
    except Exception as e:
        raise RuntimeError(f"GitHub não respondeu ({erro_api}; página: {e})")
    raise RuntimeError(erro_api or f"nenhum arquivo combina com {padrao}")
