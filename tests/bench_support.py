"""Small in-memory bench fixtures for unit tests."""

from unittest import TestCase

from keybench.console.commands import invoke
from keybench.console.store import Store
from keybench.values import Problem


def fixture(bench='K1', revision='r1'):
    return {'bench': bench, 'revision': revision, 'groups': [
        {'group': 'firm', 'jaw': 'wide', 'min_pairs': 2},
        {'group': 'soft', 'jaw': 'narrow', 'min_pairs': 2, 'margin': -1},
    ]}


def references(group='firm', values=((1, 1), (3, 3))):
    rows = []
    for index, pair in enumerate(values):
        piece = f'{group}-{index}'
        for round_number, score in enumerate(pair, 1):
            key = f'{piece}-{round_number}'
            rows.append({'report': key, 'impact': key, 'piece': piece, 'group': group,
                         'round': round_number, 'score': score})
    return rows


def load_list(*pieces):
    return [{'piece': piece, 'group': 'firm'} for piece in pieces]


def readings(prefix, *scores):
    return [{'report': f'{prefix}-r{index}', 'impact': f'{prefix}-i{index}', 'score': score}
            for index, score in enumerate(scores)]


class BenchCase(TestCase):
    def setUp(self):
        self.store = Store(':memory:')
        self.addCleanup(self.store.close)

    def call(self, op, **request):
        return invoke(self.store, op, request)

    def problem(self, status, op, **request):
        with self.assertRaises(Problem) as error:
            self.call(op, **request)
        self.assertEqual(error.exception.status, status)
        return str(error.exception)

    def open(self, capture='start', bench='K1', revision='r1'):
        return self.call('open-capture', capture=capture, bench=bench, revision=revision)

    def capture(self, rows, capture='start', bench='K1', revision='r1'):
        self.open(capture, bench, revision)
        self.call('ingest-reference', capture=capture, reports=rows)
        return self.call('freeze-capture', capture=capture)

    def diagnosed(self):
        self.call('register-fixture', **fixture())
        self.capture(references())
        return self.call('diagnose', capture='start', diagnosis='diag')

    def arm(self, mode='single', capacity=4, pieces=None, tray='T1'):
        return self.call('arm-tray', tray=tray, diagnosis='diag', mode=mode,
                         capacity=capacity, pieces=load_list('one', 'two') if pieces is None else pieces)

    def stroke(self, piece, *scores, tray='T1'):
        return self.call('strike', tray=tray, piece=piece, reports=readings(piece, *scores))

    def collect(self, piece='one', ticket='out-one', dock='dock-a', tray='T1'):
        return self.call('handoff', tray=tray, piece=piece, ticket=ticket, dock=dock)
