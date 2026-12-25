"""Versioned, offline handoff between the local engine and an agent-owned transport."""

import hashlib
import json

from sooth.claims import dropped_sentences, split_claims
from sooth.verify import MAX_SOURCE_BYTES, VerifyError, finalize_verification, prepare_verification

CONTRACT_VERSION = "1"
MAX_HANDOFF_BYTES = 8_000_000


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def prepare_request(sources: list[tuple[str, str]], draft: str, threshold: float) -> dict:
    if not isinstance(draft, str) or any(not isinstance(name, str) or not isinstance(text, str)
                                         for name, text in sources):
        raise VerifyError("invalid draft/source types")
    if len(draft.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise VerifyError("draft exceeds local safety budget")
    prepared = prepare_verification(split_claims(draft), sources, threshold)
    request = {
        "contract_version": CONTRACT_VERSION,
        "execution_status": "prepared",
        "sources": [{"name": name, "text": text} for name, text in sources],
        "draft": draft,
        "threshold": threshold,
        "batches": prepared.batches,
    }
    request["request_id"] = hashlib.sha256(_canonical(request)).hexdigest()
    if len(_canonical(request)) > MAX_HANDOFF_BYTES:
        raise VerifyError("handoff exceeds local safety budget")
    return request


def finalize_request(request: dict, response: dict):
    """Rebuild requests locally; never accept agent-authored evidence or verdicts."""
    try:
        expected = prepare_request(
            [(s["name"], s["text"]) for s in request["sources"]],
            request["draft"], request["threshold"])
        if _canonical(request) != _canonical(expected):
            raise VerifyError("request integrity mismatch or unsupported contract")
        if (response["contract_version"] != CONTRACT_VERSION
                or response["request_id"] != expected["request_id"]):
            raise VerifyError("response does not match prepared request")
        prepared = prepare_verification(
            split_claims(expected["draft"]),
            [(s["name"], s["text"]) for s in expected["sources"]], expected["threshold"])
        result = finalize_verification(prepared, response["batches"])
        return result, expected["threshold"], dropped_sentences(expected["draft"])
    except (TypeError, KeyError, AttributeError, ValueError, OverflowError) as e:
        raise VerifyError("malformed agent handoff") from e
