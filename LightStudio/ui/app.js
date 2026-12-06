/* Light Studio v2 - interface. Feito pela QG.Digital - desenvolvido por Felipe Indejejczak (MIT) */
'use strict';
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const api = () => window.pywebview.api;
const gb = b => b >= 1e9 ? (b / 1e9).toFixed(1).replace('.', ',') + ' GB' : b >= 1e6 ? Math.round(b / 1e6) + ' MB' : b > 0 ? Math.round(b / 1e3) + ' KB' : '—';
const brl = v => 'R$ ' + Number(v).toFixed(2).replace('.', ',');

let D = null;                       // dados do iniciar()
const S = {                         // estado da interface
  pagina: 'inicio', hw: null, nota: null, gh: null,
  lev: new Set(), perfil: 'rec', busca: '', filtroRisco: -1, aberto: new Set(),
  progs: new Set(), cat: 'Todos', buscaApp: '', instalados: {}, instStatus: {}, base: '', locais: [], locaisInfo: null, levar: true,
  ajEstado: {}, ajSel: new Set(), ajStatus: {},
  backup: [], bkSel: new Set(), bkTam: {}, bkStatus: '', bkHd: '', bkExtras: [], bkSenha: '',
  isos: [], iso: '', edicao: 'Windows 10 Pro', saida: '', modo: 'compilador', usuario: 'Light', build: null, buildLog: [],
  desinst: [], desinstSel: new Set(), discos: null, path: null, ferr: {}, detectados: {}, libs: null,
  doaValor: 20, pix: null, alt: new Set(['firefox', 'notepadpp', 'qalculate', 'imageglass', 'vlc']),
};

/* ================================================================ páginas */
const PAG_CREATOR = [
  ['inicio', 'i-home', 'Seu PC'], ['leveza', 'i-feather', 'Leveza'], ['programas', 'i-apps', 'Programas'],
  ['backup', 'i-save', 'Backup'], ['construir', 'i-disc', 'Construir ISO'],
];
const PAG_PAINEL = [
  ['inicio', 'i-home', 'Início'], ['instalar', 'i-apps', 'Programas'], ['ajustes', 'i-sliders', 'Ajustes'],
  ['restaurar', 'i-restore', 'Restaurar'], ['discos', 'i-hdd', 'Discos'], ['path', 'i-path', 'PATH'],
  ['ferramentas', 'i-tool', 'Ferramentas'],
];

function navegacao() {
  const pags = D.app === 'creator' ? PAG_CREATOR : PAG_PAINEL;
  $('nav').innerHTML = pags.filter(p => p[0] !== 'restaurar' || D.manifesto?.modo === 'compilador').map(([id, ic, nome]) =>
    `<button class="nav ${S.pagina === id ? 'on' : ''}" onclick="ir('${id}')"><svg><use href="#${ic}"/></svg>${nome}${id === 'restaurar' && !D.restaurado ? '<span class="bolinha">novo</span>' : ''}</button>`).join('');
}
function ir(p) { S.pagina = p; navegacao(); document.querySelector('.doar')?.classList.toggle('on', p === 'doar'); render(); $('main').scrollTop = 0; aoEntrar(p); }
function render() {
  const f = { inicio: pgInicio, leveza: pgLeveza, programas: pgProgramas, backup: pgBackup, construir: pgConstruir, doar: pgDoar,
    instalar: pgInstalar, ajustes: pgAjustes, restaurar: pgRestaurar, discos: pgDiscos, path: pgPath, ferramentas: pgFerramentas }[S.pagina];
  $('main').innerHTML = f ? f() : '';
  document.querySelectorAll('[data-ind]').forEach(c => c.indeterminate = true);
}
function aoEntrar(p) {
  if (p === 'construir' && !S.isos.length) api().procurar_isos();
  if (p === 'backup' && !S.backup.length) api().escanear_backup();
  if (p === 'ajustes') api().estado_ajustes();
  if (p === 'instalar' && !Object.keys(S.instalados).length) api().detectar_instalados();
  if (p === 'instalar' && !S.gh) api().github_estado(S.base);
  if (p === 'programas' || p === 'instalar') verLocais();
  if (p === 'discos') api().discos_detalhe();
  if (p === 'path') api().path_info([S.base]);
  if (p === 'programas' && !Object.keys(S.detectados).length) api().escanear_programas().then(r => { S.detectados = r.detectados; S.outros = r.outros; if (S.pagina === 'programas') render(); });
}
function toast(html, ms = 4200) { const t = document.createElement('div'); t.className = 't'; t.innerHTML = html; $('toast').appendChild(t); setTimeout(() => t.remove(), ms); }
function link(k) { api().abrir(D.links[k] || k); }
function salvar() { api().salvar_escolhas({ alt: [...S.alt], lev: [...S.lev], perfil: S.perfil, progs: [...S.progs], base: S.base, locais: S.locais, usuario: S.usuario, edicao: S.edicao, saida: S.saida, iso: S.iso, bkHd: S.bkHd, levar: S.levar }); }

/* ================================================================ estrelas */
function estrelas(n, tam = 30) {
  let h = '';
  for (let i = 1; i <= 5; i++) {
    const frac = Math.max(0, Math.min(1, n - i + 1));
    const id = 'g' + i + Math.random().toString(36).slice(2, 6);
    h += `<svg style="width:${tam}px;height:${tam}px" viewBox="0 0 24 24"><defs><clipPath id="${id}"><rect width="${24 * frac}" height="24"/></clipPath></defs>
      <use href="#i-star" class="estrela-fundo"/><use href="#i-star" class="estrela-cheia" clip-path="url(#${id})"/></svg>`;
  }
  return `<div class="estrelas">${h}</div>`;
}
function blocoNota() {
  if (!S.nota) return `<div class="nota-pc"><div class="esq"><div class="pc">Lendo o hardware deste PC...</div><div class="esqueleto" style="width:60%;opacity:.15"></div></div>
    <div class="barras" style="padding:24px;gap:16px">${'<div class="esqueleto"></div>'.repeat(4)}</div></div>`;
  const n = S.nota, pc = S.hw.fabricante?.includes('Filled') ? S.hw.placa : S.hw.fabricante || S.hw.placa || D.pc;
  return `<div class="nota-pc"><div class="esq"><div class="pc">Nota deste PC · ${esc(pc)}</div>
      <div class="nota-num">${String(n.estrelas).replace('.', ',')}<small> de 5</small></div>${estrelas(n.estrelas, 22)}
      <div class="resumo-nota">${esc(n.resumo)}</div></div>
    <div class="barras">${n.partes.map(p => `<div class="barra-l"><div><div class="peca">${p.item}</div>${p.dica ? `<div class="dica">${esc(p.dica)}</div>` : ''}</div>
      <div><div class="val">${esc(p.valor)}</div><div class="barra"><i style="width:${p.pontos / p.max * 100}%"></i></div></div>
      <div class="v">${Math.round(p.pontos)} de ${p.max}</div></div>`).join('')}</div></div>`;
}

/* ================================================================ CREATOR: início */
function pgInicio() {
  if (D.app === 'painel') return pgInicioPainel();
  const sug = S.nota?.perfilSugerido;
  return `<div class="topo"><div><h1>Light Studio <span>Creator</span></h1>
    <p class="lead">Monte o seu Windows leve a partir da ISO original da Microsoft: escolha o que sai, o que volta instalado, faça o backup do que importa e gere a ISO.</p></div></div>
    ${blocoNota()}
    ${sug ? `<div class="sugestao"><div>Pela nota, o perfil que combina com este PC é o <b>${D.leveza.perfis[sug].nome}</b>.</div><span class="espaco"></span><button class="btn" onclick="aplicarPerfil('${sug}');ir('leveza')">Usar o ${D.leveza.perfis[sug].nome}</button></div>` : ''}
    <div class="passos">
      ${passoCard(1, 'Escolher a leveza', 'Lite, Recomendado ou Light, e item por item. Agora: ' + S.lev.size + ' itens saem.', 'leveza')}
      ${passoCard(2, 'Programas e backup', 'O que volta instalado e o que vai pra outro HD: projetos, saves, mods.', 'programas')}
      ${passoCard(3, 'Construir a ISO', 'Parte da ISO original e leva de 1 a 2 horas.', 'construir')}
    </div>`;
}
function passoCard(n, t, d, p) { return `<button class="passo" onclick="ir('${p}')"><span class="num">${n}</span><h2>${t}</h2><p>${d}</p></button>`; }

