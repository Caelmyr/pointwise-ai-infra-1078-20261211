"""Prepare a frozen diagnosis for the tray supervisor."""

from keybench.fixtures import service as fixtures
from keybench.strikes import service as strikes
from keybench.values import Problem, digest, fields, name, no_rewrite

from .distribution import audit_witness, describe, partition
from .reports import diagnose_request, diagnosis_reference, diff_request, report_diff


KIND = "reliability-report"


def classify(config, rows):
    first, second = partition(rows)
    enough = min(len(first), len(second)) >= config["min_pairs"]
    same_range = sorted(first) == sorted(second)
    eligible = enough and same_range
    reason = "matching_rounds" if eligible else "rounds_differ"
    if not enough:
        reason = "insufficient_reports"
    return {
        "eligible": eligible,
        "reason": reason,
        "rounds": {"1": describe(first), "2": describe(second)},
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
