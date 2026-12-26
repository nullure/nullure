#!/usr/bin/env python3
"""Build the dossier profile assets. Fetches live stats, renders HTML -> PNG via headless Chrome.

Adapted from github.com/rjdotdev/rjdotdev/_src/build.py (see README.md attribution).
"""
import json, re, os, subprocess, hashlib, math, datetime, urllib.request, base64, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
import sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
SRC, OUT, RENDER = ROOT/'_src', ROOT/'assets', ROOT/'_src'/'render'
RENDER.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)
CACHED = '--cached' in sys.argv
UA = {'User-Agent': 'nullure-profile-build'}
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode()

# ---------- live data ----------
USER, HANDLE = 'nullure', 'nullure'
if CACHED:
    stats = json.loads((OUT/'stats.json').read_text())
    days = json.loads((OUT/'contrib.json').read_text())
    total, active, best, streak, uptime, stamp = (stats[k] for k in ('total','active','best','streak','uptime','stamp'))
    user = {'public_repos': stats['repos'], 'followers': stats['followers'], 'following': stats['following']}
    best_label = datetime.date.fromisoformat(best['date']).strftime('%d %b').upper()
else:
    user = json.loads(get(f'https://api.github.com/users/{USER}'))
    html = get(f'https://github.com/users/{USER}/contributions')
    cells = {}
    for m in re.finditer(r'data-date="([\d-]+)" id="contribution-day-component-(\d+)-(\d+)" data-level="(\d)"', html):
        cells[(int(m[2]), int(m[3]))] = dict(date=m[1], row=int(m[2]), col=int(m[3]), level=int(m[4]), count=0)
    for m in re.finditer(r'for="contribution-day-component-(\d+)-(\d+)"[^>]*>([^<]*)', html):
        n = re.match(r'(\d+) contribution', m[3]); k = (int(m[1]), int(m[2]))
        if n and k in cells: cells[k]['count'] = int(n[1])
    days = sorted(cells.values(), key=lambda x: x['date'])
    json.dump(days, open(OUT/'contrib.json', 'w'), indent=0)
    total = sum(d['count'] for d in days); active = sum(1 for d in days if d['count'])
    best = max(days, key=lambda d: d['count'])
    streak = run = 0
    for d in days:
        run = run + 1 if d['count'] else 0; streak = max(streak, run)
    repos = {}
    for full in ['CaviraOSS/LongMemory', 'CaviraOSS/Akashic', 'CaviraOSS/SecuPrompt']:
        repos[full] = json.loads(get(f'https://api.github.com/repos/{full}'))
    created = datetime.date.fromisoformat(user['created_at'][:10]); today = datetime.date.today()
    months = (today.year - created.year) * 12 + today.month - created.month - (today.day < created.day)
    uptime = f"{months//12}Y {months%12}M"
    stamp = today.strftime('%Y%m%d')
    best_label = datetime.date.fromisoformat(best['date']).strftime('%d %b').upper()
    stats = dict(total=total, active=active, best=best, streak=streak, repos=user['public_repos'],
                 following=user['following'], followers=user['followers'], uptime=uptime, stamp=stamp,
                 stars={k: v['stargazers_count'] for k, v in repos.items()})
    json.dump(stats, open(OUT/'stats.json', 'w'), indent=1, default=str)
    print(stats)

def kfmt(n): return f"{n/1000:.1f}k".replace('.0k', 'k') if n >= 1000 else str(n)

SVG_ONLY = '--svg-only' in sys.argv
# ---------- avatar ----------
av = b'' if SVG_ONLY or CACHED else urllib.request.urlopen(urllib.request.Request(f'https://github.com/{USER}.png?size=240', headers=UA), timeout=30).read()
if not SVG_ONLY and not CACHED: open(OUT/'avatar.png', 'wb').write(av)

def b64(p): return 'data:image/png;base64,' + base64.b64encode(open(p, 'rb').read()).decode()
AVATAR = b64(OUT/'avatar.png')