/* ================================================================ leveza (creator) e ajustes (painel) */
const RISCO = ['seguro', 'pode fazer falta', 'pode quebrar algo'];
function itensLeveza() { return D.leveza.grupos.flatMap(g => g.itens); }
function aplicarPerfil(p) {
  S.perfil = p; S.lev = new Set(itensLeveza().filter(i => i.perfis.includes(p)).map(i => i.id));
  if (D.app === 'painel') S.ajSel = new Set(itensLeveza().filter(i => i.perfis.includes(p) && !i.soIso && S.ajEstado[i.id] !== 'sim' && S.ajEstado[i.id] !== 'ausente').map(i => i.id));
  salvar(); render();
}
function perfisHtml(contagem) {
  const niv = { lite: 1, rec: 3, light: 5 };
  return `<div class="perfis">${Object.entries(D.leveza.perfis).map(([k, p]) => `<div class="perfil ${S.perfil === k ? 'on' : ''}" onclick="aplicarPerfil('${k}')">
    <div class="titulo">${p.nome}<span class="n">${contagem(k)} itens</span></div><p>${p.desc}</p>
    <div class="nivel">${[1, 2, 3, 4, 5].map(i => `<i class="${i <= niv[k] ? 'on' : ''}"></i>`).join('')}</div>
    ${S.nota?.perfilSugerido === k ? '<div class="sugerido">Combina com este PC</div>' : ''}</div>`).join('')}</div>`;
}
function filtroItem(i) {
  if (S.filtroRisco >= 0 && i.risco !== S.filtroRisco) return false;
  if (!S.busca) return true;
  const b = S.busca.toLowerCase();
  return (i.nome + ' ' + i.desc + ' ' + i.id).toLowerCase().includes(b);
}
function barraFiltro() {
  return `<div class="filtros"><div class="busca"><svg><use href="#i-search"/></svg><input class="input" placeholder="Procurar (ex.: Edge, Xbox, telemetria)" value="${esc(S.busca)}" oninput="S.busca=this.value;renderLista()"></div>
    <div class="chips">${[-1, 0, 1, 2].map(r => `<button class="chip ${S.filtroRisco === r ? 'on' : ''}" onclick="S.filtroRisco=${r};render()">${r < 0 ? 'Todos' : RISCO[r]}</button>`).join('')}</div>
    <span class="espaco"></span><a onclick="abrirTodos()">Abrir ou fechar todos</a></div>`;
}
function abrirTodos() { if (S.aberto.size) S.aberto.clear(); else D.leveza.grupos.forEach(g => S.aberto.add(g.grupo)); render(); }
function quadroLuzes(sel, rotulo) {
  const painel = D.app === 'painel';
  const grupos = D.leveza.grupos.map(g => ({ g, itens: g.itens.filter(i => !(painel && i.soIso)) })).filter(x => x.itens.length);
  const total = grupos.reduce((a, x) => a + x.itens.length, 0), acesos = grupos.reduce((a, x) => a + x.itens.filter(i => sel(i)).length, 0);
  return `<div class="quadro"><div class="total">${acesos}<small>de ${total} ${rotulo}</small></div>
    <div class="luzes">${grupos.map(({ g, itens }) => `<button class="lgrupo" title="${esc(g.grupo)}" onclick="S.aberto.add('${esc(g.grupo)}');render();document.querySelector('.grupo.aberto')?.scrollIntoView({behavior:'smooth',block:'start'})">
      <span class="q">${itens.map(i => `<i class="${sel(i) ? 'on' : ''}"></i>`).join('')}</span><span class="nm">${esc(g.grupo)}</span></button>`).join('')}</div></div>`;
}
function pgLeveza() {
  return `<div class="topo"><div><h1>Leveza</h1><p class="lead">Tudo que dá pra tirar do Windows 10 antes de instalar. Escolha um perfil e ajuste item por item. Os itens com <span class="tag r2">pode quebrar algo</span> só vêm marcados no Light.</p></div></div>
    ${quadroLuzes(i => S.lev.has(i.id), 'itens saem do Windows')}
    ${perfisHtml(k => itensLeveza().filter(i => i.perfis.includes(k)).length)}${barraFiltro()}<div id="lista">${listaLeveza()}</div>
    <div class="acao"><div class="resumo"><b>${S.lev.size}</b> de ${itensLeveza().length} itens vão sair ou ser desligados</div><span class="espaco"></span>
    <button class="btn" onclick="S.lev.clear();salvar();render()">Desmarcar tudo</button><button class="btn pri" onclick="ir('programas')">Continuar para programas</button></div>`;
}
function listaLeveza() {
  const painel = D.app === 'painel';
  return D.leveza.grupos.map(g => {
    const itens = g.itens.filter(filtroItem).filter(i => !(painel && i.soIso));
    if (!itens.length) return '';
    const sel = painel ? S.ajSel : S.lev;
    const n = itens.filter(i => sel.has(i.id)).length;
    const aberto = S.aberto.has(g.grupo) || S.busca;
    return `<div class="grupo ${aberto ? 'aberto' : ''}"><div class="grupo-cab" onclick="toggleGrupo('${esc(g.grupo)}')">
      <input type="checkbox" class="ck" ${n === itens.length ? 'checked' : ''} onclick="event.stopPropagation();marcarGrupo('${esc(g.grupo)}',this.checked)" ${n && n < itens.length ? 'data-ind="1"' : ''}>
      <h2>${esc(g.grupo)}</h2><span class="cont">${n}/${itens.length}</span>
      <svg class="seta" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2"/></svg></div>
      <div class="grupo-corpo">${g.desc ? `<div class="grupo-desc">${esc(g.desc)}</div>` : ''}${itens.map(i => itemHtml(i, sel, painel)).join('')}</div></div>`;
  }).join('') || '<div class="vazio">Nada encontrado.</div>';
}
function itemHtml(i, sel, painel) {
  const est = painel ? S.ajEstado[i.id] : null;
  const tagEst = est ? { sim: '<span class="tag ok">aplicado</span>', nao: '<span class="tag nao">não aplicado</span>', parcial: '<span class="tag parc">em parte</span>',
    ausente: '<span class="tag nao">já não existe</span>', iso: '<span class="tag iso">só na ISO</span>' }[est] || '' : '';
  const st = painel && S.ajStatus[i.id] ? `<div class="st">${esc(S.ajStatus[i.id])}</div>` : '';
  const alts = !painel && sel.has(i.id) && i.alternativas?.length ? `<div class="alts"><span>${i.obrigatorio ? 'Escolha pelo menos um ' + esc(i.obrigatorio) + ':' : 'Substituir por:'}</span>${i.alternativas.map(a => {
    const c = D.catalogo.itens.find(x => x.id === a); return c ? `<button class="chip ${S.alt.has(a) ? 'on' : ''}" onclick="event.preventDefault();event.stopPropagation();toggleAlt('${a}')">${esc(c.nome)}</button>` : ''; }).join('')}</div>` : '';
  return `<label class="item"><input type="checkbox" class="ck" ${sel.has(i.id) ? 'checked' : ''} onchange="marcar('${i.id}',this.checked)">
    <div><div class="nm">${esc(i.nome)}</div>${i.desc ? `<div class="ds">${esc(i.desc)}</div>` : ''}${alts}</div>
    <div class="dir">${st}${tagEst}${!painel && i.naoIso ? `<span class="tag iso" title="${esc(i.nota || '')}">aplica depois, no painel</span>` : ''}<span class="tag r${i.risco}">${RISCO[i.risco]}</span></div></label>`;
}
function toggleAlt(a) { S.alt.has(a) ? S.alt.delete(a) : S.alt.add(a); salvar(); renderLista(); }
function faltaObrigatorio() {
  return itensLeveza().filter(i => S.lev.has(i.id) && i.obrigatorio && !i.alternativas.some(a => S.alt.has(a) || S.progs.has(a)));
}
function renderLista() { $('lista').innerHTML = listaLeveza(); document.querySelectorAll('[data-ind]').forEach(c => c.indeterminate = true); }
function toggleGrupo(g) { S.aberto.has(g) ? S.aberto.delete(g) : S.aberto.add(g); renderLista(); }
function marcar(id, v) { const s = D.app === 'painel' ? S.ajSel : S.lev; v ? s.add(id) : s.delete(id); if (D.app !== 'painel') { S.perfil = 'custom'; salvar(); } render(); }
function marcarGrupo(g, v) {
  const s = D.app === 'painel' ? S.ajSel : S.lev;
  D.leveza.grupos.find(x => x.grupo === g).itens.filter(filtroItem).filter(i => !(D.app === 'painel' && i.soIso)).forEach(i => v ? s.add(i.id) : s.delete(i.id));
  if (D.app !== 'painel') salvar(); render();
}

