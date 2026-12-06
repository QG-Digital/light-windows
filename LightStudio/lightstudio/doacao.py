"""Light Studio - doações para a QG.Digital (Pix pelo Asaas/Mercado Pago, nos Workers da QG.Digital).

Mesma infraestrutura do Extrator de Empresas. Sem dependências externas.
Desenvolvido por Felipe Indejejczak - QG.Digital
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import uuid
from datetime import datetime

URL_PIX = "https://asaas-localinsta.qgdigital.workers.dev/gerar"
URL_VERIFICAR = "https://asaas-localinsta.qgdigital.workers.dev/verificar/"
LINK_QG = "https://qg-digital.github.io/institucional/"
LINK_GITHUB = "https://github.com/QG-Digital/light-windows"
MINIMO = 5.0
_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "LightStudio")
_PEND = os.path.join(_DIR, "doacoes_pendentes.json")
_HIST = os.path.join(_DIR, "doacoes.json")


def _http(url, dados=None, timeout=20):
    corpo = json.dumps(dados).encode("utf-8") if dados is not None else None
    req = urllib.request.Request(url, data=corpo, method="POST" if corpo is not None else "GET",
                                 headers={"Content-Type": "application/json", "User-Agent": "LightStudio/2"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt = r.read().decode("utf-8", "ignore")
            return r.status, (json.loads(txt) if txt.strip() else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "ignore") or "{}")
        except ValueError:
            return e.code, {}


def _ler(f, padrao):
    try:
        with open(f, encoding="utf-8") as h:
            return json.load(h)
    except (OSError, ValueError):
        return padrao


def _gravar(f, d):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as h:
        json.dump(d, h, ensure_ascii=False, indent=1)


def pix(valor) -> dict:
    try:
        v = round(float(str(valor).replace("R$", "").replace(",", ".")), 2)
    except ValueError:
        return {"ok": False, "erro": "Valor inválido."}
    if v < MINIMO:
        return {"ok": False, "erro": f"O valor mínimo é R$ {MINIMO:.2f}".replace(".", ",")}
    try:
        cod, p = _http(URL_PIX, {"transaction_amount": v, "description": "Doacao_QG_Digital_LightStudio",
                                 "email": f"doacao_{uuid.uuid4().hex[:8]}@localinsta.com"})
    except Exception as e:
        return {"ok": False, "erro": f"Sem conexão com o servidor de pagamento ({e})."}
    t = (p.get("point_of_interaction") or {}).get("transaction_data") or {}
    if 200 <= cod < 300 and p.get("id") and t.get("qr_code_base64"):
        pend = _ler(_PEND, {})
        pend[str(p["id"])] = {"valor": v, "criado": datetime.now().isoformat(timespec="seconds")}
        _gravar(_PEND, pend)
        return {"ok": True, "id": str(p["id"]), "qr": t["qr_code_base64"], "copia": t.get("qr_code", ""), "valor": v}
    return {"ok": False, "erro": p.get("error") or p.get("message") or "Não foi possível gerar o Pix."}


def verificar(pid: str) -> dict:
    pid = str(pid)
    try:
        cod, p = _http(URL_VERIFICAR + urllib.request.quote(pid), timeout=15)
    except Exception:
        return {"ok": False, "status": "sem_conexao"}
    if cod == 200 and p.get("status") == "approved":
        hist = _ler(_HIST, [])
        if not any(h.get("id") == pid for h in hist):
            hist.append({"id": pid, "valor": p.get("transaction_amount") or _ler(_PEND, {}).get(pid, {}).get("valor"),
                         "data": datetime.now().isoformat(timespec="seconds")})
            _gravar(_HIST, hist)
        return {"ok": True}
    return {"ok": False, "status": p.get("status")}


def historico() -> list:
    return _ler(_HIST, [])
