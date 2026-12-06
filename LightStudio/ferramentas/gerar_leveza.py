# -*- coding: utf-8 -*-
"""Gera LightStudio/dados/leveza.json (v2) - o catálogo de tudo que dá pra tirar do Windows 10 22H2.

Perfis:
  lite  = Windows Lite      -> só propaganda, telemetria e lixo óbvio
  rec   = Recomendado        -> bastante coisa, mas tudo que é do dia a dia continua
  light = Windows Light      -> a capa da gaita: quase nada sobra (sem Store, Edge, Defender...)
risco: 0 = sem efeito colateral | 1 = pode fazer falta pra alguém | 2 = pode quebrar algo

Tipos (prefixo do id):
  app:<Nome>     pacote Appx provisionado (Remove-AppxProvisionedPackage)
  sys:<Pasta>    app de sistema em Windows\\SystemApps (apaga pasta + tira do registro de inbox)
  cap:<padrão>   capability (Remove-WindowsCapability)
  feat:<Nome>    recurso opcional (Disable-WindowsOptionalFeature -Remove)
  pkg:<padrão>   pacote CBS (Remove-WindowsPackage)
  x:<id>         ajuste: campos reg / svc / tarefas / arquivos / pos / especial
Desenvolvido por Felipe Indejejczak - QG.Digital
"""
import json
import os
import sys

L, R, G = "lite", "rec", "light"
TODOS = [L, R, G]
RG = [R, G]
SG = [G]

CU = r"Software\Microsoft\Windows\CurrentVersion"
PW = r"Policies\Microsoft\Windows"
grupos = []


def grupo(nome, desc, itens):
    grupos.append({"grupo": nome, "desc": desc, "itens": itens})


def it(id_, nome, desc, perfis, risco=0, **kw):
    d = {"id": id_, "nome": nome, "desc": desc, "perfis": perfis, "risco": risco}
    d.update(kw)
    return d


def reg(h, path, name, val, tipo="DWORD", rev=None):
    """h: SOFT (HKLM\\SOFTWARE) | SYS (HKLM\\SYSTEM\\CurrentControlSet) | USER (HKCU / Default user)
    rev: valor pra desfazer no painel (None = apagar o valor)."""
    if h == "SOFT" and path.lower().startswith("software\\"):
        path = path[9:]
    return [h, path, name, val, tipo, rev]


# --------------------------------------------------------------------------- APPS
apps = [
    ("Microsoft.549981C3F5F10", "Cortana", "Assistente de voz da Microsoft", TODOS),
    ("Microsoft.BingWeather", "Clima", "Previsão do tempo do MSN", TODOS),
    ("Microsoft.GetHelp", "Obter Ajuda", "Suporte da Microsoft", TODOS),
    ("Microsoft.Getstarted", "Dicas", "Tutorial do Windows", TODOS),
    ("Microsoft.Microsoft3DViewer", "Visualizador 3D", "Abre modelos 3D", TODOS),
    ("Microsoft.MicrosoftOfficeHub", "Office (propaganda)", "Atalho de propaganda do Microsoft 365", TODOS),
    ("Microsoft.MicrosoftSolitaireCollection", "Paciência", "Jogos de cartas com anúncio", TODOS),
    ("Microsoft.MixedReality.Portal", "Realidade Misturada", "Portal de óculos VR", TODOS),
    ("Microsoft.Office.OneNote", "OneNote", "Caderno do Office", TODOS),
    ("Microsoft.People", "Pessoas", "Agenda de contatos", TODOS),
    ("Microsoft.SkypeApp", "Skype", "Chamadas Skype (descontinuado)", TODOS),
    ("Microsoft.Wallet", "Carteira", "Microsoft Pay", TODOS),
    ("Microsoft.WindowsFeedbackHub", "Hub de Feedback", "Mandar feedback pra Microsoft", TODOS),
    ("Microsoft.WindowsMaps", "Mapas", "Mapas offline", TODOS),
    ("Microsoft.YourPhone", "Seu Telefone", "Integração com o celular", TODOS),
    ("Microsoft.MSPaint", "Paint 3D", "O Paint clássico é outro item", RG),
    ("Microsoft.MicrosoftStickyNotes", "Notas Autoadesivas", "Post-its na tela", RG),
    ("microsoft.windowscommunicationsapps", "Email e Calendário", "Cliente de email nativo", RG),
    ("Microsoft.WindowsAlarms", "Alarmes e Relógio", "Também é o cronômetro", RG),
    ("Microsoft.WindowsCamera", "Câmera", "App da webcam (a webcam continua funcionando em outros apps)", RG),
    ("Microsoft.WindowsSoundRecorder", "Gravador de Voz", "Grava o microfone", RG),
    ("Microsoft.ZuneMusic", "Groove Música", "Player de música", RG),
    ("Microsoft.ZuneVideo", "Filmes e TV", "Player de vídeo", RG),
    ("Microsoft.XboxApp", "Xbox Console Companion", "App antigo do Xbox", RG),
    ("Microsoft.XboxGameOverlay", "Xbox Game Overlay", "Sobreposição em jogos", RG),
    ("Microsoft.XboxGamingOverlay", "Xbox Game Bar", "Win+G e gravação de jogos", RG),
    ("Microsoft.XboxSpeechToTextOverlay", "Xbox Fala para Texto", "Legenda de voz no Game Bar", RG),
]
apps_light = [
    ("Microsoft.Xbox.TCUI", "Xbox TCUI", "Telas de perfil do Xbox (alguns jogos da Store usam)", 1),
    ("Microsoft.XboxIdentityProvider", "Xbox Identity", "Login Xbox nos jogos (Game Pass precisa)", 1),
    ("Microsoft.WindowsCalculator", "Calculadora", "A calculadora do Windows", 1),
    ("Microsoft.Windows.Photos", "Fotos", "Visualizador de imagens padrão (instale o ImageGlass pelo painel)", 1),
    ("Microsoft.ScreenSketch", "Captura e Esboço", "Print com Win+Shift+S", 1),
    ("Microsoft.HEIFImageExtension", "Extensão HEIF", "Abre fotos .heic de iPhone", 0),
    ("Microsoft.VP9VideoExtensions", "Extensão VP9", "Vídeos VP9 nos apps da Microsoft", 0),
    ("Microsoft.WebMediaExtensions", "Extensões de mídia web", "OGG/Vorbis nos apps da Microsoft", 0),
    ("Microsoft.WebpImageExtension", "Extensão WebP", "Miniaturas .webp no Explorer", 1),
    ("Microsoft.StorePurchaseApp", "Compras da Store", "Tela de pagamento da Store", 1),
    ("Microsoft.WindowsStore", "Microsoft Store", "A loja. Sem ela, apps da Store não instalam", 2),
    ("Microsoft.DesktopAppInstaller", "Instalador de Apps (winget)", "Instala .appx e o winget", 1),
]
itens = [it("app:" + a, n, d, p) for a, n, d, p in apps]
itens += [it("app:" + a, n, d, SG, r) for a, n, d, r in apps_light]
grupo("Apps que vêm com o Windows", "Sai da ISO. No Windows instalado, desinstala.", itens)

