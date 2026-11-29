"""Entry point for ``python -m dotenv_lint``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
