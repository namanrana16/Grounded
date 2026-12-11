"""A conservative lexical baseline for short English policies."""

import re
from dataclasses import dataclass

_STOP = set(
    "a an the is are was were be been being have has had do does did to of for in on at by "  # noqa: SIM905
    "with from as that this these those it its and or but if when unless only can may will "
    "would should must not no never you your our we they their".split()
)
_ALIASES = {
    "refunded": "refund",
    "refunds": "refund",
    "refundable": "refund",
    "returns": "return",
    "returned": "return",
    "returning": "return",
    "fees": "fee",
    "charge": "fee",
    "charges": "fee",
    "cost": "fee",
    "costs": "fee",
    "ship": "shipping",
    "ships": "shipping",
    "shipped": "shipping",
    "postage": "shipping",
    "buyers": "customer",
    "buyer": "customer",
    "complimentary": "free",
    "guaranteed": "guarantee",
    "guarantees": "guarantee",
}
_NEG = {
    "not",
    "no",
    "never",
    "without",
    "cannot",
    "can't",
    "won't",
    "isn't",
    "aren't",
    "doesn't",
    "don't",
    "wasn't",
    "weren't",
}
_UNITS = {"day", "week", "month", "hour", "year", "minute", "percent"}
_CONDITION = re.compile(
    r"\b(if|when|unless|only|provided|over|above|under|below|within|after|before|except|"
    r"at least|at most|up to|subject to|for members|for orders)\b"
)
_TOKEN = re.compile(r"[$£€₹]?\d+(?:\.\d+)?%?|[a-z]+(?:'[a-z]+)?")
_CLAUSE = re.compile(
    r"\s+(?:and|but|yet|while)\s+(?=(?:(?:the|a|an|my|your|our|their) )?"
    r"(?:[\w$]+\s+){1,3}(?:is|are|was|were|takes?|costs?|ships?|arrives?|includes?|"
    r"offers?|lasts?|has|have|will|can|may|must|provides?|covers?|requires?)\b)",
    re.IGNORECASE,
)


def sentences(text: str) -> list[str]:
    """Keep exact source spans, even for a list with no terminal punctuation."""
    boundary = r"(?<!\b[aApP]\.[mM]\.)(?<=[.?!])\s+|(?<=[.?!][\"'”’)])\s+|[\r\n]+"
    return [part.strip() for part in re.split(boundary, text) if part.strip()]


def claims(text: str) -> list[str]:
    """Split clear independent clauses. Keep shared leading conditions together."""
    result = []
    for sentence in sentences(text):
        for part in sentence.split(";"):
            if re.match(r"\s*(if|unless|when|provided)\b", part, re.IGNORECASE):
                pieces = [part]
            else:
                pieces = _CLAUSE.split(part)
            for piece in pieces:
                piece = piece.strip().rstrip("., ") if len(pieces) > 1 else piece.strip()
                if piece:
                    result.append(piece)
    return result


@dataclass
class Features:
    terms: set[str]
    quantities: list[str]
    units: list[str]
    conditions: set[str]
    negative: bool
    tentative: bool


def _features(text: str) -> Features:
    text = text.lower().replace("’", "'")
    text = re.sub(r"\babove\b", "over", text)
    text = re.sub(r"\bbelow\b", "under", text)
    text = re.sub(r"\b(?:does not open|is not open)\b", "is closed", text)
    text = re.sub(r"\b(?:without|at no|no) (?:a |any )?(?:fee|charge|cost)\b", "free", text)
    words = _TOKEN.findall(text)
    terms, numbers, units = set(), [], []
    for word in words:
        if any(char.isdigit() for char in word):
            numbers.append(word)
        elif word not in _STOP | _NEG:
            term = _ALIASES.get(word, word)
            if term == word and word.endswith("s") and not word.endswith("ss") and len(word) > 3:
                term = word[:-1]
            if term in _UNITS:
                units.append(term)
            else:
                terms.add(term)
    tokens = set(words)
    return Features(
        terms,
        numbers,
        units,
        set(_CONDITION.findall(text)),
        bool(tokens & _NEG),
        bool(tokens & {"might", "may", "could", "possibly"})
        and not re.search(r"\bmay (return|cancel|request)\b", text),
    )


def classify(policy: list[str], claim: str) -> dict:
    """Choose one candidate clause by word overlap, then check its constraints."""

    def verdict(label, reason, evidence=None):
        return {"claim": claim, "verdict": label, "evidence": evidence, "reason": reason}

    c = _features(claim)
    best, source, p = (0, 0), None, None
    for sentence in policy:
        if sentence.casefold().rstrip(".") == claim.casefold().rstrip("."):
            return verdict("supported", "The policy states this directly.", sentence)
        # Compare polarity within the relevant clause, quote the original sentence.
        for clause in claims(sentence):
            other = _features(clause)
            shared = len(c.terms & other.terms)
            score = (shared, shared / max(1, len(c.terms | other.terms)))
            if score > best:
                best, source, p = score, sentence, other
    if p is None:
        return verdict("off_topic", "No matching policy topic was found.")

    if {"before", "after"} <= (p.conditions | c.conditions) and (
        p.terms - {"before", "after"} == c.terms - {"before", "after"} and p.conditions != c.conditions
    ):
        return verdict("contradicted", "The timing is reversed.", source)
    if (
        "free" in c.terms
        and "fee" in p.terms
        and c.terms - {"free"} <= p.terms
        and not p.negative
        and not c.negative
        and not p.conditions
        and any(re.fullmatch(r"[$£€₹]\d+(\.\d+)?", n) and float(n[1:]) > 0 for n in p.quantities)
    ):
        return verdict("contradicted", "The policy sets a fee for this service.", source)
    if not c.terms <= p.terms:
        return verdict(
            "unsupported", "The policy does not establish every detail in this claim.", source
        )
    restrictions = {
        "standard",
        "express",
        "domestic",
        "international",
        "eligible",
        "unused",
        "unopened",
        "selected",
        "premium",
        "member",
        "weekday",
        "weekend",
    }
    if p.conditions - c.conditions or (p.terms - c.terms) & restrictions:
        return verdict("unsupported", "The draft omits a condition in the policy.", source)
    if c.negative != p.negative:
        return verdict("contradicted", "The policy states the opposite.", source)
    if p.tentative and not c.tentative:
        return verdict("unsupported", "The policy describes a possibility, not a guarantee.", source)
    if c.quantities and p.quantities and c.quantities != p.quantities:
        return verdict("contradicted", "The stated amount or duration differs from the policy.", source)
    if c.units and p.units and c.units != p.units:
        return verdict("contradicted", "The time units differ from the policy.", source)
    if c.quantities != p.quantities or c.units != p.units or c.conditions != p.conditions:
        return verdict("unsupported", "The policy and claim differ in scope or quantity.", source)
    if ("business" in p.terms) != ("business" in c.terms) and "day" in c.units:
        return verdict("unsupported", "Business days and calendar days can differ.", source)
    return verdict("supported", "The wording and checked conditions match the policy.", source)
