#!/usr/bin/env python3
"""Precision calculator CLI: strict money and date-range expressions.

Usage:
    python3 main.py '<expression>'     evaluate one expression
    python3 main.py                    read expressions from stdin, one per line
    python3 main.py --help             show this help

Bad input prints 'error: ...' to stderr and exits with code 2.
No tracebacks, ever.
"""

import sys

from engine import CalcError, evaluate

HELP = """Precision calculator — strict money and date-range expressions.

Money (exact decimal arithmetic, no floats):
    $10.00 + $2.50 * 2
    USD 100 / 3
    12.34 EUR - 2 EUR
    Currencies: $ € £ ¥ symbols, or a 3-letter code before/after the number.
    Money can add/subtract same-currency money, multiply/divide by a plain
    number, and divide by same-currency money for a ratio. Mixed currencies
    are an error (no exchange rates here).

Dates (strict ISO form only, YYYY-MM-DD):
    2024-02-28..2024-03-01        date range with day counts
    days between 2024-01-01 and 2024-02-01
    2024-01-31 + 1 month          month-end clamping applies
    2024-03-01 - 2024-02-28       difference in days

Datetimes (ISO form, fixed UTC offsets only — no named timezones):
    hours between 2026-03-08T01:00:00-06:00 and 2026-03-08T03:00:00-05:00
    2024-01-01T00:00:00Z + 36 hours

Run with no arguments to read expressions from stdin, one per line.
Errors go to stderr with exit code 2.
"""


def run_one(text):
    """Returns (result_or_None, error_or_None)."""
    try:
        return evaluate(text), None
    except CalcError as exc:
        return None, str(exc)
    except Exception as exc:  # last-resort guard: never show a traceback
        return None, f"could not parse input ({type(exc).__name__})"


def main(argv):
    args = argv[1:]
    if any(a in ("-h", "--help") for a in args):
        print(HELP)
        return 0
    if args:
        result, error = run_one(" ".join(args))
        if error is not None:
            print(f"error: {error}", file=sys.stderr)
            return 2
        print(result)
        return 0
    failed = False
    for line in sys.stdin:
        if not line.strip():
            continue
        result, error = run_one(line)
        if error is not None:
            print(f"error: {error}", file=sys.stderr)
            failed = True
        else:
            print(result)
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
