"""Lift the numbers and activity dots out of the artwork so update.py can place live ones. Run after cat.py."""
import sys, os, json, cv2, numpy as np
from parts import *
here = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[1]
I = cv2.imdecode(np.fromfile(here+'/design.webp', np.uint8), 1).astype(np.float32); J = json.load(open(out+'/layers.json')); LY = J['layers']
page = cv2.imdecode(np.fromfile(out+'/bg.png', np.uint8), -1); red = I[...,2]-I[...,1]; K = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
def save(name, rgba): cv2.imencode('.png', np.clip(rgba, 0, 255).round().astype(np.uint8))[1].tofile(f'{out}/{name}.png'); LY[name] = [0, 0, rgba.shape[1], rgba.shape[0]]

# ---- activity dots
gx0, gy0, gx1, gy1 = 100, 1056, 1310, 1224; R = red[gy0:gy1, gx0:gx1]; n, lab, st, cen = cv2.connectedComponentsWithStats((R > 60).astype(np.uint8))
dots = [(st[i][4], i) for i in range(1, n) if st[i][4] > 40]; c = np.array([cen[i] for _, i in dots])+[gx0, gy0]
kx = np.round((c[:,0]-GRID[0])/GRID[2]-.5); ky = np.round((c[:,1]-GRID[1])/GRID[3]-.5)
print('dots', len(dots), 'areas', sorted(int(a) for a, _ in dots)); print('grid fit x', np.polyfit(kx+.5, c[:,0], 1).round(2), 'y', np.polyfit(ky+.5, c[:,1], 1).round(2))
levels = {1: (40, 60), 2: (60, 150), 3: (150, 260), 4: (260, 999)}
for lv, (lo, hi) in levels.items():
    pick = [i for a, i in sorted(dots) if lo <= a < hi]; pick = [pick[j] for j in np.linspace(0, len(pick)-1, min(3, len(pick))).round().astype(int)]
    for q, i in enumerate(pick):
        x, y, w, h, _ = st[i]; x, y, w, h = x+gx0-3, y+gy0-3, w+6, h+6; own = (lab[y-gy0:y-gy0+h, x-gx0:x-gx0+w] == i).astype(np.uint8); near = cv2.dilate(own, K(5)); full = np.zeros_like(own); cv2.drawContours(full, cv2.findContours(own, 0, 2)[0], -1, 1, -1); core = cv2.erode(full, K(3))
        px = I[y:y+h, x:x+w]; a = np.maximum(np.clip((red[y:y+h, x:x+w]-10)/170, 0, 1)*near, core); save(f'dot{lv}{"abc"[q]}', np.dstack([np.where(core[...,None] > 0, px, [8, 8, 200]), a*255]))
mask = np.zeros(red.shape, np.uint8); mask[gy0:gy1, gx0:gx1] = cv2.dilate(np.isin(lab, [i for _, i in dots]).astype(np.uint8), K(9))
bg = page[..., :3].astype(np.float32); step = GRID[2]; todo = mask > 0
for k in (1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6):              # borrow the same spot from a neighbouring empty cell
    M = np.float32([[1, 0, k*step], [0, 1, 0]]); src = cv2.warpAffine(bg, M, red.shape[::-1]); busy = cv2.warpAffine((mask > 0).astype(np.float32), M, red.shape[::-1])
    use = todo & (busy < .01); use[:, :gx0+12] = 0; use[:, gx1-12:] = 0; bg[use] = src[use]; todo &= ~use
print('dot pixels left', int(todo.sum()))

# ---- the three result lines
INK = np.float32([24, 26, 128]); tx0, tx1 = 1104, 1332; paperc = np.median(I[735:775, 1110:1320].reshape(-1, 3), 0); T = np.zeros(red.shape, np.uint8)
for b in BASE: T[b-22:b+7, tx0:tx1] = cv2.dilate((red[b-22:b+7, tx0:tx1] > 20).astype(np.uint8), K(7))
bg = cv2.inpaint(bg.round().astype(np.uint8), T, 4, cv2.INPAINT_TELEA); page[..., :3] = np.where((mask > 0)[...,None] | (T > 0)[...,None], bg, page[..., :3])
def glyph(name, x0, x1, base):
    x0 -= 1; x1 += 1
    px = I[base-21:base+7, x0:x1]; a = np.clip((paperc[1]-px[...,1])/(paperc[1]-INK[1]), 0, 1); a = np.where(a < .06, 0, a); save(name, np.dstack([np.broadcast_to(INK, px.shape), a*255])); LY[name][0] = 1      # one px of soft edge each side
