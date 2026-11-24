"""Kept for older docs. Equivalent to: uv run antkingdom show-world [--seed N]."""

from antkingdom.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["show-world", *__import__("sys").argv[1:]]))
