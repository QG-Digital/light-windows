/* Light Studio - interface
   Desenvolvido por Felipe Indejejczak */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtGB = (b) => {
  if (b == null) return "…";
  const a = Math.abs(b);
  if (a === 0) return "0 MB";
  if (a < 1e6) return `${Math.max(1, Math.round(a / 1e3))} KB`;
  if (a < 1e9) return `${Math.round(a / 1e6)} MB`;
  return `${(a / 1e9).toFixed(1).replace(".", ",")} GB`;
};

const S = {
  info: null, passo: 0, visitados: new Set([0]),
  leveza: new Set(), prog: {}, base: { hd: "", pasta: "Programas" },
  detectados: {}, outros: [], escaneado: false,
  bItens: [], bSel: new Set(), bTam: {}, bExtras: [], bDestino: "iso", bHD: "", bSenha: "", bStatus: "",
  iso: "", edicao: "Windows 10 Pro", trabHD: "", saida: "",
  build: null, rodando: false,
  libs: { python: [], node: [], carregando: true }, libSel: { python: new Set(), node: new Set() }, libsPedidas: false,
  rest: { progs: {}, bkp: new Set(), senha: "", status: {}, rodando: false, fim: false, libs: { python: true, node: true } },
};

let API = null;
const api = () => API;

/* ------------------------------------------------------------ início */
async function iniciar() {
  S.info = await api().iniciar();
  const i = S.info, sv = i.salvo || {};
  const discosLivres = i.discos.filter((d) => !d.sistema).sort((a, b) => b.livreGB - a.livreGB);
  const melhor = (discosLivres[0] || i.discos[0]).letra;

  i.leveza.forEach((g) => g.itens.forEach((it) => { if (sv.leveza ? sv.leveza.includes(it.id) : it.padrao) S.leveza.add(it.id); }));
  S.base = sv.base || { hd: melhor, pasta: "Programas" };
  i.catalogo.itens.forEach((it) => {
    const s = (sv.prog || {})[it.id];
    S.prog[it.id] = { on: s ? s.on : it.padrao, pasta: s?.pasta || "", arquivo: s?.arquivo || "" };
  });
  S.bDestino = sv.bDestino || "iso";
  S.bHD = sv.bHD || melhor;
  S.bExtras = sv.bExtras || [];
  S.trabHD = sv.trabHD || melhor;
  S.iso = sv.iso && i.isos.includes(sv.iso) ? sv.iso : (i.isos[0] || "");
  S.saida = sv.saida || `${melhor}\\LightWindows\\LightWindows.iso`;

  if (i.modo === "restaurar") prepararRestauro();
  bombear();
  $("#modoNome").textContent = i.modo === "restaurar" ? "seu Windows leve, do seu jeito" : "prepara seu Windows novo";
  $("#pcInfo").innerHTML = `<b>${esc(i.pc)}</b>, ${i.ram} GB de RAM<br>${i.discos.map((d) => `${esc(d.letra)} ${d.livreGB} GB livres`).join("<br>")}`;
  render();
}

function passos() {
  return S.info.modo === "restaurar"
    ? [{ id: "bemvindo", t: "Bem-vindo", s: "o que veio do PC antigo" },
       { id: "rprog", t: "Programas", s: "o que instalar e onde" },
       { id: "rbkp", t: "Seus arquivos", s: "backup pra devolver" },
       { id: "rinst", t: "Instalar", s: "acompanhar" }]
    : [{ id: "leveza", t: "Leveza", s: "o que sai do Windows" },
       { id: "programas", t: "Programas", s: "o que volta e onde" },
       { id: "backup", t: "Backup", s: "arquivos, saves e mods" },
       { id: "construir", t: "Construir", s: "gerar a ISO" }];
}

/* ------------------------------------------------------------ navegação */
function irPara(n) {
  S.passo = n;
  S.visitados.add(n);
  const id = passos()[n].id;
  if (id === "programas" && !S.escaneado) escanearProgramas();
  if (id === "programas" && !S.libsPedidas) { S.libsPedidas = true; api().escanear_bibliotecas(); }
  if (id === "backup" && !S.bItens.length) api().escanear_backup();
  if (id === "construir" && !S.isosPedidas) { S.isosPedidas = true; S.buscandoIsos = true; api().procurar_isos(); }
  render();
  $("#palco").scrollTop = 0;
  $("#palco").focus();
}

function render() {
  const ps = passos();
  if (S.bDestino === "iso" && totalBackup() >= 3.5e9) S.bDestino = "hd";   // não cabe num pen drive
  $("#passos").innerHTML = ps.map((p, n) => `
    <button class="passo ${n === S.passo ? "atual" : ""} ${S.visitados.has(n) && n !== S.passo ? "feito" : ""}" data-n="${n}" ${n === S.passo ? 'aria-current="step"' : ""}>
      <i></i><span><b>${esc(p.t)}</b><small>${esc(p.s)}</small></span>
    </button>`).join("");
  document.querySelectorAll(".janela span").forEach((q, n) => q.classList.toggle("acesa", S.visitados.has(n) && (n < S.passo || S.build?.fim || S.rest.fim || n === S.passo)));
  const acesas = document.querySelectorAll(".janela span.acesa").length;
  $("#amanhecer").style.setProperty("--luz", (0.06 + acesas * 0.22).toFixed(2));

  const tela = { leveza: telaLeveza, programas: telaProgramas, backup: telaBackup, construir: telaConstruir,
                 bemvindo: telaBemVindo, rprog: telaRProg, rbkp: telaRBkp, rinst: telaRInst }[ps[S.passo].id];
  $("#palco").innerHTML = tela();
  $("#resumo").innerHTML = S.info.modo === "restaurar" ? resumoRestauro() : resumo();
  salvarDepois();
}