def plate(path, mode, fade=False):
    """Tint the existing Napoleon halftone in the same restrained ink palette as the panels."""
    import io
    import numpy as np
    from PIL import Image
    pixels = np.array(Image.open(path).convert('RGBA'), dtype=float)
    luma = pixels[:,:,:3].mean(axis=2) / 255
    tone = np.clip((luma - .18) / .73, 0, 1) ** 1.20
    low, high = ((12,22,35),(230,241,249)) if mode == 'dark' else ((30,57,83),(80,117,151))
    pixels[:,:,:3] = np.array(low) + tone[:,:,None] * (np.array(high)-np.array(low))
    if mode == 'light':
        pixels[:,:,3] *= tone
    if fade:
        y = np.linspace(0, 1, pixels.shape[0])
        pixels[:,:,3] *= (1 - np.clip((y - .65) / .35, 0, 1)**1.6)[:,None]
    buf = io.BytesIO()
    Image.fromarray(np.clip(pixels, 0, 255).astype('uint8')).save(buf, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()

# ---------- palette ----------
NAVY, NAVY2, CREAM, TAN, BROWN, RUST, SLATE = '#1a2536', '#233547', '#e8edf2', '#9cbee5', '#527596', '#4c86af', '#8b969f'
STRIP = ['#3a4652', '#9cbee5', '#8db6d9', '#e8edf2', '#a7b0b9', '#679ac2', '#4c86af', '#b2d0eb', '#6b7d88', '#a0c7e9', '#6188ad', '#c4cfd8']

def barcode(seed, w, h, color):
    hx = hashlib.sha256(seed.encode()).digest() * 12; x = 0; i = 0; bars = []
    while x < w:
        bw = 1 + hx[i] % 3; gap = 1 + hx[i+1] % 3
        if x + bw > w: break
        bars.append(f'<rect x="{x}" y="0" width="{bw}" height="{h}" fill="{color}"/>'); x += bw + gap; i += 2
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(bars)}</svg>'
def wavy(w, h, color, period=10):
    pts = ' '.join(f'{x},{h/2 + (h/2-1)*math.sin(x/period*2*math.pi):.2f}' for x in range(0, w+1))
    return f'<svg width="{w}" height="{h}"><polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.4"/></svg>'
def signal(w, h, color):
    pts = []
    for x in range(w + 1):
        t = x / w; f = 1.5 + 9 * t * t; a = (h/2 - 1) * (0.35 + 0.65 * t)
        pts.append(f'{x},{h/2 + a*math.sin(x * f / w * 2 * math.pi * 3):.2f}')
    return f'<svg width="{w}" height="{h}"><polyline points="{" ".join(pts)}" fill="none" stroke="{color}" stroke-width="1.5"/></svg>'
def strip(w, h):
    seg = w / len(STRIP)
    return f'<svg width="{w}" height="{h}">' + ''.join(f'<rect x="{i*seg:.2f}" y="0" width="{seg+0.5:.2f}" height="{h}" fill="{c}"/>' for i, c in enumerate(STRIP)) + f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" fill="none" stroke="{CREAM}" stroke-opacity=".5"/></svg>'

BASE_CSS = f"""
@font-face{{font-family:S;src:local('Source Serif Pro Semibold'),local('SourceSerifPro-Semibold');font-weight:600}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{background:transparent;-webkit-font-smoothing:antialiased}}
body{{font-family:'IBM Plex Mono',monospace;color:{CREAM}}}
.serif{{font-family:'Source Serif Pro',serif}}
.mono{{font-family:'IBM Plex Mono',monospace}}
.frame{{position:relative;overflow:hidden}}
.lbl{{font-size:10px;letter-spacing:.28em;text-transform:uppercase;color:{TAN}}}
.row{{display:flex;align-items:baseline;gap:10px;font-size:12px;letter-spacing:.1em;text-transform:uppercase;line-height:21px}}
.row .k{{color:{CREAM};font-weight:600;white-space:nowrap}}
.row .lead{{flex:1;border-bottom:1px solid rgba(232,237,242,.30);transform:translateY(-4px)}}
.row .v{{color:{CREAM};text-transform:none;letter-spacing:.04em;white-space:nowrap}}
"""

def page(body, w, h, mode):
    css = BASE_CSS
    if mode == 'light':
        for old, new in [('#e8edf2','#243d59'), ('#9cbee5','#2b5d91'), ('232,237,242','36,61,89'), ('156,190,229','43,93,145')]:
            css, body = css.replace(old,new), body.replace(old,new)
    return f"<!doctype html><html><head><meta charset=utf-8><style>{css}</style></head><body class='{mode}' style='width:{w}px;height:{h}px'>{body}</body></html>"

