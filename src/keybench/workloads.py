"""Operator trial runs over the production command table."""

import math
import random
import time
import tracemalloc
from functools import partial

from keybench.console.commands import invoke
from keybench.console.store import Store
from keybench.values import Problem, number


def load_fixture(call):
    call('register-fixture', {
        'bench': 'workcell', 'revision': 'r1',
        'groups': [{'group': 'standard', 'jaw': 'guide-a', 'min_pairs': 4}],
    })
    call('open-capture', {'capture': 'checks', 'bench': 'workcell', 'revision': 'r1'})


def reference_rows(values):
    rows = []
    for index, score in enumerate(values):
        piece = f'control-{index}'
        for round_number in (1, 2):
            identifier = f'{piece}-{round_number}'
            rows.append({
                'report': identifier,
                'impact': identifier,
                'piece': piece,
                'group': 'standard',
                'round': round_number,
                'score': score,
            })
    return rows


def upload(call, chunks):
    for rows in chunks:
        call('ingest-reference', {'capture': 'checks', 'reports': rows})
    frozen = call('freeze-capture', {'capture': 'checks'})
    diagnostic = call('diagnose', {'capture': 'checks', 'diagnosis': 'daily'})
    return frozen['fingerprint'], diagnostic


def load_tray(call, tray, pieces):
    return call('arm-tray', {
        'tray': tray, 'mode': 'single', 'capacity': len(pieces), 'diagnosis': 'daily',
        'pieces': [{'piece': piece, 'group': 'standard'} for piece in pieces],
    })


def stroke(call, tray, piece, score):
    return call('strike', {'tray': tray, 'piece': piece, 'reports': [
        {'report': f'{piece}-report', 'impact': f'{piece}-impact', 'score': score},
    ]})


def demo(store, label):
    # Exercise a fresh, self-contained cell without altering the operator database.
    call = partial(invoke, store)
    load_fixture(call)
    _, diagnostic = upload(call, [reference_rows([-3, -1, 1, 3])])
    load_tray(call, label, ['firm-key', 'short-key'])
    passed = stroke(call, label, 'firm-key', 3)
    held = stroke(call, label, 'short-key', -4)
    if passed['status'] != 'released' or held['status'] != 'held':
        raise Problem('trial recipe produced unexpected outcomes', 409)
    shipment = call('handoff', {
        'tray': label, 'piece': 'firm-key', 'ticket': 'sample-release', 'dock': 'outbound',
    })
    return {
        'diagnosis': diagnostic,
        'press': call('press-ledger', {'tray': label}),
        'queue': call('dock-queue', {'tray': label}),
        'shipment': shipment,
    }


def bench(store, size):
    size = number(size, 'size', 1, 30000)
    call = partial(invoke, store)
    load_fixture(call)
    upload(call, [reference_rows([-3, -1, 1, 3])])
    timings = []
    tracemalloc.start()
    started = time.perf_counter()
    try:
        for group in range(0, size, 16):
            tray = f'load-{group}'
            pieces = [f'piece-{i}' for i in range(group, min(group + 16, size))]
            load_tray(call, tray, pieces)
            for piece in pieces:
                before = time.perf_counter()
                result = stroke(call, tray, piece, 1)
                timings.append(time.perf_counter() - before)
                if result['status'] != 'released':
                    raise Problem(f'unexpected result on bench piece {piece}', 409)
        elapsed = time.perf_counter() - started
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    timings.sort()
    return {
        'measured_pieces': size,
        'elapsed_seconds': elapsed,
        'pieces_per_second': size / elapsed,
        'p95_stroke_ms': timings[math.ceil(size * 0.95) - 1] * 1000,
        'peak_traced_bytes': peak,
    }


def _replay(chunks):
    store = Store(':memory:')
    try:
        call = partial(invoke, store)
        load_fixture(call)
        return upload(call, chunks)
    finally:
        store.close()


def fuzz(rounds, seed):
    rounds = number(rounds, 'rounds', 1, 1000)
    seed = number(seed, 'seed', 0, 2**32 - 1)
    rng = random.Random(seed)
    replayed = 0
    highest = 0
    for _ in range(rounds):
        scores = [rng.randrange(-10**8, 10**8) for _ in range(rng.randint(4, 24))]
        rows = reference_rows(scores)
        baseline = _replay([rows])
        scrambled = rows + rng.sample(rows, k=rng.randrange(len(rows)))
        rng.shuffle(scrambled)
        chunks = []
        while scrambled:
            size = rng.randint(1, 13)
            chunks.append(scrambled[:size])
            scrambled = scrambled[size:]
        if _replay(chunks) != baseline:
            raise Problem(f'replay drift at seed {seed}, trial {replayed}', 409)
        replayed += 1
        highest = max(highest, len(chunks))
    return {'seed': seed, 'trials': replayed, 'max_chunks': highest, 'status': 'same'}
