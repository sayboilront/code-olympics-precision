import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from engine import CalcError, evaluate


class DateBasics(unittest.TestCase):
    def test_single_date_echoes_iso(self):
        self.assertEqual(evaluate("2024-03-05"), "2024-03-05")

    def test_range_day_count(self):
        self.assertEqual(
            evaluate("2024-01-01..2024-01-31"),
            "2024-01-01..2024-01-31: 30 days (31 inclusive)",
        )

    def test_range_same_day(self):
        self.assertEqual(
            evaluate("2024-06-15..2024-06-15"),
            "2024-06-15..2024-06-15: 0 days (1 inclusive)",
        )

    def test_days_between(self):
        self.assertEqual(
            evaluate("days between 2024-01-01 and 2024-02-01"), "31 days"
        )

    def test_date_minus_date(self):
        self.assertEqual(evaluate("2024-03-01 - 2024-02-28"), "2 days")

    def test_add_days(self):
        self.assertEqual(evaluate("2024-01-30 + 3 days"), "2024-02-02")

    def test_add_weeks(self):
        self.assertEqual(evaluate("2024-01-01 + 2 weeks"), "2024-01-15")

    def test_subtract_days(self):
        self.assertEqual(evaluate("2024-03-01 - 1 days"), "2024-02-29")


class DateEdgeCases(unittest.TestCase):
    def test_leap_day_valid_in_leap_year(self):
        self.assertEqual(evaluate("2024-02-29"), "2024-02-29")

    def test_leap_day_invalid_in_common_year(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("2023-02-29")
        self.assertIn("does not exist", str(ctx.exception))

    def test_leap_year_century_rules(self):
        # 2000 was a leap year (divisible by 400), 1900 was not.
        self.assertEqual(evaluate("2000-02-29"), "2000-02-29")
        with self.assertRaises(CalcError):
            evaluate("1900-02-29")

    def test_range_across_leap_day(self):
        self.assertEqual(
            evaluate("2024-02-28..2024-03-01"),
            "2024-02-28..2024-03-01: 2 days (3 inclusive)",
        )
        self.assertEqual(
            evaluate("2023-02-28..2023-03-01"),
            "2023-02-28..2023-03-01: 1 days (2 inclusive)",
        )

    def test_february_30_never_exists(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("2024-02-30")
        self.assertIn("does not exist", str(ctx.exception))

    def test_april_has_30_days(self):
        with self.assertRaises(CalcError):
            evaluate("2024-04-31")

    def test_month_13_rejected(self):
        with self.assertRaises(CalcError):
            evaluate("2024-13-01")

    def test_ambiguous_slash_date_rejected(self):
        for text in ("03/04/2026", "04/03/2026", "12/25/2026"):
            with self.assertRaises(CalcError) as ctx:
                evaluate(text)
            self.assertIn("ambiguous", str(ctx.exception))

    def test_non_padded_date_rejected(self):
        with self.assertRaises(CalcError):
            evaluate("2024-2-3")

    def test_reversed_range_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("2024-03-01..2024-02-01")
        self.assertIn("end before start", str(ctx.exception))

    def test_month_addition_clamps_at_month_end(self):
        # Jan 31 + 1 month: Feb has no 31st, clamp to its last day.
        self.assertEqual(evaluate("2024-01-31 + 1 month"), "2024-02-29")
        self.assertEqual(evaluate("2023-01-31 + 1 month"), "2023-02-28")

    def test_year_addition_from_leap_day_clamps(self):
        self.assertEqual(evaluate("2024-02-29 + 1 year"), "2025-02-28")
        self.assertEqual(evaluate("2024-02-29 + 4 years"), "2028-02-29")

    def test_month_addition_crosses_year(self):
        self.assertEqual(evaluate("2024-12-15 + 2 months"), "2025-02-15")


class DatetimeEdgeCases(unittest.TestCase):
    def test_single_datetime_with_zulu(self):
        self.assertEqual(
            evaluate("2024-01-01T05:00:00Z"), "2024-01-01T05:00:00+00:00"
        )

    def test_hours_between_same_offset(self):
        self.assertEqual(
            evaluate(
                "hours between 2024-01-01T00:00:00+00:00 "
                "and 2024-01-01T06:30:00+00:00"
            ),
            "6.5 hours",
        )

    def test_dst_spring_forward_fixed_offsets(self):
        # Declared scope: fixed offsets only. On the US spring-forward date,
        # 01:00 at -06:00 to 03:00 at -05:00 is 1 real hour, not 2.
        self.assertEqual(
            evaluate(
                "hours between 2026-03-08T01:00:00-06:00 "
                "and 2026-03-08T03:00:00-05:00"
            ),
            "1 hours",
        )

    def test_dst_fall_back_fixed_offsets(self):
        # 01:00 at -05:00 to 02:00 at -06:00 is 2 real hours, not 1.
        self.assertEqual(
            evaluate(
                "hours between 2026-11-01T01:00:00-05:00 "
                "and 2026-11-01T02:00:00-06:00"
            ),
            "2 hours",
        )

    def test_named_timezone_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("2024-03-10T02:30:00 America/Chicago")
        self.assertIn("named timezones", str(ctx.exception))

    def test_mixed_offset_and_naive_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate(
                "hours between 2024-01-01T00:00:00Z and 2024-01-01T06:00:00"
            )
        self.assertIn("mix", str(ctx.exception))

    def test_leap_second_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("2016-12-31T23:59:60Z")
        self.assertIn("leap seconds", str(ctx.exception))

    def test_hour_24_rejected(self):
        with self.assertRaises(CalcError):
            evaluate("2024-01-01T24:00:00Z")

    def test_offset_beyond_real_range_rejected(self):
        with self.assertRaises(CalcError):
            evaluate("2024-01-01T00:00:00+15:00")
        with self.assertRaises(CalcError):
            evaluate("2024-01-01T00:00:00+05:99")

    def test_offset_plus_14_accepted(self):
        self.assertEqual(
            evaluate("2024-01-01T00:00:00+14:00"),
            "2024-01-01T00:00:00+14:00",
        )

    def test_datetime_range(self):
        self.assertEqual(
            evaluate("2024-01-01T00:00:00Z..2024-01-02T12:00:00Z"),
            "2024-01-01T00:00:00+00:00..2024-01-02T12:00:00+00:00: 36 hours",
        )

    def test_add_hours_to_datetime_keeps_offset(self):
        self.assertEqual(
            evaluate("2024-01-01T00:00:00-05:00 + 36 hours"),
            "2024-01-02T12:00:00-05:00",
        )

    def test_add_hours_to_plain_date_rejected(self):
        with self.assertRaises(CalcError):
            evaluate("2024-01-01 + 5 hours")

    def test_datetime_minus_datetime_gives_hours(self):
        self.assertEqual(
            evaluate("2024-01-02T12:00:00Z - 2024-01-01T00:00:00Z"),
            "36 hours",
        )

    def test_days_between_rejects_datetimes(self):
        with self.assertRaises(CalcError):
            evaluate(
                "days between 2024-01-01T00:00:00Z and 2024-01-02T00:00:00Z"
            )

    def test_unknown_unit_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("2024-01-01 + 3 fortnights")
        self.assertIn("unknown unit", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