def hero(mode):
    W, H = 900, 520
    rows = [('Name', 'Morven'), ('Handle', 'github.com/nullure'), ('Signal', 'cavira.app/people/nullure'), ('Focus', 'AI · OSINT · Cybersecurity')]
    rows_html = ''.join(f"<div class='row'><span class='k'>{k}</span><span class='lead'></span><span class='v'>{v}</span></div>" for k, v in rows)
    return page(f"""
<div class='frame' style='width:{W}px;height:{H}px'>
  <div class='serif' style='position:absolute;left:150px;top:96px;font-family:"Noto Serif CJK JP","Noto Sans CJK JP",serif;font-weight:600;font-size:400px;line-height:1;color:rgba(156,190,229,.13)'>動</div>
  <img src='{BUST}' style='position:absolute;right:6px;top:8px;height:{H-8}px'>
  <div style='position:absolute;right:20px;top:228px;width:420px;height:7px;background:linear-gradient(90deg,rgba(232,237,242,0),rgba(232,237,242,.55) 40%,rgba(232,237,242,.15) 80%,rgba(232,237,242,0));mix-blend-mode:screen'></div>
  <div style='position:absolute;right:20px;top:238px;width:300px;height:2px;background:linear-gradient(90deg,rgba(232,237,242,0),rgba(232,237,242,.4),rgba(232,237,242,0))'></div>
  <div class='lbl' style='position:absolute;left:24px;top:40px;bottom:40px;writing-mode:vertical-rl;transform:rotate(180deg);text-align:center;white-space:nowrap;letter-spacing:.2em;font-size:9px;color:rgba(232,237,242,.55)'>Morven &nbsp;·&nbsp; build {stamp[:4]}.{stamp[4:6]} &nbsp;·&nbsp; AI · OSINT · CyberSecurity</div>
  <div class='lbl' style='position:absolute;left:62px;top:18px'>· profile dossier</div>

  <div class='serif' style='position:absolute;left:60px;top:150px;font-weight:700;font-size:58px;line-height:1;color:{TAN};letter-spacing:-1px'>nullure</div>
  <div class='mono' style='position:absolute;left:62px;top:219px;font-size:13px;color:{CREAM};letter-spacing:.06em'>@nullure &nbsp;·</div>
  <div class='serif' style='position:absolute;left:62px;top:241px;font-style:italic;font-weight:600;font-size:20px;color:{CREAM}'>My bugs are many, my fixes are none.</div>
  <div style='position:absolute;left:62px;top:273px;width:6px;height:6px;border-radius:50%;background:{TAN}'></div>
  <div style='position:absolute;left:62px;top:300px;width:350px'>{rows_html}</div>
  <div style='position:absolute;left:62px;top:396px'>{wavy(350, 10, TAN)}</div>
  <div class='mono' style='position:absolute;left:62px;top:414px;font-size:11px;letter-spacing:.12em;color:{CREAM}'>{total} CONTRIB · {active} ACTIVE DAYS · {user['public_repos']} PUBLIC REPOS</div>
  <div style='position:absolute;left:62px;top:436px'>{strip(350, 12)}</div>
  <div style='position:absolute;left:62px;top:454px'>{barcode('nullure'+stamp, 350, 24, TAN)}</div>
  <div class='lbl' style='position:absolute;left:62px;top:484px;font-size:9px;color:{CREAM}'>NULLURE-{stamp}</div>
  <div class='lbl' style='position:absolute;right:186px;top:458px;font-size:9px'>signal</div>
  <div style='position:absolute;right:30px;top:472px'>{signal(196, 24, TAN)}</div>
  <div class='lbl' style='position:absolute;right:30px;top:458px;font-size:9px;color:{CREAM}'>uptime {uptime}</div>
</div>""", W, H, mode), W, H

