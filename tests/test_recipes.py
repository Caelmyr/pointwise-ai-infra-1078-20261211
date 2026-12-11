from bench_support import BenchCase, fixture, load_list, references


class TestRecipes(BenchCase):
    def setUp(self):
        super().setUp()
        self.diagnosed()

    def test_fixed_loading_order_is_preserved(self):
        state = self.arm(pieces=load_list('z', 'a'))
        self.assertEqual(state['next_piece']['piece'], 'z')
        self.problem(409, 'strike', tray='T1', piece='a', reports=[])
        self.assertEqual(self.call('tray', tray='T1'), state)

    def test_pair_forecast_keeps_odd_balance(self):
        self.arm(mode='pair', capacity=5, pieces=load_list('one', 'two', 'three'))
        forecast = self.call('tray-forecast', tray='T1')
        self.assertEqual(forecast['within_budget'], ['one', 'two'])
        self.assertEqual(forecast['beyond_budget'], ['three'])
        self.assertEqual(forecast['balance_if_run'], 1)

    def test_identical_arm_replay_does_not_reset_progress(self):
        self.arm()
        self.stroke('one', 2)
        result = self.arm()
        self.assertEqual(result['spent'], 1)
        self.assertEqual(result['next_piece']['piece'], 'two')

    def test_same_tray_cannot_swap_recipe(self):
        self.arm()
        self.problem(409, 'arm-tray', tray='T1', diagnosis='diag', mode='pair',
                     capacity=4, pieces=load_list('one', 'two'))
        self.assertEqual(self.call('tray', tray='T1')['mode'], 'single')

    def test_duplicate_piece_invalidates_tray(self):
        self.problem(400, 'arm-tray', tray='T1', diagnosis='diag', mode='single',
                     capacity=4, pieces=load_list('one', 'one'))
        self.problem(404, 'tray', tray='T1')

    def test_unclassified_group_does_not_arm(self):
        self.problem(400, 'arm-tray', tray='T1', diagnosis='diag', mode='single',
                     capacity=4, pieces=[{'piece': 'one', 'group': 'unknown'}])
        self.problem(404, 'tray', tray='T1')

    def test_upcoming_instruction_lists_the_balance_for_each_piece(self):
        self.arm(mode='pair', capacity=3, pieces=load_list('first', 'last'))
        before = self.call('tray-instructions', tray='T1')['upcoming']
        self.assertEqual([(r['planned_strokes'], r['balance_after']) for r in before], [(2, 1), (0, 1)])
        self.stroke('first', 1, 2)
        after = self.call('tray-instructions', tray='T1')['upcoming']
        self.assertEqual([(r['position'], r['piece']) for r in after], [(2, 'last')])

    def test_tray_preserves_old_diagnosis_after_new_capture(self):
        self.arm()
        card = fixture(revision='r2')
        self.call('register-fixture', **card)
        self.capture(references('soft'), capture='latest', revision='r2')
        self.call('diagnose', capture='latest', diagnosis='latest')
        view = self.call('tray-instructions', tray='T1')
        self.assertEqual(view['diagnosis'], 'diag')
        self.assertTrue(view['upcoming'][0]['single_clearance'])
        self.assertEqual(self.stroke('one', 3)['status'], 'released')

    def test_fixture_sweep_preserves_return_to_previous_jaw(self):
        pieces = [*load_list('start'), {'piece': 'mid', 'group': 'soft'}, *load_list('end')]
        self.arm(pieces=pieces)
        view = self.call('fixture-sweep', tray='T1')['runs']
        self.assertEqual([row['jaw'] for row in view], ['wide', 'narrow', 'wide'])
        self.stroke('start', 8)
        view = self.call('fixture-sweep', tray='T1')['runs']
        self.assertEqual([row['position'] for row in view], [2, 3])
