"""Open, inspect and advance a fixed recipe for a loaded tray."""

from keybench.fixtures import service as fixtures
from keybench.reliability import service as reliability
from keybench.values import Problem, no_rewrite, pick

from .contracts import tray_request, view_request
from .plan import advance, instruction_rows, preview, progress, require_current, strokes_per_piece


KIND = "production-tray"
HEADER = ("tray", "diagnosis", "mode", "capacity", "pieces")


def arm(store, data):
    request = tray_request(data)
    tray_key = request["tray"]
    old = store.find(KIND, tray_key)
    if old is not None:
        no_rewrite(pick(old, HEADER), request, "armed tray")
        return progress(old)
    diagnostic = reliability.load(store, request["diagnosis"])
    groups = diagnostic["groups"]
    unknown = {piece["group"] for piece in request["pieces"]} - groups.keys()
    if unknown:
        raise Problem(f"tray contains unclassified groups: {', '.join(sorted(unknown))}")
    tray = {
        **request,
        "diagnosis_fingerprint": diagnostic["fingerprint"],
        "fixture": pick(diagnostic, ("bench", "revision")),
        "next": 0,
        "remaining": request["capacity"],
    }
    store.insert(KIND, tray_key, diagnostic["bench"], tray)
    return progress(tray)


def load(store, tray_key):
    return store.require(KIND, tray_key, "tray")


def status(store, data):
    return progress(load(store, view_request(data)))


def forecast(store, data):
    return preview(load(store, view_request(data)))


def verify_piece(tray, piece):
    return require_current(tray, piece)


def required_strokes(tray):
    return strokes_per_piece(tray)


def finish_piece(store, tray, count):
    advance(tray, count)
    store.replace(KIND, tray["tray"], tray)
    return progress(tray)


def instructions(store, data):
    tray = load(store, view_request(data))
    diagnostic = reliability.load(store, tray["diagnosis"])
    return {
        "tray": tray["tray"],
        "recipe": tray["mode"],
        "diagnosis": tray["diagnosis"],
        "remaining": tray["remaining"],
        "upcoming": instruction_rows(tray, diagnostic),
    }


def fixture_sweep(store, data):
    tray = load(store, view_request(data))
    card = fixtures.load(store, **tray["fixture"])
    by_group = {row["group"]: row["jaw"] for row in card["groups"]}
    runs = []
    for index, piece in enumerate(tray["pieces"][tray["next"]:], start=tray["next"] + 1):
        jaw = by_group[piece["group"]]
        if not runs or runs[-1]["jaw"] != jaw:
            runs.append({"position": index, "jaw": jaw, "pieces": []})
        runs[-1]["pieces"].append(piece["piece"])
    return {"tray": tray["tray"], "fixture": tray["fixture"], "runs": runs}
