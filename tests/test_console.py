import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from bench_support import fixture
from keybench.console.commands import decode, invoke
from keybench.console.http import BenchHandler, MAX_BODY
from keybench.console.store import Store
from keybench.values import Problem


class TestConsole(TestCase):
    def test_duplicate_json_members_are_rejected(self):
        with self.assertRaisesRegex(Problem, 'duplicate JSON member tray'):
            decode(b'{"tray":"T1","tray":"T2"}')

    def test_invalid_wire_values_are_rejected_before_command(self):
        for raw in (b'[]', b'{"score":NaN}', b'{"score":Infinity}', b'\xff'):
            with self.subTest(data=raw), self.assertRaises(Problem):
                decode(raw)

    def test_rollback_leaves_no_half_written_state(self):
        store = Store(':memory:')
        self.addCleanup(store.close)
        with self.assertRaises(RuntimeError), store.command(True):
            store.insert('test', 'one', 'capture', {'count': 1})
            raise RuntimeError('later receipt failed')
        self.assertEqual(store.in_scope('test', 'capture'), [])

    def test_restart_restores_original_fixture_revision(self):
        with TemporaryDirectory() as root:
            path = Path(root, 'state.sqlite3')
            store = Store(path)
            try:
                result = invoke(store, 'register-fixture', fixture())
            finally:
                store.close()
            with self.subTest(stage='reopen'):
                store = Store(path)
                try:
                    observed = invoke(store, 'fixture', {'bench': 'K1', 'revision': 'r1'})
                    self.assertEqual(observed, result)
                finally:
                    store.close()

    def test_cold_cli_reads_written_fixture_and_reports_missing_revision(self):
        with TemporaryDirectory() as root:
            database = str(Path(root, 'station.sqlite3'))
            project = Path(__file__).resolve().parents[1]
            env = {**os.environ, 'PYTHONPATH': str(project / 'src')}
            cli = [sys.executable, '-B', '-m', 'keybench', '--db', database, 'call']
            initial = subprocess.run(cli + ['register-fixture', '--file', '-'], input=json.dumps(fixture()),
                                     env=env, text=True, capture_output=True, check=True)
            read = subprocess.run(cli + ['fixture', '--json', '{"bench":"K1","revision":"r1"}'],
                                  env=env, text=True, capture_output=True, check=True)
            missing = subprocess.run(cli + ['fixture', '--json', '{"bench":"K1","revision":"r2"}'],
                                     env=env, text=True, capture_output=True)
            self.assertEqual(json.loads(initial.stdout), json.loads(read.stdout))
            self.assertEqual(missing.returncode, 2)
            self.assertIn('not found', json.loads(missing.stderr)['error'])

    def handler(self, **headers):
        from email.message import Message
        from io import BytesIO

        handler = BenchHandler.__new__(BenchHandler)
        handler.headers = Message()
        for key, value in headers.items():
            handler.headers[key.replace('_', '-')] = str(value)
        handler.rfile = BytesIO(b'{"tray":"T1"}')
        return handler

    def test_http_command_paths_require_stable_route(self):
        handler = self.handler()
        handler.path = '/v1/tray'
        self.assertEqual(handler.command_path(), 'tray')
        for path in ('/tray', '/v1/tray/one', '/v1/tray?piece=one'):
            handler.path = path
            with self.assertRaises(Problem) as error:
                handler.command_path()
            self.assertEqual(error.exception.status, 404)

    def test_http_rejects_overlong_bodies_without_reading(self):
        handler = self.handler(Content_Type='application/json', Content_Length=MAX_BODY + 1)
        with self.assertRaises(Problem) as error:
            handler.read_body()
        self.assertEqual(error.exception.status, 413)
        self.assertEqual(handler.rfile.tell(), 0)

    def test_http_checks_complete_request_length(self):
        handler = self.handler(Content_Type='application/json', Content_Length=13)
        self.assertEqual(handler.read_body(), {'tray': 'T1'})
        handler = self.handler(Content_Type='application/json', Content_Length=99)
        with self.assertRaisesRegex(Problem, 'incomplete request body'):
            handler.read_body()

    def test_seeded_reference_replay_matches_across_chunking(self):
        from keybench.workloads import fuzz

        observed = fuzz(3, 95)
        self.assertEqual(observed, fuzz(3, 95))
        self.assertEqual(observed['trials'], 3)
        self.assertEqual(observed['status'], 'same')
        self.assertGreater(observed['max_chunks'], 1)

    def test_demo_returns_dispatch_and_held_state_from_actual_commands(self):
        from keybench.workloads import demo

        store = Store(':memory:')
        self.addCleanup(store.close)
        observed = demo(store, 'my-trial')
        self.assertEqual(observed['shipment']['piece'], 'firm-key')
        self.assertEqual(observed['queue']['held'], ['short-key'])
        self.assertEqual(observed['press']['charged'], 2)
