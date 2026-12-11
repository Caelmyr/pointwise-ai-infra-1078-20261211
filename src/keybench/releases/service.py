"""Authorize dock ticketing only from a released production receipt."""

from keybench.press import service as press
from keybench.recipes import service as recipes
from keybench.values import Problem, no_rewrite, pick

from .contracts import dock_ref, shipment_locator, shipment_request, ticket_ref, tray_ref
from .ledger import compare_to_press, inventory, manifest, seal


KIND = "dock-ticket"
PIECE_INDEX = "shipped-piece"
TRAY_INDEX = "tray-ticket"


def handoff(store, data):
    request = shipment_request(data)
    ticket = request["ticket"]
    existing = store.find(KIND, ticket)
    if existing is not None:
        no_rewrite(pick(existing, request.keys()), request, "dock ticket")
        return existing
    tray, piece = request["tray"], request["piece"]
    locator = shipment_locator(tray, piece)
    if store.find(PIECE_INDEX, locator) is not None:
        raise Problem("piece already has a dock ticket", 409)
    receipt = press.find(store, tray, piece)
    if receipt is None:
        raise Problem("piece has no completed press receipt", 409)
    if receipt["status"] != "released":
        raise Problem(f"cannot ticket a {receipt['status']} piece", 409)
    shipment = {
        **request,
        "ordinal": receipt["ordinal"],
        "diagnosis": receipt["diagnosis"],
        "press_fingerprint": receipt["fingerprint"],
    }
    shipment["seal"] = seal(shipment)
    store.insert(KIND, ticket, request["dock"], shipment)
    store.insert(PIECE_INDEX, locator, tray, {"ticket": ticket})
    store.insert(TRAY_INDEX, ticket, tray, shipment)
    return shipment


def show(store, data):
    return store.require(KIND, ticket_ref(data), "dock ticket")


def queue(store, data):
    tray = tray_ref(data)
    state = recipes.status(store, {"tray": tray})
    issued = store.in_scope(TRAY_INDEX, tray)
    receipts = press.by_tray(store, tray)
    return {"tray": tray, "pending": state["pending"], **inventory(receipts, issued)}


def dock_manifest(store, data):
    dock = dock_ref(data)
    shipments = store.in_scope(KIND, dock)
    return manifest(dock, shipments)


def verify(store, data):
    shipment = show(store, data)
    receipt = press.find(store, shipment["tray"], shipment["piece"])
    return {"ticket": shipment["ticket"], "result": compare_to_press(shipment, receipt)}


def verify_manifest(store, data):
    dock = dock_ref(data)
    shipments = store.in_scope(KIND, dock)
    rendered = manifest(dock, shipments)
    confirmed = []
    exceptions = []
    for shipment in shipments:
        tray, piece = shipment["tray"], shipment["piece"]
        result = compare_to_press(shipment, press.find(store, tray, piece))
        ticket = shipment["ticket"]
        owner = store.find(PIECE_INDEX, shipment_locator(tray, piece))
        if result == "confirmed" and (owner is None or owner["ticket"] != ticket):
            result = "piece_locator_disagrees"
        if result == "confirmed":
            confirmed.append(ticket)
        else:
            exceptions.append({"ticket": ticket, "tray": tray, "piece": piece, "result": result})
    return {
        "dock": dock,
        "manifest_fingerprint": rendered["fingerprint"],
        "confirmed": confirmed,
        "exceptions": exceptions,
    }


def reconcile_tray(store, data):
    tray = tray_ref(data)
    state = recipes.status(store, {"tray": tray})
    receipts = press.by_tray(store, tray)
    issued = store.in_scope(TRAY_INDEX, tray)
    positions = {receipt["piece"]: receipt["ordinal"] for receipt in receipts}
    exceptions = []
    for shipped in issued:
        if positions.get(shipped["piece"]) != shipped["ordinal"]:
            exceptions.append({"ticket": shipped["ticket"], "reason": "tray_order_disagrees"})
    return {
        "tray": tray,
        "closed": state["state"] == "finished",
        "ready_for_collection": inventory(receipts, issued)["ready"],
        "loaded_count": len(issued),
        "exceptions": exceptions,
    }


def pickup_slip(store, data):
    tray = tray_ref(data)
    tray_state = recipes.status(store, {"tray": tray})
    issued = {row["piece"] for row in store.in_scope(TRAY_INDEX, tray)}
    items = []
    for receipt in press.by_tray(store, tray):
        if receipt["status"] == "released" and receipt["piece"] not in issued:
            items.append({
                "piece": receipt["piece"],
                "position": receipt["ordinal"] + 1,
                "group": receipt["group"],
                "press_fingerprint": receipt["fingerprint"],
            })
    return {
        "tray": tray,
        "fixture": tray_state["fixture"],
        "recipe": tray_state["mode"],
        "items": items,
    }
