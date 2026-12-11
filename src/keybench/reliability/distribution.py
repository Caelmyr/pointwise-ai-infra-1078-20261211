"""Descriptive output for a round of reference readings."""


def describe(scores):
    ordered = sorted(scores)
    count = len(ordered)
    if not count:
        return {"count": 0, "minimum": None, "maximum": None, "median_twice": None}
    midpoint = (ordered[(count - 1) // 2] + ordered[count // 2])
    return {
        "count": count,
        "minimum": ordered[0],
        "maximum": ordered[-1],
        "median_twice": midpoint,
    }


def partition(rows):
    rounds = {1: [], 2: []}
    for row in rows:
        rounds[row["round"]].append(row["score"])
    return rounds[1], rounds[2]


def audit_witness(rows):
    pieces = set()
    physical = set()
    duplicate_reports = 0
    for row in rows:
        pieces.add(row["piece"])
        if row["impact"] in physical:
            duplicate_reports += 1
        physical.add(row["impact"])
    return {
        "listed_pieces": len(pieces),
        "listed_impacts": len(physical),
        "additional_reports": duplicate_reports,
    }
