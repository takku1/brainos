"""Shared contracts: errors, canonical encoding, ids, resource vectors."""
import hashlib
import json
import math
from uuid import uuid4


class Refused(ValueError):
    """A request failed an explicit admission or execution constraint."""


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode("utf-8")).hexdigest()


def uid():
    return uuid4().hex


def finite_number(value):
    """True for a finite real int or float; bool is never a number here.

    An int too large for a float is not finite (math.isfinite would raise
    OverflowError on it), so callers refuse it like any other bad value.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def positive_time(value):
    if not finite_number(value) or value <= 0:
        raise Refused("time bound must be finite and positive")
    return value


def quantities(value):
    if not isinstance(value, dict) or not value:
        raise Refused("a nonempty resource vector is required")
    if any(not isinstance(k, str) or not k or type(v) is not int or v < 0
           for k, v in value.items()):
        raise Refused("resource quantities must be nonnegative integers")
    return dict(value)


def require_owner(record, principal):
    if record.get("principal") != principal:
        raise Refused("principal mismatch")
