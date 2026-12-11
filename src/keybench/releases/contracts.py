"""Dispatch requests and shipment schema."""

from keybench.values import fields, name


def shipment_request(data):
    data = fields(data, ("tray", "piece", "ticket", "dock"))
    return {
        "tray": name(data["tray"], "tray"),
        "piece": name(data["piece"], "piece"),
        "ticket": name(data["ticket"], "ticket"),
        "dock": name(data["dock"], "dock"),
    }


def ticket_ref(data):
    return name(fields(data, ("ticket",))["ticket"], "ticket")


def tray_ref(data):
    return name(fields(data, ("tray",))["tray"], "tray")


def dock_ref(data):
    return name(fields(data, ("dock",))["dock"], "dock")


def shipment_locator(tray, piece):
    return f"{tray}:{piece}"
