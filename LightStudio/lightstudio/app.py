"""Light Studio v2 - ponte entre a interface (HTML) e o sistema.

Um código, dois programas:
  * LightStudio Creator.exe - no PC atual: nota do PC, leveza (Lite / Recomendado / Light), programas,
    backup em outro HD e o compilador da ISO a partir da ISO original da Microsoft.
  * LightStudio.exe - dentro do Windows novo: painel estilo Winhance (instalar/desinstalar programas por
    categoria com pasta global, ajustes que dá pra desfazer, discos desativados, PATH, ferramentas,
    restaurar o backup).
Feito pela QG.Digital - desenvolvido por Felipe Indejejczak - open source (MIT)
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid

from . import backup, doacao, github, hardware, instalador, painel, rede, sistema, unattend

rede.ativar()   # certificados que funcionam em Windows recém-instalado (vale pra todo download)

VERSAO = "2.0.3"
AUTOR = "Felipe Indejejczak"
EMPRESA = "QG.Digital"

if getattr(sys, "frozen", False):          # .exe do PyInstaller
    BASE = sys._MEIPASS                     # type: ignore[attr-defined]
    PASTA_APP = os.path.dirname(sys.executable)
else:
    BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    PASTA_APP = BASE

DADOS = os.path.join(BASE, "dados")
UI = os.path.join(BASE, "ui")
VISUAL = os.path.join(BASE, "visual")
ENGINE = os.path.join(BASE, "engine", "build_iso.ps1")
LIGHT_DIR = r"C:\LightWindows"
MANIFESTO_ISO = os.path.join(LIGHT_DIR, "manifesto.json")
CONTA_PENDENTE = os.path.join(LIGHT_DIR, "conta_pendente.flag")   # ISO pronta: falta escolher nome e senha


def _ler(nome):
    with open(os.path.join(DADOS, nome), encoding="utf-8") as f:
        return json.load(f)


def pasta_config() -> str:
    p = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "LightStudio")
    os.makedirs(p, exist_ok=True)
    return p


def log_inst(texto: str):
    """Registro da instalação de programas: C:\\LightWindows\\instalacao.log (ou a pasta de config)."""
    pasta = LIGHT_DIR if os.path.isdir(LIGHT_DIR) else pasta_config()
    try:
        with open(os.path.join(pasta, "instalacao.log"), "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%d/%m %H:%M:%S} {texto}\n")
    except OSError:
        pass


def qual_app() -> str:
    if os.environ.get("LIGHTSTUDIO_APP"):
        return os.environ["LIGHTSTUDIO_APP"]
    nome = os.path.basename(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]).lower()
    if "creator" in nome or "--creator" in sys.argv:
        return "creator"
    return "painel"


class Api:
    # IMPORTANTE: tudo que não é função pra interface começa com "_" (o pywebview varre os atributos públicos).
    def __init__(self):
        self._window = None
        self._fila: queue.Queue = queue.Queue()
        self._catalogo = _ler("catalogo.json")
        self._leveza = _ler("leveza.json")
        self._programas: list[dict] = []
        self._itens_backup: list[dict] = []
        self._ocupado = False
        self._cancelar = False
        self._app = qual_app()

    # ------------------------------------------------------------ util
    def _ev(self, tipo: str, **dados):
        self._fila.put({"tipo": tipo, **dados})

    def eventos(self):
        saida = []
        try:
            while len(saida) < 300:
                saida.append(self._fila.get_nowait())
        except queue.Empty:
            pass
        return saida

    def _thread(self, alvo, *args, exclusivo=True):
        if exclusivo and self._ocupado:
            return {"ok": False, "erro": "Já tem uma tarefa rodando. Espere ela terminar."}
        if exclusivo:
            self._ocupado, self._cancelar = True, False

        def rodar():
            try:
                alvo(*args)
            except Exception as e:
                traceback.print_exc()
                self._ev("erro", mensagem=str(e))
            finally:
                if exclusivo:
                    self._ocupado = False
        threading.Thread(target=rodar, daemon=True).start()
        return {"ok": True}

    def cancelar(self):
        self._cancelar = True
        return True

    def parar_tudo(self):
        """Pausar total: para a fila, corta o download no meio e mata o instalador que estiver rodando."""
        self._cancelar = True
        instalador.PARAR.set()
        return True

    def _salvo(self):
        try:
            with open(os.path.join(pasta_config(), "escolhas.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    # ------------------------------------------------------------ início
    def _nao_iso(self):
        """Itens que travam a instalação se forem aplicados dentro da ISO (ex.: serviço de conta Microsoft
        desligado deixa o Windows preso em "Um momento..."). Na ISO eles ficam; o painel aplica depois."""
        return {i["id"] for g in self._leveza["grupos"] for i in g["itens"] if i.get("naoIso")}

    def iniciar(self):
        discos = sistema.discos()
        outros = sorted([d for d in discos if not d["sistema"]], key=lambda d: -d["livreGB"])
        ja_tem = [d for d in outros if os.path.isdir(d["letra"] + "\\Programas")]   # ex.: A:\Programas já existe
        base_padrao = ((ja_tem or outros)[0]["letra"] + "\\Programas") if outros else "C:\\Programas"
        iso_info = None
        try:
            with open(os.path.join(LIGHT_DIR, "iso_info.json"), encoding="utf-8-sig") as f:
                iso_info = json.load(f)
        except (OSError, ValueError):
            pass
        manifesto = self._carregar_manifesto() if self._app == "painel" else None
        if self._app == "painel":
            auto_pendente = any(p.get("auto") for p in (manifesto or {}).get("programas", [])) and \
                not os.path.exists(os.path.join(LIGHT_DIR, "auto_instalado.flag"))
            if not auto_pendente:   # nada automático pra instalar: libera a tela "aguarde" do 1º login
                try:
                    open(os.path.join(LIGHT_DIR, "aguarde.fim"), "w").close()
                except OSError:
                    pass
        locais = [p for p in (os.path.join(LIGHT_DIR, "pacotes"),
                              *[d["letra"] + "\\Instaladores" for d in discos],
                              # pasta "instaladores" ao lado do projeto ou do EXE
                              os.path.join(os.path.dirname(BASE), "instaladores"),
                              os.path.join(os.path.dirname(sys.executable), "instaladores")) if os.path.isdir(p)]
        return {
            "app": self._app, "versao": VERSAO, "autor": AUTOR, "empresa": EMPRESA,
            "links": {"qg": doacao.LINK_QG, "github": doacao.LINK_GITHUB},
            "pc": sistema.nome_pc(), "admin": sistema.eh_admin(), "ram": sistema.ram_gb(), "discos": discos,
            "leveza": self._leveza, "catalogo": self._catalogo, "salvo": self._salvo(),
            "basePadrao": base_padrao, "locaisPadrao": locais, "manifesto": manifesto, "isoInfo": iso_info,
            "restaurado": os.path.exists(os.path.join(LIGHT_DIR, "restaurado.flag")),
            "autoFeito": os.path.exists(os.path.join(LIGHT_DIR, "auto_instalado.flag")),
            "contaPendente": self._app == "painel" and os.path.exists(CONTA_PENDENTE),
            "usuarioAtual": os.environ.get("USERNAME", ""),
            "empacotado": bool(getattr(sys, "frozen", False)),
            "ferramentas": {k: v[0] for k, v in painel.FERRAMENTAS.items()},
        }

    def salvar_escolhas(self, escolhas: dict):
        atual = self._salvo()
        atual.update(escolhas or {})
        with open(os.path.join(pasta_config(), "escolhas.json"), "w", encoding="utf-8") as f:
            json.dump(atual, f, ensure_ascii=False, indent=1)
        return True

    def hardware(self):
        def tarefa():
            hw = hardware.ler()
            self._ev("hw", hw=hw, nota=hardware.nota(hw, os.path.join(DADOS, "hardware.json")))
        threading.Thread(target=tarefa, daemon=True).start()
        return True

    # ------------------------------------------------------------ diálogos
    def escolher_pasta(self, inicial: str = ""):
        import webview
        r = self._window.create_file_dialog(webview.FOLDER_DIALOG, directory=inicial or "")
        return r[0] if r else None

    def escolher_arquivo(self, tipos: str = "Imagem ISO (*.iso)"):
        import webview
        r = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=(tipos, "Todos (*.*)"))
        return r[0] if r else None

    def salvar_como(self, nome: str = "LightWindows.iso"):
        import webview
        r = self._window.create_file_dialog(webview.SAVE_DIALOG, save_filename=nome)
        return (r[0] if isinstance(r, (list, tuple)) else r) if r else None

    def abrir(self, alvo: str):
        if alvo.startswith("http"):
            import webbrowser
            webbrowser.open(alvo)
        elif os.name == "nt":
            os.startfile(alvo)  # type: ignore[attr-defined]
        return True

    # ------------------------------------------------------------ CREATOR: escaneamento
    def procurar_isos(self):
        threading.Thread(target=lambda: self._ev("isos", lista=self._achar_isos()), daemon=True).start()
        return True

    def _achar_isos(self):
        achadas = []
        pular = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin",
                 "system volume information", "appdata", "node_modules", ".git", "steamapps", "riot games"}

        def ok(c):
            n = os.path.basename(c).lower()
            return n.endswith(".iso") and "win" in n and "light" not in n and c not in achadas

        for _, _, pasta in sistema.pastas_usuario():
            try:
                achadas += [os.path.join(pasta, n) for n in os.listdir(pasta) if ok(os.path.join(pasta, n))]
            except OSError:
                pass
        for d in sistema.discos():
            t0, fila = time.time(), [(d["letra"] + "\\", 0)]
            while fila and time.time() - t0 < 3:
                pasta, nivel = fila.pop(0)
                try:
                    with os.scandir(pasta) as it:
                        for e in it:
                            if e.is_file() and ok(e.path):
                                achadas.append(e.path)
                            elif e.is_dir(follow_symlinks=False) and nivel < 3 and e.name.lower() not in pular:
                                fila.append((e.path, nivel + 1))
                except OSError:
                    pass
        return [{"caminho": a, "gb": round(os.path.getsize(a) / 1e9, 2)} for a in achadas[:10]]

    def escanear_programas(self):
        self._programas = sistema.programas_instalados()
        detectados, usados = {}, set()
        for c in self._catalogo["itens"]:
            try:
                rx = re.compile(c.get("detect") or "^$", re.I)
            except re.error:
                continue
            for p in self._programas:
                if rx.search(p["nome"]):
                    detectados[c["id"]] = p["nome"]
                    usados.add(p["nome"])
                    break
        outros = [p for p in self._programas if p["nome"] not in usados and not p["runtime"]]
        return {"detectados": detectados, "outros": outros, "total": len(self._programas)}

    def escanear_bibliotecas(self):
        def tarefa():
            try:
                self._ev("libs", **sistema.bibliotecas())
            except Exception as e:
                self._ev("libs", python=[], node=[], erro=str(e))
        threading.Thread(target=tarefa, daemon=True).start()
        return True

    def escanear_backup(self):
        def tarefa():
            if not self._programas:
                self._programas = sistema.programas_instalados()
            self._ev("backup_status", texto="Procurando projetos, saves, mods e pastas...")
            itens = backup.descobrir(self._programas, pasta_config())
            self._itens_backup = itens
            self._ev("backup_itens", itens=itens)
            for it in itens:
                if self._cancelar:
                    return
                total = sum(abs(backup.tamanho(c, 8)) for c in it["caminhos"])
                self._ev("backup_tamanho", id=it["id"], bytes=total)
            self._ev("backup_status", texto="")
        return self._thread(tarefa)

    def reconhecer_locais(self, pastas: list, ids: list | None = None):
        """Quais programas têm instalador nas pastas escolhidas (evento 'locais')."""
        def tarefa():
            itens = [c for c in self._catalogo["itens"] if not ids or c["id"] in set(ids)]
            r = instalador.reconhecer(itens, [p for p in (pastas or []) if p])
            self._ev("locais", **r)
        threading.Thread(target=tarefa, daemon=True).start()
        return True

    def tamanho_de(self, caminho: str):
        return abs(backup.tamanho(caminho, 30))

    # ------------------------------------------------------------ CREATOR: construção
    def construir(self, cfg: dict):
        return self._thread(self._construir, cfg)

    def _construir(self, cfg: dict):
        etapas = ["Backup", "Pacote do Light Studio", "Windows leve", "ISO pronta"]

        def passo(i, texto, frac=None):
            self._ev("build", etapa=i, etapas=etapas, texto=texto, frac=frac)

        def log(t):
            self._ev("log", texto=t)

        modo = cfg.get("modo", "compilador")
        trab = cfg.get("trabalho") or os.path.join(os.path.dirname(cfg["saida"]), "trabalho_iso")
        os.makedirs(trab, exist_ok=True)
        payload = os.path.join(trab, "payload")
        if os.path.isdir(payload):
            shutil.rmtree(payload, ignore_errors=True)
        os.makedirs(payload, exist_ok=True)
        bid = datetime.datetime.now().strftime("%Y%m%d_%H%M")

        # 1. backup (só no compilador: a ISO pronta não leva nada deste PC)
        registros, local_bkp, pasta_drivers = [], {"tipo": "nenhum"}, None
        if modo == "compilador":
            b = cfg.get("backup") or {}
            sel = [i for i in self._itens_backup if i["id"] in set(b.get("itens", [])) and i.get("especial") != "drivers"]
            sel += [{"id": f"extra_{n}", "nome": os.path.basename(p.rstrip("\\")) or p, "grupo": "Pastas extras",
                     "caminhos": [p], "sensivel": False} for n, p in enumerate(b.get("extras", []))]
            if sel and b.get("hd"):
                pasta_bkp = os.path.join(b["hd"].rstrip("\\") + "\\", "LightBackup", bid)
                local_bkp = {"tipo": "hd", "pasta": pasta_bkp, "id": bid}
                passo(0, f"Salvando {len(sel)} itens em {pasta_bkp}")
                registros = backup.fazer_backup(sel, pasta_bkp, b.get("senha") or None,
                                                lambda t, n, tot: (passo(0, t, n / tot), log(t)))
            if "drivers" in set(b.get("itens", [])):
                pasta_drivers = os.path.join(trab, "drivers")
        else:
            passo(0, "ISO pronta: sem backup deste PC")

        # 2. pacote: Light Studio + visual + manifesto + respostas automáticas
        passo(1, "Montando o pacote que vai dentro do Windows")
        origem_app = PASTA_APP if getattr(sys, "frozen", False) else os.path.join(BASE, "dist", "LightStudio")
        if os.path.isfile(os.path.join(origem_app, "LightStudio.exe")):
            shutil.copytree(origem_app, os.path.join(payload, "LightStudio"), dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("*.log", "LightStudio Creator.exe"))
        else:
            log("Aviso: não achei o LightStudio.exe compilado; a ISO vai sem o painel.")
        if not os.path.isdir(VISUAL):   # rodando pelo código-fonte: pega as artes do projeto
            alt = os.path.join(os.path.dirname(BASE), "iso_final", "payload_base", "visual")
            if os.path.isdir(alt):
                shutil.copytree(alt, os.path.join(payload, "visual"), dirs_exist_ok=True)
        if os.path.isdir(VISUAL):
            shutil.copytree(VISUAL, os.path.join(payload, "visual"), dirs_exist_ok=True)
        for arq in ("wallpaper.jpg", "lightstudio.ico"):
            src = os.path.join(UI, "assets", arq)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(payload, arq))
        aguarde = os.path.join(BASE, "engine", "aguarde.ps1")   # tela "aguarde" do 1º login
        if os.path.isfile(aguarde):
            shutil.copy2(aguarde, os.path.join(payload, "aguarde.ps1"))
        pac_dir = os.path.join(payload, "pacotes")
        programas = []
        for p in cfg.get("programas", []):
            item = next((dict(c) for c in self._catalogo["itens"] if c["id"] == p["id"]), None)
            if not item:
                continue
            if item["tipo"] == "pacote":
                if not p.get("arquivo") or not os.path.isfile(p["arquivo"]):
                    continue
                os.makedirs(pac_dir, exist_ok=True)
                shutil.copy2(p["arquivo"], pac_dir)
                item["arquivoLocal"] = os.path.join(LIGHT_DIR, "pacotes", os.path.basename(p["arquivo"]))
                item["args"] = item.get("args") or "/S"
            programas.append({"item": item, "pasta": p.get("pasta"), "on": p.get("on", True)})
        # instaladores locais dos programas marcados vão junto na ISO (funciona sem internet no Windows novo;
        # o painel procura em C:\LightWindows\pacotes antes de baixar)
        if cfg.get("levarInstaladores"):
            levados, mb = 0, 0
            for p in programas:
                local = instalador.achar_local(p["item"], cfg.get("locais") or [])
                if local and p["item"]["tipo"] != "pacote":
                    os.makedirs(pac_dir, exist_ok=True)
                    shutil.copy2(local, pac_dir)
                    levados += 1
                    mb += os.path.getsize(local) / 1e6
                    log(f"  + {p['item']['nome']}: leva {os.path.basename(local)}")
            log(f"Instaladores levados na ISO: {levados} ({mb:,.0f} MB)".replace(",", "."))
        # substitutos (navegador, calculadora, bloco de notas...): instalam sozinhos no 1º login
        ja = {p["item"]["id"] for p in programas}
        for aid in cfg.get("alternativas", []):
            item = next((dict(c) for c in self._catalogo["itens"] if c["id"] == aid), None)
            if not item:
                continue
            local = instalador.achar_local(item, cfg.get("locais") or [])
            if local:   # leva o instalador junto: funciona até sem internet
                os.makedirs(pac_dir, exist_ok=True)
                shutil.copy2(local, pac_dir)
                log(f"  + {item['nome']}: instalador local {os.path.basename(local)}")
            if aid in ja:
                for p in programas:
                    if p["item"]["id"] == aid:
                        p["auto"] = True
            else:
                programas.append({"item": item, "pasta": None, "on": True, "auto": True})
        manifesto = {
            "id": bid, "criado": datetime.datetime.now().isoformat(timespec="seconds"), "modo": modo,
            "pcOrigem": sistema.nome_pc(), "versao": VERSAO, "autor": AUTOR, "empresa": EMPRESA,
            "pastaBase": cfg.get("pastaBase"), "programas": programas,
            "backup": {"local": local_bkp, "itens": registros},
            "bibliotecas": cfg.get("bibliotecas") or {"python": [], "node": []},
        }
        with open(os.path.join(payload, "manifesto.json"), "w", encoding="utf-8") as f:
            json.dump(manifesto, f, ensure_ascii=False, indent=1)
        if local_bkp["tipo"] == "hd":
            with open(os.path.join(local_bkp["pasta"], "manifesto.json"), "w", encoding="utf-8") as f:
                json.dump(manifesto, f, ensure_ascii=False, indent=1)
        u = cfg.get("usuario") or {}
        nome_u = (u.get("nome") or "Light") if "x:usuario_auto" in cfg.get("leveza", []) else None
        with open(os.path.join(payload, "autounattend.xml"), "w", encoding="utf-8") as f:
            f.write(unattend.gerar(cfg.get("edicao", "Windows 10 Pro"), nome_u, u.get("senha", ""), u.get("nomePc")))
        if nome_u:   # o SetupComplete roda este script (ver engine\build_iso.ps1)
            with open(os.path.join(payload, "conta_light.ps1"), "w", encoding="utf-8-sig") as f:
                f.write(unattend.script_usuario(nome_u, u.get("senha", "")))
        log(f"Pacote pronto: {len(programas)} programas no manifesto, usuário automático: {nome_u or 'não'}")

        # 3-4. motor DISM (PowerShell, administrador)
        passo(2, "Preparando a imagem do Windows")
        engine_cfg = {
            "iso": cfg["iso"], "edicao": cfg.get("edicao", "Windows 10 Pro"), "trabalho": trab, "saida": cfg["saida"],
            "rotulo": "LIGHT_WINDOWS", "leveza": os.path.join(DADOS, "leveza.json"), "remover": [i for i in cfg.get("leveza", []) if i not in self._nao_iso()],
            "perfil": cfg.get("perfil"), "modo": modo, "payload": payload, "drivers": pasta_drivers,
            "exportarDrivers": bool(pasta_drivers),
            "appExe": sys.executable if getattr(sys, "frozen", False) else "",
            "python": "" if getattr(sys, "frozen", False) else sys.executable,
        }
        cfg_path = os.path.join(trab, "engine_config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(engine_cfg, f, ensure_ascii=False, indent=1)
        status = os.path.join(trab, "status.json")
        logf = os.path.join(trab, "log_construcao.txt")
        for f in (status, logf):
            if os.path.exists(f):
                os.remove(f)
        if sistema.eh_admin():
            subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                              "-File", ENGINE, "-Config", cfg_path], creationflags=0x08000000 if os.name == "nt" else 0)
        else:
            args = f'-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{ENGINE}" -Config "{cfg_path}"'
            passo(2, "Confirme o pedido de administrador do Windows", 0)
            if not sistema.executar_como_admin("powershell.exe", args):
                self._ev("build_fim", ok=False, erro="A construção precisa de permissão de administrador.")
                return
        lido, inicio = 0, time.time()
        while True:
            time.sleep(0.8)
            if os.path.exists(logf):
                with open(logf, encoding="utf-8-sig", errors="replace") as f:
                    f.seek(lido)
                    novo = f.read()
                    lido = f.tell()
                for linha in novo.splitlines():
                    if not linha.strip():
                        continue
                    m = re.search(r"ETAPA (\d+)/(\d+): (.+?) =", linha)
                    if m:
                        n, tot = int(m.group(1)), int(m.group(2))
                        passo(2 if n < tot else 3, f"{n}/{tot} · {m.group(3)}", n / tot)
                    log(linha)
            if os.path.exists(status):
                time.sleep(0.5)
                try:
                    with open(status, encoding="utf-8-sig") as f:
                        st = json.load(f)
                except (OSError, ValueError):
                    continue
                if st.get("codigo") == 0:
                    self._ev("build_fim", ok=True, iso=st.get("iso"))
                else:
                    self._ev("build_fim", ok=False, erro="A construção parou. Veja o registro abaixo.")
                return
            if not os.path.exists(logf) and time.time() - inicio > 120:
                self._ev("build_fim", ok=False, erro="O motor não começou. O pedido de administrador foi recusado?")
                return

    # ------------------------------------------------------------ PAINEL: ajustes
    def estado_ajustes(self):
        def tarefa():
            self._ev("ajustes_estado", estado=painel.estado(self._leveza))
        threading.Thread(target=tarefa, daemon=True).start()
        return True

    def aplicar_ajustes(self, ids: list, desfazer: bool = False):
        mapa = {i["id"]: i for g in self._leveza["grupos"] for i in g["itens"]}

        def tarefa():
            for n, iid in enumerate(ids, 1):
                if self._cancelar:
                    break
                self._ev("ajuste", id=iid, status="Aplicando..." if not desfazer else "Desfazendo...", n=n, total=len(ids))
                try:
                    ok, msg = painel.aplicar(mapa[iid], desfazer)
                except Exception as e:
                    ok, msg = False, str(e)
                self._ev("ajuste", id=iid, ok=ok, status=msg, fim=True, n=n, total=len(ids))
            self._ev("ajustes_fim")
            self._ev("ajustes_estado", estado=painel.estado(self._leveza))
        return self._thread(tarefa)

    # ------------------------------------------------------------ PAINEL: programas
    def detectar_instalados(self):
        def tarefa():
            progs = sistema.programas_instalados()
            det = {}
            for c in self._catalogo["itens"]:
                try:
                    rx = re.compile(c.get("detect") or "^$", re.I)
                except re.error:
                    continue
                for p in progs:
                    if rx.search(p["nome"]):
                        det[c["id"]] = p["nome"]
                        break
            self._ev("instalados", detectados=det)
        threading.Thread(target=tarefa, daemon=True).start()
        return True

    def instalar(self, cfg: dict):
        """cfg: {itens: [{id, pasta}], locais: [pastas de instaladores], apagar: bool}"""
        return self._thread(self._instalar, cfg)

    def _instalar(self, cfg: dict):
        downloads = os.path.join(os.environ.get("TEMP", "."), "LightStudio_downloads")
        os.makedirs(downloads, exist_ok=True)
        mapa = {c["id"]: c for c in self._catalogo["itens"]}
        man = self._carregar_manifesto() or {}
        for p in man.get("programas", []):     # pacotes da ISO (LocalInsta, Júlia...)
            mapa.setdefault(p["item"]["id"], p["item"])
            if p["item"].get("arquivoLocal"):
                mapa[p["item"]["id"]] = p["item"]
        total = len(cfg.get("itens", []))
        instalador.PARAR.clear()
        log_inst(f"===== instalação: {total} programas, pasta base {cfg.get('base') or '(cada um a sua)'} =====")
        for n, p in enumerate(cfg.get("itens", []), 1):
            if self._cancelar:
                log_inst("parado pela pessoa")
                break
            item = mapa.get(p["id"])
            if not item:
                log_inst(f"[{n}/{total}] {p['id']}: não está no catálogo")
                continue
            self._ev("inst", id=item["id"], status="Começando...", frac=None, n=n, total=total)
            ultimo = {"st": ""}

            def ev(s, f, i=item["id"], nome=item["nome"]):
                self._ev("inst", id=i, status=s, frac=f)
                if s != ultimo["st"]:          # só quando muda a fase (não a cada % do download)
                    ultimo["st"] = s
                    if not re.match(r"^Baixando [\d.]+ MB$", s or ""):
                        log_inst(f"    {nome}: {s}")
            t0 = time.time()
            try:
                st = instalador.instalar(item, p.get("pasta"), downloads, cfg.get("apagar", True), ev, cfg.get("locais"))
                self._ev("inst", id=item["id"], status=st, frac=1, fim=True, ok=not st.startswith("Terminou"))
                log_inst(f"[{n}/{total}] {item['nome']} ({item['tipo']}): {st} [{time.time() - t0:.0f}s] -> {p.get('pasta') or '-'}")
            except instalador.Parado:
                self._ev("inst", id=item["id"], status="Parado (pausar total)", frac=None, fim=True, ok=False)
                log_inst(f"[{n}/{total}] {item['nome']}: PARADO no meio (pausar total) [{time.time() - t0:.0f}s]")
                break
            except Exception as e:
                self._ev("inst", id=item["id"], status=f"Erro: {e}", frac=None, fim=True, ok=False)
                log_inst(f"[{n}/{total}] {item['nome']} ({item['tipo']}): ERRO {type(e).__name__}: {e} [{time.time() - t0:.0f}s]")
                log_inst("    " + traceback.format_exc().strip().replace("\n", "\n    "))
        if cfg.get("auto"):
            try:
                open(os.path.join(LIGHT_DIR, "auto_instalado.flag"), "w").close()
            except OSError:
                pass
        self._ev("inst_fim")

    def instalados_lista(self):
        threading.Thread(target=lambda: self._ev("desinstalaveis", lista=painel.instalados_com_desinstalador()), daemon=True).start()
        return True

    def desinstalar(self, progs: list):
        def tarefa():
            for p in progs:
                self._ev("desinst", nome=p["nome"], status="Desinstalando...")
                try:
                    ok, msg = painel.desinstalar(p)
                except Exception as e:
                    ok, msg = False, str(e)
                self._ev("desinst", nome=p["nome"], status=("Removido" if ok else "Falhou: " + msg), fim=True, ok=ok)
            self._ev("desinstalaveis", lista=painel.instalados_com_desinstalador())
        return self._thread(tarefa)

    # ------------------------------------------------------------ PAINEL: conta do GitHub (opcional)
    def github_estado(self, base: str = ""):
        github.em_thread(lambda: self._ev("github", fase="estado", **github.estado([base] if base else [])))
        return True

    def github_conectar(self, base: str = "", locais: list | None = None):
        """Instala o que faltar (Git na pasta base, GitHub CLI) e começa o login por código."""
        if getattr(self, "_gh_login", None) and self._gh_login.proc and self._gh_login.proc.poll() is None:
            return {"ok": False, "erro": "O login já está aberto."}

        def tarefa():
            ev = lambda **d: self._ev("github", **d)
            bases = [base] if base else []
            mapa = {c["id"]: c for c in self._catalogo["itens"]}
            downloads = os.path.join(os.environ.get("TEMP", "."), "LightStudio_downloads")
            os.makedirs(downloads, exist_ok=True)
            for nome, iid in (("git", "git"), ("gh", "ghcli")):
                if github.achar(nome, bases) or iid not in mapa:
                    continue
                item = mapa[iid]
                pasta = os.path.join(base, item.get("pasta") or item["nome"]) if base and item.get("escolhePasta") else None
                ev(fase="instalando", texto=f"Instalando o {item['nome']}...")
                try:
                    instalador.instalar(item, pasta, downloads, True,
                                        lambda st, fr, n=item["nome"]: ev(fase="instalando", texto=f"{n}: {st}"), locais or [])
                except Exception as e:
                    ev(fase="erro", msg=f"Não consegui instalar o {item['nome']}: {e}")
                    return
            gh = github.achar("gh", bases)
            if not gh:
                ev(fase="erro", msg="O GitHub CLI não ficou instalado. Tente de novo.")
                return
            est = github.estado(bases)
            if est["logado"]:
                ev(fase="ok", usuario=est["usuario"], texto=github.configurar_git(gh, github.achar("git", bases)))
                return
            ev(fase="instalando", texto="Pedindo o código ao GitHub...")
            self._gh_login = github.Login(gh, ev)
            ok, msg = self._gh_login.rodar()
            if not ok:
                ev(fase="erro", msg=msg)
                return
            est = github.estado(bases)
            ev(fase="ok", usuario=est["usuario"], texto=github.configurar_git(gh, github.achar("git", bases)))
        github.em_thread(tarefa)
        return {"ok": True}

    def github_abrir(self):
        """A pessoa copiou o código: abre o site do GitHub e começa a esperar a autorização."""
        if getattr(self, "_gh_login", None):
            self._gh_login.abrir()
        return True

    def github_cancelar(self):
        if getattr(self, "_gh_login", None):
            self._gh_login.cancelar()
        return True

    def github_sair(self, base: str = ""):
        gh = github.achar("gh", [base] if base else [])
        ok, msg = github.sair(gh) if gh else (False, "GitHub CLI não instalado")
        self.github_estado(base)
        return {"ok": ok, "msg": msg}

    # ------------------------------------------------------------ PAINEL: conta do 1º uso (ISO pronta)
    def conta_definir(self, nome: str, senha: str = ""):
        ok, msg = painel.conta_definir(nome, senha)
        if ok:
            self.conta_manter()
        return {"ok": ok, "msg": msg}

    def conta_manter(self):
        """A pessoa quis ficar com a conta como está: não pergunta mais."""
        try:
            os.remove(CONTA_PENDENTE)
        except OSError:
            pass
        return True

    # ------------------------------------------------------------ PAINEL: discos, PATH, ferramentas
    def discos_detalhe(self):
        threading.Thread(target=lambda: self._ev("discos", lista=painel.discos_detalhe()), daemon=True).start()
        return True

    def letras_livres(self):
        return painel.letras_livres()

    def preparar_disco(self, numero: int, letra: str, rotulo: str = "Dados"):
        ok, msg = painel.preparar_disco(int(numero), letra, rotulo)
        self._ev("discos", lista=painel.discos_detalhe())
        return {"ok": ok, "msg": msg}

    def ativar_disco(self, numero: int):
        ok, msg = painel.ativar_disco(int(numero))
        self._ev("discos", lista=painel.discos_detalhe())
        return {"ok": ok, "msg": msg}

    def path_info(self, bases: list):
        def tarefa():
            self._ev("path", atual=painel.path_lista(), sugestoes=painel.path_sugestoes(bases or []))
        threading.Thread(target=tarefa, daemon=True).start()
        return True

    def path_adicionar(self, pastas: list):
        try:
            add = sistema.garantir_no_path(pastas)
            return {"ok": True, "adicionados": add}
        except Exception as e:
            return {"ok": False, "erro": str(e)}

    def ferramenta(self, fid: str):
        def tarefa():
            self._ev("ferramenta", id=fid, status="Rodando...")
            ok, msg = painel.ferramenta(fid)
            self._ev("ferramenta", id=fid, status=msg, fim=True, ok=ok)
        threading.Thread(target=tarefa, daemon=True).start()
        return True

    # ------------------------------------------------------------ doação
    def doacao_pix(self, valor):
        return doacao.pix(valor)

    def doacao_verificar(self, pid):
        return doacao.verificar(pid)

    def doacao_historico(self):
        return doacao.historico()

    # ------------------------------------------------------------ PAINEL: restauração (backup do compilador)
    def _carregar_manifesto(self):
        try:
            with open(MANIFESTO_ISO, encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            return None
        local = (m.get("backup") or {}).get("local") or {}
        if local.get("tipo") == "hd" and not os.path.isdir(local.get("pasta", "")):
            for d in sistema.discos():          # a letra do HD pode ter mudado
                p = os.path.join(d["letra"] + "\\", "LightBackup", m["id"])
                if os.path.isdir(p):
                    local["pasta"] = p
                    break
        local["encontrado"] = bool(local.get("pasta")) and os.path.isdir(local["pasta"])
        return m

    def restaurar(self, cfg: dict):
        return self._thread(self._restaurar, cfg)

    def _restaurar(self, cfg: dict):
        man = self._carregar_manifesto()
        if cfg.get("programas"):
            self._instalar({"itens": cfg["programas"], "locais": cfg.get("locais"), "apagar": True})
        self._restaurar_bibliotecas(cfg)
        if man and cfg.get("backup"):
            pasta = man["backup"]["local"]["pasta"]
            for reg in man["backup"]["itens"]:
                if reg["id"] not in cfg["backup"]:
                    continue
                self._ev("rest", id=reg["id"], status="Restaurando...")
                try:
                    backup.restaurar(reg, pasta, cfg.get("senha"), lambda *a: None)
                    self._ev("rest", id=reg["id"], status="Restaurado", fim=True, ok=True)
                except RuntimeError as e:
                    self._ev("rest", id=reg["id"], status="Senha errada" if "password" in str(e).lower() else str(e), fim=True, ok=False)
                except Exception as e:
                    self._ev("rest", id=reg["id"], status=f"Erro: {e}", fim=True, ok=False)
        try:
            open(os.path.join(LIGHT_DIR, "restaurado.flag"), "w").close()
        except OSError:
            pass
        self._ev("rest_fim")

    def _restaurar_bibliotecas(self, cfg: dict):
        libs = cfg.get("bibliotecas") or {}
        pastas = {p["id"]: p.get("pasta") for p in cfg.get("programas", [])}

        def instalar_lista(chave, nomes, base_cmd, rotulo):
            if not nomes:
                return
            ev_id = "libs_" + chave
            self._ev("inst", id=ev_id, status=f"{rotulo}: instalando {len(nomes)}...", frac=0)
            r = sistema.rodar(base_cmd + nomes, timeout=3600)
            falhas = []
            if r.returncode != 0:
                for n, nome in enumerate(nomes, 1):
                    self._ev("inst", id=ev_id, status=f"{rotulo}: {n}/{len(nomes)} {nome}", frac=n / len(nomes))
                    if sistema.rodar(base_cmd + [nome], timeout=900).returncode != 0:
                        falhas.append(nome)
            self._ev("inst", id=ev_id, frac=1, fim=True, ok=not falhas,
                     status=f"{rotulo}: {len(nomes) - len(falhas)} de {len(nomes)} instaladas" +
                            (f" (falharam: {', '.join(falhas[:6])})" if falhas else ""))

        if libs.get("python"):
            exe = os.path.join(pastas["python"], "python.exe") if pastas.get("python") else "py"
            if exe != "py" and not os.path.isfile(exe):
                exe = "py"
            sistema.rodar([exe, "-m", "pip", "install", "--upgrade", "pip"], timeout=600)
            instalar_lista("python", libs["python"], [exe, "-m", "pip", "install", "--disable-pip-version-check"], "Bibliotecas Python")
        if libs.get("node"):
            npm = os.path.join(pastas["node"], "npm.cmd") if pastas.get("node") else "npm.cmd"
            if not os.path.isfile(npm):
                npm = "npm.cmd"
            instalar_lista("node", libs["node"], [npm, "install", "-g"], "Pacotes Node")


def _diagnostico():
    import faulthandler
    import logging
    try:
        arq = open(os.path.join(PASTA_APP, "diagnostico.log"), "w", encoding="utf-8", buffering=1)
    except OSError:
        arq = open(os.path.join(pasta_config(), "diagnostico.log"), "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or arq
    sys.stderr = sys.stderr or arq
    logging.basicConfig(stream=arq, level=logging.INFO, format="%(asctime)s %(threadName)s %(name)s: %(message)s")
    faulthandler.enable(arq)
    return arq


def construir_cli(caminho_cfg: str) -> int:
    """Sem janela: python main.py --construir config.json (usado pelos .cmd de gerar ISO)."""
    with open(caminho_cfg, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    # caminhos relativos valem a partir da pasta do projeto (a que tem iso_final\ e LightStudio\)
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(caminho_cfg)))
    for k in ("iso", "saida", "trabalho"):
        if cfg.get(k) and not os.path.isabs(cfg[k]):
            cfg[k] = os.path.join(raiz, cfg[k])
    cfg["locais"] = [p if os.path.isabs(p) else os.path.join(raiz, p) for p in cfg.get("locais", [])]
    if not cfg.get("iso") or not os.path.exists(cfg["iso"]):     # sem a ISO no caminho: pega a primeira de iso_original\
        achadas = sorted(glob.glob(os.path.join(raiz, "iso_original", "*.iso")))
        if achadas:
            cfg["iso"] = achadas[0]
        else:
            print("ERRO: coloque a ISO original do Windows 10 na pasta iso_original\\ (ou ajuste 'iso' em " + caminho_cfg + ")")
            return 1
    api = Api()
    if cfg.get("perfil") and not cfg.get("leveza"):
        cfg["leveza"] = [i["id"] for g in api._leveza["grupos"] for i in g["itens"] if cfg["perfil"] in i["perfis"]]
        cfg["leveza"] += cfg.get("leveza_extra", [])
    if cfg.get("modo") == "compilador" and cfg.get("backup", {}).get("itens") == "padrao":
        api._itens_backup = backup.descobrir(sistema.programas_instalados(), pasta_config())
        cfg["backup"]["itens"] = [i["id"] for i in api._itens_backup if i.get("padrao")]
    if cfg.get("programas") == "padrao":
        cfg["programas"] = [{"id": i["id"], "on": True} for i in api._catalogo["itens"] if i.get("padrao")]
    fim = {"codigo": 1}

    def mostrar():
        while True:
            for e in api.eventos():
                if e["tipo"] == "log":
                    print(e["texto"], flush=True)
                elif e["tipo"] == "build":
                    print(f"--> {e['etapas'][e['etapa']]}: {e.get('texto', '')}", flush=True)
                elif e["tipo"] == "build_fim":
                    print("PRONTO: " + str(e.get("iso")) if e["ok"] else "PAROU: " + str(e.get("erro")), flush=True)
                    fim["codigo"] = 0 if e["ok"] else 1
                    return
                elif e["tipo"] == "erro":
                    print("ERRO: " + e["mensagem"], flush=True)
                    return
            time.sleep(0.3)
    print(f"Light Studio {VERSAO} - construindo ({cfg.get('modo')}, perfil {cfg.get('perfil')}, {len(cfg['leveza'])} itens)")
    api.construir(cfg)
    mostrar()
    return fim["codigo"]


def main():
    if "--criar-iso" in sys.argv:
        i = sys.argv.index("--criar-iso")
        sys.path.insert(0, os.path.join(BASE, "engine"))
        import criar_iso
        criar_iso.main(sys.argv[i + 1], sys.argv[i + 2], sys.argv[i + 3] if len(sys.argv) > i + 3 else "LIGHT_WINDOWS")
        sys.exit(0)
    if "--construir" in sys.argv:
        sys.exit(construir_cli(sys.argv[sys.argv.index("--construir") + 1]))
    import webview

    _diagnostico()
    api = Api()
    titulo = "Light Studio Creator" if api._app == "creator" else "Light Studio"
    janela = webview.create_window(
        f"{titulo} - QG.Digital", os.path.join(UI, "index.html"), js_api=api,
        width=1280, height=820, min_size=(1040, 680), background_color="#070A14", text_select=False, maximized=True)
    api._window = janela
    webview.start(gui="edgechromium" if os.name == "nt" else None, debug=bool(os.environ.get("LS_DEBUG")))


if __name__ == "__main__":
    main()
