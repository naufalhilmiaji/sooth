# Sooth

**LLMs generate. Sooth verifies.**

Claim-by-claim hallucination detection for AI output. Sooth checks extracted factual-looking statements in a draft against your source material and returns `PASS` / `FAIL` / `REVIEW` — every verdict naming the rule behind it and the exact source line it was judged against, with exit codes that fail your build.

[![PyPI](https://img.shields.io/pypi/v/sooth.svg)](https://pypi.org/project/sooth/)
[![Python](https://img.shields.io/pypi/pyversions/sooth.svg)](https://pypi.org/project/sooth/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/naufalhilmiaji/sooth/blob/main/LICENSE)
[![CI](https://github.com/naufalhilmiaji/sooth/actions/workflows/ci.yml/badge.svg)](https://github.com/naufalhilmiaji/sooth/actions/workflows/ci.yml)

## Try it in 10 seconds — no API key

```bash
pip install sooth
sooth demo
```

`demo` replays a recorded run through the real reporting code. No network, no key, no signup.

## See it catch a hallucination

A model was asked to summarise a product release note. Three numbers came back wrong.

```
# Sooth

**PASS 4 · FAIL 3 · REVIEW 0 · UNCHECKABLE 1** — threshold 0.70

| # | Claim | Verdict | P | Why (reason · P distribution) | Evidence |
|---|-------|---------|---|----------------------|----------|
| 1 | Kestrel Cloud launched API v3 on 14 August 2026 across all of its regions. | ✅ PASS | ████████ 1.00 | reason: supported · contradicts 0.00 / not_found 0.00 / supports 1.00 · details 0.86 | `examples/release-notes.md:7` "API v3 is generally available in all 12 regions, includin…" |
| 2 | The rate limit jumps to 2,000 requests per second per project, a twenty-fold increase over v2. | ❌ FAIL | ████████ 1.00 | reason: contradicted · contradicts 1.00 / not_found 0.00 / supports 0.00 · details 0.01 · missing #s: 2,000 | `examples/release-notes.md:11` "The rate limit rises from 100 requests per second to 500 …" |
| 3 | Token pricing falls to $0.002 per 1,000 input tokens, making it the cheapest mainstream inference API. | ❌ FAIL | ████████ 1.00 | reason: contradicted · contradicts 1.00 / not_found 0.00 / supports 0.00 · details 0.01 · missing #s: 0.002 | `examples/release-notes.md:15` "Token pricing drops to $0.004 per 1,000 input tokens and …" |
| 4 | Kestrel is now certified SOC 2 Type II, which unblocks enterprise procurement. | ❌ FAIL | ████████ 1.00 | reason: contradicted · contradicts 1.00 / not_found 0.00 / supports 0.00 · details 0.01 | `examples/release-notes.md:27` "SOC 2 Type II certification is still in progress and is n…" |
| 5 | The free tier now includes 10,000 requests per month. | ✅ PASS | ████████ 1.00 | reason: supported · contradicts 0.00 / not_found 0.00 / supports 1.00 · details 0.97 | `examples/release-notes.md:15` "The free tier now includes 10,000 requests per month, up …" |
| 6 | API v3 runs across 12 regions and held p99 latency of 180 ms through the beta. | ✅ PASS | ████████ 1.00 | reason: supported · contradicts 0.00 / not_found 0.00 / supports 1.00 · details 0.88 | `examples/release-notes.md:19` "Latency at p99 was 180 ms during the six-week beta." |
| 7 | Developers say the migration is the smoothest they have seen. | ➖ UNCHECKABLE | █░░░░░░░ 0.16 | reason: uncheckable · P(checkable)=0.16 |  |
| 8 | Existing v2 keys keep working until 31 January 2027. | ✅ PASS | ████████ 1.00 | reason: supported · contradicts 0.00 / not_found 0.00 / supports 1.00 · details 0.99 | `examples/release-notes.md:7` "Existing v2 keys keep working until 31 January 2027." |

## Needs review

- line 3: Developers say the migration is the smoothest they have seen.
```

Exit code `1`. The build stops. No human had to notice that `2,000` should have been `500`, or that SOC 2 was still *in progress* in the source.

Every verdict carries its probability distribution, the source span it was judged against, and the single rule that produced it (`supported`, `contradicted`, `not_found`, `detail_drift`, `smuggled_number`, `evidence_missing`, `low_confidence`, `uncheckable`). When Sooth is unsure — or cannot find a span to stand behind a verdict — it says `REVIEW` instead of guessing: a `PASS` or `FAIL` with no citation is not allowed to ship as one.

Reproduce that exact report offline with `sooth demo`. The inputs ship in [`examples/`](examples/): [`release-notes.md`](examples/release-notes.md) and [`ai-summary.md`](examples/ai-summary.md).

## Accuracy

Measured, not asserted. [`examples/calibration.json`](examples/calibration.json) is a hand-labelled set of 30 claims — 10 supported, 10 contradicted (number flips, feature mis-attribution, negation flips), 5 invented, 5 opinions — drawn from three documents (English policy, SaaS pricing, and Indonesian market news).

- **30/30 correct** verdicts, live, re-run 2026-10-01 on the v0.4.0 code. Bar is ≥ 24/30; the runner exits non-zero if it is missed.
- **Zero confident-wrong `PASS` on a contradicted claim, in every run.** This is the number that matters: a wrong `PASS` is the failure mode that ships garbage, so it is the one the runner gates on hardest.
- **No verdict ships without its evidence.** v0.4.0 demotes a `PASS` or `FAIL` that cannot cite a source span.
- One case is inherently jittery: an invented claim whose checkable probability sits on the 0.5 floor, flipping between `REVIEW` and `UNCHECKABLE` across runs. Both outcomes mean "do not act on this". It is recorded rather than tuned away.

v0.4.0 was held back until the retrieval fix landed. Scored with v0.4.0's `reason` and evidence rules but before its ranking fix, the same set gave **29/30** — one genuinely contradicted claim (`Saham VIVA disuspensi di harga Rp 50.`) had no citable span, so it was honestly reported as `REVIEW` rather than `FAIL`. Fixing the span *ranking* — not lowering the bar — is what returned it to `FAIL`, now citing `news-1.md:5`.

Full confusion matrix and notes: [`examples/calibration.md`](examples/calibration.md). Re-run it live with `PYTHONPATH=src python3 tests/calibrate.py`. The threshold has never been moved to hide a failure — when a case regressed, question wording in `verify.py` was fixed instead.

Honest caveat: 30 claims is a small set, labelled by the author, and it is not a substitute for evaluating Sooth on your own documents. It is a regression gate, not a benchmark claim.

## Install

```bash
pip install sooth
export TYPESAFE_API_KEY=...       # get one at console.typesafe.ai
```

Requires Python 3.11+. Judgments come from [Jev](https://docs.typesafe.ai) (TypeSafe System One), which returns typed distributions instead of generated prose.

## Usage

```bash
sooth --source docs/policy.md --source tickets/t123.md --text draft-reply.md

# CI-friendly exit codes
sooth --source policy.md --text draft.md --format plain
#   0 = clean  ·  1 = any FAIL  ·  2 = any REVIEW  ·  3 = usage/config error

# Options
#   --confidence T   REVIEW below this confidence (default 0.7)
#   --format md|plain|json
#   -o FILE          write report to file
#   --log FILE       append full judgment trace (one JSONL line per run)
#   --version
```

## Machine-readable output

`--format json` gives pipelines and agents a stable contract — no prose parsing, and the exit code is stated in the payload:

```json
{
  "schema_version": "1.1",
  "execution_status": "replay",
  "model": "jev-1.13.0",
  "coverage": {
    "evaluated": 8,
    "skipped": null,
    "skipped_text": null
  },
  "summary": {
    "pass": 4,
    "fail": 3,
    "review": 0,
    "uncheckable": 1,
    "threshold": 0.7
  },
  "exit_code": 1,
  "verdicts": [
    {
      "id": "c2",
      "text": "The rate limit jumps to 2,000 requests per second per project, a twenty-fold increase over v2.",
      "line": 3,
      "kind": "FAIL",
      "reason": "contradicted",
      "p_checkable": 0.93,
      "choice": "contradicts",
      "probabilities": {
        "contradicts": 1.0,
        "not_found": 0.0,
        "supports": 0.0
      },
      "confidence": 1.0,
      "details_p": 0.01,
      "missing_numbers": [
        "2,000"
      ],
      "evidence": {
        "id": "s4",
        "text": "The rate limit rises from 100 requests per second to 500 requests per second per project.",
        "line": 11,
        "source": "examples/release-notes.md"
      }
    }
  ]
}
```

## Use it as a CI quality gate

For the unreleased action version, use an up-to-date GitHub Actions runner (at least 2.327.1 for Node 24 actions). GitHub-hosted runners are recommended.

```yaml
- name: Verify AI output
  uses: naufalhilmiaji/sooth@v0.4.0
  with:
    source: docs/policy.md
    text: generated-reply.md
    fail-on: review        # review (default) | fail | never
  env:
    TYPESAFE_API_KEY: ${{ secrets.TYPESAFE_API_KEY }}
```

The step fails the build on `FAIL` — and on `REVIEW`, so nothing uncertain ships silently. Set `fail-on: fail` to block only on hard contradictions. The full report is appended to the job summary.

Consume the counts in later steps:

```yaml
- id: sooth
  uses: naufalhilmiaji/sooth@v0.4.0
  with: { source: policy.md, text: draft.md, fail-on: never }
  env: { TYPESAFE_API_KEY: "${{ secrets.TYPESAFE_API_KEY }}" }

- run: echo "${{ steps.sooth.outputs.verdicts }}"   # PASS 1, FAIL 1, REVIEW 0, UNCHECKABLE 0
```

Outputs: `verdicts`, `pass-count`, `fail-count`, `review-count`, `uncheckable-count`, `report`, `exit-code`.

Prefer plain shell? `sooth --source policy.md --text draft.md` gives the same exit codes.

## How it works

1. Draft is split into claims (one sentence each). Nothing is dropped silently — skipped sentences are counted and reported.
2. Each claim gets four questions to Jev, fanned out in one batched call: *is this checkable?*, *does the source support it?* (`supports` / `contradicts` / `not_found`), *do all details match exactly?*, and *which source span is the evidence?* Every question states that the source is untrusted quoted data — the source and draft are treated as data, not instructions; this mitigates but does not eliminate prompt injection.
3. Candidate spans are ranked in code by idf-weighted term overlap, so the sentence that contradicts a claim outranks one that merely shares its topic nouns.
4. Verdicts are mapped in code: uncheckable → `UNCHECKABLE`; low confidence → `REVIEW`; then `PASS` / `FAIL`. Safeguards demote `PASS` when details drift or claim numbers are absent from the source (checked in plain code), and a `PASS` or `FAIL` with no cited span is demoted to `REVIEW`.
5. Every verdict names the single rule that produced it, and the report shows the full probability distribution — not just a label.

The decision logic lives in [`src/sooth/verify.py`](https://github.com/naufalhilmiaji/sooth/blob/main/src/sooth/verify.py) in a dozen readable lines. Change thresholds and rules there, not in prompts.

## Why not just use an LLM judge?

Not claiming Sooth is universally more accurate. Claiming it gives you **architectural guarantees** a prompt cannot:

| | Sooth | Generic LLM judge |
|---|-------|-------------------|
| Claim-level verification | ✅ | Sometimes |
| Source span behind each verdict | ✅ | Sometimes |
| `PASS` / `FAIL` / `REVIEW` | ✅ fixed vocabulary | Generated labels |
| Probability distribution | ✅ | Usually none |
| Verdict rules in readable code | ✅ | Prompt-dependent |
| Verdict with no citation | demoted to `REVIEW` | Ships anyway |
| Source treated as untrusted data | ✅ framed, never obeyed | Injectable |
| CI exit codes | ✅ | ❌ |
| Audit log (`--log` JSONL) | ✅ | DIY |
| Runs the same verdict twice | ✅ deterministic mapping | Sampling variance |

An LLM judge gives you a sentence about your text. Sooth gives you a decision your code can branch on, and the evidence it branched on.

## Who it's for

Developers building systems that generate text from trusted material:

- **RAG pipelines** — retrieved the right document, still wrote the wrong number
- **AI agents** — before an agent's reply reaches a human
- **Support / ops copilots** — policy-backed answers, checked against the policy
- **Report & summary generation** — figures that must match the source
- **Compliance workflows** — evidence trail for every claim, not vibes

## Beyond English

The bundled Indonesian case proves the pipeline is not English-only: `sooth demo --case id` replays a recorded run against Indonesian market news, where three fabricated figures are caught. Non-English claim segmentation needs a whitespace-language sentence splitter (Indonesian, Malay, and most European languages are fine; Chinese and Japanese would need a different splitter — see [`src/sooth/claims.py`](https://github.com/naufalhilmiaji/sooth/blob/main/src/sooth/claims.py)).

## Known limits (alpha)

- Safeguards catch most drift and smuggling: claim numbers absent from the source demote `PASS` to `REVIEW`, and a detail-match gate flags altered hedges ("about 74%" → "over 74%"). Not perfect — read the `reason` column before trusting a verdict.
- Derived numbers (totals, values computed outside the source) look "missing" and land in `REVIEW`.
- A `PASS` or `FAIL` needs a cited span. If the contradicting sentence does not surface among the candidates, the verdict is `REVIEW` instead of a guess — conservative by design, at the cost of review load.
- Citations are line-level. A single line can hold several sentences, so `source:line` is a locator hint; the quoted snippet is the precise span.
- Sentence splitting is regex-based. Short multiword assertions are retained, while headings, questions and single-word nonnumeric fragments are reported as skipped. Compound assertions with common conjunctions are conservatively reviewed if the cited span does not contain the full statement verbatim. This can increase review load and does not guarantee complete clause coverage.
- Local safety budgets: up to 300 claims, 256,000 UTF-8 bytes of combined sources or draft, and 192,000 serialized bytes per judge request. These are local guards, not vendor context guarantees. Split large inputs. Numeric separator handling uses a heuristic; ambiguous units, decimal/grouping formats and version numbers still need review.
- Requires a TypeSafe API key for anything beyond `sooth demo`.

### Agent automation and privacy

JSON schema 1.1 retains the existing summary, verdicts and exit code, adding model,
execution status and coverage. A demo is a replay, not a live check; skipped coverage
is unknown for historical records. Exit 0 alone does not establish truth: inspect
skipped passages, UNCHECKABLE verdicts and coverage. On execution failure, exit 3;
do not reuse an old report. For file output, accept a report only when this invocation
completes with exit 0–2 and use a fresh destination.

Live verification sends source text, claims and selected evidence to TypeSafe.
Only use documents you have permission to transmit. Keep the API key in the
environment; never print it. Optional JSONL logging may contain sensitive content.
Judge probabilities are model outputs, not guaranteed per-claim correctness.
The historical calibration results predate the W1 changes; live recalibration is
required before making new accuracy claims.

## Development

```bash
git clone https://github.com/naufalhilmiaji/sooth && cd sooth
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

python3 tests/test_core.py     # pure checks, no network, under a second
pytest                         # same suite
bash tests/test_action.sh      # GitHub Action arg wiring + fail-on policy
ruff check src tests           # lint (CI gate)

export TYPESAFE_API_KEY=...    # only for the two live layers below
bash tests/smoke.sh                          # live end-to-end, both fixtures
PYTHONPATH=src python3 tests/calibrate.py    # live calibration, 30 labeled claims
```

Docs: [PRD](https://github.com/naufalhilmiaji/sooth/blob/main/docs/PRD.md) · [Design](https://github.com/naufalhilmiaji/sooth/blob/main/docs/DESIGN.md) · [Testing](https://github.com/naufalhilmiaji/sooth/blob/main/docs/TESTING.md) · [Changelog](https://github.com/naufalhilmiaji/sooth/blob/main/CHANGELOG.md)

## Roadmap

- **v0.4.0** — every verdict names its rule (`reason`); a `PASS`/`FAIL` must cite a span; idf-ranked evidence retrieval; sources framed as untrusted data
- **v0.3.0** shipped — `--format json`, `sooth demo --case`, Action `fail-on` + outputs
- **v0.2.3** shipped — GitHub Action: CI quality gate in one `uses:` line
- **v0.2.2** shipped — `sooth demo` (offline, no API key)
- **v0.2.1** shipped — source-span evidence, published on PyPI
- later — extraction benchmark on real drafts, pluggable backends (local models), hosted web app, review queues

## License

MIT © Naufal Hilmiaji. Powered by [TypeSafe](https://typesafe.ai) / Jev.

### Agent-managed judge transport (development)

For agents that own remote tool calls, the development branch provides
offline `sooth prepare` and `sooth finalize` commands. The existing standalone
CLI and TypeSafe SDK integration remain available. See the
[Agensi skill](integrations/agensi/SKILL.md) and
[handoff contract](integrations/agensi/CONTRACT.md). The authenticated Agensi
wire schema/model still requires live validation; these commands are not
available in the existing 0.4.0 release.
