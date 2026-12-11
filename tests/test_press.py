from bench_support import BenchCase, load_list, readings


class TestPress(BenchCase):
    def setUp(self):
        super().setUp()
        self.diagnosed()

    def test_score_at_margin_passes_with_exact_sum(self):
        self.arm(mode='pair')
        result = self.stroke('one', -9, 9)
        self.assertEqual((result['status'], result['score_sum']), ('released', 0))
        self.assertEqual((result['remaining'], result['stroke_count']), (2, 2))

    def test_negative_half_unit_does_not_round_to_release(self):
        self.arm(mode='pair')
        result = self.stroke('one', -9, 8)
        self.assertEqual(result['status'], 'held')
        self.assertEqual(result['score_sum'], -1)

    def test_same_report_retransmission_awaits_then_can_finish(self):
        self.arm(mode='pair')
        one, two = readings('first', 4, 2)
        pending = self.call('strike', tray='T1', piece='one', reports=[one, one])
        self.assertEqual((pending['status'], pending['needed']), ('awaiting', 1))
        self.assertEqual(self.call('tray', tray='T1')['remaining'], 4)
        self.problem(404, 'receipt', tray='T1', piece='one')
        done = self.call('strike', tray='T1', piece='one', reports=[one, two])
        self.assertEqual((done['status'], done['stroke_count']), ('released', 2))

    def test_failing_report_replay_does_not_spend(self):
        self.arm(mode='pair')
        one = readings('first', 4)[0]
        self.problem(409, 'strike', tray='T1', piece='one', reports=[one, {**one, 'score': 9}])
        self.assertEqual(self.call('tray', tray='T1')['spent'], 0)
        self.assertEqual(self.call('press-ledger', tray='T1')['receipts'], [])

    def test_one_left_does_not_create_half_a_pair(self):
        self.arm(mode='pair', capacity=3)
        self.stroke('one', 3, 3)
        result = self.stroke('two', 4, 4)
        self.assertEqual(result['status'], 'deferred')
        self.assertEqual((result['remaining'], result['impacts']), (1, []))
        trace = self.call('stroke-trace', tray='T1')
        self.assertEqual([(step['before'], step['after']) for step in trace['steps']], [(3, 1), (1, 1)])

    def test_cross_piece_impact_reuse_is_rejected(self):
        self.arm()
        older = readings('first', 4)[0]
        self.call('strike', tray='T1', piece='one', reports=[older])
        new = {**older, 'report': 'new-report'}
        self.problem(409, 'strike', tray='T1', piece='two', reports=[new])
        self.assertEqual(self.call('press-ledger', tray='T1')['charged'], 1)
        self.assertEqual(self.call('tray', tray='T1')['next_piece']['piece'], 'two')

    def test_replay_of_completed_piece_returns_original_balance(self):
        self.arm()
        first = self.stroke('one', 3)
        self.stroke('two', 2)
        self.assertEqual(self.stroke('one', 3), first)
        self.assertEqual(self.call('tray', tray='T1')['remaining'], 2)
        self.problem(409, 'strike', tray='T1', piece='one', reports=readings('one', 2))

    def test_high_margin_read_does_not_override_ineligible_group(self):
        self.arm(pieces=[{'piece': 'one', 'group': 'soft'}, *load_list('two')])
        result = self.stroke('one', 100)
        self.assertEqual((result['status'], result['reason']), ('held', 'group_requires_repeat'))
        self.assertEqual(self.call('tray', tray='T1')['next_piece']['piece'], 'two')
