#!/usr/bin/env python3
"""Gera o site publico em web/ a partir de data/.

Estatico puro, sem build step e sem framework — o mesmo principio do resto do
repositorio. A Cloudflare (wrangler.jsonc) serve a pasta direto.

Uso:  python3 tools/site.py
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from html import escape as esc
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "web"
sys.path.insert(0, str(RAIZ / "tools"))
import score  # noqa: E402

ROTULO_TIPO = {
    "narracao": "narração", "fala": "fala", "imagem": "imagem", "capa": "capa",
    "sbs": "SBS", "databook": "databook", "entrevista": "entrevista",
}

ROTULO_CONF = {
    "canonico": "canônico",
    "sbs": "SBS",
    "ambiguo": "ambíguo",
    "traducao_disputada": "tradução disputada",
}


def ler(p: Path) -> tuple[dict, str]:
    bruto = p.read_text(encoding="utf-8")
    _, fm, corpo = bruto.split("---", 2)
    return (yaml.safe_load(fm) or {}), corpo.strip()


ITEM = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+")


def markdown_leve(txt: str, nivel: int = 4) -> str:
    """Subconjunto suficiente para os corpos e para os relatorios de red team.

    A versao anterior transformava CADA linha de um bloco de lista em <li>, o que
    picava bullets longos em varios itens soltos. Agora a linha so abre item novo
    se comecar com marcador; o resto e continuacao.
    """
    out = []
    for bloco in re.split(r"\n{2,}", txt.strip()):
        b = bloco.strip()
        if not b:
            continue
        cab = re.match(r"^(#{1,4})\s+(.*)", b)
        if cab and "\n" not in b:
            n = min(nivel + len(cab.group(1)) - 2, 6)
            out.append(f"<h{n}>{fmt(cab.group(2))}</h{n}>")
            continue
        if ITEM.match(b):
            itens, atual = [], ""
            for l in b.splitlines():
                if ITEM.match(l):
                    if atual:
                        itens.append(atual)
                    atual = ITEM.sub("", l).strip()
                elif l.strip():
                    atual += " " + l.strip()
            if atual:
                itens.append(atual)
            out.append("<ul>" + "".join(f"<li>{fmt(i)}</li>" for i in itens) + "</ul>")
            continue
        if b.startswith("> "):
            texto = " ".join(l.lstrip("> ").strip() for l in b.splitlines())
            out.append(f"<blockquote>{fmt(texto)}</blockquote>")
            continue
        if set(b) <= set("-=|") and len(b) > 3:
            continue
        out.append(f"<p>{fmt(' '.join(l.strip() for l in b.splitlines()))}</p>")
    return "".join(out)


def fmt(s: str) -> str:
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s, flags=re.S)
    s = re.sub(r"(?<![\w*])\*([^*\n]+?)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    s = re.sub(r"\b(EV-\d{4}-\d{2})\b", r'<a class="ref" href="/evidencias.html#\1">\1</a>', s)
    s = re.sub(r"(?<![-\w])(H-\d{2})(?![-\w])", r'<a class="ref" href="/#\1">\1</a>', s)
    return s


def git(*args, padrao=""):
    try:
        return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True,
                              text=True, timeout=10).stdout.strip() or padrao
    except Exception:
        return padrao


# Rótulos editoriais curtos. Os enunciados integrais vêm sempre da base.
NOMES = dict(zip((f'H-{n:02}' for n in range(1, 22)), [
    'Tesouro material', 'Valor do anúncio', 'Artefato do Reino Antigo',
    'Registro do Século Perdido', 'Legado de Joy Boy', 'Uranus ou sua chave',
    'Reino Antigo preservado', 'Gatilho de um evento', 'Soberania de Imu',
    'Escolha da fruta Nika', 'Objeto para partilhar', "A chave de Binks’ Sake",
    'Mar único', 'Civilização anterior', 'Herança do ciclo anterior',
    'Origem lunar', 'Preservação da mensagem', 'Viagem de Toki',
    'Sentença de Zunesha', 'Dispersão dos Poneglyphs', 'Objeto de Lili',
]))
NAV = {
    'index': ('Hipóteses', 'layers'), 'evidencias': ('Evidências', 'files'),
    'grafo': ('Grafo', 'graph'), 'previsoes': ('Previsões', 'target'),
    'cronologia': ('Cronologia', 'clock'), 'checagem': ('Checagem', 'check'),
    'historico': ('Histórico', 'history'), 'metodo': ('Método', 'book'),
    'dados': ('Dados e API', 'db'),
}
PATHS = {
    'clock': 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
    'history': 'M3 5v5h5m-5 0a9 9 0 1 1 1 7m8-10v5l4 3',
    'check': 'M21 11v9H3V4h13M8 11l4 4 9-11',
    'book': 'M2 5q5-2 10 1 5-3 10-1v14q-5-2-10 1-5-3-10-1zM12 6v14',
    'db': 'M20 6a8 3 0 1 1-16 0 8 3 0 1 1 16 0M4 6v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',
    'search': 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
    'arrow': 'M4 12h16m-6-6 6 6-6 6', 'down': 'M6 9l6 6 6-6', 'next': 'M9 5l7 7-7 7',
    'external': 'M5 19 19 5M6 5h13v13', 'close': 'M5 5l14 14M5 19 19 5',
    'expand': 'M4 10V4h6m4 0h6v6m0 4v6h-6M4 14v6h6',
    'info': 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9v.5',
    'plus': 'M5 12h14M12 5v14', 'minus': 'M5 12h14',
    'download': 'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
    'eye': 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    'filter': 'M3 7h5m4 0h9M3 17h9m4 0h5M8 5h4v4H8zm4 10h4v4h-4z',
}


# Miniaturas de navegação desenhadas para o arquivo. A silhueta diferencia
# os destinos mesmo sem cor.
EMBLEMAS = {
    'layers': """<path fill="#b78244" d="M7 3l21 3-3 25-22-4z"/>
    <path fill="#ffe4a2" d="M3 6l22-4 3 24-22 4-1-5 2-2-2-1z"/>
    <path fill="#643620" d="M8 11l13-2 1 9-13 2z"/>
    <path fill="#ffd450" stroke="none" d="M14 11l1.6 1.7 3-.1-1.4 2 1 2.4-3-1-2.2 1.5.5-3-2-1.1 2.2-.5z"/>
    <path d="M8 8l13-2M10 23l11-2m-9 5 8-1"/>
    <circle fill="#dd3923" cx="24" cy="23" r="5"/>""",
    'files': """<path fill="#9fb5cd" d="M2 8l10-6 17 4 1 18-9 6-18-4z"/>
    <path fill="#495979" d="M2 8l18 4 1 18-18-4z"/>
    <path fill="#263450" d="M20 12l9-6 1 18-9 6z"/>
    <path stroke="#fceabb" stroke-width="1.4" d="M6 13l3 1-2 3m6-3 3 3-2 2m-8 1 3 3 1-3m4 2 3 1m6-9 3-2-1 4m-1 4 2-1"/>""",
    'graph': """<path fill="#ffdda0" d="M2 7l9-4 10 4 8-3 2 20-10 4-10-4-9 4z"/>
    <path fill="#dda863" d="M11 3l10 4v21l-10-4z"/>
    <path stroke="#ac261b" stroke-width="2.5" d="M5 12l5 5m-5 0 5-5"/>
    <path stroke-dasharray="1 4" d="M11 17q8 12 15-4"/>
    <path fill="#76ab5b" d="M22 12l4-4 2 3-2 3z"/>""",
    'target': """<path fill="#ab5629" d="M10 2h12v28H10z"/>
    <circle cx="16" cy="16" r="13" fill="#ffbd35"/><circle cx="16" cy="16" r="10" fill="#aeecff"/>
    <path fill="#fff7d4" d="M12 13l8 6-11 5z"/><path fill="#e73c20" d="M12 13L23 7l-3 12z"/>
    <circle cx="16" cy="16" r="2" fill="#ffe678"/>""",
    'coin': """<circle cx="16" cy="16" r="14" fill="#e39828"/>
    <circle cx="16" cy="15" r="12" fill="#ffdb52"/>
    <path fill="#e19320" d="M16 6l2 6 6 3-6 2-2 7-2-7-6-2 6-3z"/>
    <path stroke="#fff6ae" d="M6 13q1-5 7-7"/>""",
    'chart': """<path fill="#ffdf9a" d="M2 24q1-2 3-2L10 6l17 5-5 17z"/>
    <path fill="#fbb355" d="M7 8q3-5 5-2l17 5-2 4z"/>
    <path d="M8 18l5-4 3 4 5-3" stroke="#9f231f"/>
    <path fill="#f9b551" d="M2 23l21 5 1-4-20-4z"/>""",
}

CENAS = {
    'H-05': 0, 'H-04': 1, 'H-08': 2, 'H-02': 3, 'H-03': 4, 'H-11': 5,
    'H-17': 6, 'H-13': 9, 'H-20': 10, 'H-01': 12, 'H-06': 13, 'H-07': 14,
    'H-09': 15, 'H-10': 16, 'H-12': 17, 'H-14': 18, 'H-15': 19, 'H-16': 20,
    'H-18': 21, 'H-19': 22, 'H-21': 23,
}


def cena(h, prefix='cena'):
    n = CENAS.get(h['id'], 11 if h['status'] == 'refutada' else 9)
    return f'/arte/{prefix}-{n}.webp'


def icon(name):
    if name in EMBLEMAS:
        return (f'<svg class="icon emblem" viewBox="0 0 32 32" aria-hidden="true">'
                f'{EMBLEMAS[name]}</svg>')
    return f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="{PATHS[name]}"/></svg>'


def pct(n):
    return f'{n:.1%}'.replace('.', ',')


def num(n):
    return str(n).replace('.', ',')


def path(key):
    return '/' if key == 'index' else f'/{key}.html'


def embedded(name, value):
    raw = json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return f'<script id="{name}" type="application/json">{raw}</script>'


def page(active, content, meta, assets, search):
    def link(key):
        label, glyph = NAV[key]
        current = ' aria-current="page"' if key == active else ''
        return f'<a href="{path(key)}"{current}>{icon(glyph)}{label}</a>'

    keys = list(NAV)
    more = ''.join(link(k) for k in keys[4:])
    nav = ''.join(link(k) for k in keys[:4])
    title = NAV[active][0] + ' · Século Perdido'
    url = meta['site'] + ('/' if active == 'index' else '/' + active)
    graph = f'<script defer src="/{assets["grafo.js"]}"></script>' if active == 'grafo' else ''
    return f"""<!doctype html>
