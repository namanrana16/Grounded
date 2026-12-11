"""Optional TypeSafe Jev verifier for policy-grounded claims.

This module uses only the Python standard library and makes one batched request
when :func:`verify` is explicitly called.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .config import jev_key

_ENDPOINT = "https://api.typesafe.ai/v1/systemone"
_MODEL = "jev-1.14.0"
_TIMEOUT = 20


class JevResponseError(RuntimeError):
    """The service returned an unusable decision."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


def _choice(instructions: str, criteria: dict[str, str | None]) -> dict[str, Any]:
    return {"type": "choice", "instructions": instructions, "criteria": criteria}


def _request(policy: list[str], claims: list[str]) -> dict[str, Any]:
    state = (
        "Policy sentences (verbatim):\n"
        + "\n".join(f"Sentence {j}: {sentence}" for j, sentence in enumerate(policy))
        + "\n\nClaims to check:\n"
        + "\n".join(f"Claim {i}: {claim}" for i, claim in enumerate(claims))
    )
    questions: dict[str, Any] = {}
    verdicts = {
        "supported": "The policy explicitly supports the claim.",
        "contradicted": "The policy explicitly conflicts with the claim.",
        "unsupported": "The topic is relevant but the policy neither confirms nor contradicts this claim.",
        "off_topic": "The claim is unrelated to the policy's subject.",
    }
    for i in range(len(claims)):
        key = f"claim_{i}"
        questions[f"{key}_verdict"] = _choice(
            f"Classify Claim {i} from the supplied state against its policy sentences.", verdicts
        )
        evidence = {f"sentence_{j}": f"Policy sentence {j}" for j in range(len(policy))}
        evidence["none"] = "No sentence directly bears on the claim."
        questions[f"{key}_evidence"] = _choice(
            f"For Claim {i} in the supplied state, select the single strongest policy sentence by its sentence ID. Choose none if no sentence directly bears on it.",
            evidence,
        )
    return {"model": _MODEL, "state": state, "questions": questions}


def _validate_response(data: Any, claims: list[str], policy: list[str]) -> tuple[list[dict], dict]:
    # Give callers a single, safe error type for all remote schema failures.
    malformed = "Jev returned a malformed response"
    if not isinstance(data, dict) or not isinstance(data.get("model"), str):
        raise JevResponseError(malformed)
    answers = data.get("answers")
    usage = data.get("usage")
    if not isinstance(answers, dict) or not isinstance(usage, dict):
        raise JevResponseError(malformed)
    input_tokens = usage.get("input_tokens")
    if isinstance(input_tokens, bool) or not isinstance(input_tokens, int) or input_tokens < 0:
        raise JevResponseError(malformed)

    results = []
    for i in range(len(claims)):
        verdict_answer = answers.get(f"claim_{i}_verdict")
        evidence_answer = answers.get(f"claim_{i}_evidence")
        if not isinstance(verdict_answer, dict) or verdict_answer.get("type") != "choice":
            raise JevResponseError(malformed)
        verdict = verdict_answer.get("choice")
        confidence = verdict_answer.get("confidence")
        if not isinstance(verdict, str) or verdict not in {
            "supported",
            "contradicted",
            "unsupported",
            "off_topic",
        }:
            raise JevResponseError(malformed)
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not 0 <= confidence <= 1
        ):
            raise JevResponseError(malformed)
        if not isinstance(evidence_answer, dict) or evidence_answer.get("type") != "choice":
            raise JevResponseError(malformed)
        selected = evidence_answer.get("choice")
        if selected == "none":
            sentence = None
        elif isinstance(selected, str) and selected.startswith("sentence_"):
            try:
                index = int(selected.removeprefix("sentence_"))
            except ValueError as exc:
                raise JevResponseError(malformed) from exc
            if index < 0 or index >= len(policy):
                raise JevResponseError(malformed)
            sentence = policy[index]
        else:
            raise JevResponseError(malformed)
        if verdict in {"unsupported", "off_topic"}:
            sentence = None
        if verdict in {"supported", "contradicted"} and sentence is None:
            confidence = None  # The score belonged to the original choice.
            verdict = "unsupported"
        reasons = {
            "supported": "The selected policy sentence supports the claim.",
            "contradicted": "The selected policy sentence conflicts with the claim.",
            "unsupported": "The policy provides no direct evidence for the claim.",
            "off_topic": "The claim is unrelated to the policy's subject.",
        }
        results.append(
            {
                "claim": claims[i],
                "verdict": verdict,
                "evidence": sentence,
                "reason": reasons[verdict],
                "confidence": confidence,
            }
        )
    return results, {"model": data["model"], "input_tokens": input_tokens}


def verify(policy: list[str], claims: list[str]) -> tuple[list[dict], dict]:
    """Classify claims against verbatim policy sentences using Jev.

    All claim questions are sent in a single request. The API key is read from
    ``TYPESAFE_API_KEY`` only at invocation time and is never returned.
    """
    if not isinstance(policy, list) or any(not isinstance(s, str) for s in policy):
        raise ValueError("policy must be a list of sentences")
    if not isinstance(claims, list) or any(not isinstance(c, str) for c in claims):
        raise ValueError("claims must be a list of strings")
    if not claims:
        return [], {"model": _MODEL, "input_tokens": 0}
    if len(policy) > 254:
        raise ValueError("policy may contain at most 254 sentences")
    key = jev_key()
    if not key:
        raise RuntimeError("TYPESAFE_API_KEY is required to use Jev")
    body = json.dumps(_request(policy, claims)).encode("utf-8")
    request = Request(
        _ENDPOINT,
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with build_opener(_NoRedirect).open(request, timeout=_TIMEOUT) as response:
            if response.status != 200:
                raise RuntimeError("Jev request failed")
            payload = json.loads(response.read())
    except RuntimeError:
        raise
    except HTTPError as exc:
        raise RuntimeError(f"TypeSafe returned HTTP {exc.code}. Check the API key and limits.") from exc
    except (URLError, OSError, ValueError) as exc:
        raise RuntimeError("Jev request failed") from exc
    return _validate_response(payload, claims, policy)
