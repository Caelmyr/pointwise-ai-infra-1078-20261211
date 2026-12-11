"""Evaluate the production scores and retain the evidence used."""

from keybench.values import Problem, no_rewrite


def select_impacts(rows):
    known = {}
    for row in rows:
        old = known.setdefault(row["report"], row)
        no_rewrite(old, row, "stroke report")
    return list(known.values())


def evidence(rows):
    return {
        "stroke_count": len(rows),
        "reports": [record["report"] for record in rows],
        "impacts": [record["impact"] for record in rows],
        "score_sum": sum(record["score"] for record in rows),
    }


def decide(tray, diagnostic, fixture_group, accepted):
    group = fixture_group["group"]
    if group not in diagnostic["groups"]:
        raise Problem("diagnosis no longer covers tray group", 409)
    if tray["mode"] == "single" and not diagnostic["groups"][group]["eligible"]:
        return "held", "group_requires_repeat"
    score_sum = sum(record["score"] for record in accepted)
    if score_sum < fixture_group["margin"] * len(accepted):
        return "held", "below_release_margin"
    return "released", "within_release_margin"


def per_piece_summary(receipts):
    by_status = {"held": [], "deferred": [], "released": []}
    total = 0
    for receipt in receipts:
        by_status[receipt["status"]].append(receipt["piece"])
        total += receipt["stroke_count"]
    return {"by_status": by_status, "charged": total}
