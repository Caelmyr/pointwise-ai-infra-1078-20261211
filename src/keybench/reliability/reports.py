"""Diagnostic output shapes and comparisons for reference runs."""

from keybench.values import fields, name


def diagnose_request(data):
    data = fields(data, ("diagnosis", "capture"))
    return name(data["diagnosis"], "diagnosis"), name(data["capture"], "capture")


def diagnosis_reference(data):
    return name(fields(data, ("diagnosis",))["diagnosis"], "diagnosis")


def diff_request(data):
    data = fields(data, ("before", "after"))
    return name(data["before"], "before"), name(data["after"], "after")


def report_diff(before, after):
    old = before["groups"]
    new = after["groups"]
    shared = old.keys() & new.keys()
    changes = []
    for group in sorted(shared):
        previous = old[group]
        current = new[group]
        if previous["eligible"] != current["eligible"] or previous["reason"] != current["reason"]:
            changes.append({
                "group": group,
                "was_eligible": previous["eligible"],
                "eligible": current["eligible"],
                "reason": current["reason"],
            })
    return {
        "before": before["diagnosis"],
        "after": after["diagnosis"],
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "changed": changes,
    }
