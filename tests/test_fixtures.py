from bench_support import BenchCase, fixture


class TestFixtures(BenchCase):
    def test_reordered_replay_preserves_fingerprint(self):
        first = self.call('register-fixture', **fixture())
        request = fixture()
        request['groups'].reverse()
        second = self.call('register-fixture', **request)
        self.assertEqual(first, second)
        revisions = self.call('revisions', bench='K1')['revisions']
        self.assertEqual(len(revisions), 1)
        self.assertEqual(revisions[0]['fingerprint'], first['fingerprint'])

    def test_immutable_revision_rejects_changed_margin(self):
        self.call('register-fixture', **fixture())
        request = fixture()
        request['groups'][0]['margin'] = 1
        self.problem(409, 'register-fixture', **request)
        firm = self.call('fixture', bench='K1', revision='r1')['groups'][0]
        self.assertEqual(firm['margin'], 0)

    def test_duplicate_jaw_is_invalid(self):
        request = fixture()
        request['groups'][1]['jaw'] = 'wide'
        self.problem(400, 'register-fixture', **request)
        self.assertEqual(self.call('revisions', bench='K1')['revisions'], [])

    def test_group_name_collision_is_invalid(self):
        request = fixture()
        request['groups'][1]['group'] = request['groups'][0]['group']
        self.assertIn('unique', self.problem(400, 'register-fixture', **request))

    def test_bool_is_not_a_valid_measurement_limit(self):
        request = fixture()
        request['groups'][1]['margin'] = False
        self.assertIn('margin', self.problem(400, 'register-fixture', **request))

    def test_changes_show_added_removed_and_changed_groups(self):
        first = fixture()
        second = fixture(revision='r2')
        second['groups'][0]['min_pairs'] = 5
        second['groups'][1] = {'group': 'extra', 'jaw': 'short', 'min_pairs': 3}
        self.call('register-fixture', **first)
        self.call('register-fixture', **second)
        difference = self.call('fixture-diff', bench='K1', before='r1', after='r2')
        self.assertEqual(difference['added'], ['extra'])
        self.assertEqual(difference['removed'], ['soft'])
        self.assertEqual(difference['changed']['firm'], {'min_pairs': {'before': 2, 'after': 5}})

    def test_jaw_changeover_distinguishes_physical_actions(self):
        old = fixture()
        new = fixture(revision='r2')
        new['groups'][0]['group'] = 'rigid'
        new['groups'][1]['jaw'] = 'short'
        self.call('register-fixture', **old)
        self.call('register-fixture', **new)
        rows = self.call('changeover', bench='K1', before='r1', after='r2')['operations']
        self.assertEqual([(row['jaw'], row['action']) for row in rows],
                         [('narrow', 'remove'), ('short', 'install'), ('wide', 'relabel')])

    def test_setup_and_clearance_are_bound_to_requested_bench(self):
        self.call('register-fixture', **fixture())
        other = fixture(bench='K2')
        other['groups'][1]['margin'] = 7
        self.call('register-fixture', **other)
        setup = self.call('setup', bench='K2', revision='r1')['reference_stations']
        self.assertEqual([row['jaw'] for row in setup], ['narrow', 'wide'])
        self.assertEqual(setup[0]['finish_round'], 2)
        k1 = self.call('clearance-card', bench='K1', revision='r1')['jaws']
        k2 = self.call('clearance-card', bench='K2', revision='r1')['jaws']
        self.assertEqual(k1['narrow']['release_margin'], -1)
        self.assertEqual(k2['narrow']['release_margin'], 7)
