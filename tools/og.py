#!/usr/bin/env python3
"""Marca de navegação e cartão estático de compartilhamento."""
import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"


def leme():
    spokes = ''.join(f'<path transform="rotate({a} 32 32)" d="M30 30V12l-2-4 1-5h6l1 5-2 4v18Z"/>'
                     for a in range(0, 360, 45))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
    <g fill="#ffbe3b" stroke="#29190d" stroke-width="1.8" stroke-linejoin="round">
    {spokes}<circle cx="32" cy="32" r="23" fill="#f49524"/>
    <circle cx="32" cy="32" r="20" fill="#ffe08a" stroke="#783815"/>
    <circle cx="32" cy="32" r="16" fill="#1375a6"/>
    <path d="M18 31q6-4 14 1t14-2a14 14 0 1 1-28 1" fill="#fffbdb" stroke="none"/>
    <path d="M19 33q6-4 14 1t12-1" fill="none" stroke="#1375a6"/>
    <path d="M21 44l7-16 15-9-7 17Z" fill="#fff3be"/>
    <path d="M28 28l15-9-7 17Z" fill="#ee3b23"/>
    <circle cx="32" cy="32" r="3"/></g></svg>"""


def uri(nome, mime):
    dados = base64.b64encode((WEB / nome).read_bytes()).decode()
    return f"data:{mime};base64,{dados}"


def main():
    (WEB / 'favicon.svg').write_text(leme(), encoding='utf-8')
    chromium = shutil.which('chromium') or shutil.which('google-chrome')
    if not chromium:
        if not (WEB / 'og.png').exists():
            raise SystemExit("Chromium necessário para criar og.png")
        print("Sem Chromium, mantido o cartão estático versionado.")
        return
    with tempfile.TemporaryDirectory() as pasta:
        pagina = Path(pasta) / 'og.html'
        pagina.write_text(f"""<!doctype html><meta charset="utf-8"><style>
        @font-face {{font-family:Figtree;src:url({uri('fontes/figtree.ttf', 'font/ttf')})}}
        body {{margin:0;background:#123456 url({uri('arte/conves.webp','image/webp')}) center/cover;
              color:#2e1b10;font:32px Figtree;text-align:center;display:grid;place-items:center;height:100vh}}
        main {{background:url({uri('arte/papel.webp','image/webp')}) center/cover;padding:26px 55px 38px;
              outline:6px double #4b2f1c;outline-offset:-16px;border:4px solid #22150b;
              transform:rotate(-3deg);box-shadow:3px 8px 0 #1b110aca}}
        div {{font-size:88px;font-weight:940;letter-spacing:-3px;line-height:1}}
        span {{font-weight:750;font-size:36px;letter-spacing:5px;color:#a52615}}
        svg {{width:93px;vertical-align:middle;margin:0 28px}}
        p {{margin:14px 0 0;font-weight:620}}
        </style><main><span>✦ ✦ ✦</span>{leme()}<span>✦ ✦ ✦</span>
        <div>SÉCULO PERDIDO</div><p>Hipóteses e evidências sobre One Piece</p></main>""")
        subprocess.run([chromium, '--headless', '--no-sandbox', '--disable-gpu',
                        '--hide-scrollbars', '--window-size=1200,630',
                        f'--user-data-dir={pasta}/perfil', f'--screenshot={WEB}/og.png',
                        pagina.as_uri()], check=True, capture_output=True, timeout=30)


if __name__ == '__main__':
    main()
