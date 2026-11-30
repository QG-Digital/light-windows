# Light Studio

Transforme o seu PC num Windows 10 leve, sem perder nada.

O Light Studio roda no seu PC atual e faz três coisas:

1. **Leveza**: monta uma ISO do Windows 10 a partir da ISO **oficial** da Microsoft, sem Cortana, apps de propaganda, telemetria, OneDrive, Internet Explorer e outros pesos. Tudo vem desligado e você reativa o que quiser.
2. **Programas**: descobre o que está instalado e deixa você escolher o que volta no Windows novo e **em qual HD/pasta** cada programa fica, pra o C: continuar leve.
3. **Backup**: acha seus arquivos, saves, mapas e mods (Warcraft III, GDLauncher, Hytale, Minecraft e milhares de jogos via [manifesto do Ludusavi](https://github.com/mtkennerly/ludusavi-manifest)), exporta os drivers e guarda tudo dentro da ISO ou em outro HD.

Depois de instalar, o próprio Light Studio abre no primeiro login, reinstala os programas baixando dos sites oficiais e devolve cada arquivo pro lugar onde estava.

> Desenvolvido por **Felipe Indejejczak**.

## Como usar

1. Baixe a ISO oficial do Windows 10 (pelo site da Microsoft ou pelo botão Baixar do [Rufus](https://rufus.ie)).
2. Abra o `LightStudio.exe` como administrador.
3. Siga as quatro etapas: Leveza, Programas, Backup e Construir.
4. Grave a ISO num pen drive (Rufus) e instale normalmente. Na tela de partições, formate **só** a partição do Windows.

## Rodar pelo código-fonte

```bat
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

Pra gerar o `.exe`: `build_exe.bat`.

## Como funciona por dentro

| Peça | O que usa |
|---|---|
| Interface | HTML, CSS e JS num WebView ([pywebview](https://pywebview.flowrl.com)) |
| ISO | DISM (já vem no Windows) e oscdimg (Windows ADK oficial) |
| Programas | instaladores oficiais (sites e releases do GitHub) |
| Saves de jogos | regras próprias + manifesto do Ludusavi (MIT) |
| Escritório | suíte [Craft](https://github.com/storytold) (WordCraft, GridCraft, DeckCraft, PdfCraft) como opção |

## O que este projeto não faz

- Não distribui ISO do Windows nem instaladores de terceiros: cada pessoa gera a própria ISO a partir da original da Microsoft.
- Não remove o Edge (o Windows e o próprio Light Studio dependem do WebView2).
- Não escolhe partição sozinho na instalação, pra nunca apagar o HD errado.

## Licença

MIT. Fonte Bricolage Grotesque sob SIL Open Font License (`ui/fonts/OFL.txt`).
