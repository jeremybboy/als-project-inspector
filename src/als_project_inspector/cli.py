from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .inspector import diff_projects, extract_compact_project, extract_project


def _write_json(report: dict[str, Any], output: Path | None, pretty: bool) -> None:
    text = json.dumps(report, indent=2 if pretty else None, sort_keys=False)
    if output is None:
        print(text)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="als-inspect",
        description="Extract JSON from saved Ableton Live .als project files.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Extract a JSON snapshot from one saved .als file.",
    )
    inspect_parser.add_argument("project", type=Path, help="Path to a saved .als file.")
    inspect_parser.add_argument("--output", "-o", type=Path, help="Write JSON to this file.")
    inspect_parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")
    inspect_parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit a shorter JSON summary while keeping sample origin paths.",
    )

    diff_parser = subparsers.add_parser(
        "diff",
        help="Compare two saved .als files and emit a JSON diff.",
    )
    diff_parser.add_argument("before", type=Path, help="Baseline .als file.")
    diff_parser.add_argument("after", type=Path, help="Edited .als file.")
    diff_parser.add_argument("--output", "-o", type=Path, help="Write JSON to this file.")
    diff_parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    if args.command == "inspect":
        report = extract_compact_project(args.project) if args.compact else extract_project(args.project)
        _write_json(report, args.output, args.pretty)
        return 0

    if args.command == "diff":
        report = diff_projects(args.before, args.after)
        _write_json(report, args.output, args.pretty)
        return 0

    parser.error(f"unknown command: {args.command}")
    return 2