def fastfetch(mode):
    W, H = 900, 330
    info = [('Host', 'Morven'), ('OS', 'Linux · KDE Plasma'), ('Shell', 'zsh'),
            ('Stack', 'TypeScript · Python · Java'), ('Repos', f"{user['public_repos']} public"),
            ('Contrib', f"{total} · last year"), ('Streak', f"{streak} days · best {best['count']} on {best_label.title()}"),
            ('Uptime', f"{uptime.lower()} on GitHub")]
    rows = ''.join(f"<div class='row' style='line-height:22px'><span class='k' style='width:74px;color:{TAN}'>{k}</span><span class='v'>{v}</span></div>" for k, v in info)
    blocks = ''.join(f"<span style='display:inline-block;width:26px;height:14px;background:{c}'></span>" for c in STRIP[:10])
    return page(f"""
<div class='frame' style='width:{W}px;height:{H}px'>
  <div class='mono' style='position:absolute;left:40px;top:28px;font-size:13px;color:{CREAM}'><span style='color:{TAN}'>nullure@github</span> <span style='opacity:.5'>~</span> $ fastfetch</div>
  <img src='{EMBLEM}' style='position:absolute;left:66px;top:58px;height:258px'>
  <div style='position:absolute;left:330px;top:62px;width:520px'>
    <div style='display:flex;align-items:center;gap:14px;margin-bottom:8px'>
      <img src='{AVATAR}' style='width:42px;height:42px;border-radius:50%;border:1px solid {TAN};object-fit:cover'>
      <div><div class='serif' style='font-weight:700;font-size:24px;line-height:1;color:{CREAM}'>Morven<span style='color:{TAN}'>@</span>github</div>
      <div class='lbl' style='font-size:9px;margin-top:4px'>specimen · nullure · {stamp}</div></div>
    </div>
    <div style='border-top:1px solid rgba(232,237,242,.3);margin:6px 0 8px;width:440px'></div>
    {rows}
    <div style='margin-top:12px;font-size:0'>{blocks}</div>
  </div>
  <div style='position:absolute;right:34px;top:30px'>{barcode('ff'+stamp, 120, 14, 'rgba(156,190,229,.8)')}</div>
</div>""", W, H, mode), W, H

PROJ = [
    ('01', 'LongMemory', 'CaviraOSS/LongMemory', 'Local persistent memory<br>for LLM applications.', None),
    ('02', 'Akashic', 'CaviraOSS/Akashic', 'Open-source Palantir alternative<br>for complex data.', None),
    ('03', 'SecuPrompt', 'CaviraOSS/SecuPrompt', 'Protect your AI from<br>prompt injection.', None),
]
def card(i, mode):
    idx, name, full, desc, extra = PROJ[i]; W, H = 292, 168
    meta = f"★ {kfmt(stats['stars'][full])}" + (f" &nbsp;·&nbsp; {extra}" if extra else '')
    border = f"border-top:1px solid rgba(232,237,242,.45);"
    return page(f"""
<div class='frame' style='width:{W}px;height:{H}px'>
  <div style='position:absolute;left:20px;right:20px;top:18px;{border}padding-top:12px;display:flex;justify-content:space-between'>
    <span class='lbl' style='font-size:9px'>{idx} / ls ./public</span>
    {barcode(name, 54, 10, 'rgba(156,190,229,.75)')}
  </div>
  <div class='serif' style='position:absolute;left:20px;top:50px;font-weight:600;font-size:32px;color:{CREAM};letter-spacing:-.5px'>{name}<span style='color:{TAN}'>/</span></div>
  <div class='mono' style='position:absolute;left:20px;top:94px;font-size:11px;line-height:16px;color:rgba(232,237,242,.82)'>{desc}</div>
  <div class='lbl' style='position:absolute;left:20px;bottom:16px;font-size:9px;letter-spacing:.18em;color:{CREAM}'>{meta}</div>
  <div class='lbl' style='position:absolute;right:20px;bottom:16px;font-size:9px;letter-spacing:.18em'>{full.split('/')[0]} ↗</div>
</div>""", W, H, mode), W, H

