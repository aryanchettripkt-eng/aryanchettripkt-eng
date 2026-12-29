"""Assemble the animated SVG. usage: build.py <layers dir> <output.svg>"""
import sys, json, math, base64, io, random
from PIL import Image
from parts import *
src, dst = sys.argv[1:3]; J = json.load(open(src+'/layers.json')); LY, FL = J['layers'], J['flowers']; W, H_ = J['size']
WIND = 16                 # seconds per wind cycle; everything below listens to this one gust curve
PERIOD = 2*WIND           # petals repeat after two wind cycles
RARE = 6*WIND             # each whole-flower drop repeats after six (three flowers take turns)
STRENGTH = 2.2            # overall wind strength
tau = math.tau
def gust(t):              # about -1 (lull) .. +1 (gust)
    p = t/WIND*tau; return .55*math.sin(p)+.34*math.sin(2*p+1.1)+.2*math.sin(3*p+2.4)
def wind(t): return gust(t)+.16*(1+.6*gust(t))*math.sin(7*t/WIND*tau)
def flut(t): return (.55+.45*gust(t))*math.sin(6*t/WIND*tau)
def uri(n, q=90):
    im = Image.open(f'{src}/{n}.png'); b = io.BytesIO(); im.save(b, 'WEBP', quality=q, method=6, alpha_quality=95); return 'data:image/webp;base64,'+base64.b64encode(b.getvalue()).decode()
def f(v, n=2): s = f'{v:.{n}f}'.rstrip('0').rstrip('.'); return '0' if s in ('-0', '') else s
def img(n): x, y, w, h = LY[n][:4]; return f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{uri(n)}"/>'
def curve(name, fn, dur, n): return f'@keyframes {name}{{'+''.join(f'{f(100*i/n)}%{{transform:rotate(calc(var(--b)*1deg + var(--a)*{f(fn(dur*i/n),3)}deg))}}' for i in range(n+1))+'}'
css = [curve('wind', wind, WIND, 64), curve('flut', flut, WIND, 80),
       '@keyframes drift{'+''.join(f'{f(100*i/64)}%{{transform:translate(calc(var(--x)*{f(wind(WIND*i/64),3)}px),calc(var(--y)*{f(wind(WIND*i/64),3)}px)) rotate(calc(var(--r)*{f(wind(WIND*i/64),3)}deg))}}' for i in range(65))+'}',
       f'.y{{animation:drift {WIND}s linear infinite}}',
       '@keyframes ripple{'+''.join(f'{f(100*i/16)}%{{transform:rotate(calc(var(--b)*1deg + var(--a)*{f(math.sin(tau*i/16),3)}deg))}}' for i in range(17))+'}',
       f'.w,.f,.r{{animation:wind {WIND}s linear infinite;transform:rotate(calc(var(--b)*1deg))}}.f{{animation-name:flut}}.r{{animation-name:ripple;animation-duration:{f(WIND/10)}s}}']
def g(cls, pv, a, b, delay, inner): return f'<g class="{cls}" style="--a:{f(a)};--b:{f(b)};transform-origin:{f(pv[0],1)}px {f(pv[1],1)}px;animation-delay:{f(delay-WIND)}s">{inner}</g>'
def kids(grp, n): return [k for k, v in grp.items() if v[0] == n]

UP = {'b1','b2','b3','b3a','b3b','b4','b4a','b4b','b5c'}      # upright twigs lean downwind, reaching ones lift
def sway(n): return STRENGTH*(PARTS[n][3] if n in UP else -PARTS[n][3])
def flutter(v): return (1500/max(v['area'], 350)**.9+1.2 if v['area'] < 1500 else 2.4)*STRENGTH/1.7, PARTS[v['parent']][4]+v['c'][0]/1400
def key(fn, n, t):        # the curve as the browser plays it: straight lines between n keyframes
    q = (t % WIND)/WIND*n; k = int(q); return fn(k*WIND/n)*(1-q+k)+fn((k+1)*WIND/n)*(q-k)
