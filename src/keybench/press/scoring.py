"""Evaluate the production scores and retain the evidence used."""

from keybench.values import Problem


def select_impacts(rows):
    """Collapse to physical strokes.

    A physical stroke is keyed by ``impact``: several reports may mirror the
    same stroke, but the score reported for it must agree.  A report number
    must always describe the same stroke (impact and score).
    """
    reports = {}
    strokes = {}
    for row in rows:
        previous_report = reports.setdefault(row["report"], row)
        if previous_report["impact"] != row["impact"] or previous_report["score"] != row["score"]:
            raise Problem(f"report {row['report']} already exists with different data", 409)
        previous = strokes.get(row["impact"])
        if previous is not None and previous["score"] != row["score"]:
            raise Problem(f"impact {row['impact']} reports conflicting scores", 409)
        strokes.setdefault(row["impact"], row)
    return list(strokes.values())


def evidence(rows, raw_reports):
    return {
        "stroke_count": len(rows),
        "reports": sorted(raw_reports),
        "impacts": sorted(record["impact"] for record in rows),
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
