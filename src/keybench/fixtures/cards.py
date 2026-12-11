"""Business comparisons for the bench technician."""

from keybench.values import Problem


def groups_by_name(card):
    return {group["group"]: group for group in card["groups"]}


def select_group(card, identifier):
    entry = groups_by_name(card).get(identifier)
    if entry is None:
        raise Problem(f"unknown group {identifier} on {card['bench']} revision {card['revision']}", 404)
    return entry


def describe_diff(before, after):
    old = groups_by_name(before)
    new = groups_by_name(after)
    added = sorted(new.keys() - old.keys())
    removed = sorted(old.keys() - new.keys())
    changed = {}
    for label in sorted(old.keys() & new.keys()):
        differences = {}
        for field in ("jaw", "min_pairs", "accept_bps", "margin"):
            if old[label][field] != new[label][field]:
                differences[field] = {"before": old[label][field], "after": new[label][field]}
        if differences:
            changed[label] = differences
    return {
        "bench": before["bench"],
        "before": before["revision"],
        "after": after["revision"],
        "added": added,
        "removed": removed,
        "changed": changed,
        "unchanged": sorted((old.keys() & new.keys()) - changed.keys()),
    }


def setup_card(card):
    return [
        {
            "jaw": group["jaw"],
            "group": group["group"],
            "minimum_reference_pieces": group["min_pairs"],
            "start_round": 1,
            "finish_round": 2,
        }
        for group in sorted(card["groups"], key=lambda group: group["jaw"])
    ]
