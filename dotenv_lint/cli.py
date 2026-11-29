"""Command-line interface for dotenv-lint.

Subcommands:
    check    lint a .env file (exit 1 when issues are found)
    compare  compare a .env file against a template (.env.example)

Exit codes: 0 = clean, 1 = issues found, 2 = file/usage error.
"""

from __future__ import annotations

import argparse
import json
import sys

from .core import compare_keys, lint_env, parse_env


def _load(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _print_issues(issues, as_json):
    if as_json:
        print(
            json.dumps(
                [
                    {
                        "code": i.code,
                        "message": i.message,
                        "line": i.line,
                        "severity": i.severity,
                    }
                    for i in issues
                ],
                indent=2,
            )
        )
    else:
        for issue in issues:
            location = f"line {issue.line}: " if issue.line else ""
            print(f"{location}{issue.severity}: {issue.code}: {issue.message}")


def _cmd_check(args):
    text = _load(args.path)
    entries, parse_issues = parse_env(text)
    template = None
    if args.template:
        template_text = _load(args.template)
        template, _ = parse_env(template_text)
    issues = lint_env(entries, parse_issues, template)
    errors = [i for i in issues if i.severity == "error"]
    failures = errors if not args.strict else issues
    if not issues:
        if not args.json:
            print(f"{args.path}: OK")
        else:
            print("[]")
        return 0
    _print_issues(issues, args.json)
    return 1 if failures else 0


def _cmd_compare(args):
    template_text = _load(args.template)
    env_text = _load(args.path)
    template, _ = parse_env(template_text)
    entries, _ = parse_env(env_text)
    result = compare_keys(template, entries)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if result["missing"]:
            print("Missing keys (in template, not in file):")
            for key in result["missing"]:
                print(f"  - {key}")
        if result["extra"]:
            print("Extra keys (in file, not in template):")
            for key in result["extra"]:
                print(f"  + {key}")
        if not result["missing"] and not result["extra"]:
            print("Keys match the template.")
    return 1 if (result["missing"] or result["extra"]) else 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="dotenv-lint",
        description="Lint .env files for common mistakes.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="lint a .env file")
    check.add_argument("path", help=".env file to check")
    check.add_argument("--template", help=".env.example template to compare against")
    check.add_argument("--json", action="store_true")
    check.add_argument(
        "--strict",
        action="store_true",
        help="treat warnings as failures",
    )
    check.set_defaults(func=_cmd_check)

    compare = sub.add_parser(
        "compare", help="compare a .env file against a template"
    )
    compare.add_argument("template", help="template file (.env.example)")
    compare.add_argument("path", help=".env file to compare")
    compare.add_argument("--json", action="store_true")
    compare.set_defaults(func=_cmd_compare)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"dotenv-lint: {exc.filename}: no such file", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("dotenv-lint: file is not valid UTF-8 text", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