cols = lambda b: [(int(s[0])+tx0, int(s[-1])+tx0+1) for s in np.split(np.where((red[b-20:b+3, tx0:tx1] > 45).any(0))[0], np.where(np.diff(np.where((red[b-20:b+3, tx0:tx1] > 45).any(0))[0]) > 1)[0]+1)]
for b in BASE: print(b, cols(b), 'rows', np.where((red[b-22:b+7, tx0:tx1] > 60).any(1))[0][[0, -1]]+b-22)
for name, (x0, x1, b) in GLYPHS.items(): glyph(name, x0, x1, b)

S = 8; rng = np.random.default_rng(2)                            # digits the artwork never needed, in the same square pen
P = {'0': [[(0,0),(1,0),(1,2),(0,2),(0,0)]], '2': [[(0,0),(1,0),(1,1),(0,1),(0,2),(1,2)]], '3': [[(0,0),(1,0),(1,2),(0,2)],[(.15,1),(1,1)]], '5': [[(1,0),(0,0),(0,1),(1,1),(1,2),(0,2)]],
     '6': [[(1,0),(0,0),(0,2),(1,2),(1,1),(0,1)]], '8': [[(0,0),(1,0),(1,2),(0,2),(0,0)],[(0,1),(1,1)]], '9': [[(1,1),(0,1),(0,0),(1,0),(1,2),(0,2)]]}
for d, lines in P.items():
    w, h = 16, 28; m = np.zeros((h*S, w*S), np.uint8); q = lambda p: (int((3.1+p[0]*9.8)*S), int((4.8+p[1]*7.3)*S)); half = lambda v: 4.1 if abs(v[1]) > abs(v[0]) else 3.5
    for l in lines:
        pts = [q(p) for p in l]
        for k, (a, b) in enumerate(zip(pts, pts[1:])):
            v = np.array(b)-a; u = v/np.hypot(*v)*S; t = half(v)*S/2; nrm = np.array([-u[1], u[0]])/S*t; e0, e1 = 1.7+rng.uniform(0, .5), 1.7+rng.uniform(0, .5)
            cv2.fillPoly(m, [np.int32([a-u*e0+nrm, b+u*e1+nrm, b+u*e1-nrm, a-u*e0-nrm])], 255)
    nz = cv2.GaussianBlur(rng.standard_normal(m.shape).astype(np.float32), (0,0), S*.55); nz /= nz.std(); e = cv2.GaussianBlur(m.astype(np.float32)/255, (0,0), S*.45)+nz*.09
    a = cv2.resize((e > .5).astype(np.float32), (w, h), interpolation=cv2.INTER_AREA); a = cv2.GaussianBlur(a, (0,0), .45); save('n'+d, np.dstack([np.broadcast_to(INK, (h, w, 3)), a*255*.96])); LY['n'+d][0] = 1

# ---- "GitHub Stats" -> "Git Stats": lift out "Hub" and close up both halves, brushed highlight included
y0, y1, half = 1012, 1059, 40; was = page[y0:y1, :, :3].astype(np.float32); now = was.copy(); clean = np.load(out+'/state.npz')['paper'][y0:y1].astype(np.float32)
fade = lambda x, a, b: np.clip((x-a)/(b-a), 0, 1)[None, :, None]; X = np.arange(was.shape[1], dtype=np.float32); wipe_ = fade(X, 519, 525)*fade(-X, -889, -883); now = now*(1-wipe_)+clean*wipe_
moved = np.concatenate([np.roll(was, half, 1)[:, :670], np.roll(was, -half, 1)[:, 670:]], 1); put = fade(X, 560, 566)*fade(-X, -848, -842); now = now*(1-put)+moved*put
seam = np.interp(X[664:677], [664, 676], [0, 1])[None, :, None]; blank = moved[:, 664:677].min(2) > 150; join = moved[:, 663:664]*(1-seam)+moved[:, 677:678]*seam; ok = (moved[:, 663].min(1) > 150) & (moved[:, 677].min(1) > 150)
now[:, 664:677] = np.where((blank & ok[:, None])[..., None], join, now[:, 664:677]); page[y0:y1, :, :3] = np.clip(now, 0, 255).round()

cv2.imencode('.png', page)[1].tofile(out+'/bg.png'); json.dump(J, open(out+'/layers.json', 'w'), indent=1)
