"""Navigate to a recorded Arrangement measure and control its replay loop."""

DIRECTIONS = (('early', 'Devreme'), ('late', 'Târziu'))
MEASURE_TABLE = 'coll #0_vtm_replay_measures 1 @embed 0'
LOOP_PROPERTIES = ('loop', 'loop_start', 'loop_length')


def add_replay(p, ui):
    _remember_measure_starts(p)
    for prop in LOOP_PROPERTIES:
        observer = 'take-replay-live-'+prop
        p.obj(observer, 'live.observer '+prop, 2, 2)
        p.wire('bind-id', observer, 0, 1)
    for index, (direction, title) in enumerate(DIRECTIONS):
        _add_replay_commands(p, direction, index + 1, index + 3)
        _add_replay_button(ui, direction, title, 214 + 208 * index)


def _add_replay_button(ui, direction, title, x):
    def node(name):
        return f'take-replay-{direction}-{name}'

    button, label, controls = node('button'), node('label'), node('controls')
    ui.button(button, title, [x, 231, 200, 28])
    ui.p['boxes'][-1]['box'].update(
        varname=f'take_replay_{direction}_button', hidden=1, mode=0, active=0,
        hint='Reascultă pasajul. Mută cursorul la începutul măsurii când redarea este oprită.',
    )
    loop = node('loop')
    ui.button(loop, 'Buclă: dezactivată', [x, 263, 200, 28])
    ui.p['boxes'][-1]['box'].update(
        varname=f'take_replay_{direction}_loop', hidden=1, mode=0, active=0,
        hint=f'{title}. Activează sau dezactivează bucla pentru această măsură.',
    )
    ui.label(label, '', [x, 235, 200, 22], 12, varname=f'take_replay_{direction}_label')
    ui.obj(controls, (f'route takereplay{direction} takeseekready{direction} '
                      f'takeseekactive{direction} takeloopactive{direction} '
                      f'takeloopstate{direction}'), 1, 6)
    ui.wire('in', controls)
    ui.obj(node('present'), 'sel 0', 1, 2)
    ui.msg(node('clear-label'), 'set')
    ui.obj(node('format'), f'sprintf symout {title} · măsura %ld')
    ui.obj(node('set-label'), 'prepend set')
    ui.obj(node('set-button-text'), 'prepend text')
    ui.wire(controls, node('present'))
    ui.wire(node('present'), node('clear-label'))
    ui.wire(node('clear-label'), label)
    ui.wire(node('present'), node('format'), 1)
    ui.wire(node('format'), node('set-label'))
    ui.wire(node('set-label'), label)
    ui.wire(node('format'), node('set-button-text'))
    ui.wire(node('set-button-text'), button)
    ui.obj(node('hidden'), '== 0', 2, 1)
    ui.obj(node('hide-button'), 'prepend hidden')
    ui.obj(node('hide-label'), 'prepend hidden')
    ui.obj(node('active'), 'prepend active')
    ui.wire(controls, node('hidden'), 1)
    ui.wire(controls, node('hide-label'), 1)
    ui.wire(node('hide-label'), label)
    ui.wire(node('hidden'), node('hide-button'))
    ui.wire(node('hide-button'), button)
    ui.wire(node('hide-button'), loop)
    ui.wire(controls, node('active'), 2)
    ui.wire(node('active'), button)
    ui.msg(node('request'), 'takeseek'+direction)
    ui.wire(button, node('request'))
    ui.wire(node('request'), 'out')
    ui.obj(node('loop-active'), 'prepend active')
    ui.wire(controls, node('loop-active'), 3)
    ui.wire(node('loop-active'), loop)
    ui.obj(node('loop-state'), 'sel 0 1', 1, 3)
    ui.obj(node('loop-symbol'), 'tosymbol')
    ui.obj(node('loop-text'), 'prepend text')
    ui.wire(controls, node('loop-state'), 4)
    for index, status in enumerate(('dezactivată', 'activată')):
        message = node('loop-text-'+str(index))
        ui.msg(message, 'Buclă: '+status)
        ui.wire(node('loop-state'), message, index)
        ui.wire(message, node('loop-symbol'))
    ui.wire(node('loop-symbol'), node('loop-text'))
    ui.wire(node('loop-text'), loop)
    ui.msg(node('loop-request'), 'takeloop'+direction)
    ui.wire(loop, node('loop-request'))
    ui.wire(node('loop-request'), 'out')


