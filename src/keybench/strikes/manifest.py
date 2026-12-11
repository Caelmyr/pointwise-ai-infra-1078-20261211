"""Maintain report lineage and clamp assignments for control captures."""

from collections import Counter, defaultdict

from keybench.values import Problem, no_rewrite


def add_reports(existing, incoming, permitted, limit):
    reports = {row["report"]: row for row in existing}
    assignments = {row["piece"]: row["group"] for row in existing}
    impacts = {row["impact"]: physical_origin(row) for row in existing}
    for row in incoming:
        group = row["group"]
        if group not in permitted:
            raise Problem(f"group {group} is absent from fixture revision")
        previous_group = assignments.setdefault(row["piece"], group)
        if previous_group != group:
            raise Problem(f"piece {row['piece']} changed clamp group in this capture", 409)
        origin = physical_origin(row)
        no_rewrite(impacts.setdefault(row["impact"], origin), origin, "control impact")
        no_rewrite(reports.setdefault(row["report"], row), row, "reference report")
    if len(reports) > limit:
        raise Problem("reference capture limit exceeded", 413)
    return sorted(reports.values(), key=lambda row: row["report"])


def physical_origin(row):
    return row["piece"], row["group"], row["round"], row["score"]


def overview(rows):
    rounds = Counter(row["round"] for row in rows)
    groups = Counter(row["group"] for row in rows)
    return {
        "report_count": len(rows),
        "impact_count": len({row["impact"] for row in rows}),
        "piece_count": len({row["piece"] for row in rows}),
        "reports_per_round": {str(index): rounds[index] for index in (1, 2)},
        "reports_per_group": dict(groups),
    }


def lineage(rows, piece):
    rounds = defaultdict(dict)
    for row in rows:
        if row["piece"] != piece:
            continue
        impact = rounds[row["round"]].setdefault(
            row["impact"], {"impact": row["impact"], "score": row["score"], "reports": []}
        )
        impact["reports"].append(row["report"])
    return {
        str(index): sorted(rounds[index].values(), key=lambda item: item["impact"])
        for index in (1, 2)
    }
