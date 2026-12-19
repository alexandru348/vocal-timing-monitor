"""Regression checks for the separately built 0.2.70 presentation."""
import json
import struct
import unittest
from unittest.mock import patch
from itertools import combinations
import assistant_clarity
import assistant_ui as ui
import build
from test_static import walk, boxmap
from test_take_coach import ReplayGraph
from test_studio_ui import contrast


class DisplayGraph(ReplayGraph):
    # Add only native paint attributes missing in the older message emulator.
    def send(self,id,msg=('bang',),inlet=0):
        if msg and msg[0]=='usegradient':
            assert self.boxes[id]['maxclass']=='textbutton' and msg[1]==0
            self.state[id].setdefault('attrs',{})['usegradient']=0
            return
        if msg and msg[0] in ('tricolor','htricolor','elementcolor'):
            assert self.boxes[id]['maxclass'] in ('number','flonum','umenu')
            self.state[id].setdefault('attrs',{})[msg[0]]=tuple(msg[1:])
            return
        return super().send(id,msg,inlet)


class AssistantDisplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patch=ui.make_ui_patch()
        cls.root=cls.patch['patcher']
        cls.views=[cls.root]+[boxmap(cls.root)[key]['patcher'] for key in ('popup','asrc-popup')]

    def graph(self):
        with patch('test_assistant_clarity.make_clarity_patch',return_value=self.patch):
            return DisplayGraph().initialized()

    def test_device_binary_and_graph(self):
        data=build.amxd_bytes(self.patch,ui.NAME+'.amxd')
        self.assertEqual(len(data),32+struct.unpack_from('<I',data,28)[0])
        self.assertEqual(data[32:36],b'mx@c')
        end=32+struct.unpack_from('>I',data,44)[0]
        self.assertEqual(json.loads(data[48:end].rstrip(b'\x00')),self.patch)
        self.assertIn((ui.NAME+'.amxd').encode(),data[end:])
        before=assistant_clarity.make_clarity_patch(guided_stop=True,live_coaching=True)
        a,b=dict(walk(before['patcher'])),dict(walk(self.root))
        self.assertEqual(set(a),set(b))
        for path,old in a.items():
            new=b[path]
            self.assertEqual(old['lines'],new['lines'],path)
            self.assertEqual(old.get('parameters'),new.get('parameters'),path)
            if path not in ('root','root/popup','root/asrc-popup'):
                self.assertEqual(old,new,path)
                continue
            original,changed=boxmap(old),boxmap(new)
            self.assertEqual(len(changed),len(new['boxes']))
            self.assertLessEqual(set(original),set(changed))
            for k in changed.keys()-original.keys():
                self.assertTrue(changed[k]['ignoreclick'])
                self.assertIn(changed[k]['maxclass'],('panel','comment'))
            for k,o in original.items():
                c=changed[k]
                for attr in ('maxclass','numinlets','numoutlets','saved_attribute_attributes',
                             'mode','parameter_enable','parameter_mappable','items','hidden','active','outputmode'):
                    self.assertEqual(c.get(attr),o.get(attr),(path,k,attr))
                if 'varname' in o:self.assertEqual(c['varname'],o['varname'])
                if o.get('presentation') or 'patcher' in o:continue
                if c.get('text')!=o.get('text'):
                    if k=='asrc-report-format':
                        self.assertEqual(c['text'],'replace format vtm-assistant-signal-'+ui.VERSION)
                        continue
                    if k in ('window-config','settings-height','window-right','window-bottom',
                             'level-format','beat-level-format','aq-timing-count-format',
                             'take-replay-early-loop-text-1','take-replay-late-loop-text-1'):continue
                    if 'palette-' in k:continue
                    self.assertEqual(c['maxclass'],'message')
                    self.assertTrue(c['text'].startswith(('set ','slidercolor ','textcolor ')),k)
                    self.assertNotRegex(c['text'],r'(?<!\\)[,;]')
                else:self.assertEqual(o,c,k)

    def test_layout(self):
        for p,(width,height) in zip(self.views,[(360,169),(ui.WIDTH,ui.EXPANDED),(ui.WIDTH,ui.SOURCES)]):
            b=boxmap(p)
            items=[o for o in b.values() if o.get('presentation')]
            self.assertEqual(len(items),len({o['varname'] for o in items}))
            for page in [0,1]:
                hidden={o['varname'] for o in items if o.get('hidden')}
                if 'ui-page-0' in b:
                    for command in b['ui-page-'+str(page)]['text'].split(', '):
                        _,action,key=command.split()
                        (hidden.add if action=='hide' else hidden.discard)(key)
                visible=[]
                for o in items:
                    k=o['id']
                    x,y,w,h=o['presentation_rect']
                    self.assertTrue(0<=x<x+w<=width and 0<=y<y+h<=height,k)
                    if o['maxclass']=='panel':continue
                    if k.startswith('take-replay-'):
                        if k.endswith('-label'):continue
                    elif o['varname'] in hidden:continue
                    visible.append((k,x,y,x+w,y+h))
                for a,c in combinations(visible,2):
                    self.assertTrue(a[3]<=c[1] or c[3]<=a[1] or a[4]<=c[2] or c[4]<=a[2],(a,c))

    def test_backdrop(self):
        monitor=boxmap(self.views[1])
        for k in ('advanced','settings-heading'):
            self.assertGreaterEqual(monitor[k]['presentation_rect'][1],ui.COMPACT)
        for k in ('take-replay-early-loop','take-replay-late-loop'):
            _,y,_,h=monitor[k]['presentation_rect']
            self.assertLessEqual(y+h,ui.COMPACT)
        for view in self.views:
            b=boxmap(view)
            for page in [0,1]:
                hidden={o['varname'] for o in b.values() if o.get('hidden')}
                if 'ui-page-0' in b:
                    for command in b['ui-page-'+str(page)]['text'].split(', '):
                        _,action,key=command.split()
                        (hidden.add if action=='hide' else hidden.discard)(key)
                panels=[]
                for k,o in b.items():
                    if not o.get('presentation') or o['maxclass']!='panel':continue
                    if k.startswith('mark-bar-'):
                        self.assertEqual(o['background'],0)
                        continue
                    if o['varname'] in hidden:continue
                    x,y,w,h=o['presentation_rect']
                    panels.append((k,x,y,x+w,y+h))
                width,height=((360,169) if view is self.root else
                              (ui.WIDTH,ui.EXPANDED if 'studio-canvas' in b else ui.SOURCES))
                # Every horizontal scanline must be continuously covered.
                # A full pixel of bleed must survive fractional display zoom.
                for zoom in (1,1.25,1.5,1.75,2):
                    for y in range(int(height*zoom)):
                        spans=sorted((round(x0*zoom),round(x1*zoom)) for k,x0,y0,x1,y1 in panels
                                  if round(y0*zoom)<=y<round(y1*zoom))
                        end=0
                        for i,(x0,x1) in enumerate(spans):
                            self.assertLessEqual(x0,end-int(i>0),(page,zoom,y,spans))
                            end=max(x1,end)
                        self.assertEqual(end,round(width*zoom))
                for a,c in combinations(panels,2):
                    dx=min(a[3],c[3])-max(a[1],c[1])
                    dy=min(a[4],c[4])-max(a[2],c[2])
                    self.assertLessEqual(min(dx,dy),4,(a,c))
                for name,*_ in panels:
                    self.assertEqual(b[name]['border'],0)
                    self.assertEqual(b[name]['shadow'],0)

    def test_palettes(self):
        for p in self.views:
            b=boxmap(p)
            for i in (0,1):
                byname={o['varname']:o for o in b.values() if o.get('presentation')}
                applied={k:{} for k in byname}
                for key,o in b.items():
                    if not key.endswith('palette-'+str(i)):continue
                    for cmd in o['text'].split(', '):
                        script,op,k,*rest=cmd.split()
                        self.assertEqual(script,'script')
                        self.assertIn(k,byname)
                        if op=='sendtoback':continue
                        self.assertEqual(op,'send')
                        attr,*values=rest
                        if attr=='usegradient':
                            self.assertEqual(values,['0'])
                            self.assertEqual(byname[k]['maxclass'],'textbutton')
                            continue
                        self.assertTrue(attr.endswith('color'))
                        self.assertEqual(len(values),4)
                        applied[k][attr]=list(map(float,values))
                for k,attrs in applied.items():
                    self.assertTrue(attrs,k)
                    o=byname[k]
                    if o['maxclass']=='panel':self.assertEqual(attrs['bgfillcolor'],attrs['bordercolor'])
                    if o['maxclass']=='textbutton':
                        for fg,bg in [('textcolor','bgcolor'),('textoncolor','bgoncolor'),('textovercolor','bgcolor')]:
                            self.assertGreaterEqual(contrast(attrs[fg],attrs[bg]),4.5,(i,k,fg))
                    if o['maxclass']=='comment':
                        for bg in ('bg','surface'):
                            self.assertGreaterEqual(contrast(attrs['textcolor'],ui.PALETTES[i][bg]),4.5,(k,bg,i))
                    if o['maxclass'] in ('flonum','number','umenu','live.numbox'):
                        self.assertGreaterEqual(contrast(attrs['textcolor'],attrs.get('bgcolor') or
                                                attrs.get('bgfillcolor') or attrs['activebgcolor']),4.5,k)

    def test_theme_and_page_switches_do_not_send_actions(self):
        g=self.graph()
        initial=dict(g.params)
        calls=list(g.calls)
        for theme in (1,0):
            g.click('theme')
            g.click('settings')
            for page in (1,0):
                g.click('advanced')
                self.assertEqual(g.state['root/popup/redms']['hidden'],bool(page))
                self.assertEqual(g.state['root/popup/offsetms']['hidden'],not page)
            g.click('settings')
            g.drain()
            for control in ('root/open','root/asrc-popup/export'):
                color=g.state[control]['attrs']['bgcolor']
                for a,b in zip(color,ui.PALETTES[theme]['primary']):self.assertAlmostEqual(a,b,5)
            self.assertEqual(initial,g.params)
            self.assertEqual(calls,g.calls)
            self.assertFalse(g.seek_commands)

    def test_automatic_stop_relay(self):
        for armed in (0,1):
            g=self.graph()
            g.emit('root/lat-observe-0',(1,))
            if armed:g.toggle_stop_at_idle_poll()
            g.click('theme')
            gen=g.state['root/as-generation-store']['value']
            g.emit('root/voice-stop-start-sample',(1,))
            g.emit('root/voice-stop-sample',(gen,))
            g.emit('root/voice-stop-sample',(gen,))
            g.drain()
            g.advance(151)
            g.drain()
            self.assertEqual(g.calls,[('call','stop_playing')]*armed)

    def test_bar_and_loop_controls(self):
        g=self.graph()
        g.start_take()
        for measure,pos in [(7,24.),(11,40.)]:
            g.beat_display=f'{measure:03}.01.01.010'
            g.position_reads=(pos+.02,pos+.03)
            g.emit('root/take-coach-bar-rate',('bang',))
        g.stop_take()
        for k,m,pos in [('early',7,24.),('late',11,40.)]:
            g.emit('root/take-coach-replay-'+k+'-snapshot',(m,))
            g.click('take-replay-'+k+'-button')
            g.drain()
            self.assertEqual(g.seek_commands[-1],('set','current_song_time',pos))
            for expected in [1,0]:
                g.click('take-replay-'+k+'-loop')
                g.drain()
                label=g.state['root/popup/take-replay-'+k+'-loop']['text']
                self.assertEqual(g.loop,expected)
                self.assertEqual(label,'• Buclă: activată' if expected else 'Buclă: dezactivată')

    def test_text_fits_with_substitute_font(self):
        from pathlib import Path
        from PIL import ImageFont
        fontdir=Path('/usr/share/fonts/truetype/open-sans')
        if not (fontdir/'OpenSans-Regular.ttf').is_file():
            self.skipTest("Open Sans unavailable for offline text measurements")
        for p in self.views:
            b=boxmap(p)
            for k,o in b.items():
                if not o.get('presentation') or o['maxclass'] not in ('textbutton','comment'):
                    continue
                labels=[o.get('text',''),o.get('texton','')]
                for l in p['lines']:
                    line=l['patchline']
                    if line['destination'][0]!=k:continue
                    src=b[line['source'][0]].get('text','')
                    if src.startswith('set '):labels.append(src[4:].replace(r'\,',','))
                if k.endswith('-loop'):labels.append(b[k+'-text-1']['text'])
                if k in ('take-replay-early-button','take-replay-late-button'):
                    labels.append('Devreme · măsura 9999')
                if k=='delta-text':labels.extend(['−299.90 ms','+299.90 ms'])
                face='Bold' if o.get('fontface') else 'Regular'
                f=ImageFont.truetype(str(fontdir/f'OpenSans-{face}.ttf'),int(3*o['fontsize']))
                width=o['presentation_rect'][2]-8
                for text in labels:
                    lines=['']
                    for word in text.split():
                        candidate=(lines[-1]+' '+word).strip()
                        if f.getlength(candidate)/3>width:lines.append(word)
                        else:lines[-1]=candidate
                    self.assertLessEqual(len(lines),2 if k in ('calibration-help','take-coach-message') else 1,(k,text))
