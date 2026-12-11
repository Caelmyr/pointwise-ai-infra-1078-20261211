"""Common input and replay rules."""

import hashlib
import json
import re


class Problem(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def require_object(value):
    if not isinstance(value, dict):
        raise Problem("expected a JSON object")
    return value


def fields(value, required, optional=()):
    value = require_object(value)
    missing = set(required) - value.keys()
    unknown = value.keys() - set(required) - set(optional)
    if missing:
        raise Problem("missing fields: " + ", ".join(sorted(missing)))
    if unknown:
        raise Problem("unknown fields: " + ", ".join(sorted(unknown)))
    return value


def name(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value):
        raise Problem(f"invalid {field}")
    return value


def number(value, field, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Problem(f"{field} must be an integer in [{low}, {high}]")
    return value


def sequence(value, field, maximum):
    if not isinstance(value, list) or len(value) > maximum:
        raise Problem(f"{field} must be a list of at most {maximum} entries")
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def no_rewrite(old, new, field):
    if old != new:
        raise Problem(f"{field} already exists with different data", 409)
    return old


def pick(row, keys):
    return {key: row[key] for key in keys}