<html lang="pt-BR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{meta['descricao']}">
<link rel="canonical" href="{url}"><meta property="og:url" content="{url}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{meta['descricao']}">
<meta property="og:type" content="website"><meta property="og:locale" content="pt_BR">
<meta property="og:site_name" content="Século Perdido"><meta name="twitter:card" content="summary_large_image">
<meta property="og:image" content="{meta['site']}/og.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Século Perdido · arquivo de evidências de One Piece">
<link rel="icon" href="/favicon.svg"><link rel="preload" href="/fontes/figtree.ttf" as="font" type="font/ttf" crossorigin>
<link rel="stylesheet" href="/{assets['estilo.css']}">
<script defer src="/{assets['app.js']}"></script>{graph}</head>
<body class="{active}"><a class="skip" href="#conteudo">Pular para o conteúdo</a>
<header><a class="brand" href="/"><img src="/favicon.svg" alt="">Século Perdido</a>
<nav aria-label="Principal"><div class="primary">{nav}</div>
<details id="menu"><summary class="{'here' if active in keys[4:] else ''}"><span>Mais</span><b>Menu</b>{icon('down')}</summary>
<div class="dropdown"><div class="short">{nav}</div>{more}</div></details></nav>
<button id="find" aria-label="Buscar no arquivo">{icon('search')}<span>Buscar no arquivo</span><kbd>/</kbd></button></header>
<main id="conteudo" tabindex="-1">
<noscript><p class="noscript">Ative o JavaScript para navegar pelas fichas ou
<a href="/dados/seculo-perdido.md">leia o arquivo em Markdown</a>.</p>
<style>main>*:not(noscript),#find{{display:none!important}}</style></noscript>
{content}</main>
<footer><span>{icon('eye')} Spoilers até o capítulo {meta['capitulo_mais_recente']}</span>
<span>Fonte · <a href="https://onepiece.fandom.com/">One Piece Wiki</a> ·
<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a></span>
<a href="{meta['repositorio']}">GitHub {icon('external')}</a></footer>
<dialog id="lookup" aria-label="Busca no arquivo"><div class="line">
{icon('search')}<input type="search" placeholder="Hipótese, evidência, tema ou página" aria-label="Buscar no arquivo" autofocus>
<button data-close aria-label="Fechar">{icon('close')}</button></div><div class="results"></div></dialog>
{embedded('search-index', search)}
</body></html>"""


def button(label, glyph, attrs):
    return f'<button aria-label="{label}" title="{label}" {attrs}>{icon(glyph)}</button>'


def graph_link(key):
    return f'<a class="action" aria-label="Ver no grafo" href="/grafo.html#{key}">{icon("graph")} Ver no grafo</a>'


def prediction(p):
    return (f'<div class="entry"><strong>{esc(p["status"].capitalize())}</strong>'
            f'<p>{fmt(p["texto"])}</p>{fmt(p.get("resolvida_por", ""))}</div>')


def shares(hips, evid):
    # Mesmo diagnóstico bruto de independencia.py, antes do desconto por tipo e dos tetos.
    live = [h for h in hips if h['status'] in ('viva', 'confirmada')]
    uses = defaultdict(set)
    for h in live:
        for e in h['apoia'] + h['contradiz']:
            uses[e['ev']].add(h['id'])
    result = {}
    for h in live:
        total = own = balance = 0
        for rel, sign in [('apoia', 1), ('contradiz', -1)]:
            for e in h[rel]:
                value = score.contribuicao(e['peso'], evid[e['ev']]['confiabilidade'])
                if sign > 0:
                    total += value
                if len(uses[e['ev']]) == 1:
                    balance += sign * value
                    if sign > 0:
                        own += value
        result[h['id']] = (1 - own / total if total else 0, own, balance)
    return result


def cuts(hips, evid, chapter):
    # Como em sensibilidade.py recencia, o índice de compartilhamento é o da base completa.
    score.indexar_compartilhamento(hips)
    race = [h for h in hips if h['fatia']]
    results = {}
    for c in sorted({900, 1000, 1050, 1100, 1125, 1150, 1175, 1190, chapter}):
        if c > chapter:
            continue
        subset = {k: e for k, e in evid.items() if int(k.split('-')[1]) <= c}
        rows = []
        for h in race:
            yes, no = (sum(e['ev'] in subset for e in h[r]) for r in ('apoia', 'contradiz'))
            if yes:
                rows.append(dict(id=h['id'], yes=yes, no=no, value=score.pontuar(h, subset)['posterior']))
        total = sum(r['value'] for r in rows)
        for row in rows:
            row['value'] /= total
        results[c] = sorted(rows, key=lambda r: -r['value'])
    return results


def dossier(h, evid, shared):
    share = shared.get(h["id"])
    key = h['id']
    tabs = {'geral': 'Visão geral', 'elos': 'Elos', 'testes': 'Previsões', 'ataques': 'Caçador'}
    controls = ''.join(f'<button data-tab="{k}" aria-pressed="{str(k=="geral").lower()}">{v}</button>'
                       for k, v in tabs.items())
    groups, directions = [], []
    for rel, label in [('apoia', 'Apoiam'), ('contradiz', 'Contradizem')]:
        entries = ''
        for e in sorted(h[rel], key=lambda e: -e['peso']):
            ev = e['ev']
            others = [f"{r['relacao']} {r['hipotese']}" for r in evid[ev]['citado_por']
                      if r['hipotese'] in shared and r['hipotese'] != key]
            also = '<small>Também ' + fmt(' · '.join(others)) + '</small>' if others else ''
            entries += f"""<div class="entry"><div class="line">{fmt(ev)}
            <small>Peso {num(e['peso'])}</small></div><p>{fmt(e['como'])}</p>
            {also}<details><summary>Texto do átomo</summary><p>{fmt(evid[ev]['texto'])}</p></details></div>"""
        directions.append(f'<button class="{rel}" data-direction="{rel}" '
                          f'aria-pressed="{str(rel=="apoia").lower()}">{label} · {len(h[rel])}</button>')
        groups.append(f'<div data-links="{rel}"{"" if rel=="apoia" else " hidden"}>{entries}</div>')
    trials = ''.join(prediction(p) for p in h['prediz'])
    links = fmt(' · '.join(h['concorrentes'] or []))
    if links:
        links = f'<h3>Concorrentes declaradas</h3>{links}'
    diag = ''
    if share:
        part = share[0]
        diag = f"""<a class="shared" href="/metodo.html#independencia">
          <span class="ring" style="--part:{part*100:.3f}%" aria-hidden="true"></span>
          <span><strong>{pct(part)}</strong> do apoio é compartilhado
          <small>Átomos ligados a outras hipóteses vivas</small></span>{icon('next')}</a>"""
    body = h['corpo']
    decision = re.search(r'\*\*Decisão\.\*\*\s*(.*?)(?:\n\n|$)', body, re.S)
    if decision:
        summary = f'<h3>Decisão da curadoria</h3><p>{fmt(decision[1])}</p>'
    else:
        # Em algumas fichas o caso a favor precede o registro da refutação.
        section = re.split(r'^## [^\n]*refutada[^\n]*\n', body, maxsplit=1, flags=re.M)[-1]
        summary = '<h3>Decisão da curadoria</h3>' + markdown_leve(section.split('\n## ')[0], 3)
    status = h['status'].capitalize()
    if decision and decision[1].startswith('Viva, ferida.'):
        status = 'Viva · ferida'
    reward = (f'Recompensa · {pct(h["fatia"])}' if h['fatia']
              else f'Posterior · {num(h["posterior"])}')
    return f"""<article class="dossier {h['status']}" data-sheet="{key}" hidden>
    <div class="wanted"><span aria-hidden="true">✦</span> Procurada <span aria-hidden="true">✦</span></div>
    <div class="portrait" style="background-image:url({cena(h)})">
    <strong class="stamp">{status}{'!' if h['status']=='refutada' else ''}</strong></div>
    <div class="line top"><strong class="code">{key}</strong>
    <strong class="reward">{icon("coin") if h['fatia'] else ""}{reward}</strong>
    <div class="push">{graph_link(key)}{button('Ampliar ficha','expand','data-expand')}</div></div>
    <h2>{esc(NOMES.get(key,key))}</h2><p>{fmt(h['enunciado'])}</p>
    <div class="switch tabs">{controls}</div>
    <section data-pane="geral">{diag}{summary}
    <div class="line tail"><button class="text" data-full>Curadoria completa {icon('arrow')}</button>
    <a href="/historico.html#{key}">{icon('history')} Trajetória</a></div></section>
    <section data-pane="elos" hidden><div class="directions">{''.join(directions)}</div>{''.join(groups)}</section>
    <section data-pane="testes" hidden>{trials}<a href="/previsoes.html#{key}-1">Ver no índice de previsões {icon('arrow')}</a></section>
    <section data-pane="ataques" hidden>{markdown_leve(h['redteam'],3)}</section>
    <section data-pane="integra" hidden><button class="text" data-back>Voltar ao resumo</button>
    <div class="metrics">Prior {num(h['prior'])} · Posterior {num(h['posterior'])}</div>
    {links}{markdown_leve(body,3)}</section>
    </article>"""


def ranking(hips, evid, shared, samples):
    ordered = sorted(hips, key=lambda h: (-h['fatia'], -h['posterior']))
    groups = [[h for h in ordered if h['fatia']],
              [h for h in ordered if not h['fatia'] and h['status'] != 'refutada'],
              [h for h in ordered if h['status'] == 'refutada']]
    switch = ''.join(f'<button data-group="{i}">{name} <span>{len(g)}</span></button>'
                     for i, (name, g) in enumerate(zip(('One Piece', 'Outros temas', 'Refutadas'), groups)))
    rows = ''
    for i, group in enumerate(groups):
        for h in group:
            k = h['id']
            rows += f"""<a class="rank grid" data-key="{k}" data-category="{i}" href="#{k}">
            <span class="position"></span><img src="{cena(h,'mini')}" class="mini" alt="">
            <span class="subject"><small>{k}</small><b>{esc(NOMES.get(k,k))}</b></span>
            <span class="track" title="{'Posterior individual' if i else 'Comprimento relativo à líder do recorte'}"><i></i></span><strong class="value">{pct(h['fatia'] or h['posterior'])}</strong>
            <span class="yes" aria-label="Apoios">{len(h['apoia'])}</span><span class="no" aria-label="Contradições">{len(h['contradiz'])}</span>{icon('next')}</a>"""
    choices = ''.join(f'<option value="{c}">Até o cap. {c}</option>' for c in reversed(samples))
    sheets = ''.join(dossier(h, evid, shared) for h in ordered)
    lead, alt = samples[max(samples)][0]['id'], samples[1100][0]['id']
    return f"""<section class="workspace home">
    <div class="heading"><h1>Quadro de procurados</h1><div class="switch groups">{switch}</div></div>
    <section class="box ranking">
    <div class="line"><h2 id="question">O que é o One Piece?</h2>
    <label class="cut">{icon('filter')}<select id="cut" aria-label="Corte de capítulos">{choices}</select>{icon('down')}</label></div>
    <div class="grid columns"><span>Hipótese</span><span id="measure">Recompensa · fatia</span><span>Apoiam</span><span>Contra</span></div>
    <div class="ranklist">{rows}</div>
    <div class="note">{icon('info')}<span id="assumption"></span><a href="/metodo.html#calculo">Método {icon('arrow')}</a></div></section>
    <section class="box sensitivity">
    <div class="line"><h2>{icon('chart')} Sensibilidade ao corte</h2><div class="legend"></div></div>
    <div class="plotarea"><div id="plot" role="img" aria-label="Fatia por corte de capítulos"></div>
    <div class="insight"><strong>Quem lidera?</strong>
    <p>Até o capítulo 1100, {fmt(alt)} fica em primeiro. Com a base completa, {fmt(lead)} lidera.</p>
    <button data-compare class="text">Comparar cortes {icon('arrow')}</button></div></div></section>
    {embedded('samples', samples)}</section>
    <aside class="inspector" aria-label="Ficha da hipótese">
    <div class="scroll">{sheets}</div></aside>
    <dialog id="reader" aria-label="Ficha ampliada"></dialog>
    <dialog id="comparison" aria-label="Comparação dos cortes"><div class="line"><h2>Fatia por corte de capítulos</h2>
    {button('Fechar','close','data-close')}</div>
    <p>Cada linha considera apenas elos até o capítulo indicado, com os pesos e hipóteses atuais.
    A fatia pressupõe que uma das alternativas seja a resposta.</p><div class="tablewrap"></div></dialog>"""


def select(name, label, options):
    opts = ''.join(f'<option value="{esc(k)}">{esc(v)}</option>' for k, v in options.items())
    return f'<select name="{name}" aria-label="{label}"><option value="">{label}</option>{opts}</select>'


GLYPHS = (
        "M1 7l3-5 3 5M2 8h4", "M1 2v4l3 2 3-2v-4l-3 2z",
        "M2 1v7M5 1v7M8 3v3", "M1 7l4-5 2 3-5 2 4 1",
        "M1 3q3 5 6 0M4 1v7m-2 0h4", "M1 2h6l-5 6m1-3h4",
        "M1 2l6 6M2 6l2 2 3-6h-2", "M1 4l3-3 3 3-3 2zM4 6v2")


def glyphs(key):
    """Selo decorativo estável por átomo. Não é uma transcrição."""
    seed = hashlib.sha256(key.encode()).digest()
    # Um só caminho por selo mantém a lista de átomos leve.
    parts = []
    for i, n in enumerate(seed[:16]):
        x, y = 10*(i%4)+1, 10*(i//4)+1
        glyph = re.sub(r'M(\d+) (\d+)', lambda m: f'M{x+int(m[1])} {y+int(m[2])}', GLYPHS[n%8])
        parts.append(glyph)
    return f'<svg class="glyphs" aria-hidden="true" viewBox="0 0 42 42"><path d="{"".join(parts)}"/></svg>'


def catalog(title, noun, items, filters='', placeholder='Buscar', searchable=True):
    rows, sheets = [], []
    for key, tag, label, content, criteria in items:
        attrs = ' '.join(f'data-{k}="{esc(v)}"' for k, v in criteria.items())
        rows.append(f"""<a class="item" data-key="{key}" href="#{key}" {attrs}>
        {glyphs(key) if key.startswith('EV-') else ''}<span><small>{esc(tag)}</small><b>{esc(label)}</b></span>{icon('next')}</a>""")
        sheets.append(f'<article class="sheet" data-sheet="{key}" hidden>{content}</article>')
    search = f"""<label class="searchbox">{icon('search')}<input type="search" name="q"
                placeholder="{placeholder}" aria-label="{placeholder}"></label>""" if searchable else ''
    scene = {'Poneglyphs':6, 'Log Pose':7, 'Diário de bordo':8, 'Checagem':10,
             'Histórico das rodadas':9, 'Método':10, 'Dados e API':8}[title]
    compass = ('<button class="action" id="next-due" hidden>Próxima aberta com prazo '
               + icon('next') + '</button>') if title == 'Log Pose' else ''
    art = f'<div class="panorama"><img src="/arte/cena-{scene}.webp" alt="">{compass}</div>'
    return f"""<section class="workspace catalog">
    <div class="heading"><h1>{title}</h1><div class="steps">
    <span id="position" aria-live="polite"></span>{button('Anterior (←)','next','data-step="-1"')}
    {button('Próximo (→)','next','data-step="1"')}</div></div>
    <div class="box paper scroll">{art}{'<nav id="timeline" aria-label="Marcos em ordem cronológica"></nav>' if title == 'Diário de bordo' else ''}{''.join(sheets)}
    <div id="empty" hidden><h2>Nenhum resultado</h2><button class="action" data-reset>Limpar filtros</button></div></div>
    </section><aside class="directory" aria-label="{noun.capitalize()}">
    <form id="filters"><div class="line"><h2>{noun.capitalize()}</h2>
    <button class="text push" type="button" data-reset hidden>Limpar filtros</button><span role="status" id="count"></span></div>
    {search}<div class="filters">{filters}</div></form>
    <div class="items">{''.join(rows)}</div></aside>"""


def evidence(evid):
    items = []
    themes = sorted({t for e in evid.values() for t in e['temas']}, key=str.casefold)
    filters = (select('conf', 'Confiabilidade', ROTULO_CONF) + select('tema', 'Todos os temas', {t:t for t in themes})
               + select('tipo', 'Todos os tipos', ROTULO_TIPO) +
               '<label><input type="checkbox" name="orfaos" value="1"> Sem elos</label>')
    for key, e in reversed(evid.items()):
        conf, kind = e['confiabilidade'], e['tipo']
        cited = ''
        for rel in e['citado_por']:
            h, r = rel['hipotese'], rel['relacao']
            cited += f"""<div class="entry"><div class="line"><span class="{r}">{r.capitalize()}</span>
            <a href="/#{h}">{h} · {esc(NOMES.get(h,h))} {icon('arrow')}</a>
            <small>Peso {num(rel['peso'])}</small></div><p>{fmt(rel['justificativa'])}</p></div>"""
        tags = ' · '.join(esc(t) for t in e['temas'])
        actors = ' · '.join(esc(t) for t in e.get('atores', []))
        state = {'canonico':'legível', 'ambiguo':'desgastada', 'sbs':'SBS',
                 'traducao_disputada':'tradução disputada'}[conf]
        top = f'{key} · {e["fonte"]}'
        context = '<h3>Contexto</h3>' + markdown_leve(e['contexto'], 3) if e['contexto'] else ''
        content = f"""<div class="line">{glyphs(key)}<strong class="code">{key}</strong><strong>{esc(e['fonte'])}</strong>
        <span class="push">{graph_link(key)}</span></div>
        <div class="translation"><strong>Tradução da pedra · {state}</strong>
        <p class="lede {kind}">{fmt(e['texto'])}</p></div><div class="line metadata">
        <span>{ROTULO_CONF[conf].capitalize() if conf!='sbs' else 'SBS'} · {ROTULO_TIPO[kind]}</span>
        <a href="{esc(e['fonte_url'])}" target="_blank" rel="noopener">Verificar fonte {icon('external')}</a></div>
        {context}<div class="facts"><div><b>Temas</b> {tags or '—'}</div><div><b>Atores</b> {actors or '—'}</div></div>
        <h3>Hipóteses vinculadas · {len(e['citado_por'])}</h3>{cited or '<p>Nenhuma hipótese cita este átomo.</p>'}"""
        items.append((key, top, e['texto'], content,
                      dict(conf=conf, tipo=kind, tema='|'.join(e['temas']), orfaos='0' if cited else '1')))
    # Primeiro os átomos com elos, em ordem decrescente de ID dentro de cada grupo.
    items.sort(key=lambda item: item[4]['orfaos'])
    return catalog('Poneglyphs', 'átomos de evidência', items, filters, 'Buscar por texto, capítulo, ator ou ID')


def sources(keys, evid):
    return ''.join(f'<div class="entry">{fmt(key)} · {esc(evid[key]["fonte"])}'
                   f'<p>{fmt(evid[key]["texto"])}</p></div>' for key in keys)


def chronicles(evid, check=False):
    data, body = ler(RAIZ / 'data' / ('checagem.md' if check else 'cronologia.md'))
    labels = {'canonica':'Canônica', 'ambigua':'Ambígua', 'disputada':'Tradução disputada'}
    note = '<p>Datas ambíguas incluem estimativas e leituras de painel. Uma data disputada depende da tradução.</p>'
    entries = sorted(data.get('marcos', []), key=lambda e:e['ordem'])
    if check:
        labels = {'confirmada':'Confirmada', 'parcial':'Parcial', 'sem_atomo':'Sem átomo', 'contradita':'Contradita'}
        entries = data['itens']
        src = data['fonte']
        note = (f'<p>Pauta de <a href="{esc(src["url"])}">{esc(src["titulo"])}</a>, '
                f'{esc(src["canal"])}, {esc(src["quando"])}.</p><p>{fmt(data["nota"])}</p>')
    counts = {k: sum(e['veredito' if check else 'certeza'] == k for e in entries) for k in labels}
    options = {k: f'{label} ({counts[k]})' for k, label in labels.items()}
    items = []
    for i, e in enumerate(entries, 1):
        category = e['veredito' if check else 'certeza']
        label = labels[category]
        tag = label if check else e['quando']
        title = e['afirmacao' if check else 'titulo']
        refs = sources(e.get('ev') or [], evid)
        if check:
            tag_html = f'<strong class="verdict {category}">{esc(tag)}</strong>'
        else:
            tag_html = f'<strong>{esc(tag)}</strong>'
        content = f"""<div class="line"><strong class="code">{i:02}</strong>
        {tag_html}<small>{'' if check else label}</small></div>
        <h2>{esc(title)}</h2><p>{fmt(e['texto'])}</p><h3>Base da leitura</h3>
        {refs or '<p>Sem átomo citado.</p>'}
        <details><summary>Sobre a {'checagem' if check else 'cronologia'}</summary>{note}{markdown_leve(body,3)}</details>"""
        items.append((f'item-{i}', f'{i:02} · {tag}', title, content, {'filtro':category}))
    return catalog('Checagem' if check else 'Diário de bordo', 'afirmações' if check else 'marcos',
                   items, select('filtro', 'Todos os vereditos' if check else 'Todas as certezas', options))


def deadline(text):
    # Só extrai janelas de teste escritas na previsão. Nenhuma data estimada.
    for phrase, label in [('fim do arco de Elbaf', 'Fim do arco de Elbaf'),
                          ('Antes de se resolver o destino', 'Antes do desfecho do sequestro'),
                          ('mesmo capítulo da chegada', 'Capítulo da chegada'),
                          ('mesmo arco da chegada', 'Arco da chegada'),
                          ('No arco da próxima chegada', 'Arco da próxima chegada'),
                          ('mesmo arco em que for encontrado', 'Arco do achado'),
                          ('fim da saga', 'Fim da saga'), ('fim da obra', 'Fim da obra')]:
        if phrase in text:
            return label
    return ''


def predictions(hips):
    items = []
    for h in hips:
        key = h['id']
        for i, p in enumerate(h['prediz'], 1):
            due = deadline(p['texto'])
            state = 'refutada' if h['status']=='refutada' else p['status']
            tag = due or 'Sem prazo explícito'
            window = 'Prazo · ' + due if due else tag
            content = f"""<div class="line"><strong class="code">{key}</strong><strong>{esc(window)}</strong>
            <span class="status {esc(state)}">{esc(p['status'].capitalize())}</span></div>
            <p class="lede">{fmt(p['texto'])}</p>{fmt(p.get('resolvida_por',''))}
            <h3>{esc(NOMES.get(key,key))} · hipótese {h['status']}</h3><p>{fmt(h['enunciado'])}</p>
            <a href="/#{key}">Abrir ficha {icon('arrow')}</a>
            {markdown_leve(h['corpo'].split('## Histórico')[0],3)}"""
            items.append((f'{key}-{i}', f'{key} · {tag}', p['texto'], content,
                          dict(estado=state, prazo='sim' if due else 'nao')))
    items.sort(key=lambda item: (item[4]['estado'], item[4]['prazo']!='sim', 'Elbaf' not in item[1]))
    filters = select('estado', 'Estado do teste', {'aberta':'Abertas de vivas', 'falhada':'Falhadas de vivas',
                                                    'refutada':'De refutadas'})
    filters += select('prazo', 'Todos os prazos', {'sim':'Com prazo', 'nao':'Sem prazo explícito'})
    return catalog('Log Pose', 'previsões', items, filters, 'Buscar por enunciado ou ID da hipótese')


def table(head, rows):
    return ('<div class="tablewrap"><table><thead><tr>' + ''.join(f'<th>{v}</th>' for v in head) +
            '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td data-label="{esc(k)}">{v}</td>' for k,v in zip(head,row))
                                             + '</tr>' for row in rows) + '</tbody></table></div>')


def history(hips, repo):
    # As versões publicadas mantêm os pesos e as regras da respectiva rodada.
    snapshots = []
    filename = 'web/dados/hipoteses.json'
    for commit in git('log', '--reverse', '--format=%H', '--', filename).splitlines():
        raw = git('show', f'{commit}:{filename}')
        if not raw:
            continue
        data = json.loads(raw)
        order = [h['id'] for h in sorted(data, key=lambda x:-x['fatia']) if h['fatia']]
        snapshots.append((commit, {h['id']: (h, order.index(h['id'])+1 if h['id'] in order else None)
                                   for h in data}))
    items = []
    for h in hips:
        key = h['id']
        rows = []
        for n, (commit, snap) in enumerate(snapshots, 1):
            if key not in snap:
                continue
            past, pos = snap[key]
            value = past['posterior']
            meter = f'<span class="meter"><i style="width:{value*100}%"></i></span>'
            rows.append([f'<a href="#{commit}">Versão {n} · {commit[:7]}</a>', past['status'],
                         f'{pos}º' if pos else '—', pct(past['fatia']) if pos else '—', meter+num(value)])
        timeline = table(['Publicação', 'Estado', 'Posição', 'Fatia', 'Posterior'], rows) if rows else (
            '<p>Sem versões publicadas neste histórico local.</p>')
        title = NOMES.get(key,key)
        content = f"""<div class="line">{fmt(key)} · {h['status']}</div><h2>{esc(title)}</h2>
        <p>{fmt(h['enunciado'])}</p>{timeline}
        <p>Versões do arquivo de hipóteses em ordem de publicação. Cada versão conserva o cálculo daquele momento.
        Apenas as alternativas sobre o One Piece disputam posições.</p>"""
        items.append((key, f'{key} · {h["status"]}', title, content, {'tipo':'trajetoria'}))
    for line in git('log','--format=%H%x09%cs%x09%s').splitlines():
        commit, date, title = line.split('\t', 2)
        body = git('log','-1','--format=%b',commit)
        body = re.sub('^Co-Authored.*$', '', body, flags=re.M|re.I)
        tag = f'{"/".join(reversed(date.split("-")))} · {commit[:7]}'
        content = f"""<small>{tag}</small><h2>{esc(title)}</h2>{markdown_leve(body,3)}
        <a href="{repo}/commit/{commit}">Mudanças no GitHub {icon('external')}</a>"""
        items.append((commit,tag,title,content,{'tipo':'commit'}))
    leader = max(hips, key=lambda h: h['fatia'])['id']
    items.sort(key=lambda x: x[0] != leader)
    return catalog('Histórico das rodadas', 'registro', items, select('tipo', 'Todo o histórico',
                   {'trajetoria':'Trajetórias por hipótese', 'commit':'Rodadas e outros commits'}))


def guide(title, entries):
    items = [(k, f'Seção {n:02}', label, f'<h2>{label}</h2>{body}', {})
             for n,(k,label,body) in enumerate(entries,1)]
    return catalog(title, 'sumário', items, searchable=False)


def method(shared, meta):
    rows = [[fmt(key), pct(frac), num(round(own,2)), num(round(balance,2))]
            for key,(frac,own,balance) in sorted(shared.items(),key=lambda item:-item[1][2])]
    return guide('Método', [
        ('calculo','Como ler o ranking',f"""
        <p class="lede">A fatia só faz sentido se a resposta estiver entre as alternativas listadas.
        Se todas estiverem erradas, o cálculo ainda distribuirá 100% entre elas.</p>
        <p>No quadro de procurados, a recompensa é a fatia de cada hipótese. O carimbo reproduz o estado e,
        quando indicada na decisão do curador, a avaliação de que a hipótese saiu ferida do ataque.
        A aba Caçador reúne os relatórios de red team.</p>
        <h3>Da probabilidade inicial à fatia</h3>
        <p>O curador escolhe a probabilidade inicial (prior). Cada elo de apoio soma pontos ao logaritmo da razão
        de chances e cada contradição subtrai. A força do elo é o peso atribuído pelo curador multiplicado
        por 1,6 e ajustado pela confiabilidade, pela camada narrativa e pelo compartilhamento.</p>
        <p>O saldo de cada fonte é limitado a ±{num(score.TETO_POR_FONTE)}. Para cada arco,
        o limite é {num(score.TETO_ARCO_BASE)} vezes a raiz quadrada do número de fontes distintas.
        Depois da conversão de volta para probabilidade, cada previsão falhada corta o resultado pela metade.</p>
        <p>Esse resultado é o posterior. A fatia divide o posterior pela soma dos posteriores das alternativas
        sobre o One Piece ainda na disputa. Hipóteses de outros temas podem coexistir e ficam fora dessa divisão.</p>
        <a href="{meta['repositorio']}/blob/main/tools/score.py">Consultar o cálculo {icon('external')}</a>"""),
        ('independencia','Apoio compartilhado',f"""
        <p>O diagnóstico conta o apoio bruto de átomos ligados a outra hipótese viva, inclusive em outro tema
        ou com sinal oposto. Usa peso e confiabilidade antes dos ajustes por tipo, divisão e tetos.
        O saldo exclusivo subtrai as contradições exclusivas do apoio exclusivo.</p>
        {table(['Hipótese','Compartilhado','Apoio exclusivo','Saldo exclusivo'], rows)}
        <p>No ranking, o desconto é mais restrito. Divide-se a contribuição pelo número de hipóteses vivas
        do mesmo escopo que usam o átomo no mesmo sentido. A independência dos elos segue aproximada.</p>"""),
        ('cortes','Sensibilidade e limites',"""
        <p>O seletor do ranking retira os elos posteriores ao capítulo escolhido e recalcula as fatias.
        Mantém as hipóteses e os pesos atuais e exclui alternativas sem apoio no recorte.
        A ficha continua mostrando a base completa.</p>
        <p>Para consultar o que o projeto publicou em cada versão, veja o <a href="/historico.html">histórico</a>.</p>
        <h3>Testes da rodada do capítulo 1201</h3>
        <p>Em 2.000 sorteios que variam os pesos em até 0,15 e os prioris em até 0,05,
        <a href="/#H-05">H-05</a> lidera em 98,1% dos casos. Retirar um único átomo por vez preserva a liderança.
        Com o corte no capítulo 1100, <a href="/#H-04">H-04</a> passa à frente.</p>
        <p>Rode <code>make sensibilidade</code> para reproduzir os testes. Eles medem a estabilidade
        das escolhas de cálculo. Nenhum verifica se o conjunto de alternativas é completo.</p>"""),
        ('processo','Da fonte à curadoria',"""
        <h3>Extração e vínculo</h3><p>Agentes de modelos de linguagem redigem o arquivo.
        Cada átomo registra uma afirmação verificável, com fonte e confiabilidade. A memória do modelo
        não vale como fonte. O vinculador justifica por escrito como o átomo apoia ou contradiz cada hipótese.</p>
        <h3>Previsão e red team</h3><p>Uma hipótese precisa arriscar uma previsão que possa falhar.
        Um agente recebe o enunciado, as previsões e a base de evidências, sem os argumentos a favor.
        O ataque fica disponível na ficha, junto da curadoria.</p>
        <h3>Validação e decisão</h3><p>O validador determinístico verifica referências, campos e similaridade
        de citações. O curador registra o motivo de cada mudança de avaliação. O Git conserva as decisões.</p>"""),
        ('fontes','Fontes e atribuições',f"""
        <p>As cenas dos cartazes são símbolos editoriais originais. Nenhuma delas é usada como evidência.</p>
        <p>As pedras representam átomos de evidência. “Legível” indica o nível canônico e
        “desgastada” indica ambiguidade. A fonte, a confiabilidade e o tipo aparecem junto à paráfrase.
        Os desenhos e glifos são ilustrativos.</p>
        <p>São aceitos resumos da wiki, SBS, databooks, entrevistas publicadas e anotações de leitura de cópias legais.
        Uma paráfrase pode mudar de sentido com a tradução. Cada átomo permite conferir sua origem.</p>
        {table(['Confiabilidade','Fator'],[[ROTULO_CONF[k],num(v)] for k,v in score.PESO_CONF.items()])}
        <p>Histórias de capa recebem um fator adicional de {num(score.PESO_TIPO['capa'])} pela camada narrativa.</p>
        <p>Paráfrases de <a href="https://onepiece.fandom.com/">One Piece Wiki</a> sob
        <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>, com análises de tradução de
        <a href="https://thelibraryofohara.com/">The Library of Ohara</a>. Atribuições individuais em cada átomo.
        Os dados mantêm a licença CC BY-SA 3.0. Código MIT.</p>
        <p>One Piece é obra de Eiichiro Oda, publicada pela Shueisha. Projeto independente de fã, sem vínculo
        com os titulares. Nenhum scan ou scanlation é usado.</p>""")])


def downloads(meta):
    files = {
        'tudo.json':'Base completa com metadados', 'meta.json':'Metadados e vocabulário',
        'evidencias.json':'Átomos e hipóteses que os citam', 'hipoteses.json':'Dossiês completos',
        'evidencias.ndjson':'Um átomo por linha', 'evidencias.csv':'Planilha de átomos',
        'hipoteses.csv':'Planilha de hipóteses', 'elos.csv':'Pesos e justificativas',
        'seculo-perdido.md':'Arquivo em Markdown', 'grafo.json':'Nós e relações tipadas'}
    rows = []
    for name, label in files.items():
        route = name if name=='grafo.json' else 'dados/'+name
        rows.append([f'<a href="/{route}" download>{name} {icon("download")}</a>', label,
                     f'{(SAIDA/route).stat().st_size/1024:.0f} KB'])
    return guide('Dados e API', [
        ('arquivos','Arquivos abertos',f"""
        <a class="action solid" href="/dados/seculo-perdido.zip" download>{icon('download')} Baixar tudo em ZIP</a>
        {table(['Arquivo','Conteúdo','Tamanho'],rows)}
        <p>Consultas por HTTP GET sem chave. Dados sob CC BY-SA 3.0. Mantenha a atribuição e a mesma licença
        nas adaptações. <a href="/metodo.html#fontes">Ver fontes</a></p>"""),
        ('mcp','Servidor MCP',f"""
        <p>Com Python 3, baixe o <a download href="/mcp/servidor.py">servidor</a> e ajuste o caminho
        na configuração do seu cliente MCP. No Claude Code, use <code>~/.claude.json</code>.</p>
        <pre>curl -O {meta['site']}/mcp/servidor.py</pre>
        <pre>{{
  "mcpServers": {{
    "seculo-perdido": {{
      "command": "python3",
      "args": ["/caminho/servidor.py", "--remoto"]
    }}
  }}
}}</pre>
        <h3>Modo local</h3><pre>git clone {meta['repositorio']}
