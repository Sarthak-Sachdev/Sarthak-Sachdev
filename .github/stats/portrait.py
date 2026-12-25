"""The living portrait: a soft wave glides over it, the characters melt into others and back, and the picture stays the same.

The browser gets five still layers and four things that move, because that is the cheapest way to be smooth (measured: drawing the letters
themselves again for every frame costs more than ten times as much):
  still   outlines, emblem, headband, eyes: they never change
  rest    the characters that change, as they are at rest, seen between the waves
  twins   for each of them another character with about the same amount of ink, seen inside a wave
  glow    the irises, brighter; fades in and out
  lit     the line in the headband in green; a soft light sweeps over it
Without motion, before it starts and after it ends, you see still + rest: the plain picture."""
import base64, io, json, math, os, random
from PIL import Image, ImageChops, ImageDraw, ImageFont

FIRST, SECONDS = .6, 62                   # when the waves start and how long they run; SECONDS = 0 keeps the portrait still
SPEED, WAVE, ZONE, ANGLE = 80, 260, 135, 35      # pixels per second; from one wave to the next; how wide a wave is; direction (0 = right, 90 = down)
GLINTS, GLINT_FIRST, GLINT_EVERY = 8, 1.6, 8     # how often the eyes glow, when for the first time, seconds from one to the next
UP, STAY, DOWN = .5, .2, .7               # seconds the eyes need
LINE_AFTER, SWEEP, READ = .7, 1.1, 1.3    # the line: start after the eyes, seconds for the light to pass over it, seconds it stays readable
SEED = 9                                  # chosen by checking every row: nothing readable appears by accident

# Random letters must not spell anything: no vowels, nothing that looks like one, never the same twin twice in a row, and around @ (an "a" to a reader)
# only characters that make no words with it. Each must also weigh about the same as the original (within 16 % for the heavy ones), or the picture flickers.
TWINS = {'#': 'X92V5%K7', '@': 'WM8&H', '%': '5X92V', '+': '*=<>r', '*': '+=<>r', '=': '*<>+', 'o': 'nxvz', 'x': 'vznr',
         ';': '!~":', ':': ';,-', '.': ",'"}
LIVES = {'dark': 'hmdstn', 'light': 'hmdstnb'}      # colour keys that take part; the dark headband is already made of words
GLOW = {'dark': {'g': '#a3ffab', 'G': '#5fff75'}, 'light': {'g': '#14c246', 'G': '#0da539'}}      # the irises at their brightest
BOLD = 4                                  # how much bolder, in samples of the fine grid
LIT = {'dark': '#7ee787', 'light': '#1f883d'}       # the green line; on white dark enough to read (contrast 4.5 to 1)
SHARP, FINE = 3, 4                        # the layers are drawn for screens of this density (phones: 3), each pixel from FINE x FINE samples
HALF = {'dark': .595, 'light': .6}         # how visible both characters are halfway, so that the two together weigh as much as one: see balance()
HERE = os.path.dirname(os.path.abspath(__file__))


def cells(theme):
    """The grid: (row, column, colour key, character, its twin or None)."""
    g = json.load(open(f'{HERE}/portrait-{theme}.json')); C, I, W, H = g['chars'], g['ink'], g['cols'], g['rows']; R, out, left = random.Random(SEED), [], {}
    for r in range(H):
        for c in range(W):
            ch, q = C[r][c], I[r][c]
            if ch == ' ': continue
            alike = sum(C[y][x] == ch and I[y][x] == q for y, x in ((r, c + 1), (r, c - 1), (r + 1, c), (r - 1, c)) if 0 <= y < H and 0 <= x < W)
            twin = None                   # an outline, or something that never changes
            if q in LIVES[theme] and ch in TWINS and alike: twin = R.choice([x for x in TWINS[ch] if x != left.get((r, c - 1))]); left[r, c] = twin
            out.append((r, c, q, ch, twin))
    return g, out


def pen(g):
    """The font at the size of a cell in the fine grid, and where a baseline lies in it."""
    k = SHARP*FINE; cw, high = g['w']*k/g['cols'], g['h']*k/g['rows']
    return ImageFont.truetype(f'{HERE}/fonts/JetBrainsMono-{g.get("weight", "Regular")}.ttf', cw/.6, layout_engine=ImageFont.Layout.BASIC), cw, high, g.get('baseline', .76)*high


