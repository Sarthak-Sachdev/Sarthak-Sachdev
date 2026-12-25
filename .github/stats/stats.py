#!/usr/bin/env python3
"""The year in code and the contributions, in the characters of the portrait:   python3 stats.py OUTDIR      writes six pictures

GitHub runs this once a day (see stats.yml), so the numbers stay true. It asks GitHub through `gh`; if that fails, nothing is written.
  city-*           one tower per day, taller = more contributions
  year-*           the numbers; the big one is typeset from the dates of the active days
  contributions-*  one tile per day; a comet flies through it
Everything is complete without motion. The light and the comet run for about a minute, like the portrait."""
import json, os, random, subprocess, sys
from datetime import date
from kit import Sheet
from portrait import draw, num, smooth

LOGIN = 'Sarthak-Sachdev'
START, PASS, TIMES = 1, 10, 6              # seconds until the comet and the light start, seconds for one flight, how many flights
LEVELS = ['NONE', 'FIRST_QUARTILE', 'SECOND_QUARTILE', 'THIRD_QUARTILE', 'FOURTH_QUARTILE']
THEMES = {                                 # days: empty, then GitHub's four levels, the busiest in the gold of the headband
    'dark': dict(ink='#f0f6fc', soft='#c9d1d9', muted='#9198a1', body='#d8dfe6', code='#636c76', eye='#7ee787', lit='#d2ffd6',
                 days=['#30363d', '#238636', '#2ea043', '#56d364', '#e3b341'], side=['', '#175c27', '#1f6f30', '#3a9145', '#9a7521']),
    'light': dict(ink='#1f2328', soft='#424a53', muted='#59636e', body='#363d45', code='#a5aeb8', eye='#1a7f37', lit='#0b4f20',
                  days=['#c4ccd4', '#4ac26b', '#2da44e', '#1a7f37', '#bf8700'], side=['', '#2c9a4b', '#1f7f3a', '#115c26', '#8a6100']),
}
TILE = ['.', '+', '*', '%', '#']           # one character per level; no letters, so nothing readable appears by accident
SHINE = '$&@%#*+='
QUERY = '''query($login:String!){user(login:$login){contributionsCollection{totalCommitContributions totalPullRequestContributions
  contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}}}'''


def fetch():
    r = subprocess.run(['gh', 'api', 'graphql', '-f', f'query={QUERY}', '-f', f'login={LOGIN}'], capture_output=True, text=True)
    if r.returncode: sys.exit(f'GitHub did not answer, nothing changed: {r.stderr.strip()}')
    return json.loads(r.stdout)['data']['user']['contributionsCollection']


def digest(c):
    """days: [(week, weekday, date, count, level)], and the numbers of the panel."""
    cal = c['contributionCalendar']
    days = [(w, d['weekday'], date.fromisoformat(d['date']), d['contributionCount'], LEVELS.index(d['contributionLevel'])) for w, week in enumerate(cal['weeks']) for d in week['contributionDays']]
    run = streak = 0
    for *_, n, _ in days: run = run + 1 if n else 0; streak = max(streak, run)
    return dict(days=days, total=cal['totalContributions'], active=sum(d[3] > 0 for d in days), streak=streak, best=max(days, key=lambda d: (d[3], d[2])),
                commits=c['totalCommitContributions'], pulls=c['totalPullRequestContributions'], today=days[-1][2])


day = lambda d: f'{d.day} {d:%b}'
many = lambda n, word: f'{n} {word}' + 's'*(n != 1)


def motion(s, lit, band, extra=''):
    """`lit` lies on top of the picture and shows only inside a soft light that crosses it; one still layer and one moving strip, as in the portrait."""
    stops = ''.join(f'<stop offset="{num(i/10)}" stop-color="#fff" stop-opacity="{num(smooth(1 - abs(i/5 - 1)))}"/>' for i in range(11))
    s.raw(f'<linearGradient id="s">{stops}</linearGradient><mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{s.w}" height="{s.h}" style="mask-type:alpha">'
          f'<rect class="x" x="{-band}" width="{band}" height="{s.h}" fill="url(#s)"/></mask><g mask="url(#m)">{lit}</g>')
    s.css(f'@media (prefers-reduced-motion:no-preference){{@keyframes x{{to{{transform:translate({s.w + band}px)}}}}.x{{animation:x {PASS}s linear {START}s {TIMES}}}{extra}}}')