function pgAjustes() {
  const carregado = Object.keys(S.ajEstado).length;
  return `<div class="topo"><div><h1>Ajustes</h1><p class="lead">Ligue e desligue partes do Windows. Cada quadrado aceso já está aplicado neste PC. Marque os itens e clique em Aplicar, ou em Desfazer pra voltar ao normal.</p></div>
    <button class="btn" onclick="api().estado_ajustes();toast('Conferindo o Windows...')">Conferir de novo</button></div>
    ${carregado ? quadroLuzes(i => S.ajEstado[i.id] === 'sim', 'ajustes já aplicados') : '<div class="aviso">Conferindo o que já está aplicado. Leva uns segundos.</div>'}
    ${perfisHtml(k => itensLeveza().filter(i => i.perfis.includes(k) && !i.soIso).length)}${barraFiltro()}<div id="lista">${listaLeveza()}</div>
    <div class="acao"><div class="resumo"><b>${S.ajSel.size}</b> selecionados</div><span class="espaco"></span>
      <button class="btn" onclick="S.ajSel.clear();render()">Desmarcar tudo</button>
      <button class="btn" onclick="aplicarAj(true)" ${S.ajSel.size ? '' : 'disabled'}>Desfazer</button>
      <button class="btn pri" onclick="aplicarAj(false)" ${S.ajSel.size ? '' : 'disabled'}>Aplicar</button></div>`;
}
function aplicarAj(desfazer) {
  const ids = [...S.ajSel];
  if (ids.some(id => itensLeveza().find(i => i.id === id)?.risco === 2) && !confirm('Tem item com risco "pode quebrar algo". Continuar?')) return;
  api().aplicar_ajustes(ids, desfazer).then(r => r.ok ? toast((desfazer ? 'Desfazendo ' : 'Aplicando ') + ids.length + ' ajustes...') : toast(esc(r.erro)));
}

/* ================================================================ CREATOR: programas */
function corIc(nome) { let h = 0; for (const c of nome) h = (h * 31 + c.charCodeAt(0)) % 360; return `hsl(${h} 70% 70%)`; }
function appCard(i, sel, extra = '') {
  const inst = S.instalados[i.id] || (D.app === 'creator' && S.detectados[i.id]);
  const st = S.instStatus[i.id];
  return `<div class="app ${sel ? 'on' : ''}" onclick="toggleApp('${i.id}')" title="${esc(i.desc || '')}">
    <div class="ic" style="background:${corIc(i.nome)}">${esc(i.nome.replace(/[^A-Za-z0-9]/g, '').slice(0, 2))}</div>
    <div style="min-width:0"><div class="nm">${esc(i.nome)}${inst ? `<span class="tag inst">${D.app === 'creator' ? 'neste PC' : 'instalado'}</span>` : ''}${S.locaisInfo?.achados?.[i.id] ? `<span class="tag local" title="${esc(S.locaisInfo.achados[i.id].nome)}">na pasta</span>` : i.tipo === 'pagina' ? '<span class="tag nao">site</span>' : ''}${i.tipo === 'store' ? '<span class="tag nao">Store</span>' : ''}</div>
      <div class="ds">${esc(i.desc || '')}</div>${extra}
      ${st ? `<div class="st ${st.fim ? (st.ok ? 'ok' : 'err') : ''}">${esc(st.status || '')}</div>${!st.fim ? `<div class="prog ${st.frac == null ? 'indet' : ''}"><i style="width:${(st.frac || 0) * 100}%"></i></div>` : ''}` : ''}</div>
    <input type="checkbox" class="ck" ${sel ? 'checked' : ''} onclick="event.stopPropagation();toggleApp('${i.id}')"></div>`;
}
function blocoLocais() {
  const info = S.locaisInfo;
  const marcados = D.catalogo.itens.filter(i => S.progs.has(i.id) && !['store', 'comando'].includes(i.tipo));
  const ach = info ? marcados.filter(i => info.achados[i.id]) : [];
  const creator = D.app === 'creator';
  return `<div class="campo"><label>Pastas com instaladores (opcional)</label>
      <div class="linha"><input class="input" style="flex:1" value="${esc(S.locais.join('; '))}" placeholder="nenhuma: tudo baixa da internet" onchange="S.locais=this.value.split(';').map(x=>x.trim()).filter(Boolean);salvar();verLocais()"><button class="btn" onclick="addLocal()" title="Adicionar pasta">+</button></div>
      <div class="mut" style="font-size:12.5px;margin-top:6px">Já tem instaladores baixados (.exe, .msi, .zip)? Coloque numa pasta e escolha aqui: o Light Studio usa eles antes de baixar${creator ? ' e pode levar eles pra dentro da ISO' : ''}. Não tem? Tudo bem: o que não estiver na pasta é baixado da internet.</div>
      ${info ? `<div class="mut" style="font-size:12.5px;margin-top:6px">${marcados.length ? `<b style="color:var(--tinta)">${ach.length}</b> de ${marcados.length} marcados estão na pasta (etiqueta <span class="tag local">na pasta</span>); ${marcados.length - ach.length ? `os outros ${marcados.length - ach.length} baixam da internet.` : 'nada precisa baixar.'}` : `${Object.keys(info.achados).length} programas do catálogo reconhecidos nas pastas.`}${info.soltos.length ? `<br>Não reconheci: ${esc(info.soltos.slice(0, 8).join(', '))}${info.soltos.length > 8 ? ` e mais ${info.soltos.length - 8}` : ''}` : ''}</div>` : ''}
      ${creator ? `<label class="linha" style="gap:8px;margin-top:10px;font-size:13px;cursor:pointer"><input type="checkbox" class="toggle" ${S.levar ? 'checked' : ''} onchange="S.levar=this.checked;salvar();render()">Levar os instaladores reconhecidos pra dentro da ISO (o Windows novo instala até sem internet)</label>
        ${S.levar && S.modo === 'pronta' ? '<div class="aviso verm" style="margin-top:8px;font-size:12.5px">ISO pronta pra distribuir: só leve instaladores que você pode redistribuir (programas livres). WinRAR, Steam, Discord e outros proibidos de redistribuir não devem ir numa ISO pública.</div>' : ''}` : ''}
    </div>`;
}
function verLocais() { if (S.locais.length) api().reconhecer_locais(S.locais); else S.locaisInfo = null; }
function toggleApp(id) { S.progs.has(id) ? S.progs.delete(id) : S.progs.add(id); salvar(); render(); }
function catalogoFiltrado() {
  const b = S.buscaApp.toLowerCase();
  return D.catalogo.itens.filter(i => (S.cat === 'Todos' || i.cat === S.cat || (S.cat === 'Marcados' && S.progs.has(i.id))) && (!b || (i.nome + ' ' + (i.desc || '') + ' ' + i.cat).toLowerCase().includes(b)));
}
function gradeApps() {
  const lista = catalogoFiltrado();
  const cats = D.catalogo.categorias.filter(c => lista.some(i => i.cat === c));
  if (!lista.length) return '<div class="vazio">Nenhum programa com esse nome.</div>';
  return cats.map(c => `<div class="apps-cat"><h3>${esc(c)} <a onclick="marcarCat('${esc(c)}',true)">marcar todos</a><a onclick="marcarCat('${esc(c)}',false)">desmarcar</a></h3>
    <div class="apps">${lista.filter(i => i.cat === c).map(i => appCard(i, S.progs.has(i.id))).join('')}</div></div>`).join('');
}
function marcarCat(c, v) { catalogoFiltrado().filter(i => i.cat === c).forEach(i => v ? S.progs.add(i.id) : S.progs.delete(i.id)); salvar(); render(); }
function filtrosApps() {
  const cats = ['Todos', 'Marcados', ...D.catalogo.categorias];
  return `<div class="linha" style="margin:16px 0 4px"><div class="busca"><svg><use href="#i-search"/></svg><input class="input" id="buscaApp" placeholder="Procurar programa" value="${esc(S.buscaApp)}" oninput="S.buscaApp=this.value;$('grade').innerHTML=gradeApps()"></div>
    <a onclick="S.progs=new Set(D.catalogo.itens.filter(i=>i.essencial).map(i=>i.id));salvar();render()">só o essencial</a></div>
    <div class="chips" style="margin-top:10px">${cats.map(c => `<button class="chip ${S.cat === c ? 'on' : ''}" onclick="S.cat='${esc(c)}';render()">${esc(c)}<span class="n">${c === 'Todos' ? D.catalogo.itens.length : c === 'Marcados' ? S.progs.size : D.catalogo.itens.filter(i => i.cat === c).length}</span></button>`).join('')}</div>`;
}
function pgProgramas() {
  const det = Object.keys(S.detectados).length;
  return `<div class="topo"><div><h1>Programas</h1><p class="lead">Os marcados aparecem pré-selecionados no Light Studio do Windows novo, pra instalar com um clique, cada um na sua pasta dentro da pasta base.</p></div></div>
    <div class="card"><div class="linha"><div class="campo" style="flex:1"><label>Pasta base dos programas no Windows novo (o C: fica só pro Windows)</label>
      <div class="linha"><input class="input" style="flex:1" value="${esc(S.base)}" onchange="S.base=this.value;salvar()"><button class="btn" onclick="escolherBase()"><svg><use href="#i-folder"/></svg>Escolher</button></div></div></div>
      <div class="mut" style="margin-top:10px;font-size:12.5px">${det ? `Achei <b style="color:var(--tinta)">${det}</b> programas do catálogo instalados neste PC. <a onclick="S.progs=new Set([...S.progs,...Object.keys(S.detectados)]);salvar();render()">Marcar todos eles</a>` : 'Lendo os programas instalados...'}
      ${S.outros?.length ? ` · ${S.outros.length} outros programas ficam na lista salva (pra lembrar de baixar).` : ''}</div>
      <div style="margin-top:14px">${blocoLocais()}</div></div>
    ${filtrosApps()}<div id="grade">${gradeApps()}</div>
    <div class="acao"><div class="resumo"><b>${S.progs.size}</b> programas marcados</div><span class="espaco"></span><button class="btn pri" onclick="ir('backup')">Continuar</button></div>`;
}
async function escolherBase() { const p = await api().escolher_pasta(S.base); if (p) { S.base = p; salvar(); render(); } }

