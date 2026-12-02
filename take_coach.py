"""Opt-in feedback for a real take with the Live grid as its reference."""

from pathlib import Path

import build
from assistant_preflight import OUTPUTS
from studio_ui import COMPACT_HEIGHT, PALETTES, SETTINGS_HEIGHT, WIDTH
from take_replay import DIRECTIONS, add_replay


SRC = Path(__file__).resolve().parent / 'src'
MAX_REFERENCE_SHARE = 0.60
MESSAGES = (
    'Activează când vrei să urmărești grila din Ableton.',
    'Pornește înregistrarea în Arrangement.',
    'Aștept instrumentalul și o sincronizare stabilă.',
    'Ascult accentele vocii…',
    'Accentele sunt aproape de grilă. Păstrează pulsul.',
    'Intri repetat devreme. Încearcă să aștepți puțin înainte să intri.',
    'Intri repetat târziu. Încearcă să pornești silaba puțin mai devreme.',
    'Proba ghidată este în curs.',
    'Încă nu pot confirma accentele vocii. Continuă versul.',
    'Repetă versul și așază silaba accentuată pe bătaie.',
    'Am detectat accente. Ascult cum se așază pe ritm…',
    'Microfonul intră pe roșu. Ascult în continuare accentele.',
    'Ultima înregistrare · Nu am confirmat un tipar ritmic.',
    'Ultima înregistrare · Porțiuni aproape de grilă.',
    'Ultima înregistrare · Intrări repetate devreme.',
    'Ultima înregistrare · Porțiuni aproape de grilă și intrări devreme.',
    'Ultima înregistrare · Intrări repetate târziu.',
    'Ultima înregistrare · Porțiuni aproape de grilă și intrări târziu.',
    'Ultima înregistrare · Intrări devreme și intrări târziu.',
    'Ultima înregistrare · Porțiuni aproape de grilă cu intrări devreme și târziu.',
)


