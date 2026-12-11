"""Durable re-verification of receipts and dock manifests after restart."""

import tempfile
import unittest
from pathlib import Path

from keybench.console.commands import invoke
from keybench.console.store import Store

from test_acceptance import card, jumpy_capture, reference_capture
from test_auto_tray import tray_pieces


class RestartReplay(unittest.TestCase):
    def build(self, store):
        call = lambda op, **request: invoke(store, op, request)
        call('register-fixture', **card())
        call('open-capture', capture='cap', bench='K1', revision='r1')
        call('ingest-reference', capture='cap',
             reports=reference_capture([-3, -1, 1, 3])
             + jumpy_capture([-1, 3, -3, 1]))
        call('freeze-capture', capture='cap')
        call('diagnose', diagnosis='diag', capture='cap')
        call('auto-arm-tray', tray='T1', diagnosis='diag', capacity=5,
             pieces=tray_pieces())
        call('strike', tray='T1', piece='flight', reports=[
            {'report': 'f1', 'impact': 'fi1', 'score': -1},
            {'report': 'f2', 'impact': 'fi2', 'score': 3},
        ])
        call('strike', tray='T1', piece='steady-a', reports=[
            {'report': 'a1', 'impact': 'ai1', 'score': 3},
            {'report': 'a2', 'impact': 'ai2', 'score': 3},
        ])
        call('handoff', tray='T1', piece='flight', ticket='tk-f', dock='dock-a')
        call('handoff', tray='T1', piece='steady-a', ticket='tk-a', dock='dock-a')

    def test_receipts_and_manifest_recheck_in_a_fresh_process(self):
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root, 'cell.sqlite3'))
            store = Store(path)
            self.build(store)
            store.close()
            reopened = Store(path)
            try:
                receipt = invoke(reopened, 'receipt',
                                 {'tray': 'T1', 'piece': 'flight'})
                self.assertEqual(receipt['status'], 'released')
                self.assertEqual(
                    invoke(reopened, 'verify-ticket', {'ticket': 'tk-f'})['result'],
                    'confirmed')
                self.assertEqual(
                    invoke(reopened, 'verify-manifest', {'dock': 'dock-a'})['exceptions'],
                    [])
                state = invoke(reopened, 'tray', {'tray': 'T1'})
                self.assertEqual((state['mode'], state['remaining']), ('pair', 1))
            finally:
                reopened.close()