/* ================================================================ CREATOR: backup */
function pgBackup() {
  const hds = D.discos.filter(d => !d.sistema);
  if (!S.bkHd && hds.length) S.bkHd = hds.sort((a, b) => b.livreGB - a.livreGB)[0].letra;
  const grupos = [...new Set(S.backup.map(i => i.grupo))];
  const total = S.backup.filter(i => S.bkSel.has(i.id)).reduce((a, i) => a + (S.bkTam[i.id] || 0), 0);
  return `<div class="topo"><div><h1>Backup</h1><p class="lead">Projetos, pastas, saves, mods de Minecraft, mapas e configurações vão pra outro HD/SSD antes de formatar. No Windows novo, o Light Studio devolve tudo no lugar.</p></div>
    <button class="btn" onclick="S.backup=[];api().escanear_backup()">Procurar de novo</button></div>
    <div class="card"><div class="linha"><div class="campo"><label>Salvar em</label><select class="input" onchange="S.bkHd=this.value;salvar();render()">
      ${hds.map(d => `<option value="${d.letra}" ${S.bkHd === d.letra ? 'selected' : ''}>${d.letra} ${esc(d.nome || '')} · ${d.livreGB} GB livres</option>`).join('') || '<option value="">Nenhum outro HD</option>'}</select></div>
      <div class="campo"><label>Senha dos zips (opcional)</label><input class="input" type="password" value="${esc(S.bkSenha)}" onchange="S.bkSenha=this.value" placeholder="sem senha"></div>
      <span class="espaco"></span><button class="btn" onclick="addExtra()"><svg><use href="#i-folder"/></svg>Adicionar pasta</button></div>
      ${!hds.length ? '<div class="aviso verm" style="margin-top:12px">Este PC só tem o C:. Ligue outro HD/SSD (ou um externo) pra guardar o backup: o C: vai ser apagado na formatação.</div>' : ''}
      ${S.bkExtras.length ? `<div style="margin-top:10px" class="mut">Pastas extras: ${S.bkExtras.map((p, n) => `<span class="tag nao">${esc(p)} <a onclick="S.bkExtras.splice(${n},1);render()">×</a></span>`).join(' ')}</div>` : ''}</div>
    ${S.bkStatus ? `<div class="aviso" style="margin-top:14px">${esc(S.bkStatus)}</div>` : ''}
    ${!S.backup.length && !S.bkStatus ? '<div class="vazio">Procurando...</div>' : ''}
    ${grupos.map(g => `<div class="grupo aberto"><div class="grupo-cab"><h2>${esc(g)}</h2></div><div class="grupo-corpo">${S.backup.filter(i => i.grupo === g).map(i => `
      <label class="item"><input type="checkbox" class="ck" ${S.bkSel.has(i.id) ? 'checked' : ''} onchange="this.checked?S.bkSel.add('${i.id}'):S.bkSel.delete('${i.id}');render()">
      <div><div class="nm">${esc(i.nome)}</div><div class="ds">${esc(i.nota || i.caminhos.slice(0, 2).join(' · '))}</div></div>
      <div class="dir">${i.sensivel ? '<span class="tag r1">tem login</span>' : ''}<span class="mut">${i.especial === 'drivers' ? 'vai na ISO' : S.bkTam[i.id] != null ? gb(S.bkTam[i.id]) : '...'}</span></div></label>`).join('')}</div></div>`).join('')}
    <div class="acao"><div class="resumo"><b>${S.bkSel.size}</b> itens · ${gb(total)} pra ${esc(S.bkHd || '?')}\\LightBackup</div><span class="espaco"></span><button class="btn pri" onclick="ir('construir')">Continuar</button></div>`;
}
async function addExtra() { const p = await api().escolher_pasta(''); if (p) { S.bkExtras.push(p); render(); } }

/* ================================================================ CREATOR: construir */
function pgConstruir() {
  const b = S.build;
  const isoOpts = S.isos.map(i => `<option value="${esc(i.caminho)}" ${S.iso === i.caminho ? 'selected' : ''}>${esc(i.caminho)} (${String(i.gb).replace('.', ',')} GB)</option>`).join('');
  const usuarioAuto = S.lev.has('x:usuario_auto');
  return `<div class="topo"><div><h1>Construir a ISO</h1><p class="lead">O compilador parte da ISO original da Microsoft e gera a sua. Tudo é feito com ferramentas oficiais (DISM e oscdimg) e o código é aberto.</p></div></div>
    <div class="grid2">
      <div class="opcao ${S.modo === 'compilador' ? 'on' : ''}" onclick="S.modo='compilador';S.levar=true;salvar();render()"><input type="radio" ${S.modo === 'compilador' ? 'checked' : ''}><div><b>Light Studio Creator (meu PC)</b>
        <p>Faz o backup deste PC em outro HD, leva os drivers daqui e a lista dos seus programas. Depois de formatar, o Light Studio devolve tudo.</p></div></div>
      <div class="opcao ${S.modo === 'pronta' ? 'on' : ''}" onclick="S.modo='pronta';S.levar=false;salvar();if(S.perfil!=='light')aplicarPerfil('light');render()"><input type="radio" ${S.modo === 'pronta' ? 'checked' : ''}><div><b>ISO pronta (crua, qualquer PC)</b>
        <p>Windows Light zerado, sem nada deste PC: sem backup e sem drivers. Só vem o Light Studio pra montar o Windows do jeito que quiser.</p></div></div></div>
    <div class="card" style="margin-top:14px"><div class="grid2">
      <div class="campo"><label>ISO original do Windows 10</label><div class="linha"><select class="input" style="flex:1" onchange="S.iso=this.value;salvar()">${isoOpts || '<option value="">procurando...</option>'}</select>
        <button class="btn" onclick="escolherIso()">Procurar</button></div></div>
      <div class="campo"><label>Edição</label><select class="input" onchange="S.edicao=this.value;salvar()">${['Windows 10 Pro', 'Windows 10 Home', 'Windows 10 Education', 'Windows 10 Pro for Workstations'].map(e => `<option ${S.edicao === e ? 'selected' : ''}>${e}</option>`).join('')}</select></div>
      <div class="campo"><label>Salvar a ISO nova em</label><div class="linha"><input class="input" style="flex:1" value="${esc(S.saida)}" onchange="S.saida=this.value;salvar()"><button class="btn" onclick="escolherSaida()">Mudar</button></div></div>
      <div class="campo"><label>Usuário do Windows</label><div class="linha"><input type="checkbox" class="toggle" ${usuarioAuto ? 'checked' : ''} onchange="this.checked?S.lev.add('x:usuario_auto'):S.lev.delete('x:usuario_auto');salvar();render()">
        ${usuarioAuto ? `<input class="input" style="flex:1" value="${esc(S.usuario)}" maxlength="20" onchange="S.usuario=this.value;salvar()" placeholder="Nome"><span class="mut">o Windows entra direto, sem senha; o nome e a senha a pessoa escolhe na 1ª tela do Light Studio</span>` : '<span class="mut">o Windows pergunta nome e senha na instalação</span>'}</div></div>
    </div>
    <div class="mut" style="margin-top:14px;font-size:12.5px">Resumo: <b style="color:var(--tinta)">${S.lev.size}</b> itens de leveza (${esc(D.leveza.perfis[S.perfil]?.nome || 'personalizado')}) · <b style="color:var(--tinta)">${S.progs.size}</b> programas pré-marcados${S.modo === 'compilador' ? ` · backup de <b style="color:var(--tinta)">${S.bkSel.size}</b> itens em ${esc(S.bkHd)}` : ''} · substitutos que instalam sozinhos no 1º login: <b style="color:var(--tinta)">${S.modo === 'pronta' ? 'nenhum (ISO pronta: escolhe tudo no Light Studio)' : [...S.alt].map(a => D.catalogo.itens.find(x => x.id === a)?.nome).filter(Boolean).join(', ') || 'nenhum'}</b> · o disco de instalação continua sendo escolhido na mão.</div></div>
    ${b ? `<div class="card"><div class="linha"><h2>${b.fim ? (b.ok ? 'ISO pronta!' : 'Parou') : 'Construindo...'}</h2><span class="espaco"></span>${!b.fim ? `<span class="mut">${esc(b.texto || '')}</span>` : ''}</div>
      <div class="etapas">${(b.etapas || []).map((e, n) => `<div class="etapa ${n < b.etapa || (b.fim && b.ok) ? 'ok' : n === b.etapa ? 'on' : ''}">${n + 1}. ${e}</div>`).join('')}</div>
      <div class="barra-grande"><i style="width:${Math.round((b.fim && b.ok ? 1 : (b.etapa + (b.frac || 0)) / (b.etapas || [1]).length) * 100)}%"></i></div>
      ${b.fim && b.ok ? `<div class="aviso" style="margin-top:14px">Sua ISO: <b>${esc(b.iso)}</b>. Grave com o Rufus (ele resolve arquivo maior que 4 GB) e instale. <a onclick="abrirPasta(S.build.iso)">Abrir a pasta</a></div>` : ''}
      ${b.fim && !b.ok ? `<div class="aviso verm" style="margin-top:14px">${esc(b.erro)}</div>` : ''}
      <div class="log" id="log" style="margin-top:14px">${esc(S.buildLog.join('\n'))}</div></div>` : ''}
    <div class="acao"><div class="resumo">${S.modo === 'pronta' ? 'ISO pronta · ' : ''}Leva de 1 a 2 horas. Dá pra usar o PC enquanto isso.</div><span class="espaco"></span>
      <button class="btn pri" onclick="construir()" ${b && !b.fim ? 'disabled' : ''}><svg><use href="#i-disc"/></svg>Gerar a ISO</button></div>`;
}
function abrirPasta(c) { api().abrir(String(c).replace(/\\[^\\]+$/, '')); }
async function escolherIso() { const p = await api().escolher_arquivo('Imagem ISO (*.iso)'); if (p) { S.isos.unshift({ caminho: p, gb: '?' }); S.iso = p; salvar(); render(); } }
async function escolherSaida() { const p = await api().salvar_como(S.modo === 'pronta' ? 'LightWindows_Light.iso' : 'LightWindows.iso'); if (p) { S.saida = p; salvar(); render(); } }
function construir() {
  if (!S.iso) return toast('Escolha a ISO original do Windows 10.');
  if (!S.saida) return toast('Escolha onde salvar a ISO nova.');
  const falta = S.modo === 'pronta' ? [] : faltaObrigatorio();   // a ISO pronta não instala nada: a pessoa escolhe no painel
  if (falta.length) { ir('leveza'); return toast('Você tirou <b>' + esc(falta[0].nome) + '</b>: escolha pelo menos um ' + esc(falta[0].obrigatorio) + ' pra vir no lugar.', 8000); }
  const cfg = {
    modo: S.modo, iso: S.iso, edicao: S.edicao, saida: S.saida, perfil: S.perfil, leveza: [...S.lev], pastaBase: S.base,
    alternativas: S.modo === 'pronta' ? [] : [...S.alt].filter(a => itensLeveza().some(i => S.lev.has(i.id) && (i.alternativas || []).includes(a))), locais: S.locais, levarInstaladores: S.levar,
    usuario: { nome: S.usuario }, bibliotecas: S.libs || { python: [], node: [] },
    programas: [...S.progs].map(id => { const i = D.catalogo.itens.find(x => x.id === id); return { id, on: true, pasta: i?.escolhePasta && S.base ? S.base + '\\' + (i.pasta || i.nome) : null }; }),
    backup: { itens: [...S.bkSel], hd: S.bkHd, extras: S.bkExtras, senha: S.bkSenha },
  };
  S.buildLog = []; S.build = { etapa: 0, etapas: ['Backup', 'Pacote do Light Studio', 'Windows leve', 'ISO pronta'], texto: 'Começando...' };
  api().construir(cfg).then(r => { if (!r.ok) { S.build = null; toast(esc(r.erro)); } render(); });
  render();
}

