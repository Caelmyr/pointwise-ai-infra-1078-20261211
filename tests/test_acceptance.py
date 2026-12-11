"""Acceptance scenarios from the key-bench duty brief."""

from bench_support import BenchCase

from keybench.reliability.tracking import (
    meets_threshold,
    moments_meet_threshold,
    tracking_bps,
)


def card():
    return {
        'bench': 'K1', 'revision': 'r1',
        'groups': [
            {'group': 'steady', 'jaw': 'jaw-a', 'min_pairs': 4,
             'accept_bps': 7500, 'margin': 0},
            {'group': 'jumpy', 'jaw': 'jaw-b', 'min_pairs': 4,
             'accept_bps': 7500, 'margin': 0},
        ],
    }


def reference_capture(second_round):
    """Four pieces, round one [-3,-1,1,3], round two supplied per group."""
    first = [-3, -1, 1, 3]
    rows = []
    for index in range(4):
        piece = f'p{index}'
        for round_number, score in ((1, first[index]), (2, second_round[index])):
            key = f'{piece}-{round_number}'
            rows.append({'report': key, 'impact': key, 'piece': piece,
                         'group': 'steady', 'round': round_number, 'score': score})
    return rows


def jumpy_capture(second_round):
    rows = reference_capture(second_round)
    for row in rows:
        row['group'] = 'jumpy'
        row['report'] = 'j' + row['report']
        row['impact'] = 'j' + row['impact']
        row['piece'] = 'j' + row['piece']
    return rows


class TrackingAcceptance(BenchCase):
    def diagnose_two_groups(self):
        self.call('register-fixture', **card())
        self.open(capture='cap')
        steady = reference_capture([-3, -1, 1, 3])
        jumpy = jumpy_capture([-1, 3, -3, 1])
        self.call('ingest-reference', capture='cap', reports=steady + jumpy)
        self.call('freeze-capture', capture='cap')
        return self.call('diagnose', diagnosis='diag', capture='cap')

    def test_only_steady_group_earns_single_read_clearance(self):
        result = self.diagnose_two_groups()
        steady, jumpy = result['groups']['steady'], result['groups']['jumpy']
        self.assertTrue(steady['eligible'])
        self.assertEqual(steady['tracking_bps'], 10000)
        self.assertEqual(steady['valid_pairs'], 4)
        self.assertFalse(jumpy['eligible'])
        self.assertEqual(jumpy['reason'], 'tracking_below_threshold')
        self.assertEqual(jumpy['valid_pairs'], 4)

    def test_manual_single_read_holds_the_jumpy_piece(self):
        self.diagnose_two_groups()
        self.call('arm-tray', tray='T1', diagnosis='diag', mode='single', capacity=4,
                  pieces=[{'piece': 'work-1', 'group': 'jumpy'}])
        receipt = self.call('strike', tray='T1', piece='work-1',
                            reports=[{'report': 'r1', 'impact': 'i1', 'score': 3}])
        self.assertEqual((receipt['status'], receipt['reason']),
                         ('held', 'group_requires_repeat'))
        self.problem(409, 'handoff', tray='T1', piece='work-1',
                     ticket='tk-1', dock='dock-a')

    def test_mirrored_impact_counts_once_and_cannot_finish_a_pair_piece(self):
        self.diagnose_two_groups()
        self.call('arm-tray', tray='T1', diagnosis='diag', mode='pair', capacity=4,
                  pieces=[{'piece': 'work-1', 'group': 'steady'}])
        mirrored = [
            {'report': 'r1', 'impact': 'i1', 'score': 3},
            {'report': 'r2', 'impact': 'i1', 'score': 3},
        ]
        waiting = self.call('strike', tray='T1', piece='work-1', reports=mirrored)
        self.assertEqual((waiting['status'], waiting['needed']), ('awaiting', 1))
        self.assertEqual(self.call('tray', tray='T1')['remaining'], 4)
        self.problem(404, 'receipt', tray='T1', piece='work-1')
        self.problem(409, 'handoff', tray='T1', piece='work-1',
                     ticket='tk-1', dock='dock-a')
        done = self.call('strike', tray='T1', piece='work-1', reports=[
            {'report': 'r1', 'impact': 'i1', 'score': 3},
            {'report': 'r3', 'impact': 'i2', 'score': 1},
        ])
        self.assertEqual(done['status'], 'released')
        self.assertEqual((done['score_sum'], done['stroke_count']), (4, 2))
        self.assertEqual(done['impacts'], ['i1', 'i2'])
        self.assertEqual(done['reports'], ['r1', 'r3'])
        self.assertEqual(done['remaining'], 2)

    def test_score_conflict_on_one_impact_is_rejected(self):
        self.diagnose_two_groups()
        self.call('arm-tray', tray='T1', diagnosis='diag', mode='pair', capacity=4,
                  pieces=[{'piece': 'work-1', 'group': 'steady'}])
        self.problem(409, 'strike', tray='T1', piece='work-1', reports=[
            {'report': 'r1', 'impact': 'i1', 'score': 3},
            {'report': 'r2', 'impact': 'i1', 'score': 2},
        ])
        self.assertEqual(self.call('tray', tray='T1')['spent'], 0)

    def test_used_impact_cannot_be_reassigned_to_another_piece(self):
        self.diagnose_two_groups()
        self.call('arm-tray', tray='T1', diagnosis='diag', mode='pair', capacity=4,
                  pieces=[{'piece': 'work-1', 'group': 'steady'},
                          {'piece': 'work-2', 'group': 'steady'}])
        self.call('strike', tray='T1', piece='work-1', reports=[
            {'report': 'r1', 'impact': 'i1', 'score': 3},
            {'report': 'r2', 'impact': 'i2', 'score': 3},
        ])
        self.problem(409, 'strike', tray='T1', piece='work-2', reports=[
            {'report': 'r9', 'impact': 'i2', 'score': 3},
            {'report': 'r10', 'impact': 'i9', 'score': 3},
        ])
        self.assertEqual(self.call('tray', tray='T1')['next_piece']['piece'], 'work-2')

    def test_held_and_deferred_pieces_never_reach_the_dock(self):
        self.diagnose_two_groups()
        self.call('arm-tray', tray='T1', diagnosis='diag', mode='pair', capacity=2,
                  pieces=[{'piece': 'work-1', 'group': 'jumpy'},
                          {'piece': 'work-2', 'group': 'steady'}])
        held = self.call('strike', tray='T1', piece='work-1', reports=[
            {'report': 'r1', 'impact': 'i1', 'score': -5},
            {'report': 'r2', 'impact': 'i2', 'score': -5},
        ])
        self.assertEqual(held['status'], 'held')
        deferred = self.call('strike', tray='T1', piece='work-2', reports=[
            {'report': 'r3', 'impact': 'i3', 'score': 9},
            {'report': 'r4', 'impact': 'i4', 'score': 9},
        ])
        self.assertEqual((deferred['status'], deferred['remaining']), ('deferred', 0))
        for piece in ('work-1', 'work-2'):
            self.problem(409, 'handoff', tray='T1', piece=piece,
                         ticket=f'tk-{piece}', dock='dock-a')


