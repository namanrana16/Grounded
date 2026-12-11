"""A conservative lexical baseline for short English policies."""

import re
from dataclasses import dataclass

from .limits import omission
from .modality import conflict, modality, topic
from .roles import relation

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
    r"\b(if|when|unless|only|provided|over|above|under|below|within|until|after|before|except|"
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


def _select(policy, claim, c, citation=None):
    """Rank matching clauses. A direct denial outweighs a reversed payment."""
    roles, subject = relation(claim), topic(claim)
    claim_mode = modality(claim)
    best = None
    for sentence in policy:
        for clause in claims(sentence):
            other = _features(clause)
            shared = len(c.terms & other.terms)
            participants = relation(clause) if roles else None
            same = bool(roles and roles == participants)
            explicit = (
                claim_mode == "obligation"
                and modality(clause) == "optional"
                and subject
                and subject == topic(clause)
            )
            exact = clause.casefold().rstrip(".") == claim.casefold().rstrip(".")
            if not (shared or same or explicit or exact or sentence == citation):
                continue
            # Prefer the model's own citation except for a directly applicable rule.
            score = (
                exact,
                same,
                bool(explicit),
                sentence == citation,
                shared,
                shared / max(1, len(c.terms | other.terms)),
                clause,
                sentence,
            )
            if best is None or score > best[0]:
                best = (score, sentence, clause, other)
    return best[1:] if best else (None, None, None)


def _guard(clause, claim, p, c):
    """Specific reasons to block approval, regardless of the engine."""
    source_roles, draft_roles = relation(clause), relation(claim)
    if source_roles and draft_roles:
        if source_roles == draft_roles and p.negative != c.negative:
            return "contradicted", "The policy explicitly states the opposite for these parties."
        if source_roles != draft_roles and source_roles[1] == draft_roles[1]:
            return "unsupported", "The draft changes who performs the action or who receives it."
    if topic(clause) & topic(claim) or c.terms <= p.terms:
        mismatch = conflict(clause, claim)
        if mismatch == "contradicted":
            return mismatch, "The policy explicitly gives the opposite instruction."
        if mismatch:
            return mismatch, "The draft turns permission or possibility into a requirement or guarantee."
    return None


def review_jev(policy: list[str], row: dict) -> dict:
    """Retain semantic judgements unless a specific policy constraint is violated."""
    if row["verdict"] not in ("supported", "contradicted"):
        return row
    claim = row["claim"]
    c = _features(claim)
    source, clause, p = _select(policy, claim, c, row["evidence"])
    if not source:
        return dict(row, verdict="unsupported", reason="No matching evidence.", confidence=None)
    blocked = _guard(clause, claim, p, c)
    if row["verdict"] == "contradicted" and not blocked:
        return row
    if not blocked:
        reason = omission(clause, claim)
        if not reason:
            return row if source == row["evidence"] else dict(row, evidence=source, confidence=None)
        blocked = "unsupported", reason
    label, reason = blocked
    if row["verdict"] == label and row["evidence"] == source:
        return row
    return dict(row, verdict=label, reason=reason, evidence=source, confidence=None)


def classify(policy: list[str], claim: str) -> dict:
    """Choose the most relevant policy clause, then check its constraints."""

    def verdict(label, reason, evidence=None):
        return {"claim": claim, "verdict": label, "evidence": evidence, "reason": reason}

    c = _features(claim)
    source, clause, p = _select(policy, claim, c)
    if p is None:
        return verdict("off_topic", "No matching policy topic was found.")
    if clause.casefold().rstrip(".") == claim.casefold().rstrip("."):
        return verdict("supported", "The policy states this directly.", source)
    blocked = _guard(clause, claim, p, c)
    if blocked:
        return verdict(*blocked, source)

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
    if relation(claim) and relation(claim) == relation(clause):
        # Keep extra qualifiers and amounts while normalizing the active/passive verb.
        verbs = {"pay", "paid", "refund", "fee", "charged", "reimburse", "reimbursed"}
        c.terms -= verbs
        p.terms -= verbs
    if modality(claim) == modality(clause) == "permission":
        c.terms -= {"allowed", "permitted"}
        p.terms -= {"allowed", "permitted"}
    if modality(claim) == modality(clause) == "obligation":
        c.terms -= {"provide", "required", "mandatory"}
        p.terms -= {"provide", "required", "mandatory"}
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
    if p.tentative and not c.tentative and modality(claim) != "permission":
        return verdict("unsupported", "The policy describes a possibility, not a guarantee.", source)
    if c.quantities and p.quantities and c.quantities != p.quantities:
        return verdict("contradicted", "The stated amount or duration differs from the policy.", source)
    if c.units and p.units and c.units != p.units:
        return verdict("contradicted", "The time units differ from the policy.", source)
    if c.quantities != p.quantities or c.units != p.units or c.conditions != p.conditions:
        return verdict("unsupported", "The policy and claim differ in scope or quantity.", source)
    if ("business" in p.terms) != ("business" in c.terms) and "day" in c.units:
        return verdict("unsupported", "Business days and calendar days can differ.", source)
    reason = omission(clause, claim)
    if reason:
        return verdict("unsupported", reason, source)
    return verdict("supported", "The wording and checked conditions match the policy.", source)