# ----------------------------------------------------------------------- SYSTEM APPS
sysapps = [
    ("Microsoft.MicrosoftEdge_8wekyb3d8bbwe", "Edge Legacy (antigo)", "O Edge velho escondido no sistema", RG, 0),
    ("Microsoft.MicrosoftEdgeDevToolsClient_8wekyb3d8bbwe", "Ferramentas do Edge Legacy", "DevTools do Edge antigo", RG, 0),
    ("Microsoft.Windows.PeopleExperienceHost_cw5n1h2txyewy", "Pessoas na barra", "Contatos fixados na barra", RG, 0),
    ("Microsoft.Windows.ParentalControls_cw5n1h2txyewy", "Controle dos pais", "Family Safety", RG, 0),
    ("Microsoft.XboxGameCallableUI_cw5n1h2txyewy", "Xbox Callable UI", "Telas de Xbox chamadas por jogos", RG, 0),
    ("Microsoft.Windows.NarratorQuickStart_8wekyb3d8bbwe", "Narrador - início rápido", "Tutorial do Narrador", RG, 0),
    ("Microsoft.ECApp_8wekyb3d8bbwe", "Controle com os olhos", "Eye Control (rastreamento ocular)", RG, 0),
    ("Microsoft.Windows.CallingShellApp_cw5n1h2txyewy", "Chamadas pelo celular", "Atender ligação do celular no PC", RG, 0),
    ("Microsoft.Windows.ContentDeliveryManager_cw5n1h2txyewy", "Entrega de conteúdo", "Motor de apps sugeridos e Windows Spotlight", RG, 1),
    ("Microsoft.BioEnrollment_cw5n1h2txyewy", "Cadastro de biometria", "Windows Hello: digital e rosto", SG, 1),
    ("Microsoft.Windows.AssignedAccessLockApp_cw5n1h2txyewy", "Acesso atribuído", "Modo quiosque", SG, 0),
    ("Microsoft.Windows.SecHealthUI_cw5n1h2txyewy", "Central de Segurança (tela)", "A janela 'Segurança do Windows'", SG, 1),
    ("Microsoft.Windows.Apprep.ChxApp_cw5n1h2txyewy", "SmartScreen (tela)", "Aviso de 'app não reconhecido'", SG, 1),
    ("Microsoft.AAD.BrokerPlugin_cw5n1h2txyewy", "Login corporativo (Azure AD)", "Conta de trabalho/escola", SG, 1),
    ("Microsoft.Windows.CapturePicker_cw5n1h2txyewy", "Seletor de captura", "Escolher janela pra gravar (apps UWP)", SG, 1),
    ("Microsoft.Windows.XGpuEjectDialog_cw5n1h2txyewy", "Ejetar GPU externa", "Aviso de GPU externa", SG, 0),
    ("Microsoft.Windows.OOBENetworkCaptivePortal_cw5n1h2txyewy", "Portal cativo na instalação", "Wi-Fi de hotel durante a instalação", SG, 0),
    ("Windows.CBSPreview_cw5n1h2txyewy", "Pré-visualização CBS", "Telas de demonstração", SG, 0),
    ("Microsoft.Windows.Search_cw5n1h2txyewy", "Caixa de pesquisa do Iniciar", "A busca do menu Iniciar (sem ela, Win+S não abre nada)", SG, 2),
]
grupo("Apps escondidos do sistema",
      "Ficam em Windows\\SystemApps e não aparecem pra desinstalar. Sai da ISO.",
      [it("sys:" + f, n, d, p, r) for f, n, d, p, r in sysapps])

# ----------------------------------------------------------------------- CAPABILITIES
caps = [
    ("Browser.InternetExplorer*", "Internet Explorer", "Navegador antigo", RG, 0),
    ("Media.WindowsMediaPlayer*", "Windows Media Player", "Player antigo", RG, 0),
    ("Microsoft.Windows.WordPad*", "WordPad", "Editor de texto simples", RG, 0),
    ("Hello.Face*", "Reconhecimento facial", "Windows Hello com câmera IR", RG, 0),
    ("MathRecognizer*", "Reconhecedor de fórmulas", "Escrever fórmula com caneta", TODOS, 0),
    ("Print.Fax.Scan*", "Fax e Scanner do Windows", "App 'Fax e Scanner'", RG, 0),
    ("App.StepsRecorder*", "Gravador de Passos", "Grava passos pra suporte", TODOS, 0),
    ("App.Support.QuickAssist*", "Assistência Rápida", "Acesso remoto da Microsoft (golpistas adoram)", TODOS, 0),
    ("Language.Handwriting*", "Escrita à mão", "Reconhecimento de caneta", RG, 0),
    ("Language.Speech*", "Reconhecimento de voz", "Ditado e comandos de voz", RG, 0),
    ("Language.TextToSpeech*", "Vozes do Narrador", "Leitura em voz alta", SG, 1),
    ("Language.OCR*", "OCR", "Reconhecer texto em imagens (apps da Microsoft)", SG, 1),
    ("Microsoft.Windows.PowerShell.ISE*", "PowerShell ISE", "Editor antigo de scripts", RG, 0),
    ("OneCoreUAP.OneSync*", "Sincronização Email/Calendário", "Sincroniza apps de email", RG, 0),
    ("Print.Management.Console*", "Gerenciamento de impressão", "Console de servidores de impressão", RG, 0),
    ("OpenSSH.Client*", "Cliente OpenSSH", "Comando ssh no terminal", SG, 1),
    ("Microsoft.Windows.MSPaint*", "Paint clássico", "O mspaint.exe", SG, 1),
    ("Microsoft.Windows.Notepad*", "Bloco de Notas", "O notepad.exe (instale o Notepad++ pelo painel)", SG, 1),
    ("DirectX.Configuration.Database*", "Banco de configuração do DirectX", "Ajustes de compatibilidade de jogos antigos", SG, 1),
]
grupo("Recursos do Windows (capabilities)", "Componentes que dá pra arrancar da imagem.",
      [it("cap:" + c, n, d, p, r) for c, n, d, p, r in caps])

feats = [
    ("Internet-Explorer-Optional-amd64", "Internet Explorer (recurso)", "Restos do IE", RG, 0),
    ("WindowsMediaPlayer", "Windows Media Player (recurso)", "Player antigo", RG, 0),
    ("MediaPlayback", "Reprodução de mídia antiga", "Base do Media Player", SG, 1),
    ("WorkFolders-Client", "Pastas de Trabalho", "Sincronização corporativa", TODOS, 0),
    ("Printing-XPSServices-Features", "Impressora XPS", "Imprimir em .xps", TODOS, 0),
    ("FaxServicesClientPackage", "Fax", "Serviço de fax", TODOS, 0),
    ("MicrosoftWindowsPowerShellV2Root", "PowerShell 2.0", "Versão velha e insegura do PowerShell", TODOS, 0),
    ("MicrosoftWindowsPowerShellV2", "PowerShell 2.0 (motor)", "Versão velha e insegura", TODOS, 0),
    ("SMB1Protocol", "SMB 1.0", "Compartilhamento antigo (porta do WannaCry)", TODOS, 0),
    ("MSRDC-Infrastructure", "Compressão diferencial remota", "Usada por DFS de servidor", RG, 0),
    ("Printing-Foundation-InternetPrinting-Client", "Impressão pela internet", "IPP antigo", RG, 0),
    ("Printing-PrintToPDFServices-Features", "Imprimir como PDF", "Impressora 'Microsoft Print to PDF'", SG, 1),
    ("SearchEngine-Client-Package", "Indexador do Windows Search", "Indexa arquivos pra busca rápida", SG, 1),
    ("SmbDirect", "SMB Direct", "Rede RDMA de servidor", RG, 0),
    ("Printing-Foundation-Features", "Base de impressão", "Recursos de impressão (impressoras USB continuam com driver próprio)", SG, 2),
]
grupo("Recursos opcionais (features)", "Recursos ligados de fábrica que quase ninguém usa.",
      [it("feat:" + f, n, d, p, r) for f, n, d, p, r in feats])

