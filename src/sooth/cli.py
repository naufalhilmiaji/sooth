"""CLI: sooth. File I/O, exit codes, --log writer."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from sooth import __version__
from sooth.claims import dropped_sentences, split_claims
from sooth.report import (
    exit_code,
    log_record,
    render_json,
    render_markdown,
    render_plain,
    verdicts_from_record,
)
from sooth.verify import (
    DEFAULT_THRESHOLD,
    MAX_SOURCE_BYTES,
    VerifyError,
    validate_threshold,
    verify_claims,
)

# Bundled recorded runs for `sooth demo` — no API key needed. Keys are --case values.
DEMO_CASES = {
    "en": ("demo-en.json", "release notes vs an AI summary — three numbers quietly wrong"),
    "id": ("demo-id.json", "Indonesian market news vs an AI summary"),
}
DEFAULT_CASE = "en"

RENDERERS = {"md": render_markdown, "plain": render_plain, "json": render_json}


class UsageParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(3, f"error: {message}\n")


def read_text(path: str) -> str:
    with Path(path).open("rb") as fh:
        raw = fh.read(MAX_SOURCE_BYTES + 1)
    if len(raw) > MAX_SOURCE_BYTES:
        raise VerifyError("input exceeds local safety budget")
    return raw.decode("utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = UsageParser(
        prog="sooth",
        description="Verify AI-generated text against source material. "
                    "Each claim gets PASS / FAIL / REVIEW with judge probabilities.",
    )
    p.add_argument("command", nargs="?", choices=["demo"],
                   help="replay a bundled recorded run (no API key needed)")
    p.add_argument("--case", choices=sorted(DEMO_CASES), default=DEFAULT_CASE,
                   help="which demo fixture to replay: "
                        + ", ".join(f"{k} ({v[1]})" for k, v in sorted(DEMO_CASES.items())))
    p.add_argument("--version", action="version", version=f"sooth {__version__}")
    p.add_argument("--source", action="append", metavar="FILE",
                   help="ground-truth source file (repeatable)")
    p.add_argument("--text", metavar="FILE", help="AI-generated draft to check")
    p.add_argument("--confidence", type=float, default=DEFAULT_THRESHOLD, metavar="T",
                   help=f"REVIEW below this confidence (default {DEFAULT_THRESHOLD})")
    p.add_argument("--format", choices=sorted(RENDERERS), default="md",
                   help="report format: md (default), plain for logs, json for machines")
    p.add_argument("-o", "--output", metavar="FILE", help="write report to file instead of stdout")
    p.add_argument("--log", metavar="FILE", help="append full judgment trace as one JSONL line")
    return p.parse_args(argv)


def run_demo(case: str, fmt: str) -> int:
    """Replay a bundled judgment trace through the real report code. No network."""
    filename, blurb = DEMO_CASES[case]
    record = json.loads(Path(__file__).with_name(filename).read_text(encoding="utf-8"))
    print(
        f"demo[{case}]: replaying a recorded run — {blurb}\n"
        f"  {record['draft']} vs {', '.join(record['sources'])} (model {record['model']})",
        file=sys.stderr,
    )
    verdicts = verdicts_from_record(record)
    if fmt == "json":
        print(render_json(verdicts, record["threshold"], model=record["model"],
                          replay=True), end="")
    else:
        print(RENDERERS[fmt](verdicts, threshold=record["threshold"]), end="")
    return exit_code(verdicts)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        validate_threshold(args.confidence)
    except VerifyError as e:
        print(f"error: {e}", file=sys.stderr)
        return 3
    if args.command == "demo":
        return run_demo(args.case, args.format)
    if not args.source or not args.text:
        print("error: --source and --text are required (or try: sooth demo)", file=sys.stderr)
        return 3
    try:
        inputs = {Path(path).resolve() for path in [*args.source, args.text]}
        outputs = [Path(path).resolve() for path in (args.output, args.log) if path]
        if inputs.intersection(outputs) or len(set(outputs)) != len(outputs):
            raise VerifyError("output/log must not overwrite input or each other")
        sources = []
        total = 0
        for path in args.source:
            source = read_text(path)
            total += len(source.encode("utf-8"))
            if total > MAX_SOURCE_BYTES:
                raise VerifyError("combined source input exceeds local safety budget")
            sources.append((path, source))
        draft = read_text(args.text)
    except (OSError, UnicodeError, VerifyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 3
    if not draft.strip():
        print("error: empty draft", file=sys.stderr)
        return 3
    if any(not text.strip() for _, text in sources):
        print("error: empty source file", file=sys.stderr)
        return 3

    claims = split_claims(draft)
    if not claims:
        print("error: no claims found in draft", file=sys.stderr)
        return 3
    skipped = dropped_sentences(draft)
    if skipped:
        # Never let a sentence vanish without a word about it.
        print(f"note: {len(skipped)} sentence(s) skipped as non-claims "
              "(headings, questions, or single-word fragments)", file=sys.stderr)

    try:
        result = verify_claims(claims, sources, threshold=args.confidence)
    except VerifyError as e:
        print(f"error: {e}", file=sys.stderr)
        return 3

    try:
        if args.format == "json":
            report = render_json(result.verdicts, args.confidence, model=result.model,
                                 skipped=skipped)
        else:
            report = RENDERERS[args.format](result.verdicts, threshold=args.confidence)
        # Emit stdout last, so an output/log failure cannot look like a complete JSON run.
        if args.log:
            record = log_record(result, threshold=args.confidence,
                                sources=[path for path, _ in sources], draft=args.text)
            record["ts"] = datetime.now(UTC).isoformat(timespec="seconds")
            with Path(args.log).open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, allow_nan=False) + "\n")
        if args.output:
            Path(args.output).write_text(report, encoding="utf-8")
        else:
            print(report, end="")
    except (OSError, UnicodeError, ValueError) as e:
        print(f"error: report/log write failed ({type(e).__name__})", file=sys.stderr)
        return 3

    return exit_code(result.verdicts)


if __name__ == "__main__":
    raise SystemExit(main())
