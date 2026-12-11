"""All policies, customers and drafts are fictional."""

RETURNS = "Returns are accepted within 30 days. Refunds take 5 business days. A receipt is required."

EXAMPLES = [
    {
        "name": "Mixed · Returns and refunds",
        "reference": RETURNS,
        "answer": "Returns are accepted within 30 days. Refunds take 10 business days. "
        "Return shipping is free.",
        "required": ["A receipt is required."],
    },
    {
        "name": "Supported · Store pickup",
        "reference": "Store pickup is free. Orders are held for 7 days.",
        "answer": "Store pickup is free and orders are held for 7 days.",
        "required": ["Orders are held for 7 days."],
    },
    {
        "name": "Unsupported · Extra benefits",
        "reference": "Members earn points on purchases.",
        "answer": "Members receive a birthday voucher.",
        "required": [],
    },
    {
        "name": "Contradiction · Cancellations",
        "reference": "Bookings cannot be cancelled.",
        "answer": "Bookings can be cancelled.",
        "required": [],
    },
    {
        "name": "Off topic · Store hours",
        "reference": "The store opens at 9 am.",
        "answer": "The museum is closed on Fridays.",
        "required": [],
    },
    {
        "name": "After hours · Return request",
        "customer": "My jacket arrived last week. Can I return it? Do I need anything, "
        "and will you cover postage?",
        "reference": RETURNS,
        "answer": "Returns are accepted within 30 days. We cover return postage.",
        "required": ["Returns are accepted within 30 days.", "A receipt is required."],
    },
    {
        "name": "After hours · Pickup request",
        "customer": "Can I collect my order in person? How long will you keep it?",
        "reference": "Store pickup is free. Orders are held for 7 days.",
        "answer": "Store pickup is free. Orders are held for 14 days.",
        "required": ["Orders are held for 7 days."],
    },
]
