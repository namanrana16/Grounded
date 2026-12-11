"""Conservative extraction of simple payment relations from English text."""

import re

# Look next to a directional verb so new participant names work without a roster.
# Exclude auxiliaries and determiners that would turn a noun into a verb.
_NP = (
    r"(?:(?:the|a|an|our|your|their|this|these)\s+)?"
    r"(?!(?:is|was|are|were|be|by|to|for|in|the|a|an|of|and|not|never|may|can|will|must)\b)"
    r"(customer service|[a-z]+(?:-[a-z]+)?)"
)
_AMOUNT = r"(?:[$£€₹]?\d+(?:[.,]\d+)?\s+)?"
_ACTIVE = re.compile(
    rf"\b{_NP}\s+(?:(?:may|might|will|can|could|would|should|must)\s+)?"
    rf"(?:(?:never|not)\s+|cannot\s+|does\s+not\s+|did\s+not\s+)?"
    rf"(pay|pays|paid|paying|refund|refunds|refunded|refunding|charge|charges|charged|charging|"
    rf"reimburse|reimburses|reimbursed|reimbursing)\s+{_AMOUNT}(?:to\s+)?{_NP}\b",
    re.IGNORECASE,
)
_PASSIVE = re.compile(
    rf"\b{_NP}\s+(?:(?:is|are|was|were|be|been|being)\s+|"
    rf"(?:may|might|will|can|could|would|should|must)\s+be\s+)"
    rf"(?:(?:never|not)\s+)?(paid|refunded|charged|reimbursed)"
    rf"\s+{_AMOUNT}by\s+{_NP}\b",
    re.IGNORECASE,
)


def _canonical_role(value: str) -> str:
    value = value.lower()
    if value in {"buyer", "buyers"}:
        return "customer"
    if value == "them":
        return "they"
    if value == "us":
        return "we"
    if value == "businesses":
        return "business"
    if value.endswith("ies"):
        return value[:-3] + "y"
    if value.endswith("s") and not value.endswith("ss"):
        return value[:-1]
    return value


def _canonical_verb(value: str) -> str:
    if value in {"pay", "paid", "pays", "paying"}:
        return "pay"
    if value.startswith("refund"):
        return "refund"
    if value.startswith("charg"):
        return "charge"
    return "reimburse"


def relation(text: str) -> tuple[str, str, str] | None:
    """Return one (actor, verb, recipient) tuple, or None when unclear."""
    text = text.casefold()
    matches = []
    for pattern, passive in ((_ACTIVE, False), (_PASSIVE, True)):
        for match in pattern.finditer(text):
            first, verb, second = match.groups()
            actor, recipient = (second, first) if passive else (first, second)
            matches.append(
                (
                    match.start(),
                    (_canonical_role(actor), _canonical_verb(verb), _canonical_role(recipient)),
                )
            )
    return min(matches, key=lambda item: item[0])[1] if matches else None
