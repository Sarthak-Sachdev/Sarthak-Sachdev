"""Shared kit. Text becomes outlined glyphs (<use> of <path>), so it looks identical everywhere and needs no font on the viewer's machine.

  s = Sheet(384, 420)                         # viewBox size; background stays transparent
  s.text(x, baseline_y, 'string', size=18, fill='#f0f6fc', weight='Regular', cls='')   # advance is 0.6*size per character
  s.grid(json_grid)                           # an ASCII-art grid stretched over the whole sheet (see portrait-dark.json)
  s.raw('<rect .../>'); s.css('.a{...}')      # anything else
  s.save('out.svg')
CLI:  python3 kit.py grid IN.json OUT.svg
"""
import json, os, sys
from html import escape
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
FONTS=os.path.join(os.path.dirname(os.path.abspath(__file__)),'fonts'); UPM=1000; ADV=600
_f={}
def font(w):
    if w not in _f: t=TTFont(f'{FONTS}/JetBrainsMono-{w}.ttf'); _f[w]=(t,t.getGlyphSet(),t.getBestCmap())
    return _f[w]
num=lambda v:('%.2f'%v).rstrip('0').rstrip('.') or '0'
class Sheet:
    def __init__(s,w,h,label=''): s.w,s.h,s.label,s.defs,s.body,s.styles=w,h,label,{},[],[]
    def glyph(s,ch,weight):
        k=(ch,weight)
        if k not in s.defs:
            t,gs,cm=font(weight)
            if ord(ch) not in cm: raise ValueError(f'glyph {ch!r} is not in the font')
            p=SVGPathPen(gs,ntos=lambda v:str(round(v))); gs[cm[ord(ch)]].draw(p); s.defs[k]=(f'g{len(s.defs):x}',p.getCommands())
        return s.defs[k][0]
    def text(s,x,y,string,size,fill,weight='Regular',cls='',sx=None):
        """Baseline text. sx overrides the horizontal scale (used by grids to fill the exact width)."""
        k=size/UPM; kx=(sx or k); u=''.join(f'<use href="#{s.glyph(c,weight)}" x="{i*ADV}"/>' for i,c in enumerate(string) if c!=' ')
        if u: s.body.append(f'<g{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} fill="{fill}" transform="matrix({kx:.5g} 0 0 {-k:.5g} {num(x)} {num(y)})">{u}</g>')
    def grid(s,g,x=0,y=0,w=None,h=None,row_cls=None):
        """Each row is one <g>; runs of one ink colour share a <g fill>. Cell = w/cols by h/rows; glyph size follows the cell width."""
        w,h=w or s.w,h or s.h; C,R=g['cols'],g['rows']; cw,chh=w/C,h/R; k=cw/ADV; wt=g.get('weight','Regular'); asc=g.get('baseline',.76)
        assert len(g['chars'])==R and all(len(r)==C for r in g['chars']), 'chars must be rows x cols'
        for r,(row,ink) in enumerate(zip(g['chars'],g['ink'])):
            by={}
            for c,ch in enumerate(row):
                if ch!=' ': by.setdefault(ink[c],[]).append(f'<use href="#{s.glyph(ch,wt)}" x="{c*ADV}"/>')
            if not by: continue
            inner=''.join(f'<g fill="{g["palette"][key]}">{"".join(u)}</g>' for key,u in by.items()); cl=f' class="{row_cls(r)}"' if row_cls else ''
            s.body.append(f'<g{cl} transform="matrix({k:.5g} 0 0 {-k:.5g} {num(x)} {num(y+(r+asc)*chh)})">{inner}</g>')
    def raw(s,x): s.body.append(x)
    def css(s,x): s.styles.append(x)
    def svg(s):
        d=''.join(f'<path id="{i}" d="{p}"/>' for i,p in s.defs.values()); st=f'<style>{"".join(s.styles)}</style>' if s.styles else ''
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.w} {s.h}" width="{s.w}" height="{s.h}">{st}<defs>{d}</defs>{"".join(s.body)}</svg>\n'
    def save(s,p): open(p,'w').write(s.svg()); return len(s.svg())
if __name__=='__main__' and sys.argv[1:2]==['grid']:
    g=json.load(open(sys.argv[2])); s=Sheet(g['w'],g['h']); s.grid(g); print(sys.argv[3],s.save(sys.argv[3]),'bytes')
