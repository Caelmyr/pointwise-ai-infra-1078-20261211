"""Capture a whole piece outcome and charge the tray once."""

from keybench.fixtures import service as fixtures
from keybench.recipes import service as recipes
from keybench.reliability import service as reliability
from keybench.values import Problem, digest, no_rewrite, pick

from .contracts import receipt_key, receipt_ref, request, tray_ref
from .scoring import decide, evidence, per_piece_summary, select_impacts


KIND = "press-receipt"


def strike(store, data):
    tray_key, piece, raw = request(data)
    key = receipt_key(tray_key, piece)
    raw_hash = digest(sorted(raw, key=lambda row: row["report"]))
    previous = store.find(KIND, key)
    if previous is not None:
        no_rewrite(previous["report_fingerprint"], raw_hash, "completed piece evidence")
        return previous
    tray = recipes.load(store, tray_key)
    target = recipes.verify_piece(tray, piece)
    required = recipes.required_strokes(tray)
    base = {
        "tray": tray_key,
        "piece": piece,
        "group": target["group"],
        "mode": tray["mode"],
        "ordinal": tray["next"],
        "diagnosis": tray["diagnosis"],
        "report_fingerprint": raw_hash,
    }
    if tray["remaining"] < required:
        return _settle(store, key, tray, base, "deferred", "insufficient_budget", [], [])
    accepted = select_impacts(raw)
    if len(accepted) > required:
        raise Problem("too many stroke reports for loaded recipe", 409)
    if len(accepted) < required:
        return {
            **base,
            "status": "awaiting",
            "reason": "required_reports_missing",
            "needed": required - len(accepted),
            "stroke_count": 0,
            "remaining": tray["remaining"],
        }
    ensure_unused(store, tray_key, accepted)
    diagnostic = reliability.load(store, tray["diagnosis"])
    if diagnostic["fingerprint"] != tray["diagnosis_fingerprint"]:
        raise Problem("tray diagnosis fingerprint mismatch", 409)
    group = fixtures.group_config(store, **tray["fixture"], group=target["group"])
    status, reason = decide(tray, diagnostic, group, accepted)
    return _settle(store, key, tray, base, status, reason, accepted,
                   [row["report"] for row in raw])


def ensure_unused(store, tray_key, accepted):
    for row in accepted:
        owner = store.find("impact-owner", receipt_key(tray_key, row["impact"]))
        if owner is not None:
            raise Problem(f"impact {row['impact']} already charged to {owner['piece']}", 409)


def _settle(store, key, tray, base, status, reason, rows, raw_reports):
    summary = evidence(rows, raw_reports)
    progress = recipes.finish_piece(store, tray, summary["stroke_count"])
    receipt = {
        **base,
        **summary,
        "status": status,
        "reason": reason,
        "remaining": progress["remaining"],
    }
    receipt["fingerprint"] = digest(receipt)
    store.insert(KIND, key, tray["tray"], receipt)
    for impact in set(summary["impacts"]):
        store.insert(
            "impact-owner", receipt_key(tray["tray"], impact), tray["tray"],
            pick(receipt, ("tray", "piece", "ordinal")),
        )
    return receipt


def find(store, tray, piece):
    return store.find(KIND, receipt_key(tray, piece))


def show(store, data):
    return store.require(KIND, receipt_key(*receipt_ref(data)), "piece receipt")


def by_tray(store, tray):
    records = store.in_scope(KIND, tray)
    return sorted(records, key=lambda row: row["ordinal"])


def ledger(store, data):
    tray = tray_ref(data)
    recipes.load(store, tray)
    results = by_tray(store, tray)
    return {"tray": tray, "receipts": results, **per_piece_summary(results)}


def stroke_trace(store, data):
    tray = tray_ref(data)
    state = recipes.status(store, {"tray": tray})
    rows = by_tray(store, tray)
    before = state["capacity"]
    steps = []
    for row in rows:
        charged = row["stroke_count"]
        recorded = row["remaining"]
        if before - charged != recorded:
            raise Problem(f"stroke balance disagrees at piece {row['piece']}", 409)
        steps.append({
            "piece": row["piece"],
            "stroke_count": charged,
            "impacts": row["impacts"],
            "before": before,
            "after": recorded,
            "status": row["status"],
        })
        before = recorded
    if before != state["remaining"]:
        raise Problem("stroke trace does not match tray balance", 409)
    return {"tray": tray, "capacity": state["capacity"], "remaining": before, "steps": steps}
