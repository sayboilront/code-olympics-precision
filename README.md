# Precision Calculator

Discipline: **Precision** — Code Olympics Winter Championship 2026.

A strict money and date-range expression parser/calculator. Money math is
exact decimal arithmetic (no floats anywhere). Dates are strict ISO form.
Bad input gets a specific error message and exit code 2 — never a traceback.

Python 3, standard library only. No dependencies, nothing to install.

## How to run

One expression as an argument:

```
python3 main.py '$10.00 + $2.50 * 2'
# USD 15.00

python3 main.py '2024-02-28..2024-03-01'
# 2024-02-28..2024-03-01: 2 days (3 inclusive)

python3 main.py '2024-01-31 + 1 month'
# 2024-02-29

python3 main.py 'hours between 2026-03-08T01:00:00-06:00 and 2026-03-08T03:00:00-05:00'
# 1 hours
```

Or read expressions from stdin, one per line:

```
printf '$1.00 + $1.00\n2024-02-29\n' | python3 main.py
```

`python3 main.py --help` prints the full syntax.

## Run the tests

One command, from the repo root:

```
python3 -m unittest discover -s tests -v
```

79 tests. Fuzz pass (optional, not part of the suite):

```
python3 fuzz.py
```

20,000 generated junk inputs in-process plus a CLI sample; pass means every
input returns a result or a clean error, and no traceback ever appears.

## What it accepts

Money:
- Amounts with a symbol (`$10.00`, `€5.00`, `£5.00`, `¥100`) or a 3-letter
  uppercase code before or after the number (`USD 10`, `10 EUR`).
- Known codes: USD, EUR, GBP, JPY, CHF, CAD, AUD, NZD, CNY, INR, KRW, BRL,
  MXN, SEK, NOK, DKK, PLN, ZAR, AED, VND, CLP, BHD, KWD, OMR, JOD, SGD, HKD.
- `+ - * /` and parentheses, normal precedence. Money adds/subtracts only
  with the same currency, multiplies/divides by plain numbers, and divides
  by same-currency money to give a ratio.
- Commas only in correct three-digit groups (`1,234.56` yes, `12,34.56` no).

Dates and datetimes:
- Dates: `YYYY-MM-DD` only. Datetimes: `YYYY-MM-DDTHH:MM[:SS]` with an
  optional fixed offset (`Z` or `±HH:MM`, real range −14:00 to +14:00).
- `start..end` ranges, `days between A and B`, `hours between A and B`,
  `date + N days/weeks/months/years`, `datetime + N hours/minutes/seconds`,
  and date/datetime subtraction.

## Decisions and rules

- **Rounding:** money results round half-up to the currency's minor unit
  (2 places for most, 0 for JPY/KRW/VND/CLP, 3 for BHD/KWD/OMR/JOD). An
  amount written with more places than its currency allows is rejected,
  not silently rounded. Scalar division stops at 20 decimal places, half-up.
- **Month arithmetic clamps:** Jan 31 + 1 month lands on the last day of
  February (29th in a leap year, 28th otherwise). Feb 29 + 1 year lands on
  Feb 28; + 4 years lands on Feb 29 again.
- **Mixed currencies are an error.** This tool has no exchange rates, so it
  refuses instead of guessing.
- **Anything starting with `YYYY-` is parsed as a date**, never as scalar
  subtraction. `2024-2-3` is rejected for not being padded ISO form.
- **Fixed offsets only.** There is no timezone database. DST is handled the
  honest way: you state each moment's offset, and elapsed time is computed
  from those offsets (spring-forward example above: 2 wall-clock hours,
  1 real hour). Named timezones are rejected with an explanation.
- **Size limit:** numbers with more than 40 integer digits are rejected as
  too large. 40 digits works.

## Edge-case inventory (each maps to the named test)

