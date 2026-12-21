"""Allow invoking PKBN via `python -m pkbn`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
