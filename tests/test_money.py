import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from engine import CalcError, evaluate


class MoneyBasics(unittest.TestCase):
    def test_simple_addition(self):
        self.assertEqual(evaluate("$10.00 + $2.50"), "USD 12.50")

    def test_code_before_and_after_amount(self):
        self.assertEqual(evaluate("USD 10 + 2.50 USD"), "USD 12.50")

    def test_precedence_multiplication_before_addition(self):
        self.assertEqual(evaluate("$10.00 + $2.50 * 2"), "USD 15.00")

    def test_parentheses_grouping(self):
        self.assertEqual(evaluate("($10.00 + $2.50) * 2"), "USD 25.00")

    def test_exact_decimal_no_float_error(self):
        # 0.1 + 0.2 is 0.30000000000000004 in float; here it must be exact.
        self.assertEqual(evaluate("$0.10 + $0.20"), "USD 0.30")

    def test_scalar_arithmetic(self):
        self.assertEqual(evaluate("2 + 3 * 4"), "14")

    def test_euro_and_pound_symbols(self):
        self.assertEqual(evaluate("€5.00 + €1.25"), "EUR 6.25")
        self.assertEqual(evaluate("£5.00 - £0.50"), "GBP 4.50")


class MoneyEdgeCases(unittest.TestCase):
    def test_empty_input(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("")
        self.assertIn("empty", str(ctx.exception))

    def test_whitespace_only_input(self):
        with self.assertRaises(CalcError):
            evaluate("   \t  ")

    def test_malformed_token(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("$10.00 + @5")
        self.assertIn("unexpected character", str(ctx.exception))

    def test_trailing_operator(self):
        with self.assertRaises(CalcError):
            evaluate("$10.00 +")

    def test_unbalanced_parenthesis(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("($10.00 + $2.50")
        self.assertIn("closing parenthesis", str(ctx.exception))

    def test_unexpected_closing_parenthesis(self):
        with self.assertRaises(CalcError):
            evaluate("$10.00)")

    def test_huge_number_accepted_within_limit(self):
        big = "9" * 40
        self.assertEqual(evaluate(f"${big}.00 + $0.00"), f"USD {big}.00")

    def test_huge_number_beyond_limit_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("$" + "9" * 41 + ".00")
        self.assertIn("too large", str(ctx.exception))

    def test_negative_amount(self):
        self.assertEqual(evaluate("-$5.00 + $2.00"), "USD -3.00")

    def test_zero_amount(self):
        self.assertEqual(evaluate("$0.00 + $0.00"), "USD 0.00")
        self.assertEqual(evaluate("$5.00 * 0"), "USD 0.00")

    def test_rounding_half_up_on_division(self):
        self.assertEqual(evaluate("USD 10 / 3"), "USD 3.33")
        self.assertEqual(evaluate("USD 10 / 6"), "USD 1.67")
        # exactly half a cent rounds up, not to even
        self.assertEqual(evaluate("USD 0.05 / 2"), "USD 0.03")

    def test_rounding_half_up_on_multiplication(self):
        self.assertEqual(evaluate("USD 10.00 * 0.333"), "USD 3.33")

    def test_too_many_decimal_places_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("$10.005")
        self.assertIn("decimal places", str(ctx.exception))

    def test_comma_grouping_valid(self):
        self.assertEqual(evaluate("$1,234,567.89 + $0.11"), "USD 1234568.00")

    def test_comma_grouping_invalid(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("$12,34.56")
        self.assertIn("comma", str(ctx.exception))

    def test_mixed_currency_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("$10.00 + €5.00")
        self.assertIn("currency mismatch", str(ctx.exception))

    def test_money_plus_plain_number_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("$10.00 + 5")
        self.assertIn("plain number", str(ctx.exception))

    def test_money_times_money_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("$10.00 * $2.00")
        self.assertIn("multiply money by money", str(ctx.exception))

    def test_division_by_zero_money(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("$10.00 / 0")
        self.assertIn("division by zero", str(ctx.exception))

    def test_division_by_zero_scalar(self):
        with self.assertRaises(CalcError):
            evaluate("10 / 0")

    def test_money_ratio_same_currency(self):
        self.assertEqual(evaluate("$10.00 / $4.00"), "2.5")

    def test_unknown_currency_code_rejected(self):
        with self.assertRaises(CalcError) as ctx:
            evaluate("10 XYZ")
        self.assertIn("unknown currency", str(ctx.exception))

    def test_lowercase_currency_code_rejected(self):
        with self.assertRaises(CalcError):
            evaluate("10 usd")

    def test_symbol_without_number_rejected(self):
        with self.assertRaises(CalcError):
            evaluate("$ + $5.00")

    def test_jpy_zero_decimal_places(self):
        self.assertEqual(evaluate("¥100 + ¥23"), "JPY 123")
        with self.assertRaises(CalcError):
            evaluate("¥100.50")

    def test_kwd_three_decimal_places(self):
        self.assertEqual(evaluate("KWD 1.234 + KWD 1.001"), "KWD 2.235")
        with self.assertRaises(CalcError):
            evaluate("KWD 1.2345")

    def test_scalar_division_stops_at_20_places(self):
        self.assertEqual(evaluate("1 / 3"), "0.33333333333333333333")


if __name__ == "__main__":
    unittest.main()
