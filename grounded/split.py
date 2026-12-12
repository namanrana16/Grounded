"""Sentence and claim splitting for short English policy text."""

import re

_CLAUSE = re.compile(
    r"\s+(?:and|but|yet|while)\s+(?=(?:(?:the|a|an|my|your|our|their) )?"
    r"(?:[\w$]+\s+){1,3}(?:is|are|was|were|takes?|costs?|ships?|arrives?|opens?|closes?|includes?|"
    r"offers?|lasts?|has|have|will|can|may|must|provides?|covers?|requires?|stacks?|expires?|ends?)\b)",
    re.IGNORECASE,
)

# These finite predicates can begin a coordinated clause with an omitted
# subject. A second noun phrase after ``and`` is deliberately not enough to
# trigger a split; ordinary lists stay together.
_INHERITED = re.compile(
    r"\s+and\s+(?=(?:pays|costs|ships|arrives|includes|offers|lasts|"
    r"has|provides|covers|requires|takes)\b)",
    re.IGNORECASE,
)
_QUANTITY = re.compile(
    r"^(.*?\b(?:includes?|offers?|provides?|covers?|requires?)\s+)"
    r"([$£€₹]?\d[\d.,]*\s+[^,;]+?)\s+and\s+([$£€₹]?\d.+)$",
    re.IGNORECASE,
)
_SHARED_CONDITION = re.compile(
    r"\b(?:if|when|unless|only|provided|for|by|between|over|above|under|below|within|until|after|before|"
    r"except|at least|at most|up to|subject to)\b",
    re.IGNORECASE,
)
_SUBJECT = re.compile(
    r"^\s*([^,;]+?)\s+(?=(?:is|are|was|were|has|have|may|can|must|will|"
    r"takes?|lasts?|costs?|ships?|arrives?|includes?|offers?|provides?|covers?|requires?)\b)",
    re.IGNORECASE,
)


def sentences(text: str) -> list[str]:
    """Keep exact source spans, even for a list with no terminal punctuation."""
    boundary = r"(?<!\b[aApP]\.[mM]\.)(?<=[.?!])\s+|(?<=[.?!][\"'\u201d\u2019)])\s+|[\r\n]+"
    return [part.strip() for part in re.split(boundary, text) if part.strip()]


def _split_inherited(part: str) -> list[str]:
    """Split a clear coordinated predicate and repeat a simple subject."""
    match = _SUBJECT.match(part)
    if not match:
        return [part]
    subject = match.group(1).strip()
    if _SHARED_CONDITION.search(part) or re.search(r"\b(?:no|not|never|cannot)\b", part, re.IGNORECASE):
        return [part]
    quantity = _QUANTITY.match(part)
    if quantity:
        prefix, first, second = quantity.groups()
        return [prefix + first, prefix + second]
    pieces = _INHERITED.split(part)
    if len(pieces) == 1:
        return [part]
    return [pieces[0], *(subject + " " + piece.strip() for piece in pieces[1:])]


def claims(text: str) -> list[str]:
    """Split clear independent clauses while retaining lists and conditions."""
    result = []
    for sentence in sentences(text):
        for part in sentence.split(";"):
            # A second predicate inside an eligibility test still belongs
            # to that test. Keep the full condition with its benefit.
            if re.search(r"\b(if|when|unless|provided|subject to)\b", part, re.IGNORECASE):
                pieces = [part]
            else:
                pieces = [piece for clause in _CLAUSE.split(part) for piece in _split_inherited(clause)]
            for piece in pieces:
                piece = piece.strip().rstrip("., ") if len(pieces) > 1 else piece.strip()
                if piece:
                    result.append(piece)
    return result
