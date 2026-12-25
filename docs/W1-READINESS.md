# W1 Core readiness — pre-release review

Baseline: df6c76c2757202e29a539347d6897364b99e00f5 (v0.4.0).
This change does not implement Agensi tool transport, SKILL.md or a new release.

## Contract and limits

- Existing CLI flags and report keys remain; invalid argparse usage now exits 3
  instead of colliding with REVIEW. Help and version still exit 0.
- JSON 1.1 adds execution_status (completed/replay), model and coverage; skipped
  text is user data. Recorded demos have unknown skipped coverage.
- Numeric matching uses separator heuristics, not unit conversion or locale
  detection. Three-digit groups may be ambiguous; the judge/detail gate remains
  necessary. Multi-clause detection is deliberately conservative and incomplete.
- Evidence IDs are scoped to offered candidates. A quote is not independent proof.
- Local request budgets are provisional (not a provider context contract).
  No retry loop was added; SDK retry behavior depends on the installed version.
- API errors are sanitized; source/draft and optional logs can contain sensitive data.
- No SDK version was guessed or pinned: existing dependency is unbounded, and a
  tested compatible range must be established with a real SDK before release.
  The model ID stays pinned to jev-1.13.0.
- The GitHub Action uses fresh report paths and exact release version installation.
  Unreleased branches may not have their matching package on PyPI; test from source.

## Verification gates

Offline: run python tests/test_core.py, bash tests/test_action.sh and CI's
Python 3.11–3.13 matrix. Mock SDK tests do not prove actual service compatibility.
Live: run tests/smoke.sh and tests/calibrate.py with authorized credentials and
re-evaluate compound-review behavior and the changed question wording.
Old calibration/demo records are historical, not new accuracy claims.
Agensi contract and cross-agent testing remain W2/W4.
