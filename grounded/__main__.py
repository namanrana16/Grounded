"""Run the examples, check a draft, open the playground, or compare engines."""

import argparse
import json
from pathlib import Path

from . import check
from .examples import EXAMPLES


def display(result):
    for item in result["claims"]:
        confidence = f" ({item['confidence']:.0%})" if item.get("confidence") is not None else ""
        print(f"[{item['verdict'].upper()}]{confidence} {item['claim']}")
        print(f"  {item['reason']}")
        if item["evidence"]:
            print(f"  > {item['evidence']}")
    for fact in result["missing"]:
        print(f"[MISSING] {fact}")
    print("All checks passed." if result["ready"] else "Review needed.")


def main():
    parser = argparse.ArgumentParser(prog="python -m grounded", description=__doc__)
    commands = parser.add_subparsers(dest="command")
    demo = commands.add_parser("demo", help="Run five fictional examples (default)")
    single = commands.add_parser("check", help="Review one draft")
    for name in ("reference", "answer"):
        source = single.add_mutually_exclusive_group(required=True)
        source.add_argument("--" + name)
        source.add_argument("--" + name + "-file", type=Path, help="Read UTF-8 text")
    single.add_argument("--require", action="append", default=[], help="Repeat for each required fact")
    web = commands.add_parser("web", help="Serve the local playground")
    web.add_argument("--port", type=int, default=8765)
    bench = commands.add_parser("benchmark", help="Score the labelled cases")
    for cmd in (single, demo, bench):
        choices = ["offline", "jev"] + (["both"] if cmd is bench else [])
        cmd.add_argument(
            "--engine", choices=choices, default="offline", help="Jev sends text to TypeSafe"
        )
        cmd.add_argument("--json", action="store_true", help="Print machine-readable results")
    args = parser.parse_args()
    if args.command is None:
        args = parser.parse_args(["demo"])
    try:
        if args.command == "web":
            from .server import serve

            if not 0 <= args.port <= 65535:
                parser.error("Port must be between 0 and 65535.")
            return serve(args.port)
        if args.command == "benchmark":
            from .benchmark import benchmark

            if args.engine != "offline":
                from .config import jev_key

                if not jev_key():
                    parser.error("Configure TYPESAFE_API_KEY to benchmark Jev.")
            report = benchmark(args.engine, args.json)
            if any(r["errors"] for r in report["results"].values()):
                parser.exit(1, "Some checks failed. Results include errors.\n")
            return
        if args.command == "check":
            reference = (
                args.reference
                if args.reference is not None
                else args.reference_file.read_text("utf-8-sig")
            )
            answer = args.answer if args.answer is not None else args.answer_file.read_text("utf-8-sig")
            result = check(reference, answer, args.require, args.engine)
            if not args.json:
                return display(result)
        else:
            result = []
            for case in EXAMPLES:
                if "customer" in case:
                    continue
                report = check(case["reference"], case["answer"], case["required"], args.engine)
                result.append({"name": case["name"], **report})
                if not args.json:
                    print(f"\n{case['name']}")
                    display(report)
        if args.json:
            print(json.dumps(result, indent=2))
    except (ValueError, RuntimeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