def footer(mode):
    W, H = 900, 96
    return page(f"""
<div class='frame' style='width:{W}px;height:{H}px'>
  <div style='position:absolute;left:40px;right:40px;top:30px'>{wavy(820, 8, 'rgba(156,190,229,.7)', 14)}</div>
  <div style='position:absolute;left:40px;top:52px'>{barcode('end'+stamp, 240, 18, TAN)}</div>
  <div class='lbl' style='position:absolute;left:300px;top:56px;font-size:10px;color:{CREAM}'>end of dossier · status: building AI · OSINT · CyberSecurity</div>
  <div class='lbl' style='position:absolute;right:40px;top:56px;font-size:10px'>● online</div>
</div>""", W, H, mode), W, H

def heatmap_svg(mode):
    cell, gap = 12, 3; cols = max(d['col'] for d in days) + 1
    left, top = 40, 66; W = left + cols * (cell + gap) + 30; H = top + 7 * (cell + gap) + 44
    lv = ['rgba(156,190,229,0.10)', '#37536f', '#527596', '#9cbee5', '#e8edf2'] if mode == 'dark' else ['#e7edf3','#c4d6e7','#8eafcd','#5e88af','#345b81']
    parts = []
    F = "font-family=\"'IBM Plex Mono',ui-monospace,SFMono-Regular,Menlo,monospace\""
    parts.append(f'<text x="{left}" y="34" {F} font-size="13" fill="{CREAM}"><tspan fill="{TAN}">nullure@github</tspan><tspan fill-opacity=".5"> ~</tspan> $ contrib --calendar</text>')
    parts.append(f'<text x="{W-30}" y="34" text-anchor="end" {F} font-size="10" letter-spacing="2.4" fill="{TAN}">{total} CONTRIBUTIONS · LAST YEAR</text>')
    seen = set()
    for d in days:
        x = left + d['col'] * (cell + gap); y = top + d['row'] * (cell + gap)
        mo = d['date'][:7]
        if d['row'] == 0 and mo not in seen and int(d['date'][8:]) <= 7:
            seen.add(mo); parts.append(f'<text x="{x}" y="{top-10}" {F} font-size="9" letter-spacing="1.5" fill="{CREAM}" fill-opacity=".6">{datetime.date.fromisoformat(d["date"]).strftime("%b").upper()}</text>')
        tip = f"{d['count']} contribution{'s' if d['count']!=1 else ''} on {d['date']}"
        parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{lv[d["level"]]}"><title>{tip}</title></rect>')
    for r, lab in [(1, 'MON'), (3, 'WED'), (5, 'FRI')]:
        parts.append(f'<text x="{left-8}" y="{top + r*(cell+gap) + 9}" text-anchor="end" {F} font-size="8" fill="{CREAM}" fill-opacity=".45">{lab}</text>')
    by = top + 7 * (cell + gap) + 22
    parts.append(f'<text x="{left}" y="{by}" {F} font-size="10" letter-spacing="1.6" fill="{CREAM}">{active} ACTIVE DAYS · LONGEST STREAK {streak} · BEST DAY {best["count"]} ({best_label})</text>')
    lx = W - 30 - 5 * (cell + gap) - 70
    parts.append(f'<text x="{lx}" y="{by}" {F} font-size="9" letter-spacing="1.5" fill="{CREAM}" fill-opacity=".6">LESS</text>')
    for i, c in enumerate(lv):
        parts.append(f'<rect x="{lx + 34 + i*(cell+gap)}" y="{by-10}" width="{cell}" height="{cell}" fill="{c}"/>')
    parts.append(f'<text x="{lx + 34 + 5*(cell+gap) + 4}" y="{by}" {F} font-size="9" letter-spacing="1.5" fill="{CREAM}" fill-opacity=".6">MORE</text>')
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{total} contributions in the last year">' + ''.join(parts) + '</svg>'
    return svg if mode == 'dark' else svg.replace(CREAM, '#243d59').replace(TAN, '#2b5d91')

def chrome_bin():
    import shutil
    env = os.environ.get('CHROME')
    cands = ([env] if env else []) + [
        'google-chrome-stable', 'google-chrome',
        '/opt/google/chrome/google-chrome', 'chromium', 'chromium-browser']
    for c in cands:
        if not c:
            continue
        path = c if (os.path.isabs(c) and os.access(c, os.X_OK)) else shutil.which(c)
        if path:
            return path
    raise SystemExit('headless Chrome not found (install google-chrome-stable or set CHROME)')

