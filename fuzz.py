#!/usr/bin/env python3
"""Fuzz pass: throw generated junk at the engine and the CLI.

Pass condition: every input either returns a result string or raises
CalcError. No other exception may escape the engine, and the CLI must
never print a traceback.

Run: python3 fuzz.py [count]   (default 20000 in-process, 300 via CLI)
"""

import random
import string
import subprocess
import sys

from engine import CalcError, evaluate

SEED = 20261218


def junk_inputs(count):
    rng = random.Random(SEED)
    alphabet = (
        string.ascii_letters + string.digits + "$€£¥.,+-*/() \t:Z"
        + "..-:://\x00\xff"
    )
    pieces = [
        "$10.00", "USD", "2024-02-29", "2023-02-29", "..", "days between",
        "and", "hours", "+ 1 month", "T23:59:60Z", "1,234.56", "999999",
        "(", ")", "/", "0", "-05:00", "JPY",
    ]
    for _ in range(count):
        mode = rng.randrange(3)
        if mode == 0:
            length = rng.randrange(0, 40)
            yield "".join(rng.choice(alphabet) for _ in range(length))
        elif mode == 1:
            yield " ".join(rng.choice(pieces) for _ in range(rng.randrange(1, 7)))
        else:
            length = rng.randrange(0, 60)
            yield bytes(rng.randrange(256) for _ in range(length)).decode(
                "utf-8", errors="replace"
            )


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    failures = 0
    for i, text in enumerate(junk_inputs(count)):
        try:
            result = evaluate(text)
            if not isinstance(result, str):
                print(f"FAIL #{i}: non-string result for {text!r}")
                failures += 1
        except CalcError:
            pass
        except Exception as exc:  # the thing this script exists to catch
            print(f"FAIL #{i}: {type(exc).__name__}: {exc} for {text!r}")
            failures += 1
            if failures > 10:
                break
    print(f"in-process: {count} inputs, {failures} failures")

    cli_count = 300
    rng = random.Random(SEED + 1)
    # argv cannot contain null bytes (OS limit); those inputs are covered
    # by the in-process pass above and by the stdin test in test_cli.py
    samples = [text for i, text in enumerate(junk_inputs(cli_count * 2))
               if i % 2 == 0 and "\x00" not in text][:cli_count]
    cli_failures = 0
    for text in samples:
        proc = subprocess.run(
            [sys.executable, "main.py", text],
            capture_output=True, text=True, timeout=30,
        )
        if "Traceback" in proc.stderr or proc.returncode not in (0, 2):
            print(f"CLI FAIL: rc={proc.returncode} for {text!r}: {proc.stderr[:200]}")
            cli_failures += 1
    print(f"cli: {len(samples)} inputs, {cli_failures} failures")
    return 1 if (failures or cli_failures) else 0


if __name__ == "__main__":
    sys.exit(main())