def _remember_measure_starts(p):
    # Bracket the displayed bars/beats/sixteenths query with absolute position
    # reads. Discard samples that straddle a subdivision or position jump.
    meter, before, after = ('take-replay-'+name for name in ('meter', 'before', 'after'))
    p.obj('take-replay-sample', 'gate 1 0', 2, 1)
    p.obj('take-replay-sample-enabled', '== 1', 2, 1)
    p.wire('as-play-change', 'take-replay-sample-enabled')
    p.wire('take-replay-sample-enabled', 'take-replay-sample')
    p.wire('take-coach-bar-enabled', 'take-replay-sample', 0, 1)
    numerator = 'take-replay-numerator'
    for node, selector in ((meter, 'signature_denominator'), (numerator, 'signature_numerator'),
                           (before, 'current_song_time'),
                           (after, 'current_song_time')):
        p.msg(node+'-query', 'get '+selector)
        p.obj(node+'-song', 'live.object', 2, 1)
        p.obj(node+'-reply', 'route '+selector, 1, 2)
        p.wire('bind-id', node+'-song', 0, 1)
        p.wire(node+'-query', node+'-song')
        p.wire(node+'-song', node+'-reply')
    p.wire('take-replay-sample', meter+'-query')
    p.obj('take-replay-meter-read', 't b i', 1, 2)
    p.wire(meter+'-reply', 'take-replay-meter-read')
    p.wire('take-replay-meter-read', numerator+'-query')
    p.obj('take-replay-beat-width', 'expr 4. / $i1')
    p.obj('take-replay-unit-width', 'clip 0. 0.25', 3, 1)
    p.wire('take-replay-meter-read', 'take-replay-beat-width', 1)
    p.wire('take-replay-beat-width', 'take-replay-unit-width')
    p.obj('take-replay-numerator-read', 't b i', 1, 2)
    p.obj('take-replay-measure-length', 'expr $i1 * $f2', 2, 1)
    p.wire(numerator+'-reply', 'take-replay-numerator-read')
    p.wire('take-replay-numerator-read', 'take-replay-measure-length', 1)
    p.wire('take-replay-beat-width', 'take-replay-measure-length', 0, 1)
    p.wire('take-replay-numerator-read', before+'-query')
    p.obj('take-replay-before-read', 't b f', 1, 2)
    p.wire(before+'-reply', 'take-replay-before-read')
    p.wire('take-replay-before-read', 'take-coach-bar-query')
    p.obj('take-replay-measure-read', 't b i', 1, 2)
    p.wire('take-coach-bar-number', 'take-replay-measure-read')
    p.wire('take-replay-measure-read', after+'-query')

    p.obj('take-replay-match', 'expr (floor($f1 / $f3) == floor($f2 / $f3)) && ($f1 >= $f2)', 3, 1)
    p.obj('take-replay-start', 'expr floor($f1 / $f2) * $f2 - ($i3 - 1) * $f4 - ($i5 - 1) * 0.25', 5, 1)
    p.obj('take-replay-consistent', 'gate 1 0', 2, 1)
    p.obj('take-replay-nonnegative', 'split 0. 1000000000.', 3, 2)
    p.obj('take-replay-after-read', 't f f', 1, 2)
    p.wire(after+'-reply', 'take-replay-after-read')
    p.wire('take-replay-after-read', 'take-replay-match', 1)
    p.wire('take-replay-after-read', 'take-replay-start')
    p.wire('take-replay-before-read', 'take-replay-match', 1, 1)
    p.wire('take-replay-unit-width', 'take-replay-match', 0, 2)
    p.wire('take-replay-unit-width', 'take-replay-start', 0, 1)
    p.wire('take-coach-bar-number', 'take-replay-start', 1, 2)
    p.wire('take-replay-beat-width', 'take-replay-start', 0, 3)
    p.wire('take-coach-bar-number', 'take-replay-start', 2, 4)
    p.wire('take-replay-match', 'take-replay-consistent')
    p.wire('take-replay-start', 'take-replay-consistent', 0, 1)
    p.wire('take-replay-consistent', 'take-replay-nonnegative')
    p.obj('take-replay-store', 'pack 0 0. 0.', 3, 1)
    p.obj('take-replay-bar-key', 'i 0', 2, 1)
    p.obj('take-replay-store-order', 't b f', 1, 2)
    p.obj('take-replay-measures', MEASURE_TABLE, 1, 4)
    p.wire('take-replay-measure-read', 'take-replay-bar-key', 1, 1)
    p.wire('take-replay-measure-length', 'take-replay-store', 0, 2)
    p.wire('take-replay-nonnegative', 'take-replay-store-order')
    p.wire('take-replay-store-order', 'take-replay-store', 1, 1)
    p.wire('take-replay-store-order', 'take-replay-bar-key')
    p.wire('take-replay-bar-key', 'take-replay-store')
    p.wire('take-replay-store', 'take-replay-measures')
    p.msg('take-replay-clear-measures', 'clear')
    p.obj('take-replay-recording-change', 'change 0', 3, 3)
    p.obj('take-replay-new-take', 'sel 1', 1, 2)
    p.wire('ast-recording', 'take-replay-recording-change')
    p.wire('take-replay-recording-change', 'take-replay-new-take')
    p.wire('take-replay-new-take', 'take-replay-clear-measures')
    p.wire('api-lost', 'take-replay-clear-measures')
    p.wire('take-replay-clear-measures', 'take-replay-measures')


