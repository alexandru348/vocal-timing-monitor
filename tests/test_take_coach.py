import unittest

import numpy as np

from assistant_clarity import make_clarity_patch
from assistant_preflight import OUTPUTS
from gen_harness import Engine, compile_harness, load_library
from preflight_harness import ready
from take_coach import MAX_REFERENCE_SHARE, MESSAGES, SRC
from take_replay import LOOP_PROPERTIES
from test_assistant_bleed import BleedEngine, beats, shift
from test_assistant_clarity import ClarityGraph
from test_assistant_features import FeatureEngine
from test_assistant_grid import project
from test_assistant_voiced_attacks import VoicedAttacks
from test_static import boxmap, edges, walk


class TakeGate(Engine):
    params = compile_harness(SRC/'vtm_take_coach_gate.genexpr', 'take_gate_harness', inputs=3, outputs=3)
    lib = load_library('take_gate_harness', inputs=3)
    output_count = 3


class TakeCoach(Engine):
    params = compile_harness(SRC/'vtm_take_coach.genexpr', 'take_coach_harness', inputs=8, outputs=3)
    lib = load_library('take_coach_harness', inputs=8)
    output_count = 3

    def observations(self, seconds, *, accents, state=3, division=4, clipping=0, rec=None, bars=0, output=0):
        attacks = np.zeros(round(seconds * self.sr))
        signed = attacks.copy()
        for when, delta in accents:
            at = round(when * self.sr)
            attacks[at] = 1
            signed[at] = delta
        states = np.broadcast_to(state, attacks.shape)
        rec = np.isin(states, (2, 3)) if rec is None else rec
        return self.run(left=states, right=attacks, phase=signed,
                        extra=(600 * 4 / division, division, clipping, rec, bars))[:, output]


class ReplayGraph(ClarityGraph):
    def __init__(self):
        super().__init__(guided_stop=True, live_coaching=True)
        measure_data = {}
        for node in ('take-replay-measures', 'take-replay-early-lookup', 'take-replay-late-lookup'):
            self.state['root/'+node]['data'] = measure_data
        self.position_reads = (0., 0.)
        self.meter = 4
        self.numerator = 4
        self.beat_display = '001.01.01.000'
        self.seek_commands = []

    def send(self, id, msg=('bang',), inlet=0):
        if not inlet and id.startswith('root/take-') and id.endswith('-song'):
            if msg == ('call', 'get_current_beats_song_time'):
                self.calls.append(msg)
                self.emit(id, (msg[1], self.beat_display))
                return
            if msg[0] == 'set':
                self.seek_commands.append(msg)
                if msg[1] in LOOP_PROPERTIES:
                    self.set_arrangement_loop(**{msg[1]: msg[2]})
                return
            if msg[0] == 'get':
                values = {'signature_denominator': self.meter, 'signature_numerator': self.numerator,
                          'is_playing': int(self.playing),
                          'record_mode': self.recording}
                if msg[1] == 'current_song_time':
                    value = self.position_reads[int(id.endswith('after-song'))]
                else:
                    value = values[msg[1]]
                self.emit(id, (msg[1], value))
                return
        super().send(id, msg, inlet)

    def set_arrangement_loop(self, **values):
        for prop, value in values.items():
            setattr(self, prop, value)
            self.emit('root/take-replay-live-'+prop, (value,))

    def start_take(self):
        self.playing, self.recording = True, 1
        self.emit('root/as-play-change', (1,))
        self.emit('root/lat-observe-0', (1,))
        self.send('root/popup/take-coach-toggle', (1,))

    def stop_take(self):
        self.playing, self.recording = False, 0
        self.emit('root/as-play-change', (0,))
        self.emit('root/lat-observe-0', (0,))


