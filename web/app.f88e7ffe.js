'use strict';
const $ = (q, root = document) => root.querySelector(q);
const all = (q, root = document) => [...root.querySelectorAll(q)];
const readJSON = id => JSON.parse(document.getElementById(id).textContent);
const normalize = text => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
const terms = text => normalize(text).split(/\s+/).filter(Boolean);
const percent = n => (n * 100).toFixed(1).replace('.', ',') + '%';
const hash = () => {
  try { return decodeURIComponent(location.hash.slice(1)); } catch { return ''; }
};
const mobile = matchMedia('(max-width: 960px)');
const menu = $('#menu');
const lookup = $('#lookup');

document.addEventListener('click', e => {
  if (!menu.contains(e.target)) menu.open = false;
  if (e.target.closest('[data-close]') || e.target.matches('dialog')) e.target.closest('dialog').close();
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && menu.open) {
    menu.open = false;
    $('summary', menu).focus();
  }
  if (e.altKey || e.ctrlKey || e.metaKey || e.target.matches('input, select, textarea') || $('dialog[open]')) return;
  if (e.key === '/') {
    e.preventDefault();
    $('#find').click();
  }
  if (['ArrowLeft','ArrowRight'].includes(e.key) && !menu.open) {
    const dir = e.key === 'ArrowLeft' ? -1 : 1;
    if ($('.catalog')) step(dir);
    if ($('.home')) {
      const rows = all('.rank:not([hidden])');
      const row = rows[rows.findIndex(el => el.hasAttribute('aria-current')) + dir];
      if (row) { row.focus({preventScroll:true}); row.click(); }
    }
  }
});

// A busca global só lê o índice de átomos quando aberta.
const searchIndex = readJSON('search-index');
const searchInput = $('input', lookup);
const hits = $('.results', lookup);
function showHits() {
  const words = terms(searchInput.value);
  hits.replaceChildren();
  for (const [url, id, text, extra] of searchIndex) {
    const hay = normalize([id, text, extra].join(' '));
    if (!words.every(w => hay.includes(w))) continue;
    const a = document.createElement('a');
    a.href = url;
    const label = document.createElement('small');
    label.textContent = id;
    a.append(label, text);
    a.onclick = () => lookup.close();
    hits.append(a);
    if (hits.childElementCount === 30) break;
  }
  if (!hits.childElementCount) hits.textContent = 'Nenhum resultado.';
}
let loaded = false;
$('#find').onclick = async () => {
  lookup.showModal();
  searchInput.select();
  showHits();
  if (loaded) return;
  try {
    const ev = await (await fetch('/dados/evidencias.json')).json();
    for (const e of ev) searchIndex.push(['/evidencias.html#' + e.id, e.id, e.texto, [e.fonte,e.temas,e.atores].join(' ')]);
    loaded = true;
    showHits();
  } catch {
    hits.append(' Não foi possível carregar a busca de átomos.');
  }
};
searchInput.oninput = showHits;
lookup.onkeydown = e => {
  const links = all('a', hits);
  const i = links.indexOf(document.activeElement);
  if (e.key === 'Enter' && i < 0) links[0]?.click();
  if (['ArrowDown', 'ArrowUp'].includes(e.key)) {
    e.preventDefault();
    (e.key === 'ArrowDown' ? links[i+1] : links[i-1] || searchInput)?.focus();
  }
};

