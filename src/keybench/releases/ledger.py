"""Generate physical dispatch lists from persisted receipts."""

from keybench.values import digest, pick


SEAL_FIELDS = ("tray", "piece", "ticket", "dock", "ordinal", "press_fingerprint", "diagnosis")


def seal(shipment):
    return digest(pick(shipment, SEAL_FIELDS))


def inventory(receipts, issued):
    by_piece = {shipment["piece"]: shipment for shipment in issued}
    result = {"ready": [], "dispatched": [], "held": [], "deferred": []}
    for receipt in receipts:
        piece = receipt["piece"]
        if piece in by_piece:
            shipment = by_piece[piece]
            result["dispatched"].append(pick(shipment, ("piece", "dock", "ticket")))
        elif receipt["status"] == "released":
            result["ready"].append(piece)
        else:
            result[receipt["status"]].append(piece)
    return result


def manifest(dock, shipments):
    loaded = [pick(row, SEAL_FIELDS + ("seal",)) for row in shipments]
    body = {"dock": dock, "count": len(loaded), "shipments": loaded}
    body["fingerprint"] = digest(body)
    return body


def compare_to_press(shipment, press):
    if press is None:
        return "receipt_missing"
    if shipment["seal"] != seal(shipment):
        return "invalid_seal"
    if press["status"] != "released":
        return "press_did_not_release"
    if press["fingerprint"] != shipment["press_fingerprint"]:
        return "press_evidence_changed"
    return "confirmed"