def held(v, x, y, t):     # where the swaying tree has point x,y of blossom v at time t, and how far it is turned
    a, d = flutter(v); chain = [(v['c'], a*key(flut, 80, t-d))]; n = v['parent']
    while n: chain.append((PARTS[n][2], sway(n)*key(wind, 64, t-PARTS[n][4]))); n = PARTS[n][0]
    for (cx, cy), r in chain: c, s = math.cos(math.radians(r)), math.sin(math.radians(r)); x, y = cx+(x-cx)*c-(y-cy)*s, cy+(x-cx)*s+(y-cy)*c
    return x, y, sum(r for _, r in chain)
def blossom(k, v):
    o = f'transform-origin:{f(v["c"][0],1)}px {f(v["c"][1],1)}px;'; use = lambda n: f'<use href="#{n}"/>'
    grow = lambda n: f'<g style="{o}{REGROW[n]}">{use(n)}</g>' if n in REGROW else use(n)
    a, d = flutter(v); return g('f', v['c'], a, 0, d, grow(k)+''.join(grow(p[0]) for p in v['petals']))
def branch(n):
    par, _, pv, a, d = PARTS[n]; s = img(n)+''.join(branch(k) for k in kids(PARTS, n))
    return g('w', pv, sway(n), 0, d, s+''.join(blossom(k, v) for k, v in FL.items() if v['parent'] == n))
def charm(n):
    par, _, pv, lift, a, ph = CHARM[n]; order = sorted(kids(CHARM, n), reverse=True)
    return g('r', pv, a*1.25, lift, -ph*2.2, img(n)+''.join(charm(k) for k in order))
def coins(n):
    par, _, pv, lean, a, d = COINS[n]; return g('w', pv, a*STRENGTH/1.6, lean, d, ''.join(coins(k) for k in kids(COINS, n))+img(n))

def string():
    s = ''
    for n, cx, cy, x, y, q, d, k, kr in J['strings']:
        o = f'transform-origin:{f(cx,1)}px {f(cy,1)}px'; p = f'<g class="y" style="--x:{f(x)};--y:{f(y)};--r:{f(q,3)};{o};animation-delay:{f(d-WIND)}s">{img(n)}</g>'
        s += f'<g class="u" style="--k:{f(k,3)};--q:{f(kr,3)};{o}">{p}</g>' if k > .01 else p
    return s

# ---- the cat: breathes all the time; once per NAP it wakes, taps the yarn twice and drops off again
NAP, WAKE, BREATH = 32, 7.0, 4
def track(*pts):          # eased moves between (seconds after waking, value)
    def at(t):
        if t <= pts[0][0]: return pts[0][1]
        for (a, x), (b, y) in zip(pts, pts[1:]):
            if t <= b: u = (t-a)/(b-a); return x+(y-x)*u*u*(3-2*u)
        return pts[-1][1]
    return at
def act(name, css_of, end=10.5, step=.1):          # only sample while something is happening
    n = round(end/step); css.append(f'@keyframes {name}{{0%{{{css_of(0)}}}'+''.join(f'{f(100*(WAKE+i*step)/NAP,3)}%{{{css_of(i*step)}}}' for i in range(n+1))+f'to{{{css_of(end)}}}}}')
HIT1, HIT2 = 2.75, 4.75
def roll(t):              # px the ball has travelled: pushed off by each tap, then rocks back to its spot
    def push(t, a, slow): return 0 if t <= 0 else -a*math.exp(-t*slow)*math.sin(2.55*t)*1.75
    settle = track((0, 1), (7.6, 1), (9.4, 0)); return (push(t-HIT1, 13, .85) if t < HIT2 else push(t-HIT1, 13, .85)*max(0, 1-(t-HIT2)/.5))*settle(t)+push(t-HIT2, 10, .8)*settle(t)