def city(t, y):
    P, s = THEMES[t], Sheet(384, 330); cols, rows = 72, 40; g = dict(w=s.w, h=s.h, cols=cols, rows=rows, weight='Medium'); cell, R = {}, random.Random(9)
    top = max(1, y['best'][3]); roof = 0, 0
    for w, d, when, n, level in sorted(y['days'], key=lambda x: (x[1], -x[0])):        # back to front: nearer towers cover the ones behind
        x, base = 3 + w + d, 22 + 2*d
        if not n: cell[base, x] = '.', P['days'][0], 0; continue
        high = 2 + round(18*n/top)
        for r in range(base - high, base + 1):
            for i in range(2):
                cell[r, x + i] = ('=' if r == base - high else '#/'[i]), P['days' if i == 0 or r == base - high else 'side'][level], 1
        if when == y['best'][2]: roof = x + 1, base - high
    s.raw(draw(g, [(r, c, ch, colour, 0, 1) for (r, c), (ch, colour, _) in cell.items()]))
    if y['best'][3]:
        text = f'{day(y["best"][2])}: {y["best"][3]}'; wide = len(text)*8.4
        s.text(min(s.w - wide, max(0, roof[0]*s.w/cols - wide/2)), roof[1]*s.h/rows - 8, text, 14, P['days'][4], 'Medium')
    s.text(20, 296, 'one tower per day', 14, P['muted']); s.text(20, 316, 'taller = more', 14, P['muted'])
    towers = [(r, c, R.choice(SHINE), P['lit'], 0, 1) for (r, c), (_, _, up) in cell.items() if up]
    if towers: motion(s, draw(g, towers), 130)
    return s


SEGMENTS = dict(zip('0123456789', ('abcdef', 'bc', 'abged', 'abgcd', 'fgbc', 'afgcd', 'afgedc', 'abc', 'abcdefg', 'abcdfg')))


def digit(ch):
    """9 x 12 cells with 3-cell stems, like the letters of the name."""
    on = SEGMENTS[ch]; area = dict(a=(0, 2, 0, 9), g=(5, 7, 0, 9), d=(10, 12, 0, 9), f=(0, 7, 0, 3), b=(0, 7, 6, 9), e=(5, 12, 0, 3), c=(5, 12, 6, 9))
    return [[any(k in on and r1 <= r < r2 and c1 <= c < c2 for k, (r1, r2, c1, c2) in area.items()) for c in range(9)] for r in range(12)]


def year(t, y):
    P, s = THEMES[t], Sheet(440, 330); X, cw, rh = 20, 5.8, 9
    s.text(X, 26, '~/', 18, P['muted']); s.text(X + 21.6, 26, 'year-in-code', 18, P['eye'], 'Medium')
    # shortcut: up to 4 digits fit beside the words, make the cells smaller from 10000 contributions on
    glyphs = [digit(c) for c in str(y['total'])]; grid = [sum((g[r] + [False] for g in glyphs), []) for r in range(12)]
    dates = ''.join(f'{d[2]:%d%m}.' for d in y['days'] if d[3]) or '.'; i = 0
    s.raw(f'<g transform="matrix(1 0 {-.5*cw/rh:.4f} 1 {X + 6*cw:.2f} 48)"><path fill="{P["body"]}" d="'
          + ''.join(f'M{c*cw:.2f} {r*rh:.2f}h{cw + .3:.2f}v{rh + .3:.2f}h-{cw + .3:.2f}z' for r, row in enumerate(grid) for c, on in enumerate(row) if on) + '"/>')
    for r, row in enumerate(grid):
        line = ''
        for on in row: line += dates[i % len(dates)] if on else ' '; i += on
        s.text(0, (r + .5)*rh + 3.4, line, cw/.6, P['code'], 'Medium')
    s.raw('</g>'); x = X + (len(grid[0]) + 6)*cw + 8
    for k, word in enumerate(('contributions', 'in the last', '12 months')): s.text(x, 84 + 26*k, word, 18, P['ink' if k == 0 else 'soft'], 'Medium' if k == 0 else 'Regular')
    best = y['best']
    facts = [('active days', str(y['active'])), ('longest streak', many(y['streak'], 'day')), ('best day', f'{day(best[2])}, {best[3]}' if best[3] else 'still to come'),
             ('public commits', str(y['commits'])), ('public PRs', str(y['pulls']))]
    for k, (label, value) in enumerate(facts): s.text(X, 202 + 28*k, label, 18, P['muted']); s.text(X + 16*10.8, 202 + 28*k, value, 18, P['ink'], 'Medium')
    return s