def install_fonts():
    """Register the vendored faces with fontconfig so Chrome matches the panel CSS."""
    dest = pathlib.Path.home() / '.local/share/fonts/nullure-profile'
    dest.mkdir(parents=True, exist_ok=True)
    fonts = [p for p in (SRC/'fonts').iterdir() if p.suffix.lower() in {'.ttf', '.otf', '.ttc', '.otc'}]
    if not fonts:
        raise SystemExit('missing font files in _src/fonts')
    for src in fonts:
        data = src.read_bytes(); target = dest/src.name
        if not target.exists() or target.read_bytes() != data:
            target.write_bytes(data)
    subprocess.run(['fc-cache', '-f', str(dest)], check=True)
    expect = {
        'IBM Plex Mono': 'IBMPlexMono-Regular',
        'IBM Plex Mono:weight=600': 'IBMPlexMono-SemiBold',
        'Source Serif Pro:weight=700': 'SourceSerifPro-Bold',
        'Source Serif Pro:weight=600:italic': 'SourceSerifPro-SemiboldIt',
    }
    for spec, name in expect.items():
        out = subprocess.run(['fc-match', '-f', '%{file}', spec], check=True, capture_output=True, text=True).stdout
        if name not in out:
            raise SystemExit(f'fontconfig resolved {spec} to {out}, expected {name}')

def shoot(name, built):
    htmlsrc, w, h = built
    p = RENDER / f'{name}.html'; p.write_text(htmlsrc)
    subprocess.run([chrome_bin(), '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=2',
                    '--default-background-color=00000000', f'--window-size={w},{h}', f'--screenshot={OUT/(name+".png")}', p.as_uri()],
                   check=True, capture_output=True)
    from PIL import Image
    f = OUT/(name+'.png'); im = Image.open(f).convert('RGBA')
    im.save(f, optimize=True, compress_level=9)
    print('rendered', name)

# ---------- extended dossier (data only, never embeds the old SVG) ----------
from html import escape
from collections import Counter
import xml.etree.ElementTree as ET

def clean_text(node):
    return ' '.join(''.join(node.itertext()).split())

def read_legacy_metrics(source):
    root = ET.fromstring(source)
    wrapper = next(e for e in root.iter() if e.get('class') == 'items-wrapper')
    fields = [clean_text(e) for e in wrapper.iter() if e.get('class') == 'field']
    def match(pattern):
        for field in fields:
            m = re.fullmatch(pattern, field, re.I)
            if m:
                return m.group(1)
        return None
    def rows(spec):
        return [[label, val] for label, pattern in spec if (val := match(pattern)) is not None]
    activity = rows([
        ('Commits', r'([\d,]+) Commits'),
        ('PRs reviewed', r'([\d,]+) Pull requests reviewed'),
        ('PRs opened', r'([\d,]+) Pull requests opened'),
        ('Issues opened', r'([\d,]+) Issues opened'),
        ('Issue comments', r'([\d,]+) issue comments'),
        ('Repos contributed', r'Contributed to ([\d,]+) repositories'),
    ])
    community = rows([
        ('Organizations', r'Member of ([\d,]+) organizations'),
        ('Starred repos', r'Starred ([\d,]+) repositories'),
        ('Watching', r'Watching ([\d,]+) repositories'),
        ('Sponsoring', r'Sponsoring ([\d,]+) repositories'),
    ])
    inventory = rows([
        ('Tracked repos', r'([\d,]+) Repositories'),
        ('Releases', r'([\d,]+) Releases'),
        ('Packages', r'([\d,]+) Packages'),
        ('Storage', r'([\d.,]+\s*[A-Z]+) used'),
        ('Sponsors', r'([\d,]+) Sponsors'),
        ('Stargazers', r'([\d,]+) Stargazers'),
        ('Forkers', r'([\d,]+) Forkers'),
        ('Watchers', r'([\d,]+) Watchers'),
    ])
    achievements = []
    for e in wrapper.iter():
        if (e.get('class') or '').startswith('achievement '):
            title = next((clean_text(c) for c in e.iter() if c.get('class') == 'title'), '')
            desc = next((clean_text(c) for c in e.iter() if c.get('class') == 'text'), '')
            if title and desc: achievements.append([title, desc])
    featured = []
    for e in wrapper.iter():
        if e.get('class') != 'repository': continue
        name = next((c for c in e.iter() if c.get('class') == 'name'), None)
        infos = next((c for c in e.iter() if c.get('class') == 'field infos'), None)
        if name is None or infos is None: continue
        vals = [clean_text(c) for c in infos]
        if len(vals) >= 6:
            featured.append(dict(name=clean_text(name[0]), language=vals[0], license=vals[1], stars=vals[2], forks=vals[3], watchers=vals[4]))
    footer_text = ' '.join(clean_text(e) for e in wrapper if e.tag.rsplit('}',1)[-1] == 'footer')
    updated = re.search(r'Last updated (.*?) with ', footer_text)
    return dict(activity=activity,community=community,inventory=inventory,
                achievements=achievements,featured=featured,
                language_total=match(r'([\d,]+) Languages'),
                source_date=updated.group(1) if updated else '')