cd seculo-perdido
pip install pyyaml</pre><p>Use o caminho do arquivo <code>mcp/servidor.py</code> do repositório e remova
        <code>--remoto</code> para consultar a pasta de dados local.</p>"""),
        ('ferramentas','Ferramentas e skill',"""
        <p>O servidor oferece seis consultas.</p>
        <ul><li>estado_do_arquivo — ranking, cobertura e órfãos</li><li>buscar_evidencia — busca por texto,
        capítulo, tema ou confiabilidade</li><li>obter_evidencia — átomo e vínculos</li>
        <li>listar_hipoteses — pontuação e elos</li><li>obter_hipotese — dossiê e ataques</li>
        <li>comparar_hipoteses — base comum e divergências</li></ul>
        <p>A skill orienta o assistente a citar os IDs, respeitar o limite de spoilers e explicitar as premissas do ranking.</p>
        <a class="action" href="/mcp/SKILL.md" download>Baixar SKILL.md</a>""")])


def graph():
    # Mesma origem do endpoint público. A primeira carta abre sem uma segunda requisição.
    data = json.loads((SAIDA/'grafo.json').read_text(encoding='utf-8'))
    return f"""{embedded('route-data', data)}<section class="workspace network"><div class="heading"><h1>Carta da Grand Line</h1>
    <div class="switch" id="g-mode" role="group" aria-label="Modo do grafo"><button type="button" data-mode="rotas" aria-pressed="true">Rotas</button><button type="button" data-mode="mapa" aria-pressed="false">Mapa inteiro</button></div>
    <div class="steps">{button('Diminuir','minus','id="less"')}{button('Ajustar','expand','id="fit"')}
    {button('Aumentar','plus','id="more"')}</div></div>
    <div class="box map"><div id="relations"></div><div id="canvas"></div>
    <div class="line chart-steps"><div class="note" id="g-total" role="status"></div>
    <div class="steps">{button('Rotas anteriores','next','id="prev-routes"')}<span id="route-page"></span>
    {button('Próximas rotas','next','id="next-routes"')}</div></div></div></section>
    <aside class="directory"><h2>Rotas do grafo</h2><label class="searchbox">{icon('search')}<input id="g-search" type="search"
    placeholder="Localizar nó, tema ou ator" aria-label="Localizar nó, tema ou ator"></label>
    <div class="items" id="nodes"></div></aside>"""


def versioned():
    assets = {}
    for name in ('estilo.css', 'app.js', 'grafo.js'):
        p = SAIDA / name
        code = p.read_bytes()
        digest = hashlib.sha256(code).hexdigest()[:8]
        for old in SAIDA.glob(f'{p.stem}.*{p.suffix}'):
            if re.fullmatch(r'[a-f0-9]{8}', old.stem.removeprefix(p.stem + '.')):
                old.unlink()
        assets[name] = f'{p.stem}.{digest}{p.suffix}'
        (SAIDA / assets[name]).write_bytes(code)
    return assets


def main():
    data = json.loads((SAIDA / 'dados/tudo.json').read_text(encoding='utf-8'))
    meta, hips = data['meta'], data['hipoteses']
    evid = {e['id']:e for e in data['evidencias']}
    shared = shares(hips, evid)
    samples = cuts(hips, evid, meta['capitulo_mais_recente'])
    pages = {
        'index': ranking(hips, evid, shared, samples),
        'evidencias': evidence(evid), 'previsoes': predictions(hips),
        'cronologia': chronicles(evid), 'checagem': chronicles(evid, True),
        'historico': history(hips, meta['repositorio']), 'metodo': method(shared, meta),
        'dados': downloads(meta), 'grafo': graph(),
    }
    search = [[path(k), 'Página', v[0]] for k,v in NAV.items()]
    search += [['/#'+h['id'], h['id'], h['enunciado'], NOMES.get(h['id'],'')] for h in hips]
    assets = versioned()
    for key, content in pages.items():
        (SAIDA / f'{key}.html').write_text(page(key, content, meta, assets, search), encoding='utf-8')
    (SAIDA / 'mcp').mkdir(exist_ok=True)
    shutil.copy2(RAIZ/'mcp/servidor.py', SAIDA/'mcp/servidor.py')
    shutil.copy2(RAIZ/'skill/seculo-perdido/SKILL.md', SAIDA/'mcp/SKILL.md')
    site = meta['site']
    (SAIDA/'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {site}/sitemap.xml\n')
    date = meta['gerado_em'][:10]
    urls = ''.join(f'<url><loc>{site}/{k if k!="index" else ""}</loc><lastmod>{date}</lastmod></url>' for k in NAV)
    (SAIDA/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + '</urlset>')
    print(f'{len(pages)} páginas · {len(evid)} átomos · {len(hips)} hipóteses')


if __name__ == '__main__':
    main()