lift = track((0,0),(1.5,6.5),(2.3,5.5),(2.8,7),(3.4,5),(4.3,5.6),(4.8,6.8),(5.5,4.8),(6.8,5.2),(9.6,0))
rise = track((0,0),(1.5,3),(6.8,2.6),(9.6,0))
paw  = track((1.5,0),(2.4,17),(2.52,17.5),(HIT1,1),(3.15,-1),(3.7,4),(4.4,15),(4.52,15.5),(HIT2,1),(5.2,-1),(6.2,0))
reach = track((1.5,0),(2.4,3),(HIT1,-6),(3.0,-9),(3.7,-1),(4.4,3),(HIT2,-5),(5.0,-8),(6.2,0))
awake = track((.35,0),(1.0,1),(1.9,1),(2.0,.1),(2.12,1),(6.4,1),(7.0,.45),(7.5,.55),(8.4,0))
act('lift', lambda t: f'transform:translateY({f(-rise(t))}px) rotate({f(lift(t))}deg)')
act('paw', lambda t: f'transform:rotate({f(paw(t))}deg) scaleX({f(1-reach(t)/82, 4)})')      # the elbow stays put; the reach is a stretch
act('ball', lambda t: f'transform:translateX({f(roll(t))}px) rotate({f(math.degrees(roll(t)/BALL[2])*.8)}deg)')
act('tug', lambda t: f'transform:translateX(calc(var(--k)*{f(roll(t))}px)) rotate(calc(var(--q)*{f(roll(t))}deg))')
act('lids', lambda t: f'opacity:{1 if awake(t) < .12 else 0}')
act('eyes', lambda t: f'opacity:{0 if awake(t) < .12 else 1};transform:scaleY({f(max(.12, awake(t)))})')
def breath(u): return .5-.5*math.cos(math.pi*(u/.42 if u < .42 else 1+(u-.42)/.46 if u < .88 else 2))      # in, slower out, short rest
css.append('@keyframes breathe{'+''.join(f'{f(100*i/20)}%{{transform:scaleY({f(1+.034*breath(i/20),4)})}}' for i in range(21))+'}')
css.append('@keyframes nod{'+''.join(f'{f(100*i/20)}%{{transform:translateY({f(-.9*breath(i/20))}px)}}' for i in range(21))+'}')
css.append(f'.u,.cl,.cp,.cb,.ce,.cs{{animation:tug {NAP}s linear infinite}}.cl{{animation-name:lift}}.cp{{animation-name:paw}}.cb{{animation-name:ball}}.cs{{animation-name:lids}}.ce{{animation-name:eyes;opacity:0}}.br{{animation:breathe {BREATH}s linear infinite}}.nd{{animation:nod {BREATH}s linear .25s infinite}}')
def eye(c, tilt, half):
    a = half; return (f'<g transform="translate({c[0]} {c[1]}) rotate({tilt})"><g class="ce"><path d="M{-a} 1Q{-a*.3} -7.5 {a} -.5Q{a*.2} 5.5 {-a} 1Z" fill="#f7efe2"/>'
        f'<ellipse cx=".2" cy="-.8" rx="2.9" ry="3.7" fill="#17181a"/><circle cx="1.3" cy="-2.3" r="1" fill="#f7efe2"/><path d="M{-a} 1Q{-a*.3} 5 {a*.75} 1.2" fill="none" stroke="#1b1c1e" stroke-width=".8"/>'
        f'<path d="M{-a-.6} 1.4Q{-a*.3} -8 {a+.6} -.9Q{-a*.1} -5.4 {-a-.6} 1.4Z" fill="#1b1c1e" stroke="#1b1c1e" stroke-width=".9" stroke-linejoin="round"/></g></g>')
