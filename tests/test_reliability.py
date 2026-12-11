from bench_support import BenchCase, fixture, references


class TestReliability(BenchCase):
    def setUp(self):
        super().setUp()
        self.call('register-fixture', **fixture())

    def test_correctly_matching_stable_group_is_eligible(self):
        frozen = self.capture(references())
        result = self.call('diagnose', capture='start', diagnosis='A')
        firm = result['groups']['firm']
        self.assertTrue(firm['eligible'])
        self.assertEqual(firm['listed_impacts'], 4)
        self.assertEqual(result['capture_fingerprint'], frozen['fingerprint'])

    def test_zero_rows_cannot_establish_a_diagnosis_for_group(self):
        self.capture(references())
        result = self.call('diagnose', capture='start', diagnosis='A')
        soft = result['groups']['soft']
        self.assertFalse(soft['eligible'])
        self.assertEqual(soft['rounds']['2']['minimum'], None)
        self.assertEqual(soft['listed_pieces'], 0)

    def test_open_capture_rejected_without_claiming_diagnosis_id(self):
        self.open()
        self.call('ingest-reference', capture='start', reports=references())
        self.problem(409, 'diagnose', capture='start', diagnosis='A')
        self.problem(404, 'diagnosis', diagnosis='A')
        self.call('freeze-capture', capture='start')
        valid = self.call('diagnose', capture='start', diagnosis='A')
        self.assertTrue(valid['groups']['firm']['eligible'])

    def test_diagnosis_id_cannot_follow_another_capture(self):
        self.capture(references(), capture='first')
        self.capture(references('soft'), capture='second')
        previous = self.call('diagnose', capture='first', diagnosis='A')
        self.problem(409, 'diagnose', capture='second', diagnosis='A')
        self.assertEqual(self.call('diagnosis', diagnosis='A'), previous)

    def test_comparison_reports_only_changed_group_clearance(self):
        self.capture(references(), capture='first')
        self.capture(references('soft'), capture='second')
        self.call('diagnose', capture='first', diagnosis='A')
        self.call('diagnose', capture='second', diagnosis='B')
        changes = self.call('diagnosis-diff', before='A', after='B')['changed']
        self.assertEqual([(row['group'], row['was_eligible'], row['eligible']) for row in changes],
                         [('firm', True, False), ('soft', False, True)])

    def test_diagnosis_comparison_does_not_cross_bench(self):
        self.call('register-fixture', **fixture('K2'))
        self.capture(references(), capture='first')
        self.capture(references(), capture='second', bench='K2')
        self.call('diagnose', capture='first', diagnosis='A')
        self.call('diagnose', capture='second', diagnosis='B')
        self.problem(400, 'diagnosis-diff', before='A', after='B')
        history = self.call('diagnosis-history', bench='K2')['diagnoses']
        self.assertEqual([row['diagnosis'] for row in history], ['B'])

    def test_review_sheet_uses_original_fixture_revision(self):
        self.capture(references())
        self.call('diagnose', capture='start', diagnosis='A')
        new = fixture(revision='r2')
        new['groups'][0]['min_pairs'] = 20
        self.call('register-fixture', **new)
        sheet = self.call('review-sheet', diagnosis='A')
        self.assertEqual(sheet['revision'], 'r1')
        firm = next(row for row in sheet['jaws'] if row['group'] == 'firm')
        self.assertEqual((firm['target_pieces'], firm['first_readings']), (2, 2))

    def test_negative_round_median_retains_half_unit(self):
        self.capture(references(values=((-9, -9), (-2, -2))))
        result = self.call('diagnose', capture='start', diagnosis='A')
        first = result['groups']['firm']['rounds']['1']
        self.assertEqual(first['median_twice'], -11)
        self.assertEqual((first['minimum'], first['maximum']), (-9, -2))
