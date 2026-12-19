"""Presentation variant built from the unmodified public Assistant 0.2.69.

Run python assistant_ui.py [--output DIRECTORY]. No runtime scripts, new
connections, signal processing or changes to Live parameter definitions.
"""
import argparse
import hashlib
import json
from pathlib import Path
import assistant_clarity
import build
from studio_ui import rgba, STATES

BASE_SHA = '636197d3273de9f440de308dae622b8fa1885fe9c2af5b1d3c65732cf850b749'
VERSION = '0.2.70'
NAME = 'Vocal_Timing_Monitor_Asistent_Ritm_Vocal_Semnal_v'+VERSION.replace('.', '_')
WIDTH, COMPACT, EXPANDED, SOURCES = 688, 430, 796, 782
# The two themes use the same semantic roles, including a separate colour
# for the reference waveform. Beat (timing success) is independent of it.
THEMES = [
    dict(bg='15181C', surface='242A32', plot='101317', field='303740', line='414953',
         text='F0F3F6', muted='B3BEC9', voice='6DE2C9', reference='A9B6FF',
         beat='76E2B1', amber='FFCA77', red='FF938B', primary='74E7CE',
         ink='0F302B', on='235047', on_text='A2F7DB', warn='FFD082', warn_text='402608',
         nav='373F4A', nav_text='F5F7FA', subtle='2B3039', hover='A9F6E5'),
    dict(bg='EFF3F6', surface='FBFCFD', plot='F0F4F7', field='E1E9EF', line='BBC9D3',
         text='17222C', muted='4D5C6B', voice='006359', reference='404DA0',
         beat='08694A', amber='764000', red='AE302E', primary='006E61',
         ink='FFFFFF', on='C5EBE1', on_text='005245', warn='8E5000', warn_text='FFFFFF',
         nav='D7E2EA', nav_text='192D40', subtle='E0E8EF', hover='00564E')
]
PALETTES = [{k:rgba(v) for k,v in colors.items()} for colors in THEMES]


def boxes(p):
    return {w['box']['id']: w['box'] for w in p['boxes']}


def color_string(c):
    return ' '.join(f'{v:.6f}' for v in c)