/* ================================================================ PAINEL: início */
function pgInicioPainel() {
  const man = D.manifesto;
  return `<div class="topo"><div><h1>Light <span>Windows</span></h1><p class="lead">Leve. Limpo. Seu. Monte o Windows do seu jeito: escolha os programas, ligue e desligue o que quiser e deixe tudo fora do C:.</p></div></div>
    ${man?.modo === 'compilador' && !D.restaurado ? `<div class="aviso" style="margin-bottom:14px">Este Windows veio do seu PC antigo (${esc(man.pcOrigem)}). Tem <b>${man.programas.length}</b> programas e <b>${man.backup.itens.length}</b> itens de backup esperando. <a onclick="ir('restaurar')">Restaurar agora</a></div>` : ''}
    ${blocoNota()}
    <div class="passos">
      ${passoCard(1, 'Programas', 'Navegador, launchers, Office, ArtCraft, calculadora... tudo por categoria, na pasta que você escolher.', 'instalar')}
      ${passoCard(2, 'Ajustes', 'Desligue ou ligue de volta telemetria, serviços, Defender, apps do sistema.', 'ajustes')}
      ${passoCard(3, 'Discos e PATH', 'Ative HDs desativados e deixe Python, Node, NSIS no PATH.', 'discos')}
    </div>`;
}

/* ================================================================ PAINEL: conta do GitHub (opcional) */
function blocoGithub() {
  const g = S.gh || {};
  const ocupado = ['instalando', 'codigo'].includes(g.fase);
  const txt = g.logado ? `Conectado como <b style="color:var(--tinta)">${esc(g.usuario)}</b>. O Git já usa essa conta.`
    : g.gh ? 'GitHub CLI instalado. Falta conectar a sua conta.'
    : 'Instala o Git e o GitHub CLI e conecta a sua conta com um código, sem digitar senha aqui. É opcional.';
  return `<div class="card" style="margin-top:14px"><div class="linha">
      <div class="ic" style="background:${corIc('GitHub')};width:38px;height:38px;border-radius:10px;display:grid;place-items:center;font-weight:700;color:#111">Gh</div>
      <div style="flex:1;min-width:0"><b>Conta do GitHub</b> <span class="tag nao">opcional</span>
        <div class="mut" style="font-size:12.5px;margin-top:2px">${g.fase === 'instalando' ? esc(g.texto || 'Instalando...') : txt}</div></div>
      ${g.logado ? `<button class="btn" onclick="sairGithub()">Desconectar</button>`
        : `<button class="btn pri" onclick="conectarGithub()" ${ocupado ? 'disabled' : ''}>${g.gh ? 'Conectar conta' : 'Instalar e conectar'}</button>`}
    </div></div>`;
}
function conectarGithub() {
  S.gh = { ...S.gh, fase: 'instalando', texto: 'Começando...' };
  api().github_conectar(S.base, S.locais).then(r => { if (!r.ok) { toast(esc(r.erro)); S.gh.fase = ''; } render(); });
  render();
}
function janelaGithub(codigo, url) {
  modal(`<h2>Conectar a conta do GitHub</h2>
    <p class="mut" style="margin:6px 0 14px">1. Copie o código abaixo.<br>2. Clique em <b>Abrir o GitHub</b>, entre na sua conta, cole o código e clique em <b>Authorize</b>.<br>Sem navegador neste PC? Abra <b>${esc(url.replace('https://', ''))}</b> no celular e digite o código lá.</p>
    <div class="copia" style="font-size:34px;letter-spacing:6px;text-align:center;padding:16px;font-weight:700">${esc(codigo)}</div>
    <div class="linha" style="margin-top:14px"><button class="btn" onclick="navigator.clipboard.writeText('${esc(codigo)}');toast('Código copiado')">Copiar código</button>
      <span class="espaco"></span><a onclick="api().github_cancelar();fecharModal()">Cancelar</a>
      <button class="btn pri" id="ghAbrir" onclick="api().github_abrir();this.disabled=true;$('ghEspera').textContent='Esperando você autorizar no GitHub...'">Abrir o GitHub</button></div>
    <p class="mut" id="ghEspera" style="margin-top:10px;font-size:12.5px"></p>`);
}
async function sairGithub() { const r = await api().github_sair(S.base); toast(r.ok ? 'Conta do GitHub desconectada.' : esc(r.msg)); }
function tratarGithub(e) {
  if (e.fase === 'estado') S.gh = { ...e, fase: '' };
  else if (e.fase === 'instalando') S.gh = { ...S.gh, fase: 'instalando', texto: e.texto };
  else if (e.fase === 'codigo') { S.gh = { ...S.gh, fase: 'codigo' }; janelaGithub(e.codigo, e.url); }
  else if (e.fase === 'ok') { S.gh = { gh: true, logado: true, usuario: e.usuario, fase: '' }; fecharModal(); toast(`GitHub conectado: <b>${esc(e.usuario)}</b>. ${esc(e.texto || '')}`, 9000); }
  else if (e.fase === 'erro') { S.gh = { ...S.gh, fase: '' }; fecharModal(); toast('GitHub: ' + esc(e.msg), 10000); }
  if (S.pagina === 'instalar') render();
}

