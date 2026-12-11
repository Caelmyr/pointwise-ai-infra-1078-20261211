"""Decode records from the reference rig."""

from keybench.values import fields, name, number, sequence


MAX_CAPTURE = 4096
SCORE_LIMIT = 10**9


def capture_reference(data):
    return name(data["capture"], "capture")


def open_request(data):
    data = fields(data, ("capture", "bench", "revision"))
    return {
        "capture": capture_reference(data),
        "bench": name(data["bench"], "bench"),
        "revision": name(data["revision"], "revision"),
    }


def reference_hit(data):
    data = fields(data, ("report", "impact", "piece", "group", "round", "score"))
    return {
        "report": name(data["report"], "report"),
        "impact": name(data["impact"], "impact"),
        "piece": name(data["piece"], "piece"),
        "group": name(data["group"], "group"),
        "round": number(data["round"], "round", 1, 2),
        "score": number(data["score"], "score", -SCORE_LIMIT, SCORE_LIMIT),
    }


def ingest_request(data):
    data = fields(data, ("capture", "reports"))
    return capture_reference(data), [
        reference_hit(row) for row in sequence(data["reports"], "reports", MAX_CAPTURE)
    ]


def trace_request(data):
    data = fields(data, ("capture", "piece"))
    return capture_reference(data), name(data["piece"], "piece")