def add_take_coach(p, *, signal_graph, feature_source, bleed_source, voiced_source, grid_source):
    gate, voice, grid, coach = ('take-coach-'+name for name in ('gate', 'voice', 'grid', 'feedback'))
    features, bleed = 'take-coach-features', 'take-coach-bleed'
    preflight = {name: ('apf-engine', OUTPUTS.index(name)) for name in
                 ('coach_timing_permit', 'coach_epoch', 'rawphase', 'periodms', 'appliedoffsetms',
                  'clipping', 'sourcechanges', 'timingchanges')}
    permit, epoch, phase, period, offset, clipping, source, timing = preflight.values()
    mic = [('plugin', 0), ('plugin', 1)]
    reference = [('beat-plugin', 0), ('beat-plugin', 1)]
    silence = ('silence', 0)
    arrangement_rec = ('ast-recording-signal', 0)
    listening = (gate, 2)
    _add_arrangement_bar(p)
    p.obj('take-coach-distinct', f'<~ {MAX_REFERENCE_SHARE}', 2, 1, outlettype=['signal'])
    p.obj('take-coach-onset', '*~', 2, 1, outlettype=['signal'])
    p.wire(bleed, 'take-coach-distinct', 8)
    p.wire('take-coach-distinct', 'take-coach-onset')
    p.wire(bleed, 'take-coach-onset', 0, 1)
    p.obj('take-coach-detector-ready', 'sig~ 2', 1, 1, outlettype=['signal'])
    generators = (
        (gate, SRC/'vtm_take_coach_gate.genexpr', 3,
         [arrangement_rec, permit, ('aq-guided-timing-engine', 0)]),
        (features, feature_source, 14, [*mic, phase, listening, epoch, period, offset]),
        (bleed, bleed_source, 22,
         [*mic, *reference, *((features, i) for i in (0, 11, 12, 13)),
          listening, epoch, offset, source, timing, *([silence] * 4)]),
        (voice, voiced_source, 8,
         [*mic, (gate, 0), ('take-coach-detector-ready', 0), listening, silence, silence,
          ('take-coach-onset', 0), *((bleed, i) for i in range(1, 4)), silence]),
        (grid, grid_source, 5,
         [(voice, 7), (voice, 1), (voice, 2), (voice, 3), listening]),
        (coach, SRC/'vtm_take_coach.genexpr', 3,
         [(gate, 1), (grid, 0), (grid, 1), (grid, 2), ('take-coach-division', 0), clipping,
          arrangement_rec, ('take-coach-bar-signal', 0)]),
    )
    p.obj('take-coach-division', 'sig~ 4', 1, 1, outlettype=['signal'])
    p.wire('control-route', 'take-coach-division', 3)
    for node, source, outputs, inputs in generators:
        p.obj(node, 'gen~', len(inputs), outputs, patcher=signal_graph(source, len(inputs), outputs),
              outlettype=['signal']*outputs)
        for inlet, (origin, outlet) in enumerate(inputs):
            p.wire(origin, node, outlet, inlet)
    p.wire('grid-tag', grid)
    p.wire('aq-timing-use-preflight', features)

    p.obj('take-coach-command', 'route followgrid takeseekearly takeseeklate takeloopearly takelooplate', 1, 6)
    p.obj('take-coach-mode', 'prepend followgrid')
    p.wire('popup', 'take-coach-command')
    p.wire('take-coach-command', 'take-coach-mode')
    p.wire('take-coach-mode', gate)
    for output, (node, selector, initial) in enumerate((
        ('take-coach', 'takecoach', -1),
        *(('take-coach-replay-'+direction, 'takereplay'+direction, 0) for direction, _ in DIRECTIONS),
    )):
        snapshot, change, tag = (node+'-'+suffix for suffix in ('snapshot', 'change', 'tag'))
        p.obj(snapshot, 'snapshot~')
        p.obj(change, f'change {initial}', 3, 3)
        p.obj(tag, 'prepend '+selector)
        p.wire(coach, snapshot, output)
        p.wire('poll', snapshot)
        p.wire(snapshot, change)
        p.wire(change, tag)
        p.wire(tag, 'popup')

    ui = build.Patch()
    ui.p = next(item['box']['patcher'] for item in p.p['boxes'] if item['box']['id'] == 'popup')
    _add_controls(ui)
    add_replay(p, ui)


def _add_arrangement_bar(p):
    # Ask Live for the displayed measure so meter changes and an arbitrary
    # Arrangement start position do not require our own beat-to-bar conversion.
    p.obj('take-coach-bar-rate', 'speedlim 60', 2, 1)
    p.obj('take-coach-bar-rec', 'gate 1 0', 2, 1)
    p.obj('take-coach-bar-ready', 'gate 1 0', 2, 1)
    p.obj('take-coach-bar-enabled', 'gate 1 0', 2, 1)
    p.msg('take-coach-bar-query', 'call get_current_beats_song_time')
    p.obj('take-coach-bar-song', 'live.object', 2, 1)
    p.obj('take-coach-bar-response', 'route get_current_beats_song_time', 1, 2)
    p.obj('take-coach-bar-split', 'fromsymbol @separator .')
    p.obj('take-coach-bar-number', 'unpack 0 0 0 0', 1, 4)
    p.obj('take-coach-bar-signal', 'sig~ 0', 1, 1, outlettype=['signal'])
    p.msg('take-coach-bar-clear', '0')
    p.wire('poll', 'take-coach-bar-rate')
    p.wire('take-coach-bar-rate', 'take-coach-bar-rec', 0, 1)
    p.wire('ast-recording', 'take-coach-bar-rec')
    p.wire('take-coach-bar-rec', 'take-coach-bar-ready', 0, 1)
    p.wire('api-valid', 'take-coach-bar-ready')
    p.wire('take-coach-bar-ready', 'take-coach-bar-enabled', 0, 1)
    p.wire('take-coach-command', 'take-coach-bar-enabled')
    p.wire('take-coach-bar-query', 'take-coach-bar-song')
    p.wire('bind-id', 'take-coach-bar-song', 0, 1)
    p.wire('take-coach-bar-song', 'take-coach-bar-response')
    p.wire('take-coach-bar-response', 'take-coach-bar-split')
    p.wire('take-coach-bar-split', 'take-coach-bar-number')
    p.wire('take-coach-bar-number', 'take-coach-bar-signal')
    p.wire('ast-rec-off', 'take-coach-bar-clear')
    p.wire('api-lost', 'take-coach-bar-clear')
    p.wire('take-coach-bar-clear', 'take-coach-bar-signal')


