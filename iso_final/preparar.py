"""
Light Windows - prepara tudo que vai dentro da ISO final.
Roda no PC antigo, ANTES de formatar (é chamado pelo "Gerar ISO.cmd").

1. Faz o backup do que mora no C: e sumiria na formatação (mapas do Warcraft 3,
   dados do LocalInsta e da Júlia) em <HD>\\LightBackup\\<id>, fora do C:.
2. Monta o pacote C:\\LightWindows: Light Studio, papel de parede animado, instaladores
   do LocalInsta / Júlia / MangoDisk e o manifesto com os programas e bibliotecas.
3. Escreve a configuração do motor (build_iso.ps1).

Desenvolvido por Felipe Indejejczak.
"""
import datetime
import json
import os
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
WC = os.path.dirname(AQUI)                      # E:\Claude\WindowsCustom
LS = os.path.join(WC, "LightStudio")
sys.path.insert(0, LS)
from lightstudio import backup, sistema  # noqa: E402

TRAB = os.path.join(WC, "trabalho_iso")
PAYLOAD = os.path.join(TRAB, "payload")
ISO_ORIGINAL = os.path.join(WC, "iso_original", "Win10_22H2_BrazilianPortuguese_x64v1.iso")
SAIDA = os.path.join(WC, "saida", "LightWindows.iso")
HD_BACKUP = os.path.splitdrive(WC)[0] + "\\"     # mesmo HD do projeto (E:)
LIGHT_DIR = r"C:\LightWindows"

# Configuração pessoal (fica fora do Git): meu_pc.json ao lado deste arquivo.
# Veja meu_pc.exemplo.json. Sem ele, não faz backup e procura os pacotes pelo nome.
MEU_PC = os.path.join(AQUI, "meu_pc.json")
LIVELY_REPO = "lively-community/lively"
NAO_INSTALAR = {"lively"}   # o papel de parede animado já vem instalado no primeiro login


def log(t):
    print(t, flush=True)


def ler(nome):
    with open(os.path.join(LS, "dados", nome), encoding="utf-8") as f:
        return json.load(f)


def meu_pc():
    if os.path.isfile(MEU_PC):
        with open(MEU_PC, encoding="utf-8") as f:
            return json.load(f)
    return {"pacotes": {}, "backup": []}


def itens_backup(conf):
    docs = next((p[2] for p in sistema.pastas_usuario() if p[0] == "documentos"),
                os.path.join(os.path.expanduser("~"), "Documents"))
    saida = []
    for r in conf.get("backup", []):
        caminhos = [os.path.expandvars(c.replace("{DOCS}", docs)) for c in r["caminhos"]]
        achados = [c for c in caminhos if os.path.exists(c)]
        if achados:
            saida.append({"id": r["id"], "nome": r["nome"], "grupo": r.get("grupo", "Backup"),
                          "caminhos": achados, "sensivel": False})
        else:
            log(f"  (não encontrei nada de: {r['nome']})")
    return saida


def baixar(url, destino):
    import urllib.request
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    log(f"  baixando {os.path.basename(destino)}...")
    urllib.request.urlretrieve(url, destino)


def garantir_lively():
    """Baixa o Lively Wallpaper (GPL-3.0, GitHub) se ainda não estiver no pacote base."""
    import io, urllib.request, zipfile
    pasta = os.path.join(AQUI, "payload_base", "lively")
    precisa = {"lively_setup.exe": "lively_setup_x86_full", "livelycu/Livelycu.exe": "lively_command_utility.zip",
               "Lively.scr": "lively_utility_screensaver.zip"}
    if all(os.path.isfile(os.path.join(pasta, k)) for k in precisa):
        return
    with urllib.request.urlopen(f"https://api.github.com/repos/{LIVELY_REPO}/releases/latest") as r:
        assets = {a["name"]: a["browser_download_url"] for a in json.load(r)["assets"]}
    for alvo, prefixo in precisa.items():
        destino = os.path.join(pasta, alvo)
        if os.path.isfile(destino):
            continue
        url = next(u for n, u in assets.items() if n.startswith(prefixo))
        if url.endswith(".zip"):
            with urllib.request.urlopen(url) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            nome = next(n for n in z.namelist() if n.lower().endswith(os.path.basename(alvo).lower()))
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            with open(destino, "wb") as f:
                f.write(z.read(nome))
        else:
            baixar(url, destino)


