"""Small local benchmark for grounded claim checks."""

import json
import statistics
import time
from dataclasses import dataclass
from typing import Any

from . import check


@dataclass(frozen=True)
class Case:
    label: str
    reference: str
    answer: str


# Written before consulting the checker implementation; examples span paraphrase,
# conditions, quantities, modality, negation, and adjacent but unstated details.
CASES = (
    Case(
        "supported",
        "The museum is open Tuesday through Sunday, 10 a.m. to 5 p.m.",
        "The museum is open Sundays from ten until five.",
    ),
    Case(
        "supported",
        "Orders over $50 qualify for free standard shipping.",
        "Orders above $50 qualify for free standard shipping.",
    ),
    Case(
        "supported",
        "Tutoring sessions must be booked at least 24 hours in advance.",
        "A tutoring session needs to be booked at least a day ahead.",
    ),
    Case(
        "supported",
        "The library is closed on public holidays.",
        "The library does not open on public holidays.",
    ),
    Case(
        "supported",
        "Returns are accepted within 30 days if the item is unused and the receipt is included.",
        "You can return an unused item with its receipt within 30 days.",
    ),
    Case(
        "supported",
        "The app is available in English, French, and Spanish.",
        "Spanish is one of the languages supported by the app.",
    ),
    Case(
        "contradicted",
        "The workshop begins at 9 a.m. and ends at noon.",
        "The workshop begins at 10 a.m.",
    ),
    Case(
        "contradicted",
        "Customers may return eligible items within 30 days.",
        "Customers may return eligible items within 60 days.",
    ),
    Case(
        "contradicted",
        "Standard shipping costs $5 on every order.",
        "Standard shipping is free on every order.",
    ),
    Case(
        "contradicted",
        "Tutoring appointments must be cancelled at least 12 hours ahead.",
        "Tutoring appointments must be cancelled at least 24 hours ahead.",
    ),
    Case(
        "unsupported",
        "The museum is open Tuesday through Sunday, 10 a.m. to 5 p.m.",
        "The museum cafe serves a vegan lunch every day.",
    ),
    Case(
        "unsupported",
        "Orders over $50 qualify for free standard shipping.",
        "Every shipped order includes package tracking.",
    ),
    Case(
        "unsupported",
        "Tutoring sessions must be booked at least 24 hours in advance.",
        "Tutors offer online lessons in the evenings.",
    ),
    Case(
        "unsupported",
        "Returns are accepted within 30 days if the item is unused and the receipt is included.",
        "Approved refunds are processed within three business days.",
    ),
    Case(
        "off_topic",
        "The city bus route 8 runs every 20 minutes on weekdays.",
        "Jupiter has more than 90 known moons.",
    ),
    Case(
        "off_topic",
        "The printer accepts A4 paper and connects over Wi-Fi.",
        "A soccer match has two halves.",
    ),
    Case(
        "off_topic",
        "The clinic is open from 8 a.m. to 6 p.m. Monday through Friday.",
        "The Eiffel Tower is in Paris.",
    ),
    Case(
        "off_topic",
        "The farmers market takes place every Saturday morning.",
        "Mars has two natural satellites.",
    ),
)

LABELS = ("supported", "contradicted", "unsupported", "off_topic")
INPUT_USD_PER_MILLION = 0.042


def benchmark(engine: str = "offline", as_json: bool = False) -> dict[str, Any]:
    """Run the fixed 18-case suite and print a table or JSON summary."""
    if engine not in {"offline", "jev", "both"}:
        raise ValueError("engine must be offline, jev, or both")

    engines = ("offline", "jev") if engine == "both" else (engine,)
    results: dict[str, Any] = {}
    for selected in engines:
        rows = []
        elapsed = []
        input_tokens = 0
        for index, case in enumerate(CASES, 1):
            start = time.perf_counter()
            try:
                result = check(case.reference, case.answer, engine=selected)
                latency = (time.perf_counter() - start) * 1000
                elapsed.append(latency)
                input_tokens += int(result["usage"].get("input_tokens", 0))
                verdicts = [item["verdict"] for item in result["claims"]]
                # Exactly one output claim with the expected verdict is required.
                predicted = verdicts[0] if len(verdicts) == 1 else "<multiple-or-none>"
                rows.append(
                    {
                        "case": index,
                        "expected": case.label,
                        "predicted": predicted,
                        "correct": len(verdicts) == 1 and predicted == case.label,
                        "latency_ms": round(latency, 2),
                        "error": None,
                    }
                )
            except (RuntimeError, ValueError) as exc:  # include checker failures in the benchmark
                latency = (time.perf_counter() - start) * 1000
                elapsed.append(latency)
                rows.append(
                    {
                        "case": index,
                        "expected": case.label,
                        "predicted": "<failure>",
                        "correct": False,
                        "latency_ms": round(latency, 2),
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                )
        misses = [r for r in rows if not r["correct"]]
        false_approvals = sum(
            r["expected"] != "supported" and r["predicted"] == "supported" for r in rows
        )
        results[selected] = {
            "cases": len(CASES),
            "accuracy": (len(CASES) - len(misses)) / len(CASES),
            "false_approvals": false_approvals,
            "mean_latency_ms": round(statistics.fmean(elapsed), 2) if elapsed else 0.0,
            "input_tokens": input_tokens,
            "estimated_input_cost_usd": input_tokens * INPUT_USD_PER_MILLION / 1_000_000,
            "errors": sum(bool(miss["error"]) for miss in misses),
            "misses": misses,
        }

    report = {"engine": engine, "results": results}
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"{'Engine':<9} {'Accuracy':>10} {'False approvals':>16} {'Mean ms':>10} {'Input tokens':>13} {'Est. cost':>12}"
        )
        for selected, result in results.items():
            print(
                f"{selected:<9} {result['accuracy']:>9.1%} {result['false_approvals']:>16} {result['mean_latency_ms']:>10.2f} {result['input_tokens']:>13} ${result['estimated_input_cost_usd']:>10.8f}"
            )
            if result["misses"]:
                print("  Misses:")
                for miss in result["misses"]:
                    suffix = f" ({miss['error']})" if miss["error"] else ""
                    print(
                        f"    #{miss['case']}: expected {miss['expected']}, got {miss['predicted']}{suffix}"
                    )
    return report