class View:
    """Map visual roles onto native Max controls and their existing theme messages."""
    def __init__(self, p):
        self.p, self.b, self.roles = p, boxes(p), {}
        for attr in ('bgcolor','editing_bgcolor','locked_bgcolor'):
            p[attr] = PALETTES[0]['bg']
        for k,o in self.b.items():
            if o.get('presentation'):
                o.setdefault('varname','vtm_display_'+k.replace('-','_'))
                if o['maxclass'] in ('comment','textbutton','umenu','number','flonum','live.numbox'):
                    o.update(fontname='Segoe UI', fontsize=12.)
                if o['maxclass']=='comment':
                    o.update(ignoreclick=1,fontface=0)
                    self.roles[k]={'textcolor':'text'}

    def window(self, title, h, x, y):
        self.p.update(title=title,rect=[x,y,WIDTH,h],openrect=[x,y,WIDTH,h])
        self.b['window-config']['text'] = (f'window flags float nogrow nozoom, '
            f'window size {x} {y} {x+WIDTH} {y+h}, window exec')

    def place(self,k,rect,size=None):
        o=self.b[k]
        o['presentation_rect']=list(map(float,rect))
        if size: o['fontsize']=float(size)
        return o

    def add(self,k,cls):
        assert k not in self.b
        n=len(self.b)
        scope='sources' if 'mode-label' in self.b else 'monitor' if 'studio-canvas' in self.b else 'device'
        o=dict(id=k,maxclass=cls,presentation=1,numinlets=1,numoutlets=0,
               patching_rect=[20.+(n%6)*200,100.+(n//6)*45,185.,22.],
               ignoreclick=1,varname='vtm_display_'+scope+'_'+k.replace('-','_'))
        self.p['boxes'].append({'box':o})
        self.b[k]=o
        return o

    def panel(self,k,rect,role='surface',radius=6):
        if k not in self.b: self.add(k,'panel')
        o=self.place(k,rect)
        o.pop('bgcolor',None)
        o.update(rounded=radius,border=0,shadow=0,background=1,ignoreclick=1)
        if k.startswith('mark-bar-'):
            o['background']=0
        self.roles[k]={'bgfillcolor':role, 'bordercolor':role}

    def backdrop(self,canvas,sections):
        """Bleed only the surrounding fills under the card edges. At fractional
        zoom, adjacent panels with no overlap expose a hairline of the underlying
        dark patcher. No large canvas is ever stacked over the section interiors.
        """
        _,_,w,h=self.b[canvas]['presentation_rect']
        bleed=2
        y0=sections[0][0]
        self.place(canvas,[0,0,w,y0+bleed])
        for side,x in [('left',0),('right',w-20-bleed)]:
            self.panel('margin-'+side,[x,y0-bleed,20+bleed,h-y0+bleed],'bg',0)
        for i,(y,end,keys) in enumerate(sections):
            for k in keys:
                self.place(k,[20,y,w-40,end-y])['rounded']=0
            next_y=sections[i+1][0] if i+1<len(sections) else h
            if end<next_y:
                self.panel('space-'+str(i),[20-bleed,end-bleed,w-40+2*bleed,
                    min(next_y+bleed,h)-end+bleed],'bg',0)

    def label(self,k,rect,text=None,size=12,role='text',bold=False,align=0):
        if k not in self.b: self.add(k,'comment')
        o=self.place(k,rect,size)
        if text is not None: o['text']=text
        o.update(fontname='Segoe UI',fontface=int(bold),textjustification=align)
        self.roles[k]={'textcolor':role}

    def button(self,k,rect,text=None,on=None,style='normal',hint=None,size=12):
        o=self.place(k,rect,size)
        o.update(fontface=1,rounded=4.,usegradient=0,usebgoncolor=1,usetextovercolor=1)
        if text is not None: o.update(text=text,texton=on or text)
        if hint: o['hint']=hint
        off,fg,active,fg_on,over={
            'normal':('nav','nav_text','on','on_text','hover'),
            'quiet':('subtle','text','subtle','text','hover'),
            'primary':('primary','ink','primary','ink','ink'),
            'warn':('nav','nav_text','warn','warn_text','amber'),
            'link':('field','voice','on','on_text','hover'),
            'loop':('field','reference','on','on_text','hover'),
        }[style]
        self.roles[k]=dict(bgcolor=off,textcolor=fg,bgoncolor=active,
                           textoncolor=fg_on,textovercolor=over)

    def field(self,k,rect,hint,size=13):
        o=self.place(k,rect,size)
        o['hint']=hint
        if o['maxclass']=='umenu':
            o.pop('bgcolor',None)
            o.update(applycolors=1)
            self.roles[k]=dict(bgfillcolor='field',textcolor='text',elementcolor='voice')
        elif o['maxclass']=='live.numbox':
            self.roles[k]=dict(activebgcolor='field',lcdbgcolor='field',textcolor='text',
                lcdcolor='text',inactivelcdcolor='muted',bordercolor='line',focusbordercolor='voice')
        else:
            self.roles[k]=dict(bgcolor='field',textcolor='text',tricolor='voice',htricolor='reference')

    def mark(self,x,y):
        for i,h in enumerate((8,18,26,12,20,8)):
            self.panel(f'mark-bar-{i}',[x+i*5,y-h//2,3,h],'reference' if i==4 else 'voice',1)

    def message(self,k,s):
        o=self.b[k]
        assert o['maxclass']=='message' and o['text'].startswith('set ')
        assert not any(c in s for c in '$;\\')
        o['text']='set '+s.replace(',',r'\,')

    def messages(self,prefix,strings):
        for i,s in enumerate(strings):
            if s: self.message(prefix+str(i),s)

    def theme(self,prefix,canvas,split=False):
        for i,palette in enumerate(PALETTES):
            commands,extra=[],[]
            for k,o in self.b.items():
                if not o.get('presentation'): continue
                target=extra if split and k=='asrc-open' else commands
                for attr,role in self.roles[k].items():
                    c=palette[role]
                    if not i:
                        o[attr]=dict(type='color',color=c) if attr=='bgfillcolor' else c
                    target.append('script send '+o['varname']+' '+attr+' '+color_string(c))
                if o['maxclass']=='textbutton':
                    target.append('script send '+o['varname']+' usegradient 0')
            commands.append('script sendtoback '+self.b[canvas]['varname'])
            self.b[prefix+str(i)]['text']=', '.join(commands)
            if split: self.b['asrc-root-palette-'+str(i)]['text']=', '.join(extra)


def device(v):
    v.panel('ui-device-canvas',[0,0,360,169],'bg',0)
    v.mark(16,25)
    v.label('title',[52,11,226,28],'Vocal Timing Monitor',18,bold=True)
    v.label('version',[280,16,66,18],VERSION,11,'muted',align=2)
    v.button('open',[16,50,328,34],'Deschide monitorul',style='primary',
             hint='Vezi când intră vocea față de ritm și ajustează setările.')
    v.button('asrc-open',[16,91,328,31],'Surse și probe',hint='Verifică microfonul, instrumentalul și sincronizarea.')
    v.label('note1',[10,135,340,20],'Oprirea automată este dezactivată la pornire.',11,'muted',align=1)
    v.theme('ui-device-palette-','ui-device-canvas',True)


def monitor(v):
    b=v.b
    v.window('Vocal Timing Monitor   |   Asistent de ritm vocal',COMPACT,60,48)
    b['window-right']['text']=f'+ {WIDTH}'
    b['window-bottom']['text']=f'+ {COMPACT}'
    b['settings-height']['text']=f'expr {COMPACT} + {EXPANDED-COMPACT} * $i1'
    v.panel('studio-canvas',[0,0,WIDTH,EXPANDED],'bg',0)
    v.mark(20,28)
    v.label('title',[55,13,220,30],'Vocal Timing Monitor',19,bold=True)
    v.label('version',[277,20,108,18],VERSION,11,'muted')
    v.button('theme',[404,13,132,30],'Temă întunecată','Temă luminoasă','quiet',
             'Schimbă tema. Se salvează odată cu proiectul.')
    v.button('settings',[544,13,124,30],'Setări','Închide setările',hint='Arată sau ascunde setările de sub monitor.')
    v.panel('state-card',[20,56,648,82])
    v.label('status-mark',[32,71,28,28],'○',18,'muted',False,1)
    b['status-mark']['fontname']='Segoe UI Symbol'
    v.label('state-text',[62,68,305,33],'Pornește redarea',21,'muted',True)
    v.label('clock-text',[62,103,303,21],'Aștept semnalul din Ableton',12,'muted')
    v.label('delta-text',[368,61,193,41],'—',28,'muted',True,2)
    v.label('sign-caption',[368,103,193,21],'Față de grilă',12,'muted',align=2)
    v.label('count-caption',[574,103,84,21],'Atacuri',12,'muted',align=1)
    v.label('count-text',[572,73,88,30],size=18,bold=True,align=1)
    b['state-text']['hint']='Poziția ultimului atac față de grila din Ableton. Culoarea arată cât de mare e abaterea.'
    b['delta-text']['hint']='Minus înseamnă că ai intrat mai devreme. Plus înseamnă că ai intrat mai târziu.'
    b['count-text']['hint']='Numărul de atacuri detectate de la ultima resetare.'
    v.button('enabled',[20,150,152,32],'Analiză oprită','Analiză activă',hint='Pornește sau oprește analiza semnalului.')
    v.button('autostop',[180,150,168,32],style='warn',hint='În proba de ritm, o abatere vocală confirmată poate opri redarea și înregistrarea. Opțiunea revine la OFF când redeschizi proiectul.')
    v.button('reset',[356,150,156,32],'Resetează valorile',style='quiet',hint='Șterge măsurătorile și contorul. Păstrează setările.')
    v.button('take-coach-toggle',[520,150,148,32],'Urmăresc grila: OFF','Urmăresc grila: ON',
             hint='Urmărește accentele în timpul înregistrării. La final poți reasculta măsurile evidențiate.')
    v.label('stop-guide',[20,403,321,19],'Oprire auto doar la proba de ritm cu REC în Arrangement.',11,'muted')
    v.panel('voice-card',[20,216,648,78])
    v.panel('beat-card',[20,296,648,63])
    for key,level,scope,y,role,name in [
            ('voice-caption','level-text','voice-scope',222,'voice','Microfon'),
            ('beat-caption','beat-level','beat-scope',302,'reference','Instrumental')]:
        v.label(key,[32,y+3,111,21],name,13,role,True)
        v.label(level,[32,y+26,111,19],'— dB',11,'muted')
        v.place(scope,[148,y,512,50])['rounded']=3.
        v.roles[scope]=dict(bgcolor='plot',activebgcolor='plot',linecolor=role,activelinecolor=role)
    v.label('grid-name',[32,273,110,18],'Grilă',11,'amber')
    v.place('grid-scope',[148,275,512,12])['rounded']=2.
    v.roles['grid-scope']=dict(bgcolor='plot',activebgcolor='plot',linecolor='amber',activelinecolor='amber')
    b['grid-scope']['hint']='Marcajele arată ritmul din Ableton pe ultimele șase secunde.'
    b['level-text']['hint']='Nivelul maxim de la microfon în ultimele 600 ms.'
    for k in ('level-format','beat-level-format'): b[k]['text']='sprintf %.1f dB'
    for k,x,align,caption in [('time-old',146,0,'−6 s'),('time-mid',370,1,'−3 s'),('time-now',594,2,'Acum')]:
        v.label(k,[x,360,68,18],caption,11,'muted',align=align)
    # Keep the summary and the two replay rows side by side, including
    # during recording, without resizing the window when targets change.
    v.label('take-coach-message',[20,362,318,39],size=13,bold=True)
    b['take-coach-message']['presentation_linecount']=2
    for direction,y in [('early',360),('late',394)]:
        k='take-replay-'+direction
        v.button(k+'-button',[348,y,174,28],style='link')
        v.label(k+'-label',[348,y+2,174,23],size=12,role='muted',align=1)
        v.button(k+'-loop',[530,y,138,28],style='loop')
        b[k+'-loop-text-1']['text']='• Buclă: activată'
    v.messages('take-coach-state-',[
        'Activează „Urmăresc grila” pentru un rezumat după înregistrare.',
        'Pornește înregistrarea în Arrangement.', 'Aștept instrumentalul și sincronizarea.',
        'Ascult accentele vocii…','Ești aproape de grilă. Păstrează ritmul.',
        'Intri puțin prea devreme. Așteaptă o clipă înainte de următoarea silabă.',
        'Intri puțin prea târziu. Încearcă să începi silaba mai devreme.',
        'Proba este în curs.', 'Continuă versul. Încă nu disting clar accentele.',
        'Repetă versul cu silaba accentuată pe bătaie.', 'Verific unde cad accentele față de ritm…',
        'Microfonul intră pe roșu. Redu puțin nivelul de intrare.',
        'Ultima înregistrare · Nu am găsit un ritm clar.',
        'Ultima înregistrare · Ai fost aproape de grilă în câteva pasaje.',
        'Ultima înregistrare · Ai intrat devreme de mai multe ori.',
        'Ultima înregistrare · Unele intrări au fost pe ritm, altele mai devreme.',
        'Ultima înregistrare · Ai intrat târziu de mai multe ori.',
        'Ultima înregistrare · Unele intrări au fost pe ritm, altele mai târziu.',
        'Ultima înregistrare · Ai intrat uneori devreme, alteori târziu.',
        'Ultima înregistrare · Ai avut intrări pe ritm, devreme și târziu.'])
    b['take-coach-message']['text']=b['take-coach-state-0']['text'][4:]
    v.messages('status-',['Analiză oprită',None,'Sincronizare…','Aștept vocea',None,None,None,None,None,None,'Verifică sunetul în Live'])
    v.messages('mark-',['○','○','◌','○','●','◆','▲','●','○','▲','▲'])
    v.messages('sync-',['Aștept semnalul din Ableton','Sincronizat cu Ableton'])
    v.messages('ui-sign-',['Mai devreme','Pe grilă','Mai târziu'])
    v.message('ui-sign-clear','Față de grilă')
    settings(v)
    # Bring the scopes up into the old note row. Move both settings pages
    # together, leaving all the existing visibility messages intact.
    for obj in b.values():
        if not obj.get('presentation') or obj['maxclass']=='panel':continue
        pos=obj['presentation_rect']
        if 216<=pos[1]<=360 and not obj['id'].startswith('take-replay-'):
            pos[1]-=22
        elif pos[1]>=450:
            pos[1]-=20
    for t,pal in enumerate(PALETTES):
        for i,(_,_,role) in enumerate(STATES):
            k=('ui-light-color-' if t else 'color-')+str(i)
            b[k]['text']='textcolor '+color_string(pal[role])
        for i,role in enumerate(('muted','voice','red')):
            b[f'ui-level-color-{i}-{t}']['text']='textcolor '+color_string(pal[role])
            b[f'ui-meter-color-{i}-{t}']['text']='slidercolor '+color_string(pal['red' if i==2 else 'voice'])
    v.backdrop('studio-canvas',[
        (56,138,['state-card']), (194,272,['voice-card']), (274,337,['beat-card']),
        (474,596,['rhythm-card','calibration-card']),
        (604,694,['mic-card','zoom-card']), (702,772,['source-card','diagnostic-card'])])
    v.theme('ui-palette-','studio-canvas')


def settings(v):
    v.label('settings-heading',[20,453,410,27],'Setări de bază',17,bold=True)
    v.messages('ui-page-title-',['Setări de bază','Setări avansate'])
    v.button('advanced',[500,451,168,30],'Setări avansate','Setări de bază','link')
    v.panel('rhythm-card',[20,502,648,72])
    v.label('grid-caption',[34,525,120,19],'Grilă ritmică',12,bold=True)
    v.field('grid-ui',[34,550,122,30],'Alege distanța dintre reperele ritmice din monitor.')
    v.label('redms-label',[176,525,150,19],'Toleranță (± ms)',12,bold=True)
    v.field('redms',[176,550,130,30],'Alege cât de mult te poți abate de la grilă în monitor.')
    v.label('rhythm-hint',[328,547,322,36],'Abaterea permisă față de grilă.',12,'muted')
    v.messages('ui-tolerance-label-',['Abaterea permisă față de grilă.', 'Redu toleranța. Depășește limita grilei.'])
    v.panel('mic-card',[20,582,648,116])
    v.label('mic-heading',[34,627,154,22],'Microfon',14,'voice',True)
    v.label('gatedb-label',[34,649,154,19],'Prag de detecție (dB)',12)
    v.field('gatedb',[34,668,138,25],'Coboară pragul pentru a detecta și sunete mai slabe.')
    v.label('gate-help',[34,693,184,19],'Un prag mic crește sensibilitatea.',10,'muted')
    v.label('meter-caption',[221,628,430,19],'Nivelul microfonului și pragul ales',12,bold=True)
    for k,y,h,role in [('input-meter',649,12,'voice'),('threshold-meter',665,7,'amber')]:
        v.place(k,[223,y,426,h])['hint']='Bara arată nivelul de vârf. Marcajul indică pragul ales.'
        v.roles[k]=dict(bgcolor='plot',slidercolor=role)
    v.label('meter-low',[220,672,86,17],'−60 dB',10,'muted')
    v.label('meter-high',[573,672,80,17],'0 dB',10,'muted',align=2)
    v.label('level-feedback',[220,690,432,20],'Sub prag. Verifică semnalul și efectele de pe pistă.',12,'muted')
    v.messages('ui-level-label-',['Sub prag. Verifică semnalul și efectele de pe pistă.','Semnal peste prag. Atacurile se verifică separat.',
                                   'Semnal prea puternic. Redu nivelul microfonului.'])
    v.panel('source-card',[20,706,648,76])
    v.label('beat-source-caption',[34,727,605,21],'Instrumental · pistă și punct de preluare',13,'reference',True)
    v.field('beat-type',[34,751,307,30],'Alege pista instrumentalului din Ableton.',12)
    v.field('beat-channel',[353,751,169,30],'Alege de unde preiei semnalul de pe pistă.',12)
    v.button('beat-refresh',[534,751,118,30],'Actualizează',style='link',hint='Reîncarcă lista de piste și canale.')
    v.panel('calibration-card',[20,502,648,135])
    v.label('calibration-heading',[34,499,330,22],'Calibrarea întârzierii',14,'voice',True)
    v.label('offsetms-label',[34,521,160,20],'Compensare (ms)')
    v.field('offsetms',[34,541,140,30],'Corectează timpul afișat fără să muți înregistrarea.')
    v.button('calibrate',[190,541,201,30],'Măsoară întârzierea',style='link',
             hint='Redă instrumentalul prin difuzoare și lasă microfonul să îl capteze. Nu vorbi în timpul măsurării.')
    v.button('auto-calibrate',[405,541,247,30],hint='Măsoară automat întârzierea dacă lipsește compensarea. Oprește REC și oprirea automată.')
    v.b['offsetms']['numdecimalplaces']=2
    v.b['gatedb']['numdecimalplaces']=1
    v.label('calibration-help',[34,576,618,37],'Redă doar instrumentalul. Lasă REC și Oprire auto pe OFF.',11,'muted')
    v.messages('lat-help-',[
        'Redă doar instrumentalul. Lasă REC și Oprire auto pe OFF.',
        'Măsor întârzierea. Lasă instrumentalul să cânte fără să vorbești.',
        'Verific măsurarea. Mai păstrează liniștea câteva secunde.',
        'Calibrare aplicată. Salvează proiectul cu Ctrl+S. Poziția clipului rămâne aceeași.',
        'Am păstrat valoarea anterioară. Încearcă alt pasaj fără voce.',
        'Reia calibrarea în timpul redării, cu REC și Oprire auto dezactivate.',
        'Lasă REC și Oprire auto pe OFF. Pornește redarea și așteaptă sincronizarea.',
        'Verific încă o dată întârzierea. Lasă instrumentalul să cânte fără să vorbești.'])
    v.panel('zoom-card',[20,665,648,73])
    v.label('zoom-heading',[34,634,612,21],'Mărirea formelor de undă nu schimbă volumul',13,bold=True)
    for k,x,role,title in [('voice',34,'voice','Microfon'),('beat',352,'reference','Instrumental')]:
        v.label(k+'-gain-caption',[x,666,135,21],title,12,role,True)
        v.field(k+'-gain',[x+145,661,137,30],'Mărește doar afișajul, de la 1× la 8×.')
    v.panel('diagnostic-card',[20,726,648,56])
    v.label('api-text',[34,734,451,21],'Se verifică legătura cu Ableton…',12,bold=True)
    v.label('tests-text',[34,761,110,18],size=11,role='muted')
    v.label('limit-text',[147,761,344,18],size=11,role='muted')
    v.button('test',[505,741,147,30],'Testează afișajul',hint='Verifică afișajul monitorului.')
    v.messages('api-',['Oprire automată indisponibilă. Verifică legătura cu Ableton.',
                        'Oprirea automată este disponibilă.'])
    v.messages('stopnote-',['Verific cererea de oprire…','Nu am putut opri redarea. Lipsește conexiunea.',None,
        'Dispozitivul este inactiv.','Lipsește sincronizarea cu Ableton.','Procesarea audio este oprită.',
        'Analiza este oprită.','Oprire anulată. Opțiunea este dezactivată.',
        'Am trimis comanda de oprire.','Ableton a confirmat oprirea.','Redarea continuă în Ableton.'])
    v.label('footer2',[20,795,648,19],'Salvează setările cu Ctrl+S. Când redeschizi proiectul, Oprire auto revine la OFF.',11,'muted',align=1)


def sources(v):
    v.window('Vocal Timing Monitor   |   Surse și probe',SOURCES,84,48)
    v.panel('sources-canvas',[0,0,WIDTH,SOURCES],'bg',0)
    v.mark(20,28)
    v.label('heading',[55,13,215,30],'Surse și probe',19,bold=True)
    v.label('subtitle',[284,18,384,20],'Vocal Timing Monitor   /   '+VERSION,12,'muted',align=2)
    v.panel('routing',[20,56,648,225])
    v.label('mode-label',[34,68,186,23],'Sursă vocală',14,bold=True)
    v.field('mode',[223,65,283,31],'Alege dacă analizezi microfonul sau o voce deja înregistrată.')
    v.button('refresh',[518,65,134,31],'Actualizează',hint='Citește din nou sursele din Ableton.')
    rows=[('track_type','Intrarea pistei'),('track_channel','Canalul pistei'),('main_type','Intrarea pluginului'),
          ('main_channel','Canalul pluginului'),('reference_type','Instrumental'),('reference_channel','Punct de preluare')]
    for i,(k,t) in enumerate(rows):
        y=105+i*22
        v.label(k+'-caption',[34,y,182,21],t,12,'muted')
        v.label(k,[223,y,429,21],'Aștept datele…',12,'reference' if i==4 else 'text',True)
    v.b['main_type']['hint']='În modul Intrare live, semnalul poate veni de pe pistă chiar dacă aici scrie No Input.'
    v.label('profile',[34,245,616,23],'Întârzierea nu a fost verificată pentru aceste surse.',12,'voice',True)
    v.messages('profile-',['Calibrează întârzierea pentru sursele alese.',
                          'Compensarea este valabilă pentru sursele alese în această sesiune.'])
    v.message('saved-compensation-label','Se folosește compensarea salvată pentru aceste surse.')
    v.panel('signal',[20,289,648,114])
    v.label('aq-heading',[34,298,145,22],'Microfon',14,'voice',True)
    v.label('state',[184,298,468,22],'Aștept datele din Ableton…',12,bold=True,align=2)
    v.label('aq-status',[34,325,618,23],'Aștept sursele și o redare stabilă.',13)
    v.label('aq-timing-status',[34,352,618,20],'Grilă 1/4 · În așteptare',12,'muted')
    v.label('aq-timing-count',[34,375,309,20],'Atacuri după filtrare: 0',12,'muted')
    v.label('aq-timing-last',[344,375,308,20],size=12,role='muted',align=2)
    v.b['aq-timing-count-format']['text']='sprintf Atacuri după filtrare: %ld'
    v.messages('aq-timing-status-',['Grilă 1/4 · În așteptare','Grilă 1/4 · Analiză în curs'])
    v.messages('state-',[None,None,'Aștept confirmarea din Ableton',None,'Aștept finalul numărătorii',
        'Verific sincronizarea',None,'Alege pista instrumentalului','Verifică sincronizarea sursei',
        'Redu nivelul de intrare','Redu nivelul instrumentalului','Semnal neclar',
        'Aștept instrumentalul','Aștept vocea','Analiză live în timpul înregistrării','Analiză live fără înregistrare',
        'Analizez vocea înregistrată','Oprește REC pentru a verifica înregistrarea'])
    v.messages('aq-state-',['Aștept sursele și o redare stabilă.','Ascult semnalul. Mai așteaptă câteva secunde.',
        'Semnal prea puternic. Analiza este în pauză.', 'Semnal slab sau absent. Verifică intrarea pistei și efectele dinaintea pluginului.',
        'Aștept instrumentalul ca să compar semnalele.', 'Microfonul pare să capteze instrumentalul.',
        'Semnalul diferă de instrumental. Sursa este încă neclară.',
        'Vocea și instrumentalul sunt greu de separat în acest pasaj.',
        'Calibrează întârzierea pentru sursele alese.', 'Pentru această verificare alege „Intrare live”.',
        'O parte din semnal seamănă cu instrumentalul. Restul este neclar.',
        'Nivel prea ridicat. Analiza va continua când nivelul scade.'])
    v.panel('noise',[20,411,648,146])
    v.label('noise-title',[34,419,613,21],'Zgomot de fundal',14,bold=True)
    v.label('aq-guided-cue',[34,444,619,22],'Pentru măsurare, oprește difuzoarele și păstrează liniștea.',12,'voice',True)
    v.button('aq-background',[34,470,220,32],'Măsoară fundalul · 5 s',style='link',
             hint='Oprește difuzoarele și păstrează liniștea timp de cinci secunde.')
    v.label('aq-background-status',[266,474,386,22],'Fundal nemăsurat',12)
    v.label('aq-background-comparison-status',[34,505,388,20],'Compară semnalul cu zgomotul din cameră.',11,'muted')
    v.label('aq-test-phase-status',[34,528,388,22],'Pornește difuzoarele la pasul următor.',11,'muted')
    v.button('aq-speakers',[439,521,213,28],'Difuzoare pornite · Continuă',hint='Pornește difuzoarele înainte de a continua proba.')
    v.message('aq-guided-cue-0','Pentru măsurare, oprește difuzoarele și păstrează liniștea.')
    v.messages('aq-background-comparison-state-',['Compară semnalul cu zgomotul din cameră.',
        'Compar semnalul cu fundalul. Așteaptă o secundă.', 'Semnalul nu depășește constant zgomotul de fundal.',
        'Semnal peste nivelul de fundal. Sursa este încă neclară.',
        'Semnalul depășește uneori nivelul de fundal. Sursa este încă neclară.'])
    v.message('aq-test-phase-state-0','Pornește difuzoarele la pasul următor.')
    v.panel('probes',[20,565,648,154])
    v.label('probes-title',[34,573,206,22],'Probe de voce și ritm',14,bold=True)
    v.label('aq-rhythm-progress',[505,573,147,22],size=12,role='voice',bold=True,align=2)
    for i,(key,t,hint) in enumerate([
        ('aq-guided-timing-start','Voce și beat','Spune „ta” când apare fiecare reper.'),
        ('aq-guided-phrase-start','Probă de frază','Rostește o frază în ritmul tău timp de 12 secunde.'),
        ('aq-guided-rhythm-start','Probă de ritm','La 100 BPM, urmărește cele patru repere. Pentru oprire automată pornește mai întâi REC în Arrangement.'),
        ('aq-grid-test-start','Test de grilă','Verifică grila la 100 BPM folosind impulsuri interne.')]):
        v.button(key,[34+i*157,601,147,32],t,style='link' if i==2 else 'normal',hint=hint)
    v.label('aq-guided-timing-note',[34,639,618,23],'Redă instrumentalul la volumul obișnuit.',13,'text',True)
    v.label('aq-grid-test-status',[34,666,287,19],'Test intern la 100 BPM.',11,'muted')
    v.label('aq-rhythm-clip-warning',[322,666,330,19],size=11,role='red',align=2)
    v.label('voice-stop-test-hint',[34,690,618,20],'Oprirea automată funcționează doar în proba de ritm, cu REC activ în Arrangement.',11,'amber')
    v.message('aq-guided-timing-note-0','Redă instrumentalul la volumul obișnuit.')
    v.message('aq-guided-timing-note-5','Proba s-a încheiat. Poți salva raportul.')
    v.message('aq-guided-timing-note-6','Proba s-a întrerupt. Așteaptă sincronizarea și încearcă din nou.')
    v.message('voice-stop-status-label','Ableton a confirmat oprirea automată. Poți salva raportul.')
    v.message('aq-grid-test-message-0','Test intern la 100 BPM.')
    v.message('aq-grid-test-message-5','6 impulsuri verificate. Test reușit.')
    v.message('aq-grid-test-message-6','Test întrerupt. Reia redarea la 100 BPM.')
    v.message('aq-grid-test-message-7','Test încheiat cu diferențe. Vezi raportul.')
    v.label('footer',[20,740,467,22],'Raportul include setările și rezultatele, fără înregistrări audio.',12,'muted')
    v.button('export',[487,732,181,36],'Salvează raportul',style='primary',hint='Salvează pe calculator rezultatele probelor.')
    v.backdrop('sources-canvas',[(56,281,['routing']), (289,403,['signal']),
                                 (411,557,['noise']), (565,719,['probes'])])
    v.theme('palette-','sources-canvas')


def make_ui_patch():
    patch=assistant_clarity.make_clarity_patch(guided_stop=True,live_coaching=True)
    original=build.amxd_bytes(patch,assistant_clarity.NAME+'.amxd')
    if hashlib.sha256(original).hexdigest()!=BASE_SHA:
        raise ValueError('Expected the public 0.2.69 build. Check the source revision.')
    root=patch['patcher']
    boxes(root)['asrc-report-format']['text']='replace format vtm-assistant-signal-'+VERSION
    device(View(root))
    monitor(View(boxes(root)['popup']['patcher']))
    sources(View(boxes(root)['asrc-popup']['patcher']))
    return patch


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path('dist'))
    out=parser.parse_args().output
    out.mkdir(exist_ok=True,parents=True)
    patch=make_ui_patch()
    (out/(NAME+'.maxpat')).write_text(json.dumps(patch,ensure_ascii=False,indent=2),encoding='utf-8')
    dest=out/(NAME+'.amxd')
    dest.write_bytes(build.amxd_bytes(patch,dest.name))
    print(dest)
