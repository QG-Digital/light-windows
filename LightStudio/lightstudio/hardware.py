"""Light Studio - lê o hardware do PC e dá uma nota em estrelas (0,5 a 5).

A nota compara com uma lista de hardwares atuais (dados/hardware.json): geração do processador,
núcleos, RAM, tipo de disco do Windows e placa de vídeo. Pensada pra quem formata PC em lote:
bate o olho e sabe se a máquina é um i3 de 2ª geração com 4 GB ou um Ryzen 5 com SSD.
Desenvolvido por Felipe Indejejczak - QG.Digital
"""
from __future__ import annotations

import json
import os
import re
import subprocess

WINDOWS = os.name == "nt"

_PS = r"""
$ErrorActionPreference='SilentlyContinue'
$c = Get-CimInstance Win32_Processor | Select-Object -First 1
$g = @(Get-CimInstance Win32_VideoController | ForEach-Object { @{ nome = $_.Name; vram = [int64]$_.AdapterRAM } })
$sysDisk = (Get-Partition -DriveLetter ($env:SystemDrive.Substring(0,1)) | Get-Disk)
$pd = Get-PhysicalDisk | Where-Object { $_.DeviceId -eq "$($sysDisk.Number)" } | Select-Object -First 1
$mb = Get-CimInstance Win32_BaseBoard | Select-Object -First 1
$cs = Get-CimInstance Win32_ComputerSystem
$os = Get-CimInstance Win32_OperatingSystem
$discos = @(Get-PhysicalDisk | ForEach-Object { @{ nome = $_.FriendlyName; tipo = "$($_.MediaType)"; bus = "$($_.BusType)"; gb = [math]::Round($_.Size/1e9) } })
@{
  cpu = $c.Name.Trim(); nucleos = $c.NumberOfCores; threads = $c.NumberOfLogicalProcessors; mhz = $c.MaxClockSpeed
  ram = [math]::Round($cs.TotalPhysicalMemory/1GB); gpus = $g
  discoSistema = @{ nome = $pd.FriendlyName; tipo = "$($pd.MediaType)"; bus = "$($pd.BusType)" }
  discos = $discos; placa = "$($mb.Manufacturer) $($mb.Product)"; fabricante = "$($cs.Manufacturer) $($cs.Model)"
  windows = "$($os.Caption) $($os.Version)"
} | ConvertTo-Json -Depth 4 -Compress
"""


def ler() -> dict:
    if not WINDOWS:
        return {"cpu": "Intel(R) Core(TM) i5-4590 CPU @ 3.30GHz", "nucleos": 4, "threads": 4, "mhz": 3300, "ram": 16,
                "gpus": [{"nome": "NVIDIA GeForce GTX 1050 Ti", "vram": 4294967296}],
                "discoSistema": {"nome": "KINGSTON SA400", "tipo": "SSD", "bus": "SATA"},
                "discos": [{"nome": "KINGSTON SA400", "tipo": "SSD", "bus": "SATA", "gb": 120}],
                "placa": "ASUS H81M", "fabricante": "To Be Filled", "windows": "Windows 10 Pro 10.0.19045"}
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _PS],
                       capture_output=True, text=True, errors="replace", creationflags=0x08000000, timeout=90)
    try:
        d = json.loads(r.stdout.strip() or "{}")
    except ValueError:
        d = {}
    g = d.get("gpus") or []
    d["gpus"] = g if isinstance(g, list) else [g]
    ds = d.get("discos") or []
    d["discos"] = ds if isinstance(ds, list) else [ds]
    return d


def _tabela(caminho_json: str) -> dict:
    try:
        with open(caminho_json, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"cpus": [], "gpus": []}


def _pontos_por_regex(nome: str, lista: list[dict], padrao: float) -> tuple[float, str]:
    for r in lista:
        if re.search(r["regex"], nome or "", re.I):
            return float(r["pontos"]), r.get("nota", "")
    return padrao, ""


