"""Light Studio - teste de verdade no PC (sem janela): roda cada função e escreve um relatório.
Uso: python ferramentas\\teste_light_studio.py   -> teste_relatorio.txt na pasta LightStudio
Feito pela QG.Digital - Felipe Indejejczak
"""
import json
import os
import sys
import time
import traceback

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)
os.environ["LIGHTSTUDIO_APP"] = "creator"
from lightstudio import app, backup, hardware, painel, sistema  # noqa: E402

linhas, falhas = [], 0


def teste(nome, f, resumo=lambda r: str(r)[:300]):
    global falhas
    t0 = time.time()
    try:
        r = f()
        linhas.append(f"[OK]    {nome} ({time.time() - t0:.1f}s): {resumo(r)}")
        return r
    except Exception:
        falhas += 1
        linhas.append(f"[FALHA] {nome}: {traceback.format_exc()[-700:]}")


api = app.Api()
ini = teste("iniciar()", api.iniciar, lambda r: f"app={r['app']} admin={r['admin']} discos={[d['letra'] for d in r['discos']]} base={r['basePadrao']} locais={r['locaisPadrao']}")
hw = teste("hardware.ler()", hardware.ler, lambda r: json.dumps(r, ensure_ascii=False)[:600])
if hw:
    teste("hardware.nota()", lambda: hardware.nota(hw, os.path.join(app.DADOS, "hardware.json")),
          lambda r: f"{r['estrelas']} estrelas, {r['pontos']}/100, sugere {r['perfilSugerido']} | " + " | ".join(f"{p['item']}: {p['valor']} {p['pontos']}/{p['max']}" for p in r["partes"]))
teste("catálogos", lambda: (len([i for g in api._leveza["grupos"] for i in g["itens"]]), len(api._catalogo["itens"])),
      lambda r: f"{r[0]} itens de leveza, {r[1]} programas")
teste("programas instalados", api.escanear_programas, lambda r: f"{r['total']} instalados, {len(r['detectados'])} do catálogo: {sorted(r['detectados'])}")
teste("estado dos ajustes", lambda: painel.estado(api._leveza),
      lambda r: f"{sum(v == 'sim' for v in r.values())} aplicados, {sum(v == 'nao' for v in r.values())} não, {sum(v == 'parcial' for v in r.values())} em parte, {sum(v == 'ausente' for v in r.values())} já não existem, {sum(v == 'iso' for v in r.values())} só ISO")
teste("discos (offline/sem letra)", painel.discos_detalhe, lambda r: "; ".join(f"disco {d['numero']} {d['nome']} {d['gb']}GB offline={d['offline']} partições={[p['letra'] or 'sem letra' for p in d['particoes']]}" for d in r))
teste("PATH", painel.path_lista, lambda r: f"{len(r['maquina'])} no sistema, {len(r['usuario'])} do usuário")
teste("PATH: sugestões em A:\\Programas", lambda: painel.path_sugestoes([ini["basePadrao"] if ini else "A:\\Programas", "A:\\Programas Teste"]),
      lambda r: ", ".join(f"{s['nome']} ({'no PATH' if s['noPath'] else 'fora'})" for s in r))
teste("desinstaláveis", painel.instalados_com_desinstalador, lambda r: f"{len(r)} programas, {sum(p['silencioso'] for p in r)} desinstalam em silêncio")
teste("ISOs do Windows achadas", api._achar_isos, lambda r: str([i["caminho"] for i in r]))
teste("backup: descobrir (projetos, saves, mods)", lambda: backup.descobrir(sistema.programas_instalados(), app.pasta_config()),
      lambda r: f"{len(r)} itens: " + "; ".join(f"[{i['grupo']}] {i['nome']}" for i in r)[:1500])
teste("instaladores locais (Firefox, Notepad++, VLC...)", lambda: {c["id"]: os.path.basename(f) for c in api._catalogo["itens"]
      if (f := __import__("lightstudio.instalador", fromlist=["x"]).achar_local(c, ini["locaisPadrao"] if ini else []))},
      lambda r: f"{len(r)} achados: {r}")
teste("unattend + usuário", lambda: __import__("lightstudio.unattend", fromlist=["x"]).gerar(usuario="Light")[:60], lambda r: "ok")
def _pix():
    from lightstudio import doacao        # mesmo pedido que o app faz (o servidor recusa o "Python-urllib" padrão)
    return doacao._http(doacao.URL_VERIFICAR + "0", timeout=15)[0]
teste("doação (servidor Pix no ar?)", _pix, lambda r: f"respondeu HTTP {r}" + ("" if r == 200 else " (ERRO)"))
saida = os.path.join(AQUI, "teste_relatorio.txt")
with open(saida, "w", encoding="utf-8") as f:
    f.write(f"Light Studio {app.VERSAO} - teste em {time.strftime('%d/%m/%Y %H:%M')} - {falhas} falha(s)\n\n" + "\n".join(linhas))
print(open(saida, encoding="utf-8").read())