Money — `tests/test_money.py`:
empty input `test_empty_input`; whitespace only `test_whitespace_only_input`;
malformed token `test_malformed_token`; trailing operator
`test_trailing_operator`; unbalanced parens `test_unbalanced_parenthesis`,
`test_unexpected_closing_parenthesis`; huge numbers
`test_huge_number_accepted_within_limit`,
`test_huge_number_beyond_limit_rejected`; negative `test_negative_amount`;
zero `test_zero_amount`; rounding `test_rounding_half_up_on_division`,
`test_rounding_half_up_on_multiplication`; excess decimal places
`test_too_many_decimal_places_rejected`; comma grouping
`test_comma_grouping_valid`, `test_comma_grouping_invalid`; mixed currency
`test_mixed_currency_rejected`; money/number mixing
`test_money_plus_plain_number_rejected`; money×money
`test_money_times_money_rejected`; division by zero
`test_division_by_zero_money`, `test_division_by_zero_scalar`; ratio
`test_money_ratio_same_currency`; unknown/lowercase codes
`test_unknown_currency_code_rejected`,
`test_lowercase_currency_code_rejected`; bare symbol
`test_symbol_without_number_rejected`; zero-decimal currency
`test_jpy_zero_decimal_places`; three-decimal currency
`test_kwd_three_decimal_places`; float-error guard
`test_exact_decimal_no_float_error`; scalar precision
`test_scalar_division_stops_at_20_places`.

Dates — `tests/test_dates.py`:
leap years `test_leap_day_valid_in_leap_year`,
`test_leap_day_invalid_in_common_year`, `test_leap_year_century_rules`,
`test_range_across_leap_day`; impossible dates
`test_february_30_never_exists`, `test_april_has_30_days`,
`test_month_13_rejected`; ambiguous dates
`test_ambiguous_slash_date_rejected`; strict form
`test_non_padded_date_rejected`; reversed range
`test_reversed_range_rejected`; month-end clamping
`test_month_addition_clamps_at_month_end`,
`test_year_addition_from_leap_day_clamps`,
`test_month_addition_crosses_year`; DST scope
`test_dst_spring_forward_fixed_offsets`, `test_dst_fall_back_fixed_offsets`,
`test_named_timezone_rejected`; offset rules
`test_mixed_offset_and_naive_rejected`,
`test_offset_beyond_real_range_rejected`, `test_offset_plus_14_accepted`;
leap seconds `test_leap_second_rejected`; bad times `test_hour_24_rejected`;
type mixing `test_days_between_rejects_datetimes`,
`test_add_hours_to_plain_date_rejected`; unknown units
`test_unknown_unit_rejected`.

CLI — `tests/test_cli.py`:
argument and split-argument modes `test_single_expression_argument`,
`test_expression_split_across_arguments`; error contract
`test_bad_input_exit_2_no_traceback`, `test_empty_argument_is_an_error`,
`test_garbage_input_no_traceback`; stdin mode
`test_stdin_mode_multiple_lines`, `test_stdin_mode_bad_line_marks_failure`;
help `test_help`.

## Not handled (declared honestly)

- Named timezones (America/Chicago, Europe/London, …) — rejected. Fixed
  numeric offsets only; there is no DST rule database.
- Leap seconds — `23:59:60` is rejected.
- Slash dates and any non-ISO date format — rejected as ambiguous.
- Currency conversion — no exchange rates; mixed currencies are an error.
- Fractional counts in date arithmetic (`+ 1.5 months`) — counts must be
  whole numbers.
- Percent, exponent notation (`1e6`), and accounting-style parentheses for
  negatives — not part of the grammar.
- Week numbers, ordinal dates, and durations in ISO 8601 duration form
  (`P3D`) — not supported.
- Years outside 1–9999 — rejected as out of range.

## AI tools disclosure
This project was built with AI assistance. An AI coding agent (Muse) wrote the majority of the
code and tests under the entrant's direction during the competition window (18–21 December 2026);
all code was written inside the window, as the commit history shows. The entrant chose the concept
and the Precision discipline, reviewed the code and test results, and can explain every part of the
program. No code from before the window was used. The program itself calls no AI/LLM at runtime.
