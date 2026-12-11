from bench_support import BenchCase, fixture, references


class TestStrikes(BenchCase):
    def setUp(self):
        super().setUp()
        self.call('register-fixture', **fixture())
        self.open()

    def ingest(self, *rows, capture='start'):
        return self.call('ingest-reference', capture=capture, reports=list(rows))

    def test_mirror_preserves_physical_lineage(self):
        row = references()[0]
        shadow = {**row, 'report': 'mirror'}
        status = self.ingest(shadow, row)
        trace = self.call('reference-trace', capture='start', piece=row['piece'])
        self.assertEqual(status['report_count'], 2)
        self.assertEqual(status['impact_count'], 1)
        self.assertEqual(trace['rounds']['1'][0]['reports'], [row['report'], 'mirror'])
        self.assertEqual(trace['rounds']['2'], [])

    def test_conflicting_replay_rolls_back_whole_ingest(self):
        first, second = references()[:2]
        self.ingest(first)
        conflict = {**first, 'score': 77, 'impact': 'unrelated'}
        self.problem(409, 'ingest-reference', capture='start', reports=[second, conflict])
        state = self.call('capture', capture='start')
        self.assertEqual(state['report_count'], 1)
        self.assertEqual(state['reports_per_round'], {'1': 1, '2': 0})

    def test_same_impact_cannot_cross_reference_rounds(self):
        first, second = references()[:2]
        invalid = {**second, 'impact': first['impact']}
        self.problem(409, 'ingest-reference', capture='start', reports=[first, invalid])
        self.assertEqual(self.call('capture', capture='start')['report_count'], 0)

    def test_report_order_and_chunking_keep_capture_digest(self):
        rows = references() + references('soft')
        self.ingest(*rows)
        first = self.call('freeze-capture', capture='start')
        self.assertEqual(first, self.call('freeze-capture', capture='start'))
        self.assertEqual(first, self.ingest(*reversed(rows)))
        canonical_report = self.call('reference-trace', capture='start', piece='soft-1')
        self.assertEqual(canonical_report['rounds']['2'][0]['impact'], 'soft-1-2')

    def test_new_report_does_not_modify_frozen_capture(self):
        self.ingest(*references())
        frozen = self.call('freeze-capture', capture='start')
        self.problem(409, 'ingest-reference', capture='start', reports=references('soft'))
        self.assertEqual(self.call('capture', capture='start'), frozen)

    def test_piece_clamp_cannot_change_mid_capture(self):
        first, second = references()[:2]
        self.problem(409, 'ingest-reference', capture='start', reports=[first, {**second, 'group': 'soft'}])
        self.assertEqual(self.call('capture', capture='start')['report_count'], 0)

    def test_empty_capture_cannot_be_frozen(self):
        self.problem(409, 'freeze-capture', capture='start')
        self.assertEqual(self.call('capture', capture='start')['state'], 'open')

    def test_worklist_distinguishes_missing_round_and_piece(self):
        first, _, _, second = references()
        self.ingest(first, second)
        rows = self.call('capture-worklist', capture='start')['groups']
        self.assertEqual(rows[0]['missing_first_round'], ['firm-1'])
        self.assertEqual(rows[0]['missing_second_round'], ['firm-0'])
        self.assertEqual(rows[1]['additional_pieces_needed'], 2)

    def test_frozen_capture_detects_mutated_record(self):
        self.ingest(*references())
        self.call('freeze-capture', capture='start')
        check = self.call('verify-capture', capture='start')
        self.assertTrue(check['records_confirmed'])
        self.assertTrue(check['fixture_confirmed'])
        with self.store.command(True):
            stored = self.store.find('reference-capture', 'start')
            stored['reports'][0]['score'] += 1
            self.store.replace('reference-capture', 'start', stored)
        check = self.call('verify-capture', capture='start')
        self.assertFalse(check['records_confirmed'])
        self.assertTrue(check['fixture_confirmed'])
