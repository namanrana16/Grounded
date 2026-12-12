"""A conservative lexical baseline for short English policies."""

import re
from dataclasses import dataclass

from .hours import opening_hours
from .limits import measures, omission
from .modality import conflict, modality, topic
from .roles import relation
from .split import claims, sentences

__all__ = ["claims", "classify", "review_jev", "sentences"]

_STOP = set(
    "a an the is are was were be been being have has had do does did to of for in on at by "  # noqa: SIM905
    "with from as that this these those it its and or but if when unless only can may will "
    "would should must not no never you your our we they their".split()
)
_ALIASES = {
    "gets": "receive",
    "get": "receive",
    "working": "work",
    "passes": "pass",
    "arriving": "arrive",
    "staff": "employee",
    "id": "identification",
    "tutoring": "tutor",
    "included": "include",
    "begins": "start",
    "covered": "cover",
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


@dataclass
class Features:
    terms: set[str]
    quantities: list[str]
    units: list[str]
    conditions: set[str]
    negative: bool
    tentative: bool


# Phrase-level aliases are applied only to matching features. Evidence and
# the checks for direction, modality and eligibility still use the original.
_PHRASES = (
    (r"(?:does not open|is not open)", "is closed"),
    (r"(?:without|at no|no) (?:a |any )?(?:fee|charge|cost)", "free"),
    (r"one[- ]half off", "50% discount"),
    (r"one[- ]quarter off", "25% discount"),
    (r"one[- ]fifth off", "20% discount"),
    (r"(\d+%) off", r"\1 discount"),
    (r"current(?= (?:\w+ )?(?:id|identification)\b)", "valid"),
    (r"who (?:shows?|presents?) (?=(?:a )?(?:valid )?(?:\w+ )?(?:id|identification)\b)", "with "),
    (r"who arrive", "arrive"),
    (r"subject to ((?:\w+ )?)availability", r"if \1available"),
    (r"if (\w+) (?:is|are) available", r"if \1 available"),
    (r"in advance", "ahead"),
    (r"needs? to", "must"),
    (r"(?:while )?inside", "in"),
    (r"display(?= (?:their |your |an? )?(?:identification|id) badges?\b)", "wear"),
    (r"(?:work|working) from home", "work remotely"),
    (r"supervisor(?:'s)? (?:agreement|approval)", "supervisor approval"),
    (r"bring ((?:an? |the |your )?[\w-]+) back", r"return \1"),
    (r"returns? (?:are|is) accepted", "return"),
    (r"final[- ]sale purchases?", "final sale item"),
    (r"returnable", "return"),
    (r"(?:that )?has not been used", "unused"),
    (r"when it is sent back", "returned"),
    (r"refund is available for", "refund for"),
    (r"eligible for a refund when returned", "returned for refund"),
    (r"by(?= \d+ (?:calendar |business )?days? from delivery)", "within"),
    (r"from delivery", "after delivery"),
    (r"if (?:the )?items? (?:is|are) (unused|unopened)", r"item \1"),
    (r"receipt is included", "receipt"),
    (r"(plans?|packages?|subscriptions?) (?:has|have)", r"\1 includes"),
    (r"(?:(?:get|obtain) (?:your |the )?)?(\w+)'s approval", r"\1 approval"),
    (r"must approve", "approval"),
    (r"placing (?:an? |the )?", "placed "),
    (r"pays? ((?:the )?[\w-]+) back", r"reimburse \1"),
    (r"to avoid (?:a )?(?:cancellation )?(?:fee|charge)", "free"),
    (r"cancell?ed", "cancel"),
    (r"send in", "submit"),
    (r"submitted", "submit"),
    (r"caused by", "from"),
    (r"excluded", "not covered"),
    (r"(\w+) is one of the languages supported by (.+)", r"\2 is available in \1"),
)


def _features(text: str) -> Features:
    text = measures(text)
    for pattern, alias in _PHRASES:
        text = re.sub(r"\b" + pattern + r"\b", alias, text)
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


def _evidence_clauses(sentence):
    for clause in claims(sentence):
        # Exclusions have their own polarity and do not inherit the
        # duration of the positive benefit. Keep the full sentence to cite.
        parts = re.split(r",?\s+but\s+excludes?\s+", clause, maxsplit=1, flags=re.IGNORECASE)
        yield parts[0]
        if len(parts) == 2:
            yield "does not cover " + parts[1]


def _select(policy, claim, c, citation=None):
    """Rank matching clauses. A direct denial outweighs a reversed payment."""
    roles, subject = relation(claim), topic(claim)
    claim_mode = modality(claim)
    best = None
    for sentence in policy:
        for clause in _evidence_clauses(sentence):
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

    schedule = opening_hours(clause, claim)
    if schedule:
        reason = {
            "supported": "These opening days and any stated hours match the policy.",
            "unsupported": "The policy does not establish the full opening schedule.",
            "contradicted": "The opening schedule conflicts with the policy.",
        }
        return verdict(schedule, reason[schedule], source)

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
    # At the inclusive endpoint of a lateness allowance the same permission
    # still holds. Do not apply this to maximum fees or processing estimates.
    if (
        "late" in p.terms & c.terms
        and p.quantities == c.quantities
        and p.units == c.units
        and modality(clause) == modality(claim) == "permission"
        and "up to" not in c.conditions
    ):
        p.conditions.discard("up to")
    if not c.terms <= p.terms:
        return verdict(
            "unsupported", "The policy does not establish every detail in this claim.", source
        )
    restrictions = {
        "approval",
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
    # A looser processing-time bound follows from a tighter one. Do
    # not extend eligibility windows or change other numbers this way.
    if (
        c.quantities
        and p.quantities
        and c.quantities != p.quantities
        and not (
            p.conditions == c.conditions == {"at most"}
            and c.terms == p.terms
            and len(p.units) == len(p.quantities) == len(c.quantities) == 1
            and not p.negative
            and not omission(clause, claim)
        )
    ):
        return verdict("contradicted", "The stated amount or duration differs from the policy.", source)
    if c.units and p.units and c.units != p.units:
        return verdict("contradicted", "The time units differ from the policy.", source)
    if bool(c.quantities) != bool(p.quantities) or c.units != p.units or c.conditions != p.conditions:
        return verdict("unsupported", "The policy and claim differ in scope or quantity.", source)
    if ("business" in p.terms) != ("business" in c.terms) and "day" in c.units:
        return verdict("unsupported", "Business days and calendar days can differ.", source)
    reason = omission(clause, claim)
    if reason:
        return verdict("unsupported", reason, source)
    return verdict("supported", "The wording and checked conditions match the policy.", source)
