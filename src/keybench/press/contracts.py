"""Validate reports from the production rig."""

from keybench.values import fields, name, number, sequence


SCORE_LIMIT = 10**9


def request(data):
    data = fields(data, ("tray", "piece", "reports"))
    return (
        name(data["tray"], "tray"),
        name(data["piece"], "piece"),
        [production_hit(row) for row in sequence(data["reports"], "reports", 16)],
    )


def production_hit(data):
    data = fields(data, ("report", "impact", "score"))
    return {
        "report": name(data["report"], "report"),
        "impact": name(data["impact"], "impact"),
        "score": number(data["score"], "score", -SCORE_LIMIT, SCORE_LIMIT),
    }


def receipt_ref(data):
    data = fields(data, ("tray", "piece"))
    return name(data["tray"], "tray"), name(data["piece"], "piece")


def receipt_key(tray, piece):
    return f"{tray}:{piece}"


def tray_ref(data):
    return name(fields(data, ("tray",))["tray"], "tray")
