# Grounded

**[Try Grounded live on GitHub Pages ↗](https://namanrana16.github.io/Grounded/)** · No installation or API key needed.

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

1. [Split the draft](grounded/split.py) at sentence boundaries, newlines, semicolons and some independent clauses. A shared subject can carry over to a second fact. For example, “The plan includes 8 seats and 100 GB of storage” produces two claims. Quotes retain the original policy sentence.
2. In [offline mode](grounded/rules.py), rank exact matches, matching payment roles and explicit obligations ahead of general word overlap. Check negation, qualifiers, fees, quantities and time units. Normalize common phrases and durations, and compare [opening hours](grounded/hours.py) separately. An excerpt on an unsupported claim shows the nearest policy context.
3. Both engines check [who acts on whom](grounded/roles.py), [permission versus obligation](grounded/modality.py) and [material restrictions](grounded/limits.py). Each claim must preserve its own limits. “Delivery is free” drops the membership requirement in “Members receive free delivery.” That blocks approval even when Jev selected supported with high confidence. Overrides clear the model confidence and retain the relevant policy quote.
4. [Check required facts](grounded/__init__.py) against the supported parts of the answer using the same local rules in reverse. This step stays local with either engine. Every part of a compound requirement must be present. A conflicting answer cannot satisfy a required fact.

The Python entry point returns a dictionary with `claims`, `missing`, `ready`, `engine` and `usage`.

```python
from grounded import check

report = check("Pickup is free.", "Pickup is free. Delivery costs $5.")
print(report["claims"])
```

### Browser demo

The [live demo](https://namanrana16.github.io/Grounded/) runs the offline Python checker in a browser worker using Pyodide. Policies, drafts and checklists stay in the browser. The example reports are generated at build time. The first custom check downloads the Python runtime from the same site. For Jev, run the local playground with your own key.

To build the public site from the repository root, run `python -m tools.build_pages _site` with internet access and a new output directory. Preview it with `python -m http.server 8080 --bind 127.0.0.1 --directory _site`. The `gh-pages` branch contains this generated site. Rebuild and publish that branch when the checker or web interface changes.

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

### What changed after independent testing

The [first revision](https://github.com/namanrana16/Grounded/tree/0284f9b) fixed seven risky approvals across 20 focused drafts. The latest pass improves compound claims, paraphrases, opening hours and required facts. For example, “open on weekdays” can establish the days in a Monday-to-Friday schedule. It still leaves the actual hours missing.

| Measure | Offline before → after | Jev before → after |
| --- | --- | --- |
| Exact verdicts on the 18 published cases | 13 → 18 | 17 → 17 |
| Exact verdict lists across 102 drafts | 50 → 68 | 69 → 80 |
| False approvals across 102 drafts | 0 → 0 | 0 → 0 |
| Fully supported drafts with a rejected claim | 28 → 12 | 7 → 1 |
| Wrong number of claims | 9 → 5 | 9 → 5 |
| Exact missing lists on 33 labelled checklists | 16 → 21 | 16 → 21 |

The 102 drafts include the public benchmark, 64 earlier checks and 20 new multi-fact drafts written by an independent agent before seeing the code. I preserved the original labels, tested changes against these examples and reran both engines. These are small regression measurements. Only the 18-case benchmark ships with the project. Live Jev results can vary.

Exact verdicts require all labels in order. A false approval means every claim passed on a draft with at least one negative label. The final copy gate also checks required facts. Both engines blocked all drafts that should have failed that gate. They also blocked 12 valid drafts offline and 9 with Jev.

**Limitations.** On the 20 harder drafts alone, exact verdict agreement was 2/20 offline and 13/20 with Jev. Five drafts had a different claim count from the labels. The local checklist blocked eight valid Jev replies on this set. Some paraphrases require connecting pronouns or conditions across sentences. The rules deliberately keep each claim responsible for its own eligibility requirements. Treat the result as a review aid.

**What I'd change next** — add a way to map each required fact to the exact words that satisfy it, then test that mapping on unseen paraphrases and near misses.

Built with Codex. Smaller agents worked on the rules, Jev adapter, playground, independent examples and review. The policy examples and simulated conversations are fictional.
