"""Light Studio - ponte entre a interface (HTML) e o sistema.

Dois modos:
  * preparar  - no PC atual: escolhe leveza, programas e backup, e gera a ISO;
  * restaurar - no Windows novo: reinstala os programas e devolve o backup.
"""
from __future__ import annotations

import datetime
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

from . import backup, instalador, sistema

VERSAO = "1.0.0"
AUTOR = "Felipe Indejejczak"

if getattr(sys, "frozen", False):          # .exe do PyInstaller
    BASE = sys._MEIPASS                     # type: ignore[attr-defined]
    PASTA_APP = os.path.dirname(sys.executable)
else:
    BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    PASTA_APP = BASE

DADOS = os.path.join(BASE, "dados")
UI = os.path.join(BASE, "ui")
ENGINE = os.path.join(BASE, "engine", "build_iso.ps1")
LIGHT_DIR = r"C:\LightWindows"
MANIFESTO_ISO = os.path.join(LIGHT_DIR, "manifesto.json")


def _ler(nome):
    with open(os.path.join(DADOS, nome), encoding="utf-8") as f:
        return json.load(f)


def pasta_config() -> str:
    p = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "LightStudio")
    os.makedirs(p, exist_ok=True)
    return p


class Api:
    # IMPORTANTE: tudo que não é função pra interface começa com "_".
    # O pywebview varre os atributos públicos deste objeto; um atributo público com a janela
    # dentro faz ele varrer o WinForms inteiro e travar a abertura ("Não respondendo").
    def __init__(self):
        self._window = None
        self._fila: queue.Queue = queue.Queue()
        self._catalogo = _ler("catalogo.json")
        self._leveza = _ler("leveza.json")
        self._programas: list[dict] = []
        self._itens_backup: list[dict] = []
        self._ocupado = False
        self._cancelar = False

    # ------------------------------------------------------------ util
    def _ev(self, tipo: str, **dados):
        """Enfileira um evento pra interface. A tela busca a fila sozinha (eventos()), a cada ~0,3 s.

        Não chamamos window.evaluate_js daqui: chamado de várias threads ao mesmo tempo, ele trava o
        WebView no Windows. Com a fila, só a própria tela conversa com o Python.
        """
        self._fila.put({"tipo": tipo, **dados})

    def eventos(self):
        saida = []
        try:
            while len(saida) < 300:
                saida.append(self._fila.get_nowait())
        except queue.Empty:
            pass
        return saida

    def _thread(self, alvo, *args):
        if self._ocupado:
            return {"ok": False, "erro": "Já tem uma tarefa rodando."}
        self._ocupado, self._cancelar = True, False

        def rodar():
            try:
                alvo(*args)
            except Exception as e:
                traceback.print_exc()
                self._ev("erro", mensagem=str(e))
            finally:
                self._ocupado = False
        threading.Thread(target=rodar, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------------------ início
    def iniciar(self):
        """Só o que é instantâneo. O resto (ISOs, programas, backup) vem depois por eventos."""
        modo = "restaurar" if os.path.exists(MANIFESTO_ISO) and not os.path.exists(
            os.path.join(LIGHT_DIR, "restaurado.flag")) else "preparar"
        if os.environ.get("LIGHTSTUDIO_MODO"):
            modo = os.environ["LIGHTSTUDIO_MODO"]
        salvo = {}
        try:
            with open(os.path.join(pasta_config(), "escolhas.json"), encoding="utf-8") as f:
                salvo = json.load(f)
        except (OSError, ValueError):
            pass
        manifesto = self._carregar_manifesto() if modo == "restaurar" else None
        isos = [salvo["iso"]] if salvo.get("iso") and os.path.isfile(salvo["iso"]) else []
        return {
            "versao": VERSAO, "autor": AUTOR, "modo": modo, "pc": sistema.nome_pc(), "admin": sistema.eh_admin(),
            "ram": sistema.ram_gb(), "discos": sistema.discos(), "leveza": self._leveza, "catalogo": self._catalogo,
            "salvo": salvo, "manifesto": manifesto, "empacotado": bool(getattr(sys, "frozen", False)), "isos": isos,
        }

    def procurar_isos(self):
        """Chamado quando a pessoa abre a etapa Construir."""
        threading.Thread(target=lambda: self._ev("isos", lista=self._achar_isos()), daemon=True).start()
        return True

    def _achar_isos(self, ja=None):
        """Procura ISOs do Windows nas pastas do usuário e até 3 níveis dentro de cada HD (máx. ~4 s por HD)."""
        achadas = list(ja or [])
        pular = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin",
                 "system volume information", "appdata", "node_modules", ".git", "steamapps", "riot games"}

        def ok(c):
            n = os.path.basename(c).lower()
            return n.endswith(".iso") and ("win" in n or "light" in n) and c not in achadas

        for _, _, pasta in sistema.pastas_usuario():
            try:
                achadas += [os.path.join(pasta, n) for n in os.listdir(pasta) if ok(os.path.join(pasta, n))]
            except OSError:
                pass
        for d in sistema.discos():
            if d["sistema"]:
                continue   # o C: já foi coberto pelas pastas do usuário
            t0, fila = time.time(), [(d["letra"] + "\\", 0)]
            while fila and time.time() - t0 < 2:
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
        return achadas[:8]

    def salvar_escolhas(self, escolhas: dict):
        with open(os.path.join(pasta_config(), "escolhas.json"), "w", encoding="utf-8") as f:
            json.dump(escolhas, f, ensure_ascii=False, indent=1)
        return True

    # ------------------------------------------------------------ diálogos
    def escolher_pasta(self, inicial: str = ""):
        import webview
        r = self._window.create_file_dialog(webview.FOLDER_DIALOG, directory=inicial or "")
        return r[0] if r else None

    def escolher_arquivo(self, tipos: str = "Instaladores (*.exe;*.msi)"):
        import webview
        r = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=(tipos, "Todos (*.*)"))
        return r[0] if r else None

    def abrir(self, alvo: str):
        if alvo.startswith("http"):
            import webbrowser
            webbrowser.open(alvo)
        elif sistema.WINDOWS:
            os.startfile(alvo)  # type: ignore[attr-defined]
        return True

    # ------------------------------------------------------------ escaneamento
    def escanear_programas(self):
        self._programas = sistema.programas_instalados()
        cat = self._catalogo["itens"]
        detectados, usados = {}, set()
        for c in cat:
            rx = re.compile(c.get("detect", "^$"), re.I)
            for p in self._programas:
                if rx.search(p["nome"]):
                    detectados[c["id"]] = p["nome"]
                    usados.add(p["nome"])
                    break
        outros = [p for p in self._programas if p["nome"] not in usados and not p["runtime"]]
        return {"detectados": detectados, "outros": outros, "total": len(self._programas)}

    def escanear_bibliotecas(self):
        """Roda em paralelo com o resto: chama pip/npm, que podem levar alguns segundos."""
        def tarefa():
            try:
                self._ev("libs", **sistema.bibliotecas())
            except Exception as e:
                self._ev("libs", python=[], node=[], erro=str(e))
        threading.Thread(target=tarefa, daemon=True).start()
        return True

    def procurar_pacote(self, palavra: str):
        return backup.procurar_instalador(palavra)

    def escanear_backup(self):
        def tarefa():
            if not self._programas:
                self._programas = sistema.programas_instalados()
            self._ev("backup_status", texto="Procurando saves, mods e pastas...")
            itens = backup.descobrir(self._programas, pasta_config())
            self._itens_backup = itens
            self._ev("backup_itens", itens=itens)
            for it in itens:
                if self._cancelar:
                    return
                total = sum(abs(backup.tamanho(c)) for c in it["caminhos"])
                aprox = any(backup.tamanho(c, 0.01) < 0 for c in it["caminhos"][:1]) if total > 5e9 else False
                self._ev("backup_tamanho", id=it["id"], bytes=total, aprox=aprox)
            self._ev("backup_status", texto="")
        return self._thread(tarefa)

    def tamanho_de(self, caminho: str):
        return abs(backup.tamanho(caminho, 30))

    # ------------------------------------------------------------ construção
    def construir(self, cfg: dict):
        return self._thread(self._construir, cfg)

    def _construir(self, cfg: dict):
        etapas = ["Backup", "Drivers", "Pacote do Light Studio", "Windows leve", "ISO pronta"]

        def passo(i, texto, frac=None):
            self._ev("build", etapa=i, etapas=etapas, texto=texto, frac=frac)

        def log(t):
            self._ev("log", texto=t)

        trab = cfg["trabalho"]
        payload = os.path.join(trab, "payload")
        if os.path.isdir(payload):
            shutil.rmtree(payload, ignore_errors=True)
        os.makedirs(payload, exist_ok=True)
        bid = uuid.uuid4().hex[:8]

        # 1. backup
        sel = [i for i in self._itens_backup if i["id"] in set(cfg["backup"]["itens"]) and i.get("especial") != "drivers"]
        extras = [{"id": f"extra_{n}", "nome": os.path.basename(p.rstrip("\\")) or p, "grupo": "Pastas extras",
                   "caminhos": [p], "sensivel": False} for n, p in enumerate(cfg["backup"].get("extras", []))]
        sel += extras
        if cfg["backup"]["destino"] == "iso":
            pasta_bkp = os.path.join(payload, "backup")
            local_bkp = {"tipo": "iso", "pasta": os.path.join(LIGHT_DIR, "backup")}
        else:
            pasta_bkp = os.path.join(cfg["backup"]["hd"] + "\\", "LightBackup", bid)
            local_bkp = {"tipo": "hd", "pasta": pasta_bkp, "id": bid}
        registros = []
        if sel:
            passo(0, f"Salvando {len(sel)} itens em {pasta_bkp}")
            registros = backup.fazer_backup(sel, pasta_bkp, cfg["backup"].get("senha") or None,
                                            lambda t, n, tot: (passo(0, t, n / tot), log(t)))
        # 2. drivers: quem exporta é o motor, que roda como administrador
        pasta_drivers = os.path.join(trab, "drivers") if "drivers" in cfg["backup"]["itens"] else None

        # 3. pacote do Light Studio + manifesto + pacotes próprios
        passo(2, "Montando o pacote que vai dentro do Windows")
        if getattr(sys, "frozen", False):
            shutil.copytree(PASTA_APP, os.path.join(payload, "LightStudio"), dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("*.log"))
        else:
            log("Aviso: rodando pelo código-fonte; o Light Studio só vai dentro da ISO quando for o .exe.")
        pac_dir = os.path.join(payload, "pacotes")
        programas = []
        for p in cfg["programas"]:
            item = dict(next(c for c in self._catalogo["itens"] if c["id"] == p["id"]))
            if item["tipo"] == "pacote":
                if not p.get("arquivo") or not os.path.isfile(p["arquivo"]):
                    log(f"Pulei {item['nome']}: instalador não escolhido.")
                    continue
                os.makedirs(pac_dir, exist_ok=True)
                shutil.copy2(p["arquivo"], pac_dir)
                item["arquivoLocal"] = os.path.join(LIGHT_DIR, "pacotes", os.path.basename(p["arquivo"]))
            programas.append({"item": item, "pasta": p.get("pasta")})
        manifesto = {
            "id": bid, "criado": datetime.datetime.now().isoformat(timespec="seconds"),
            "pcOrigem": sistema.nome_pc(), "versao": VERSAO, "autor": AUTOR,
            "programas": programas, "backup": {"local": local_bkp, "itens": registros},
            "bibliotecas": cfg.get("bibliotecas") or {"python": [], "node": []},
        }
        with open(os.path.join(payload, "manifesto.json"), "w", encoding="utf-8") as f:
            json.dump(manifesto, f, ensure_ascii=False, indent=1)
        if local_bkp["tipo"] == "hd":
            with open(os.path.join(pasta_bkp, "manifesto.json"), "w", encoding="utf-8") as f:
                json.dump(manifesto, f, ensure_ascii=False, indent=1)
        shutil.copy2(os.path.join(UI, "assets", "wallpaper.jpg"), os.path.join(payload, "wallpaper.jpg"))
        shutil.copy2(os.path.join(UI, "assets", "lightstudio.ico"), os.path.join(payload, "lightstudio.ico"))

        # 4-5. motor DISM (PowerShell)
        passo(3, "Preparando a imagem do Windows")
        engine_cfg = {
            "iso": cfg["iso"], "edicao": cfg.get("edicao", "Windows 10 Pro"), "trabalho": trab,
            "saida": cfg["saida"], "rotulo": "LIGHT_WINDOWS", "remover": cfg["leveza"],
            "payload": payload, "drivers": pasta_drivers, "exportarDrivers": bool(pasta_drivers),
        }
        cfg_path = os.path.join(trab, "engine_config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(engine_cfg, f, ensure_ascii=False, indent=1)
        status = os.path.join(trab, "status.json")
        logf = os.path.join(trab, "log_construcao.txt")
        for f in (status, logf):
            if os.path.exists(f):
                os.remove(f)
        args = f'-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{ENGINE}" -Config "{cfg_path}"'
        if sistema.eh_admin():
            subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                              "-File", ENGINE, "-Config", cfg_path], creationflags=0x08000000 if sistema.WINDOWS else 0)
        else:
            self._ev("build", etapa=3, etapas=etapas, texto="Confirme o pedido de administrador do Windows", frac=0)
            if not sistema.executar_como_admin("powershell.exe", args):
                self._ev("build_fim", ok=False, erro="A construção precisa de permissão de administrador. Clique em Sim no aviso do Windows.")
                return
        # acompanha o registro que o motor escreve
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
                        passo(3 if n < tot else 4, m.group(3), n / tot)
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
            if not os.path.exists(logf) and time.time() - inicio > 90:
                self._ev("build_fim", ok=False, erro="O motor não começou. O pedido de administrador foi recusado?")
                return

    # ------------------------------------------------------------ restauração
    def _carregar_manifesto(self):
        try:
            with open(MANIFESTO_ISO, encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            return None
        local = m["backup"]["local"]
        if local["tipo"] == "hd" and not os.path.isdir(local["pasta"]):
            # a letra do HD pode ter mudado: procura LightBackup\<id> em todos
            for d in sistema.discos():
                p = os.path.join(d["letra"] + "\\", "LightBackup", m["id"])
                if os.path.isdir(p):
                    local["pasta"] = p
                    break
        local["encontrado"] = os.path.isdir(local["pasta"])
        return m

    def _restaurar_bibliotecas(self, cfg: dict):
        """Depois dos programas: confere o PATH e reinstala as bibliotecas com o Python/Node recém-instalados."""
        libs = cfg.get("bibliotecas") or {}
        pastas = {p["item"]["id"]: p.get("pasta") for p in cfg["programas"]}
        # PATH (o instalador já faz; aqui é a garantia)
        caminhos = []
        if pastas.get("python"):
            caminhos += [pastas["python"], os.path.join(pastas["python"], "Scripts")]
        if pastas.get("node"):
            caminhos.append(pastas["node"])
        try:
            add = sistema.garantir_no_path(caminhos)
            if add:
                self._ev("inst", id="path", status="PATH: adicionado " + ", ".join(add), frac=1, fim=True, ok=True)
        except Exception as e:
            self._ev("inst", id="path", status=f"PATH: {e}", fim=True, ok=False)

        def instalar_lista(chave, nomes, base_cmd, rotulo):
            if not nomes:
                return
            ev_id = "libs_" + chave
            self._ev("inst", id=ev_id, status=f"{rotulo}: instalando {len(nomes)}...", frac=0)
            r = sistema.rodar(base_cmd + nomes, timeout=3600, shell=isinstance(base_cmd, str))
            falhas = []
            if r.returncode != 0:   # tenta uma por uma pra uma biblioteca quebrada não derrubar as outras
                for n, nome in enumerate(nomes, 1):
                    self._ev("inst", id=ev_id, status=f"{rotulo}: {n}/{len(nomes)} {nome}", frac=n / len(nomes))
                    if sistema.rodar(base_cmd + [nome], timeout=900).returncode != 0:
                        falhas.append(nome)
            ok = not falhas
            self._ev("inst", id=ev_id, frac=1, fim=True, ok=ok,
                     status=f"{rotulo}: {len(nomes) - len(falhas)} de {len(nomes)} instaladas" +
                            (f" (falharam: {', '.join(falhas[:6])})" if falhas else ""))

        if libs.get("python"):
            exe = os.path.join(pastas["python"], "python.exe") if pastas.get("python") else "py"
            if not os.path.isfile(exe) and exe != "py":
                exe = "py"
            sistema.rodar([exe, "-m", "pip", "install", "--upgrade", "pip"], timeout=600)
            instalar_lista("python", libs["python"], [exe, "-m", "pip", "install", "--disable-pip-version-check"],
                           "Bibliotecas Python")
        if libs.get("node"):
            npm = os.path.join(pastas["node"], "npm.cmd") if pastas.get("node") else "npm.cmd"
            if not os.path.isfile(npm):
                npm = "npm.cmd"
            instalar_lista("node", libs["node"], [npm, "install", "-g"], "Pacotes Node")

    def restaurar(self, cfg: dict):
        return self._thread(self._restaurar, cfg)

    def _restaurar(self, cfg: dict):
        man = self._carregar_manifesto()
        downloads = os.path.join(cfg.get("downloads") or os.environ.get("TEMP", "."), "LightStudio_downloads")
        os.makedirs(downloads, exist_ok=True)
        for p in cfg["programas"]:
            if self._cancelar:
                break
            item = p["item"]
            self._ev("inst", id=item["id"], status="Começando...", frac=None)
            try:
                st = instalador.instalar(item, p.get("pasta"), downloads, True,
                                         lambda s, f, i=item["id"]: self._ev("inst", id=i, status=s, frac=f))
                self._ev("inst", id=item["id"], status=st, frac=1, fim=True, ok=not st.startswith("Terminou"))
            except Exception as e:
                self._ev("inst", id=item["id"], status=f"Erro: {e}", frac=None, fim=True, ok=False)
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
                    msg = "Senha errada" if "password" in str(e).lower() else str(e)
                    self._ev("rest", id=reg["id"], status=msg, fim=True, ok=False)
                except Exception as e:
                    self._ev("rest", id=reg["id"], status=f"Erro: {e}", fim=True, ok=False)
        try:
            open(os.path.join(LIGHT_DIR, "restaurado.flag"), "w").close()
        except OSError:
            pass
        self._ev("rest_fim")


def _diagnostico():
    """Registro de erros em diagnostico.log, ao lado do .exe."""
    import faulthandler
    import logging
    try:   # ao lado do .exe (fácil de achar); se não der pra escrever lá, na pasta de config
        arq = open(os.path.join(PASTA_APP, "diagnostico.log"), "w", encoding="utf-8", buffering=1)
    except OSError:
        arq = open(os.path.join(pasta_config(), "diagnostico.log"), "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or arq
    sys.stderr = sys.stderr or arq
    logging.basicConfig(stream=arq, level=logging.DEBUG, format="%(asctime)s %(threadName)s %(name)s: %(message)s")
    faulthandler.enable(arq)   # só grava se o app quebrar
    return arq


def main():
    import webview

    _diagnostico()
    api = Api()
    janela = webview.create_window(
        "Light Studio", os.path.join(UI, "index.html"), js_api=api,
        width=1280, height=820, min_size=(1040, 680), background_color="#0E1424", text_select=False,
        maximized=True)
    api._window = janela
    webview.start(gui="edgechromium" if sistema.WINDOWS else None, debug=bool(os.environ.get("LS_DEBUG")))


if __name__ == "__main__":
    main()
