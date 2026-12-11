from bench_support import BenchCase


class TestReleases(BenchCase):
    def setUp(self):
        super().setUp()
        self.diagnosed()
        self.arm()

    def test_dispatch_requires_real_press_receipt(self):
        self.problem(409, 'handoff', tray='T1', piece='one', ticket='out-one', dock='dock-a')
        self.problem(404, 'ticket', ticket='out-one')
        self.assertEqual(self.call('dock-manifest', dock='dock-a')['count'], 0)

    def test_held_piece_cannot_be_ticketed(self):
        self.stroke('one', -5)
        self.problem(409, 'handoff', tray='T1', piece='one', ticket='out-one', dock='dock-a')
        state = self.call('dock-queue', tray='T1')
        self.assertEqual((state['held'], state['ready'], state['pending']), (['one'], [], 1))

    def test_receipt_and_ticket_remain_tied_in_manifest(self):
        receipt = self.stroke('one', 7)
        shipment = self.collect()
        manifest = self.call('dock-manifest', dock='dock-a')
        self.assertEqual(shipment['press_fingerprint'], receipt['fingerprint'])
        self.assertEqual(manifest['shipments'][0]['seal'], shipment['seal'])
        self.assertEqual(self.call('verify-ticket', ticket='out-one')['result'], 'confirmed')
        self.assertEqual(self.call('verify-manifest', dock='dock-a')['confirmed'], ['out-one'])

    def test_ticket_replay_is_safe_but_cannot_switch_docks(self):
        self.stroke('one', 7)
        result = self.collect()
        self.assertEqual(self.collect(), result)
        self.problem(409, 'handoff', tray='T1', piece='one', ticket='out-one', dock='dock-b')
        self.assertEqual(self.call('dock-manifest', dock='dock-b')['shipments'], [])
        self.assertEqual(self.call('dock-manifest', dock='dock-a')['count'], 1)

    def test_second_ticket_for_same_piece_is_refused(self):
        self.stroke('one', 7)
        self.collect()
        self.problem(409, 'handoff', tray='T1', piece='one', ticket='new-ticket', dock='dock-a')
        self.assertEqual(self.call('dock-manifest', dock='dock-a')['count'], 1)

    def test_new_ticket_for_different_piece_retains_physical_load_order(self):
        self.stroke('one', 7)
        self.stroke('two', 7)
        self.collect('two', 'a-ticket')
        self.collect('one', 'z-ticket')
        queue = self.call('dock-queue', tray='T1')
        self.assertEqual([item['piece'] for item in queue['dispatched']], ['one', 'two'])
        self.assertEqual(self.call('reconcile-tray', tray='T1')['loaded_count'], 2)

    def test_uncollected_work_is_visible_after_tray_finishes(self):
        self.stroke('one', 7)
        self.stroke('two', -7)
        result = self.call('reconcile-tray', tray='T1')
        self.assertTrue(result['closed'])
        self.assertEqual(result['ready_for_collection'], ['one'])
        self.assertEqual((result['loaded_count'], result['exceptions']), (0, []))

    def test_ticket_verification_detects_changed_receipt_identity(self):
        receipt = self.stroke('one', 7)
        self.collect()
        with self.store.command(True):
            self.store.replace('press-receipt', 'T1:one', {**receipt, 'fingerprint': 'other'})
        result = self.call('verify-manifest', dock='dock-a')
        self.assertEqual(result['confirmed'], [])
        self.assertEqual(result['exceptions'][0]['result'], 'press_evidence_changed')

    def test_pickup_slip_drops_issued_piece_without_renumbering(self):
        self.stroke('one', 5)
        second = self.stroke('two', 4)
        self.collect()
        slip = self.call('pickup-slip', tray='T1')
        self.assertEqual(slip['fixture']['revision'], 'r1')
        self.assertEqual(slip['items'], [{'piece': 'two', 'position': 2, 'group': 'firm',
                                         'press_fingerprint': second['fingerprint']}])