class TakeCoachTest(unittest.TestCase):
    def test_feedback_depends_on_three_recent_observations_in_the_same_direction(self):
        sr = 1000
        for delta, message in ((12, 4), (-91, 5), (91, 6), (290, 9), (49, 9)):
            with self.subTest(delta=delta):
                engine = TakeCoach(sr)
                output = engine.observations(8, accents=[(t, delta) for t in (.6, 1.2, 1.8)])
                np.testing.assert_array_equal(output[:600], 3)
                np.testing.assert_array_equal(output[600:1800], 10)
                self.assertEqual(output[1800], message)
                self.assertEqual(output[-1], 8)
        engine = TakeCoach(sr)
        mixed = engine.observations(3, accents=[(.6, 91), (.7, 95), (1.2, 91), (1.8, -90)])
        np.testing.assert_array_equal(mixed[600:1800], 10)
        np.testing.assert_array_equal(mixed[1800:], 9)

    def test_one_unclear_accent_does_not_reset_three_matching_observations(self):
        engine = TakeCoach(1000)
        output = engine.observations(4, accents=[(.6, 5), (1.2, 49), (1.8, 6), (2.4, 7)])
        self.assertEqual(output[1800], 9)
        np.testing.assert_array_equal(output[2400:], 4)

    def test_two_tight_accents_can_be_supported_by_one_borderline_accent(self):
        for deviations, division, expected in (
            ((-2, -42, -2), 4, 4), ((-42, 18, -12), 4, 4),
            ((-42, 18, -42), 4, 9), ((-46, 18, -12), 4, 9),
            ((-2, 32, 12), 16, 4), ((-2, 34, 12), 16, 9),
        ):
            with self.subTest(deviations=deviations, division=division):
                accents = list(zip((.6, 1.2, 1.8), deviations))
                output = TakeCoach(1000).observations(3, accents=accents, division=division)
                np.testing.assert_array_equal(output[1800:], expected)

    def test_no_confirmed_accents_gets_a_neutral_prompt(self):
        output = TakeCoach(1000).observations(4, accents=[])
        np.testing.assert_array_equal(output[:3000], 3)
        np.testing.assert_array_equal(output[3000:], 8)

    def test_mic_overload_warns_while_waiting_but_does_not_hide_confirmed_advice(self):
        engine = TakeCoach(1000)
        accents = [(.6, 5), (1.2, 6), (1.8, 7)]
        clipping = np.ones(5000)
        clipping[750] = 2  # Reference-only clipping does not trigger a mic warning.
        clipping[800] = 3  # Both inputs over limit still indicate mic overload.
        output = engine.observations(5, accents=accents, clipping=clipping)
        np.testing.assert_array_equal(output[:1800], 11)
        np.testing.assert_array_equal(output[1800:], 4)
        ref_only = TakeCoach(1000).observations(1, accents=[], clipping=2)
        np.testing.assert_array_equal(ref_only, 3)
        waiting = TakeCoach(1000).observations(1, accents=[], state=2, clipping=1)
        np.testing.assert_array_equal(waiting, 2)
        self.assertEqual(engine.observations(1, accents=[], state=1, clipping=1)[0], 13)

    def test_new_tip_stays_readable_through_mixed_accents_and_a_reference_gap(self):
        engine = TakeCoach(1000)
        output = engine.observations(7, accents=[(.6, 5), (1.2, 9), (1.8, 6), (2.1, -100)],
                                     state=np.where(np.arange(7000) < 2500, 3, 2))
        np.testing.assert_array_equal(output[:600], 3)
        np.testing.assert_array_equal(output[600:1800], 10)
        np.testing.assert_array_equal(output[1800:6800], 4)
        np.testing.assert_array_equal(output[6800:], 2)

    def test_tip_updates_when_new_trend_is_confirmed(self):
        engine = TakeCoach(1000)
        output = engine.observations(7, accents=[(.6, 5), (1.2, 9), (1.8, 6),
                                                (5, 100), (5.6, 100), (6.2, 100)])
        self.assertEqual(output[6799], 4)
        self.assertEqual(output[6800], 6)
        self.assertEqual(engine.observations(1, accents=[], state=1)[0], 17)
        self.assertEqual(engine.observations(1, accents=[])[0], 3)

    def test_take_and_grid_changes_discard_old_observations(self):
        engine = TakeCoach(1000)
        engine.observations(2, accents=[(.6, -100), (1.2, -100)])
        self.assertEqual(engine.observations(1, accents=[], state=1)[-1], 12)
        self.assertEqual(engine.observations(1, accents=[(.6, -100)])[-1], 10)
        engine.observations(1, accents=[(.2, -100)])
        self.assertEqual(engine.observations(1, accents=[(.6, -50)], division=16)[-1], 10)

    def test_summary_remembers_all_tips_in_one_take_until_the_next_recording(self):
        engine = TakeCoach(1000)
        accents = [(section+beat, delta) for section, delta in ((0, -100), (6, 0), (12, 100))
                   for beat in (.6, 1.2, 1.8)]
        live = engine.observations(18, accents=accents)
        self.assertEqual(set(live).intersection((4, 5, 6)), {4, 5, 6})
        np.testing.assert_array_equal(engine.observations(10, accents=[], state=1), 19)
        self.assertEqual(engine.observations(4, accents=[])[0], 3)
        np.testing.assert_array_equal(engine.observations(1, accents=[], state=1), 12)

    def test_summary_survives_a_reference_gap_and_only_finalizes_when_rec_ends(self):
        engine = TakeCoach(1000)
        engine.observations(3, accents=[(.6, 5), (1.2, 6), (1.8, 7)])
        self.assertEqual(engine.observations(6, accents=[], state=2)[-1], 2)
        self.assertEqual(engine.observations(1, accents=[], state=0, rec=1)[-1], 0)
        self.assertEqual(engine.observations(1, accents=[], state=0, rec=0)[-1], 0)
        self.assertEqual(engine.observations(1, accents=[], state=1)[-1], 13)
        engine.observations(3, accents=[], state=7, rec=1)
        self.assertEqual(engine.observations(1, accents=[], state=1)[-1], 1)

    def test_replay_starts_at_the_oldest_accent_in_the_first_confirmed_passage(self):
        engine = TakeCoach(1000)
        early = [(t, -100) for t in (.6, 1.2, 1.8)]
        late = [(t, 100) for t in (.6, 1.2, 1.8)]
        bars = np.where(np.arange(6000) < 1000, 12, 13)
        np.testing.assert_array_equal(engine.observations(6, accents=early, bars=bars, output=1), 0)
        engine.observations(6, accents=late, bars=14)
        replay = engine.observations(1, accents=[], state=1, bars=15, output=slice(1, 3))
        np.testing.assert_array_equal(replay, np.broadcast_to((12, 14), replay.shape))
        engine.observations(6, accents=late, bars=23)
        replay = engine.observations(1, accents=[], state=1, bars=24, output=slice(1, 3))
        np.testing.assert_array_equal(replay, np.broadcast_to((0, 23), replay.shape))

    def test_replay_keeps_both_directions_even_with_a_live_tip_held(self):
        for first in (100, -100):
            with self.subTest(first=first):
                engine = TakeCoach(1000)
                engine.observations(2, accents=[(t, first) for t in (.6, 1.2, 1.8)], bars=9)
                later = engine.observations(2.1, accents=[(t, -first) for t in (.6, 1.2, 1.8)], bars=11)
                np.testing.assert_array_equal(later, 6 if first > 0 else 5)
                recap = engine.observations(1, accents=[], state=1, output=slice(None))
                expected = (18, 11, 9) if first > 0 else (18, 9, 11)
                np.testing.assert_array_equal(recap, np.broadcast_to(expected, recap.shape))

    def test_replay_skips_unavailable_positions_and_near_grid_passages(self):
        engine = TakeCoach(1000)
        early = [(t, -100) for t in (.6, 1.2, 1.8)]
        engine.observations(6, accents=early + [(t, 15) for t in (3.2, 3.8, 4.4)])
        np.testing.assert_array_equal(engine.observations(1, accents=[], state=1, output=1), 0)
        bars = np.where(np.arange(6000) < 1000, 0, 33)
        engine.observations(6, accents=early, bars=bars)
        np.testing.assert_array_equal(engine.observations(1, accents=[], state=1, output=1), 33)
        engine.observations(6, accents=[(t, 15) for t in (.6, 1.2, 1.8)], bars=34)
        np.testing.assert_array_equal(engine.observations(1, accents=[], state=1, output=1), 0)

    def test_feedback_continues_two_minutes_into_the_same_take(self):
        engine = TakeCoach(1000)
        for _ in range(24):
            clean = engine.observations(5, accents=[(.6, 12), (1.2, 12), (1.8, 12),
                                                    (2.4, 12), (3.0, 12), (3.6, 12), (4.2, 12)])
            self.assertEqual(clean[-1], 4)
        early = engine.observations(3, accents=[(.6, -100), (1.2, -100), (1.8, -100)])
        self.assertEqual(early[1800], 5)

    def test_gate_requires_opt_in_recording_and_a_reference(self):
        gate = TakeGate(1000)

        def step(rec=1, permit=1, stage=0):
            return gate.run(left=[rec], right=[permit], phase=[stage])[-1].tolist()

        self.assertEqual(step(), [0, 0, 0])
        gate.set(followgrid=1)
        self.assertEqual(step(rec=0), [0, 1, 0])
        self.assertEqual(step(permit=0), [0, 2, 0])
        self.assertEqual(step(), [3, 3, 1])
        self.assertEqual(step(stage=3), [0, 7, 0])

    def test_mic_peaks_do_not_reset_coaching_clock_or_open_normal_timing_permit(self):
        p = ready(recording=1)
        p.signal(seconds=.25)
        frames = p.signal(mic=1.8, seconds=.2)
        clipped = frames[:, OUTPUTS.index('clipping')] == 1
        self.assertTrue(np.any(clipped))
        self.assertFalse(np.any(frames[clipped, OUTPUTS.index('timing_probe_permit')]))
        self.assertTrue(np.all(frames[:, OUTPUTS.index('coach_timing_permit')] == 1))
        self.assertEqual(np.ptp(frames[:, OUTPUTS.index('coach_epoch')]), 0)
        ref_clipped = p.signal(mic=1.6, ref=1.5, seconds=.2)
        self.assertEqual(ref_clipped[-1, OUTPUTS.index('coach_timing_permit')], 0)
        p.set(calibrationvalid=0)
        self.assertFalse(np.any(p.signal(seconds=.45)[:, OUTPUTS.index('coach_timing_permit')]))

    def test_synthetic_voice_over_the_beat_reaches_the_expected_tip(self):
        sr, seconds, delay = 44100, 5, 91.8
        positions = np.arange(.3, seconds-.3, .3)
        reference = (beats(sr, positions, seconds, 4), beats(sr, positions, seconds, 9))
        t = np.arange(round(.19*sr)) / sr
        vowel = .135*(np.sin(2*np.pi*153*t)+.25*np.sin(2*np.pi*306*t))*np.exp(-4*t)
        for delta, expected in ((None, None), (0, 4), (-100, 5), (100, 6)):
            for gain, hard_clip in ((1, False), (16, False), (16, True)):
                with self.subTest(delta=delta, gain=gain, hard_clip=hard_clip):
                    self.check_synthetic_take(sr, reference, delay, vowel, delta, expected, gain, hard_clip)

    def check_synthetic_take(self, sr, reference, delay, vowel, delta, expected, gain, hard_clip):
        left, right = (shift(.24*x, sr, delay) for x in reference)
        if delta is not None:
            for beat in (1.2, 1.8, 2.4, 3., 3.6):
                attack = round((beat+(delay+delta)/1000)*sr)
                left[attack:attack+len(vowel)] += vowel
                right[attack:attack+len(vowel)] += .8*vowel
        left, right = left * gain, right * gain
        if hard_clip:
            left, right = np.clip(left, -1, 1), np.clip(right, -1, 1)
        preflight = ready(sr=sr, recording=1, offsetms=delay).run(left, reference[0],
                                                   right_mic=right, right_ref=reference[1])
        fields = {name: preflight[:, OUTPUTS.index(name)] for name in
                  ('coach_timing_permit', 'coach_epoch', 'rawphase', 'periodms', 'appliedoffsetms', 'clipping')}
        permit, epoch, phase, period, offset, clipping = fields.values()
        gate = TakeGate(sr, followgrid=1).run(left=np.ones_like(permit), right=permit,
                                             phase=np.zeros_like(permit))
        listening = gate[:, 2]
        features = FeatureEngine(sr=sr, hostcontext=1).run(left=left, right=right,
            phase=phase, extra=(listening, epoch, period, offset))
        bleed = BleedEngine(sr=sr).run_probe((left, right), reference, features,
                                            permit=listening, epoch=epoch, offset=offset)
        candidate = (bleed[:, 0] == 1) & (bleed[:, 8] < MAX_REFERENCE_SHARE)
        voice = VoicedAttacks(sr=sr).run(left=left, right=right, phase=gate[:, 0],
            extra=(2, listening, 0, 0, candidate, *bleed[:, 1:4].T, 0))
        grid = project(voice[:, 1], period=voice[:, 2], offset=voice[:, 3],
                       event=voice[:, 7], context=listening)
        advice = TakeCoach(sr).run(left=gate[:, 1], right=grid[:, 0], phase=grid[:, 1],
                                    extra=(grid[:, 2], 4, clipping, 1, 12))[:, 0]
        self.assertEqual(bool(clipping.any()), gain > 1)
        if delta is not None:
            self.assertIn(expected, set(advice), grid[grid[:, 0] == 1, 1].tolist())
            self.assertEqual(set(advice).intersection((4, 5, 6)), {expected})
        else:
            self.assertFalse(np.isin(advice, [4, 5, 6]).any())

    def test_device_wires_feedback_to_display_and_leaves_the_stop_and_audio_paths_intact(self):
        root = make_clarity_patch(guided_stop=True, live_coaching=True)['patcher']
        previous = make_clarity_patch(guided_stop=True)['patcher']
        self.assertTrue(set(edges(previous)) <= set(edges(root)))
        for _, graph in walk(root):
            nodes = boxmap(graph)
            for source, target in edges(graph):
                self.assertLess(source[1], nodes[source[0]]['numoutlets'])
                self.assertLess(target[1], nodes[target[0]]['numinlets'])
        self.assertIn((('take-coach-onset', 0), ('take-coach-voice', 7)), edges(root))
        self.assertIn((('take-coach-features', 0), ('take-coach-bleed', 4)), edges(root))
        self.assertIn((('apf-engine', OUTPUTS.index('coach_timing_permit')), ('take-coach-gate', 1)), edges(root))
        self.assertIn((('take-coach-voice', 7), ('take-coach-grid', 0)), edges(root))
        self.assertIn((('take-coach-grid', 0), ('take-coach-feedback', 1)), edges(root))
        self.assertIn((('apf-engine', 8), ('take-coach-feedback', 5)), edges(root))
        self.assertIn((('ast-recording-signal', 0), ('take-coach-feedback', 6)), edges(root))
        self.assertIn((('take-coach-bar-signal', 0), ('take-coach-feedback', 7)), edges(root))
        self.assertIn((('take-coach-feedback', 1), ('take-coach-replay-early-snapshot', 0)), edges(root))
        self.assertIn((('take-coach-feedback', 2), ('take-coach-replay-late-snapshot', 0)), edges(root))
        self.assertFalse(any(source[0].startswith('take-coach') and
                             target[0] in ('as-request-gate', 'plugout')
                             for source, target in edges(root)))
        graph = ClarityGraph(guided_stop=True, live_coaching=True).initialized()
        graph.click('take-coach-toggle')
        for state in (5, 8, 9, 10, 11, *range(12, 20)):
            graph.emit('root/take-coach-snapshot', (state,))
            self.assertEqual(' '.join(graph.state['root/popup/take-coach-message']['label']), MESSAGES[state])

    def test_live_measure_reply_and_replay_display(self):
        graph = ReplayGraph().initialized()
        query = ('call', 'get_current_beats_song_time')
        graph.emit('root/take-coach-bar-rate', ('bang',))
        self.assertNotIn(query, graph.calls)
        graph.emit('root/lat-observe-0', (1,))
        graph.emit('root/take-coach-bar-rate', ('bang',))
        self.assertNotIn(query, graph.calls)
        graph.click('take-coach-toggle')
        graph.emit('root/take-coach-bar-rate', ('bang',))
        self.assertEqual(graph.calls[-1], query)
        graph.emit('root/take-coach-bar-song', ('get_current_beats_song_time', '012.03.01.000'))
        signal = graph.state['root/take-coach-bar-signal']['controls']
        self.assertEqual(signal[-1], (0, (12,)))
        graph.send('root/ast-rec-off', (0,))
        self.assertEqual(signal[-1], (0, (0,)))
        for direction, position, title in (('early', 12, 'Devreme'), ('late', 23, 'Târziu')):
            display = graph.state[f'root/popup/take-replay-{direction}-label']
            snapshot = f'root/take-coach-replay-{direction}-snapshot'
            graph.emit(snapshot, (position,))
            self.assertEqual(' '.join(display['label']), f'{title} · măsura {position}')
            graph.emit(snapshot, (0,))
            self.assertEqual(' '.join(display['label']), '')

    def test_seek_sets_marker_and_cursor_from_the_measured_position_without_playing(self):
        for denominator, display, positions, start in (
            (4, '010.02.02.055', (37.30, 37.32), 36.),
            (8, '012.03.02.077', (42.81, 42.83), 41.5),
            (16, '006.02.01.030', (6.55, 6.60), 6.25),
            (4, '001.01.01.042', (.03, .045), 0.),
        ):
            with self.subTest(display=display, denominator=denominator):
                graph = ReplayGraph().initialized()
                graph.start_take()
                graph.meter, graph.beat_display, graph.position_reads = denominator, display, positions
                graph.emit('root/take-coach-bar-rate', ('bang',))
                graph.stop_take()
                measure = int(display.split('.')[0])
                graph.emit('root/take-coach-replay-early-snapshot', (measure,))
                button = graph.state['root/popup/take-replay-early-button']
                self.assertEqual(button['text'], f'Devreme · măsura {measure}')
                self.assertFalse(button['hidden'])
                self.assertTrue(button['active'])
                graph.click('take-replay-early-button')
                graph.drain()
                self.assertEqual(graph.seek_commands,
                                 [('set', 'start_time', start), ('set', 'current_song_time', start)])
                self.assertFalse(graph.playing)
                self.assertNotIn(('call', 'start_playing'), graph.calls)

    def test_both_replay_buttons_keep_their_own_destination(self):
        graph = ReplayGraph().initialized()
        graph.start_take()
        for measure, position in ((10, 36.), (14, 52.)):
            graph.beat_display = f'{measure:03}.01.01.010'
            graph.position_reads = (position + .02, position + .03)
            graph.emit('root/take-coach-bar-rate', ('bang',))
        graph.stop_take()
        for direction, measure, title in (('early', 10, 'Devreme'), ('late', 14, 'Târziu')):
            graph.emit(f'root/take-coach-replay-{direction}-snapshot', (measure,))
            button = graph.state[f'root/popup/take-replay-{direction}-button']
            self.assertEqual(button['text'], f'{title} · măsura {measure}')
            self.assertFalse(button['hidden'])
            self.assertTrue(button['active'])

        graph.click('take-replay-late-button')
        graph.click('take-replay-early-button')
        graph.drain()
        self.assertEqual(graph.seek_commands,
                         [('set', 'start_time', 52.), ('set', 'current_song_time', 52.),
                          ('set', 'start_time', 36.), ('set', 'current_song_time', 36.)])
        self.assertFalse(graph.playing)
        self.assertNotIn(('call', 'start_playing'), graph.calls)

    def test_replay_loop_uses_each_cues_recorded_meter_without_starting_playback(self):
        graph = ReplayGraph().initialized()
        graph.start_take()
        for measure, position, numerator, denominator in ((22, 84., 4, 4), (48, 188., 7, 8)):
            graph.beat_display = f'{measure:03}.01.01.010'
            graph.position_reads = (position + .02, position + .03)
            graph.numerator, graph.meter = numerator, denominator
            graph.emit('root/take-coach-bar-rate', ('bang',))
        graph.stop_take()
        graph.numerator, graph.meter = 3, 4
        for direction, measure in (('early', 22), ('late', 48)):
            graph.emit(f'root/take-coach-replay-{direction}-snapshot', (measure,))
            button = graph.state[f'root/popup/take-replay-{direction}-loop']
            self.assertFalse(button['hidden'])
            self.assertTrue(button['active'])
            graph.click(f'take-replay-{direction}-loop')
            graph.drain()
            self.assertEqual(button['text'], 'Buclă: activată')
        self.assertEqual(graph.state['root/popup/take-replay-early-loop']['text'],
                         'Buclă: dezactivată')
        self.assertEqual(graph.seek_commands, [
            ('set', 'loop_start', 84.), ('set', 'loop_length', 4.), ('set', 'loop', 1),
            ('set', 'start_time', 84.), ('set', 'current_song_time', 84.),
            ('set', 'loop_start', 188.), ('set', 'loop_length', 3.5), ('set', 'loop', 1),
            ('set', 'start_time', 188.), ('set', 'current_song_time', 188.),
        ])
        self.assertFalse(graph.playing)
        self.assertNotIn(('call', 'start_playing'), graph.calls)

    def test_same_replay_loop_turns_off_with_transport_running_or_stopped(self):
        for playing in (False, True):
            with self.subTest(playing=playing):
                graph, loop = self.replay_loop_graph()
                self.assertEqual(loop['text'], 'Buclă: dezactivată')
                graph.click('take-replay-early-loop')
                graph.drain()
                self.assertEqual(loop['text'], 'Buclă: activată')
                graph.seek_commands.clear()
                graph.playing = playing
                graph.emit('root/as-play-change', (int(playing),))
                self.assertTrue(loop['active'])
                graph.click('take-replay-early-loop')
                graph.drain()
                self.assertEqual(graph.seek_commands, [('set', 'loop', 0)])
                self.assertEqual(loop['text'], 'Buclă: dezactivată')
                self.assertEqual(graph.playing, playing)
                self.assertEqual(bool(loop['active']), not playing)
                self.assertNotIn(('call', 'stop_playing'), graph.calls)

    def test_replay_loop_label_follows_native_enable_and_both_bounds(self):
        graph, loop = self.replay_loop_graph()
        graph.set_arrangement_loop(loop=1, loop_start=36., loop_length=3.5)
        self.assertEqual(loop['text'], 'Buclă: dezactivată')
        graph.set_arrangement_loop(loop_length=4.)
        self.assertEqual(loop['text'], 'Buclă: activată')
        graph.set_arrangement_loop(loop_start=40.)
        self.assertEqual(loop['text'], 'Buclă: dezactivată')
        graph.set_arrangement_loop(loop_start=36.)
        self.assertEqual(loop['text'], 'Buclă: activată')
        graph.set_arrangement_loop(loop=0)
        self.assertEqual(loop['text'], 'Buclă: dezactivată')
        self.assertEqual(graph.seek_commands, [])

    def test_replay_loop_off_rechecks_recording_and_an_externally_changed_range(self):
        graph, loop = self.replay_loop_graph()
        graph.set_arrangement_loop(loop=1, loop_start=36., loop_length=4.)
        graph.click('take-replay-early-loop')
        graph.recording = 1  # The host starts recording before it notifies observers.
        graph.drain()
        self.assertEqual(graph.seek_commands, [])
        self.assertEqual(loop['text'], 'Buclă: activată')

        graph.recording = 0
        graph.click('take-replay-early-loop')
        graph.set_arrangement_loop(loop_start=40.)
        graph.drain()
        self.assertEqual(graph.seek_commands, [])
        self.assertEqual(graph.loop, 1)
        self.assertEqual(loop['text'], 'Buclă: dezactivată')

    @staticmethod
    def replay_loop_graph():
        graph = ReplayGraph().initialized()
        graph.start_take()
        graph.beat_display = '010.01.01.010'
        graph.position_reads = (36.02, 36.03)
        graph.emit('root/take-coach-bar-rate', ('bang',))
        graph.stop_take()
        graph.emit('root/take-coach-replay-early-snapshot', (10,))
        return graph, graph.state['root/popup/take-replay-early-loop']

    def test_replay_loop_blocks_missing_length_running_transport_and_new_take(self):
        graph = ReplayGraph().initialized()
        graph.start_take()
        graph.beat_display = '010.01.01.010'
        graph.position_reads = (36.02, 36.03)
        graph.numerator = 0
        graph.emit('root/take-coach-bar-rate', ('bang',))
        graph.stop_take()
        graph.emit('root/take-coach-replay-early-snapshot', (10,))
        loop = graph.state['root/popup/take-replay-early-loop']
        self.assertFalse(loop['active'])
        self.assertTrue(graph.state['root/popup/take-replay-early-button']['active'])
        graph.click('take-replay-early-loop')
        graph.drain()
        self.assertEqual(graph.seek_commands, [])

        graph.start_take()
        graph.emit('root/take-coach-replay-early-snapshot', (0,))
        graph.numerator = 4
        graph.emit('root/take-coach-bar-rate', ('bang',))
        graph.stop_take()
        graph.emit('root/take-coach-replay-early-snapshot', (10,))
        graph.playing = True  # An actual transport change can precede its observer notification.
        graph.click('take-replay-early-loop')
        graph.playing, graph.recording = False, 1
        graph.click('take-replay-early-loop')
        graph.drain()
        self.assertEqual(graph.seek_commands, [])
        graph.recording = 0
        graph.click('take-replay-early-loop')
        graph.start_take()
        graph.drain()
        self.assertEqual(graph.seek_commands, [])
        self.assertTrue(loop['hidden'])
        self.assertFalse(loop['active'])

    def test_seek_rejects_unverified_positions_and_live_transport_changes(self):
        graph = ReplayGraph().initialized()
        graph.start_take()
        graph.beat_display = '010.02.02.000'
        graph.position_reads = (37.24, 37.26)
        graph.emit('root/take-coach-bar-rate', ('bang',))
        graph.stop_take()
        graph.emit('root/take-coach-replay-late-snapshot', (10,))
        button = graph.state['root/popup/take-replay-late-button']
        self.assertTrue(button['hidden'])
        self.assertFalse(button['active'])
        graph.click('take-replay-late-button')
        self.assertEqual(graph.seek_commands, [])

        graph.start_take()
        graph.emit('root/take-coach-replay-late-snapshot', (0,))
        graph.position_reads = (37.30, 37.32)
        graph.emit('root/take-coach-bar-rate', ('bang',))
        graph.stop_take()
        graph.emit('root/take-coach-replay-late-snapshot', (10,))
        self.assertTrue(button['active'])
        graph.playing = True  # Host moved before its observer updated the UI.
        graph.click('take-replay-late-button')
        graph.playing, graph.recording = False, 1
        graph.click('take-replay-late-button')
        graph.drain()
        self.assertEqual(graph.seek_commands, [])
        graph.recording = 0
        graph.click('take-replay-late-button')
        graph.emit('root/lat-observe-0', (1,))
        graph.drain()
        self.assertEqual(graph.seek_commands, [])
        self.assertFalse(button['active'])
        self.assertTrue(button['hidden'])
