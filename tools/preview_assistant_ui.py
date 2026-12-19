"""Illustrative views from the actual presentation rectangles and theme commands.
Uses substitute Open Sans and generated sample data. This does not launch Live.
"""
from pathlib import Path
import math,sys,random
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from assistant_ui import make_ui_patch, boxes, COMPACT, EXPANDED, SOURCES,WIDTH,THEMES

S=3
def rect(r):
    x,y,w,h=r
    return (round(x*S),round(y*S),round((x+w)*S-1),round((y+h)*S-1))
def rgb(c):
    return tuple(round(float(i)*255) for i in c[:3])
@lru_cache(None)
def font(size,bold):
    return ImageFont.truetype('/usr/share/fonts/truetype/open-sans/OpenSans-'+('Bold' if bold else 'Regular')+'.ttf',round(size*S))

def render(p,t,page):
    v=boxes(p)
    height={'device':169,'monitor':COMPACT,'sources':SOURCES}.get(page,EXPANDED)
    w=360 if page=='device' else WIDTH
    view=Image.new('RGB',(w*S,height*S),'#'+THEMES[t]['bg'])
    d=ImageDraw.Draw(view)
    prefix={'device':['ui-device-palette-','asrc-root-palette-'],'sources':['palette-']}.get(page,['ui-palette-'])
    lookup={o.get('varname'):k for k,o in v.items() if o.get('presentation')}
    colors={}
    for pre in prefix:
        for cmd in v[pre+str(t)]['text'].split(', '):
            a=cmd.split()
            if a[:2]==['script','send'] and a[3].endswith('color'):colors.setdefault(lookup[a[2]],{})[a[3]]=rgb(a[4:])
    adv=page=='advanced'
    hidden={k for k,o in v.items() if o.get('hidden')}
    if 'ui-page-0' in v:
        for cmd in v['ui-page-'+str(int(adv))]['text'].split(', '):
            _,mode,name=cmd.split()
            (hidden.add if mode=='hide' else hidden.discard)(lookup[name])
    demo={'state-text':'Aproape de grilă','clock-text':'Sincronizat cu Ableton','count-text':'128',
          'delta-text':'−17.5 ms','sign-caption':'Mai devreme','status-mark':'●','level-text':'−14.3 dB',
          'beat-level':'−6.2 dB','grid-ui':'1/4','gatedb':'−32','redms':'100','offsetms':'84.20',
          'voice-gain':'2×','beat-gain':'1×','tests-text':'Teste: 4','limit-text':'Abatere maximă a grilei: ±300 ms',
          'api-text':'Oprirea automată este disponibilă.',
          'level-feedback':'Semnal peste prag. Atacurile se verifică separat.',
          'beat-type':'4 · Instrumental','beat-channel':'Post Mixer',
          'take-coach-message':'Ultima înregistrare · Ai intrat uneori devreme, alteori târziu.',
          'mode':'Intrare live','track_type':'Ext. In','track_channel':'1/2','main_type':'No Input',
          'main_channel':'—','reference_type':'4 · Instrumental','reference_channel':'Post Mixer',
          'state':'Analiză live fără înregistrare','profile':'Compensarea este valabilă pentru sursele alese în această sesiune.',
          'aq-status':'Microfonul pare să capteze instrumentalul.','aq-timing-count':'Atacuri după filtrare: 96',
          'aq-timing-last':'Ultima abatere: −17.5 ms','aq-timing-status':'Grilă 1/4 · Analiză în curs'}
    if adv:demo['settings-heading']='Setări avansate'
    for k,title in [('early','Devreme · măsura 7'),('late','Târziu · măsura 11')]:
        for suffix in ('button','loop'): hidden.discard('take-replay-'+k+'-'+suffix)
        hidden.add('take-replay-'+k+'-label')
        demo['take-replay-'+k+'-button']=title
    if page=='monitor':
        demo['take-coach-message']=v['take-coach-message']['text']
        hidden.update(k for k in v if k.startswith('take-replay-'))
    if 'take-replay-early-loop-text-1' in v:demo['take-replay-early-loop']=v['take-replay-early-loop-text-1']['text']
    on={'enabled','auto-calibrate','take-coach-toggle'}
    if page=='monitor':on.discard('take-coach-toggle')
    if t:on.add('theme')
    if page in ('basic','advanced'):on.add('settings')
    if adv:on.add('advanced')
    if page=='advanced':on.add('autostop')
    rng=random.Random(137)
    for k in sorted(colors,key=lambda k: 0 if k.endswith('canvas') else 1 if v[k]['maxclass']=='panel' else 2):
        o,c=v[k],colors[k]
        x,y,b,h=o['presentation_rect']
        if k in hidden or y>=height:continue
        pos=rect([x,y,b,h])
        cls=o['maxclass']
        if cls=='panel':
            d.rounded_rectangle(pos,radius=S*o['rounded'],fill=c['bgfillcolor'])
            continue
        if cls=='live.scope~':
            d.rounded_rectangle(pos,radius=S*o['rounded'],fill=c['bgcolor'])
            for pixel in range(int(b*S)):
                q=pixel/S
                if k=='grid-scope':
                    if (q-8)%(b/10)<1.6:
                        d.line((x*S+pixel,y*S,x*S+pixel,(y+h)*S-1),fill=c['linecolor'])
                    continue
                if k=='voice-scope':
                    env=.019+sum(a*math.exp(-max(0,q-q0)/scale) for q0,a,scale in [(6,.32,10),(56,.5,14),(77,.25,6),(108,.8,17),(131,.29,5),(201,.93,21),(227,.5,13),(264,.75,12),(301,.29,6),(368,.36,9),(397,.8,16),(420,.32,9),(467,.9,12)] if q>=q0)
                else:env=.31+.28*math.exp(-(q%51.2)/9)+.09*math.sin(q*.33)+.12*math.sin(q*.12)
                amp=max(1,env*(.3+rng.random()*.75)*h*S*.47)
                cy=S*(y+h*.5)
                d.line((x*S+pixel,cy-amp,x*S+pixel,cy+amp*(.65+rng.random()*.5)),fill=c['linecolor'])
            continue
        if cls=='multislider':
            d.rectangle(pos,fill=c['bgcolor'])
            d.rectangle(rect([x if k=='input-meter' else x+b*.47,y,b*.73 if k=='input-meter' else 2,h]),fill=c['slidercolor'])
            continue
        label=demo.get(k,o.get('texton' if k in on else 'text',''))
        fg=c['textcolor']
        if k in ['status-mark','state-text','delta-text']:fg='#'+THEMES[t]['beat']
        if k=='level-feedback':fg='#'+THEMES[t]['voice']
        align=o.get('textjustification',0)
        if cls=='textbutton':
            align=1
            if k in on:fg=c['textoncolor']
            d.rounded_rectangle(pos,radius=S*o['rounded'],fill=c['bgoncolor' if k in on else 'bgcolor'])
        elif cls!='comment':
            d.rounded_rectangle(pos,radius=3*S,fill=c.get('bgfillcolor') or c.get('bgcolor') or c['activebgcolor'])
            if cls=='umenu':
                xp=x+b-14
                d.polygon([(S*(xp+dx),S*(y+h/2+dy)) for dx,dy in [(-4,-2),(4,-2),(0,2)]],fill=c['elementcolor'])
            elif cls in ('flonum','number'):
                d.polygon([(S*(x+dx),S*(y+h/2+dy)) for dx,dy in [(5,-4),(5,4),(9,0)]],fill=c['tricolor'])
            if not align:x+=10
        f=font(o['fontsize'],o.get('fontface',0))
        if k=='status-mark':
            f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',int(o['fontsize']*S))
        if k=='take-coach-message':
            lines=['']
            for word in label.split():
                proposed=(lines[-1]+' '+word).strip()
                if f.getlength(proposed)/S>b-8:lines.append(word)
                else:lines[-1]=proposed
            for i,line in enumerate(lines):
                d.text((round((x+3)*S),round((y+10+17*i)*S)),line,fill=fg,font=f,anchor='lm')
            continue
        length=f.getlength(label)/S
        if length>b-5: print(page,k,round(length,1),b,label)
        px=[x+3,x+(b-length)/2,x+b-length-3][align]
        d.text((round(px*S),round((y+h*.5)*S)),label,fill=fg,font=f,anchor='lm')
    return view

if __name__=='__main__':
    dest=Path(sys.argv[1])
    dest.mkdir(exist_ok=True,parents=True)
    root=make_ui_patch()['patcher']
    for page in ['monitor','basic','advanced','sources','device']:
        p=root if page=='device' else boxes(root)['asrc-popup' if page=='sources' else 'popup']['patcher']
        for t in (0,1):
            img=render(p,t,page)
            img.resize(tuple(round(i/S*1.25) for i in img.size),Image.Resampling.LANCZOS).save(dest/f'{page}{t}.png')
