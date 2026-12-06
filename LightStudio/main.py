"""Light Studio v2 - ponto de entrada.

LightStudio.exe          -> painel do Windows (estilo Winhance)
LightStudio Creator.exe  -> compilador da ISO
python main.py --construir config.json  -> gera a ISO sem janela
Feito pela QG.Digital - desenvolvido por Felipe Indejejczak (MIT)
"""
from lightstudio.app import main

if __name__ == "__main__":
    main()