/* ------------------------------------------------------------ telas: preparar */
function telaLeveza() {
  const grupos = S.info.leveza.map((g, gi) => {
    const marc = g.itens.filter((i) => S.leveza.has(i.id)).length;
    return `<section class="grupo">
      <div class="grupo-cab"><h2>${esc(g.grupo)}</h2><span class="conta">${marc} de ${g.itens.length}</span>
        <button class="link" data-acao="lev-grupo" data-g="${gi}">${marc === g.itens.length ? "Desmarcar todos" : "Marcar todos"}</button></div>
      <p class="grupo-desc">${esc(g.desc)}</p>
      <ul class="lista">${g.itens.map((i) => `
        <li class="linha ${S.leveza.has(i.id) ? "" : "desligada"}">
          <label for="lv_${esc(i.id)}"><span class="nome">${esc(i.nome)}</span><br><span class="desc">${esc(i.desc)}</span></label>
          ${chave(`lv_${i.id}`, S.leveza.has(i.id), `data-acao="lev" data-id="${esc(i.id)}"`)}
        </li>`).join("")}</ul></section>`;
  }).join("");
  return `<header class="cab"><h1>Tudo o que pesa, desligado</h1>
    <p>O Light Studio já vem no modo mais leve. Desmarque o que você quer manter no Windows novo.</p></header>${grupos}`;
}

function destinoPadrao(it) {
  return `${S.base.hd}\\${S.base.pasta}\\${it.pasta || it.nome}`;
}

function telaProgramas() {
  const cat = S.info.catalogo;
  const discos = S.info.discos.map((d) => `<option value="${esc(d.letra)}" ${d.letra === S.base.hd ? "selected" : ""}>${esc(d.letra)} ${esc(d.nome)} (${d.livreGB} GB livres)</option>`).join("");
  const blocos = cat.categorias.map((c) => {
    const itens = cat.itens.filter((i) => i.cat === c);
    if (!itens.length) return "";
    const on = itens.filter((i) => S.prog[i.id].on).length;
    return `<section class="grupo">
      <div class="grupo-cab"><h2>${esc(c)}</h2><span class="conta">${on} de ${itens.length}</span></div>
      <ul class="lista">${itens.map(linhaPrograma).join("")}</ul></section>`;
  }).join("");
  const outros = S.outros.length ? `<details class="outros"><summary>Mais ${S.outros.length} programas do seu PC que não estão no catálogo</summary>
      <p class="grupo-desc">Esses você reinstala pelo site de cada um. A lista vai junto no backup, pra você não esquecer nenhum.</p>
      <ul>${S.outros.map((p) => `<li>${esc(p.nome)}</li>`).join("")}</ul></details>` : "";
  return `<header class="cab"><h1>O que volta no Windows novo, e em qual HD</h1>
    <p>Os marcados são baixados do site oficial e instalados depois da formatação. Os que dão pra escolher pasta vão pro HD que você mandar, pra o C: ficar leve.</p></header>
    <div class="barra-acoes">
      <span class="rot">Instalar em</span><select data-acao="base-hd">${discos}</select>
      <span class="rot">na pasta</span><input type="text" value="${esc(S.base.pasta)}" data-acao="base-pasta" style="width:150px">
      <button class="btn" data-acao="base-aplicar">Aplicar a todos</button>
      <span class="rot" style="margin-left:auto">${S.escaneado ? `${Object.keys(S.detectados).length} já estão no seu PC` : "Procurando o que já está no seu PC…"}</span>
    </div>${blocos}${telaLibs()}${outros}`;
}

const LINGUAGENS = [
  { id: "python", nome: "Python", prog: "python", unidade: "bibliotecas", cmd: "pip" },
  { id: "node", nome: "Node.js", prog: "node", unidade: "pacotes globais", cmd: "npm" },
];

function telaLibs() {
  if (S.libs.carregando) {
    return `<section class="grupo"><div class="grupo-cab"><h2>Bibliotecas de programação</h2><span class="conta">procurando com pip e npm…</span></div></section>`;
  }
  const blocos = LINGUAGENS.map((l) => {
    const lista = S.libs[l.id] || [];
    if (!lista.length) return "";
    const sel = S.libSel[l.id];
    const it = S.info.catalogo.itens.find((i) => i.id === l.prog);
    const progOn = it && S.prog[it.id].on;
    const pasta = it ? (S.prog[it.id].pasta || destinoPadrao(it)) : "";
    return `<div class="libs">
      <div class="grupo-cab"><h2>${l.nome}</h2><span class="conta">${sel.size} de ${lista.length} ${l.unidade}</span>
        <button class="link" data-acao="lib-todas" data-l="${l.id}">${sel.size === lista.length ? "Desmarcar todas" : "Marcar todas"}</button></div>
      <p class="grupo-desc">${progOn
        ? `Voltam com o ${esc(l.cmd)}, usando o ${l.nome} instalado em <b>${esc(pasta)}</b>. O PATH é conferido no final.`
        : `<span style="color:var(--brasa)">Marque o ${l.nome} na lista acima pra estas ${l.unidade} voltarem.</span>`}</p>
      <div class="pilulas" role="group" aria-label="${l.nome}">${lista.map((b) => `
        <label class="pilula ${sel.has(b.nome) ? "on" : ""}"><input type="checkbox" ${sel.has(b.nome) ? "checked" : ""} data-acao="lib" data-l="${l.id}" data-nome="${esc(b.nome)}">${esc(b.nome)}<small>${esc(b.versao)}</small></label>`).join("")}</div>
    </div>`;
  }).join("");
  if (!blocos) return "";
  return `<section class="grupo"><div class="grupo-cab"><h2>Bibliotecas de programação</h2>
      <span class="conta">achadas no seu PC</span></div>
    <p class="grupo-desc">Tudo que você instalou com pip e npm. As dependências voltam sozinhas junto.</p>${blocos}</section>`;
}