const sheets = new Map(all('[data-sheet]').map(el => [el.dataset.sheet,el]));
const items = all('[data-key]');
const filters = $('#filters');
const timeline = $('#timeline');
let current, visible = [];
function choose(row) {
  current?.removeAttribute('aria-current');
  if (current) sheets.get(current.dataset.key).hidden = true;
  current = row;
  if (timeline) {
    for (const [i,mark] of all('a',timeline).entries()) {
      if (items[i]===row) mark.setAttribute('aria-current','true');
      else mark.removeAttribute('aria-current');
      mark.hidden = items[i].hidden;
    }
  }
  if (!row) return;
  row.setAttribute('aria-current','true');
  const sheet = sheets.get(row.dataset.key);
  sheet.hidden = false;
  sheet.closest('.scroll').scrollTop = 0;
  if (!mobile.matches) row.scrollIntoView({block:'nearest'});
  else if (filters) {
    const list = $('.items');
    const dy = row.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (dy<0 || dy+row.offsetHeight>list.clientHeight) list.scrollTop += dy;
  }
}
function step(dir) {
  const next = visible[visible.indexOf(current) + dir];
  if (next) next.click();
}
function writeURL(params, key) {
  const query = params.toString();
  history.replaceState(null, '', location.pathname + (query ? '?' + query : '') + (key ? '#' + key : ''));
}
function filterCatalog(fromURL) {
  const params = new URLSearchParams(new FormData(filters));
  for (const name of [...params.keys()]) if (!params.get(name)) params.delete(name);
  const words = terms(params.get('q') || '');
  visible = items.filter(row => {
    const ok = words.every(w => row.hay.includes(w)) && [...params].every(([k,v]) =>
      k === 'q' || row.dataset[k]?.split('|').includes(v));
    row.hidden = !ok;
    return ok;
  });
  const target = items.find(row => row.dataset.key === hash());
  if (fromURL && target?.hidden) {
    filters.reset();
    return filterCatalog(false);
  }
  const row = visible.includes(target) ? target : visible[0];
  choose(row);
  const pos = visible.indexOf(row);
  const pose = $('#next-due');
  if (pose) {
    const due = visible.filter(el => el.dataset.estado === 'aberta' && el.dataset.prazo === 'sim');
    const next = due.find(el => visible.indexOf(el) > pos) || due[0];
    pose.hidden = !next || next === row;
    pose.onclick = () => next?.click();
  }
  $('#position').textContent = visible.length ? (pos+1) + ' de ' + visible.length : '';
  $('#count').textContent = visible.length === items.length ? items.length : visible.length + ' de ' + items.length;
  $('[data-step="-1"]').disabled = pos <= 0;
  $('[data-step="1"]').disabled = pos >= visible.length - 1;
  $('#empty').hidden = !!row;
  $('[data-reset]',filters).hidden = !params.size;
  if (!fromURL) writeURL(params, row?.dataset.key);
}
function startCatalog() {
  for (const row of items) {
    if (timeline) {
      const mark = document.createElement('a');
      mark.href = row.href;
      mark.title = mark.ariaLabel = row.textContent.trim();
      timeline.append(mark);
    }
    const sheet = sheets.get(row.dataset.key);
    row.hay = normalize(row.textContent + ' ' + (document.body.matches('.evidencias') ?
      $('.facts',sheet).textContent : sheet.textContent));
    row.onclick = () => { if (mobile.matches) $('.paper').scrollIntoView(); };
  }
  function restore() {
    const params = new URLSearchParams(location.search);
    for (const el of filters.elements) {
      if (!el.name) continue;
      if (el.type === 'checkbox') el.checked = params.has(el.name);
      else el.value = params.get(el.name) || '';
    }
    filterCatalog(true);
  }
  filters.onsubmit = e => e.preventDefault();
  filters.oninput = () => filterCatalog(false);
  for (const button of all('[data-reset]')) button.onclick = () => {
    filters.reset();
    filterCatalog(false);
    $('[name]',filters)?.focus();
  };
  for (const btn of all('[data-step]')) btn.onclick = () => step(+btn.dataset.step);
  const input = $('input[type=search]',filters);
  if (input) input.onkeydown = e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      step(e.key === 'ArrowDown' ? 1 : -1);
    }
    if (e.key === 'Enter') current?.click();
  };
  addEventListener('hashchange', restore);
  restore();
}