def _add_controls(ui):
    boxes = {item['box']['id']: item['box'] for item in ui.p['boxes']}
    row_height = 106
    for box in boxes.values():
        rect = box.get('presentation_rect')
        if rect is not None and rect[1] >= 190:
            rect[1] += row_height
    compact = COMPACT_HEIGHT + row_height
    settings = SETTINGS_HEIGHT + row_height
    ui.p.update(rect=[60., 50., WIDTH, compact], openrect=[60., 50., WIDTH, compact])
    boxes['studio-canvas']['presentation_rect'][3] = settings
    boxes['settings-height']['text'] = f'expr {compact} + {settings - compact} * $i1'
    boxes['window-bottom']['text'] = f'+ {compact}'
    boxes['window-config']['text'] = (
        f'window flags float nogrow nozoom, window size 60 50 {60 + WIDTH} {50 + compact}, window exec')

    ui.button('take-coach-toggle', 'Urmăresc grila: OFF', [16, 191, 184, 32], 'Urmăresc grila: ON')
    ui.label('take-coach-message', MESSAGES[0], [214, 187, 408, 48], 12)
    ui.p['boxes'][-2]['box']['varname'] = 'take_coach_toggle'
    ui.p['boxes'][-1]['box']['varname'] = 'take_coach_message'
    for theme, palette in enumerate(PALETTES):
        commands = []
        for varname, attr, role in (
            ('take_coach_toggle', 'textcolor', 'text'), ('take_coach_toggle', 'bgcolor', 'field'),
            ('take_coach_toggle', 'textoncolor', 'selected_text'), ('take_coach_toggle', 'bgoncolor', 'selected'),
            ('take_coach_message', 'textcolor', 'text'),
            *((f'take_replay_{direction}_{control}', attribute, role)
              for direction, _ in DIRECTIONS
              for control, attribute, role in (
                  ('label', 'textcolor', 'text'),
                  ('button', 'textcolor', 'text'), ('button', 'bgcolor', 'field'),
                  ('button', 'bgoncolor', 'selected'), ('button', 'textoncolor', 'selected_text'),
                  ('loop', 'textcolor', 'text'), ('loop', 'bgcolor', 'field'),
                  ('loop', 'bgoncolor', 'selected'), ('loop', 'textoncolor', 'selected_text'),
              )),
        ):
            commands.append(f'script send {varname} {attr} ' + ' '.join(map(str, palette[role])))
        boxes['ui-palette-'+str(theme)]['text'] += ', ' + ', '.join(commands)
    ui.obj('take-coach-mode-tag', 'prepend followgrid')
    ui.wire('take-coach-toggle', 'take-coach-mode-tag')
    ui.wire('take-coach-mode-tag', 'out')
    ui.obj('take-coach-route', 'route takecoach', 1, 2)
    ui.obj('take-coach-select', 'sel '+' '.join(map(str, range(len(MESSAGES)))), 1, len(MESSAGES)+1)
    ui.wire('in', 'take-coach-route')
    ui.wire('take-coach-route', 'take-coach-select')
    for code, label in enumerate(MESSAGES):
        node = 'take-coach-state-'+str(code)
        ui.msg(node, 'set '+label)
        ui.wire('take-coach-select', node, code)
        ui.wire(node, 'take-coach-message')