function linhaPrograma(it) {
  const p = S.prog[it.id];
  const det = S.detectados[it.id] ? `<span class="tag" title="${esc(S.detectados[it.id])}">no seu PC</span>` : "";
  let dest;
  if (it.tipo === "pacote") {
    dest = `<div class="destino"><input type="text" value="${esc(p.arquivo)}" placeholder="escolha o instalador" data-acao="pac-arq" data-id="${it.id}"><button data-acao="pac-escolher" data-id="${it.id}">Escolher</button><button data-acao="pac-procurar" data-id="${it.id}" data-busca="${esc(it.busca || it.nome)}">Procurar</button></div>`;
  } else if (it.escolhePasta) {
    dest = `<div class="destino"><input type="text" value="${esc(p.pasta || destinoPadrao(it))}" data-acao="prog-pasta" data-id="${it.id}" aria-label="Pasta de ${esc(it.nome)}"><button data-acao="prog-escolher" data-id="${it.id}">Pasta</button></div>`;
  } else {
    dest = `<div class="destino auto"><input type="text" value="${it.tipo === "pagina" || it.tipo === "store" ? "abre a página oficial" : "pasta padrão do programa"}" disabled></div>`;
  }
  return `<li class="linha com-destino ${p.on ? "" : "desligada"}">
    <label for="pg_${it.id}"><span class="nome">${esc(it.nome)}</span>${det}<br><span class="desc">${esc(it.desc)}</span></label>
    ${dest}${chave(`pg_${it.id}`, p.on, `data-acao="prog" data-id="${it.id}"`)}</li>`;
}

function telaBackup() {
  const grupos = {};
  S.bItens.forEach((i) => (grupos[i.grupo] ||= []).push(i));
  const ordem = ["Suas pastas", "Jogos e mods", "Seus programas", "Contas e logins", "Drivers"];
  const html = ordem.filter((g) => grupos[g]).map((g) => {
    const itens = grupos[g];
    const tot = itens.filter((i) => S.bSel.has(i.id)).reduce((s, i) => s + Math.abs(S.bTam[i.id] || 0), 0);
    return `<section class="grupo"><div class="grupo-cab"><h2>${esc(g)}</h2>${g === "Drivers" ? "" : `<span class="conta">${tot ? fmtGB(tot) + " marcados" : "nada marcado"}</span>`}</div>
      ${g === "Contas e logins" ? `<p class="grupo-desc">Login salvo funciona como senha. Se marcar algum, o backup dele fica criptografado com a senha que você escolher logo abaixo.</p>` : ""}
      <ul class="lista">${itens.map((i) => `<li class="linha com-destino ${S.bSel.has(i.id) ? "" : "desligada"}">
        <label for="bk_${esc(i.id)}"><span class="nome">${esc(i.nome)}</span>${i.sensivel ? '<span class="tag alerta">login</span>' : ""}${i.fonte === "ludusavi" ? '<span class="tag">achado pelo Ludusavi</span>' : ""}<br>
          <span class="desc">${esc(i.nota || (i.caminhos || []).join(", "))}</span></label>
        <span class="tam">${i.especial ? "" : (S.bTam[i.id] == null ? "calculando" : (S.bTam[i.id] < 0 ? "mais de " : "") + fmtGB(S.bTam[i.id]))}</span>
        ${chave(`bk_${i.id}`, S.bSel.has(i.id), `data-acao="bkp" data-id="${esc(i.id)}"`)}</li>`).join("")}</ul></section>`;
  }).join("");
  const extras = `<section class="grupo"><div class="grupo-cab"><h2>Pastas extras</h2><span class="conta">${S.bExtras.length}</span>
      <button class="link" data-acao="bkp-extra">Adicionar pasta ou HD</button></div>
      <ul class="lista">${S.bExtras.map((e, n) => `<li class="linha"><span><span class="nome">${esc(e.caminho)}</span></span>
        <span class="tam">${e.bytes == null ? "calculando" : fmtGB(e.bytes)}</span><button class="link" data-acao="bkp-extra-tirar" data-n="${n}">Tirar</button></li>`).join("")}</ul></section>`;
  const total = totalBackup();
  const cabeIso = total < 3.5e9;
  const hds = S.info.discos.filter((d) => !d.sistema).map((d) => `<option value="${esc(d.letra)}" ${d.letra === S.bHD ? "selected" : ""}>${esc(d.letra)} ${esc(d.nome)} (${d.livreGB} GB livres)</option>`).join("");
  const temSensivel = S.bItens.some((i) => i.sensivel && S.bSel.has(i.id));
  return `<header class="cab"><h1>Seus arquivos, saves e mods vão junto</h1>
    <p>O Light Studio achou o que vale salvar neste PC. Os mapas do Warcraft, os mods do GDLauncher e os mundos do Hytale voltam pro lugar certo no Windows novo.</p></header>
    ${S.bStatus ? `<div class="aviso calmo">${esc(S.bStatus)}</div>` : ""}
    ${html}${extras}
    <section class="grupo"><div class="grupo-cab"><h2>Onde guardar o backup</h2><span class="conta">${fmtGB(total)} no total</span></div></section>
    <div class="opcoes">
      <label class="opcao ${S.bDestino === "iso" ? "marcada" : ""}" ${cabeIso ? "" : 'style="opacity:.5"'}>
        <input type="radio" name="dest" data-acao="bkp-dest" value="iso" ${S.bDestino === "iso" ? "checked" : ""} ${cabeIso ? "" : "disabled"}>
        <span><b>Dentro da ISO</b><span>${cabeIso ? "Tudo num lugar só. Bom pra backups pequenos." : "Seu backup passou de 3,5 GB e não cabe num pen drive junto com o Windows."}</span></span></label>
      <label class="opcao ${S.bDestino === "hd" ? "marcada" : ""}">
        <input type="radio" name="dest" data-acao="bkp-dest" value="hd" ${S.bDestino === "hd" ? "checked" : ""}>
        <span><b>Em outro HD</b><span>Vai pra pasta LightBackup. O Windows novo encontra sozinho, mesmo se a letra do HD mudar.</span>
          ${S.bDestino === "hd" ? `<div class="extra"><select data-acao="bkp-hd">${hds}</select></div>` : ""}</span></label>
    </div>
    ${temSensivel ? `<div class="campos"><label for="senha">Senha dos logins</label><input id="senha" type="password" value="${esc(S.bSenha)}" data-acao="bkp-senha" placeholder="mínimo 6 caracteres" autocomplete="new-password"></div>` : ""}`;
}

