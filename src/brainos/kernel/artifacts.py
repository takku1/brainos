"""Typed retained-artifact references; payload validity stays with its owner.

Resolvers are trusted composition callbacks, never imported from a reference.
No payloads, new ledger, or automatic cross-principal authority are introduced.
"""

from copy import deepcopy

from .contracts import Refused, digest, encode

FIELDS = frozenset(
    {
        "schema",
        "namespace",
        "kind",
        "id",
        "owner",
        "version",
        "digest",
        "receipt",
        "epoch",
        "verification",
        "dependencies",
    }
)


def artifact_reference(
    *,
    namespace,
    kind,
    key,
    owner,
    version,
    payload_digest,
    receipt,
    epoch,
    verification="unverified",
    dependencies=(),
):
    ref = {
        "schema": 1,
        "namespace": namespace,
        "kind": kind,
        "id": key,
        "owner": owner,
        "version": version,
        "digest": payload_digest,
        "receipt": receipt,
        "epoch": epoch,
        "verification": verification,
        "dependencies": deepcopy(list(dependencies)),
    }
    validate_reference(ref)
    return ref


def validate_reference(ref):
    if (
        not isinstance(ref, dict)
        or set(ref) != FIELDS
        or type(ref["schema"]) is not int
        or ref["schema"] != 1
    ):
        raise Refused("unsupported artifact reference schema")
    for key in ("namespace", "kind", "id", "owner", "version", "digest", "receipt"):
        if not isinstance(ref[key], str) or not ref[key]:
            raise Refused("artifact reference requires " + key)
    if (
        len(ref["digest"]) != 64
        or any(c not in "0123456789abcdef" for c in ref["digest"])
        or type(ref["epoch"]) is not int
        or ref["epoch"] < 0
    ):
        raise Refused("invalid artifact digest or epoch")
    if ref["verification"] not in ("unverified", "verified", "invalidated"):
        raise Refused("invalid artifact verification status")
    if not isinstance(ref["dependencies"], list):
        raise Refused("typed artifact dependency list required")
    encode(ref)
    return ref


def resolve_reference(
    ref,
    *,
    store,
    resolvers,
    principal,
    epoch,
    authorized_owners=(),
    require_verified=True,
    max_dependencies=64,
):
    """Validate lineage against typed owners and actual completed producer receipts.

    A resolver returns {reference, payload}; the reference must exactly match
    the owner's canonical version including dependencies and qualification.
    An explicit allowlist is required for another principal's retained material.
    """
    if type(max_dependencies) is not int or max_dependencies < 1:
        raise Refused("positive dependency traversal bound required")
    seen, active = {}, set()
    allowed = set(authorized_owners) | {principal}

    def visit(current):
        validate_reference(current)
        identity = (current["namespace"], current["kind"], current["id"], current["version"])
        signature = digest(current)
        if identity in active:
            raise Refused("cyclic artifact dependency")
        if identity in seen:
            if seen[identity][0] != signature:
                raise Refused("conflicting artifact dependency")
            return seen[identity][1]
        if len(seen) + len(active) >= max_dependencies:
            raise Refused("artifact dependency bound exceeded")
        if current["owner"] not in allowed or current["epoch"] != epoch:
            raise Refused("artifact owner or applicability mismatch")
        if current["verification"] == "invalidated" or (
            require_verified and current["verification"] != "verified"
        ):
            raise Refused("artifact is not qualified")
        resolver = resolvers.get((current["namespace"], current["kind"]))
        if resolver is None:
            raise Refused("unknown typed artifact owner")
        try:
            owned = resolver(deepcopy(current))
        except LookupError as exc:
            raise Refused("typed artifact version is unavailable") from exc
        if owned["reference"] != current or digest(owned["payload"]) != current["digest"]:
            raise Refused("artifact does not match typed owner")
        receipt = store.get("governed-job", current["receipt"])
        if receipt["status"] != "completed" or receipt["principal"] != current["owner"]:
            raise Refused("artifact producer receipt is not completed by its owner")
        # Producer result must bind the artifact payload digest. A completed
        # unrelated receipt cannot be borrowed to claim acquired competence.
        if receipt.get("result", {}).get("artifact_digest") != current["digest"]:
            raise Refused("producer receipt does not bind artifact")
        active.add(identity)
        for dependency in current["dependencies"]:
            visit(dependency)
        active.remove(identity)
        payload = deepcopy(owned["payload"])
        seen[identity] = (signature, payload)
        return payload

    return visit(ref)