def main():
    log("== Light Windows: preparando o pacote ==")
    if not os.path.isfile(ISO_ORIGINAL):
        sys.exit(f"ISO original não encontrada: {ISO_ORIGINAL}")
    exe = os.path.join(LS, "dist", "LightStudio", "LightStudio.exe")
    if not os.path.isfile(exe):
        sys.exit("LightStudio.exe não existe. Rode LightStudio\\build_exe.bat primeiro.")

    conf = meu_pc()
    garantir_lively()
    # 0. pacote limpo a partir da base (visual, papel de parede, Lively...)
    if os.path.isdir(PAYLOAD):
        shutil.rmtree(PAYLOAD)
    shutil.copytree(os.path.join(AQUI, "payload_base"), PAYLOAD)
    shutil.copytree(os.path.dirname(exe), os.path.join(PAYLOAD, "LightStudio"),
                    ignore=shutil.ignore_patterns("*.log"))
    shutil.copy2(os.path.join(LS, "ui", "assets", "lightstudio.ico"), os.path.join(PAYLOAD, "lightstudio.ico"))
    log("  + Light Studio e visual")

    # 1. backup do que mora no C:
    bid = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    pasta_bkp = os.path.join(HD_BACKUP, "LightBackup", bid)
    sel = itens_backup(conf)
    registros = []
    if sel:
        log(f"  backup em {pasta_bkp}")
        registros = backup.fazer_backup(sel, pasta_bkp, None, lambda t, n, tot: log(f"  [{n}/{tot}] {t}"))

    # 2. programas (o que vem marcado no catálogo) + seus pacotes
    cat = ler("catalogo.json")
    programas = []
    pac_dir = os.path.join(PAYLOAD, "pacotes")
    for item in cat["itens"]:
        if item["id"] in NAO_INSTALAR:
            continue
        item = dict(item)
        marcado = bool(item.get("padrao"))   # os outros aparecem desmarcados no Light Studio, pra escolher
        if item["tipo"] == "pacote":
            cand = [c for c in conf.get("pacotes", {}).get(item["id"], []) if os.path.isfile(c)]
            if not cand:
                cand = backup.procurar_instalador(item.get("busca") or item["id"])
            if not cand:
                if marcado:
                    log(f"  ! {item['nome']}: não achei o instalador; fica de fora (instale depois)")
                continue
            os.makedirs(pac_dir, exist_ok=True)
            shutil.copy2(cand[0], pac_dir)
            item["arquivoLocal"] = os.path.join(LIGHT_DIR, "pacotes", os.path.basename(cand[0]))
            item["args"] = item.get("args") or "/S"
            log(f"  + pacote {item['nome']}: {os.path.basename(cand[0])}")
        programas.append({"item": item, "pasta": None, "on": marcado})
    log(f"  {len(programas)} programas no manifesto ({sum(p['on'] for p in programas)} já marcados)")

    # 3. bibliotecas Python / Node deste PC
    try:
        libs = sistema.bibliotecas()
        bibliotecas = {k: [d["nome"] for d in libs.get(k, [])] for k in ("python", "node")}
    except Exception as e:
        log(f"  aviso: não consegui listar as bibliotecas ({e})")
        bibliotecas = {"python": [], "node": []}
    log(f"  bibliotecas: {len(bibliotecas['python'])} Python, {len(bibliotecas['node'])} Node")

    manifesto = {
        "id": bid, "criado": datetime.datetime.now().isoformat(timespec="seconds"),
        "pcOrigem": sistema.nome_pc(), "versao": "1.0", "autor": "Felipe Indejejczak",
        "programas": programas,
        "backup": {"local": {"tipo": "hd", "pasta": pasta_bkp, "id": bid}, "itens": registros},
        "bibliotecas": bibliotecas,
    }
    with open(os.path.join(PAYLOAD, "manifesto.json"), "w", encoding="utf-8") as f:
        json.dump(manifesto, f, ensure_ascii=False, indent=1)
    if registros:
        with open(os.path.join(pasta_bkp, "manifesto.json"), "w", encoding="utf-8") as f:
            json.dump(manifesto, f, ensure_ascii=False, indent=1)

    # 4. configuração do motor
    leveza = ler("leveza.json")
    remover = [i["id"] for g in leveza for i in g["itens"] if i["padrao"]]
    cfg = {
        "iso": ISO_ORIGINAL, "edicao": "Windows 10 Pro", "trabalho": TRAB, "saida": SAIDA,
        "rotulo": "LIGHT_WINDOWS", "remover": remover, "payload": PAYLOAD,
        "drivers": os.path.join(TRAB, "drivers"), "exportarDrivers": bool(conf.get("exportarDrivers", True)),
        "python": sys.executable,
    }
    with open(os.path.join(TRAB, "engine_config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    log("== pacote pronto ==")


if __name__ == "__main__":
    main()
