"""Offline canonical handoff tests; synthetic results are not live Agensi fixtures."""

import copy
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sooth.agent import finalize_request, prepare_request
from sooth.claims import split_claims
from sooth.cli import main
from sooth.report import exit_code
from sooth.verify import MODEL, PASS, REVIEW, VerifyError, prepare_verification, verify_claims

SOURCE = [("source.md", "Backups run daily.")]
DRAFT = "# Summary\nBackups run daily."


def response_for(request):
    batches = []
    for batch in request["batches"]:
        answers = {}
        for key in batch["questions"]:
            if key.endswith("_verdict"):
                answers[key] = {"choice": "supports", "confidence": 0.95,
                                "probabilities": {"supports": 0.95, "contradicts": 0.03,
                                                  "not_found": 0.02}}
            elif key.endswith("_evidence"):
                answers[key] = {"choice": "s1"}
            else:
                answers[key] = {"noul": 0.95}
        batches.append({"id": batch["id"], "model": MODEL, "answers": answers})
    return {"contract_version": "1", "request_id": request["request_id"], "batches": batches}


def rejects(request, response):
    try:
        finalize_request(request, response)
    except VerifyError:
        return
    raise AssertionError("invalid handoff accepted")


def test_offline_roundtrip():
    with patch.dict(os.environ, {}, clear=True):
        req = prepare_request(SOURCE, DRAFT, 0.7)
        assert req == prepare_request(SOURCE, DRAFT, 0.7)
        result, threshold, skipped = finalize_request(req, response_for(req))
        assert threshold == 0.7 and skipped == ["# Summary"]
        assert result.verdicts[0].kind == PASS
        assert result.verdicts[0].evidence_text == SOURCE[0][1]


def test_batch_order_and_ids():
    req = prepare_request(SOURCE, "\n".join(["Backups run daily."] * 31), 0.7)
    resp = response_for(req)
    assert len(resp["batches"]) == 2
    resp["batches"].reverse()
    result, _, _ = finalize_request(req, resp)
    assert [v.claim_id for v in result.verdicts] == [f"c{i}" for i in range(1, 32)]
    duplicate = copy.deepcopy(resp)
    duplicate["batches"][0]["id"] = duplicate["batches"][1]["id"]
    rejects(req, duplicate)
    resp["batches"].pop()
    rejects(req, resp)


def test_fail_closed():
    req = prepare_request(SOURCE, DRAFT, 0.7)
    for field, value in (("model", "other"), ("answers", {}), ("id", "other")):
        resp = response_for(req)
        resp["batches"][0][field] = value
        rejects(req, resp)
    resp = response_for(req)
    resp["batches"][0]["answers"]["c1_verdict"]["confidence"] = True
    rejects(req, resp)
    resp = response_for(req)
    resp["batches"][0]["answers"]["extra"] = {}
    rejects(req, resp)
    resp = response_for(req)
    resp["request_id"] = "wrong"
    rejects(req, resp)
    resp = response_for(req)
    req["batches"][0]["questions"] = {}
    rejects(req, resp)


def test_local_evidence_and_number_gates():
    req = prepare_request(SOURCE, DRAFT, 0.7)
    resp = response_for(req)
    resp["batches"][0]["answers"]["c1_evidence"]["choice"] = "invented"
    result, _, _ = finalize_request(req, resp)
    assert result.verdicts[0].kind == REVIEW
    assert result.verdicts[0].evidence_text is None
    req = prepare_request(SOURCE, "Backups run 7 times daily.", 0.7)
    result, _, _ = finalize_request(req, response_for(req))
    assert result.verdicts[0].kind == REVIEW
    assert result.verdicts[0].missing_numbers == ("7",)


def test_cli_and_duplicate_json():
    with TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
        root = Path(tmp)
        source, draft, req, resp = [root / p for p in ("source", "draft", "req", "resp")]
        source.write_text(SOURCE[0][1])
        draft.write_text(DRAFT)
        with redirect_stderr(StringIO()), redirect_stdout(StringIO()) as out:
            assert main(["prepare", "--source", str(source), "--text", str(draft),
                         "-o", str(req)]) == 0
            resp.write_text(json.dumps(response_for(json.loads(req.read_text()))))
            args = ["finalize", "--request", str(req), "--response", str(resp), "--format", "json"]
            assert main(args) == 0
            report = json.loads(out.getvalue())
            assert report["execution_status"] == "completed"
            assert report["coverage"]["skipped_text"] == ["# Summary"]
        with redirect_stderr(StringIO()), redirect_stdout(StringIO()) as out:
            resp.write_text('{"contract_version":"1","contract_version":"1"}')
            assert main(args) == 3
            assert out.getvalue() == ""


def test_transport_parity_and_exit_codes():
    req = prepare_request(SOURCE, DRAFT, 0.7)
    response = response_for(req)
    with patch("sooth.transport.direct_judge", return_value=response["batches"]) as judge:
        direct = verify_claims(split_claims(DRAFT), SOURCE)
        assert judge.call_args.args[0] == prepare_verification(split_claims(DRAFT), SOURCE).batches
    result, _, _ = finalize_request(req, response)
    assert result == direct and exit_code(result.verdicts) == 0
    verdict = response["batches"][0]["answers"]["c1_verdict"]
    verdict.update(choice="contradicts", probabilities={
        "supports": 0.03, "contradicts": 0.95, "not_found": 0.02})
    result, _, _ = finalize_request(req, response)
    assert exit_code(result.verdicts) == 1
    verdict["confidence"] = 0.1
    result, _, _ = finalize_request(req, response)
    assert exit_code(result.verdicts) == 2
    response["batches"][0]["answers"]["c1_checkable"]["noul"] = 0.1
    result, _, _ = finalize_request(req, response)
    assert exit_code(result.verdicts) == 0


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
    print(f"ok — {len(tests)} agent checks passed")