def _cpu_intel_geracao(nome: str) -> int | None:
    m = re.search(r"i[3579]-(\d{4,5})", nome or "")
    if not m:
        return None
    num = m.group(1)
    return int(num[:2]) if len(num) == 5 else int(num[0])


def nota(hw: dict, tabela_json: str) -> dict:
    """Devolve {estrelas, pontos, partes:[{item, valor, pontos, max, dica}], perfilSugerido, resumo}."""
    tab = _tabela(tabela_json)
    partes = []

    # CPU (0-40)
    cpu = hw.get("cpu", "")
    p_cpu, dica = _pontos_por_regex(cpu, tab.get("cpus", []), -1)
    if p_cpu < 0:
        ger = _cpu_intel_geracao(cpu)
        if ger:
            nivel = {"3": 0, "5": 6, "7": 10, "9": 14}.get(re.search(r"i([3579])-", cpu).group(1), 0)
            p_cpu = min(40, max(4, (ger - 1) * 2.4 + nivel))
            dica = f"Intel {ger}ª geração"
        else:
            p_cpu = min(30, (hw.get("threads") or 2) * 2.5)
            dica = "Estimado pelos núcleos"
    p_cpu = min(40, p_cpu + max(0, ((hw.get("threads") or 0) - 8)) * 0.5)
    partes.append({"item": "Processador", "valor": f"{cpu} ({hw.get('nucleos')}C/{hw.get('threads')}T)",
                   "pontos": round(p_cpu, 1), "max": 40, "dica": dica})

    # RAM (0-25)
    ram = hw.get("ram") or 0
    p_ram = 3 if ram <= 2 else 7 if ram <= 4 else 13 if ram <= 8 else 20 if ram <= 16 else 25
    partes.append({"item": "Memória", "valor": f"{ram} GB", "pontos": p_ram, "max": 25,
                   "dica": "Pouca: prefira o perfil Light" if ram <= 4 else ""})

    # Disco do Windows (0-15)
    ds = hw.get("discoSistema") or {}
    tipo, bus = (ds.get("tipo") or "").upper(), (ds.get("bus") or "").upper()
    if bus == "NVME":
        p_d, txt = 15, "SSD NVMe"
    elif tipo == "SSD":
        p_d, txt = 12, "SSD SATA"
    elif tipo == "HDD":
        p_d, txt = 3, "HD mecânico"
    else:
        p_d, txt = 7, tipo or "desconhecido"
    partes.append({"item": "Disco do Windows", "valor": f"{ds.get('nome', '')} ({txt})", "pontos": p_d, "max": 15,
                   "dica": "Um SSD é a melhor troca que dá pra fazer neste PC" if p_d <= 3 else ""})

    # GPU (0-20)
    melhor, nome_gpu, dica_g = 2.0, "", ""
    for g in hw.get("gpus", []):
        p, d = _pontos_por_regex(g.get("nome", ""), tab.get("gpus", []), 2)
        if p >= melhor:
            melhor, nome_gpu, dica_g = p, g.get("nome", ""), d
    partes.append({"item": "Placa de vídeo", "valor": nome_gpu or "integrada", "pontos": melhor, "max": 20, "dica": dica_g})

    total = sum(p["pontos"] for p in partes)  # 0-100
    estrelas = max(0.5, min(5.0, round(total / 20 * 2) / 2))
    if estrelas <= 2:
        perfil, resumo = "light", "PC fraco: o Windows Light (tudo desligado) faz muita diferença aqui."
    elif estrelas <= 3.5:
        perfil, resumo = "rec", "PC intermediário: o Recomendado deixa ele leve sem perder nada do dia a dia."
    else:
        perfil, resumo = "lite", "PC forte: o Lite já basta; desligue mais coisas só se quiser."
    return {"estrelas": estrelas, "pontos": round(total), "partes": partes, "perfilSugerido": perfil, "resumo": resumo}