def _add_replay_commands(p, direction, seek_outlet, loop_outlet):
    def node(name):
        return f'take-replay-{direction}-{name}'

    def loop_node(name):
        return node('loop-'+name)

    p.obj(node('measure'), 't i b', 1, 2)
    p.obj(node('present'), 'sel 0', 1, 2)
    p.obj(node('lookup'), MEASURE_TABLE, 1, 4)
    p.msg(node('no-target'), '-1. 0.')
    p.obj(node('measure-values'), 'unpack -1. 0.', 1, 2)
    p.obj(node('target'), 'f -1.', 2, 1)
    p.obj(loop_node('target'), 'f -1.', 2, 1)
    p.obj(loop_node('length'), 'f 0.', 2, 1)
    p.obj(node('assign'), 't f f', 1, 2)
    p.obj(node('ready'), 'expr $f1 >= 0.')
    p.obj(node('ready-tag'), 'prepend takeseekready'+direction)
    p.obj(node('active-tag'), 'prepend takeseekactive'+direction)
    p.obj(node('permit'), 'pak -1 -1 0', 3, 1)
    p.obj(node('unpack'), 'unpack 0 0 0', 1, 3)
    p.obj(node('allowed'), 'expr ($i1 == 0) && ($i2 == 0) && ($i3 == 1)', 3, 1)
    p.obj(loop_node('allowed'), 'expr ($i1 == 1) && ($f2 > 0.)', 2, 1)
    p.obj(node('destination'), 'split 0. 1000000000.', 3, 2)
    p.msg(node('set-marker'), 'set start_time $1')
    p.msg(node('set-position'), 'set current_song_time $1')
    p.obj(loop_node('order'), 't f b f', 1, 3)
    p.obj(loop_node('enable-order'), 't b f', 1, 2)
    p.msg(loop_node('set-start'), 'set loop_start $1')
    p.msg(loop_node('set-length'), 'set loop_length $1')
    p.msg(loop_node('enable'), 'set loop 1')

    p.wire(f'take-coach-replay-{direction}-change', node('measure'))
    p.wire(node('measure'), node('no-target'), 1)
    p.wire(node('measure'), node('present'))
    p.wire(node('present'), node('lookup'), 1)
    p.wire(node('no-target'), node('measure-values'))
    p.wire('take-replay-clear-measures', node('no-target'))
    p.wire(node('lookup'), node('measure-values'))
    p.wire(node('measure-values'), loop_node('length'), 1, 1)
    p.wire(node('measure-values'), loop_node('allowed'), 1, 1)
    p.wire(node('measure-values'), node('assign'))
    p.wire(node('assign'), node('target'), 1, 1)
    p.wire(node('assign'), loop_node('target'), 1, 1)
    p.wire(node('assign'), node('ready'))
    p.wire(node('ready'), node('ready-tag'))
    p.wire(node('ready-tag'), 'popup')
    for inlet, source in enumerate(('as-play-change', 'lat-observe-0', node('ready'))):
        p.wire(source, node('permit'), 0, inlet)
        p.wire(node('unpack'), node('allowed'), inlet, inlet)
    p.wire(node('permit'), node('unpack'))
    p.wire(node('allowed'), node('active-tag'))
    p.wire(node('active-tag'), 'popup')
    p.wire(node('allowed'), loop_node('allowed'))
    _when_transport_allows(p, node, 'take-coach-command', seek_outlet, node('target'))
    _add_loop_toggle(p, loop_node, direction, loop_outlet, node('measure-values'))
    p.wire(node('target'), node('destination'))
    p.wire(node('destination'), node('set-marker'))
    p.wire(node('destination'), node('set-position'))
    p.wire(node('set-marker'), node('seek-song'))
    p.wire(node('set-position'), node('seek-song'))

    # Write the native loop before moving the insert marker for Space playback.
    p.wire(loop_node('target'), loop_node('order'))
    p.wire(loop_node('order'), loop_node('set-start'), 2)
    p.wire(loop_node('order'), loop_node('length'), 1)
    p.wire(loop_node('length'), loop_node('enable-order'))
    p.wire(loop_node('enable-order'), loop_node('set-length'), 1)
    p.wire(loop_node('enable-order'), loop_node('enable'))
    for name in ('set-start', 'set-length', 'enable'):
        p.wire(loop_node(name), loop_node('seek-song'))
    p.wire(loop_node('order'), node('destination'))


