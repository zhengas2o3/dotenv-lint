# dotenv-lint

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-29%20passing-brightgreen.svg)](#testing)

Lint `.env` files for common mistakes — zero dependencies.

`dotenv-lint` catches the small configuration errors that cost an
afternoon: a duplicated key where the second value silently wins, a key
that is not a valid identifier, an unclosed quote, an unquoted value with
spaces, or a key that your `.env.example` template requires but the file
does not have. It only reads files — it never edits them.

## Features

- **Parse checks** — lines without `=`, invalid key names
  (`[A-Za-z_][A-Za-z0-9_]*`), unbalanced quotes.
- **Duplicate keys** — reported with the line of the first occurrence.
- **Warnings** — empty values and unquoted values containing whitespace
  (warnings by default; `--strict` turns them into failures).
- **Template comparison** — `check --template .env.example` (or the
  `compare` subcommand) reports keys missing from the file and keys
  not present in the template.
- **Sane parsing** — `export ` prefixes, single/double quotes, inline
  comments (` # ...`) on unquoted values, and `=` inside values.
- **Machine-readable output** — `--json` everywhere.
- **CI-friendly exit codes** — 0 clean, 1 issues found, 2 file/usage error.
- **Zero dependencies** — pure Python standard library, Python 3.9+.

## Installation

Requires Python 3.9 or later. No third-party packages are needed.

```bash
git clone https://github.com/zhengas2o3/dotenv-lint.git
cd dotenv-lint
pip install -e .
```

Or run it without installing, from the project root:

```bash
python3 -m dotenv_lint --help
```

## Quickstart

Check a file:

```bash
$ dotenv-lint check examples/sample.env
examples/sample.env: OK

$ dotenv-lint check examples/broken.env
line 4: error: invalid-key: Invalid key '1BAD' at line 4
line 6: warning: unquoted-spaces: Value of 'GREETING' contains unquoted whitespace at line 6
line 7: error: unbalanced-quote: Unbalanced quote in value of 'UNCLOSED' at line 7
line 3: error: duplicate-key: Duplicate key 'APP_NAME' (first at line 2)
line 5: warning: empty-value: Key 'EMPTY_VALUE' has an empty value
```

Compare against a template (`.env.example`):

```bash
$ dotenv-lint compare examples/sample.env.example examples/broken.env
Missing keys (in template, not in file):
  - APP_ENV
  - CACHE_TTL
  - DATABASE_URL
  - DEBUG
  - WELCOME_MESSAGE
Extra keys (in file, not in template):
  + EMPTY_VALUE
  + GREETING
  + UNCLOSED
```

More examples:

```bash
# Check and compare in one step
dotenv-lint check --template examples/sample.env.example examples/sample.env

# Treat warnings as failures (useful in CI)
dotenv-lint check --strict examples/sample.env

# Machine-readable output
dotenv-lint check --json examples/broken.env
dotenv-lint compare --json examples/sample.env.example examples/sample.env
```

## Project Structure

```
dotenv-lint/
├── dotenv_lint/
│   ├── __init__.py      # package version
│   ├── __main__.py      # `python -m dotenv_lint` entry point
│   ├── core.py          # .env parsing, lint rules, key comparison
│   └── cli.py           # argparse CLI (check / compare)
├── tests/
│   └── test_dotenv_lint.py
├── examples/
│   ├── sample.env         # clean example file
│   ├── sample.env.example # template for the sample file
│   ├── broken.env         # file with issues, on purpose
│   └── commands.txt       # example commands
├── pyproject.toml
├── README.md
└── LICENSE
```

## Testing

```bash
python3 -m unittest discover -s tests
```

29 tests cover parsing (quotes, `export `, inline comments, `=` in
values), every lint rule, template comparison, and CLI end-to-end
behaviour including exit codes and JSON output.

## Roadmap

- Multiline (double-quoted) values
- `--fix` mode that rewrites the most mechanical issues in place
- Checking values against declared types (int, URL, boolean)
- Support for multiple files in one invocation

## License

MIT — see [LICENSE](LICENSE).
