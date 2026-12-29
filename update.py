"""Refresh the live parts of the banner: merged/open counts and the combined GitHub + GitLab activity map.
Uses only public data and the Python standard library. Usage: python update.py"""
import datetime as dt, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

GITHUB, GITLAB, GITLAB_HOST = 'aryanchettripkt-eng', 'Zenless1', 'https://code.videolan.org'
LINES = [('gitlab', 'videolan/vlc'), ('gitlab', 'videolan/vlc-android'), ('github', 'openfoodfacts')]     # top to bottom
LEVELS = (1, 3, 10, 25)                  # activities in a day needed for each dot size
WEEKS = 26
here = os.path.dirname(os.path.abspath(__file__)); BANNER, SAVED = here+'/assets/profile-wind.svg', here+'/stats.json'

def get(url):
    head = {'User-Agent': 'profile-readme-refresh'}; token = os.environ.get('GITHUB_TOKEN')
    if token and url.startswith('https://api.github.com/'): head['Authorization'] = 'Bearer '+token
    for wait in (3, 10, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=40) as r: return r.read().decode(), r.headers
        except Exception:
            if wait is None: raise
            time.sleep(wait)

def github_days():
    page = get(f'https://github.com/users/{GITHUB}/contributions')[0]
    cells = {}
    for td in re.findall(r'<td[^>]*data-date=[^>]*>', page): cells[re.search(r'\bid="([^"]+)"', td)[1]] = re.search(r'data-date="([^"]+)"', td)[1]
    tips = re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>\s*([\d,]+|No) contribution', page)
    if len(cells) < 300 or len(tips) < 300: raise ValueError('GitHub calendar page has changed')
    return {cells[i]: int(n.replace(',', '')) for i, n in tips if n != 'No' and i in cells}
def gitlab_days(): return {d: int(n) for d, n in json.loads(get(f'{GITLAB_HOST}/users/{GITLAB}/calendar.json')[0]).items()}
def count(where, name, state):
    if where == 'gitlab':
        q = f'scope=all&author_username={GITLAB}&per_page=1&state='+{'merged': 'merged', 'open': 'opened'}[state]
        return int(get(f'{GITLAB_HOST}/api/v4/projects/{urllib.parse.quote(name, safe="")}/merge_requests?{q}')[1]['X-Total'])
    r = json.loads(get('https://api.github.com/search/issues?per_page=1&q='+urllib.parse.quote_plus(f'type:pr author:{GITHUB} org:{name} is:{state}'))[0])
    if r['incomplete_results']: raise ValueError('GitHub search timed out')
    return r['total_count']

def collect(old):
    jobs = {'github_days': github_days, 'gitlab_days': gitlab_days}
    for w, n in LINES:
        for s in ('merged', 'open'): jobs[f'{n} {s}'] = lambda w=w, n=n, s=s: count(w, n, s)
    new = {}
    with ThreadPoolExecutor(4) as pool:
        for k, j in {k: pool.submit(f) for k, f in jobs.items()}.items():
            try: new[k] = j.result()
            except Exception as e:                   # one site being down must not blank the banner
                print(f'::warning::{k}: {type(e).__name__}: {e} - keeping the last known value')
                if k not in old: raise
                new[k] = old[k]
    return new

def draw(svg, st, today):
    width = {k: float(v) for k, v in re.findall(r'<image id="live-(\w+)" data-w="([\d.]+)"', svg)}
    gx, gy, sx, sy = map(float, re.search(r'data-grid="([^"]+)"', svg)[1].split()); base = [float(v) for v in re.search(r'data-base="([^"]+)"', svg)[1].split()]
    out = []
    for (_, name), y, room in zip(LINES, base, (220, 220, 209)):
        x, row = 0, ''
        for word in (str(st[name+' merged']), 'merged', str(st[name+' open']), 'open'):
            for g in ('n'+c for c in word) if word.isdigit() else (word,): row += f'<use href="#live-{g}" x="{x:.1f}"/>'; x += width[g]+1.2
            x += 9.8
        out.append(f'<g transform="translate(1110 {y:g}) scale({min(1, room/(x-11)):.3f})">{row}</g>')
    first = today-dt.timedelta(days=(today.weekday()+1) % 7+7*(WEEKS-1))          # weeks start on Sunday, this week is the last column
    for i in range((today-first).days+1):
        day = str(first+dt.timedelta(days=i)); n = st['github_days'].get(day, 0)+st['gitlab_days'].get(day, 0); lv = sum(n >= k for k in LEVELS)
        if lv: out.append(f'<use href="#live-dot{lv}{"abc"[(i*7+i//7) % 3]}" x="{gx+sx*(i//7+.5):.1f}" y="{gy+sy*(i % 7+.5):.1f}"/>')
    a, rest = svg.split('<!--live-->'); return a+'<!--live-->'+''.join(out)+'<!--/live-->'+rest.split('<!--/live-->')[1]

if __name__ == '__main__':
    old = json.load(open(SAVED, encoding='utf8')) if os.path.exists(SAVED) else {}
    st = collect(old); today = dt.datetime.now(dt.timezone.utc).date()
    svg = open(BANNER, encoding='utf8', newline='').read(); new = draw(svg, st, today)
    if new != svg: open(BANNER, 'w', encoding='utf8', newline='').write(new)
    if st != old: open(SAVED, 'w', encoding='utf8', newline='\n').write(json.dumps(st, indent=1, sort_keys=True)+'\n')
    print('banner updated' if new != svg else 'no change'); print({k: v if isinstance(v, int) else f'{len(v)} days, {sum(v.values())} activities' for k, v in st.items()})