/* ================================================================ PAINEL: conta do 1º uso (ISO pronta) */
function abrirConta() {
  modal(`<h2>Bem-vindo ao seu Light Windows</h2>
    <p class="mut" style="margin:6px 0 14px">Como você quer se chamar neste PC? A senha é opcional: sem senha, o Windows entra direto.</p>
    <div class="campo"><label>Seu nome</label><input class="input" id="contaNome" maxlength="20" value="${esc(D.usuarioAtual || 'Light')}"></div>
    <div class="campo" style="margin-top:10px"><label>Senha (opcional)</label><input class="input" id="contaSenha" type="password" autocomplete="new-password"></div>
    <div class="campo" style="margin-top:10px"><label>Repita a senha</label><input class="input" id="contaSenha2" type="password" autocomplete="new-password"></div>
    <p class="mut" id="contaErro" style="margin-top:10px;color:#ff8a8a"></p>
    <div class="linha" style="margin-top:14px"><a onclick="manterConta()">Deixar como está</a><span class="espaco"></span>
      <button class="btn pri" id="contaOk" onclick="salvarConta()">Salvar</button></div>`);
  setTimeout(() => $('contaNome')?.select(), 50);
}
async function salvarConta() {
  const nome = $('contaNome').value.trim(), s1 = $('contaSenha').value, s2 = $('contaSenha2').value;
  if (!nome) { $('contaErro').textContent = 'Escreva um nome.'; return; }
  if (s1 !== s2) { $('contaErro').textContent = 'As duas senhas não estão iguais.'; return; }
  $('contaOk').disabled = true; $('contaErro').textContent = '';
  const r = await api().conta_definir(nome, s1);
  if (!r.ok) { $('contaOk').disabled = false; $('contaErro').textContent = r.msg; return; }
  D.contaPendente = false; D.usuarioAtual = nome; fecharModal();
  toast(`Pronto, <b>${esc(nome)}</b>! ${s1 ? 'A senha vale a partir do próximo login.' : 'Sem senha: o PC entra direto.'}`, 8000);
}
function manterConta() { api().conta_manter(); D.contaPendente = false; fecharModal(); }

/* ================================================================ PAINEL: programas (estilo Winhance) */
function pgInstalar() {
  const rodando = Object.values(S.instStatus).some(s => !s.fim);
  return `<div class="topo"><div><h1>Programas</h1><p class="lead">Marque o que quiser e clique em Instalar. Cada programa vai pra sua própria pasta dentro da pasta base, e o que precisa de PATH (Python, Node, Git, NSIS, Java) já fica configurado.</p></div>
    <button class="btn" onclick="abrirDesinstalar()"><svg><use href="#i-trash"/></svg>Desinstalar programas</button></div>
    <div class="card"><div class="grid2">
      <div class="campo"><label>Pasta base (instala tudo aqui; o C: fica só pro Windows)</label><div class="linha"><input class="input" style="flex:1" value="${esc(S.base)}" onchange="S.base=this.value;salvar()"><button class="btn" onclick="escolherBase()"><svg><use href="#i-folder"/></svg>Escolher</button></div></div>
      ${blocoLocais()}
    </div></div>
    ${blocoGithub()}
    ${filtrosApps()}<div id="grade">${gradeApps()}</div>
    <div class="acao"><div class="resumo"><b>${S.progs.size}</b> marcados · em <b>${esc(S.base || 'pasta padrão')}</b></div><span class="espaco"></span>
      ${rodando ? '<button class="btn" onclick="api().cancelar()">Parar depois do atual</button><button class="btn" style="color:#ff6b6b;border-color:#ff6b6b" onclick="pausarTotal()" title="Corta o download no meio e fecha o instalador que estiver rodando">Pausar total</button>' : ''}
      <button class="btn pri" onclick="instalar()" ${S.progs.size && !rodando ? '' : 'disabled'}>Instalar ${S.progs.size || ''}</button></div>`;
}
function pausarTotal() {
  api().parar_tudo();
  Object.entries(S.instStatus).forEach(([id, st]) => { if (!st.fim) S.instStatus[id] = { ...st, status: 'Parado (pausar total)', fim: true, ok: false }; });
  toast('Tudo parado. O que estava no meio pode ter ficado pela metade: é só mandar instalar de novo.', 8000);
  render();
}
async function addLocal() { const p = await api().escolher_pasta(''); if (p) { S.locais.push(p); salvar(); verLocais(); render(); } }
function pastaDe(i) { return i.escolhePasta && S.base ? S.base.replace(/\\$/, '') + '\\' + (i.pasta || i.nome) : null; }
function instalar() {
  const ordemCat = D.catalogo.categorias;
  const ordem = ['Drivers e sistema', 'Programação', 'Navegadores', ...ordemCat];
  const itens = D.catalogo.itens.filter(i => S.progs.has(i.id)).sort((a, b) => ordem.indexOf(a.cat) - ordem.indexOf(b.cat));
  itens.forEach(i => S.instStatus[i.id] = { status: 'Na fila', frac: 0 });
  api().instalar({ itens: itens.map(i => ({ id: i.id, pasta: pastaDe(i) })), locais: S.locais, apagar: true, base: S.base }).then(r => r.ok ? toast('Instalando ' + itens.length + ' programas...') : toast(esc(r.erro)));
  render();
}
function abrirDesinstalar() { api().instalados_lista(); S.desinstSel.clear(); modal(`<h2>Desinstalar programas</h2><p class="mut" style="margin:6px 0 12px">Carregando a lista...</p>`); }
function renderDesinst() {
  modal(`<div class="linha"><h2>Desinstalar programas</h2><span class="espaco"></span><a onclick="fecharModal()">fechar</a></div>
    <div class="busca" style="max-width:none;margin:12px 0"><svg><use href="#i-search"/></svg><input class="input" placeholder="Procurar" oninput="document.querySelectorAll('#listaDes tr').forEach(t=>t.hidden=!t.textContent.toLowerCase().includes(this.value.toLowerCase()))"></div>
    <div style="max-height:50vh;overflow:auto"><table><tbody id="listaDes">${S.desinst.map((p, n) => `<tr><td style="width:26px"><input type="checkbox" class="ck" ${S.desinstSel.has(n) ? 'checked' : ''} onchange="this.checked?S.desinstSel.add(${n}):S.desinstSel.delete(${n})"></td>
      <td><b>${esc(p.nome)}</b><div class="mut" style="font-size:11.5px">${esc(p.fabricante)} ${esc(p.versao)}${p.status ? ' · <span style="color:var(--luz-forte)">' + esc(p.status) + '</span>' : ''}</div></td><td class="mut">${p.tamanhoMB ? p.tamanhoMB + ' MB' : ''}</td><td>${p.silencioso ? '<span class="tag ok">silencioso</span>' : '<span class="tag nao">abre janela</span>'}</td></tr>`).join('')}</tbody></table></div>
    <div class="linha" style="margin-top:14px"><span class="espaco"></span><button class="btn perigo" onclick="desinstalar()"><svg><use href="#i-trash"/></svg>Desinstalar marcados</button></div>`);
}
function desinstalar() {
  const l = [...S.desinstSel].map(n => S.desinst[n]);
  if (!l.length) return;
  if (!confirm('Desinstalar ' + l.length + ' programa(s)?\n\n' + l.map(p => p.nome).join('\n'))) return;
  api().desinstalar(l).then(r => r.ok || toast(esc(r.erro)));
}
function modal(h) { $('modalCaixa').innerHTML = h; $('modal').classList.add('show'); }
function fecharModal() { $('modal').classList.remove('show'); }

/* ================================================================ PAINEL: restaurar */
function pgRestaurar() {
  const m = D.manifesto;
  if (!m) return '<div class="vazio">Este Windows não tem nada pra restaurar.</div>';
  const bk = m.backup;
  return `<div class="topo"><div><h1>Restaurar</h1><p class="lead">O que veio do ${esc(m.pcOrigem)}: programas pra instalar de novo, bibliotecas e o backup (${bk.local.encontrado ? 'achei em <b>' + esc(bk.local.pasta) + '</b>' : '<span style="color:var(--vermelho)">pasta do backup não encontrada; ligue o HD dele</span>'}).</p></div></div>
    <div class="card"><h3>Programas (${m.programas.length})</h3><div class="apps" style="margin-top:12px">${m.programas.map(p => appCard(p.item, S.progs.has(p.item.id))).join('')}</div></div>
    <div class="card"><h3>Backup (${bk.itens.length})</h3>${bk.itens.map(r => `<label class="item"><input type="checkbox" class="ck" ${S.bkSel.has(r.id) ? 'checked' : ''} onchange="this.checked?S.bkSel.add('${r.id}'):S.bkSel.delete('${r.id}')"><div><div class="nm">${esc(r.nome)}</div><div class="ds">${esc((r.destinos || r.caminhos || []).join(' · '))}</div></div><div class="dir st">${esc(S.instStatus['rest_' + r.id]?.status || '')}</div></label>`).join('') || '<div class="mut" style="margin-top:8px">Sem backup.</div>'}</div>
    <div class="card"><h3>Bibliotecas</h3><div class="mut" style="margin-top:8px">${(m.bibliotecas.python || []).length} do Python · ${(m.bibliotecas.node || []).length} do Node</div></div>
    <div class="acao"><div class="resumo">Programas em <b>${esc(S.base)}</b></div><span class="espaco"></span><button class="btn pri" onclick="restaurar()">Restaurar tudo marcado</button></div>`;
}
function restaurar() {
  const m = D.manifesto;
  const progs = m.programas.filter(p => S.progs.has(p.item.id)).map(p => ({ id: p.item.id, pasta: p.pasta || pastaDe(p.item) }));
  progs.forEach(p => S.instStatus[p.id] = { status: 'Na fila', frac: 0 });
  api().restaurar({ programas: progs, backup: [...S.bkSel], bibliotecas: m.bibliotecas, locais: S.locais }).then(r => r.ok ? toast('Restaurando...') : toast(esc(r.erro)));
  render();
}

