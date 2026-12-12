"""Small, deterministic helpers for recognizing modality in short claims."""

import re

_PATTERNS = (
    (
        "prohibition",
        r"\b(?:must\s+not|mustn't|cannot|can't|may\s+not|not\s+allowed\s+to|prohibited|forbidden)\b",
    ),
    ("optional", r"\b(?:optional|at\s+your\s+option|not\s+required)\b"),
    ("obligation", r"\b(?:must|have\s+to|has\s+to|needs?\s+to|required|mandatory|obligatory)\b"),
    ("guarantee", r"\b(?:guaranteed|guarantee|will\s+(?:receive|get|be|happen))\b"),
    ("possible", r"\b(?:might|could|possibly|perhaps|may\s+possibly)\b"),
    ("permission", r"\b(?:may|can|allowed\s+to|permitted\s+to)\b"),
)

_GENERIC_ACTIONS = {
    "be",
    "get",
    "give",
    "make",
    "obtain",
    "provide",
    "receive",
    "submit",
    "request",
}
_IGNORED = set(
    "a an the you your i we they he she it is are was were be to of for on in by with from "  # noqa: SIM905
    "this that must may might could can will shall should not no optional required mandatory "
    "guaranteed guarantee allowed permitted possibly perhaps have has need at option".split()
)


def modality(text: str) -> str:
    """Return the strongest explicit modal category found in *text*, or empty."""
    normalized = text.lower().replace("’", "'")
    for label, pattern in _PATTERNS:
        if re.search(pattern, normalized):
            return label
    return ""


def topic(text: str) -> set[str]:
    """Return simple topic words with modal and generic framing removed."""
    # A modal separates the actor from the action. Keep the subject for
    # descriptions such as "Identification is required".
    text = text.casefold()
    action = re.split(
        r"\b(?:must|may|can|cannot|could|might|(?:allowed|required|permitted|have|has|needs?) to)\s+",
        text,
        maxsplit=1,
    )
    words = re.findall(r"[a-z]+", action[-1])
    words = [word for word in words if word not in _IGNORED]
    if not words:
        return set()

    # Commands often name the action first; required/optional descriptions often
    # name its object instead. Treat generic transfer verbs as framing.
    if words[0] in _GENERIC_ACTIONS and len(words) > 1:
        words = words[1:]
    elif words[0] == "cancellation":
        words[0] = "cancel"
    # The leading action is the topic for an action sentence; trailing objects
    # such as "your booking" are context rather than a second topic.
    return {words[0]}


def conflict(source: str, claim: str) -> str:
    """Classify a modal source/claim mismatch for a caller-matched topic."""
    source_mode = modality(source)
    claim_mode = modality(claim)
    if source_mode in {"permission", "possible"} and claim_mode in {"obligation", "guarantee"}:
        return "unsupported"
    if {source_mode, claim_mode} == {"permission", "prohibition"}:
        return "contradicted"
    if {source_mode, claim_mode} == {"obligation", "prohibition"}:
        return "contradicted"
    if {source_mode, claim_mode} == {"optional", "obligation"}:
        return "contradicted"
    return ""