def cat():
    o = lambda x, y: f'style="transform-origin:{x}px {y}px"'
    return (f'<g class="cb" {o(BALL[0], BALL[1])}>{img("ball")}</g><g class="br" {o(1200, 1926)}>{img("body")}</g>'
        f'<g class="cl" {o(1118, 1902)}><g class="nd">{img("head")}<g class="cs">{img("lids")}</g>{"".join(eye(*e) for e in EYES)}</g></g><g class="cp" {o(1092, 1932)}>{img("paw")}</g>{img("leg")}')

# ---- falls: a petal (or a whole flower) lets go exactly where the tree holds it, rides the same gusts,
#      bleeds into the paper, and a new one fades in on the empty spot meanwhile
rnd = random.Random(11); REGROW = {}; body = []; css_n = 0
def fall(sprite, v, cx, cy, tx, ty, t0, per, ink, speed, spin, wobble, whole=False):
    global css_n; i = css_n; css_n += 1
    sx, sy, r0 = held(v, cx, cy, t0); dur = (ty-sy)/speed+2.2; N = max(12, int(dur/.36)); end = t0+dur; pc = lambda t: f(100*(t-t0)/per, 3)
    vy, vx = [0], [0]
    for k in range(N):
        u = (k+.5)/N; e = min(1, u/.13)*min(1, .3+(1-u)*4); vy.append(vy[-1]+e*(1-.22*gust(t0+dur*u))); vx.append(vx[-1]+e*(1+.92*gust(t0+dur*u)))
    pts = [(t0+dur*k/N, sx+(tx-sx)*vx[k]/vx[N]+(9 if whole else 16)*math.sin(tau*dur*k/N/3.1)*math.sin(math.pi*k/N), sy+(ty-sy)*vy[k]/vy[N]) for k in range(N+1)]
    def turn(q):                                   # tumbling, q seconds after letting go
        flat = .12 if whole else .3; return r0+spin*q/dur+wobble*math.sin(tau*q/2.7)*min(1, q), 1-flat+flat*math.cos(tau*q/2.3)
    pose = lambda x, y, q: 'transform:translate({}px,{}px) rotate({}deg) scaleY({})'.format(f(x,1), f(y,1), f(turn(q)[0],1), f(turn(q)[1])); r = turn(dur)[0]
    rest = f'transform:translate({tx}px,{ty}px) rotate({f(r,1)}deg) scaleY({f(turn(dur)[1])})'
    css.append(f'@keyframes m{i}{{'+''.join(f'{pc(t)}%{{{pose(x, y, t-t0)}{";opacity:1" if k == 0 else ""}}}' for k, (t, x, y) in enumerate(pts[:-1]))+f'{pc(end)}%{{{rest}}}{pc(end+.25)}%{{opacity:1}}{pc(end+1.5)}%,to{{{rest};opacity:0}}}}')
    css.append(f'@keyframes i{i}{{0%,{pc(end)}%{{opacity:0;transform:scale(.55)}}{pc(end+1.1)}%{{opacity:.8;transform:scale(.95)}}{pc(end+(4.2 if whole else 3.4))}%,to{{opacity:0;transform:scale(1.5)}}}}')
    a, b = (2.5, 7) if whole else (1.5, 5)      # seconds after letting go: new growth starts, is complete
    css.append(f'@keyframes n{i}{{0%,{pc(t0+a)}%{{opacity:0;transform:scale({.35 if whole else .6}) rotate({-35 if whole else 0}deg)}}{pc(t0+b)}%,to{{opacity:1;transform:none}}}}')
    an = lambda n, ease='linear': f'animation:{n}{i} {per}s {ease} {f(t0-per,3)}s infinite'
    REGROW[sprite] = an('n', 'ease-out')
    path = ' '.join(f'{x:.0f},{y:.0f}' for _, x, y in pts)      # for tiles.py
    body.append(f'<g data-path="{path}"><g transform="translate({tx} {ty})"><g opacity="0" style="{an("i")}"><use href="#{ink}" transform="rotate({f(r,0)})"/></g></g><g opacity="0" style="{an("m")}"><use href="#{sprite}" x="{f(-cx,1)}" y="{f(-cy,1)}"/></g></g>')