def weight(g, ch, bold=0, done={}):
    """How much ink a character has, in fully black samples."""
    if (ch, bold) not in done:
        font, cw, high, base = pen(g); m = Image.new('L', (round(cw*2), round(high*2)), 0); ImageDraw.Draw(m).text((cw/2, high/2 + base), ch, font=font, fill=255, anchor='ls', stroke_width=bold)
        done[ch, bold] = sum(i*n for i, n in enumerate(m.histogram()))/255
    return done[ch, bold]


def match(g, ch, twin):
    """(extra boldness, opacity) with which the twin weighs exactly as much as the original."""
    goal = weight(g, ch); bold = next((b for b in range(4) if weight(g, twin, b) >= goal), 3); return bold, min(1, goal/weight(g, twin, bold))


def mask(g, letters):
    """[(row, column, character, boldness, opacity)] as a coverage picture in the final size."""
    font, cw, high, base = pen(g); m = Image.new('L', (g['w']*SHARP*FINE, g['h']*SHARP*FINE), 0); d = ImageDraw.Draw(m)
    for r, c, ch, bold, see in letters: d.text((round(c*cw), round(r*high + base)), ch, font=font, fill=round(255*see), anchor='ls', stroke_width=bold)
    return m.reduce(FINE).point([round(v/17)*17 for v in range(256)])      # 16 shades of edge are plenty and make the files a third smaller


def draw(g, letters):
    """[(row, column, character, colour, boldness, opacity)] as an <image>, no larger than needed. One mask per colour, so letters never mix with a background."""
    picture = Image.new('RGBA', (g['w']*SHARP, g['h']*SHARP), (0, 0, 0, 0))
    for colour in sorted({x[3] for x in letters}):
        m = mask(g, [(r, c, ch, bold, see) for r, c, ch, q, bold, see in letters if q == colour]); part = Image.new('RGBA', m.size, colour); part.putalpha(m); picture = Image.alpha_composite(picture, part)
    x1, y1, x2, y2 = picture.getbbox(); x1, y1, x2, y2 = x1//SHARP, y1//SHARP, -(-x2//SHARP), -(-y2//SHARP); b = io.BytesIO()
    picture.crop((x1*SHARP, y1*SHARP, x2*SHARP, y2*SHARP)).save(b, 'WEBP', lossless=True, quality=100, method=6)
    return f'<image x="{x1}" y="{y1}" width="{x2 - x1}" height="{y2 - y1}" href="data:image/webp;base64,{base64.b64encode(b.getvalue()).decode()}"/>'


def balance(theme):
    """The visibility at which two half-faded layers together are as heavy as one of them. Used once, to find HALF."""
    import numpy as np
    g, grid = cells(theme); a, b = (np.asarray(mask(g, x), float)/255 for x in ([(r, c, ch, 0, 1) for r, c, q, ch, t in grid if t], [(r, c, t, *match(g, ch, t)) for r, c, q, ch, t in grid if t]))
    low, high = .4, .8
    for _ in range(20): v = (low + high)/2; low, high = (v, high) if (1 - (1 - v*a)*(1 - v*b)).sum() < a.sum() else (low, v)
    return round(v, 3), round(b.sum()/a.sum(), 4)


num = lambda v: f'{v:.4f}'.rstrip('0').rstrip('.')
smooth = lambda x: x*x*x*(x*(6*x - 15) + 10)       # from 0 to 1 without a jerk at either end


def times(name, seconds, wait=0, how='cubic-bezier(.45,0,.55,1)'):
    """One animation per glint, soft at both ends. Never use steps() for motion: they do not line up with the screen, so some frames stand still and others jump."""
    return ','.join(f'{name} {num(seconds)}s {how} {num(GLINT_FIRST + GLINT_EVERY*i + wait)}s' for i in range(GLINTS))