class TrackingEvidenceRules(BenchCase):
    def setUp(self):
        super().setUp()
        self.call('register-fixture', **card())
        self.open(capture='cap')

    def freeze_and_diagnose(self, rows):
        self.call('ingest-reference', capture='cap', reports=rows)
        self.call('freeze-capture', capture='cap')
        return self.call('diagnose', diagnosis='diag', capture='cap')['groups']['steady']

    def test_affine_zero_and_positive_span_changes_keep_the_conclusion(self):
        shifted = []
        for row in reference_capture([-3, -1, 1, 3]):
            row = dict(row)
            row['score'] = row['score'] * 7 + (11 if row['round'] == 2 else -5)
            shifted.append(row)
        group = self.freeze_and_diagnose(shifted)
        self.assertTrue(group['eligible'])
        self.assertEqual(group['tracking_bps'], 10000)

    def test_mirrored_reference_impact_counts_as_a_single_pair_stroke(self):
        rows = reference_capture([-3, -1, 1, 3])
        mirror = dict(rows[0])
        mirror['report'] = 'shadow'
        group = self.freeze_and_diagnose([*rows, mirror])
        self.assertTrue(group['eligible'])
        self.assertEqual(group['valid_pairs'], 4)
        self.assertEqual(group['rounds']['1']['count'], 4)

    def test_missing_round_excludes_the_piece_and_blocks_clearance(self):
        rows = reference_capture([-3, -1, 1, 3])
        rows = [row for row in rows if not (row['piece'] == 'p3' and row['round'] == 2)]
        group = self.freeze_and_diagnose(rows)
        self.assertFalse(group['eligible'])
        self.assertEqual(group['reason'], 'insufficient_pairs')
        self.assertEqual(group['valid_pairs'], 3)
        self.assertIn(('p3', 'missing_round'), group['excluded_pieces'])

    def test_ambiguous_round_excludes_the_piece(self):
        rows = reference_capture([-3, -1, 1, 3])
        rows.append({'report': 'p0-extra', 'impact': 'p0-extra', 'piece': 'p0',
                     'group': 'steady', 'round': 1, 'score': 9})
        group = self.freeze_and_diagnose(rows)
        self.assertFalse(group['eligible'])
        self.assertIn(('p0', 'ambiguous_round'), group['excluded_pieces'])
        self.assertEqual(group['valid_pairs'], 3)

    def test_flat_readings_cannot_establish_tracking(self):
        rows = reference_capture([7, 7, 7, 7])
        group = self.freeze_and_diagnose(rows)
        self.assertFalse(group['eligible'])
        self.assertEqual(group['reason'], 'no_reading_variation')
        self.assertIsNone(group['tracking_bps'])

    def test_perfectly_inverted_rounds_score_negative_ten_thousand(self):
        rows = reference_capture([3, 1, -1, -3])
        group = self.freeze_and_diagnose(rows)
        self.assertFalse(group['eligible'])
        self.assertEqual(group['tracking_bps'], -10000)


class ExactThresholdArithmetic(BenchCase):
    def test_integer_moments_decide_without_bps_rounding(self):
        # Exact correlation is 7499.62 bps, which naive rounding would lift to
        # 7500 and wrongly accept; the integer comparison must reject it.
        self.assertFalse(moments_meet_threshold(9, 242, 35, 7500))
        # The same triple clears any threshold at or below its true strength.
        self.assertTrue(moments_meet_threshold(9, 242, 35, 7499))
        # Negative co-movement never clears a positive tracking threshold.
        self.assertFalse(moments_meet_threshold(9, 242, -35, 7500))
        # Zero variance cannot establish tracking.
        self.assertFalse(moments_meet_threshold(0, 242, 0, 7500))

    def test_end_to_end_threshold_distinguishes_nearby_strengths(self):
        x = (-2, -1, 1, 2)
        perpendicular = (1, -1, -1, 1)
        strong = list(zip(x, tuple(a + b for a, b in zip(x, perpendicular))))
        weak = list(zip(x, tuple(a + 2 * b for a, b in zip(x, perpendicular))))
        self.assertEqual(tracking_bps(strong), 8452)
        self.assertEqual(tracking_bps(weak), 6202)
        self.assertTrue(meets_threshold(strong, 7500))
        self.assertFalse(meets_threshold(weak, 7500))