def load_detail():
    cache = OUT/'detail.json'
    data = json.loads(cache.read_text()) if cache.exists() else {}
    if not CACHED:
        try:
            new = read_legacy_metrics(get('https://raw.githubusercontent.com/nullure/nullure/main/github-metrics.svg'))
            if not new['activity']: raise ValueError('No activity fields found')
            data.update(new)
        except Exception as exc:
            print('Using cached detailed metrics:', exc)
        try:
            public = json.loads(get(f'https://api.github.com/users/{USER}/repos?per_page=100&sort=updated'))
            if not isinstance(public,list): raise ValueError('Invalid repository response')
            language_counts = Counter(r['language'] for r in public if r.get('language') and not r.get('fork'))
            data['languages'] = language_counts.most_common(8)
            data['language_repo_count'] = sum(language_counts.values())
            for repo in data.get('featured', []):
                try:
                    live = json.loads(get('https://api.github.com/repos/'+repo['name']))
                    repo.update(stars=kfmt(live['stargazers_count']), forks=kfmt(live['forks_count']), issues=str(live['open_issues_count']), watchers=str(live['subscribers_count']))
                except Exception as exc:
                    print('Using cached featured repository:', exc)
        except Exception as exc:
            print('Using cached language counts:', exc)
    if not data:
        data = read_legacy_metrics((ROOT/'github-metrics.svg').read_text())
    cache.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return data

def detail_rows(data):
    return ''.join(f"<div class='row'><span class='k' style='font-size:10px'>{escape(str(k))}</span><span class='lead'></span><span class='v'>{escape(str(v))}</span></div>" for k,v in data)

def detail_heading(command, label):
    return f"""<div class='mono' style='position:absolute;left:40px;top:24px;font-size:13px;color:{CREAM}'><span style='color:{TAN}'>nullure@github</span> <span style='opacity:.5'>~</span> $ {command}</div>
    <div class='lbl' style='position:absolute;right:40px;top:25px'>{label}</div>
    <div style='position:absolute;left:40px;top:48px'>{wavy(820,8,'rgba(156,190,229,.7)',14)}</div>"""

def detail_column(x,width,title,content):
    return f"""<div style='position:absolute;left:{x}px;top:76px;width:{width}px'>
      <div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:8px'><div class='serif' style='font-weight:600;font-size:25px;color:{CREAM}'>{title}<span style='color:{TAN}'>/</span></div>{barcode(title,54,10,TAN)}</div>
      <div style='border-top:1px solid rgba(232,237,242,.30);padding-top:6px'>{content}</div>
    </div>"""

def records(mode):
    W,H=900,322
    activity=detail_rows(DETAIL.get('activity',[]))
    community=detail_rows([('Followers',user['followers']),('Following',user['following'])]+DETAIL.get('community',[]))
    inventory=detail_rows(DETAIL.get('inventory',[]))
    note=escape(DETAIL.get('source_date',''))
    return page(f"""<div class='frame' style='width:{W}px;height:{H}px'>
    {detail_heading('git log --stats','activity · community · inventory')}
    {detail_column(40,253,'Activity',activity)}
    {detail_column(323,253,'Community',community)}
    {detail_column(606,254,'Repositories',inventory)}
    <div class='lbl' style='position:absolute;left:40px;bottom:12px;font-size:9px;color:{CREAM}'>metrics include private contributions{(' · snapshot '+note) if note else ''}</div>
    </div>""",W,H,mode),W,H