# ----------------------------------------------------------------------- SERVIÇOS
def svc(nome, tit, desc, perfis, servicos, risco=0, tarefas=None):
    # servicos: [(nome, start_original)]
    return it("x:svc_" + nome, tit, desc, perfis, risco, svc=[[s, o] for s, o in servicos], tarefas=tarefas or [])

servicos = [
    svc("diagtrack", "Telemetria (DiagTrack)", "Envia dados de uso pra Microsoft", TODOS, [("DiagTrack", 2), ("dmwappushservice", 3)]),
    svc("diaghub", "Coletor de diagnóstico", "Hub de diagnóstico do Visual Studio/Windows", TODOS, [("diagnosticshub.standardcollector.service", 3)]),
    svc("wer", "Relatório de erros", "Manda os travamentos pra Microsoft", TODOS, [("WerSvc", 3), ("wercplsupport", 3)]),
    svc("retail", "Modo demonstração de loja", "Usado em PC de vitrine", TODOS, [("RetailDemo", 3)]),
    svc("maps", "Mapas baixados", "Atualiza mapas offline", TODOS, [("MapsBroker", 2)]),
    svc("insider", "Programa Insider", "Builds de teste", TODOS, [("wisvc", 3)]),
    svc("xbox", "Serviços do Xbox", "Login, saves na nuvem e rede do Xbox", RG, [("XblAuthManager", 3), ("XblGameSave", 3), ("XboxNetApiSvc", 3), ("XboxGipSvc", 3)], 1),
    svc("fax", "Fax", "Serviço de fax", TODOS, [("Fax", 3)]),
    svc("remotereg", "Registro remoto", "Editar o registro deste PC pela rede", TODOS, [("RemoteRegistry", 4)]),
    svc("phone", "Telefonia", "Chamadas pelo celular", RG, [("PhoneSvc", 3), ("TapiSrv", 3)]),
    svc("wmpnet", "Compartilhamento do Media Player", "DLNA do Media Player", RG, [("WMPNetworkSvc", 3)]),
    svc("lfsvc", "Localização", "GPS/localização pros apps", RG, [("lfsvc", 3)], 1),
    svc("sensor", "Sensores", "Acelerômetro, luz ambiente (notebook 2 em 1)", RG, [("SensorService", 3), ("SensrSvc", 3), ("SensorDataService", 3)], 1),
    svc("wallet", "Pagamentos e NFC", "Carteira e NFC", RG, [("SEMgrSvc", 3), ("WalletService", 3)]),
    svc("parental", "Controle dos pais (serviço)", "Family Safety", RG, [("WpcMonSvc", 3)]),
    svc("trkwks", "Rastreio de atalhos (rede)", "Conserta atalhos para arquivos de rede", RG, [("TrkWks", 2)]),
    svc("pca", "Assistente de compatibilidade", "Aquela janela 'este programa pode não ter instalado certo'", RG, [("PcaSvc", 2)], 1),
    svc("hotspot", "Ponto de acesso móvel", "Transformar o PC em roteador Wi-Fi", RG, [("icssvc", 3)], 1),
    svc("ajrouter", "AllJoyn", "Internet das coisas antiga", RG, [("AJRouter", 3)]),
    svc("alg", "Gateway da camada de aplicativo", "Firewall de terceiros antigos", RG, [("ALG", 3)]),
    svc("nettcp", "Compartilhamento de porta Net.Tcp", "Usado por servidores WCF", RG, [("NetTcpPortSharing", 4)]),
    svc("smartcard", "Cartão inteligente", "Leitor de smart card / certificado A3", SG, [("SCardSvr", 3), ("ScDeviceEnum", 3), ("SCPolicySvc", 3), ("CertPropSvc", 3)], 1),
    svc("biometria", "Biometria", "Leitor de digital / Windows Hello", SG, [("WbioSrvc", 3)], 1),
    svc("sysmain", "SysMain (Superfetch)", "Pré-carrega apps na RAM. Em HD ajuda; em SSD não faz diferença", SG, [("SysMain", 2)], 1),
    svc("wsearch", "Indexador de pesquisa", "Indexa arquivos. Sem ele a busca fica lenta, mas funciona", SG, [("WSearch", 2)], 1),
    svc("diagpol", "Diagnóstico de problemas", "Solucionador de problemas automático", SG, [("DPS", 2), ("WdiServiceHost", 3), ("WdiSystemHost", 3)], 1),
    svc("ipv6help", "Auxiliar de IP (IPv6)", "Túneis IPv6 antigos (Teredo/6to4)", SG, [("iphlpsvc", 2)], 1),
    svc("offlinefiles", "Arquivos offline", "Pastas de rede offline", SG, [("CscService", 3)]),
    svc("scanner", "Aquisição de imagens (scanner)", "Scanner e câmera via WIA", SG, [("stisvc", 3)], 1),
    svc("spooler", "Impressão (spooler)", "Sem ele NENHUMA impressora funciona", SG, [("Spooler", 2), ("PrintNotify", 3)], 2),
    svc("msaccount", "Conta Microsoft (serviço)", "Login com conta Microsoft. A Store e o Game Pass precisam", SG, [("wlidsvc", 3)], 2),
    svc("netlogon_lmhosts", "NetBIOS (lmhosts)", "Rede Windows antiga", SG, [("lmhosts", 3)], 1),
    svc("bluetooth", "Bluetooth", "Fone, controle e mouse Bluetooth param", SG, [("bthserv", 3), ("BTAGService", 3), ("BthAvctpSvc", 3)], 2),
]
grupo("Serviços em segundo plano", "Desligados (Desabilitado). Dá pra religar pelo painel.", servicos)

