"""Prepare a frozen diagnosis for the tray supervisor."""

from keybench.fixtures import service as fixtures
from keybench.strikes import service as strikes
from keybench.values import Problem, digest, fields, name, no_rewrite

from .distribution import audit_witness, describe
from .reports import diagnose_request, diagnosis_reference, diff_request, report_diff
from .tracking import (
    ACCEPTED,
    BELOW_THRESHOLD,
    INSUFFICIENT_PAIRS,
    NO_VARIATION,
    meets_threshold,
    piece_pairs,
    round_scores,
    tracking_bps,
)

KIND = "reliability-report"


def classify(config, rows):
    pairs, exclusions = piece_pairs(rows)
    valid_pairs = len(pairs)
    if valid_pairs < config["min_pairs"]:
        eligible, reason, strength = False, INSUFFICIENT_PAIRS, None
    else:
        strength = tracking_bps(pairs)
        if strength is None:
            eligible, reason = False, NO_VARIATION
        elif meets_threshold(pairs, config["accept_bps"]):
            eligible, reason = True, ACCEPTED
        else:
            eligible, reason = False, BELOW_THRESHOLD
    return {
        "eligible": eligible,
        "reason": reason,
        "tracking_bps": strength,
        "accept_bps": config["accept_bps"],
        "min_pairs": config["min_pairs"],
        "valid_pairs": valid_pairs,
        "excluded_pieces": sorted(exclusions.items()),
        "rounds": {
            "1": describe(round_scores(rows, 1)),
            "2": describe(round_scores(rows, 2)),
        },
        **audit_witness(rows),
    }


def run(store, data):
    identifier, capture_key = diagnose_request(data)
    existing = store.find(KIND, identifier)
    if existing is not None:
        no_rewrite(existing["capture"], capture_key, "diagnosis capture")
        return existing
    capture = strikes.load(store, capture_key)
    if capture["state"] != "frozen":
        raise Problem("reference capture is still open", 409)
    fixture = fixtures.load(store, capture["bench"], capture["revision"])
    if fixture["fingerprint"] != capture["fixture_fingerprint"]:
        raise Problem("fixture fingerprint mismatch", 409)
    partitioned = {row["group"]: [] for row in fixture["groups"]}
    for record in capture["reports"]:
        partitioned[record["group"]].append(record)
    result = {
        "diagnosis": identifier,
        "capture": capture_key,
        "capture_fingerprint": capture["fingerprint"],
        "bench": capture["bench"],
        "revision": capture["revision"],
        "groups": {
            group["group"]: classify(group, partitioned[group["group"]])
            for group in fixture["groups"]
        },
    }
    result["fingerprint"] = digest(result)
    store.insert(KIND, identifier, capture["bench"], result)
    return result


def load(store, key):
    return store.require(KIND, key, "diagnosis")


def show(store, data):
    return load(store, diagnosis_reference(data))


def history(store, data):
    bench = name(fields(data, ("bench",))["bench"], "bench")
    return {
        "bench": bench,
        "diagnoses": [
            {
                "diagnosis": result["diagnosis"],
                "capture": result["capture"],
                "revision": result["revision"],
                "eligible_groups": sorted(
                    key for key, row in result["groups"].items() if row["eligible"]
                ),
            }
            for result in store.in_scope(KIND, bench)
        ],
    }


def compare(store, data):
    first, second = diff_request(data)
    previous, current = load(store, first), load(store, second)
    if previous["bench"] != current["bench"]:
        raise Problem("diagnoses must belong to the same bench")
    return report_diff(previous, current)


def review_sheet(store, data):
    key = diagnosis_reference(data)
    result = load(store, key)
    fixture = fixtures.load(store, result["bench"], result["revision"])
    sheet = []
    for config in sorted(fixture["groups"], key=lambda group: group["jaw"]):
        label = config["group"]
        group = result["groups"][label]
        sheet.append({
            "jaw": config["jaw"],
            "group": label,
            "single_allowed": group["eligible"],
            "diagnostic_reason": group["reason"],
            "tracking_bps": group["tracking_bps"],
            "accept_bps": group["accept_bps"],
            "valid_pairs": group["valid_pairs"],
            "excluded_pieces": group["excluded_pieces"],
            "first_readings": group["rounds"]["1"]["count"],
            "repeat_readings": group["rounds"]["2"]["count"],
            "target_pieces": config["min_pairs"],
            "reference_impacts": group["listed_impacts"],
        })
    return {
        "diagnosis": key,
        "capture": result["capture"],
        "revision": result["revision"],
        "jaws": sheet,
    }
