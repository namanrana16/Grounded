"""Grounded: check a draft against a short English policy."""

from . import rules


def check(reference: str, answer: str, required=(), engine="offline") -> dict:
    """Review individual claims. Only verified claims can cover required facts."""
    if engine not in ("offline", "jev"):
        raise ValueError("Choose offline or jev.")
    if not isinstance(required, (list, tuple)) or not all(isinstance(f, str) for f in required):
        raise ValueError("Required facts must be a list of sentences.")
    if not isinstance(reference, str) or not isinstance(answer, str):
        raise TypeError("The policy and answer must be text.")
    policy = rules.sentences(reference)
    parts = rules.claims(answer)
    if not policy or not parts or not all(any(c.isalnum() for c in s) for s in (reference, answer)):
        raise ValueError("Enter both a policy and a draft answer.")
    if len(parts) > 100 or len(policy) > 250 or len(required) > 100:
        raise ValueError("Use at most 250 policy sentences, 100 claims and 100 required facts.")
    if engine == "jev":
        from .jev import verify

        decisions, usage = verify(policy, parts)
        results = [rules.review_jev(policy, row) for row in decisions]
    else:
        results = [rules.classify(policy, part) for part in parts]
        usage = {}

    supported = [row["claim"] for row in results if row["verdict"] == "supported"]
    # Reverse the direction: does the verified answer establish each required fact?
    facts = dict.fromkeys(f.strip() for f in required if f.strip())

    def covered(fact):
        parts = rules.claims(fact)
        return bool(parts) and all(
            rules.classify(supported, part)["verdict"] == "supported" for part in parts
        )

    missing = [fact for fact in facts if not covered(fact)]
    return {
        "engine": engine,
        "claims": results,
        "missing": missing,
        "usage": usage,
        "ready": bool(results) and len(supported) == len(parts) and not missing,
    }
