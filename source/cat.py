"""Cut the sleeping cat and the ball of yarn into layers. Run after cut.py, with the same layers folder."""
import sys, os, json, cv2, numpy as np
from parts import *
here = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[1]; X0, Y0, X1, Y1 = 900, 1780, 1370, 2000; cut = np.s_[Y0:Y1, X0:X1]
I = cv2.imdecode(np.fromfile(here+'/design.webp', np.uint8), 1).astype(np.float32)[cut]; z = np.load(out+'/state.npz'); bg, A, F, paper = [z[k][cut].astype(np.float32) for k in ('bg', 'A', 'F', 'paper')]
h, w = I.shape[:2]; gy, gx = np.indices((h, w)).astype(np.float32); gx += X0; gy += Y0; rg = I[...,2]-I[...,1]; J = json.load(open(out+'/layers.json')); layers = J['layers']
K = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n)); G = lambda m, s: cv2.GaussianBlur(np.float32(m), (0,0), s); rng = np.random.default_rng(4)
def noise(s): q = G(rng.standard_normal((h, w)), s); return q/q.std()
def poly(p): m = np.zeros((h, w), np.uint8); cv2.fillPoly(m, [np.int32(np.round((np.array(p)-[X0, Y0])*16))], 255, cv2.LINE_AA, 4); return m/255.
def save(name, a, col):
    a = np.clip(a, 0, 1); yy, xx = np.where(a > .02); x0, x1, y0, y1 = max(xx.min()-2,0), min(xx.max()+3,w), max(yy.min()-2,0), min(yy.max()+3,h)
    cv2.imencode('.png', np.dstack([np.clip(col[y0:y1, x0:x1], 0, 255), a[y0:y1, x0:x1]*255]).round().astype(np.uint8))[1].tofile(f'{out}/{name}.png'); layers[name] = [int(x0)+X0, int(y0)+Y0, int(x1-x0), int(y1-y0)]
sil = {k: poly(v) for k, v in CAT.items()}; dil = lambda m, n: cv2.dilate((m > .5).astype(np.uint8), K(n)) > 0; ero = lambda m, n: cv2.erode((m > .5).astype(np.uint8), K(n)).astype(np.float32)
fur = np.array([220, 232, 243], np.float32); ink = np.array([24, 26, 28], np.float32); inkA = np.where(rg > 34, 0, A)

# ball of yarn; the side tucked behind the paw is rebuilt from the ball's own windings, turned round and shaded
bx, by, br = BALL; rad = np.hypot(gx-bx, gy-by); ang = np.degrees(np.arctan2(gy-by, gx-bx))
hidden = (dil(sil['head'], 5) | dil(sil['paw'], 7) | ((rg < 45) & (I.max(2) < 150) & (gx > 1004))) & (rad < br+4); redA = np.clip((rg-20)/62, 0, 1)
truly = hidden.copy(); hidden |= (ang > -30) & (ang < 58) & (rad > 29) & (rad < br+4)
ballA = np.where(rad < br-5, 1, redA*np.clip(br+3.5-rad, 0, 1)); ballC = np.where(((rad < br-5) | (redA > .9))[...,None], I, np.clip((I-(1-redA[...,None])*paper)/np.maximum(redA, .15)[...,None], 0, 255))
turned = lambda q, d: cv2.warpAffine(np.float32(q), cv2.getRotationMatrix2D((bx-X0, by-Y0), d, 1.06), (w, h)); srcA, srcC, seen = ballA, ballC, np.float32(~hidden); left = hidden.copy(); shade = np.interp(ang, [-40, 0, 80], [1, .86, .7])[...,None]
nA, nC = ballA.copy(), ballC.copy()
for d in (-100, -120, -128, -92, -84):
    use = left & (turned(seen, d) > .99); nA = np.where(use, turned(srcA, d), nA); nC = np.where(use[...,None], turned(srcC, d)*shade, nC); left &= ~use
