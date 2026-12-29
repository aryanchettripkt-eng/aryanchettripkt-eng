"""Cut design.webp into a clean background plus moving layers (written to the folder given as argv[1])."""
import sys, os, json, cv2, numpy as np
from parts import *
here = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[1]; os.makedirs(out, exist_ok=True)
I = cv2.imdecode(np.fromfile(here+'/design.webp', np.uint8), 1).astype(np.float32); h, w = I.shape[:2]
def poly(p):
    m = np.zeros((h*4//4, w), np.uint8); cv2.fillPoly(m, [np.int32(np.round(np.array(p)*16))], 255, cv2.LINE_AA, 4); return m/255.
B, G, R = I[...,0], I[...,1], I[...,2]
red = ((R-G) > 70) & (R > 120)
K = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))

# --- loose painted petals: small red blobs, listed by a point inside each
loose_pts = T([(1477,215),(273,714),(388,677),(486,811),(792,789),(1038,877),(1328,932)]) + [(831,112),(262,1790),(318,1826),(517,1901),(594,1913)]
n, lab, st, cen = cv2.connectedComponentsWithStats(red.astype(np.uint8), connectivity=8)
petals = []; loose = np.zeros((h, w), bool)
for x, y in loose_pts:
    d = np.hypot(cen[1:,0]-x, cen[1:,1]-y) + (st[1:,4] < 25)*999; k = 1+int(d.argmin())
    assert d.min() < 14, (x, y, d.min())
    loose |= lab == k; petals.append(k)
loose_soft = cv2.dilate(loose.astype(np.uint8), K(9)) > 0

# --- which pixels move
region = np.zeros((h, w)); label = np.full((h, w), '', dtype='<U4')
for grp in (PARTS, CHARM, COINS):
    for name, v in grp.items():
        m = poly(v[1]); region = np.maximum(region, m); label[m > .5] = name
sx, sy = [int(v) for v in T([(835,284)])[0]], [int(v) for v in T([(912,313)])[0]]
region[sx[1]:sy[1], sx[0]:sy[0]] = 0; label[sx[1]:sy[1], sx[0]:sy[0]] = ''   # stray brush mark stays put
region[loose_soft] = 0; label[loose_soft] = ''

