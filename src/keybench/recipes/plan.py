"""Track load order, stroke allocation and preparation at the machine."""

from keybench.values import Problem, pick

from .contracts import STROKES


PUBLIC = ("tray", "diagnosis", "mode", "fixture", "capacity", "remaining")


def strokes_per_piece(tray):
    return STROKES[tray["mode"]]


def current(tray):
    if tray["next"] == len(tray["pieces"]):
        return None
    return tray["pieces"][tray["next"]]


def require_current(tray, piece):
    target = current(tray)
    if target is None:
        raise Problem("tray run is finished", 409)
    if target["piece"] != piece:
        raise Problem(f"next piece must be {target['piece']}", 409)
    return target


def progress(tray):
    pending = len(tray["pieces"]) - tray["next"]
    return {
        **pick(tray, PUBLIC),
        "next_piece": current(tray),
        "processed": tray["next"],
        "pending": pending,
        "spent": tray["capacity"] - tray["remaining"],
        "state": "open" if pending else "finished",
    }


def preview(tray):
    needed = strokes_per_piece(tray)
    total = len(tray["pieces"]) - tray["next"]
    reachable = min(total, tray["remaining"] // needed)
    queue = tray["pieces"][tray["next"]:]
    return {
        "tray": tray["tray"],
        "strokes_per_piece": needed,
        "within_budget": [row["piece"] for row in queue[:reachable]],
        "beyond_budget": [row["piece"] for row in queue[reachable:]],
        "balance_if_run": tray["remaining"] - reachable * needed,
    }


def advance(tray, count):
    required = strokes_per_piece(tray)
    if count not in (0, required) or count > tray["remaining"]:
        raise Problem("invalid stroke charge", 409)
    if current(tray) is None:
        raise Problem("cannot charge a finished tray", 409)
    tray["next"] += 1
    tray["remaining"] -= count


def instruction_rows(tray, diagnostic):
    strokes = strokes_per_piece(tray)
    remaining = tray["remaining"]
    cards = []
    for index, item in enumerate(tray["pieces"][tray["next"]:], start=tray["next"]):
        in_budget = remaining >= strokes
        before_piece = remaining
        if in_budget:
            remaining -= strokes
        cards.append({
            "position": index + 1,
            "piece": item["piece"],
            "group": item["group"],
            "balance_before": before_piece,
            "balance_after": remaining,
            "planned_strokes": strokes if in_budget else 0,
            "single_clearance": diagnostic["groups"][item["group"]]["eligible"],
        })
    return cards