# ----------------------------------------------------------------------- TAREFAS AGENDADAS
T = r"Microsoft\Windows"
tarefas = [
    it("x:tf_telemetria", "Tarefas de telemetria", "Appraiser, CEIP, ProgramDataUpdater, Autochk, DiskDiagnostic", TODOS, 0, tarefas=[
        T + r"\Application Experience\Microsoft Compatibility Appraiser", T + r"\Application Experience\ProgramDataUpdater",
        T + r"\Application Experience\StartupAppTask", T + r"\Application Experience\PcaPatchDbTask",
        T + r"\Customer Experience Improvement Program\Consolidator", T + r"\Customer Experience Improvement Program\UsbCeip",
        T + r"\Customer Experience Improvement Program\KernelCeipTask", T + r"\Autochk\Proxy",
        T + r"\DiskDiagnostic\Microsoft-Windows-DiskDiagnosticDataCollector", T + r"\Feedback\Siuf\DmClient",
        T + r"\Feedback\Siuf\DmClientOnScenarioDownload", T + r"\Windows Error Reporting\QueueReporting",
        T + r"\Device Information\Device", T + r"\Device Information\Device User", T + r"\Flighting\FeatureConfig\ReconcileFeatures",
        T + r"\Flighting\OneSettings\RefreshCache", T + r"\NetTrace\GatherNetworkInfo",
        T + r"\Power Efficiency Diagnostics\AnalyzeSystem", T + r"\DiskFootprint\Diagnostics", T + r"\Diagnosis\Scheduled"]),
    it("x:tf_mapas", "Tarefas de mapas", "Atualização de mapas", TODOS, 0, tarefas=[T + r"\Maps\MapsUpdateTask", T + r"\Maps\MapsToastTask"]),
    it("x:tf_cloud", "Tarefa de experiência na nuvem", "CloudExperienceHost", RG, 0, tarefas=[T + r"\CloudExperienceHost\CreateObjectTask"]),
    it("x:tf_family", "Tarefas do Family Safety", "Monitoramento familiar", RG, 0, tarefas=[T + r"\Shell\FamilySafetyMonitor", T + r"\Shell\FamilySafetyRefreshTask"]),
    it("x:tf_xbox", "Tarefa de saves do Xbox", "Sincroniza saves do Xbox", RG, 0, tarefas=[T + r"\XblGameSave\XblGameSaveTask"]),
    it("x:tf_location", "Tarefas de localização", "Notificação de localização", RG, 0, tarefas=[T + r"\Location\Notifications", T + r"\Location\WindowsActionDialog"]),
    it("x:tf_speech", "Download de modelo de voz", "Baixa modelos de fala", RG, 0, tarefas=[T + r"\Speech\SpeechModelDownloadTask"]),
    it("x:tf_retail", "Limpeza do modo loja", "Retail Demo", TODOS, 0, tarefas=[T + r"\RetailDemo\CleanupOfflineContent"]),
    it("x:tf_offline", "Arquivos offline e Work Folders", "Sincronização corporativa", RG, 0, tarefas=[
        T + r"\Offline Files\Background Synchronization", T + r"\Offline Files\Logon Synchronization",
        T + r"\Work Folders\Work Folders Logon Synchronization", T + r"\Work Folders\Work Folders Maintenance Work"]),
    it("x:tf_winsat", "Avaliação de desempenho (WinSAT)", "Mede o PC de tempos em tempos", SG, 0, tarefas=[T + r"\Maintenance\WinSAT"]),
    it("x:tf_mui", "Limpeza de idiomas", "LPRemove", SG, 0, tarefas=[T + r"\MUI\LPRemove"]),
    it("x:tf_licenca", "Validação de licença da Store", "Clip\\License Validation (Store precisa)", SG, 1, tarefas=[T + r"\Clip\License Validation"]),
]
grupo("Tarefas agendadas", "Tarefas que acordam sozinhas pra coletar dados.", tarefas)

# ----------------------------------------------------------------------- PRIVACIDADE
priv = [
    it("x:telemetria", "Telemetria no mínimo", "Políticas de coleta de dados no zero", TODOS, reg=[
        reg("SOFT", PW + r"\DataCollection", "AllowTelemetry", 0),
        reg("SOFT", PW + r"\DataCollection", "DoNotShowFeedbackNotifications", 1),
        reg("SOFT", PW + r"\DataCollection", "AllowDeviceNameInTelemetry", 0),
        reg("SOFT", r"Microsoft\Windows\CurrentVersion\Policies\DataCollection", "AllowTelemetry", 0),
        reg("SOFT", r"Policies\Microsoft\SQMClient\Windows", "CEIPEnable", 0),
        reg("SOFT", PW + r"\AppCompat", "AITEnable", 0),
        reg("SOFT", PW + r"\AppCompat", "DisableInventory", 1),
        reg("SOFT", PW + r"\AppCompat", "DisableUAR", 1),
        reg("SOFT", r"Policies\Microsoft\Windows\Windows Error Reporting", "Disabled", 1),
        reg("USER", r"Software\Microsoft\Siuf\Rules", "NumberOfSIUFInPeriod", 0)]),
    it("x:anuncio_id", "ID de propaganda desligado", "Apps não montam perfil de anúncio", TODOS, reg=[
        reg("SOFT", PW + r"\AdvertisingInfo", "DisabledByGroupPolicy", 1),
        reg("USER", CU + r"\AdvertisingInfo", "Enabled", 0, rev=1)]),
    it("x:propaganda", "Sem apps sugeridos e propagandas", "Nada de Candy Crush instalando sozinho, dicas e sugestões", TODOS, reg=[
        reg("SOFT", PW + r"\CloudContent", "DisableWindowsConsumerFeatures", 1),
        reg("SOFT", PW + r"\CloudContent", "DisableSoftLanding", 1),
        reg("SOFT", PW + r"\CloudContent", "DisableCloudOptimizedContent", 1),
        reg("USER", "Software\\" + PW + r"\CloudContent", "DisableTailoredExperiencesWithDiagnosticData", 1)] + [
        reg("USER", CU + r"\ContentDeliveryManager", v, 0, rev=1) for v in (
            "SilentInstalledAppsEnabled", "SystemPaneSuggestionsEnabled", "PreInstalledAppsEnabled",
            "PreInstalledAppsEverEnabled", "OemPreInstalledAppsEnabled", "SoftLandingEnabled", "ContentDeliveryAllowed",
            "SubscribedContentEnabled", "SubscribedContent-338387Enabled", "SubscribedContent-338388Enabled",
            "SubscribedContent-338389Enabled", "SubscribedContent-338393Enabled", "SubscribedContent-353694Enabled",
            "SubscribedContent-353696Enabled", "SubscribedContent-310093Enabled", "RotatingLockScreenEnabled",
            "RotatingLockScreenOverlayEnabled")] + [
        reg("USER", CU + r"\UserProfileEngagement", "ScoobeSystemSettingEnabled", 0, rev=1)]),
    it("x:cortana", "Cortana bloqueada", "Desliga a Cortana por política", TODOS, reg=[
        reg("SOFT", PW + r"\Windows Search", "AllowCortana", 0),
        reg("SOFT", PW + r"\Windows Search", "AllowCortanaAboveLock", 0),
        reg("SOFT", PW + r"\Windows Search", "AllowCloudSearch", 0)]),
    it("x:bing", "Busca sem Bing", "O Iniciar procura só no PC", TODOS, reg=[
        reg("SOFT", PW + r"\Windows Search", "DisableWebSearch", 1),
        reg("SOFT", PW + r"\Windows Search", "ConnectedSearchUseWeb", 0),
        reg("USER", CU + r"\Search", "BingSearchEnabled", 0, rev=1),
        reg("USER", CU + r"\Search", "CortanaConsent", 0, rev=1),
        reg("USER", r"Software\Policies\Microsoft\Windows\Explorer", "DisableSearchBoxSuggestions", 1)]),
    it("x:atividades", "Sem histórico de atividades", "Linha do tempo (Win+Tab) não guarda nada", TODOS, reg=[
        reg("SOFT", PW + r"\System", "EnableActivityFeed", 0),
        reg("SOFT", PW + r"\System", "PublishUserActivities", 0),
        reg("SOFT", PW + r"\System", "UploadUserActivities", 0)]),
    it("x:digitacao", "Sem coleta de digitação e escrita", "O teclado não aprende pra Microsoft", TODOS, reg=[
        reg("USER", r"Software\Microsoft\InputPersonalization", "RestrictImplicitInkCollection", 1, rev=0),
        reg("USER", r"Software\Microsoft\InputPersonalization", "RestrictImplicitTextCollection", 1, rev=0),
        reg("USER", r"Software\Microsoft\InputPersonalization\TrainedDataStore", "HarvestContacts", 0, rev=1),
        reg("USER", r"Software\Microsoft\Personalization\Settings", "AcceptedPrivacyPolicy", 0, rev=1),
        reg("SOFT", r"Policies\Microsoft\InputPersonalization", "AllowInputPersonalization", 0)]),
    it("x:fala_online", "Sem reconhecimento de fala online", "Voz não vai pra nuvem", TODOS, reg=[
        reg("USER", r"Software\Microsoft\Speech_OneCore\Settings\OnlineSpeechPrivacy", "HasAccepted", 0, rev=1)]),
    it("x:feedback", "Sem pedidos de feedback", "Nada de 'avalie o Windows'", TODOS, reg=[
        reg("USER", r"Software\Microsoft\Siuf\Rules", "PeriodInNanoSeconds", 0)]),
    it("x:localizacao", "Localização desligada", "Nenhum app sabe onde você está", RG, 1, reg=[
        reg("SOFT", PW + r"\LocationAndSensors", "DisableLocation", 1),
        reg("SOFT", PW + r"\LocationAndSensors", "DisableWindowsLocationProvider", 1),
        reg("SOFT", CU + r"\CapabilityAccessManager\ConsentStore\location", "Value", "Deny", "SZ", rev="Allow")]),
    it("x:apps_fundo", "Apps da Store sem rodar em segundo plano", "Economiza RAM e bateria", RG, 1, reg=[
        reg("SOFT", PW + r"\AppPrivacy", "LetAppsRunInBackground", 2),
        reg("USER", CU + r"\BackgroundAccessApplications", "GlobalUserDisabled", 1, rev=0)]),
    it("x:sync", "Sem sincronizar configurações", "Tema/senhas não sobem pra conta Microsoft", RG, reg=[
        reg("SOFT", PW + r"\SettingSync", "DisableSettingSync", 2),
        reg("SOFT", PW + r"\SettingSync", "DisableSettingSyncUserOverride", 1)]),
    it("x:clipboard_nuvem", "Área de transferência sem nuvem", "Ctrl+C não sobe pra nuvem (o histórico Win+V continua)", RG, reg=[
        reg("SOFT", PW + r"\System", "AllowCrossDeviceClipboard", 0)]),
    it("x:wifisense", "Sem Wi-Fi Sense", "Não compartilha senha de Wi-Fi", TODOS, reg=[
        reg("SOFT", r"Microsoft\PolicyManager\default\WiFi\AllowWiFiHotSpotReporting", "value", 0),
        reg("SOFT", r"Microsoft\PolicyManager\default\WiFi\AllowAutoConnectToWiFiSenseHotspots", "value", 0)]),
    it("x:inventario", "Sem inventário de apps", "Não manda lista de programas instalados", TODOS, reg=[
        reg("SOFT", PW + r"\AppCompat", "DisableInventory", 1)]),
    it("x:mapas_auto", "Sem atualização automática de mapas", "", TODOS, reg=[
        reg("SYS", r"Maps", "AutoUpdateEnabled", 0, rev=1)]),
    it("x:kms_telemetria", "Sem envio de dados de ativação (KMS)", "Client Telemetry do KMS", RG, reg=[
        reg("SOFT", r"Policies\Microsoft\Windows NT\CurrentVersion\Software Protection Platform", "NoGenTicket", 1)]),
]
grupo("Privacidade e propaganda", "O que fica conversando com a Microsoft.", priv)