def contributions(t, y):
    P, s = THEMES[t], Sheet(824, 230); X, Y, W, H = 20, 66, 784, 126; dx, dy = W/53, H/7
    s.text(X, 26, '~/', 18, P['muted']); s.text(X + 21.6, 26, 'contributions', 18, P['eye'], 'Medium')
    updated = f'updated {day(y["today"])} {y["today"].year}'; s.text(X + W - len(updated)*8.4, 26, updated, 14, P['muted'])
    # a tile is 3 x 2 characters, with one empty column and row to the next
    g = dict(w=W, h=H, cols=53*4, rows=7*3, weight='Bold'); R = random.Random(9)
    tiles = [(3*d + r, 4*w + c, level) for w, d, _, _, level in y['days'] for r in (0, 1) for c in (0, 1, 2)]
    place = lambda image: f'<g transform="translate({X} {Y})">{image}</g>'
    s.raw(place(draw(g, [(r, c, TILE[v], P['days'][v], 0, 1) for r, c, v in tiles])))
    last = -9
    for w, d, when, *_ in y['days']:
        if when.day <= 7 and d == 0 and w - last > 2 and w < 51: s.text(X + w*dx, Y - 12, f'{when:%b}', 14, P['muted']); last = w
    x = X
    for word, colour in [('one tile per day', P['muted']), ('less', P['muted'])] + [(TILE[v]*3, P['days'][v]) for v in range(5)] + [('more', P['muted'])]:
        s.text(x, 218, word, 14, colour, 'Bold' if len(word) == 3 else 'Regular'); x += len(word)*8.4 + (28 if len(word) > 9 else 10)
    motion(s, place(draw(g, [(r, c, R.choice(SHINE) if v else ':', P['lit'] if v else P['muted'], 0, 1) for r, c, v in tiles])), 150,
           f'@keyframes y{{to{{transform:translateY({num(H - dy)}px)}}}}.y{{animation:y {num(PASS/6)}s cubic-bezier(.37,0,.63,1) {START}s {TIMES*6} alternate}}')
    # the comet: every character flies the same path, each a little later than the one before it
    for i, ch in enumerate('@#*+=-:..'):
        wait = f'style="animation-delay:{num(START + i*.06)}s"'
        s.raw(f'<g class="x" {wait}><g class="y" {wait}>'); s.text(-75 - 3*i, Y + 13, ch, 20 - i, P['ink' if i < 2 else 'eye'], 'Bold'); s.raw('</g></g>')
    return s


def check():
    days = [dict(date=f'2026-08-{i + 1:02}', weekday=(i + 6) % 7, contributionCount=n, contributionLevel=LEVELS[min(n, 4)]) for i, n in enumerate((1, 0, 2, 3, 1, 0, 3))]
    y = digest(dict(totalCommitContributions=1, totalPullRequestContributions=0, contributionCalendar=dict(totalContributions=10, weeks=[dict(contributionDays=days)])))
    assert (y['active'], y['streak'], y['best'][2].day, y['today'].day) == (5, 3, 7, 7), y


def main(out):
    check(); y = digest(fetch())
    files = {f'{f.__name__}-{t}.svg': f(t, y).svg() for t in THEMES for f in (city, year, contributions)}      # all of them first, so a failure writes nothing
    os.makedirs(out, exist_ok=True)
    for name, svg in files.items(): open(f'{out}/{name}', 'w').write(svg); print(f'{name:26s}{len(svg)/1000:7.1f} KB')


if __name__ == '__main__': main(sys.argv[1])
