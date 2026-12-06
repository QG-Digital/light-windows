# Light Studio · Light Windows

**Leve. Limpo. Seu.** Um Windows 10 leve, montado do seu jeito a partir da ISO **oficial** da Microsoft.

Feito pela [QG.Digital](https://felqgdigital.com.br/) · desenvolvido por **Felipe Indejejczak** · **código aberto (MIT)**

[**⬇ Baixar o Light Studio Creator**](https://github.com/QG-Digital/light-windows/releases/latest/download/LightStudio-Creator-Windows.zip) · [Todas as versões](https://github.com/QG-Digital/light-windows/releases)

---

## Os dois programas

Um código só gera dois EXEs:

| Programa | Onde roda | O que faz |
|---|---|---|
| **LightStudio Creator.exe** | no PC que você usa hoje | Dá uma nota de 1 a 5 estrelas pro hardware e sugere um perfil. Você escolhe o que sai do Windows (210 itens), o que volta instalado (106 programas) e o que vai pro backup em outro HD (projetos, saves, mods de Minecraft, mapas, pastas). Depois o **compilador** gera a ISO a partir da ISO original da Microsoft. |
| **LightStudio.exe** (painel) | dentro do Windows novo | Painel no estilo do [Winhance](https://github.com/memstechtips/winhance): instala e desinstala programas por categoria numa pasta base fora do C:, liga e desliga ajustes (e desfaz), ativa HDs que estão offline ou sem letra, deixa Python/Node/Git/NSIS no PATH, ferramentas de manutenção e devolve o backup no lugar. |

O Creator pode gerar dois tipos de ISO:

- **Do meu PC (compilador):** faz o backup deste PC, leva os drivers e a lista dos seus programas. Depois de formatar, o painel devolve tudo.
- **Pronta (crua):** Windows Light zerado, sem nada do PC. Só vem o Light Studio pra montar o resto.

## Perfis de leveza

| Perfil | Itens | O que tira |
|---|---|---|
| **Windows Lite** | 71 | Propaganda, telemetria e apps de fábrica. O resto continua. |
| **Recomendado** | 147 | Bastante coisa. Store, Calculadora, Fotos, Defender e Update continuam. |
| **Windows Light** | 208 | Tudo: sem Store, Edge, Defender, Update, Calculadora, Bloco de Notas, Paint, busca, impressão e mitigação Spectre/Meltdown; usuário criado sozinho. |

Cada item é opcional e tem um risco (*seguro*, *pode fazer falta*, *pode quebrar algo*). O que sai pode ter um substituto de código aberto que se instala sozinho no primeiro login: Edge → Firefox/Brave/Vivaldi, Bloco de Notas → Notepad++, Calculadora → Qalculate!, Fotos → ImageGlass, Paint → Pinta, busca → Everything, e por aí vai.

## Regras que o Light Studio respeita

- A escolha do disco na instalação continua **manual**: ninguém formata o HD errado.
- Programas vão pra uma pasta base fora do C: (ex.: `D:\Programas\<Nome>`).
- Só ferramentas oficiais da Microsoft: **DISM** (já vem no Windows) e **oscdimg** (Windows ADK, baixado da Microsoft se faltar). Sem o ADK, a ISO é montada com [pycdlib](https://github.com/clalancette/pycdlib).
- Nenhum crack: a ativação é com a sua licença do Windows. A ISO original vem do site da Microsoft.

## Gerar a partir do código

Precisa de Windows 10/11, [Python 3.12 ou 3.13](https://www.python.org/) e uns 40 GB livres.

1. Coloque a ISO oficial do Windows 10 22H2 em `iso_original\`.
2. Dois cliques em **`Compilar Light Studio.cmd`**: cria o ambiente Python e gera `LightStudio\dist\LightStudio\` com os dois EXEs.
3. Abra o **LightStudio Creator.exe** e siga as abas. Ou, sem janela:
   - `Gerar ISO Light (pronta).cmd` → `saida\LightWindows_Light.iso`
   - `Gerar ISO do meu PC.cmd` → `saida\LightWindows.iso` (ajuste `iso_final\meu_pc_compilador.json` antes)
4. Grave num pen drive com o [Rufus](https://rufus.ie) e instale. `Testar ISO na VirtualBox.cmd` cria uma VM pra testar antes.

### Pasta de instaladores (opcional)

Não precisa ter nada: o que não estiver na pasta é baixado da internet. Se você já tem instaladores (`.exe`, `.msi`, `.zip`), escolha a pasta em **Programas** (no Creator e no painel). O Light Studio reconhece cada arquivo pelo nome (`FirefoxSetup.exe`, `vlc-3.0.24-win64.exe`, `gimp-3.0.4-setup.exe`...) e marca o programa com a etiqueta **na pasta**. No Creator dá pra levar esses instaladores pra dentro da ISO, e aí o Windows novo instala até sem internet. Uma pasta `instaladores\` ao lado do projeto ou `Instaladores\` na raiz de qualquer disco entra sozinha. Numa ISO pra distribuir, leve só instaladores que podem ser redistribuídos.

### Usuário automático e primeiro login

Com o usuário automático ligado, a conta (padrão `Light`) é criada pela própria instalação do Windows. A tela de login já mostra ela e pede pra criar a senha. Depois de entrar, enquanto os programas automáticos se instalam, uma tela "aguarde" fica por cima e fecha sozinha quando tudo acaba.

## Estrutura

| Caminho | O quê |
|---|---|
| `LightStudio/lightstudio/` | o app em Python + [pywebview](https://pywebview.flowrl.com/): `app.py` (API da interface), `hardware.py` (nota), `backup.py`, `instalador.py`, `painel.py` (ajustes, discos, PATH), `unattend.py`, `doacao.py` |
| `LightStudio/ui/` | a interface (HTML, CSS e JS) |
| `LightStudio/dados/` | `leveza.json` (o que dá pra tirar), `catalogo.json` (programas), `hardware.json` (tabela da nota) |
| `LightStudio/engine/` | o compilador: `build_iso.ps1` (DISM, registro offline, serviços, tarefas), `oscdimg.ps1` e `criar_iso.py` |
| `LightStudio/ferramentas/` | geradores dos catálogos e o teste que roda tudo no seu PC e escreve um relatório |
| `iso_final/payload_base/visual/` | artes do instalador e da conta; `patch_spwizimg.py` pinta o instalador no `spwizimg.dll` da **sua** ISO |

## Apoie

O Light Studio é gratuito. Se ele te ajudou, dá pra doar por Pix dentro do app (aba **Sobre e apoio**).

## Licenças

- Light Studio / Light Windows: [MIT](LICENSE) © Felipe Indejejczak.
- Fonte Bricolage Grotesque: SIL Open Font License.
- Windows, DISM e oscdimg são da Microsoft. Nenhum arquivo da Microsoft vem neste repositório nem nos EXEs.
