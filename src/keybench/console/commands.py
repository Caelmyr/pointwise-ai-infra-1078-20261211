"""Route the same business command from the rig and the supervisor shell."""

import json

from keybench.fixtures import service as fixtures
from keybench.press import service as press
from keybench.recipes import service as recipes
from keybench.releases import service as releases
from keybench.reliability import service as reliability
from keybench.strikes import service as strikes
from keybench.values import Problem, require_object


WRITES = {
    "register-fixture": fixtures.register,
    "open-capture": strikes.open_capture,
    "ingest-reference": strikes.ingest,
    "freeze-capture": strikes.freeze,
    "diagnose": reliability.run,
    "arm-tray": recipes.arm,
    "auto-arm-tray": recipes.auto_arm,
    "strike": press.strike,
    "handoff": releases.handoff,
}
READS = {
    "fixture": fixtures.card,
    "revisions": fixtures.revisions,
    "fixture-diff": fixtures.compare,
    "changeover": fixtures.changeover,
    "setup": fixtures.setup,
    "clearance-card": fixtures.clearance_card,
    "capture": strikes.capture_status,
    "reference-trace": strikes.trace,
    "verify-capture": strikes.verify_frozen,
    "capture-worklist": strikes.worklist,
    "diagnosis": reliability.show,
    "diagnosis-history": reliability.history,
    "diagnosis-diff": reliability.compare,
    "review-sheet": reliability.review_sheet,
    "tray": recipes.status,
    "tray-forecast": recipes.forecast,
    "fixture-sweep": recipes.fixture_sweep,
    "tray-instructions": recipes.instructions,
    "receipt": press.show,
    "press-ledger": press.ledger,
    "stroke-trace": press.stroke_trace,
    "dock-queue": releases.queue,
    "ticket": releases.show,
    "dock-manifest": releases.dock_manifest,
    "verify-ticket": releases.verify,
    "verify-manifest": releases.verify_manifest,
    "pickup-slip": releases.pickup_slip,
    "reconcile-tray": releases.reconcile_tray,
}


def invoke(store, command, data):
    if command in WRITES:
        run, write = WRITES[command], True
    elif command in READS:
        run, write = READS[command], False
    else:
        raise Problem(f"unknown command {command}", 404)
    with store.command(write):
        return run(store, require_object(data))


def decode(raw):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise Problem(f"duplicate JSON member {key}")
            obj[key] = value
        return obj

    def invalid_constant(value):
        raise Problem(f"invalid JSON constant {value}")

    try:
        return require_object(json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant))
    except (UnicodeError, ValueError, RecursionError) as error:
        if isinstance(error, Problem):
            raise
        raise Problem("invalid JSON body") from error
