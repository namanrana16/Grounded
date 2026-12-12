# Grounded

**[Try Grounded live on GitHub Pages ↗](https://namanrana16.github.io/Grounded/)** · No installation or API key needed.

[Set up Jev locally](#optional-jev-verification) · [Compare Jev and offline results](#what-difference-did-jev-make)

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

Use **offline** for quick checks or sensitive drafts. Try **Jev** when a reply expresses the policy in different words. Jev sends the policy sentences and draft claims to TypeSafe and [may incur charges](https://typesafe.ai/pricing). The required-facts checklist stays local. Use fictional or approved data.

### Set up your key

1. Sign in to the [TypeSafe API console](https://console.typesafe.ai/) and create an API key.
2. Clone the repository and open it in your terminal. Skip this step if you already have a local copy.

   ```sh
   git clone https://github.com/namanrana16/Grounded.git
   cd Grounded
   ```

3. Create a plain-text file named `.env` beside `README.md`. Add the following line, replacing the placeholder with your own key. If the file already exists, edit the setting there.

   ```dotenv
   TYPESAFE_API_KEY=replace_with_your_key
   ```

   Grounded reads this file directly. No extra package is needed. The repository ignores `.env`. Keep your key out of commits, screenshots and shared reports. You can also set `TYPESAFE_API_KEY` in your environment. A nonempty environment variable takes precedence over the file.

4. Run `python -m grounded web` and open the [local playground](http://127.0.0.1:8765/). In **Claim checker**, choose **Jev** under **Checking engine**, then click **Check answer**. The public GitHub Pages demo and **Reply review** run offline.

If you see **KEY NEEDED**, check for a hidden `.txt` extension on `.env` and reload the local page. Restart the server if you changed its environment. An enabled Jev button means a key was found. A successful check confirms that TypeSafe accepted it.

### Try the same draft with both engines

This fictional policy says a lock lasts 30 minutes and a password reset cannot clear it. Run the command once with `--engine jev` and again with `--engine offline`. The JSON report includes the verdict and evidence for each claim, plus Jev's model name and input token count when available.

```sh
python -m grounded check --engine jev --reference "After five incorrect password attempts, an account is locked for 30 minutes. A password reset does not clear an active lockout." --answer "Five wrong password entries lock your account for half an hour. Resetting your password clears the lock immediately." --json
```

| Claim | Offline | Jev |
| --- | --- | --- |
| Five wrong password entries lock your account for half an hour. | Unsupported | Supported |
| Resetting your password clears the lock immediately. | Unsupported | Contradicted |

Both engines flagged the draft for review. Jev identified which sentence to correct and which one the writer could keep.

### What difference did Jev make?

On [the evaluated revision](https://github.com/namanrana16/Grounded/tree/3808f6b), **Jev matched the complete verdict list on 12 more drafts out of 102**. The largest gain came on longer, paraphrased replies. Offline was faster and scored higher on the small public benchmark.

| Same drafts, same labels | Offline | Jev |
| --- | ---: | ---: |
| Exact verdict lists across all 102 drafts | 68/102 (66.7%) | 80/102 (78.4%) |
| Exact matches on the 20 harder drafts | 2/20 | 13/20 |
| Exact matches on the 18 public cases | 18/18 | 17/18 |
| False approvals | 0 | 0 |
| Valid drafts blocked after checking required facts | 12 | 9 |
| Mean time per draft, including local checks | 1.23 ms | 382.52 ms |
| Reported API input tokens across 102 drafts | 0 | 61,609 |

The two smaller sets are part of the 102 drafts. This was one regression run. Live results and latency can vary. Run `python -m grounded benchmark --engine both` to compare the **18 public cases** on your machine. This makes 18 live Jev requests. Run `python -m grounded demo --engine jev` for the five original examples.

The [adapter](grounded/jev.py) batches two [Choice questions](https://docs.typesafe.ai/primitives/choice) per claim in one request per draft to `jev-1.14.0`. One selects a verdict and the other selects a policy sentence. If Jev cannot cite evidence for support or contradiction, Grounded marks the claim unsupported and clears the model confidence. Both engines use the same local safeguards and checklist.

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

Exact verdicts require all labels in order. A false approval means every claim passed on a draft with at least one negative label. The final approval decision also checks required facts. Both engines blocked all drafts that should have failed that gate. They also blocked 12 valid drafts offline and 9 with Jev.

**Limitations.** On the 20 harder drafts alone, exact verdict agreement was 2/20 offline and 13/20 with Jev. Five drafts had a different claim count from the labels. The local checklist blocked eight valid Jev replies on this set. Some paraphrases require connecting pronouns or conditions across sentences. The rules deliberately keep each claim responsible for its own eligibility requirements. Treat the result as a review aid.

**What I'd change next** — add a way to map each required fact to the exact words that satisfy it, then test that mapping on unseen paraphrases and near misses.

Built with Codex. Smaller agents worked on the rules, Jev adapter, playground, independent examples and review. The policy examples and simulated conversations are fictional.
