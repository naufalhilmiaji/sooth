# Sooth agent handoff v1

This is Sooth's **local canonical contract**, not an asserted Agensi wire schema.
The public [TypeSafe listing](https://www.agensi.io/tools/typesafe) confirms
typed Jev questions over state, including noul and choice. Agensi owns the remote
tool transport and pricing. The authenticated tool ID, exact schemas, model
availability, result wrappers and limits still need live inspection. The direct
TypeSafe tool must not be confused with the OpenRouter Jev tool.

`prepare` generates a JSON object with contract_version "1", execution_status
"prepared", sources, draft, threshold, batches and a deterministic request_id.
Each batch contains id, model, state and questions. The local engine enforces
W1 input/request limits; the marketplace may have tighter limits. Do not split
or alter individual prepared batches. Use a smaller input and prepare again if
the tool cannot accommodate a batch.

`finalize` accepts a JSON response of this shape (synthetic illustration for one
claim; not an observed provider response; use the actual request_id):

```json
{
  "contract_version": "1",
  "request_id": "actual id from request.json",
  "batches": [
    {
      "id": "b1",
      "model": "jev-1.13.0",
      "answers": {
        "c1_checkable": {"noul": 0.98},
        "c1_details": {"noul": 0.95},
        "c1_verdict": {
          "choice": "supports",
          "probabilities": {"supports": 0.95, "contradicts": 0.02, "not_found": 0.03},
          "confidence": 0.94
        },
        "c1_evidence": {"choice": "s1"}
      }
    }
  ]
}
```

Optional batch usage has input_tokens and output_tokens (nonnegative integers
or null). Unknown usage is not pricing information. The agent must copy
reported values only. All batch and answer IDs must match exactly. An unknown
evidence candidate demotes a PASS/FAIL to REVIEW. Confidence is the lower of
the reported confidence and winning choice probability; no rescaling.
The result uses existing Sooth report schema 1.1 and exit codes 0/1/2/3.
The request hash detects accidental mismatch/corruption; it is not a
signature, proof of provenance, or security boundary against a compromised agent.
Use a trusted local filesystem and preserve real tool outputs.

## W2 acceptance gate

- Offline direct SDK and handoff share the same verification rules.
- No TypeSafe credential is needed for prepare/finalize.
- Agent owns discovery, consent, quoting, execution and normalization.
- Live authenticated proof is outstanding: inspect the exact direct tool,
  confirm model and full request schema, then capture a sanitized synthetic
  end-to-end response and actual cost after approval. Do not publish until
  compatibility is confirmed. If the pinned model is unavailable, calibration
  and explicit model migration approval are required.
- ZIP assembly, reproducible installation, listing and publication are later
  phases. This directory is intended as the future archive root.