/* ================================================================ PAINEL: discos */
function pgDiscos() {
  const l = S.discos;
  return `<div class="topo"><div><h1>Discos</h1><p class="lead">HD ou SSD que não aparece no Explorer geralmente está <b>offline</b>, sem letra ou <b>não alocado</b> (sem partição). Aqui dá pra ativar com um clique. Só um disco vazio, sem partição nenhuma, é formatado, e só depois de você confirmar.</p></div><button class="btn" onclick="S.discos=null;render();api().discos_detalhe()">Atualizar</button></div>
    ${!l ? '<div class="vazio">Lendo os discos...</div>' : l.map(d => `<div class="card"><div class="linha"><svg style="width:26px;height:26px;color:var(--luz-forte)"><use href="#i-hdd"/></svg>
      <div><h2>Disco ${d.numero} · ${esc(d.nome)}</h2><div class="mut">${d.gb} GB · ${esc(d.estilo)}${d.somenteLeitura ? ' · somente leitura' : ''}</div></div><span class="espaco"></span>
      ${d.vazio ? `<span class="tag r2">não alocado</span><button class="btn pri" onclick="prepararDisco(${d.numero})">Preparar disco</button>` : d.offline ? `<span class="tag r2">offline</span><button class="btn pri" onclick="ativarDisco(${d.numero})">Ativar</button>` : (d.particoes.some(p => !p.letra && p.gb > 1) ? `<span class="tag parc">partição sem letra</span><button class="btn pri" onclick="ativarDisco(${d.numero})">Dar letra</button>` : '<span class="tag ok">ativo</span>')}</div>
      ${d.vazio ? '<div class="mut" style="margin-top:10px;font-size:12.5px">Disco sem partição: o Windows enxerga, mas não dá pra usar. "Preparar disco" cria uma partição do tamanho todo, formata e dá uma letra.</div>' : ''}
      <div class="chips" style="margin-top:12px">${d.particoes.map(p => `<span class="tag nao" style="font-size:12px;padding:5px 9px">${p.letra ? p.letra + ':' : 'sem letra'} ${esc(p.rotulo || '')} ${p.gb} GB ${esc(p.fs || '')}</span>`).join('')}</div></div>`).join('')}`;
}
async function prepararDisco(n) {
  const d = S.discos.find(x => x.numero === n), livres = await api().letras_livres();
  if (!livres.length) return toast('Não sobrou letra livre de D a Z.');
  modal(`<h2>Preparar o disco ${n}</h2>
    <p class="mut" style="margin:6px 0 14px"><b style="color:var(--tinta)">${esc(d.nome)}</b> · ${d.gb} GB · não alocado.<br>Vai criar uma partição do tamanho todo e formatar em NTFS. O disco não tem partição, então não tem arquivo pra perder.</p>
    <div class="grid2"><div class="campo"><label>Letra</label><select class="input" id="dLetra">${livres.map(l => `<option>${l}</option>`).join('')}</select></div>
      <div class="campo"><label>Nome do disco</label><input class="input" id="dRotulo" maxlength="32" value="Dados"></div></div>
    <div class="linha" style="margin-top:16px"><span class="espaco"></span><a onclick="fecharModal()">Cancelar</a>
      <button class="btn pri" id="dOk" onclick="confirmarDisco(${n})">Preparar e formatar</button></div>`);
}
async function confirmarDisco(n) {
  const letra = $('dLetra').value, rotulo = $('dRotulo').value;
  $('dOk').disabled = true; $('dOk').textContent = 'Preparando...';
  const r = await api().preparar_disco(n, letra, rotulo);
  fecharModal(); toast(r.ok ? '<b>' + esc(r.msg) + '</b>' : 'Não deu: ' + esc(r.msg), 9000);
}
async function ativarDisco(n) { toast('Ativando o disco ' + n + '...'); const r = await api().ativar_disco(n); toast(r.ok ? 'Pronto: ' + esc(r.msg) : 'Não deu: ' + esc(r.msg), 7000); }

/* ================================================================ PAINEL: PATH */
function pgPath() {
  const p = S.path;
  return `<div class="topo"><div><h1>PATH</h1><p class="lead">Programas como Python, Node, NSIS, Git e Java precisam estar no PATH pra funcionar no terminal. O Light Studio procura na pasta base e adiciona com um clique.</p></div><button class="btn" onclick="S.path=null;render();api().path_info([S.base])">Procurar de novo</button></div>
    ${!p ? '<div class="vazio">Procurando...</div>' : `<div class="card"><h3>Encontrados em ${esc(S.base)}</h3>
      ${p.sugestoes.length ? `<table style="margin-top:8px">${p.sugestoes.map(s => `<tr><td><b>${esc(s.nome)}</b></td><td class="mut">${esc(s.pasta)}</td><td style="text-align:right">${s.noPath ? '<span class="tag ok">no PATH</span>' : `<button class="btn peq" onclick="addPath('${esc(s.pasta).replace(/\\/g, '\\\\')}')">Adicionar</button>`}</td></tr>`).join('')}</table>` : '<div class="mut" style="margin-top:8px">Nada encontrado (instale pela aba Programas que já entra no PATH).</div>'}</div>
      <div class="card"><div class="linha"><h3>PATH do sistema</h3><span class="espaco"></span><button class="btn peq" onclick="addPathManual()">Adicionar pasta</button></div>
      <div style="margin-top:8px;font-family:Consolas,monospace;font-size:12px;color:var(--tinta2);line-height:1.8">${p.atual.maquina.map(esc).join('<br>')}</div></div>`}`;
}
async function addPath(pasta) { const r = await api().path_adicionar([pasta]); toast(r.ok ? 'Adicionado ao PATH. Abra um terminal novo.' : esc(r.erro)); api().path_info([S.base]); }
async function addPathManual() { const p = await api().escolher_pasta(S.base); if (p) addPath(p); }

/* ================================================================ PAINEL: ferramentas */
function pgFerramentas() {
  return `<div class="topo"><div><h1>Ferramentas</h1><p class="lead">Manutenção de um clique.</p></div></div>
    <div class="apps">${Object.entries(D.ferramentas).map(([id, nome]) => `<div class="app" onclick="api().ferramenta('${id}')"><div class="ic" style="background:${corIc(nome)}"><svg style="color:var(--tinta)"><use href="#i-tool"/></svg></div>
      <div><div class="nm">${esc(nome)}</div>${S.ferr[id] ? `<div class="st ${S.ferr[id].fim ? (S.ferr[id].ok ? 'ok' : 'err') : ''}">${esc(S.ferr[id].status)}</div>` : ''}</div><span></span></div>`).join('')}</div>`;
}