land = [(250,470),(480,480),(690,500),(1010,520),(1240,470),(880,250),(200,860),(430,690),(600,900),(800,890),(1060,640),(1290,840),(330,1100),(620,1180),(900,1150),(1220,1100),(190,1420),(440,1500),(300,1700),(800,1450),(1120,1720),(1240,1480),(330,1850),(620,1880),(760,1820),(560,1300)]
free = [(p, v) for v in FL.values() for p in v['petals']]; used = {}
order = list(range(len(land))); rnd.shuffle(order)
for i, li in enumerate(order):
    tx, ty = land[li]
    p, v = min(free, key=lambda q: abs((tx-q[0][1])-(60+.24*(ty-q[0][2])))+rnd.random()*150+130*used.get(id(q[1]), 0)+(999 if q[0][2] > ty-60 else 0))
    free.remove((p, v)); used[id(v)] = used.get(id(v), 0)+1
    fall(p[0], v, p[1], p[2], tx, ty, PERIOD*(i+rnd.uniform(-.25, .25))/len(order), PERIOD, f'ink{i%3}', rnd.uniform(88, 108), rnd.choice([-1, 1])*rnd.uniform(110, 190), 26)
for (k, v), (tx, ty), t0 in zip([q for q in FL.items() if q[1]['whole']], [(470,985),(890,1130),(500,1590)], (42, 9, 74)):
    fall(k, v, *v['c'], tx, ty, t0, RARE, f'ink_{k}', 112, 230, 12, True)
sprites = [k for k in FL]+[p[0] for v in FL.values() for p in v['petals']]
defs = ''.join(f'<image id="{n}" x="{LY[n][0]}" y="{LY[n][1]}" width="{LY[n][2]}" height="{LY[n][3]}" href="{uri(n)}"/>' for n in sprites)
defs += ''.join(f'<image id="ink{k}" x="-48" y="-48" width="96" height="96" href="{uri(f"ink{k}",80)}"/>' for k in range(3))
defs += ''.join(f'<image id="ink_{k}" x="-64" y="-64" width="128" height="128" href="{uri(f"ink_{k}",80)}"/>' for k, v in FL.items() if v['whole'])
LIVE = [n for n in LY if n in GLYPHS or (n[0] == 'n' and n[1:].isdigit()) or n.startswith('dot')]      # pieces update.py arranges
for n in LIVE:
    w, h = LY[n][2:4]; dot = n.startswith('dot'); x, y = (-w/2, -h/2) if dot else (-LY[n][0], -21)
    defs += f'<image id="live-{n}" data-w="{w-2*LY[n][0]}" x="{f(x)}" y="{f(y)}" width="{w}" height="{h}" href="{uri(n)}"/>'
css.append('@media(prefers-reduced-motion:reduce){*{animation:none!important}}')
svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H_}" width="{W}" height="{H_}" role="img" aria-label="Aryan: machine learning, backend engineering, game dev"><style>{"".join(css)}</style><defs>{defs}</defs><image width="{W}" height="{H_}" href="{uri("bg", 86)}"/>'
svg += f'<g data-box="100 690 1245 545"><g id="live" data-grid="{" ".join(map(str, GRID))}" data-base="{" ".join(map(str, BASE))}"><!--live--><!--/live--></g></g>'
svg += branch('b1')+branch('b2')+branch('arm')+branch('b3')+charm('s1')+coins('k0')+string()+'<g data-box="900 1780 470 220">'+cat()+'</g>'+''.join(body)+'</svg>'
open(dst, 'w', encoding='utf8').write(svg); print(f'{len(svg)/1e6:.2f} MB, css {len("".join(css))//1000} KB, {len(body)} falls')
