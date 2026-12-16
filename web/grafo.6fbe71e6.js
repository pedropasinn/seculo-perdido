// Carta paginada por nó. A lista preserva todos os vizinhos mesmo em mapas densos.
(async function graph() {
  const canvas = $('#canvas');
  const list = $('#nodes');
  const search = $('#g-search');
  const labels = {
    APOIA: ['Apoia','#135888'], CONTRADIZ: ['Contradiz','#a5281b'],
    CONCORRE_COM: ['Concorre com','#604994'], TEM_TEMA: ['Tema','#765218'],
    MENCIONA: ['Menciona','#3a6021']
  };
  const kind = {Hipotese:'Hipótese', Evidencia:'Evidência', Tema:'Tema', Ator:'Ator'};
  const escape = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;')
    .replaceAll('>','&gt;').replaceAll('"','&quot;');
  const link = id => '#' + encodeURIComponent(id);
  const g = readJSON('route-data');
  const nodes = new Map(g.nos.map(n => [n.id,n]));
  const hub = readJSON('search-index').filter(r => nodes.has(r[1]));
  const names = new Map(hub.map(r => [r[1],r[3]]));
  const enabled = new Set(Object.keys(labels));
  let center, edges, zoom = 1, panX = 0, panY = 0;
  let mode = localStorage.getItem('seculo-grafo-modo') === 'mapa' ? 'mapa' : 'rotas';
  let pos = null, focus = null, hover = null, fit = 1, fitY = 1, mid = [0,0], moved = false;
  const nodeColor = {Hipotese:'#ffd052', Evidencia:'#135888', Tema:'#9a6a1f', Ator:'#3a6021'};
  function summary(n) {
    return n.props.texto || n.props.enunciado || n.nome;
  }
  function details(n) {
    const url = n.label === 'Hipotese' ? '/#' : n.label === 'Evidencia' ? '/evidencias.html#' : '';
    return '<small>'+kind[n.label]+' · '+n.grau+' ligações</small><h2>'+escape(n.nome)+'</h2>'+
      (url ? '<p>'+escape(summary(n))+'</p><a href="'+url+n.id+'">Abrir ficha →</a>' : '');
  }
  function sidebar() {
    const words = terms(search.value);
    if (mode === 'mapa' && !words.length) {
      if (!focus) {
        const count = {};
        g.nos.forEach(n => count[n.label] = (count[n.label]||0)+1);
        const visible = g.rels.filter(r => enabled.has(r.tipo)).length;
        list.innerHTML = '<div class="node-detail"><small>Mapa inteiro</small><h2>'+g.nos.length+' nós · '+
          visible.toLocaleString('pt-BR')+' relações</h2></div><div class="map-legend">'+
          Object.entries(kind).map(([k,v]) => '<span style="--color:'+nodeColor[k]+'">'+v+'<b>'+(count[k]||0)+'</b></span>').join('')+
          '</div><h3>Hipóteses</h3>'+g.nos.filter(n => n.label==='Hipotese')
            .sort((a,b) => ((a.props.status==='refutada')-(b.props.status==='refutada')) || a.id.localeCompare(b.id))
            .map(n => '<a class="item" href="'+link(n.id)+'"><span><small>'+escape(n.nome)+' · '+
              (n.props.status||'')+'</small><b>'+escape(summary(n))+'</b></span></a>').join('');
      } else {
        const own = g.rels.filter(r => (r.de===focus.id || r.para===focus.id) && enabled.has(r.tipo));
        list.innerHTML = '<div class="node-detail">'+details(focus)+
          '<p><button type="button" class="action" id="to-routes">Ver as rotas deste nó →</button></p></div>'+
          '<h3>Relações · '+own.length+'</h3>'+own.map(r => {
            const n = nodes.get(r.de===focus.id ? r.para : r.de);
            return '<div class="edge"><a href="'+link(n.id)+'">'+escape(nodes.get(r.de).nome)+' <span style="color:'+
              labels[r.tipo][1]+'">'+labels[r.tipo][0].toLowerCase()+'</span> '+escape(nodes.get(r.para).nome)+'</a></div>';
          }).join('');
        $('#to-routes').onclick = () => setMode('rotas');
      }
      list.scrollTop = 0;
      return;
    }
    if (words.length) {
      const results = g.nos.filter(n => {
        const hay = normalize([n.id,n.nome,names.get(n.id),summary(n),n.props.fonte].join(' '));
        return words.every(w=>hay.includes(w));
      });
      list.innerHTML = results.map(n => '<a class="item" href="'+link(n.id)+'"><span><small>'+
        kind[n.label]+' · '+escape(n.nome)+'</small><b>'+escape(summary(n))+'</b></span></a>').join('') || 'Nenhum nó encontrado.';
    } else {
      list.innerHTML = '<div class="node-detail">'+details(center)+'</div><h3>Relações · '+edges.length+'</h3>'+
        edges.map(({r,n}) => '<div class="edge"><a href="'+link(n.id)+'">'+escape(r.de===center.id ? center.nome : n.nome)+
          ' <span style="color:'+labels[r.tipo][1]+'">'+labels[r.tipo][0].toLowerCase()+'</span> '+
          escape(r.para===center.id ? center.nome : n.nome)+'</a>'+
          (r.props.como ? '<details><summary>Peso '+String(r.props.peso).replace('.',',')+' · Justificativa</summary><p>'+
            escape(r.props.como)+'</p></details>' : '')+'</div>').join('');
    }
    list.scrollTop=0;
  }
  function transform() {
    if (mode === 'mapa') { paint(); return; }
    $('svg',canvas).style.transform = 'translate('+panX+'px,'+panY+'px) scale('+zoom+')';
  }
  // Espaço livre entre rótulos para manter os nomes legíveis em uma carta.
  let routePage = 0;
  const symbols = `<defs>
    <g id="beach" stroke-width="1.4" stroke-linejoin="round">
      <path d="M-44 4q-1-7 10-9l6-7 22-2 13 5 21-2 6 7q20 9-7 14L8 9l-18 4-23-3Z" fill="#ecfffa" stroke="#61acb4"/>
      <path d="M-38 2l11-10 12 1 17-5 11 4 15 1 10 9-6 4-21-1-17 4-28-3Z" fill="#f4c66d" stroke="#463523"/>
      <path d="M-25 14h14M7 12h15m4 1h6M-46 9h8" stroke="#297995"/>
    </g>
    <g id="palm" fill="#619247" stroke="#212b20" stroke-width="1.6" stroke-linejoin="round">
      <path fill="#b77536" d="M-1 0Q5-16-1-30Q8-25 4 0Z"/>
      <path d="M0-29Q-17-23-17-12l6-6 2 1 9-9q14 16 14 12 1-11-11-16 5-2 8 0l2-2 8 3q-2-12-18-6 2-4 8-8-8-4-14 9-14-8-17 5l8-3 1 3Z"/>
    </g>
    <g id="summit" stroke="#2b2927" stroke-width="1.6" stroke-linejoin="round">
      <path fill="#a27851" d="M-32 0l13-17 6-1 7-18 10-1 11 22 5-2L31 0Z"/>
      <path fill="#6a4b48" d="M1-34L-4-7l9-9 6 12 2-9Z"/>
      <path fill="#ff722c" d="M-11-26l5-10 10-1 6 12-8-5-4 7-2-8Z"/>
      <path fill="#fff7d8" d="M1-40q-14-6 0-10-1-8 9-5 5-6 11-1 11 8-4 9-5-3-12 0z"/>
      <path fill="#609145" d="M-34 0q3-9 13-6 2-7 12-1 10 0 23-3 1-6 10 2 0-4 9 8Z"/>
    </g>
    <g id="cliffs" stroke="#26392b" stroke-width="1.6" stroke-linejoin="round">
      <path fill="#cc985a" d="M-31 0l3-20 12-4 3-10 17-4 4 21 14-7 9 24Z"/>
      <path fill="#559749" d="M-31-18q-1-12 15-11 1-15 21-11 6 1 3 9L-8-28l-4 8zM9-14q1-12 12-13 10-1 8 9z"/>
      <path fill="#88e4ff" d="M-1-29L-6 2H5l-3-32Z"/>
      <path stroke="#fff" d="M0-26L-2 0"/>
      <path d="M-19-16l-2 11m-3-8-1 4m39-1 2 7m5-10 1 7"/>
    </g>
    <pattern id="sea" width="79" height="53" patternUnits="userSpaceOnUse">
      <path d="M6 13l5 2 5-2 5 2 5-2m24 24 5 2 5-2 5 2" fill="none" stroke="#23778a" opacity=".32"/>
      <path d="M9 18h10m32 25h9" stroke="#fff8dd"/>
    </pattern>
  </defs>`;
  function island(x,y,i,scale=1) {
    const art = ['<use href="#palm" x="-13"/><use href="#palm" transform="translate(14 0) scale(-.7 .7)"/>',
      '<use href="#cliffs"/>','<use href="#summit"/>','<use href="#cliffs"/><use href="#palm" transform="translate(23 0) scale(.8)"/>'];
    return `<g transform="translate(${x} ${y}) scale(${scale})"><use href="#beach"/>${art[i%art.length]}</g>`;
  }
  function flag(name,x,y,color,main=false) {
    const max = canvas.clientWidth < 540 ? 10 : 14;
    const label = name.length>max ? name.slice(0,max-1)+'…' : name;
    const width=Math.max(main?88:62, label.length*8.3+17);
    return `<g transform="translate(${x} ${y})"><rect x="${-width/2}" y="-13" width="${width}" height="26"
      rx="4" stroke="#34271e" stroke-width="1.4" fill="${color}"/>
      <text class="${main?'hub':'port'}" y="5" text-anchor="middle">${escape(label)}</text></g>`;
  }
  // Mapa inteiro: layout de forças com semente fixa, calculado uma vez.
  function layout() {
    if (pos) return;
    let seed = 42;
    const rand = () => { seed = (seed*1664525+1013904223) % 4294967296; return seed/4294967296; };
    const list = g.nos, n = list.length, at = new Map(list.map((v,i) => [v.id,i]));
    const x = new Float64Array(n), y = new Float64Array(n), vx = new Float64Array(n), vy = new Float64Array(n);
    const hyps = list.filter(v => v.label==='Hipotese');
    const mass = Float64Array.from(list, v => v.label==='Hipotese' ? 7 : v.label==='Tema' ? 1.6 : 1);
    list.forEach((v,i) => {
      const k = hyps.indexOf(v);
      if (k >= 0) { const a = k/hyps.length*Math.PI*2; x[i] = Math.cos(a)*380; y[i] = Math.sin(a)*380; }
      else { const a = rand()*Math.PI*2, r = 150+rand()*500; x[i] = Math.cos(a)*r; y[i] = Math.sin(a)*r; }
    });
    const springs = g.rels.map(r => [at.get(r.de), at.get(r.para),
      r.tipo==='CONCORRE_COM' ? 260 : r.tipo==='TEM_TEMA' || r.tipo==='MENCIONA' ? 70 : 95,
      r.tipo==='CONCORRE_COM' ? .004 : r.tipo==='TEM_TEMA' || r.tipo==='MENCIONA' ? .012 : .03])
      .filter(e => e[0]!==undefined && e[1]!==undefined);
    for (let it = 0, t = 40; it < 320; it++, t *= .988) {
      vx.fill(0); vy.fill(0);
      for (let i = 0; i < n; i++) for (let j = i+1; j < n; j++) {
        const dx = x[i]-x[j], dy = y[i]-y[j], d2 = Math.max(dx*dx+dy*dy, 30);
        if (d2 > 90000 && mass[i]*mass[j] < 7) continue;
        const f = 2400*mass[i]*mass[j]/d2;
        vx[i] += dx*f/Math.sqrt(d2); vy[i] += dy*f/Math.sqrt(d2);
        vx[j] -= dx*f/Math.sqrt(d2); vy[j] -= dy*f/Math.sqrt(d2);
      }
      for (const [a,b,len,k] of springs) {
        const dx = x[b]-x[a], dy = y[b]-y[a], d = Math.sqrt(dx*dx+dy*dy) || 1, f = (d-len)*k;
        vx[a] += dx/d*f; vy[a] += dy/d*f; vx[b] -= dx/d*f; vy[b] -= dy/d*f;
      }
      for (let i = 0; i < n; i++) {
        vx[i] -= x[i]*.004; vy[i] -= y[i]*.004;
        const m = Math.hypot(vx[i],vy[i]), c = m > t ? t/m : 1;
        x[i] += vx[i]*c; y[i] += vy[i]*c;
      }
    }
    pos = new Map(list.map((v,i) => [v.id,[x[i],y[i]]]));
    let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
    for (const [a,b] of pos.values()) { x0=Math.min(x0,a); x1=Math.max(x1,a); y0=Math.min(y0,b); y1=Math.max(y1,b); }
    mid = [(x0+x1)/2,(y0+y1)/2]; pos.bounds = [x1-x0, y1-y0];
  }
  const radius = v => v.label==='Hipotese' ? 9+Math.sqrt(v.grau)*1.2 : v.label==='Tema' ? 3+Math.sqrt(v.grau)*.45 : v.label==='Ator' ? 3.6 : 3;
  function screen([a,b]) {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    return [(a-mid[0])*fit*zoom + w/2 + panX, (b-mid[1])*fitY*zoom + h/2 - 10 + panY];
  }
  function paint() {
    const el = $('canvas', canvas);
    if (!el || !pos) return;
    const w = canvas.clientWidth, h = canvas.clientHeight, dpr = devicePixelRatio || 1;
    if (el.width !== Math.round(w*dpr) || el.height !== Math.round(h*dpr)) {
      el.width = Math.round(w*dpr); el.height = Math.round(h*dpr); el.style.width = w+'px'; el.style.height = h+'px';
    }
    // Escalas independentes para ocupar a carta; a deformação fica limitada a 1,8×.
    fit = (w-80)/pos.bounds[0]; fitY = (h-110)/pos.bounds[1];
    if (fit > fitY*1.8) fit = fitY*1.8; if (fitY > fit*1.8) fitY = fit*1.8;
    const ctx = el.getContext('2d');
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.clearRect(0,0,w,h);
    const words = terms(search.value);
    const found = words.length ? new Set(g.nos.filter(n => {
      const hay = normalize([n.id,n.nome,names.get(n.id),summary(n)].join(' '));
      return words.every(t => hay.includes(t));
    }).map(n => n.id)) : null;
    const lit = hover || focus;
    const near = new Set(lit ? [lit.id] : []);
    const rels = g.rels.filter(r => enabled.has(r.tipo));
    if (lit) rels.forEach(r => { if (r.de===lit.id) near.add(r.para); if (r.para===lit.id) near.add(r.de); });
    ctx.lineWidth = 1;
    for (const r of rels) {
      const on = lit && (r.de===lit.id || r.para===lit.id);
      if (lit && !on) continue;
      const [a,b] = screen(pos.get(r.de)), [c,d] = screen(pos.get(r.para));
      ctx.strokeStyle = labels[r.tipo][1];
      ctx.globalAlpha = on ? .85 : .2;
      ctx.lineWidth = on ? 1.6 : 1;
      ctx.beginPath(); ctx.moveTo(a,b); ctx.lineTo(c,d); ctx.stroke();
    }
    if (lit) {
      ctx.globalAlpha = .1;
      for (const r of rels) {
        if (r.de===lit.id || r.para===lit.id) continue;
        const [a,b] = screen(pos.get(r.de)), [c,d] = screen(pos.get(r.para));
        ctx.strokeStyle = labels[r.tipo][1]; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(a,b); ctx.lineTo(c,d); ctx.stroke();
      }
    }
    const order = [...g.nos].sort((a,b) => (a.label==='Hipotese') - (b.label==='Hipotese'));
    for (const v of order) {
      const [a,b] = screen(pos.get(v.id));
      if (a < -20 || b < -20 || a > w+20 || b > h+20) continue;
      const dim = (lit && !near.has(v.id)) || (found && !found.has(v.id));
      const r = radius(v) * Math.min(2.2, Math.max(.8, Math.sqrt(zoom)));
      ctx.globalAlpha = dim ? .18 : 1;
      ctx.beginPath(); ctx.arc(a,b,r,0,Math.PI*2);
      ctx.fillStyle = v.label==='Hipotese' && v.props.status==='refutada' ? '#b9ab92' : nodeColor[v.label];
      ctx.fill();
      ctx.lineWidth = v.label==='Hipotese' ? 2 : 1; ctx.strokeStyle = '#2b1d12'; ctx.stroke();
      if (found && found.has(v.id)) { ctx.lineWidth = 2.5; ctx.strokeStyle = '#c23822'; ctx.beginPath(); ctx.arc(a,b,r+4,0,Math.PI*2); ctx.stroke(); }
    }
    ctx.font = '700 12px Figtree, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (const v of g.nos) {
      const show = v.label==='Hipotese' || v===lit || (lit && near.has(v.id) && zoom > 1.6) || (v.label==='Tema' && zoom > 2.2);
      if (!show) continue;
      const [a,b] = screen(pos.get(v.id));
      const dim = (lit && !near.has(v.id)) || (found && !found.has(v.id));
      const label = v===lit && v.label!=='Hipotese' ? (v.nome.length>40 ? v.nome.slice(0,39)+'…' : v.nome) : v.nome;
      const tw = ctx.measureText(label).width + 12, y = b + radius(v)*Math.min(2.2,Math.max(.8,Math.sqrt(zoom))) + 12;
      ctx.globalAlpha = dim ? .25 : 1;
      ctx.fillStyle = v.label==='Hipotese' ? '#332215' : '#fffae9';
      ctx.strokeStyle = '#34271e'; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.roundRect(a-tw/2, y-10, tw, 20, 4); ctx.fill(); ctx.stroke();
      ctx.fillStyle = v.label==='Hipotese' ? '#fff4dc' : '#2a1c11';
      ctx.fillText(label, a, y+.5);
    }
    ctx.globalAlpha = 1;
  }
  function pick(e) {
    const box = canvas.getBoundingClientRect(), px = e.clientX-box.left, py = e.clientY-box.top;
    let best = null, dist = 14;
    for (const v of g.nos) {
      const [a,b] = screen(pos.get(v.id)), d = Math.hypot(a-px,b-py) - radius(v)*Math.min(2.2,Math.max(.8,Math.sqrt(zoom)));
      if (d < dist) { dist = d; best = v; }
    }
    return best;
  }
  function drawMap() {
    layout();
    if (!$('canvas', canvas)) canvas.innerHTML = '<canvas role="img" aria-label="Mapa inteiro do grafo: '+g.nos.length+' nós"></canvas>';
    $('#g-total').textContent = g.nos.length+' nós · '+g.rels.filter(r => enabled.has(r.tipo)).length.toLocaleString('pt-BR')+' relações visíveis';
    paint();
  }
  function setMode(next) {
    mode = next;
    localStorage.setItem('seculo-grafo-modo', mode);
    all('#g-mode button').forEach(b => b.setAttribute('aria-pressed', b.dataset.mode===mode));
    canvas.closest('.map').classList.toggle('whole', mode==='mapa');
    canvas.innerHTML = ''; zoom = 1; panX = panY = 0; hover = null;
    if (mode==='rotas' && focus) { center = focus; if (location.hash !== link(focus.id)) { location.hash = link(focus.id); return; } }
    update(false);
  }
  function draw() {
    if (mode === 'mapa') { drawMap(); return; }
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    const x = w/2, y = h/2, narrow = w<540;
    const limit = narrow ? 6 : 10;
    const count = Math.max(1,Math.ceil(edges.length/limit));
    routePage = Math.min(routePage, count-1);
    const routes=edges.slice(routePage*limit,(routePage+1)*limit);
    $('#route-page').textContent = (routePage+1)+' de '+count;
    $('#prev-routes').disabled = !routePage;
    $('#next-routes').disabled = routePage+1>=count;
    $('#g-total').textContent = edges.length+' relações · '+g.nos.length+
      ' nós e '+g.rels.length.toLocaleString('pt-BR')+' rotas no arquivo';
    let links='', dots='';
    const half = Math.ceil(routes.length/2);
    routes.forEach(({r,n},i)=>{
      const side=i<half ? 1 : -1;
      const total=side===1 ? half : routes.length-half;
      const t=total<=1 ? 0 : ((i%half)/(total-1)*2-1)*side;
      const a=x+side*(x-(narrow?54:81))*Math.sqrt(1-(narrow ? .39 : .8)*t*t);
      const b=y+(y-58)*t;
      const color=labels[r.tipo][1];
      const path=`M${x} ${y} Q${x+(a-x)*.68} ${y+(b-y)*.34} ${a} ${b}`;
      links+=`<path d="${path}" fill="none" stroke="${color}" stroke-width="2.5" stroke-dasharray="7 5"/>`;
      dots+=`<a href="${link(n.id)}" aria-label="${escape(labels[r.tipo][0]+' · '+n.nome)}">
        <title>${escape(n.nome+' · '+labels[r.tipo][0]+' · '+summary(n))}</title>
        ${island(a,b,routePage*limit+i,narrow ? .65 : 1)}
        ${flag(n.nome,a,b+25,color)}</a>`;
    });
    canvas.innerHTML=`<svg width="${w}" height="${h}" aria-label="Rotas de ${escape(center.nome)}">${symbols}
      <rect width="100%" height="100%" fill="url(#sea)"/>
      <g opacity=".25" stroke="#5a715c">${Array.from({length:16},(_,i)=>
        `<path d="M${x} ${y}h${w}" transform="rotate(${i*22.5} ${x} ${y})"/>`).join('')}</g>
      ${links}${dots}${island(x,y,2,narrow ? .9 : 1.6)}${flag(center.nome,x,y+26,'#332215',true)}</svg>`;
    transform();
  }
  function turn(dir) {
    if ((dir<0?$('#prev-routes'):$('#next-routes')).disabled) return;
    routePage+=dir;
    zoom=1;panX=panY=0;
    draw();
  }
  $('#prev-routes').onclick=()=>turn(-1);
  $('#next-routes').onclick=()=>turn(1);
  document.addEventListener('keydown',e=>{
    if (e.target.matches('input,select') || e.altKey || e.ctrlKey || e.metaKey || $('dialog[open]')) return;
    if (mode==='rotas' && (e.key==='ArrowLeft' || e.key==='ArrowRight')) turn(e.key==='ArrowLeft'?-1:1);
  });
  function update(reset) {
    center = nodes.get(hash()) || nodes.get('H-05') || g.nos[0];
    if (mode === 'mapa') focus = nodes.get(hash()) || null;
    if (reset) { search.value=''; zoom=1; panX=panY=0; }
    edges = g.rels.filter(r => (r.de===center.id || r.para===center.id) && enabled.has(r.tipo))
      .map(r => ({r,n:nodes.get(r.de===center.id ? r.para : r.de)}));
    // Intercalar as relações presentes traz apoios e contradições à primeira carta.
    const pools=Object.keys(labels).map(type=>edges.filter(e=>e.r.tipo===type));
    edges=[];
    while (pools.some(pool=>pool.length)) {
      for (const pool of pools) if (pool.length) edges.push(pool.shift());
    }
    routePage=0;
    sidebar();
    draw();
  }
  for (const [type,[name,color]] of Object.entries(labels)) {
    const btn = document.createElement('button');
    btn.textContent=name;
    btn.style.setProperty('--color',color);
    btn.setAttribute('aria-pressed','true');
    btn.onclick=()=>{
      if (enabled.has(type)) enabled.delete(type); else enabled.add(type);
      btn.setAttribute('aria-pressed',enabled.has(type));
      update(false);
    };
    $('#relations').append(btn);
  }
  const scale = factor => { zoom=Math.max(.5,Math.min(4,zoom*factor)); transform(); };
  $('#more').onclick=()=>scale(1.25);
  $('#less').onclick=()=>scale(.8);
  $('#fit').onclick=()=>update(true);
  canvas.onwheel=e=>{ e.preventDefault(); scale(e.deltaY>0 ? .9 : 1.1); };
  canvas.onpointerdown=e=>{
    if (e.target.closest('a')) return;
    canvas.setPointerCapture(e.pointerId);
    moved = false;
    const startX=e.clientX-panX, startY=e.clientY-panY, x0=e.clientX, y0=e.clientY;
    canvas.onpointermove=ev=>{
      if (Math.hypot(ev.clientX-x0, ev.clientY-y0) > 4) moved = true;
      panX=ev.clientX-startX; panY=ev.clientY-startY; transform();
    };
  };
  canvas.onlostpointercapture=()=>{canvas.onpointermove=null;};
  canvas.addEventListener('pointermove', e => {
    if (mode !== 'mapa' || canvas.onpointermove || !pos) return;
    const v = pick(e);
    if (v !== hover) { hover = v; canvas.style.cursor = v ? 'pointer' : ''; canvas.title = v ? kind[v.label]+' · '+v.nome : ''; paint(); }
  });
  canvas.addEventListener('pointerleave', () => { if (mode==='mapa' && hover) { hover = null; paint(); } });
  canvas.addEventListener('click', e => {
    if (mode !== 'mapa' || moved || !pos) return;
    const v = pick(e);
    if (v) location.hash = link(v.id);
    else if (focus) { focus = null; history.replaceState(null, '', location.pathname); sidebar(); paint(); }
  });
  all('#g-mode button').forEach(b => b.onclick = () => { if (b.dataset.mode !== mode) setMode(b.dataset.mode); });
  search.oninput=()=>{ sidebar(); if (mode==='mapa') paint(); };
  search.onkeydown=e=>{if(e.key==='Enter') $('a',list)?.click();};
  list.onclick=e=>{if(e.target.closest('a')?.hash===location.hash) update(true);};
  addEventListener('hashchange',()=>update(true));
  new ResizeObserver(draw).observe(canvas);
  all('#g-mode button').forEach(b => b.setAttribute('aria-pressed', b.dataset.mode===mode));
  canvas.closest('.map').classList.toggle('whole', mode==='mapa');
  update(true);
})().catch(() => { $('#nodes').innerHTML='Não foi possível ler o grafo. <a href="/grafo.json">Abrir dados</a>'; });