nA = np.where(left, 0, nA)
mix = np.where(truly, 1, np.where(rad > br-7, hidden, np.clip(G(hidden, 1.5)*1.6-.3, 0, 1)*(cv2.erode(np.float32(~truly), K(3)))+0)); mix = np.where(nA > 0, mix, np.float32(truly | (hidden & (rad > br-7))))[...,None]
ballA = np.where(mix[...,0] > .5, nA, ballA); ballC = ballC*(1-mix)+nC*mix
ballA = np.where(hidden, ballA*np.clip(np.interp(ang, [-30, 0, 45, 90], [40.5, 40.5, 39.5, 38])+.5-rad, 0, 1), ballA)      # keep the rebuilt side round
save('ball', ballA, ballC)

def cutout(name, solid, reach):                  # opaque fur inside, soft brush edge outside
    core = ero(sil[name], solid); m = np.maximum(G(core, .7), inkA*G(dil(sil[name], reach), .5))
    col = np.where((inkA > .02)[...,None] & (cv2.dilate(core, K(3)) < .5)[...,None], F, I); return m, np.where((rg > 34)[...,None], fur, col)
onpaper = cv2.imdecode(np.fromfile(out+'/bg.png', np.uint8), -1)[cut][..., 3]/255.; save('body', inkA*G(sil['body'] > .5, .5)*onpaper, F)      # not the black surround past the tail
hm, hc = cutout('head', 5, 3); whisk = poly([(1096,1880),(1148,1878),(1148,1899),(1122,1900),(1100,1904)]); hm = np.maximum(hm, inkA*whisk)
eyes = np.zeros((h, w), np.float32)
for (ex, ey), tilt, half in EYES: cv2.ellipse(eyes, ((ex-X0, ey-Y0), (half*2+4, 11), tilt), 1, -1)
eyes = G(eyes, .8); save('lids', inkA*eyes, F); save('head', hm, hc*(1-eyes[...,None])+fur*eyes[...,None])
am, ac = cutout('paw', 5, 3); am = am*G(dil(ero(am > .3, 4), 6), .5);      # drop stray flecks
edge = ((sil['paw'] > .5) & (ero(sil['paw'], 7) < .5) & (gx < 1034) & (rg > 14)); eg = G(edge, .6)[...,None]
save('paw', np.maximum(am, eg[...,0]), ac*(1-eg)+ink*eg); lm, lc = cutout('leg', 3, 1); save('leg', lm, lc)

# clean paper behind all of them, with the bit of ground line they were hiding
gone = np.maximum.reduce([dil(sil['head'], 9)*1., dil(sil['paw'], 7)*1., ((rad < br+1.5) | ((rad < br+6) & (rg > 14)))*1., (sil['body'] > .5)*np.clip(cv2.dilate(inkA, K(5))*3, 0, 1), dil(whisk, 3)*1.])
gone = gone*(1-ero(sil['leg'], 1))*(1-(gy > 1939))*(1-((gx > 1108) & (gy > 1932))); gone = G(gone, .7)[...,None]; bg = bg*(1-gone)+paper*gone
gl = np.interp(gx, [945, 962, 990, 1012, 1050, 1092], [1930, 1932.5, 1936.6, 1938.2, 1939, 1940]); th = np.interp(gx, [935, 955, 1000, 1040, 1092], [4, 2.6, 1.5, 1.2, 1.8])
la = np.clip(th+noise(1.5)*.7-np.abs(gy-gl)+.5, 0, 1)*np.clip((gx-940)/14, 0, 1)*(gx < 1094)*(1-ero(sil['leg'], 1)); la = G(la, .7)[...,None]*np.clip(.72+.2*noise(3), .3, .95)[...,None]; bg = bg*(1-la)+ink*la

# the resting leg's own outline, normally covered by chin and forearm, so no pale seam opens when they move
sh = dil(sil['leg'], 9) & (sil['leg'] < .5) & ((ero(sil['head'], 5) > 0) | (ero(sil['paw'], 5) > 0) | ((I.max(2) < 95) & (rg < 34) & (gx < 1135) & (gy < 1939))); sh = G(sh, .9)[...,None]*.92; bg = bg*(1-sh)+ink*sh

page = cv2.imdecode(np.fromfile(out+'/bg.png', np.uint8), -1); page[Y0:Y1, X0:X1, :3] = np.clip(bg, 0, 255).round().astype(np.uint8)
cv2.imencode('.png', page)[1].tofile(out+'/bg.png'); json.dump(J, open(out+'/layers.json', 'w'), indent=1)
