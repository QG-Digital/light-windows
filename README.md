# Light Windows

Um Windows 10 leve, bonito e montado com programas open source do GitHub, feito a partir da ISO **oficial** da Microsoft.

> Desenvolvido por **Felipe Indejejczak**.

## O que ele faz

**Na ISO**
- Tira Cortana, telemetria, Xbox, OneDrive, notícias, propaganda, apps que vêm de fábrica e mais umas 70 coisas (tudo listado em [`LightStudio/dados/leveza.json`](LightStudio/dados/leveza.json)).
- Instalador com cara própria: fundo e logo do Light Windows no lugar da tela roxa da Microsoft.
- Pula as telas chatas da instalação: idioma, chave, contrato, região, rede, conta Microsoft, privacidade e o "Olá". **A escolha do disco continua manual**, pra ninguém formatar o HD errado.
- Tema escuro, cor âmbar, foto de usuário, tela de bloqueio, logo em "Sistema" e proteção de tela, tudo no visual Light Windows.
- Papel de parede **animado** (HTML + canvas) rodando no [Lively Wallpaper](https://github.com/rocksdanister/lively), que se instala sozinho no primeiro login.
- Opcional: leva os drivers do seu PC atual junto.

**Depois de instalar: o Light Studio**

No primeiro login abre o **Light Studio**, um app em Python + WebView. Você marca o que quer e aperta um botão só:
- baixa e instala os programas dos sites oficiais ou do GitHub, cada um na pasta/HD que você escolher (Firefox, Steam, Epic, Battle.net, Riot, GDLauncher, Discord, Betterbird, Python, Node, Git, Notepad++, Claude Code, VLC, ImageGlass, 7-Zip, FileZilla, MangoDisk e a suíte [Craft](https://github.com/storytold) no lugar do Office...);
- reinstala as bibliotecas Python e Node que você tinha;
- devolve o backup (mapas de jogos, mods, dados de apps) pro lugar certo.

## Como gerar a sua ISO

Precisa de: Windows 10/11, [Python 3.12](https://www.python.org/) (`py -3.12`), uns 40 GB livres e a ISO oficial do Windows 10 22H2 (baixe pelo site da Microsoft ou pelo [Rufus](https://rufus.ie)).

1. Coloque a ISO em `iso_original\Win10_22H2_BrazilianPortuguese_x64v1.iso` (ou ajuste o nome em `iso_final/preparar.py`).
2. *(Opcional)* Copie `iso_final/meu_pc.exemplo.json` para `iso_final/meu_pc.json` e diga quais pastas salvar no backup e onde estão os instaladores dos seus próprios programas.
3. Dois cliques em **`Gerar ISO.cmd`** e **Sim** no aviso de administrador. Ele compila o Light Studio, baixa o Lively, faz o backup e constrói a ISO em `saida\LightWindows.iso`. Leva de 1 a 2 horas.
4. Grave num pen drive com o Rufus e instale. Na tela de discos, apague/formate **só** a partição do Windows.

Só usa ferramentas oficiais: DISM (já vem no Windows) e oscdimg do Windows ADK (baixado da Microsoft se faltar).

## Estrutura

| Pasta | O quê |
|---|---|
| `Gerar ISO.cmd` | o botão: backup → pacote → ISO |
| `LightStudio/` | o app (Python + pywebview), o catálogo de programas e o motor `engine/build_iso.ps1` |
| `iso_final/preparar.py` | monta o pacote que vai em `C:\LightWindows` (Light Studio, manifesto, backup) |
| `iso_final/payload_base/` | papel de parede animado, respostas automáticas, artes do instalador e da conta |
| `iso_final/payload_base/visual/patch_spwizimg.py` | pinta o fundo e o logo do instalador no `spwizimg.dll` da sua ISO |

## Por que não tem a ISO pronta pra baixar?

O Windows é da Microsoft e a licença não permite redistribuir a ISO, nem modificada. Por isso o projeto distribui **o que transforma** a ISO oficial, não a ISO em si. Cada pessoa gera a sua, em casa, a partir do download oficial. A ativação continua sendo com a sua licença do Windows.

## Licenças

- Código do Light Windows / Light Studio: [MIT](LICENSE) © Felipe Indejejczak.
- Fonte Bricolage Grotesque: SIL Open Font License.
- Lively Wallpaper: GPL-3.0, baixado do GitHub oficial na hora de gerar (não vem neste repositório).
- Windows, DISM e oscdimg são da Microsoft.