function totalBackup() {
  return S.bItens.filter((i) => S.bSel.has(i.id)).reduce((s, i) => s + Math.abs(S.bTam[i.id] || 0), 0)
    + S.bExtras.reduce((s, e) => s + (e.bytes || 0), 0);
}

function telaConstruir() {
  if (S.build) return telaProgresso();
  const isos = S.info.isos.map((p) => `<option ${p === S.iso ? "selected" : ""}>${esc(p)}</option>`).join("");
  const eds = ["Windows 10 Pro", "Windows 10 Home", "Windows 10 Education", "Windows 10 Pro for Workstations"]
    .map((e) => `<option ${e === S.edicao ? "selected" : ""}>${e}</option>`).join("");
  const hds = S.info.discos.map((d) => `<option value="${esc(d.letra)}" ${d.letra === S.trabHD ? "selected" : ""}>${esc(d.letra)} ${esc(d.nome)} (${d.livreGB} GB livres)</option>`).join("");
  const avisos = [];
  avisos.push(`<div class="aviso calmo">Ao clicar em Construir, o Windows vai pedir permissão de administrador. É só pra montar a ISO e exportar os drivers.</div>`);
  if (!S.info.empacotado) avisos.push(`<div class="aviso calmo">Você está rodando pelo código-fonte. A ISO sai normal, mas o Light Studio só vai dentro dela quando for o .exe.</div>`);
  const semPacote = S.info.catalogo.itens.filter((i) => i.tipo === "pacote" && S.prog[i.id].on && !S.prog[i.id].arquivo);
  if (semPacote.length) avisos.push(`<div class="aviso">Sem instalador escolhido: ${semPacote.map((i) => esc(i.nome)).join(", ")}. Eles ficam de fora. Escolha na etapa Programas.</div>`);
  return `<header class="cab"><h1>Gerar a sua ISO</h1>
    <p>O Light Studio usa a ISO oficial da Microsoft como base e aplica as suas escolhas. Demora de 30 a 60 minutos. Pode deixar rodando.</p></header>
    ${avisos.join("")}
    <div class="campos">
      <label for="iso">ISO original</label>
      <div class="junto"><select id="iso" data-acao="iso">${isos || "<option value=''>nenhuma ISO encontrada</option>"}</select><button class="btn" data-acao="iso-escolher">Procurar</button></div>
      <label for="ed">Edição</label><select id="ed" data-acao="edicao">${eds}</select>
      <label for="trab">HD de trabalho</label><select id="trab" data-acao="trab">${hds}</select>
      <label for="saida">ISO nova em</label>
      <div class="junto"><input id="saida" type="text" value="${esc(S.saida)}" data-acao="saida"><button class="btn" data-acao="saida-escolher">Pasta</button></div>
    </div>
    <div class="aviso calmo">Na hora de instalar, o Windows só formata a partição que você escolher. Seus outros HDs ficam intactos, é só não apagar eles na tela de partições.</div>
    ${S.info.isos.length ? "" : `<p class="grupo-desc">${S.buscandoIsos ? "Procurando ISOs nos seus HDs… " : ""}Não tem a ISO? Baixe a oficial em <button class="link" data-acao="abrir" data-url="https://www.microsoft.com/pt-br/software-download/windows10">microsoft.com</button> ou pelo Rufus.</p>`}`;
}

function telaProgresso() {
  const b = S.build;
  const pct = Math.round(((b.etapa + (b.frac || 0)) / b.etapas.length) * 100);
  return `<header class="cab"><h1>${b.fim ? (b.ok ? "Sua ISO está pronta" : "A construção parou") : "Construindo seu Windows leve"}</h1>
    <p>${b.fim ? (b.ok ? esc(b.iso) : esc(b.erro)) : esc(b.texto || "")}</p></header>
    <div class="trilho"><div style="width:${b.fim && b.ok ? 100 : pct}%"></div></div>
    <ol class="etapas">${b.etapas.map((e, n) => `<li class="${n < b.etapa || (b.fim && b.ok) ? "feita" : n === b.etapa && !b.fim ? "ativa" : ""}"><i></i><span>${esc(e)}</span><small>${n === b.etapa && !b.fim ? esc(b.texto || "") : ""}</small></li>`).join("")}</ol>
    ${b.fim ? `<p style="margin-bottom:20px">${b.ok ? `<button class="btn principal" data-acao="abrir" data-url="${esc(b.iso)}">Abrir pasta da ISO</button> ` : ""}<button class="btn" data-acao="build-voltar">Voltar às opções</button></p>` : ""}
    <pre class="registro" id="registro">${esc(b.log.join("\n"))}</pre>`;
}

