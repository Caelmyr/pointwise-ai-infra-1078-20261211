"""Input contracts for fixture cards and immutable revision identities."""

from keybench.values import Problem, fields, name, number, sequence


LIMIT = 10**9


def group_request(row):
    row = fields(row, ("group", "jaw", "min_pairs"), ("accept_bps", "margin"))
    return {
        "group": name(row["group"], "group"),
        "jaw": name(row["jaw"], "jaw"),
        "min_pairs": number(row["min_pairs"], "min_pairs", 2, 128),
        "accept_bps": number(row.get("accept_bps", 7500), "accept_bps", 1, 10000),
        "margin": number(row.get("margin", 0), "margin", -LIMIT, LIMIT),
    }


def registration(data):
    data = fields(data, ("bench", "revision", "groups"))
    groups = [group_request(row) for row in sequence(data["groups"], "groups", 32)]
    if not groups:
        raise Problem("at least one clamp group is required")
    keys = {group["group"] for group in groups}
    if len(keys) != len(groups):
        raise Problem("clamp groups must have unique names")
    jaws = {group["jaw"] for group in groups}
    if len(jaws) != len(groups):
        raise Problem("each group must identify a different jaw setup")
    groups.sort(key=lambda row: row["group"])
    return {
        "bench": name(data["bench"], "bench"),
        "revision": name(data["revision"], "revision"),
        "groups": groups,
    }


def identity(bench, revision):
    # The separator is outside the alphabet of either identifier.
    return f"{name(bench, 'bench')}:{name(revision, 'revision')}"


def card_ref(data):
    data = fields(data, ("bench", "revision"))
    return name(data["bench"], "bench"), name(data["revision"], "revision")


def comparison(data):
    data = fields(data, ("bench", "before", "after"))
    return (
        name(data["bench"], "bench"),
        name(data["before"], "before"),
        name(data["after"], "after"),
    )