# --- paper with everything moving taken out: smooth fill + borrowed grain
med = cv2.medianBlur(I.astype(np.uint8), 5).astype(np.float32)
ink = (np.abs(I-np.array([224,232,240])).max(2) > 26)
ink = cv2.dilate(ink.astype(np.uint8), K(7)) > 0
def fill_paper():
    v = (~ink).astype(np.float32); acc = np.zeros_like(I); wt = np.zeros((h, w), np.float32)
    for s in (6, 14, 32, 80):
        z = 4 if s >= 14 else 1; sm = lambda q: cv2.resize(cv2.GaussianBlur(cv2.resize(q, (w//z, h//z), interpolation=cv2.INTER_AREA), (0,0), s/z), (w, h)) if z > 1 else cv2.GaussianBlur(q, (0,0), s)
        ww = sm(v); c = sm(I*v[...,None])/np.maximum(ww, 1e-4)[...,None]
        a = np.clip(ww*2.5, 0, 1)*(1-wt); acc += c*a[...,None]; wt += a
    return acc/np.maximum(wt, 1e-4)[...,None]
paper = fill_paper()
hp = I-cv2.GaussianBlur(I, (0,0), 5)
best = None
for y in range(60, 520, 20):
    for x in range(100, 1250, 20):
        if not ink[y-24:y+104, x-24:x+104].any(): best = (y, x)
if best: 
    g = hp[best[0]:best[0]+80, best[1]:best[1]+80]; g = np.concatenate([np.concatenate([g, g[:, ::-1]], 1), np.concatenate([g[::-1], g[::-1, ::-1]], 1)], 0)
    paper = paper + np.tile(g, (h//160+1, w//160+1, 1))[:h, :w]

# --- un-mix ink from paper
diff = np.abs(I-paper).max(2); A = np.clip((diff-7)/55, 0, 1)
solid = cv2.morphologyEx((A > .8).astype(np.uint8), cv2.MORPH_CLOSE, K(3)) > 0; A[solid] = 1
F = np.clip((I-(1-A[...,None])*paper)/np.maximum(A, .05)[...,None], 0, 255)
tf = poly(TAG_FILL); A = np.maximum(A, tf); F = np.where((tf > .5)[...,None], I, F)

layers = {}
def save(name, a, col=F, pad=2, at=(0, 0)):
    a = np.clip(a, 0, 1); yy, xx = np.where(a > .02)
    if not len(yy): print('empty', name); return
    x0, x1, y0, y1 = max(xx.min()-pad,0), min(xx.max()+pad+1,a.shape[1]), max(yy.min()-pad,0), min(yy.max()+pad+1,a.shape[0])
    rgba = np.dstack([col[y0:y1, x0:x1], a[y0:y1, x0:x1]*255]).round().astype(np.uint8)
    cv2.imencode('.png', rgba)[1].tofile(f'{out}/{name}.png'); layers[name] = [int(x0)+at[0], int(y0)+at[1], int(x1-x0), int(y1-y0)]

# --- open blossoms flutter on their own; each belongs to the branch most of it sits on
fr = red & np.isin(label, list(PARTS)); fo = cv2.morphologyEx(fr.astype(np.uint8), cv2.MORPH_OPEN, K(5))
n2, l2, s2, c2 = cv2.connectedComponentsWithStats(cv2.morphologyEx(fo, cv2.MORPH_CLOSE, K(5)), connectivity=4)
# (only the top strip holds blossoms, so work on that part)
whole_page = (A, I, F, R, G, h); TOP = 440; A, I, F, R, G, l2 = [q[:TOP] for q in (A, I, F, R, G, l2)]; full_label, label, h = label, label[:TOP], TOP
flowers = {}; fl_full = np.zeros((h, w)); yy, xx = np.indices((h, w)).astype(np.float32)
def lobes(mask, c):
    """split one blossom into petals at the notches of its outline"""
    ang = np.degrees(np.arctan2(yy-c[1], xx-c[0])) % 360; rad = np.hypot(xx-c[0], yy-c[1]); prof = np.zeros(360, np.float32)
    np.maximum.at(prof, ang[mask].astype(int) % 360, rad[mask]); e = np.concatenate([prof]*3)
    e = np.convolve(np.maximum.reduce([np.roll(e, q) for q in range(-3, 4)]), np.hanning(17)/np.hanning(17).sum(), 'same')[360:720]
    cuts = []
    for t in np.argsort(e):
        side = lambda s: max(e[(t+s*q) % 360] for q in range(8, 50))
        if min(side(1), side(-1))-e[t] > 1.3 and all(min(abs(t-q), 360-abs(t-q)) > 38 for q in cuts): cuts.append(int(t))
    cuts.sort(); res = []
    for q in range(len(cuts)):
        a0, a1 = cuts[q], cuts[(q+1) % len(cuts)]; res.append(mask & (((ang-a0) % 360) < ((a1-a0) % 360)) & (rad > 3.2))
    tidy = []
    for p in res:         # one clean, smooth-edged piece per petal
        q = cv2.morphologyEx(p.astype(np.uint8), cv2.MORPH_OPEN, K(9)); n, l, st, _ = cv2.connectedComponentsWithStats(q)
        if n > 1: q = (l == 1+st[1:,4].argmax()).astype(np.float32); tidy.append((cv2.GaussianBlur(q, (0,0), 1.6) > .42) & p)
    return tidy
for k in range(1, n2):
    if s2[k,4] < 330: continue
    m = l2 == k; names, cnt = np.unique(label[m], return_counts=True); own = str(names[cnt.argmax()]) or 'arm'
    cs = [c for c, _ in BLOOMS if cv2.dilate(m.astype(np.uint8), K(5))[int(c[1]), int(c[0])]]
    if not cs: continue
    f = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, K(7)); fd = cv2.GaussianBlur(cv2.dilate(f, K(3)).astype(np.float32), (0,0), .7)
    near = cv2.dilate(f, K(5)) > 0; reddish = np.clip(((R-G)-25)/40, 0, 1); label[f > 0] = own
    a = np.where(f > 0, 1, np.minimum(A, reddish))*np.clip(fd*1.3, 0, 1)*near; col = np.where((A > .95)[...,None] | (f > 0)[...,None], I, F)
    fl_full = np.maximum(fl_full, a); dist = np.stack([np.hypot(xx-c[0], yy-c[1]) for c in cs]).argmin(0)
    for q, c in enumerate(cs):
        mine = near & (dist == q); nm = f'f{len(flowers)}'; whole = bool(min(np.hypot(c[0]-x, c[1]-y) for x, y in WHOLE) < 3)
        tuck = lambda b: a*np.clip(cv2.GaussianBlur((cv2.dilate(b.astype(np.uint8), K(3)) > 0).astype(np.float32), (0,0), .5)*1.25, 0, 1)
        ps = [] if whole else [p for p in lobes(mine, c) if (p & (f > 0)).sum() > 70]; base = mine.copy(); pn = []
        for p in ps:
            base &= ~p; pname = f'{nm}p{len(pn)}'; save(pname, tuck(p), col, 1); pn.append([pname, float(xx[p].mean()), float(yy[p].mean()), int(p.sum())])
        save(nm, tuck(base), col); flowers[nm] = dict(parent=own, c=[float(c[0]), float(c[1])], area=int((mine & (f > 0)).sum()), petals=pn, whole=whole)
        if whole:      # its own, larger ink stain
            S = 128; X, Y = int(c[0])-S//2, int(c[1])-S//2; mm = (mine & (f > 0))[Y:Y+S, X:X+S].astype(np.float32); r2 = np.random.default_rng(5)
            nz = lambda s: (lambda v: v/np.abs(v).max())(cv2.GaussianBlur(r2.standard_normal((S, S)).astype(np.float32), (0,0), s)); g2, g1 = np.indices((S, S)).astype(np.float32)
            mm = cv2.remap(mm, g1+nz(4)*8+nz(1.6)*3, g2+nz(4)*8+nz(1.6)*3, 1); so = cv2.GaussianBlur(mm, (0,0), 2.4); rim = np.clip(so-cv2.GaussianBlur(mm, (0,0), 7), 0, 1)[...,None]
            aa = np.clip(so*.55+rim[...,0]*.5+cv2.GaussianBlur(mm, (0,0), 9)*.35, 0, 1)*(1+.25*nz(2)); cc = np.array([24,22,158])*(1-rim*.6)+np.array([28,24,62])*rim*.6
            cv2.imencode('.png', np.dstack([cc, np.clip(aa, 0, 1)*255]).round().astype(np.uint8))[1].tofile(f'{out}/ink_{nm}.png')
rng0 = np.random.default_rng(7)
def noise(sig): q = cv2.GaussianBlur(rng0.standard_normal((h, w)).astype(np.float32), (0,0), sig); return q/q.std()
fl_all = np.clip(fl_full, 0, 1); near_fl = cv2.dilate((fl_all > .05).astype(np.uint8), K(5)) > 0
wob = noise(1.6)*.45+noise(4)*.5; stem = np.zeros((h, w)); gy, gx = np.indices((h, w)).astype(np.float32)
for _, strokes in BLOOMS:
    for pts, wa, wb in strokes:
        n = len(pts)-1
        for k in range(n):
            (ax, ay), (bx, by) = pts[k], pts[k+1]; dx, dy = bx-ax, by-ay; u = np.clip(((gx-ax)*dx+(gy-ay)*dy)/(dx*dx+dy*dy), 0, 1)
            r = (wa+(wb-wa)*(k+u)/n)/2; stem = np.maximum(stem, np.clip(r+wob*np.minimum(1, r/3)-np.hypot(gx-ax-u*dx, gy-ay-u*dy)+.5, 0, 1))
stem *= np.clip(fl_all*1.2, 0, 1); tone = np.clip(30+7*noise(1.1)+6*noise(3), 14, 70)[...,None]*np.array([.92, .98, 1.02])
rest = A*(1-fl_all); halo = (cv2.dilate((fl_all > .05).astype(np.uint8), K(9)) > 0) & (I.max(2) > 110) & (R-G < 80); rest = np.where(halo, 0, rest)      # no ghost outline when a petal is gone
Ab = np.maximum(rest, stem); m = (stem*(1-rest))[...,None]; Fb = F*(1-m)+tone*m
dk = ((Ab > .6) & (Fb.max(2) < 90)).astype(np.uint8); shut = cv2.morphologyEx(np.maximum(dk, (fl_all > .5).astype(np.uint8)), cv2.MORPH_CLOSE, K(7)) > 0
gap = shut & near_fl & (dk == 0) & (cv2.dilate(dk, K(7)) > 0) & ((fl_all > .5) | (R-G < 80)); gap = cv2.GaussianBlur(gap.astype(np.float32), (0,0), .5)      # close slivers between bark and blossom
Fb = Fb*(1-gap[...,None])+tone*gap[...,None]; Ab = np.maximum(Ab, gap)
top_a, top_f = Ab, Fb; A, I, F, R, G, h = whole_page; label = full_label; Ab = A.copy(); Fb = F.copy(); Ab[:TOP] = top_a; Fb[:TOP] = top_f
for grp in (PARTS, CHARM, COINS):
    for name, v in grp.items():
        kids = [k for k, q in grp.items() if q[0] == name]
        own = (label == name).astype(np.uint8)
        grow = own.copy(); near = cv2.dilate(own, K(9 if grp is PARTS else 5))
        for k in kids: grow |= (near & (label == k).astype(np.uint8))      # tuck under the child so joints never gap
        if v[0]: grow |= (cv2.dilate(own, K(3)) & (label == v[0]).astype(np.uint8))
        a = (Ab if grp is PARTS else A)*cv2.GaussianBlur(grow.astype(np.float32), (0,0), .5)
        save(name, a, Fb if grp is PARTS else F)

# --- background: remove moving ink but keep a short stub under each root joint
gone = region.copy()
gone[(cv2.dilate((gone > 0).astype(np.uint8), K(3)) > 0) & (label != '')] = 1
for grp in (PARTS, CHARM, COINS):
    for name, v in grp.items():
        if v[0] is None:
            
            stat = cv2.dilate(((label == '') & (A > .5) & ~loose_soft).astype(np.uint8), K(9))
            keep = stat*(np.hypot(*(np.indices((h, w))[::-1]-np.array(v[2])[:,None,None])) < (30 if name == 'arm' else 18 if grp is not CHARM else 5)); gone[keep > 0] = 0
gone[poly(H([(388,168),(940,255),(940,640),(560,640),(470,285),(388,225)])) > .5] = 1     # faint thread edges
box = np.zeros((h, w), bool); box[186:197, 655:695] = True; gone[box & (cv2.dilate((R-G > 30).astype(np.uint8), K(3)) > 0)] = 1
lx, ly = 666, 184; gone[ly-9:ly+9, 625:lx] = 1                                            # frame line under the blossom is re-laid below
gone = np.maximum(gone, loose_soft); gone = cv2.GaussianBlur(gone.astype(np.float32), (0,0), .8)[...,None]
bg = I*(1-gone)+paper*gone
# carry the frame line on beneath the blossom it emerges from
L = 34; seg = I[ly-7:ly+4, lx+1:lx+1+L][:, ::-1]; ramp = np.clip(np.linspace(0, 1.6, L), 0, 1)[None,:,None]
bg[ly-7:ly+4, lx+1-L:lx+1] = seg*ramp+bg[ly-7:ly+4, lx+1-L:lx+1]*(1-ramp)

# --- red string: lift it off in short overlapping pieces, then mend what was behind it
strings = []; rg = R-G; wipe = np.zeros((h, w), np.uint8); runs = {}; gy, gx = np.indices((h, w)).astype(np.float32)
for sname, (way, amp, delay) in STRINGS.items():
    P = np.array(way, float)
    dense = lambda P, st: (lambda d: np.stack([np.interp(np.linspace(0, d[-1], max(3, int(round(d[-1]/st))+1)), d, P[:,q]) for q in (0, 1)], 1))(np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    normals = lambda P: (lambda t: np.stack([-t[:,1], t[:,0]], 1)/np.hypot(*t.T)[:,None])(np.gradient(P, axis=0))
    for reach in (12, 7, 6):                       # settle the rough path onto the middle of the painted stroke
        P = dense(P, 4); N = normals(P); q = np.arange(-reach, reach+.1, .5); sx, sy = [(P[:,k,None]+N[:,k,None]*q).astype(np.float32) for k in (0, 1)]
        wt = np.clip(cv2.remap(rg.astype(np.float32), sx, sy, 1)-45, 0, 90)+.01; off = (wt*q).sum(1)/wt.sum(1); off[wt.max(1) < 5] = 0
        off = np.convolve(np.pad(off, 3, 'edge'), np.ones(7)/7, 'valid'); off[[0, -1]] *= .5; P = P+N*off[:,None]
    band = np.zeros((h, w), np.uint8); cv2.polylines(band, [np.int32(np.round(P*16))], False, 1, 19 if sname == 'c' else 15, cv2.LINE_8, 4)
    hold = np.zeros((h, w), np.uint8)
    for e in ((P[0], P[-1]) if sname in 'de' else (P[0],)): cv2.circle(hold, (int(e[0]), int(e[1])), 15, 1, -1)      # leave a stub at each anchored end
    wipe |= (1-hold) & band & (cv2.dilate((rg > 26).astype(np.uint8), K(5))); runs[sname] = (P, band, dense, normals)
wide = cv2.dilate(wipe, K(11))
cross = np.zeros((h, w), bool)
for y0, y1, xa in ((1276, 1298, 717), (1316, 1345, 717), (1738, 1776, 735)): wipe[y0:y1, xa:800] = wide[y0:y1, xa:800]; cross[y0:y1, xa:800] = True      # include the pale rim where it crosses a frame
def mended(m):                                  # carry each frame line across the gap from the brushwork on either side
    m = m.copy(); nz = noise(1.0)
    for y in np.where((wipe.astype(bool) & cross).any(1))[0]:
        xs = np.where(wipe[y] & cross[y])[0]; a, b = xs[0], xs[-1]+1; le, ri = bg[y, a-4:a-1].mean(0), bg[y, b+1:b+4].mean(0)
        u = np.linspace(0, 1, b-a)[:,None]; row = le*(1-u)+ri*u; le_ok = y > 1300; row = row if le_ok else paper[y, a:b]*(1-u**.6)+ri*u**.6; m[y, a:b] = row+nz[y, a:b, None]*np.where(row.max(1) < 140, 9, 1.5)[:,None]
    return np.clip(m, 0, 255)
greys = cv2.GaussianBlur(cv2.dilate(((np.abs(I-paper).max(2) > 24) & (rg < 26) & (wipe == 0)).astype(np.uint8), K(9)).astype(np.float32), (0,0), 2)[...,None]; greys = np.where(cross[...,None], 1, greys)
mend = cv2.inpaint(np.clip(bg, 0, 255).astype(np.uint8), wipe*255, 5, cv2.INPAINT_TELEA).astype(np.float32); mend = mended(mend); soft = cv2.GaussianBlur(cv2.dilate(wipe, K(3)).astype(np.float32), (0,0), .7)[...,None]
was = bg.copy(); bg = bg*(1-soft)+(mend*greys+paper*(1-greys))*soft
sa = np.clip((rg-20)/62, 0, 1); SF = np.clip((was-(1-sa[...,None])*bg)/np.maximum(sa, .08)[...,None], 0, 255)
near = {}                                       # where two strands run side by side, each keeps only its own half
for q in runs: ln = np.ones((h, w), np.uint8); cv2.polylines(ln, [np.int32(np.round(runs[q][0]*16))], False, 0, 1, cv2.LINE_8, 4); near[q] = cv2.distanceTransform(ln, cv2.DIST_L2, 5)
def pull(sname, u, total, t):      # how much of the ball's travel this piece follows, and how far it turns per px
    if sname in 'de': return 0, 0
    a = .5; v = min(max((u-a)/(1-a), 0), 1); return v*v*(3-2*v), np.degrees(-t[1]*6*v*(1-v)/((1-a)*total))
SF = np.clip(np.where((cross & (bg.max(2) < 150))[...,None], np.array([32, 34, 172])+6*noise(1.2)[...,None], SF), 0, 255)      # plain thread colour where black frame showed through
for sname, (P, band, dense, normals) in runs.items():
    _, amp, delay = STRINGS[sname]; Q = dense(P, 4); QN = normals(Q); total = np.hypot(*np.diff(Q, axis=0).T).sum(); half = .5 if sname in 'abc' else 1
    cuts = np.r_[np.linspace(0, half, max(2, round(total*half/64))+1), np.linspace(half, 1, max(1, round(total*(1-half)/44))+1)[1:]] if half < 1 else np.linspace(0, 1, round(total/60)+1)      # few, long pieces: each one costs time on every frame
    at = np.round(cuts*(len(Q)-1)).astype(int); E, NN = Q[at], QN[at]; n = len(E)-1; sgn = 1 if NN[n//2] @ [1, -.6] > 0 else -1
    for k in range(n):
        A0, B0 = E[k], E[k+1]; e0, e1 = A0-NN[k]*13, A0+NN[k]*13; g0, g1 = B0-NN[k+1]*13, B0+NN[k+1]*13; t = (B0-A0)/np.hypot(*(B0-A0))*1.3
        run = slice(at[k], at[k+1]+1); lo = Q[run].min(0)-24; ox, oy = max(0, int(lo[0])), int(lo[1]); win = np.s_[oy:oy+124, ox:ox+124]; pm = np.zeros((124, 124), np.uint8)
        cv2.fillPoly(pm, [np.int32(np.round((np.array([e1-t, *(Q[run]+QN[run]*13)[1:-1], g1+t, g0+t, *(Q[run]-QN[run]*13)[1:-1][::-1], e0-t])-[ox, oy])*16))], 255, cv2.LINE_AA, 4); bw = cv2.dilate(band[win], K(3)); pm = pm[:bw.shape[0], :bw.shape[1]]
        piece = pm/255.*bw; u = (cuts[k]+cuts[k+1])/2; c = (A0+B0)/2; nv = np.array([-(B0-A0)[1], (B0-A0)[0]]); nv = nv/np.hypot(*nv)*sgn
        nm = f'y{sname}{k}'; mate = {'a':'b', 'b':'a'}.get(sname); piece = piece*(near[sname][win] <= near[mate][win]+.6) if mate else piece
        save(nm, piece*sa[win], SF[win], 1, (ox, oy))
        if nm in layers: strings.append([nm, *[round(float(v), 2) for v in (*c, *(nv*amp*np.sin(np.pi*u)), np.degrees(amp*np.pi/total*np.cos(np.pi*u))*sgn, delay+.5*u, *pull(sname, u, total, (B0-A0)/np.hypot(*(B0-A0))))]])

np.savez(out+'/state.npz', bg=bg, A=A, F=F, paper=paper)      # cat.py picks up from here

# --- black surround -> transparent
dark = (I.max(2) < 40).astype(np.uint8); ff = np.zeros((h+2, w+2), np.uint8)
Z = lambda p: [(x/1.85+1000, y/1.85+1800) for x, y in p]
dark[poly(Z([(60,100),(560,100),(520,232),(300,244),(214,262),(150,262),(0,250)])) > .5] = 0       # the cat's own black fur
paw = np.zeros((h, w), bool); paw[1930:1995, 1070:1118] = True                                     # keep an ink outline on the paw
dark[paw & (cv2.dilate((I.max(2) > 90).astype(np.uint8), K(7)) > 0)] = 0
for p in [(0,0),(w-1,0),(0,h-1),(w-1,h-1),(w//2,h-1),(0,h//2),(w-1,h//2)]:
    if dark[p[1], p[0]]: cv2.floodFill(dark, ff, p, 2)
alpha = 1-np.clip(cv2.GaussianBlur((dark == 2).astype(np.float32), (0,0), 1.0)*2-0.2, 0, 1)
cv2.imencode('.png', np.dstack([np.clip(bg, 0, 255), alpha*255]).round().astype(np.uint8))[1].tofile(f'{out}/bg.png')

# --- petal sprites and their ink stains
rng = np.random.default_rng(3); sp = []
for i, k in enumerate(petals):
    x, y, ww, hh, ar = st[k]; m = cv2.dilate((lab == k).astype(np.uint8), K(5)).astype(np.float32)
    save(f'p{i}', A*np.clip(cv2.GaussianBlur(m, (0,0), .8)*1.3, 0, 1)); layers[f'p{i}'] += [float(cen[k][0]), float(cen[k][1])]
    if i in (1, 3, 5):
        S = 96; mm = np.zeros((S, S), np.float32); c = (lab == k)[y:y+hh, x:x+ww].astype(np.float32); oy, ox = (S-hh)//2, (S-ww)//2; mm[oy:oy+hh, ox:ox+ww] = c
        nz = lambda s: (lambda q: q/np.abs(q).max())(cv2.GaussianBlur(rng.standard_normal((S, S)).astype(np.float32), (0,0), s))
        gy, gx = np.indices((S, S)).astype(np.float32); mm = cv2.dilate(mm, K(7))
        mm = cv2.remap(mm, gx+nz(4)*7+nz(1.6)*3, gy+nz(4)*7+nz(1.6)*3, 1); soft = cv2.GaussianBlur(mm, (0,0), 2.2); rim = np.clip(soft-cv2.GaussianBlur(mm, (0,0), 6), 0, 1)
        a = np.clip(soft*.5+rim*.5+cv2.GaussianBlur(mm, (0,0), 8)*.35, 0, 1)*(1+.25*nz(2)); col = np.ones((S, S, 3))*np.array([24, 22, 158]); col = col*(1-rim[...,None]*.6)+np.array([28,24,62])*rim[...,None]*.6
        cv2.imencode('.png', np.dstack([col, np.clip(a, 0, 1)*255]).round().astype(np.uint8))[1].tofile(f'{out}/ink{len(sp)}.png'); sp.append(i)
json.dump(dict(size=[w, h], layers=layers, flowers=flowers, strings=strings), open(out+'/layers.json', 'w'), indent=1)
print(len(layers), 'layers;', len(flowers), 'blossoms;', {k:(v['parent'],len(v['petals'])) for k,v in flowers.items()}, 'grain', best)