/* ------------------------------------------------------------ telas: restaurar */
function prepararRestauro() {
  const m = S.info.manifesto;
  if (!m) return;
  m.programas.forEach((p) => { S.rest.progs[p.item.id] = { on: p.on !== false, pasta: p.pasta || "", item: p.item }; });
  m.backup.itens.forEach((r) => S.rest.bkp.add(r.id));
}

function telaBemVindo() {
  const m = S.info.manifesto;
  if (!m) return `<header class="cab"><h1>Nada pra restaurar</h1><p>Não achei o manifesto do Light Studio neste Windows.</p></header>`;
  const local = m.backup.local;
  return `<header class="cab"><h1>Seu Windows leve chegou</h1>
    <p>Esta instalação veio do PC <b>${esc(m.pcOrigem)}</b>, preparada em ${esc(new Date(m.criado).toLocaleString("pt-BR"))}. Agora é só escolher o que volta.</p></header>
    <dl class="numeros" style="max-width:520px">
      <div><dt>Programas marcados</dt><dd>${m.programas.filter((p) => p.on !== false).length}</dd></div>
      <div><dt>Itens de backup</dt><dd>${m.backup.itens.length}</dd></div>
    </dl>
    ${local.encontrado ? `<div class="aviso calmo">Backup encontrado em ${esc(local.pasta)}.</div>`
      : m.backup.itens.length ? `<div class="aviso">Não achei o backup em ${esc(local.pasta)}. Conecte o HD onde ele foi salvo e abra o Light Studio de novo.</div>` : ""}`;
}

function telaRProg() {
  const linhas = Object.values(S.rest.progs).map((p) => {
    const it = p.item, st = S.rest.status["p_" + it.id];
    const dest = it.escolhePasta
      ? `<div class="destino"><input type="text" value="${esc(p.pasta)}" data-acao="r-pasta" data-id="${it.id}"><button data-acao="r-escolher" data-id="${it.id}">Pasta</button></div>`
      : `<div class="destino auto"><input type="text" value="${it.tipo === "pagina" || it.tipo === "store" ? "abre a página oficial" : "pasta padrão do programa"}" disabled></div>`;
    return `<li class="linha com-destino ${p.on ? "" : "desligada"}"><label for="rp_${it.id}"><span class="nome">${esc(it.nome)}</span><br><span class="desc">${esc(st?.status || it.desc)}</span></label>
      ${dest}${chave(`rp_${it.id}`, p.on, `data-acao="r-prog" data-id="${it.id}"`)}</li>`;
  }).join("");
  const libs = S.info.manifesto.bibliotecas || {};
  const linhasLibs = LINGUAGENS.filter((l) => (libs[l.id] || []).length).map((l) => `
    <li class="linha ${S.rest.libs[l.id] ? "" : "desligada"}"><label for="rl_${l.id}"><span class="nome">${l.nome}: ${libs[l.id].length} ${l.unidade}</span><br>
      <span class="desc">${esc(libs[l.id].slice(0, 8).join(", "))}${libs[l.id].length > 8 ? "…" : ""}</span></label>
      ${chave(`rl_${l.id}`, S.rest.libs[l.id], `data-acao="r-lib" data-id="${l.id}"`)}</li>`).join("");
  return `<header class="cab"><h1>Programas que voltam</h1><p>Do jeito que você escolheu no PC antigo. Ainda dá pra mudar a pasta ou desmarcar.</p></header>
    <section class="grupo"><ul class="lista">${linhas}</ul></section>
    ${linhasLibs ? `<section class="grupo"><div class="grupo-cab"><h2>Bibliotecas de programação</h2></div><ul class="lista">${linhasLibs}</ul></section>` : ""}`;
}

function telaRBkp() {
  const m = S.info.manifesto;
  const itens = m.backup.itens;
  const cripto = itens.some((r) => r.criptografado && S.rest.bkp.has(r.id));
  return `<header class="cab"><h1>Seus arquivos voltam pro lugar</h1><p>Cada item é devolvido pra mesma pasta onde estava no PC antigo.</p></header>
    <section class="grupo"><ul class="lista">${itens.map((r) => `<li class="linha ${S.rest.bkp.has(r.id) ? "" : "desligada"}">
      <label for="rb_${esc(r.id)}"><span class="nome">${esc(r.nome)}</span>${r.criptografado ? '<span class="tag alerta">criptografado</span>' : ""}<br><span class="desc">${esc(r.grupo)}, ${fmtGB(r.bytes)}</span></label>
      ${chave(`rb_${r.id}`, S.rest.bkp.has(r.id), `data-acao="r-bkp" data-id="${esc(r.id)}"`)}</li>`).join("")}</ul></section>
    ${cripto ? `<div class="campos"><label for="rsenha">Senha dos logins</label><input id="rsenha" type="password" value="${esc(S.rest.senha)}" data-acao="r-senha"></div>` : ""}`;
}

