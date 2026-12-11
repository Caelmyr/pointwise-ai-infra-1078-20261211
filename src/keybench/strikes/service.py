"""Capture and close out an immutable reference run."""

from keybench.fixtures import service as fixtures
from keybench.values import Problem, digest, fields, no_rewrite, pick

from .contracts import MAX_CAPTURE, capture_reference, ingest_request, open_request, trace_request
from .manifest import add_reports, lineage, overview


KIND = "reference-capture"
HEADER = ("capture", "bench", "revision")


def open_capture(store, data):
    header = open_request(data)
    key = header["capture"]
    existing = store.find(KIND, key)
    if existing is not None:
        no_rewrite(pick(existing, HEADER), header, "capture")
        return summarize(existing)
    fixture = fixtures.load(store, header["bench"], header["revision"])
    capture = {
        **header,
        "fixture_fingerprint": fixture["fingerprint"],
        "groups": [group["group"] for group in fixture["groups"]],
        "state": "open",
        "reports": [],
        "fingerprint": None,
    }
    store.insert(KIND, key, header["bench"], capture)
    return summarize(capture)


def ingest(store, data):
    key, reports = ingest_request(data)
    capture = load(store, key)
    rows = add_reports(capture["reports"], reports, set(capture["groups"]), MAX_CAPTURE)
    if capture["state"] == "frozen":
        no_rewrite(capture["reports"], rows, "frozen capture")
        return summarize(capture)
    capture["reports"] = rows
    store.replace(KIND, key, capture)
    return summarize(capture)


def freeze(store, data):
    key = capture_reference(fields(data, ("capture",)))
    capture = load(store, key)
    if capture["state"] == "frozen":
        return summarize(capture)
    if not capture["reports"]:
        raise Problem("cannot freeze an empty capture", 409)
    capture["state"] = "frozen"
    capture["fingerprint"] = digest(pick(capture, (*HEADER, "fixture_fingerprint", "reports")))
    store.replace(KIND, key, capture)
    return summarize(capture)


def load(store, key):
    return store.require(KIND, key, "reference capture")


def summarize(capture):
    return {**pick(capture, (*HEADER, "state", "fingerprint")), **overview(capture["reports"])}


def capture_status(store, data):
    key = capture_reference(fields(data, ("capture",)))
    return summarize(load(store, key))


def trace(store, data):
    capture, piece = trace_request(data)
    rows = load(store, capture)["reports"]
    return {"capture": capture, "piece": piece, "rounds": lineage(rows, piece)}


def worklist(store, data):
    key = capture_reference(fields(data, ("capture",)))
    capture = load(store, key)
    fixture = fixtures.load(store, capture["bench"], capture["revision"])
    grouped = {group: {} for group in capture["groups"]}
    for row in capture["reports"]:
        rounds = grouped[row["group"]].setdefault(row["piece"], set())
        rounds.add(row["round"])
    result = []
    for group in fixture["groups"]:
        label = group["group"]
        pieces = grouped[label]
        first = sorted(piece for piece, rounds in pieces.items() if 1 not in rounds)
        second = sorted(piece for piece, rounds in pieces.items() if 2 not in rounds)
        result.append({
            "group": label,
            "missing_first_round": first,
            "missing_second_round": second,
            "additional_pieces_needed": max(group["min_pairs"] - len(pieces), 0),
        })
    return {"capture": key, "state": capture["state"], "groups": result}


def verify_frozen(store, data):
    key = capture_reference(fields(data, ("capture",)))
    capture = load(store, key)
    if capture["state"] != "frozen":
        raise Problem("reference capture is still open", 409)
    expected = digest(pick(capture, (*HEADER, "fixture_fingerprint", "reports")))
    card = fixtures.load(store, capture["bench"], capture["revision"])
    return {
        "capture": key,
        "fingerprint": capture["fingerprint"],
        "records_confirmed": expected == capture["fingerprint"],
        "fixture_confirmed": card["fingerprint"] == capture["fixture_fingerprint"],
    }
