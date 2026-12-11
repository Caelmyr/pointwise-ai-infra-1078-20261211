"""Register and retrieve fixture cards without mutating active revisions."""

from keybench.values import digest, fields, name, no_rewrite

from .cards import describe_diff, select_group, setup_card
from .contracts import card_ref, comparison, identity, registration


KIND = "fixture-card"


def register(store, data):
    card = registration(data)
    bench = card["bench"]
    key = identity(bench, card["revision"])
    card["fingerprint"] = digest(card)
    old = store.find(KIND, key)
    if old is not None:
        return no_rewrite(old, card, "fixture revision")
    store.insert(KIND, key, bench, card)
    return card


def load(store, bench, revision):
    return store.require(KIND, identity(bench, revision), "fixture card")


def card(store, data):
    return load(store, *card_ref(data))


def revisions(store, data):
    data = fields(data, ("bench",))
    bench = name(data["bench"], "bench")
    return {
        "bench": bench,
        "revisions": [
            {
                "revision": row["revision"],
                "fingerprint": row["fingerprint"],
                "group_count": len(row["groups"]),
            }
            for row in store.in_scope(KIND, bench)
        ],
    }


def compare(store, data):
    bench, before, after = comparison(data)
    return describe_diff(load(store, bench, before), load(store, bench, after))


def setup(store, data):
    current = card(store, data)
    return {
        "bench": current["bench"],
        "revision": current["revision"],
        "reference_stations": setup_card(current),
    }


def group_config(store, bench, revision, group):
    return select_group(load(store, bench, revision), group)


def changeover(store, data):
    bench, before, after = comparison(data)
    old = load(store, bench, before)
    new = load(store, bench, after)
    old_by_jaw = {group["jaw"]: group for group in old["groups"]}
    new_by_jaw = {group["jaw"]: group for group in new["groups"]}
    operations = []
    for jaw in sorted(old_by_jaw.keys() | new_by_jaw.keys()):
        previous = old_by_jaw.get(jaw)
        current = new_by_jaw.get(jaw)
        if previous is None:
            action = "install"
        elif current is None:
            action = "remove"
        elif previous["group"] != current["group"]:
            action = "relabel"
        elif previous != current:
            action = "recheck"
        else:
            continue
        operations.append({
            "jaw": jaw,
            "action": action,
            "old_group": previous["group"] if previous else None,
            "new_group": current["group"] if current else None,
        })
    return {"bench": bench, "from": before, "to": after, "operations": operations}


def clearance_card(store, data):
    current = card(store, data)
    jaws = {
        group["jaw"]: {"group": group["group"], "release_margin": group["margin"]}
        for group in current["groups"]
    }
    return {"bench": current["bench"], "revision": current["revision"], "jaws": jaws}
