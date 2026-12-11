"""Input format for a fixed-mode mechanical tray."""

from keybench.values import Problem, fields, name, number, sequence


STROKES = {"single": 1, "pair": 2}


def tray_reference(data):
    return name(data["tray"], "tray")


def piece_rows(data):
    pieces = []
    used = set()
    for item in sequence(data, "pieces", 128):
        item = fields(item, ("piece", "group"))
        piece = name(item["piece"], "piece")
        if piece in used:
            raise Problem(f"piece {piece} occurs more than once on the tray")
        pieces.append({"piece": piece, "group": name(item["group"], "group")})
        used.add(piece)
    if not pieces:
        raise Problem("tray requires at least one piece")
    return pieces


def tray_request(data):
    data = fields(data, ("tray", "diagnosis", "mode", "capacity", "pieces"))
    mode = data["mode"]
    if not isinstance(mode, str) or mode not in STROKES:
        raise Problem("mode must be single or pair")
    return {
        "tray": tray_reference(data),
        "diagnosis": name(data["diagnosis"], "diagnosis"),
        "mode": mode,
        "capacity": number(data["capacity"], "capacity", 1, 256),
        "pieces": piece_rows(data["pieces"]),
    }


def auto_request(data):
    data = fields(data, ("tray", "diagnosis", "capacity", "pieces"))
    return {
        "tray": tray_reference(data),
        "diagnosis": name(data["diagnosis"], "diagnosis"),
        "capacity": number(data["capacity"], "capacity", 1, 256),
        "pieces": piece_rows(data["pieces"]),
    }


def view_request(data):
    return tray_reference(fields(data, ("tray",)))
