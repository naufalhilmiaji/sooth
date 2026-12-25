"""Direct SDK transport; no verdict rules and no dependency on Agensi."""

import json
import os

from sooth.verify import MODEL, VerifyError


def direct_judge(batches: list[dict]) -> list[dict]:
    """Normalize the SDK's typed answers into the local response contract."""
    if not os.environ.get("TYPESAFE_API_KEY"):
        raise VerifyError("TYPESAFE_API_KEY not set (get a key at console.typesafe.ai)")
    try:
        from typesafe_sdk import TypeSafeClient
    except ImportError as e:
        raise VerifyError("typesafe-sdk not installed (pip install typesafe-sdk)") from e
    responses = []
    last_size = 0
    try:
        with TypeSafeClient(model=MODEL) as client:
            for batch in batches:
                state, questions = batch["state"], batch["questions"]
                last_size = len(json.dumps(state).encode()) + len(json.dumps(questions).encode())
                resp = client.system_one(state=state, questions=questions)
                answers = {}
                for key, question in questions.items():
                    if question["type"] == "noul":
                        answers[key] = {"noul": resp.nouls[key].noul}
                    else:
                        answer = resp.choices[key]
                        answers[key] = {"choice": answer.choice}
                        if key.endswith("_verdict"):
                            answers[key].update(probabilities=answer.probabilities,
                                                confidence=answer.confidence)
                responses.append({"id": batch["id"], "model": resp.model, "answers": answers,
                                  "usage": {k: getattr(resp.usage, k) for k in
                                            ("input_tokens", "output_tokens")} if resp.usage else {}})
                if resp.model != MODEL:
                    raise VerifyError("judge model mismatch; recalibration required")
    except VerifyError:
        raise
    except Exception as e:
        raise VerifyError(
            f"Jev call failed ({type(e).__name__}; last request ~{last_size // 4} tokens; "
            "split long sources or shorten the draft)"
        ) from e
    return responses
