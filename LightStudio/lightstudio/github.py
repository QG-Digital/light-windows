"""Light Studio - conta do GitHub dentro do painel (opcional).

Instala o Git e o GitHub CLI (se faltarem) e conecta a conta pelo "código de 8 letras" do GitHub
(device flow), mostrando o código na própria tela do Light Studio. Depois configura o Git pra usar
essa conta (gh auth setup-git, nome e e-mail). Ninguém digita senha aqui: o login é no site do GitHub.
Desenvolvido por Felipe Indejejczak - QG.Digital
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading

WINDOWS = os.name == "nt"
NOWIN = 0x08000000 if WINDOWS else 0
URL_DISPOSITIVO = "https://github.com/login/device"
_CODIGO = re.compile(r"one-time code:\s*([A-Z0-9]{4}-[A-Z0-9]{4})")


def _path_do_sistema() -> str:
    """PATH atual do Windows (o do Light Studio aberto não enxerga o que foi instalado depois)."""
    partes = [os.environ.get("PATH", "")]
    if WINDOWS:
        import winreg
        for raiz, chave in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                            (winreg.HKEY_CURRENT_USER, "Environment")):
            try:
                with winreg.OpenKey(raiz, chave) as k:
                    partes.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
            except OSError:
                pass
    return ";".join(p for p in partes if p)


def _env() -> dict:
    env = dict(os.environ, PATH=_path_do_sistema(), GH_NO_UPDATE_NOTIFIER="1", GH_PROMPT_DISABLED="1")
    env.pop("GITHUB_TOKEN", None)
    env.pop("GH_TOKEN", None)
    return env


def achar(nome: str, bases: list[str] | None = None) -> str | None:
    """Caminho do gh.exe ou git.exe."""
    exe = nome + (".exe" if WINDOWS else "")
    achado = shutil.which(exe, path=_path_do_sistema())
    if achado:
        return achado
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    candidatos = {"gh": [os.path.join(pf, "GitHub CLI", exe),
                         os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "GitHub CLI", exe)],
                  "git": [os.path.join(pf, "Git", "cmd", exe)]}[nome]
    for b in bases or []:
        candidatos.append(os.path.join(b, "GitHub CLI", exe) if nome == "gh" else os.path.join(b, "Git", "cmd", exe))
    return next((c for c in candidatos if c and os.path.isfile(c)), None)


def _rodar(args: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, errors="replace", encoding="utf-8",
                          creationflags=NOWIN, timeout=timeout, env=_env())


def estado(bases: list[str] | None = None) -> dict:
    """{gh, git, logado, usuario}"""
    gh, git = achar("gh", bases), achar("git", bases)
    d = {"gh": bool(gh), "git": bool(git), "logado": False, "usuario": ""}
    if gh:
        try:
            r = _rodar([gh, "api", "user", "--jq", ".login"], 30)
            if r.returncode == 0 and r.stdout.strip():
                d["logado"], d["usuario"] = True, r.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return d


class Login:
    """gh auth login --web, lido aos poucos: avisa o código assim que ele aparece e espera a pessoa
    autorizar no site. `abrir()` aperta o Enter que o gh pede (ele abre o navegador e começa a esperar)."""

    def __init__(self, gh: str, ev):
        self.gh, self.ev = gh, ev
        self.proc: subprocess.Popen | None = None
        self.codigo = ""

    def rodar(self) -> tuple[bool, str]:
        self.proc = subprocess.Popen([self.gh, "auth", "login", "--hostname", "github.com", "--web",
                                      "--git-protocol", "https", "--skip-ssh-key"],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     creationflags=NOWIN, env=_env())
        buf = b""
        while True:
            ch = self.proc.stdout.read(1)     # a linha "Press Enter..." não termina com \n
            if not ch:
                break
            buf += ch
            if not self.codigo:
                m = _CODIGO.search(buf.decode("utf-8", "replace"))
                if m:
                    self.codigo = m.group(1)
                    self.ev(fase="codigo", codigo=self.codigo, url=URL_DISPOSITIVO)
        self.proc.wait()
        texto = buf.decode("utf-8", "replace")
        if self.proc.returncode == 0:
            return True, "ok"
        ult = [l.strip() for l in texto.splitlines() if l.strip()]
        return False, (ult[-1][:200] if ult else "O login não terminou.")

    def abrir(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write(b"\n")
                self.proc.stdin.flush()
            except OSError:
                pass

    def cancelar(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()


def configurar_git(gh: str, git: str | None) -> str:
    """Git usando a conta do GitHub: credenciais pelo gh e nome/e-mail (se ainda não tiver)."""
    if not git:
        return "Git não instalado: só o GitHub CLI ficou conectado."
    _rodar([gh, "auth", "setup-git", "--hostname", "github.com"])
    try:
        u = json.loads(_rodar([gh, "api", "user"], 30).stdout or "{}")
    except ValueError:
        u = {}
    feito = []
    if not _rodar([git, "config", "--global", "user.name"]).stdout.strip() and u.get("login"):
        _rodar([git, "config", "--global", "user.name", u.get("name") or u["login"]])
        feito.append("nome")
    if not _rodar([git, "config", "--global", "user.email"]).stdout.strip() and u.get("login"):
        # e-mail "noreply" do próprio GitHub: não expõe o e-mail da pessoa nos commits
        _rodar([git, "config", "--global", "user.email", f"{u.get('id')}+{u['login']}@users.noreply.github.com"])
        feito.append("e-mail")
    return "Git pronto pra usar a conta" + (f" ({' e '.join(feito)} configurados)" if feito else "")


def sair(gh: str) -> tuple[bool, str]:
    r = _rodar([gh, "auth", "logout", "--hostname", "github.com"])
    return r.returncode == 0, (r.stderr or r.stdout).strip()[:200] or "Desconectado"


def em_thread(alvo, *args):
    threading.Thread(target=alvo, args=args, daemon=True).start()
