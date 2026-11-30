"""
Light Windows - pinta o fundo e o logo do instalador dentro do spwizimg.dll.

Troca, no lugar, os bitmaps 517 (fundo 1024x768, 24 bits), 409 e 411 (logo 178x49 / 178x47,
32 bits com transparência) pelas artes da pasta 'instalador'. O tamanho de cada imagem é o
mesmo do original, então o arquivo não muda de tamanho.

uso: python patch_spwizimg.py <spwizimg.dll original> <saida.dll> [pasta das artes]
Desenvolvido por Felipe Indejejczak - MIT
"""
import os
import struct
import sys

import pefile

ARTES = {517: "background.bmp", 409: "logo_409.bgra", 411: "logo_411.bgra"}


def pixels(caminho):
    dados = open(caminho, "rb").read()
    if caminho.lower().endswith(".bmp"):
        return dados[struct.unpack("<I", dados[10:14])[0]:]
    return dados


def main(origem, destino, pasta):
    pe = pefile.PE(origem)
    data = bytearray(open(origem, "rb").read())
    trocados = 0
    for tipo in pe.DIRECTORY_ENTRY_RESOURCE.entries:
        if tipo.id != 2:  # RT_BITMAP
            continue
        for e in tipo.directory.entries:
            if e.id not in ARTES:
                continue
            st = e.directory.entries[0].data.struct
            off = pe.get_offset_from_rva(st.OffsetToData)
            hs, w, h, _, bpp = struct.unpack("<IiiHH", data[off:off + 16])
            tam = ((w * bpp + 31) // 32) * 4 * abs(h)
            px = pixels(os.path.join(pasta, ARTES[e.id]))[:tam]
            if len(px) != tam:
                sys.exit(f"arte {ARTES[e.id]} não bate com {w}x{h} {bpp} bits")
            data[off + hs:off + hs + tam] = px
            trocados += 1
    pe.close()
    open(destino, "wb").write(data)
    pe2 = pefile.PE(destino)
    pe2.OPTIONAL_HEADER.CheckSum = pe2.generate_checksum()
    pe2.write(destino)
    print(f"spwizimg.dll: {trocados} imagens trocadas")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2],
         sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "instalador"))