function startHome() {
  const samples = readJSON('samples');
  const chapters = Object.keys(samples);
  const latest = chapters.at(-1);
  const cut = $('#cut');
  const race = samples[latest];
  const rows = new Map(items.map(row => [row.dataset.key,row]));
  const reader = $('#reader');
  const comparison = $('#comparison');
  const inspector = $('.inspector');
  const scroll = $('.scroll', inspector);
  let group;
  const prompts = ['O que é o One Piece?', 'Hipóteses por tema', 'Hipóteses refutadas'];
  const notes = ['A fatia pressupõe que a resposta esteja entre as alternativas.',
    'O posterior é individual. Estas hipóteses podem coexistir.',
    'Estas hipóteses saíram do ranking. Veja a justificativa na curadoria.'];
  function render() {
    if (reader.open) reader.close();
    const url = new URL(location.href);
    cut.value = chapters.includes(url.searchParams.get('corte')) ? url.searchParams.get('corte') : latest;
    let row = rows.get(hash()) || rows.get(samples[cut.value][0].id);
    group = +row.dataset.category;
    const ranked = samples[cut.value];
    const index = new Map(ranked.map((r,i) => [r.id, {...r, i}]));
    if (!group && !index.has(row.dataset.key)) row = rows.get(ranked[0].id);
    $('.home').classList.toggle('other', group !== 0);
    for (const btn of all('[data-group]')) btn.setAttribute('aria-pressed',+btn.dataset.group === group);
    $('#question').textContent = prompts[group];
    $('#measure').textContent = group ? 'Posterior' : 'Recompensa · fatia';
    $('#assumption').textContent = !group && cut.value !== latest ?
      notes[group] + ' A ficha usa a base completa.' : notes[group];
    let pos = 0;
    for (const el of items) {
      const entry = index.get(el.dataset.key);
      el.hidden = +el.dataset.category !== group || (!group && !entry);
      if (el.hidden) continue;
      $('.position',el).textContent = !group ? entry.i + 1 : ++pos;
      const bar = $('.track i',el);
      if (!group) {
        $('.value',el).textContent = percent(entry.value);
        bar.style.width = 100 * entry.value / ranked[0].value + '%';
        $('.yes',el).textContent = entry.yes;
        $('.no',el).textContent = entry.no;
      } else bar.style.width = $('.value',el).textContent.replace(',','.');
    }
    if (!group && $('.ranklist').dataset.chapter !== cut.value) {
      ranked.forEach(({id}) => $('.ranklist').append(rows.get(id)));
      $('.ranklist').dataset.chapter = cut.value;
    }
    choose(row);
    if (!group) plot();
  }
  function navigate(id, chapter) {
    const url = new URL(location.href);
    if (chapter === latest) url.searchParams.delete('corte');
    else url.searchParams.set('corte',chapter);
    url.hash = id;
    history.pushState(null,'',url);
    render();
  }
  cut.onchange = () => navigate(samples[cut.value][0].id,cut.value);
  for (const btn of all('[data-group]')) btn.onclick = () => {
    const first = btn.dataset.group === '0' ? rows.get(race[0].id) : items.find(el => el.dataset.category === btn.dataset.group);
    navigate(first.dataset.key,latest);
  };
  for (const row of items) row.onclick = () => {
    if (mobile.matches) inspector.scrollIntoView();
  };
  function tab(sheet, name) {
    for (const btn of all('[data-tab]',sheet)) btn.setAttribute('aria-pressed',btn.dataset.tab === name);
    for (const pane of all('[data-pane]',sheet)) pane.hidden = pane.dataset.pane !== name;
    const area = sheet.closest('.scroll');
    if (area.scrollTop > $('.tabs',sheet).offsetTop) area.scrollTop = 0;
    if (name === 'integra') $('[data-back]',sheet).focus();

  }
  document.addEventListener('click', e => {
    const btn = e.target.closest('button');
    if (!btn) return;
    const sheet = btn.closest('.dossier');
    if (btn.matches('[data-direction]')) {
      for (const el of all('[data-direction]',sheet)) el.setAttribute('aria-pressed',el===btn);
      for (const el of all('[data-links]',sheet)) el.hidden = el.dataset.links !== btn.dataset.direction;
    }
    if (btn.matches('[data-tab]')) tab(sheet, btn.dataset.tab);
    if (btn.matches('[data-full]')) tab(sheet,'integra');
    if (btn.matches('[data-back]')) { tab(sheet,'geral'); $('[data-full]',sheet).focus(); }
    if (btn.matches('[data-expand]')) {
      if (reader.open) reader.close();
      else {
        reader.append(scroll);
        btn.title = btn.ariaLabel = 'Fechar ficha ampliada';
        reader.showModal();
        btn.focus();
      }
    }
  });
  reader.onclose = () => {
    inspector.append(scroll);
    const btn = $('[data-expand]',sheets.get(current.dataset.key));
    btn.title = btn.ariaLabel = 'Ampliar ficha';
    btn.focus({preventScroll:true});
  };
  // O eixo horizontal é numérico. A linha liga só os cortes de fato calculados.
  const plotBox = $('#plot');
  const colors = ['#c43121','#145a9c','#91500c'];
  function plot() {
    const w = plotBox.clientWidth, h = plotBox.clientHeight;
    if (!w || !h) return;
    const ids = race.slice(0,3).map(r => r.id);
    const x = c => 38 + (w-56)*(c-chapters[0])/(latest-chapters[0]);
    const y = v => h-26-(h-36)*v/.4;
    let svg = '';
    for (const v of [.4,.3,.2,.1,0]) {
      svg += '<text x="0" y="'+(y(v)+4)+'">'+(v*100)+'%</text><path d="M38 '+y(v)+'H'+(w-18)+'" stroke="#b6a588" stroke-dasharray="3 4"/>';
    }
    let prev = -50;
    for (const c of chapters) {
      if (x(c)-prev<48 || (c !== latest && x(latest)-x(c)<48)) continue;
      svg += '<text text-anchor="middle" x="'+x(c)+'" y="'+(h-4)+'">'+c+'</text>';
      prev=x(c);
    }
    $('.legend').replaceChildren();
    ids.forEach((id,i) => {
      const coords = chapters.flatMap(c => {
        const row = samples[c].find(r => r.id === id);
        return row ? [[x(c),y(row.value),c]] : [];
      });
      svg += '<g stroke="'+colors[i]+'"><polyline stroke-width="2.5" fill="none" points="'+coords.map(([a,b]) => a+','+b).join(' ')+'"/>';
      for (const [a,b,c] of coords) svg += '<circle cx="'+a+'" cy="'+b+'" fill="white" stroke-width="2" r="'+(c===cut.value?4:2.5)+'"/>';
      svg += '</g>';
      const legend = document.createElement('a');
      legend.href = '#'+id;
      legend.style.setProperty('--color',colors[i]);
      legend.textContent = id;
      $('.legend').append(legend);
    });
    plotBox.innerHTML = '<svg width="'+w+'" height="'+h+'" aria-hidden="true">'+svg+'</svg>';
  }
  new ResizeObserver(plot).observe(plotBox);
  const table = document.createElement('table');
  table.innerHTML = '<thead><tr><th>Capítulo</th>'+race.map(r=>'<th>'+r.id+'</th>').join('')+'</tr></thead>';
  for (const c of chapters) {
    const tr = table.insertRow();
    const button = document.createElement('button');
    button.textContent = c;
    button.onclick = () => { comparison.close(); navigate(samples[c][0].id,c); };
    tr.insertCell().append(button);
    for (const {id} of race) {
      const r = samples[c].find(v=>v.id===id);
      const td = tr.insertCell();
      td.textContent = r ? percent(r.value) : '—';
      if (samples[c][0]===r) td.className = 'best';
    }
  }
  $('.tablewrap',comparison).append(table);
  $('[data-compare]').onclick = () => comparison.showModal();
  // As setas do navegador também podem trocar só o corte, mantendo o mesmo ID.
  addEventListener('popstate', render);
  addEventListener('hashchange', () => {
    if (rows.get(hash()) !== current) render();
  });
  render();
  if (mobile.matches && rows.has(hash())) inspector.scrollIntoView();
}
if (filters) startCatalog();
if ($('.home')) startHome();