function telaRInst() {
  const progs = Object.values(S.rest.progs).filter((p) => p.on);
  const bks = S.info.manifesto.backup.itens.filter((r) => S.rest.bkp.has(r.id));
  const st = (k) => S.rest.status[k] || { status: S.rest.rodando ? "na fila" : "" };
  const cls = (s) => (s.fim ? (s.ok ? "ok" : "erro") : "");
  const semAdmin = !S.info.admin && !S.rest.rodando && !S.rest.fim
    ? `<div class="aviso">Pra instalar programas o Light Studio precisa de administrador. Feche e abra pelo atalho Light Studio na área de trabalho.</div>` : "";
  return semAdmin + `<header class="cab"><h1>${S.rest.fim ? "Tudo no lugar" : S.rest.rodando ? "Instalando e restaurando" : "Pronto pra começar"}</h1>
    <p>${S.rest.fim ? "Os programas que abrem página oficial ficaram abertos no navegador. Pode fechar o Light Studio." : "Os programas são baixados direto do site oficial de cada um."}</p></header>
    <section class="grupo"><div class="grupo-cab"><h2>Programas</h2><span class="conta">${progs.length}</span></div>
      <ul class="lista">${progs.map((p) => { const s = st("p_" + p.item.id); return `<li class="linha"><span class="nome">${esc(p.item.nome)}</span><span class="status-inst ${cls(s)}">${esc(s.status)}</span></li>`; }).join("")}
      ${[["libs_python", "Bibliotecas Python"], ["libs_node", "Pacotes Node"], ["path", "PATH do sistema"]].filter(([k]) => S.rest.status["p_" + k] || (k !== "path" && S.rest.libs[k.slice(5)] && ((S.info.manifesto.bibliotecas || {})[k.slice(5)] || []).length))
        .map(([k, n]) => { const s = st("p_" + k); return `<li class="linha"><span class="nome">${n}</span><span class="status-inst ${cls(s)}">${esc(s.status)}</span></li>`; }).join("")}</ul></section>
    <section class="grupo"><div class="grupo-cab"><h2>Backup</h2><span class="conta">${bks.length}</span></div>
      <ul class="lista">${bks.map((r) => { const s = st("b_" + r.id); return `<li class="linha"><span class="nome">${esc(r.nome)}</span><span class="status-inst ${cls(s)}">${esc(s.status)}</span></li>`; }).join("")}</ul></section>`;
}

/* ------------------------------------------------------------ resumo lateral */
function resumo() {
  const lev = S.leveza.size;
  const progs = Object.values(S.prog).filter((p) => p.on).length;
  const n = S.passo, ult = passos().length - 1;
  const botao = S.passo < ult
    ? `<button class="btn principal grande" data-acao="proximo">Continuar para ${esc(passos()[n + 1].t)}</button>`
    : S.build && !S.build.fim
      ? `<button class="btn grande" disabled>Construindo…</button>`
      : `<button class="btn principal grande" data-acao="construir" ${S.iso ? "" : "disabled"}>Construir minha ISO</button>`;
  return `<h3>Seu Windows novo</h3>
    <dl class="numeros">
      <div><dt>Coisas desligadas</dt><dd>${lev}</dd></div>
      <div><dt>Programas que voltam</dt><dd>${progs}</dd></div>
      <div><dt>Backup</dt><dd>${S.bItens.length ? fmtGB(totalBackup()) : "–"}</dd></div>
    </dl>
    <p class="nota">Programas vão pra <b>${esc(S.base.hd)}\\${esc(S.base.pasta)}</b>.<br>Backup ${S.bDestino === "iso" ? "vai dentro da ISO" : `fica em <b>${esc(S.bHD)}\\LightBackup</b>`}.</p>
    <div class="acao">${botao}${n > 0 ? `<button class="btn" data-acao="voltar">Voltar</button>` : ""}</div>`;
}

function resumoRestauro() {
  const n = S.passo, ult = passos().length - 1;
  const progs = Object.values(S.rest.progs).filter((p) => p.on).length;
  const botao = n < ult
    ? `<button class="btn principal grande" data-acao="proximo">Continuar para ${esc(passos()[n + 1].t)}</button>`
    : `<button class="btn principal grande" data-acao="restaurar" ${S.rest.rodando || S.rest.fim ? "disabled" : ""}>${S.rest.fim ? "Concluído" : S.rest.rodando ? "Trabalhando…" : "Instalar e restaurar"}</button>`;
  return `<h3>Do PC antigo</h3>
    <dl class="numeros"><div><dt>Programas</dt><dd>${progs}</dd></div><div><dt>Itens de backup</dt><dd>${S.rest.bkp.size}</dd></div></dl>
    <div class="acao">${botao}${n > 0 ? `<button class="btn" data-acao="voltar">Voltar</button>` : ""}</div>`;
}

/* ------------------------------------------------------------ peças */
function chave(id, on, attrs) {
  return `<span class="chave"><input type="checkbox" id="${esc(id)}" ${on ? "checked" : ""} ${attrs}><span></span></span>`;
}
function toast(t) {
  const el = $("#toast");
  el.textContent = t;
  el.classList.add("vis");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.remove("vis"), 2600);
}

/* ------------------------------------------------------------ ações */
async function escanearProgramas() {
  const r = await api().escanear_programas();
  S.detectados = r.detectados;
  S.outros = r.outros;
  S.escaneado = true;
  if (passos()[S.passo].id === "programas") render();
}