# ----------------------------------------------------------------------- VISUAL
vis = [
    it("x:noticias", "Sem Notícias e Interesses", "Aquele clima/notícias da barra", TODOS, reg=[
        reg("SOFT", PW + r"\Windows Feeds", "EnableFeeds", 0),
        reg("USER", CU + r"\Feeds", "ShellFeedsTaskbarViewMode", 2, rev=0)]),
    it("x:meetnow", "Sem Reunir Agora", "Ícone do Skype na bandeja", TODOS, reg=[
        reg("SOFT", CU + r"\Policies\Explorer", "HideSCAMeetNow", 1),
        reg("USER", CU + r"\Policies\Explorer", "HideSCAMeetNow", 1)]),
    it("x:barra", "Barra de tarefas limpa", "Sem botão da Cortana, Visão de Tarefas e Pessoas; busca vira ícone", TODOS, reg=[
        reg("USER", CU + r"\Explorer\Advanced", "ShowCortanaButton", 0, rev=1),
        reg("USER", CU + r"\Explorer\Advanced", "ShowTaskViewButton", 0, rev=1),
        reg("USER", CU + r"\Explorer\Advanced\People", "PeopleBand", 0, rev=1),
        reg("USER", CU + r"\Search", "SearchboxTaskbarMode", 1, rev=2)]),
    it("x:busca_some", "Busca escondida da barra", "Nem o ícone da lupa (Win+S ainda abre)", SG, reg=[
        reg("USER", CU + r"\Search", "SearchboxTaskbarMode", 0, rev=2)]),
    it("x:extensoes", "Mostrar extensões de arquivo", ".exe, .pdf, .jpg sempre visíveis", TODOS, reg=[
        reg("USER", CU + r"\Explorer\Advanced", "HideFileExt", 0, rev=1)]),
    it("x:ocultos", "Mostrar arquivos ocultos", "Pastas como AppData aparecem", RG, reg=[
        reg("USER", CU + r"\Explorer\Advanced", "Hidden", 1, rev=2)]),
    it("x:este_pc", "Explorer abre em 'Este Computador'", "Em vez do Acesso Rápido", TODOS, reg=[
        reg("USER", CU + r"\Explorer\Advanced", "LaunchTo", 1, rev=2)]),
    it("x:acesso_rapido", "Acesso rápido sem recentes", "Não mostra arquivos usados recentemente", RG, reg=[
        reg("USER", CU + r"\Explorer", "ShowRecent", 0, rev=1),
        reg("USER", CU + r"\Explorer", "ShowFrequent", 0, rev=1)]),
    it("x:objetos3d", "Sem a pasta Objetos 3D", "Some do 'Este Computador'", TODOS, especial="objetos3d"),
    it("x:escuro", "Tema escuro", "Windows e apps no modo escuro", TODOS, reg=[
        reg("USER", CU + r"\Themes\Personalize", "AppsUseLightTheme", 0, rev=1),
        reg("USER", CU + r"\Themes\Personalize", "SystemUsesLightTheme", 0, rev=1)]),
    it("x:transparencia", "Sem transparência", "Barra e Iniciar sólidos (mais leve)", RG, reg=[
        reg("USER", CU + r"\Themes\Personalize", "EnableTransparency", 0, rev=1)]),
    it("x:animacoes", "Sem animações de janela", "Abrir/minimizar instantâneo", RG, reg=[
        reg("USER", r"Control Panel\Desktop\WindowMetrics", "MinAnimate", "0", "SZ", rev="1"),
        reg("USER", CU + r"\Explorer\Advanced", "TaskbarAnimations", 0, rev=1),
        reg("USER", CU + r"\Explorer\VisualEffects", "VisualFXSetting", 2, rev=0),
        reg("USER", r"Control Panel\Desktop", "MenuShowDelay", "0", "SZ", rev="400")]),
    it("x:lockscreen_dicas", "Tela de bloqueio sem dicas", "Sem 'curiosidades' e Spotlight", TODOS, reg=[
        reg("SOFT", PW + r"\CloudContent", "DisableWindowsSpotlightFeatures", 1),
        reg("USER", "Software\\" + PW + r"\CloudContent", "DisableWindowsSpotlightFeatures", 1)]),
    it("x:sem_lockscreen", "Sem tela de bloqueio", "Liga o PC e vai direto pro login", SG, reg=[
        reg("SOFT", PW + r"\Personalization", "NoLockScreen", 1)]),
    it("x:primeira_animacao", "Sem a animação 'Olá'", "Primeiro login direto", TODOS, reg=[
        reg("SOFT", r"Microsoft\Windows NT\CurrentVersion\Winlogon", "EnableFirstLogonAnimation", 0),
        reg("SOFT", PW + r"\System", "EnableFirstLogonAnimation", 0)]),
    it("x:menu_limpo", "Menu Iniciar e barra zerados", "Sem blocos no Iniciar; na barra só o Explorer", RG, especial="layout"),
    it("x:atalho_seta", "Atalhos sem o '- Atalho' no nome", "", TODOS, reg=[
        reg("USER", CU + r"\Explorer", "link", "00000000", "BINARY")]),
    it("x:wallpaper", "Papel de parede Light Windows", "Imagem fixa (sem animação), também na tela de bloqueio", TODOS, especial="wallpaper"),
    it("x:segundos", "Relógio com segundos", "", SG, reg=[
        reg("USER", CU + r"\Explorer\Advanced", "ShowSecondsInSystemClock", 1, rev=0)]),
]
grupo("Visual e barra de tarefas", "", vis)

