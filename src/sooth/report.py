"""Render verdicts to text and build the JSONL log record. Pure functions."""

from __future__ import annotations

import json

from sooth.verify import FAIL, PASS, REVIEW, UNCHECKABLE, Verdict, VerifyResult

_BAR_WIDTH = 8
_MARK = {PASS: "✅ PASS", FAIL: "❌ FAIL", REVIEW: "⚠️ REVIEW", UNCHECKABLE: "➖ UNCHECKABLE"}
_PLAIN = {PASS: "PASS", FAIL: "FAIL", REVIEW: "REVIEW", UNCHECKABLE: "UNCHECKABLE"}


def bar(p: float, width: int = _BAR_WIDTH) -> str:
    filled = round(p * width)
    return "█" * filled + "░" * (width - filled)


def _why(v: Verdict) -> str:
    if v.kind == UNCHECKABLE:
        return f"reason: uncheckable · P(checkable)={v.p_checkable:.2f}"
    parts = [f"reason: {v.reason}"]
    if v.probabilities:
        parts.append(" / ".join(f"{k} {p:.2f}" for k, p in v.probabilities.items()))
    if v.details_p is not None and v.details_p < 1.0:
        parts.append(f"details {v.details_p:.2f}")
    if v.missing_numbers:
        parts.append("missing #s: " + ", ".join(v.missing_numbers))
    return " · ".join(parts)


def _p(v: Verdict) -> float:
    return v.p_checkable if v.kind == UNCHECKABLE else (v.confidence or 0.0)


def counts(verdicts: list[Verdict]) -> dict[str, int]:
    tallies = {PASS: 0, FAIL: 0, REVIEW: 0, UNCHECKABLE: 0}
    for v in verdicts:
        tallies[v.kind] += 1
    return tallies


def _evidence(v: Verdict) -> str:
    if not v.evidence_text:
        return ""
    snippet = v.evidence_text if len(v.evidence_text) <= 60 else v.evidence_text[:57] + "…"
    return f'`{v.evidence_source}:{v.evidence_line}` "{snippet}"'


def render_markdown(verdicts: list[Verdict], threshold: float) -> str:
    t = counts(verdicts)
    lines = [
        "# Sooth\n",
        (
            f"**PASS {t[PASS]} · FAIL {t[FAIL]} · REVIEW {t[REVIEW]} · UNCHECKABLE {t[UNCHECKABLE]}**"
            f" — threshold {threshold:.2f}\n"
        ),
        "| # | Claim | Verdict | P | Why (reason · P distribution) | Evidence |",
        "|---|-------|---------|---|----------------------|----------|",
    ]
    for i, v in enumerate(verdicts, start=1):
        claim = v.claim_text.replace("|", "\\|")
        lines.append(f"| {i} | {claim} | {_MARK[v.kind]} | {bar(_p(v))} {_p(v):.2f} | {_why(v)} | {_evidence(v)} |")
    needs = [v for v in verdicts if v.kind in (REVIEW, UNCHECKABLE)]
    if needs:
        lines += ["\n## Needs review\n"]
        lines += [f"- line {v.line}: {v.claim_text}" for v in needs]
    return "\n".join(lines) + "\n"


def render_plain(verdicts: list[Verdict], threshold: float) -> str:
    t = counts(verdicts)
    lines = [
        (
            f"PASS {t[PASS]}  FAIL {t[FAIL]}  REVIEW {t[REVIEW]}  UNCHECKABLE {t[UNCHECKABLE]}"
            f"  (threshold {threshold:.2f})"
        )
    ]
    for v in verdicts:
        lines.append(
            f"{_PLAIN[v.kind]:<11} {_p(v):.2f}  line {v.line}  "
            f"[{v.reason}] {v.claim_text}"
        )
    return "\n".join(lines) + "\n"


def exit_code(verdicts: list[Verdict]) -> int:
    """0 clean, 1 any FAIL, 2 any REVIEW (no FAIL). UNCHECKABLE never fails CI."""
    kinds = {v.kind for v in verdicts}
    if FAIL in kinds:
        return 1
    if REVIEW in kinds:
        return 2
    return 0


def verdict_to_dict(v: Verdict) -> dict:
    """One verdict as a JSON-ready object. Shared by the JSON report and the `--log` record."""
    return {
        "id": v.claim_id,
        "text": v.claim_text,
        "line": v.line,
        "kind": v.kind,
        "reason": v.reason,
        "p_checkable": v.p_checkable,
        "choice": v.choice,
        "probabilities": dict(v.probabilities),
        "confidence": v.confidence,
        "details_p": v.details_p,
        "missing_numbers": list(v.missing_numbers),
        **({"compound_evidence": True} if v.compound_evidence else {}),
        "evidence": (
            {
                "id": v.evidence_id,
                "text": v.evidence_text,
                "line": v.evidence_line,
                "source": v.evidence_source,
            }
            if v.evidence_text
            else None
        ),
    }


def render_json(verdicts: list[Verdict], threshold: float, *, model: str | None = None,
                skipped: list[str] | None = None, replay: bool = False) -> str:
    """Machine-readable report: summary counts, per-claim verdicts, and the exit code to expect."""
    t = counts(verdicts)
    payload = {
        "schema_version": "1.1",
        "execution_status": "replay" if replay else "completed",
        "model": model,
        "coverage": {
            "evaluated": len(verdicts),
            "skipped": len(skipped) if skipped is not None else None,
            "skipped_text": skipped,
        },
        "summary": {
            "pass": t[PASS],
            "fail": t[FAIL],
            "review": t[REVIEW],
            "uncheckable": t[UNCHECKABLE],
            "threshold": threshold,
        },
        "exit_code": exit_code(verdicts),
        "verdicts": [verdict_to_dict(v) for v in verdicts],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def log_record(result: VerifyResult, threshold: float, sources: list[str], draft: str) -> dict:
    """One JSONL line per run. Full probability distributions — the decision-ledger seed."""
    return {
        "model": result.model,
        "threshold": threshold,
        "sources": sources,
        "draft": draft,
        "usage": dict(result.usage),
        "results": [verdict_to_dict(v) for v in result.verdicts],
    }


def verdicts_from_record(record: dict) -> list[Verdict]:
    """Inverse of log_record's `results` — replay a recorded run without the API."""
    out = []
    for r in record["results"]:
        ev = r.get("evidence")
        out.append(Verdict(
            claim_id=r["id"],
            claim_text=r["text"],
            line=r["line"],
            kind=r["kind"],
            p_checkable=r.get("p_checkable"),
            choice=r.get("choice"),
            probabilities=r.get("probabilities") or {},
            confidence=r.get("confidence"),
            details_p=r.get("details_p"),
            missing_numbers=tuple(r.get("missing_numbers") or ()),
            compound_evidence=r.get("compound_evidence", False),
            evidence_id=ev.get("id") if ev else None,
            evidence_text=ev.get("text") if ev else None,
            evidence_line=ev.get("line") if ev else None,
            evidence_source=ev.get("source") if ev else None,
        ))
    return out
