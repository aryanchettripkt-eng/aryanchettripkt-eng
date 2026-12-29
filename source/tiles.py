"""Split the full banner into tiles that sit edge to edge in the README, so each name can carry its own link.
usage: tiles.py <layers dir> <full.svg> <project dir>"""
import sys, re, io, os, copy, base64, xml.etree.ElementTree as ET
from PIL import Image
src, full, proj = sys.argv[1:4]; NS = '{http://www.w3.org/2000/svg}'; ET.register_namespace('', NS[1:-1])
W, ROWS = 1410, (0, 1424, 1585, 1716, 2000); ME = 'https://github.com/aryanchettripkt-eng'
ALT = 'Aryan: machine learning, backend engineering and game dev. An ink and cherry-blossom scroll with my tech stack, live open source contributions, and combined GitHub and GitLab activity.'
TILES = [                                      # name, row, from %, to %, link, description
 ('top', 0, 0, 100, None, ALT),
 ('github', 1, 0, 23, ME, 'GitHub'), ('linkedin', 1, 23, 41, 'https://www.linkedin.com/in/aryan-chettri-2235162a0/', 'LinkedIn'), ('charm', 1, 41, 53, None, ''), ('ocean-embed', 1, 53, 100, ME+'/Ocean-Embed', 'Ocean-Embed: ocean temperature mapping'),
 ('gitlab', 2, 0, 23, 'https://code.videolan.org/Zenless1', 'GitLab'), ('portfolio', 2, 23, 41, None, 'Portfolio'), ('tassel', 2, 41, 53, None, ''), ('dead-zone', 2, 53, 73, ME+'/The-terra', 'Dead Zone: flood risk'), ('reminisce', 2, 73, 100, ME+'/reminisce', 'Reminisce: AI scrapbook'),
 ('cat', 3, 0, 100, None, 'A cat asleep beside a ball of red yarn')]
tree = ET.parse(full, ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))).getroot(); bg = Image.open(src+'/bg.png'); os.makedirs(proj+'/assets/banner', exist_ok=True)
boxes = {e.get('id'): [float(e.get(k)) for k in ('x', 'y', 'width', 'height')] for e in tree.find(NS+'defs')}
def hit(x, y, w, h, T, m): return x-m < T[2] and x+w+m > T[0] and y-m < T[3] and y+h+m > T[1]
def prune(e, T):                               # drop everything that can never show inside this tile
    for k in list(e):
        if not isinstance(k.tag, str): continue
        tag = k.tag[len(NS):]; keep = True
        if k.get('data-path'): p = [tuple(map(float, q.split(','))) for q in k.attrib.pop('data-path').split()]; keep = any(hit(*q, 0, 0, T, 42) for q in p) or hit(*p[-1], 0, 0, T, 68)
        elif k.get('data-box'): keep = hit(*map(float, k.attrib.pop('data-box').split()), T, 0); (None if keep else e.remove(k)); continue
        elif tag == 'image': keep = hit(*[float(k.get(a)) for a in ('x', 'y', 'width', 'height')], T, 40)
        elif tag == 'use': keep = hit(*boxes[k.get('href')[1:]], T, 60) if k.get('x') is None and k.get('transform') is None else True
        elif tag == 'g': prune(k, T); keep = len(k) > 0
        if not keep: e.remove(k)
        elif tag == 'g' and len(k): pass
def slim(css, used, body):                     # keep only the rules and motions this tile uses
    parts = re.findall(r'@keyframes \w+\{(?:[^{}]*\{[^{}]*\})*\}|@media[^{]*\{[^{}]*\{[^{}]*\}\}|[^{}@]+\{[^{}]*\}', css); assert ''.join(parts) == css
    rules = [p for p in parts if p[0] != '@' and set(re.findall(r'\.(\w+)', p.split('{')[0])) & used]; names = set(re.findall(r'animation(?:-name)?:(\w+)', ''.join(rules)+body))
    return ''.join(p for p in parts if p in rules or p.startswith('@media') or (p.startswith('@keyframes') and re.match(r'@keyframes (\w+)', p)[1] in names))
total = 0; rows = ['']*4
for name, r, a, b, link, alt in TILES:
    x0, x1, y0, y1 = W*a/100, W*b/100, ROWS[r], ROWS[r+1]; T = (x0, y0, x1, y1); t = copy.deepcopy(tree); style, defs, paper = t.find(NS+'style'), t.find(NS+'defs'), t.find(NS+'image')
    cx0, cy0, cx1, cy1 = max(0, int(x0)-3), max(0, y0-3), min(W, int(x1)+4), min(2000, y1+3); buf = io.BytesIO(); bg.crop((cx0, cy0, cx1, cy1)).save(buf, 'WEBP', quality=86, method=6, alpha_quality=95)
    for k, v in dict(x=cx0, y=cy0, width=cx1-cx0, height=cy1-cy0, href='data:image/webp;base64,'+base64.b64encode(buf.getvalue()).decode()).items(): paper.set(k, str(v))
    for e in (style, defs, paper): t.remove(e)
    prune(t, T); body = ET.tostring(t, 'unicode'); need = set(re.findall(r'href="#([\w-]+)"', body)); live = '<!--live-->' in body
    for d in list(defs):
        if d.get('id') not in need and not (live and d.get('id').startswith('live-')): defs.remove(d)
    style.text = slim(style.text, set(re.findall(r'class="(\w+)"', body)), body)
    for i, e in enumerate((style, defs, paper)): t.insert(i, e)
    f = lambda v: f'{v:.1f}'.replace('.0', ''); t.set('viewBox', f'{f(x0)} {y0} {f(x1-x0)} {y1-y0}'); t.set('width', f(x1-x0)); t.set('height', str(y1-y0)); t.set('aria-label', alt); t.set('preserveAspectRatio', 'none')      # fill the box exactly, whatever the zoom, so no seam shows
    s = ET.tostring(t, 'unicode'); open(f'{proj}/assets/banner/{name}.svg', 'w', encoding='utf8', newline='').write(s); total += len(s); print(f'{name:12}{len(s)//1024:5} KB', end='')
    tag = f'href="{link}"' if link else f'name="banner-{name}"'      # a named anchor without an address stops GitHub adding its own link
    rows[r] += f'<a {tag}><img src="./assets/banner/{name}.svg" width="{b-a}%" align="top" alt="{alt}"></a>'
print(f'\nall tiles {total//1024} KB'); open(proj+'/README.md', 'w', encoding='utf8', newline='\n').write('<p>'+''.join(rows)+'</p>\n')