# ----------------------------------------------------------------------- SISTEMA
sist = [
    it("x:onedrive", "Sem OneDrive", "Tira o instalador e bloqueia o OneDrive", TODOS, especial="onedrive", reg=[
        reg("SOFT", PW + r"\OneDrive", "DisableFileSyncNGSC", 1)]),
    it("x:edge", "Sem Microsoft Edge", "Apaga o Edge e bloqueia a reinstalação (o WebView2 continua pro Light Studio)", RG, 1,
       especial="edge", reg=[
        reg("SOFT", r"Microsoft\EdgeUpdate", "DoNotUpdateToEdgeWithChromium", 1),
        reg("SOFT", r"Policies\Microsoft\EdgeUpdate", "Install{56EB18F8-B008-4CBD-B6D2-8C97FE7E9062}", 0),
        reg("SOFT", r"Policies\Microsoft\EdgeUpdate", "CreateDesktopShortcutDefault", 0)],
       svc=[["edgeupdate", 2], ["edgeupdatem", 3], ["MicrosoftEdgeElevationService", 3]],
       tarefas=["MicrosoftEdgeUpdateTaskMachineCore", "MicrosoftEdgeUpdateTaskMachineUA"]),
    it("x:edge_quieto", "Edge quieto", "Se o Edge ficar: sem rodar escondido e sem tela de boas-vindas", [L], reg=[
        reg("SOFT", r"Policies\Microsoft\Edge", "StartupBoostEnabled", 0),
        reg("SOFT", r"Policies\Microsoft\Edge", "BackgroundModeEnabled", 0),
        reg("SOFT", r"Policies\Microsoft\Edge", "HideFirstRunExperience", 1)]),
    it("x:gamedvr", "Sem Game DVR", "Gravação em segundo plano dos jogos (tira FPS)", TODOS, reg=[
        reg("USER", r"System\GameConfigStore", "GameDVR_Enabled", 0, rev=1),
        reg("SOFT", PW + r"\GameDVR", "AllowGameDVR", 0),
        reg("USER", CU + r"\GameDVR", "AppCaptureEnabled", 0, rev=1)]),
    it("x:modo_jogo", "Modo de jogo ligado", "Prioriza o jogo aberto", TODOS, reg=[
        reg("USER", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1, rev=0),
        reg("USER", r"Software\Microsoft\GameBar", "AllowAutoGameMode", 1, rev=0)]),
    it("x:reservado", "Sem armazenamento reservado", "Libera ~7 GB que o Windows guarda pra updates", TODOS, reg=[
        reg("SOFT", CU + r"\ReserveManager", "ShippedWithReserves", 0, rev=1)]),
    it("x:hibernacao", "Sem hibernação", "Apaga o hiberfil.sys (do tamanho da RAM) e o início rápido", RG, pos=["powercfg -h off"], pos_rev=["powercfg -h on"]),
    it("x:desempenho", "Energia em Alto Desempenho", "CPU sem economizar energia", RG, pos=["powercfg -setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"],
       pos_rev=["powercfg -setactive 381b4222-f694-41f0-9685-ff5bb260df2e"]),
    it("x:update_manual", "Atualizações só quando você mandar", "Windows Update não baixa nem reinicia sozinho", RG, 1, reg=[
        reg("SOFT", PW + r"\WindowsUpdate\AU", "NoAutoUpdate", 1),
        reg("SOFT", PW + r"\WindowsUpdate\AU", "NoAutoRebootWithLoggedOnUsers", 1),
        # (v2.0.3) sem ExcludeWUDriversInQualityUpdate aqui: o Windows precisa achar o driver da placa de vídeo.
        # Quem quiser travar os drivers marca o "Windows Update sem trocar drivers".
        reg("SOFT", PW + r"\DeliveryOptimization", "DODownloadMode", 0),
        reg("SOFT", r"Microsoft\Windows\CurrentVersion\DeliveryOptimization\Config", "DODownloadMode", 0)]),
    it("x:update_fora", "Sem Windows Update", "Desliga o serviço de atualização de vez", SG, 2,
       svc=[["wuauserv", 3], ["UsoSvc", 2], ["WaaSMedicSvc", 3], ["DoSvc", 2]],
       tarefas=[T + r"\WindowsUpdate\Scheduled Start", T + r"\UpdateOrchestrator\Schedule Scan",
                T + r"\UpdateOrchestrator\Schedule Scan Static Task", T + r"\UpdateOrchestrator\Report policies",
                T + r"\UpdateOrchestrator\USO_UxBroker", T + r"\WaaSMedic\PerformRemediation"]),
    # (v2.0.3) fora do perfil Light: num Windows zerado ele deixava a placa de vídeo no "Adaptador de Vídeo Básico"
    it("x:drivers_update", "Windows Update sem trocar drivers", "Não troca o driver de vídeo que você instalou", [R], reg=[
        reg("SOFT", PW + r"\WindowsUpdate", "ExcludeWUDriversInQualityUpdate", 1),
        reg("SOFT", r"Microsoft\Windows\CurrentVersion\DriverSearching", "SearchOrderConfig", 0, rev=1)]),
    it("x:uac_quieto", "UAC sem escurecer a tela", "Ainda pergunta, mas sem a tela preta", SG, 1, reg=[
        reg("SOFT", r"Microsoft\Windows\CurrentVersion\Policies\System", "PromptOnSecureDesktop", 0, rev=1)]),
    it("x:caminhos_longos", "Caminhos longos liberados", "Pastas com mais de 260 letras (Node, Python)", TODOS, reg=[
        reg("SYS", r"Control\FileSystem", "LongPathsEnabled", 1, rev=0)]),
    it("x:ntfs_ultimo_acesso", "NTFS sem 'último acesso'", "Menos escrita em disco", RG, pos=["fsutil behavior set disablelastaccess 1"]),
    it("x:bitlocker_auto", "Sem criptografia automática", "O Windows não criptografa o disco sozinho", RG, reg=[
        reg("SYS", r"Control\BitLocker", "PreventDeviceEncryption", 1, rev=0)]),
    it("x:assistencia_remota", "Sem Assistência Remota", "Ninguém conecta pedindo 'ajuda'", RG, reg=[
        reg("SYS", r"Control\Remote Assistance", "fAllowToGetHelp", 0, rev=1)]),
    it("x:autoplay", "Sem reprodução automática", "Pendrive não abre nada sozinho", RG, reg=[
        reg("USER", CU + r"\Explorer\AutoplayHandlers", "DisableAutoplay", 1, rev=0)]),
    it("x:sticky_keys", "Sem teclas de aderência no Shift", "Apertar Shift 5x não abre a janela", TODOS, reg=[
        reg("USER", r"Control Panel\Accessibility\StickyKeys", "Flags", "506", "SZ", rev="510")]),
    it("x:mouse_precisao", "Mouse sem aceleração", "Bom pra jogos", RG, reg=[
        reg("USER", r"Control Panel\Mouse", "MouseSpeed", "0", "SZ", rev="1"),
        reg("USER", r"Control Panel\Mouse", "MouseThreshold1", "0", "SZ", rev="6"),
        reg("USER", r"Control Panel\Mouse", "MouseThreshold2", "0", "SZ", rev="10")]),
    it("x:network_throttling", "Rede e jogos sem limite (MMCSS)", "Ajuste clássico de latência", RG, reg=[
        reg("SOFT", r"Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "NetworkThrottlingIndex", "0xffffffff", rev=10),
        reg("SOFT", r"Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "SystemResponsiveness", 10, rev=20)]),
    it("x:gpu_agendamento", "Agendamento de GPU por hardware", "Menos latência em placas novas", SG, 1, reg=[
        reg("SYS", r"Control\GraphicsDrivers", "HwSchMode", 2, rev=1)]),
    it("x:hora_utc", "Relógio em UTC (dual boot com Linux)", "Para o horário não bagunçar no dual boot", [], 1, reg=[
        reg("SYS", r"Control\TimeZoneInformation", "RealTimeIsUniversal", 1, rev=0)]),
    it("x:numlock", "NumLock ligado ao iniciar", "", RG, reg=[
        reg("USER", r"Control Panel\Keyboard", "InitialKeyboardIndicators", "2", "SZ", rev="0")]),
    it("x:winsxs", "Limpar backups de atualização (WinSxS)", "Só na ISO: dá uns GB a menos (não dá pra desinstalar updates antigos)", TODOS, especial="winsxs", soIso=True),
    it("x:esd", "Compressão máxima (ESD)", "Só na ISO: arquivo bem menor, demora mais pra gerar", TODOS, especial="esd", soIso=True),
    it("x:compactos", "Windows compactado (CompactOS)", "Instala comprimido: ~2-3 GB a menos no C:", SG, especial="compactos", soIso=True, pos=["compact /compactos:always"]),
]
grupo("Sistema", "", sist)

# ----------------------------------------------------------------------- SEGURANÇA (Defender)
seg = [
    it("x:smartscreen", "Sem SmartScreen", "Não bloqueia programa 'desconhecido' baixado", SG, 1, reg=[
        reg("SOFT", PW + r"\System", "EnableSmartScreen", 0),
        reg("SOFT", r"Microsoft\Windows\CurrentVersion\Explorer", "SmartScreenEnabled", "Off", "SZ", rev="Warn"),
        reg("SOFT", r"Policies\Microsoft\Edge", "SmartScreenEnabled", 0),
        reg("USER", r"Software\Microsoft\Windows\CurrentVersion\AppHost", "EnableWebContentEvaluation", 0, rev=1)]),
    it("x:defender_amostras", "Defender sem mandar amostras", "Não envia seus arquivos pra Microsoft", TODOS, reg=[
        reg("SOFT", r"Policies\Microsoft\Windows Defender\Spynet", "SubmitSamplesConsent", 2),
        reg("SOFT", r"Policies\Microsoft\Windows Defender\Spynet", "SpynetReporting", 0)]),
    it("x:defender", "Sem Windows Defender", "Desliga o antivírus inteiro (serviços, tarefas, ícone). Use outro antivírus ou cuidado redobrado", SG, 2,
       especial="defender", reg=[
        reg("SOFT", r"Policies\Microsoft\Windows Defender", "DisableAntiSpyware", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender", "DisableAntiVirus", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender", "ServiceKeepAlive", 0),
        reg("SOFT", r"Policies\Microsoft\Windows Defender\Real-Time Protection", "DisableRealtimeMonitoring", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender\Real-Time Protection", "DisableBehaviorMonitoring", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender\Real-Time Protection", "DisableOnAccessProtection", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender\Real-Time Protection", "DisableScanOnRealtimeEnable", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender\Real-Time Protection", "DisableIOAVProtection", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender\Signature Updates", "DisableUpdateOnStartupWithoutEngine", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender Security Center\Notifications", "DisableNotifications", 1),
        reg("SOFT", r"Policies\Microsoft\Windows Defender Security Center\Systray", "HideSystray", 1),
        reg("SOFT", r"Microsoft\Windows Defender\Features", "TamperProtection", 0, rev=5)],
       svc=[["WinDefend", 2], ["WdNisSvc", 3], ["WdNisDrv", 3], ["WdFilter", 0], ["WdBoot", 0], ["Sense", 3], ["SecurityHealthService", 3], ["wscsvc", 2]],
       tarefas=[T + r"\Windows Defender\Windows Defender Cache Maintenance", T + r"\Windows Defender\Windows Defender Cleanup",
                T + r"\Windows Defender\Windows Defender Scheduled Scan", T + r"\Windows Defender\Windows Defender Verification"]),
    # fora de todos os perfis (v2.0.3): o Defender fica na ISO pronta e apagar a pasta não tem volta
    it("x:defender_arquivos", "Apagar os arquivos do Defender", "Some até a pasta do antivírus. Só a ISO; não tem volta", [], 2,
       especial="defender_arquivos", soIso=True),
    it("x:firewall_avisos", "Sem avisos da Central de Segurança", "Nada de 'ative o antivírus' na bandeja", SG, 1, reg=[
        reg("SOFT", r"Policies\Microsoft\Windows Defender Security Center\Notifications", "DisableEnhancedNotifications", 1),
        reg("SOFT", r"Microsoft\Windows\CurrentVersion\Run", "SecurityHealth", None, "DEL", rev="%windir%\\system32\\SecurityHealthSystray.exe")]),
    it("x:spectre", "Sem mitigações Spectre/Meltdown", "Até 10-20% mais CPU em PC antigo; menos seguro", SG, 2, reg=[
        reg("SYS", r"Control\Session Manager\Memory Management", "FeatureSettingsOverride", 3),
        reg("SYS", r"Control\Session Manager\Memory Management", "FeatureSettingsOverrideMask", 3)]),
]
grupo("Segurança (Defender)", "Só pra quem sabe o que está fazendo. Desligar o antivírus deixa o PC exposto.", seg)

# ----------------------------------------------------------------------- INSTALAÇÃO
inst = [
    it("x:oobe_rede", "Instalar sem internet e sem conta Microsoft", "Pula a tela de rede/conta (BypassNRO)", TODOS, reg=[
        reg("SOFT", CU + r"\OOBE", "BypassNRO", 1)], soIso=True),
    it("x:usuario_auto", "Criar o usuário sozinho", "Cria o usuário sozinho: a tela de login já mostra ele e pede pra você criar a senha no 1º login", SG, 1, especial="usuario", soIso=True),
    it("x:senha_acordar", "Sem senha ao voltar da suspensão", "Acordou o PC, já está na área de trabalho", SG, 1,
       pos=["powercfg /SETACVALUEINDEX SCHEME_CURRENT SUB_NONE CONSOLELOCK 0", "powercfg /SETDCVALUEINDEX SCHEME_CURRENT SUB_NONE CONSOLELOCK 0"],
       pos_rev=["powercfg /SETACVALUEINDEX SCHEME_CURRENT SUB_NONE CONSOLELOCK 1", "powercfg /SETDCVALUEINDEX SCHEME_CURRENT SUB_NONE CONSOLELOCK 1"]),
    it("x:privacidade_oobe", "Sem as telas de privacidade", "Pula 'escolha as configurações de privacidade'", TODOS, reg=[
        reg("SOFT", PW + r"\OOBE", "DisablePrivacyExperience", 1)], soIso=True),
    it("x:requisitos", "Instalar em PC sem TPM/Secure Boot", "Pula a checagem de requisitos (útil se um dia for Win11)", TODOS, especial="requisitos", soIso=True),
]
grupo("Instalação", "Telas que o instalador do Windows não vai mais perguntar.", inst)

# ----------------------------------------------------------------------- substitutos (catálogo de programas)
NAV = ["firefox", "brave", "vivaldi", "chrome", "librewolf", "opera", "operagx", "edge"]
ALT = {
    "x:edge": (NAV, "navegador"),
    "app:Microsoft.WindowsCalculator": (["qalculate"], None),
    "cap:Microsoft.Windows.Notepad*": (["notepadpp"], None),
    "cap:Microsoft.Windows.MSPaint*": (["pinta"], None),
    "app:Microsoft.MSPaint": (["pinta"], None),
    "app:Microsoft.Windows.Photos": (["imageglass", "jpegview"], None),
    "sys:Microsoft.Windows.Search_cw5n1h2txyewy": (["everything"], None),
    "x:svc_wsearch": (["everything"], None),
    "feat:SearchEngine-Client-Package": (["everything"], None),
    "app:Microsoft.ScreenSketch": (["sharex"], None),
    "app:Microsoft.ZuneVideo": (["vlc", "mpchc"], None),
    "app:Microsoft.ZuneMusic": (["vlc"], None),
    "cap:Media.WindowsMediaPlayer*": (["vlc", "mpchc"], None),
    "cap:Microsoft.Windows.WordPad*": (["onlyoffice", "wordcraft"], None),
    "app:microsoft.windowscommunicationsapps": (["thunderbird", "betterbird"], None),
    "app:Microsoft.WindowsStore": (["store_volta"], None),
    "feat:Printing-PrintToPDFServices-Features": (["sumatra"], None),
    "app:Microsoft.WindowsCamera": ([], None),
}
for g in grupos:
    for i in g["itens"]:
        if i["id"] in ALT:
            i["alternativas"], obrig = ALT[i["id"]]
            if obrig:
                i["obrigatorio"] = obrig

# ----------------------------------------------------------------------- saída
PERFIS = {
    "lite": {"nome": "Windows Lite", "desc": "Só o lixo óbvio: propaganda, telemetria e apps de fábrica. Todo o resto continua."},
    "rec": {"nome": "Recomendado", "desc": "Bastante coisa desligada. Store, Calculadora, Fotos, Defender e Update continuam."},
    "light": {"nome": "Windows Light", "desc": "A capa da gaita: sem Store, Edge, Defender, Update, Calculadora, Bloco de Notas... Monte do zero pelo Light Studio."},
}
saida = {"versao": 2, "perfis": PERFIS, "grupos": grupos}

# itens que NÃO podem ser aplicados dentro da ISO (travam a tela "Um momento..." da instalação).
# O compilador pula esses; o painel aplica depois do Windows instalado.
NAO_ISO = {
    "x:svc_msaccount": 'Desligar o serviço de conta Microsoft durante a instalação trava o Windows em "Um momento…". Na ISO ele fica ligado; desligue depois, pelo painel.',
    "sys:Microsoft.AAD.BrokerPlugin_cw5n1h2txyewy": "A tela de boas-vindas do Windows usa esse componente. Na ISO ele fica; dá pra tirar depois, pelo painel.",
    "sys:Microsoft.Windows.OOBENetworkCaptivePortal_cw5n1h2txyewy": "Usado pela tela de boas-vindas do Windows. Na ISO ele fica.",
    "x:tf_cloud": "Desliga a tarefa do CloudExperienceHost, que desenha o primeiro uso. Na ISO ela fica; o painel aplica depois.",
    "x:primeira_animacao": "A animação 'Olá' do primeiro login faz parte do fluxo que trava em 'Um momento…'. Na ISO ela fica; o painel aplica depois.",
    "x:update_fora": "Com o Windows Update desligado de vez, o Windows não acha nem o driver da placa de vídeo. Na ISO ele fica parado (só quando você mandar); desligue de vez depois, pelo painel, já com os drivers instalados.",
    "x:defender": "O Windows vem com o antivírus ligado (protege quem acabou de instalar). Quem quiser desliga depois, pelo painel.",
    "sys:Microsoft.Windows.SecHealthUI_cw5n1h2txyewy": "É a tela do Windows Defender. Como o Defender fica na ISO, a tela dele também fica.",
}
for _g in grupos:
    for _i in _g["itens"]:
        if _i["id"] in NAO_ISO:
            _i["naoIso"] = True
            _i["nota"] = NAO_ISO[_i["id"]]
n = sum(len(g["itens"]) for g in grupos)
ids = [i["id"] for g in grupos for i in g["itens"]]
assert len(ids) == len(set(ids)), "id repetido"
destino = sys.argv[1] if len(sys.argv) > 1 else "leveza.json"
with open(destino, "w", encoding="utf-8") as f:
    json.dump(saida, f, ensure_ascii=False, indent=1)
for p in PERFIS:
    print(p, sum(p in i["perfis"] for g in grupos for i in g["itens"]))
print("total", n)