document.addEventListener("click", async (e) => {
  const passo = e.target.closest(".passo");
  if (passo) return irPara(+passo.dataset.n);
  const el = e.target.closest("[data-acao]");
  if (!el || el.tagName === "INPUT" || el.tagName === "SELECT") return;
  const id = el.dataset.id, a = el.dataset.acao;
  if (a === "proximo") return irPara(S.passo + 1);
  if (a === "voltar") return irPara(S.passo - 1);
  if (a === "lev-grupo") {
    const g = S.info.leveza[+el.dataset.g];
    const todos = g.itens.every((i) => S.leveza.has(i.id));
    g.itens.forEach((i) => (todos ? S.leveza.delete(i.id) : S.leveza.add(i.id)));
    return render();
  }
  if (a === "lib-todas") {
    const l = el.dataset.l, sel = S.libSel[l], lista = S.libs[l];
    if (sel.size === lista.length) sel.clear(); else lista.forEach((b) => sel.add(b.nome));
    return render();
  }
  if (a === "base-aplicar") {
    S.info.catalogo.itens.forEach((i) => { if (i.escolhePasta) S.prog[i.id].pasta = destinoPadrao(i); });
    toast(`Todos os programas vão pra ${S.base.hd}\\${S.base.pasta}`);
    return render();
  }
  if (a === "prog-escolher") {
    const p = await api().escolher_pasta(S.prog[id].pasta || `${S.base.hd}\\`);
    if (p) { S.prog[id].pasta = p; render(); }
    return;
  }
  if (a === "pac-escolher") {
    const f = await api().escolher_arquivo("Instaladores (*.exe;*.msi)");
    if (f) { S.prog[id].arquivo = f; S.prog[id].on = true; render(); }
    return;
  }
  if (a === "pac-procurar") {
    toast("Procurando nos seus HDs…");
    const r = await api().procurar_pacote(el.dataset.busca);
    if (r.length) { S.prog[id].arquivo = r[0]; S.prog[id].on = true; toast(`Achei: ${r[0]}`); render(); }
    else toast("Não achei. Use Escolher.");
    return;
  }
  if (a === "bkp-extra") {
    const p = await api().escolher_pasta("");
    if (p && !S.bExtras.some((x) => x.caminho === p)) {
      const ex = { caminho: p, bytes: null };
      S.bExtras.push(ex);
      render();
      ex.bytes = await api().tamanho_de(p);
      render();
    }
    return;
  }
  if (a === "bkp-extra-tirar") { S.bExtras.splice(+el.dataset.n, 1); return render(); }
  if (a === "iso-escolher") {
    const f = await api().escolher_arquivo("Imagem ISO (*.iso)");
    if (f) { if (!S.info.isos.includes(f)) S.info.isos.unshift(f); S.iso = f; render(); }
    return;
  }
  if (a === "saida-escolher") {
    const p = await api().escolher_pasta("");
    if (p) { S.saida = `${p}\\LightWindows.iso`; render(); }
    return;
  }
  if (a === "abrir") return api().abrir(el.dataset.url);
  if (a === "construir") return construir();
  if (a === "build-voltar") { S.build = null; return render(); }
  if (a === "r-escolher") {
    const p = await api().escolher_pasta(S.rest.progs[id].pasta || "");
    if (p) { S.rest.progs[id].pasta = p; render(); }
    return;
  }
  if (a === "restaurar") return restaurar();
});

document.addEventListener("change", (e) => {
  const el = e.target, a = el.dataset.acao, id = el.dataset.id;
  if (!a) return;
  if (a === "lev") { el.checked ? S.leveza.add(id) : S.leveza.delete(id); }
  else if (a === "prog") { S.prog[id].on = el.checked; }
  else if (a === "prog-pasta") { S.prog[id].pasta = el.value.trim(); }
  else if (a === "pac-arq") { S.prog[id].arquivo = el.value.trim(); }
  else if (a === "base-hd") { S.base.hd = el.value; }
  else if (a === "base-pasta") { S.base.pasta = el.value.trim() || "Programas"; }
  else if (a === "bkp") { el.checked ? S.bSel.add(id) : S.bSel.delete(id); }
  else if (a === "bkp-dest") { S.bDestino = el.value; }
  else if (a === "bkp-hd") { S.bHD = el.value; }
  else if (a === "bkp-senha") { S.bSenha = el.value; return salvarDepois(); }
  else if (a === "iso") { S.iso = el.value; }
  else if (a === "edicao") { S.edicao = el.value; }
  else if (a === "trab") { S.trabHD = el.value; }
  else if (a === "saida") { S.saida = el.value.trim(); }
  else if (a === "lib") { const sel = S.libSel[el.dataset.l]; el.checked ? sel.add(el.dataset.nome) : sel.delete(el.dataset.nome); }
  else if (a === "r-lib") { S.rest.libs[id] = el.checked; }
  else if (a === "r-prog") { S.rest.progs[id].on = el.checked; }
  else if (a === "r-pasta") { S.rest.progs[id].pasta = el.value.trim(); }
  else if (a === "r-bkp") { el.checked ? S.rest.bkp.add(id) : S.rest.bkp.delete(id); }
  else if (a === "r-senha") { S.rest.senha = el.value; return; }
  const y = $("#palco").scrollTop;
  render();
  $("#palco").scrollTop = y;
});

let _salvar;
function salvarDepois() {
  if (S.info?.modo !== "preparar") return;
  clearTimeout(_salvar);
  _salvar = setTimeout(() => api().salvar_escolhas({
    leveza: [...S.leveza], prog: S.prog, base: S.base, bDestino: S.bDestino, bHD: S.bHD,
    bExtras: S.bExtras.map((e) => ({ caminho: e.caminho, bytes: e.bytes })), trabHD: S.trabHD, iso: S.iso, saida: S.saida,
  }), 600);
}

