"""Compare simple opening schedules for the same place."""

import re

from .limits import NUMBER_WORDS

_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_DAY = "(?:" + "|".join(_DAYS) + ")s?"
_SPAN = rf"(?P<days>weekdays|weekends|{_DAY}(?: (?:through|to|-) {_DAY})?)"
_CLOCK = r"(\d{1,2}|[a-z]+)(?::([0-5]\d))? *([ap]m)?"
_RANGE = rf"(?:from )?(?P<start>{_CLOCK}) (?:to|until|-) (?P<end>{_CLOCK})"


def _days(span):
    if span == "weekdays":
        return set(_DAYS[:5])
    if span == "weekends":
        return set(_DAYS[5:])
    days = span.split()
    first = _DAYS.index(days[0].removesuffix("s"))
    last = _DAYS.index(days[-1].removesuffix("s"))
    return set(_DAYS[first : last + 1])


def _time(text):
    word, minute, period = re.fullmatch(_CLOCK, text).groups()
    hour = int(word) if word.isdigit() else NUMBER_WORDS.get(word, 0)
    if not 1 <= hour <= 12:
        return None
    return (hour % 12) * 60 + int(minute or 0), period


def _schedule(text):
    subject, _, body = " ".join(text.casefold().split()).partition(" is open ")
    if not subject or not body:
        return None
    body = body.rstrip(".").replace("a.m", "am").replace("p.m", "pm").replace("m. ", "m ")
    match = re.fullmatch(rf"(?:on )?{_SPAN}(?:,? {_RANGE})?", body) or re.fullmatch(
        rf"{_RANGE} (?:on )?{_SPAN}", body
    )
    if not match or not (days := _days(match["days"])):
        return None
    if not match["start"]:
        return subject, days, None
    start, end = _time(match["start"]), _time(match["end"])
    if not start or not end:
        return None
    if start[1] and end[1] and (start[1], start[0]) >= (end[1], end[0]):
        return None
    return subject, days, (start, end)


def opening_hours(source: str, claim: str) -> str | None:
    """Day summaries need no hours. A draft cannot add a missing time of day."""
    policy, draft = _schedule(source), _schedule(claim)
    if not policy or not draft or policy[0] != draft[0]:
        return None
    _, source_days, source_times = policy
    _, claim_days, claim_times = draft
    if not claim_days <= source_days:
        return "unsupported" if claim_days & source_days else "contradicted"
    if not claim_times:
        return "supported"
    if not source_times:
        return "unsupported"
    for (time, period), (claimed, suffix) in zip(source_times, claim_times):
        if suffix and not period:
            return "unsupported"
        if time != claimed or (suffix and suffix != period):
            return "contradicted"
    return "supported"
