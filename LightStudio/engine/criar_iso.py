"""Light Studio - gera uma ISO bootável (BIOS + UEFI) a partir de uma pasta, sem o Windows ADK.

Plano B do oscdimg: usa o pycdlib (Python puro). UDF 2.60 + ISO9660 (igual ao oscdimg -u2) nível 4.
Uso: python criar_iso.py <pasta> <saida.iso> [rotulo]
Feito pela QG.Digital - desenvolvido por Felipe Indejejczak (MIT)
"""
import os
import re
import sys

import pycdlib


def iso_nome(nome: str, pasta: bool) -> str:
    n = re.sub(r"[^A-Z0-9_.]", "_", nome.upper())
    if pasta:
        return n.replace(".", "_")[:31] or "_"
    base, ext = (n.rsplit(".", 1) + [""])[:2] if "." in n else (n, "")
    base = base.replace(".", "_")[:24] or "_"
    return f"{base}.{ext[:6]};1"


def main(pasta, saida, rotulo="LIGHT_WINDOWS"):
    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=4, udf="2.60", vol_ident=rotulo[:32])
    mapa = {os.path.normcase(pasta): "/"}
    usados = {}
    caminhos = {}
    total = 0
    for raiz, dirs, arqs in os.walk(pasta):
        pai = mapa[os.path.normcase(raiz)]
        rel = os.path.relpath(raiz, pasta).replace("\\", "/")
        rel = "" if rel == "." else "/" + rel
        dirs.sort()
        for d in dirs:
            nome = iso_nome(d, True)
            chave = (pai, nome)
            n = 1
            while chave in usados:
                nome = iso_nome(d, True)[:28] + f"_{n}"
                chave = (pai, nome)
                n += 1
            usados[chave] = 1
            ip = (pai.rstrip("/") + "/" + nome)
            iso.add_directory(ip, udf_path=f"{rel}/{d}")
            mapa[os.path.normcase(os.path.join(raiz, d))] = ip
        for a in sorted(arqs):
            nome = iso_nome(a, False)
            chave = (pai, nome)
            n = 1
            while chave in usados:
                b, e = nome.split(";")[0].rsplit(".", 1) if "." in nome else (nome, "")
                nome = f"{b[:20]}_{n}.{e};1"
                chave = (pai, nome)
                n += 1
            usados[chave] = 1
            caminho = os.path.join(raiz, a)
            caminhos[(rel + "/" + a).lower()] = pai.rstrip("/") + "/" + nome
            iso.add_file(caminho, iso_path=pai.rstrip("/") + "/" + nome, udf_path=f"{rel}/{a}")
            total += os.path.getsize(caminho)
    # boot BIOS e UEFI (mesmo layout do oscdimg -bootdata:2#p0,e,b...#pEF,e,b...)
    etfs = caminhos["/boot/etfsboot.com"]
    # efisys_noprompt.bin: dá boot direto, sem o "Press any key to boot from CD"
    efi_rel = "/efi/microsoft/boot/efisys_noprompt.bin" if "/efi/microsoft/boot/efisys_noprompt.bin" in caminhos else "/efi/microsoft/boot/efisys.bin"
    efi = caminhos[efi_rel]
    iso.add_eltorito(etfs, bootcatfile="/BOOT.CAT;1", media_name="noemul", boot_load_size=8, platform_id=0)
    efi_setores = os.path.getsize(os.path.join(pasta, *efi_rel.strip("/").split("/"))) // 512
    iso.add_eltorito(efi, bootcatfile="/BOOT.CAT;1", media_name="noemul", boot_load_size=efi_setores, platform_id=0xEF, efi=True)
    print(f"Gravando {total / 1e9:.2f} GB em {saida}...", flush=True)
    ultimo = [0]

    def prog(feito, tot, _):
        p = int(feito * 100 / tot)
        if p >= ultimo[0] + 5:
            ultimo[0] = p
            print(f"  {p}%", flush=True)
    iso.write(saida, progress_cb=prog)
    iso.close()
    print("ISO_FINAL=" + saida, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "LIGHT_WINDOWS")
