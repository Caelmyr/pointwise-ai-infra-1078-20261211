"""Automatic tray loading and whole-tray recipe lock-in."""

from bench_support import BenchCase

from test_acceptance import card, jumpy_capture, reference_capture


def tray_pieces():
    return [
        {'piece': 'flight', 'group': 'jumpy'},
        {'piece': 'steady-a', 'group': 'steady'},
        {'piece': 'steady-b', 'group': 'steady'},
    ]


class AutoTrayAcceptance(BenchCase):
    def setUp(self):
        super().setUp()
        self.call('register-fixture', **card())
        self.open(capture='cap')
        steady = reference_capture([-3, -1, 1, 3])
        jumpy = jumpy_capture([-1, 3, -3, 1])
        self.call('ingest-reference', capture='cap', reports=steady + jumpy)
        self.call('freeze-capture', capture='cap')
        self.call('diagnose', diagnosis='diag', capture='cap')

    def auto(self, capacity=4, tray='T1'):
        return self.call('auto-arm-tray', tray=tray, diagnosis='diag',
                         capacity=capacity, pieces=tray_pieces())

    def test_auto_selects_pair_recipe_because_of_the_jumpy_piece(self):
        result = self.auto()
        self.assertTrue(result['auto_selected'])
        self.assertEqual(result['mode'], 'pair')
        self.assertEqual(result['selection_reason'], 'group_requires_repeat')
        self.assertEqual(result['blocked_groups'], ['jumpy'])
        # The recipe is sealed onto the tray and cannot be swapped.
        self.problem(409, 'arm-tray', tray='T1', diagnosis='diag', mode='single',
                     capacity=4, pieces=tray_pieces())
        # Replaying the auto request keeps the same pair recipe.
        replay = self.auto()
        self.assertEqual((replay['mode'], replay['selection_reason']),
                         ('pair', 'group_requires_repeat'))

    def test_pair_recipe_releases_flight_and_steady_a_defers_steady_b(self):
        self.auto()
        flight = self.call('strike', tray='T1', piece='flight', reports=[
            {'report': 'f1', 'impact': 'fi1', 'score': -1},
            {'report': 'f2', 'impact': 'fi2', 'score': 3},
        ])
        self.assertEqual((flight['status'], flight['stroke_count']), ('released', 2))
        steady_a = self.call('strike', tray='T1', piece='steady-a', reports=[
            {'report': 'a1', 'impact': 'ai1', 'score': 3},
            {'report': 'a2', 'impact': 'ai2', 'score': 3},
        ])
        self.assertEqual(steady_a['status'], 'released')
        steady_b = self.call('strike', tray='T1', piece='steady-b', reports=[
            {'report': 'b1', 'impact': 'bi1', 'score': 2},
            {'report': 'b2', 'impact': 'bi2', 'score': 2},
        ])
        self.assertEqual((steady_b['status'], steady_b['reason']),
                         ('deferred', 'insufficient_budget'))
        self.assertEqual(steady_b['remaining'], 0)
        state = self.call('tray', tray='T1')
        self.assertEqual((state['spent'], state['remaining'], state['processed']),
                         (4, 0, 3))
        # Only released pieces can be collected; deferred cannot.
        self.problem(409, 'handoff', tray='T1', piece='steady-b',
                     ticket='tk-b', dock='dock-a')
        handoff_a = self.call('handoff', tray='T1', piece='steady-a',
                              ticket='tk-a', dock='dock-a')
        handoff_f = self.call('handoff', tray='T1', piece='flight',
                              ticket='tk-f', dock='dock-a')
        manifest = self.call('dock-manifest', dock='dock-a')
        self.assertEqual(len(manifest['shipments']), 2)
        self.assertEqual(self.call('verify-ticket', ticket='tk-a')['result'], 'confirmed')
        self.assertEqual(self.call('verify-ticket', ticket='tk-f')['result'], 'confirmed')
        self.assertEqual(self.call('verify-manifest', dock='dock-a')['exceptions'], [])
        queue = self.call('dock-queue', tray='T1')
        self.assertEqual((queue['ready'], queue['deferred'], queue['dispatched']),
                         ([], ['steady-b'],
                          [{'piece': 'flight', 'dock': 'dock-a', 'ticket': 'tk-f'},
                           {'piece': 'steady-a', 'dock': 'dock-a', 'ticket': 'tk-a'}]))
        self.assertTrue(self.call('reconcile-tray', tray='T1')['closed'])

    def test_single_recipe_alternative_holds_flight_and_releases_stable_pieces(self):
        # Force the single path by arming only steady groups, then add flight
        # through the same manual single entry the duty brief keeps available.
        self.call('arm-tray', tray='T2', diagnosis='diag', mode='single', capacity=4,
                  pieces=tray_pieces())
        flight = self.call('strike', tray='T2', piece='flight',
                           reports=[{'report': 'f1', 'impact': 'fi1', 'score': 3}])
        self.assertEqual((flight['status'], flight['reason']),
                         ('held', 'group_requires_repeat'))
        for piece, score in (('steady-a', 3), ('steady-b', 2)):
            receipt = self.call('strike', tray='T2', piece=piece,
                                reports=[{'report': f'{piece}-r',
                                          'impact': f'{piece}-i', 'score': score}])
            self.assertEqual(receipt['status'], 'released')
        self.problem(409, 'handoff', tray='T2', piece='flight',
                     ticket='tk-f', dock='dock-a')

    def test_auto_prefers_single_when_every_group_is_cleared(self):
        result = self.call('auto-arm-tray', tray='T3', diagnosis='diag', capacity=3,
                           pieces=[{'piece': 's1', 'group': 'steady'},
                                   {'piece': 's2', 'group': 'steady'}])
        self.assertEqual((result['mode'], result['selection_reason'],
                          result['blocked_groups']),
                         ('single', 'all_groups_single_cleared', []))

    def test_tail_budget_keeps_the_last_stroke_when_a_pair_cannot_start(self):
        # Capacity five: two full pairs release, the third pair must not start
        # on a single remaining stroke; that stroke stays in the allowance.
        self.auto(capacity=5)
        self.call('strike', tray='T1', piece='flight', reports=[
            {'report': 'f1', 'impact': 'fi1', 'score': -1},
            {'report': 'f2', 'impact': 'fi2', 'score': 3},
        ])
        self.call('strike', tray='T1', piece='steady-a', reports=[
            {'report': 'a1', 'impact': 'ai1', 'score': 3},
            {'report': 'a2', 'impact': 'ai2', 'score': 3},
        ])
        tail = self.call('strike', tray='T1', piece='steady-b', reports=[
            {'report': 'b1', 'impact': 'bi1', 'score': 2},
            {'report': 'b2', 'impact': 'bi2', 'score': 2},
        ])
        self.assertEqual((tail['status'], tail['reason']),
                         ('deferred', 'insufficient_budget'))
        self.assertEqual(tail['remaining'], 1)
        trace = self.call('stroke-trace', tray='T1')
        self.assertEqual([(step['before'], step['after']) for step in trace['steps']],
                         [(5, 3), (3, 1), (1, 1)])
        self.problem(409, 'handoff', tray='T1', piece='steady-b',
                     ticket='tk-b', dock='dock-a')