def portrait(theme):
    g, grid = cells(theme); W, H, ink = g['w'], g['h'], g['palette']; line = [x for x in grid if x[2] == 'L']
    head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
    if not SECONDS: return head + draw(g, [(r, c, ch, ink[q], 0, 1) for r, c, q, ch, t in grid]) + '</svg>\n'
    layers = dict(still=draw(g, [(r, c, ch, ink[q], 0, 1) for r, c, q, ch, t in grid if t is None]), rest=draw(g, [(r, c, ch, ink[q], 0, 1) for r, c, q, ch, t in grid if t]),
                  twins=draw(g, [(r, c, t, ink[q], *match(g, ch, t)) for r, c, q, ch, t in grid if t]), glow=draw(g, [(r, c, ch, GLOW[theme][q], BOLD, 1) for r, c, q, ch, t in grid if q in 'gG']),
                  lit=draw(g, [(r, c, ch, LIT[theme], 0, 1) for r, c, q, ch, t in line]))
    fade = lambda name, x1, x2, stops, more='': f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{num(x1)}" x2="{num(x2)}" y1="0" y2="0"{more}>' + ''.join(f'<stop offset="{num(o)}" stop-color="#fff" stop-opacity="{num(v)}"/>' for o, v in stops) + '</linearGradient>'
    # the waves: one long ribbon, turned by ANGLE, that is pulled across the picture once
    a = math.radians(ANGLE); across, top, tall = W*math.cos(a) + H*math.sin(a), -W*math.sin(a) - 2, W*math.sin(a) + H*math.cos(a) + 4
    waves = math.floor((SECONDS*SPEED - across - ZONE)/WAVE) + 1; long = waves*WAVE; path = across + long - (WAVE - ZONE) + 4; z = ZONE/WAVE
    power = math.log(HALF[theme])/math.log(.5); ease = lambda up: [(i/5, smooth(i/5 if up else 1 - i/5)**power) for i in range(6)]
    front, back = [(1 - z*x/3, v) for x, v in ease(True)], [(1 - z*(2 + x)/3, v) for x, v in ease(False)]      # fade in over a third of the wave, stay, fade out
    inside = sorted(front + back); outside = sorted([(1 - z*x/3, v) for x, v in ease(False)] + [(1 - z*(2 + x)/3, v) for x, v in ease(True)])
    strip = lambda x, w, fill: f'<rect x="{num(x)}" y="{num(top)}" width="{num(w)}" height="{num(tall)}" fill="{fill}"/>'
    mask = lambda name, x: f'<mask id="{name}" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}" style="mask-type:alpha"><g transform="rotate({ANGLE})"><g class="w">{x}</g></g></mask>'
    defs = (fade('a', -WAVE, 0, outside, ' spreadMethod="repeat"') + fade('b', -WAVE, 0, inside, ' spreadMethod="repeat"')
            + mask('rest', strip(-1, across + 3, '#fff') + strip(-long, long, 'url(#a)') + strip(-long - across - 3, across + 4, '#fff')) + mask('twins', strip(-long, long, 'url(#b)')))
    # the light on the line: a strip with two soft ends, longer than the line
    cw, high = W/g['cols'], H/g['rows']; x1, wide = min(x[1] for x in line)*cw - 1, len(line)*cw + 2; y1 = line[0][0]*high - 1; soft = 48; light = wide + 2*soft
    defs += (fade('c', 0, light, [(soft/light*o, smooth(o)) for o in (0, .25, .5, .75, 1)] + [(1 - soft/light*o, smooth(o)) for o in (1, .75, .5, .25, 0)])
             + f'<mask id="line" maskUnits="userSpaceOnUse" x="{num(x1)}" y="{num(y1)}" width="{num(wide)}" height="{num(high + 2)}" style="mask-type:alpha"><g transform="translate({num(x1 - light)} {num(y1)})"><rect class="l" width="{num(light)}" height="{num(high + 2)}" fill="url(#c)"/></g></mask>')
    eyes, shine, total = UP + STAY + DOWN, 2*SWEEP + READ, path/SPEED
    css = ('@media (prefers-reduced-motion:no-preference){'
           f'@keyframes w{{to{{transform:translate({num(path)}px)}}}}.w{{animation:w {num(total)}s linear {FIRST}s}}'
           f'@keyframes e{{{num(100*UP/eyes)}%,{num(100*(UP + STAY)/eyes)}%{{opacity:1}}}}.e{{animation:{times("e", eyes)}}}'
           f'@keyframes l{{{num(100*SWEEP/shine)}%,{num(100*(SWEEP + READ)/shine)}%{{transform:translate({num(light - soft)}px)}}to{{transform:translate({num(2*light)}px)}}}}.l{{animation:{times("l", shine, LINE_AFTER)}}}}}')
    return (f'{head}<style>{css}</style><defs>{defs}</defs>{layers["still"]}'
            f'<g mask="url(#rest)">{layers["rest"]}</g><g mask="url(#twins)">{layers["twins"]}</g><g class="e" opacity="0">{layers["glow"]}</g><g mask="url(#line)">{layers["lit"]}</g></svg>\n')
