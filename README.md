# Grounded

Grounded checks a support reply against a short English policy, one claim at a time. It quotes the relevant sentence and separates a direct contradiction from a promise the policy never makes.

Run the five [original examples](grounded/examples.py) with Python 3.10+ from the repository root. The default uses only the standard library and runs offline.

```sh
python -m grounded
```

## Try a mixed reply

```sh
python -m grounded check --reference "Returns are accepted within 30 days. Refunds take 5 business days. A receipt is required." --answer "Returns are accepted within 30 days. Refunds take 10 business days. Return shipping is free." --require "A receipt is required."
```

| Draft claim | Verdict | Reason |
| --- | --- | --- |
| Returns are accepted within 30 days. | Supported | The policy says this directly. |
| Refunds take 10 business days. | Contradicted | The policy says 5 business days. |
| Return shipping is free. | Unsupported | The return window says nothing about who pays postage. |
| A receipt is required. | Missing | This item was explicitly requested and omitted. |

An unrelated claim, such as a museum's opening hours, can also be marked `off_topic`. Only `supported` counts toward approval. Repeat `--require` for additional obligations. With no checklist, the checker makes no assumptions about which policy details the customer needs.

For longer input, pass UTF-8 files and add `--json` for machine-readable output.

```sh
python -m grounded check --reference-file policy.txt --answer-file draft.txt --json
```

## Playground and reply review

```sh
python -m grounded web
```

Open [the local playground](http://127.0.0.1:8765/). Try editing a number in the sample, expanding **Required facts**, or downloading the report as JSON. Use `--port 9000` if the default port is busy.

![Mixed reply with a quoted policy excerpt for each claim](playground.png)

The **Reply review** tab is a small prototype inspired by [frty2's WAWM](https://frty2.ai/) and its after-hours customer messaging. Pick a fictional conversation, review the proposed reply and correct it before copying. In the pickup example, change 14 days to 7 and run the review again. Editing the text locks copying until the next successful review. The simulation uses the offline checker and never sends a customer message. It checks policy grounding and explicit obligations. A human still needs to check that the reply answers the customer.

## How it works

1. [Split the draft](grounded/rules.py) at sentence boundaries, newlines, semicolons and some independent clauses. Keep the original policy sentences for quotes.
2. In offline mode, prefer exact matches, then rank candidate clauses by shared terms and overlap. Check negation, qualifiers, fees, quantities and time units. An excerpt on an unsupported claim shows the nearest policy context.
3. [Check required facts](grounded/__init__.py) against the supported parts of the answer using the same local rules in reverse. This step stays local with either engine. A conflicting answer cannot satisfy a required fact.

The Python entry point returns a dictionary with `claims`, `missing`, `ready`, `engine` and `usage`.

```python
from grounded import check

report = check("Pickup is free.", "Pickup is free. Delivery costs $5.")
print(report["claims"])
```

## Optional Jev verification

Set `TYPESAFE_API_KEY` in your environment or put a single `TYPESAFE_API_KEY=...` line in a local `.env` at the repository root. The environment takes precedence. Reload the playground after configuring the key. Keep real credentials out of Git.

```sh
python -m grounded demo --engine jev
python -m grounded benchmark --engine both
```

Selecting Jev sends policy sentences and draft claims to TypeSafe and can incur charges. Use fictional or approved data. The [adapter](grounded/jev.py) batches two [Choice questions](https://docs.typesafe.ai/primitives/choice) per claim in one request per draft to `jev-1.14.0`. One picks a verdict, the other picks an evidence sentence by ID. If Jev cannot identify evidence for support or contradiction, Grounded marks the claim unsupported and omits the original confidence. Confidence is model-reported. Offline checks have no probability score.

## Verification and trade-offs

```sh
python -m unittest discover -v
python -m grounded benchmark
```

The tests use mocked Jev responses and require no key. The [18 labelled cases](grounded/benchmark.py) include paraphrases, altered numbers, negation, invented benefits and unrelated statements. Each expects one claim with the specified verdict. False approvals count non-supported cases incorrectly accepted as supported. The benchmark lists misses, mean latency, input tokens and estimated cost using [TypeSafe's published rate](https://typesafe.ai/pricing) of $0.042 per million input tokens.

The offline rules matched **13 of 18 labels (72.2%)** with **0 false approvals among 12 negative cases**. Four valid paraphrases were rejected, and one relevant invention was labelled off topic. I used the misses to improve the rules, so these are development results on a small set. They cannot predict accuracy on new policies.

A phrase like “a day ahead” can fail to match “24 hours in advance.” Conversely, shared words can hide swapped roles, such as the customer paying the seller versus the seller paying the customer. Compound conditions, conflicting policy clauses and facts spread across sentences also need human review.

**What I'd change next** — collect a separate, unseen set of anonymized examples with minimal changes to who pays, when a deadline starts and which exceptions apply. Compare both engines on false approvals and missed valid paraphrases before using either to clear live replies.

Built with Codex. Smaller agents worked on the rules, Jev adapter, playground, independent examples and review. The policy examples and simulated conversations are fictional.
