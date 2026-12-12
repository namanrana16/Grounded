"""Check explicit eligibility and deadlines within a single piece of evidence."""

import re

# Each group names a condition and common alternative expressions for it.
_QUALIFIERS = (
    ("membership", r"member(?:ship)?s?|subscribers?"),
    ("premium status", r"premium|pro tier"),
    ("new customers", r"new customers?|first[- ]time (?:customers?|buyers?)"),
    ("existing customers", r"existing customers?|returning customers?"),
    ("student status", r"students?|studying"),
    ("full-time employment", r"full[- ]time"),
    ("part-time employment", r"part[- ]time"),
    (
        "supervisor approval",
        r"supervisor(?:'s)? (?:agreement|approval)|(?:agreement|approval) (?:of|from) (?:your |the )?supervisor",
    ),
    ("employment", r"employees?|staff|workers?"),
    ("online purchases", r"online|via the website"),
    ("in-store purchases", r"in[- ]store|in person"),
    ("final sale", r"final[- ]sale"),
    ("unused condition", r"unused|not (?:been )?used|never (?:been )?used"),
    ("unopened condition", r"unopened|sealed|not opened"),
    ("proof of purchase", r"receipts?|proof of purchase"),
    ("availability", r"availability|(?:if|when) (?:[a-z]+ (?:is |are )?)?available"),
    ("verification", r"verified|verification|verify|verifying"),
)
NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fourteen": 14,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "sixty": 60,
    "ninety": 90,
}
_LOCATION = re.compile(
    r"\b(?:to|at|via) (?:the )?((?:[a-z-]+ ){0,3}(?:desk|counter|office|branch|depot|locker|drop-off point))\b"
)
_CLOCK = re.compile(r"\b(\d{1,2})(?::(\d\d))?\s*([ap])\.?m\b")
_TIME = re.compile(r"\b(\d+)[ -]+((?:(?:business|calendar) )?(?:minute|hour|day|week|month|year))s?\b")
_DATE = re.compile(
    r"\b(?:by|before|until|through|no later than) (?:the )?"
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{1,2}|\d{4}-\d\d-\d\d)\b"
)
_THRESHOLD = re.compile(
    r"\b(over|under|at least|at most|minimum|maximum|up to)\s+([$£€₹]?\d+(?:\.\d+)?)"
)


def measures(value: str) -> str:
    """Normalize equivalent limits for both the offline and citation checks."""
    value = value.casefold().replace("’", "'")
    value = re.sub(r"\bno later than\b", "by", value)
    value = re.sub(r"\bworking days?\b", "business days", value)
    value = re.sub(r"\b(?:the )?first year\b", "1 year", value)
    value = re.sub(r"\bhalf an hour\b", "30 minutes", value)
    value = re.sub(r"\b(capped at|a maximum of|no more than)\b", "up to", value)
    value = re.sub(r"\b(above|more than)\b", "over", value)
    value = re.sub(r"\b(below|less than)\b", "under", value)
    value = re.sub(r"\b(?:a|one) day\b", "1 day", value)
    value = re.sub(
        r"\b[a-z]+(?=[ -]+(?:to (?:[a-z]+|\d+) )?(?:(?:business |calendar |additional )?"
        r"(?:minutes?|hours?|days?|weeks?|months?|years?)|seats?|users?|items?|pets?|tickets?)\b)",
        lambda m: str(NUMBER_WORDS.get(m[0], m[0])),
        value,
    )
    value = re.sub(r"\b(\d+ (?:hours?|days?|weeks?)) or more\b", r"at least \1", value)

    def in_days(match):
        count = int(match[1])
        if match[2] == "hour" and count % 24:
            return match[0]
        days = count * 7 if match[2] == "week" else count // 24
        return f"{days} day"

    # Only exact multiples and single durations. Leave ranges and decimals alone.
    return re.sub(r"(?<!to )(?<![.\d])\b(\d{1,6})[ -](hour|week)s?\b", in_days, value)


def _audience(text):
    return {name for name, pattern in _QUALIFIERS if re.search(r"\b(?:" + pattern + r")\b", text)}


def omission(source: str, claim: str) -> str:
    """Return an explanation only for recognizable conditions the draft loses."""
    src, dst = measures(source), measures(claim)
    if src == dst:
        return ""
    # A statement about an exclusion is independent of the benefit's duration.
    parts = re.split(r",?\s+but\s+excludes?\s+", src, maxsplit=1)
    if len(parts) == 2 and re.search(r"\b(excluded|excludes?|not covered)\b", dst):
        src = parts[1]
    for location in _LOCATION.findall(src):
        if location not in dst:
            return f"The policy specifies the {location} as the required location."

    # A schedule outside the simple opening-hours grammar can still have
    # the same words and numbers with AM and PM attached to different times.
    def clocks(text):
        return [(int(h), int(m or 0), a) for h, m, a in _CLOCK.findall(text)]

    times, stated = clocks(src), clocks(dst)
    if times and stated and any(time not in times for time in stated):
        return "The stated time of day differs from the policy."
    # Clock times in opening hours are not eligibility deadlines.
    for hour, minute, period in re.findall(
        r"\b(?:by|before|until|no later than) " + _CLOCK.pattern, src
    ):
        time = (int(hour), int(minute or 0), period)
        if time not in stated:
            return "The draft omits or changes the required time of day."
    qualifiers = _audience(src)
    lost = qualifiers - _audience(dst)
    if lost:
        return "The draft omits a policy condition concerning " + min(lost) + "."
    for date in _DATE.findall(src):
        if date not in dst:
            return "The draft omits or changes the deadline of " + date.title() + "."
    if re.search(r"\b(?:after|from) delivery\b", src) and not re.search(
        r"\b(?:after|from|of) (?:the )?(?:delivery|arrival)\b", dst
    ):
        return "The draft omits the delivery date as the start of the window."
    for number, unit in _TIME.findall(src):
        if (number, unit) in _TIME.findall(dst):
            continue
        # A looser upper bound on processing time follows from a tighter one.
        # A longer eligibility window, on the other hand, expands an entitlement.
        if (
            "at most" in src
            and "at most" in dst
            and re.search(r"\b(?:takes?|processed|processing|delivered|delivery)\b", src)
            and not re.search(r"\b(return|cancel|request|claim|may|can|must)", src)
            and any(
                u == unit and len(n) < 10 and len(number) < 10 and int(n) >= int(number)
                for n, u in _TIME.findall(dst)
            )
        ):
            continue
        return f"The draft omits or changes the {number}-{unit} limit."
    for operator, amount in _THRESHOLD.findall(src):
        if amount[0] in "$£€₹" and (operator, amount) not in _THRESHOLD.findall(dst):
            return f"The draft omits or changes the purchase threshold of {operator} {amount}."
    if (
        not qualifiers
        and re.search(r"\b(if|unless|provided that|subject to)\b", src)
        and not re.search(r"\b(if|unless|when|with|provided|subject to|requires?|only)\b", dst)
    ):
        return "The draft omits a condition that limits when this policy applies."
    return ""