/* ================================================================ sobre e doação */
const VALORES = [[10, 'um café'], [20, 'um lanche'], [50, 'uma pizza'], [100, 'um mês de servidor'], [200, 'herói do projeto']];
function pgDoar() {
  const p = S.pix;
  return `<div class="doa-hero"><svg class="logo"><use href="#logo"/></svg><div><h1 style="margin-bottom:8px">Feito pela QG.Digital</h1><p style="max-width:62ch;line-height:1.55">O Light Studio é gratuito e de código aberto. Desenvolvido por <b style="color:#fff">Felipe Indejejczak</b>. Se o Light Windows te ajudou, uma doação paga servidores, testes em máquinas diferentes e os próximos apps da QG.Digital.</p>
    <div class="linha" style="margin-top:12px"><button class="btn" onclick="link('qg')">Site da QG.Digital</button><button class="btn" onclick="link('github')">Código no GitHub</button></div></div></div>
    <div class="card" style="margin-top:16px"><h2>Doar com Pix</h2>
      <div class="valores">${VALORES.map(([v, t]) => `<div class="valor ${S.doaValor === v ? 'on' : ''}" onclick="S.doaValor=${v};S.pix=null;render()"><b>R$ ${v}</b><span>${t}</span></div>`).join('')}</div>
      <div class="linha" style="margin-top:14px"><label class="mut">Outro valor (R$)</label><input class="input" type="number" min="5" style="width:120px" onchange="S.doaValor=parseFloat(this.value)||20;S.pix=null"><span class="espaco"></span>
        <button class="btn pri" onclick="gerarPix()"><svg><use href="#i-heart"/></svg>Gerar Pix de ${brl(S.doaValor)}</button></div>
      ${p ? `<div class="pix" style="margin-top:18px"><img src="data:image/png;base64,${p.qr}"><div style="flex:1"><h2>${brl(p.valor)} pra QG.Digital</h2><p class="mut" style="margin:6px 0 10px">Abra o app do banco, escolha Pix &gt; ler QR code, ou copie o código:</p>
        <div class="copia">${esc(p.copia)}</div><div class="linha" style="margin-top:10px"><button class="btn" onclick="navigator.clipboard.writeText(S.pix.copia);toast('Código copiado')">Copiar código</button><span class="mut" id="pixSt">${p.pago ? 'Recebido. Muito obrigado!' : 'Esperando o pagamento...'}</span></div></div></div>` : ''}
    </div>
    <div class="mut" style="margin-top:16px;font-size:12px;line-height:1.6">Light Studio ${D.versao} · licença MIT · usa só ferramentas oficiais da Microsoft (DISM, oscdimg). O Windows continua sendo da Microsoft: a ISO original vem do site dela e a ativação é com a sua licença.</div>`;
}
async function gerarPix() {
  toast('Gerando o Pix...');
  const r = await api().doacao_pix(S.doaValor);
  if (!r.ok) return toast(esc(r.erro));
  S.pix = { ...r }; render();
  clearInterval(S.pixI); let n = 0;
  S.pixI = setInterval(async () => { if (++n > 120 || !S.pix) return clearInterval(S.pixI); const v = await api().doacao_verificar(r.id); if (v.ok) { S.pix.pago = true; clearInterval(S.pixI); toast('💛 <b>Doação recebida!</b> Muito obrigado por apoiar a QG.Digital.', 8000); if (S.pagina === 'doar') render(); } }, 5000);
}

/* ================================================================ eventos do Python */
function tratar(e) {
  const t = e.tipo;
  if (t === 'hw') { S.hw = e.hw; S.nota = e.nota; if (['inicio'].includes(S.pagina)) render(); }
  else if (t === 'isos') { S.isos = e.lista; if (!S.iso && e.lista.length) S.iso = e.lista[0].caminho; if (S.pagina === 'construir') render(); }
  else if (t === 'libs') { S.libs = { python: (e.python || []).map(x => x.nome), node: (e.node || []).map(x => x.nome) }; }
  else if (t === 'backup_status') { S.bkStatus = e.texto; if (S.pagina === 'backup') render(); }
  else if (t === 'backup_itens') { S.backup = e.itens; S.bkSel = new Set(e.itens.filter(i => i.padrao).map(i => i.id)); if (S.pagina === 'backup') render(); }
  else if (t === 'backup_tamanho') { S.bkTam[e.id] = e.bytes; if (S.pagina === 'backup') render(); }
  else if (t === 'build') { S.build = { ...S.build, ...e }; if (S.pagina === 'construir') render(); }
  else if (t === 'log') { S.buildLog.push(e.texto); if (S.buildLog.length > 800) S.buildLog.shift(); const l = $('log'); if (l) { l.textContent += '\n' + e.texto; l.scrollTop = l.scrollHeight; } }
  else if (t === 'build_fim') { S.build = { ...S.build, fim: true, ok: e.ok, iso: e.iso, erro: e.erro }; render(); toast(e.ok ? '<b>ISO pronta!</b>' : 'A construção parou.', 9000); }
  else if (t === 'ajustes_estado') { S.ajEstado = e.estado; if (S.pagina === 'ajustes') render(); }
  else if (t === 'ajuste') { S.ajStatus[e.id] = e.status; if (S.pagina === 'ajustes') renderLista(); }
  else if (t === 'ajustes_fim') { toast('Ajustes terminados. Alguns só valem depois de reiniciar.', 7000); S.ajSel.clear(); }
  else if (t === 'locais') { S.locaisInfo = e; if (['instalar', 'programas'].includes(S.pagina)) render(); }
  else if (t === 'instalados') { S.instalados = e.detectados; if (S.pagina === 'instalar') render(); }
  else if (t === 'inst') { S.instStatus[e.id] = { ...S.instStatus[e.id], ...e }; if (['instalar', 'restaurar'].includes(S.pagina)) { const g = $('grade'); if (g && S.pagina === 'instalar') g.innerHTML = gradeApps(); else render(); } }
  else if (t === 'inst_fim') { toast('Instalação terminada.'); api().detectar_instalados(); S.progs.clear(); render(); }
  else if (t === 'rest') { S.instStatus['rest_' + e.id] = e; if (S.pagina === 'restaurar') render(); }
  else if (t === 'rest_fim') { D.restaurado = true; toast('<b>Restauração terminada!</b>', 8000); navegacao(); }
  else if (t === 'desinstalaveis') { S.desinst = e.lista; S.desinstSel.clear(); if ($('modal').classList.contains('show')) renderDesinst(); }
  else if (t === 'desinst') { const p = S.desinst.find(x => x.nome === e.nome); if (p) { p.status = e.status; renderDesinst(); } }
  else if (t === 'discos') { S.discos = e.lista; if (S.pagina === 'discos') render(); }
  else if (t === 'path') { S.path = e; if (S.pagina === 'path') render(); }
  else if (t === 'ferramenta') { S.ferr[e.id] = e; if (S.pagina === 'ferramentas') render(); if (e.fim) toast(esc(D.ferramentas[e.id]) + ': ' + esc(e.status)); }
  else if (t === 'github') tratarGithub(e);
  else if (t === 'erro') toast('Erro: ' + esc(e.mensagem), 9000);
}
async function laco() {
  try { const evs = await api().eventos(); evs.forEach(tratar); } catch (e) { }
  setTimeout(laco, 300);
}

/* ================================================================ início */
async function comecar() {
  D = await api().iniciar();
  const s = D.salvo || {};
  $('subApp').textContent = D.app === 'creator' ? 'Creator' : 'Painel';
  $('versao').textContent = 'v' + D.versao + ' · MIT';
  S.base = s.base || D.manifesto?.pastaBase || D.basePadrao;
  S.locais = s.locais || D.locaisPadrao;
  if (typeof s.levar === 'boolean') S.levar = s.levar;
  S.usuario = s.usuario || 'Light'; S.edicao = s.edicao || 'Windows 10 Pro'; S.bkHd = s.bkHd || '';
  S.saida = s.saida || ''; S.iso = s.iso || '';
  if (s.alt) S.alt = new Set(s.alt);
  if (s.lev) { S.lev = new Set(s.lev); S.perfil = s.perfil || 'custom'; } else aplicarPerfil('rec');
  if (D.app === 'creator') {
    S.progs = new Set(s.progs || D.catalogo.itens.filter(i => i.padrao).map(i => i.id));
    if (!S.saida) S.saida = (D.discos.find(d => !d.sistema)?.letra || 'C:') + '\\LightWindows\\LightWindows.iso';
    api().escanear_bibliotecas();
  } else {
    S.ajSel = new Set();
    S.progs = new Set(D.manifesto?.modo === 'compilador' && !D.restaurado ? D.manifesto.programas.filter(p => p.on !== false).map(p => p.item.id) : []);
    S.bkSel = new Set((D.manifesto?.backup?.itens || []).map(r => r.id));
    if (!D.restaurado && D.manifesto?.modo === 'compilador') S.pagina = 'restaurar';
    const auto = (D.manifesto?.programas || []).filter(p => p.auto && !D.autoFeito);
    if (auto.length) {
      S.pagina = 'instalar';
      setTimeout(() => {
        auto.forEach(p => S.instStatus[p.item.id] = { status: 'Na fila (automático)', frac: 0 });
        api().instalar({ itens: auto.map(p => ({ id: p.item.id, pasta: pastaDe(p.item) })), locais: S.locais, apagar: true, auto: true });
        toast('Instalando sozinho o que você escolheu no compilador: <b>' + auto.map(p => esc(p.item.nome)).join(', ') + '</b>', 9000);
        render();
      }, 800);
    }
  }
  api().hardware();
  navegacao(); render(); aoEntrar(S.pagina); laco();
  if (D.app === 'painel' && D.contaPendente) setTimeout(abrirConta, 400);
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') fecharModal(); });
$('modal').addEventListener('click', e => { if (e.target.id === 'modal') fecharModal(); });
if (window.pywebview) comecar(); else window.addEventListener('pywebviewready', comecar);