def _add_loop_toggle(p, node, direction, command_outlet, measure):
    # Live has one Arrangement loop. Match both bounds to identify this cue.
    p.obj(node('ranges'), 'pak 0 -1. 0. -1. 0.', 5, 1)
    p.obj(node('bounds'), 'unpack 0 0. 0. 0. 0.', 1, 5)
    p.obj(node('matches'), ('expr ($i1 == 1) && ($f4 >= 0.) && ($f5 > 0.) && '
                            '($f2 > $f4 - 0.00001) && ($f2 < $f4 + 0.00001) && '
                            '($f3 > $f5 - 0.00001) && ($f3 < $f5 + 0.00001)'), 5, 1)
    for index, prop in enumerate(LOOP_PROPERTIES):
        p.wire('take-replay-live-'+prop, node('ranges'), 0, index)
    p.wire(measure, node('ranges'), 0, 3)
    p.wire(measure, node('ranges'), 1, 4)
    p.wire(node('ranges'), node('bounds'))
    for index in range(5):
        p.wire(node('bounds'), node('matches'), index, index)
    p.obj(node('state'), 'change -1', 3, 3)
    p.obj(node('state-tag'), 'prepend takeloopstate'+direction)
    p.obj(node('current'), 'i 0', 2, 1)
    p.obj(node('action'), 'sel 0 1', 1, 3)
    p.wire(node('matches'), node('state'))
    p.wire(node('state'), node('state-tag'))
    p.wire(node('state-tag'), 'popup')
    p.wire(node('state'), node('current'), 0, 1)
    p.wire('take-coach-command', node('current'), command_outlet)
    p.wire(node('current'), node('action'))

    def off(name):
        return node('off-'+name)

    p.obj(off('permit'), 'pak 0 -1', 2, 1)
    p.obj(off('unpack'), 'unpack 0 0', 1, 2)
    p.obj(off('allowed'), 'expr ($i1 == 1) && ($i2 == 0)', 2, 1)
    p.wire(node('state'), off('permit'))
    p.wire('lat-observe-0', off('permit'), 0, 1)
    p.wire(off('permit'), off('unpack'))
    for index in range(2):
        p.wire(off('unpack'), off('allowed'), index, index)

    p.obj(node('active-pair'), 'pak 0 0', 2, 1)
    p.obj(node('active-states'), 'unpack 0 0', 1, 2)
    p.obj(node('active'), 'expr ($i1 == 1) || ($i2 == 1)', 2, 1)
    p.obj(node('active-tag'), 'prepend takeloopactive'+direction)
    p.wire(node('allowed'), node('active-pair'))
    p.wire(off('allowed'), node('active-pair'), 0, 1)
    p.wire(node('active-pair'), node('active-states'))
    for index in range(2):
        p.wire(node('active-states'), node('active'), index, index)
    p.wire(node('active'), node('active-tag'))
    p.wire(node('active-tag'), 'popup')

    p.msg(off('disable'), 'set loop 0')
    _when_transport_allows(p, node, node('action'), 0, node('target'))
    _when_transport_allows(p, off, node('action'), 1, off('disable'), stopped=False)
    p.wire(off('disable'), off('seek-song'))


def _when_transport_allows(p, node, source, command_outlet, target, *, stopped=True):
    p.obj(node('click'), 'gate 1 0', 2, 1)
    p.obj(node('send'), 'gate 1 0', 2, 1)
    p.obj(node('seek-song'), 'live.object', 2, 1)
    p.msg(node('read-rec'), 'get record_mode')
    p.obj(node('check-rec'), 'sel 0', 1, 2)
    p.obj(node('defer'), 'deferlow')

    p.wire(node('allowed'), node('click'))
    p.wire(node('allowed'), node('send'))
    p.wire(source, node('click'), command_outlet, 1)
    p.wire('bind-id', node('seek-song'), 0, 1)
    if stopped:
        p.msg(node('read-play'), 'get is_playing')
        p.obj(node('seek-reply'), 'route is_playing record_mode', 1, 3)
        p.obj(node('check-play'), 'sel 0', 1, 2)
        p.wire(node('click'), node('read-play'))
        p.wire(node('read-play'), node('seek-song'))
        p.wire(node('seek-reply'), node('check-play'))
        p.wire(node('check-play'), node('read-rec'))
        p.wire(node('check-rec'), node('defer'))
        p.wire(node('defer'), node('send'), 0, 1)
    else:
        p.obj(node('seek-reply'), 'route record_mode', 1, 2)
        p.wire(node('click'), node('defer'))
        p.wire(node('defer'), node('read-rec'))
        p.wire(node('check-rec'), node('send'), 0, 1)
    p.wire(node('seek-song'), node('seek-reply'))
    p.wire(node('read-rec'), node('seek-song'))
    p.wire(node('seek-reply'), node('check-rec'), int(stopped))
    p.wire(node('send'), target)