def languages_panel(mode):
    W,H=900,300
    langs=DETAIL.get('languages',[])
    total_lang=max(1,DETAIL.get('language_repo_count',0))
    graph=''.join(f"""<div style='display:flex;gap:10px;align-items:center;height:22px;font-size:11px'>
       <span style='width:105px'>{escape(str(lang))}</span><div style='height:6px;width:208px;background:rgba(156,190,229,.12)'><div style='height:6px;width:{100*n/total_lang:.2f}%;background:{TAN}'></div></div><span>{n}</span></div>""" for lang,n in langs[:7])
    if not graph: graph=f"<div class='row'>Language breakdown unavailable</div>"
    featured=''
    for repo in DETAIL.get('featured',[])[:2]:
        featured+=f"""<div style='margin-bottom:12px'>
          <div class='serif' style='font-weight:600;font-size:21px'>{escape(repo['name'].split('/')[-1])}<span style='color:{TAN}'>/</span></div>
          <div class='mono' style='font-size:11px;line-height:19px'>{escape(repo['language'])} · {escape(repo['license'])}<br>★ {escape(repo['stars'])} &nbsp; forks {escape(repo['forks'])} &nbsp; watchers {escape(repo.get('watchers','—'))}</div>
          <div class='lbl' style='font-size:9px'>{escape(repo['name'].split('/')[0])} ↗</div></div>"""
    return page(f"""<div class='frame' style='width:{W}px;height:{H}px'>
    {detail_heading('ls --languages --featured','repository index')}
    {detail_column(40,380,'Languages',f"<div class='lbl' style='font-size:9px;margin-bottom:4px'>public non-fork repos by primary language</div>"+graph)}
    {detail_column(470,390,'Featured',featured)}
    <div class='lbl' style='position:absolute;left:40px;bottom:12px;font-size:9px'>Tracked languages: {escape(str(DETAIL.get('language_total') or 'unavailable'))}</div>
    </div>""",W,H,mode),W,H

def achievements_panel(mode):
    W,H=900,226
    achievements=DETAIL.get('achievements',[])
    blocks=''
    for i,(title,desc) in enumerate(achievements[:6]):
        x=40+(i%3)*285; y=76+(i//3)*73
        blocks+=f"""<div style='position:absolute;left:{x}px;top:{y}px;width:250px;border-top:1px solid rgba(232,237,242,.30);padding-top:8px'>
        <div class='serif' style='font-weight:600;font-size:19px;line-height:22px'>{escape(title.split(' ranked ')[0])}<span style='color:{TAN}'>/</span></div>
        <div class='mono' style='font-size:11px;line-height:15px'>{escape(desc)}</div></div>"""
    return page(f"""<div class='frame' style='width:{W}px;height:{H}px'>
    {detail_heading('ls --achievements','record · distinctions')}
    {blocks}
    </div>""",W,H,mode),W,H

DETAIL = load_detail()

if not SVG_ONLY:
    install_fonts()
    print('chrome', chrome_bin())
for mode in ['dark', 'light']:
    (OUT / f'contrib-{mode}.svg').write_text(heatmap_svg(mode))
    if SVG_ONLY: continue
    BUST = plate(OUT/'bust.png', mode, fade=True)
    EMBLEM = plate(OUT/'emblem.png', mode)
    import kinetic
    base = OUT/f'hero-{mode}-base.png'
    shoot(f'hero-{mode}-base', hero(mode))
    try:
        kinetic.build(base, OUT/f'hero-{mode}.png', ink='#b9d3f4' if mode == 'dark' else '#294c79')
    finally:
        base.unlink(missing_ok=True)
    shoot(f'fastfetch-{mode}', fastfetch(mode))
    shoot(f'footer-{mode}', footer(mode))
    shoot(f'records-{mode}', records(mode))
    shoot(f'languages-{mode}', languages_panel(mode))
    shoot(f'achievements-{mode}', achievements_panel(mode))
    for i in range(3): shoot(f'public-{PROJ[i][1].lower()}-{mode}', card(i, mode))
print('done')