async function construir() {
  const sens = S.bItens.some((i) => i.sensivel && S.bSel.has(i.id));
  if (sens && S.bSenha.length < 6) { irPara(2); return toast("Escolha uma senha de pelo menos 6 caracteres pros logins."); }
  if (S.bDestino === "iso" && totalBackup() >= 3.5e9) { irPara(2); return toast("O backup não cabe na ISO. Escolha Em outro HD."); }
  const cat = S.info.catalogo.itens;
  const cfg = {
    iso: S.iso, edicao: S.edicao, trabalho: `${S.trabHD}\\LightStudio_trabalho`, saida: S.saida,
    leveza: [...S.leveza],
    programas: cat.filter((i) => S.prog[i.id].on).map((i) => ({
      id: i.id, pasta: i.escolhePasta ? (S.prog[i.id].pasta || destinoPadrao(i)) : null, arquivo: S.prog[i.id].arquivo || null })),
    bibliotecas: {
      python: S.prog.python?.on ? [...S.libSel.python] : [],
      node: S.prog.node?.on ? [...S.libSel.node] : [],
    },
    backup: { itens: [...S.bSel], extras: S.bExtras.map((e) => e.caminho), destino: S.bDestino, hd: S.bHD, senha: S.bSenha || null },
  };
  const r = await api().construir(cfg);
  if (!r.ok) return toast(r.erro);
  S.build = { etapa: 0, etapas: ["Backup", "Drivers", "Pacote do Light Studio", "Windows leve", "ISO pronta"], texto: "Começando…", frac: 0, log: [], fim: false };
  render();
}

async function restaurar() {
  const cfg = {
    programas: Object.values(S.rest.progs).filter((p) => p.on).map((p) => ({ item: p.item, pasta: p.item.escolhePasta ? p.pasta : null })),
    backup: [...S.rest.bkp], senha: S.rest.senha || null,
    bibliotecas: Object.fromEntries(LINGUAGENS.map((l) => [l.id, S.rest.libs[l.id] ? ((S.info.manifesto.bibliotecas || {})[l.id] || []) : []])),
  };
  const r = await api().restaurar(cfg);
  if (!r.ok) return toast(r.erro);
  S.rest.rodando = true;
  render();
}

/* ------------------------------------------------------------ eventos do Python */
window.LS = {
  evento(ev) {
    const t = ev.tipo;
    if (t === "backup_itens") {
      const primeira = !S.bItens.length;
      S.bItens = ev.itens;
      if (primeira) ev.itens.forEach((i) => { if (i.padrao) S.bSel.add(i.id); });
    } else if (t === "backup_tamanho") { S.bTam[ev.id] = ev.aprox ? -ev.bytes : ev.bytes; }
    else if (t === "backup_status") { S.bStatus = ev.texto; }
    else if (t === "libs") {
      S.libs = { python: ev.python || [], node: ev.node || [], carregando: false };
      S.libs.python.forEach((b) => S.libSel.python.add(b.nome));
      S.libs.node.forEach((b) => S.libSel.node.add(b.nome));
      if (passos()[S.passo].id !== "programas") return;
    }
    else if (t === "isos") {
      S.buscandoIsos = false;
      ev.lista.forEach((p) => { if (!S.info.isos.includes(p)) S.info.isos.push(p); });
      if (!S.iso && S.info.isos.length) S.iso = S.info.isos[0];
      if (passos()[S.passo].id !== "construir") return;
    }
    else if (t === "build") { Object.assign(S.build, { etapa: ev.etapa, texto: ev.texto, frac: ev.frac || 0 }); }
    else if (t === "log") {
      S.build?.log.push(ev.texto);
      const r = $("#registro");
      if (r) { r.textContent += (r.textContent ? "\n" : "") + ev.texto; r.scrollTop = r.scrollHeight; }
      return;
    } else if (t === "build_fim") { Object.assign(S.build, { fim: true, ok: ev.ok, iso: ev.iso, erro: ev.erro }); }
    else if (t === "inst") { S.rest.status["p_" + ev.id] = ev; }
    else if (t === "rest") { S.rest.status["b_" + ev.id] = ev; }
    else if (t === "rest_fim") { S.rest.rodando = false; S.rest.fim = true; }
    else if (t === "erro") { toast(ev.mensagem); if (S.build) Object.assign(S.build, { fim: true, ok: false, erro: ev.mensagem }); }
    if (S.lote) { S.sujo = true; return; }
    redesenhar();
  },
};

/* ------------------------------------------------------------ fila de eventos
   A tela pergunta ao Python "tem novidade?" em vez de o Python empurrar pra tela.
   Uma chamada por vez, e um render só por lote. */
async function bombear() {
  let n = 0;
  try {
    const evs = await api().eventos();
    n = evs.length;
    if (n) {
      S.lote = true;
      evs.forEach((ev) => window.LS.evento(ev));
      S.lote = false;
      if (S.sujo) { S.sujo = false; redesenhar(); }
    }
  } catch (e) { /* janela fechando */ }
  setTimeout(bombear, n ? 80 : 300);
}

function redesenhar() {
  const y = $("#palco").scrollTop;
  const reg = $("#registro");
  const ry = reg ? reg.scrollTop : 0;
  render();
  $("#palco").scrollTop = y;
  const reg2 = $("#registro");
  if (reg2) reg2.scrollTop = ry || reg2.scrollHeight;
}

/* ------------------------------------------------------------ partida */
window.addEventListener("pywebviewready", () => { API = window.pywebview.api; iniciar(); });
setTimeout(() => { if (!API && window.LSMock) { API = window.LSMock; iniciar(); } }, 400);
