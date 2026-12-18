"""Core engine for the Precision calculator.

Two jobs:
  1. Money expressions with exact decimal arithmetic (never float).
  2. Date / date-range expressions in strict ISO 8601 form.

Every bad input raises CalcError with a specific message. Nothing here
prints, and nothing here should ever leak a traceback to the user.
"""

import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP, localcontext

from fractions import Fraction


class CalcError(Exception):
    """A user input problem, described in plain words."""


# ---------------------------------------------------------------- money

# Minor units (decimal places) per currency. Anything not listed here and
# not in KNOWN_CURRENCIES is rejected as an unknown currency code.
MINOR_UNITS = {
    "JPY": 0, "KRW": 0, "VND": 0, "CLP": 0,
    "BHD": 3, "KWD": 3, "OMR": 3, "JOD": 3,
}
KNOWN_CURRENCIES = {
    "USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD", "CNY",
    "INR", "KRW", "BRL", "MXN", "SEK", "NOK", "DKK", "PLN", "ZAR",
    "AED", "VND", "CLP", "BHD", "KWD", "OMR", "JOD", "SGD", "HKD",
}
SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY"}

MAX_INTEGER_DIGITS = 40      # reject absurd magnitudes, accept real ones
SCALAR_DIV_PLACES = 20       # scalar division results stop here (half-up)


def minor_units(code):
    return MINOR_UNITS.get(code, 2)


def _quantize_money(value, code):
    places = minor_units(code)
    quantum = Decimal(1).scaleb(-places)
    with localcontext() as ctx:
        ctx.prec = 100
        return value.quantize(quantum, rounding=ROUND_HALF_UP)


class Money:
    def __init__(self, amount, code):
        self.amount = amount          # Decimal, already quantized
        self.code = code

    def __repr__(self):
        return f"Money({self.amount}, {self.code!r})"


def format_money(money):
    places = minor_units(money.code)
    return f"{money.code} {money.amount:.{places}f}"


def format_scalar(value):
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("", "-0"):
        text = "0"
    return text


def _check_magnitude(int_part_text, original):
    digits = int_part_text.replace(",", "").lstrip("0")
    if len(digits) > MAX_INTEGER_DIGITS:
        raise CalcError(
            f"number too large: '{original}' has more than "
            f"{MAX_INTEGER_DIGITS} integer digits"
        )


def _parse_number_text(text, original):
    """Validate grouping commas and split a number into Decimal."""
    if "," in text:
        int_part = text.split(".")[0]
        if not re.fullmatch(r"\d{1,3}(,\d{3})+", int_part):
            raise CalcError(
                f"bad comma grouping in '{original}': "
                "commas must separate groups of three digits"
            )
    _check_magnitude(text.split(".")[0], original)
    return Decimal(text.replace(",", ""))


def make_money(number_text, code, original):
    if code not in KNOWN_CURRENCIES:
        raise CalcError(f"unknown currency code: '{code}'")
    value = _parse_number_text(number_text, original)
    frac = number_text.replace(",", "").split(".")
    places = minor_units(code)
    if len(frac) == 2 and len(frac[1]) > places:
        raise CalcError(
            f"too many decimal places for {code}: '{original}' has "
            f"{len(frac[1])}, {code} allows {places}"
        )
    return Money(_quantize_money(value, code), code)


# ------------------------------------------------------- money tokenizer

_TOKEN_RE = re.compile(
    r"""
      (?P<ws>\s+)
    | (?P<number>\d[\d,]*(?:\.\d+)?|\.\d+)
    | (?P<symbol>[$€£¥])
    | (?P<word>[A-Za-z]+)
    | (?P<op>[+\-*/()])
    | (?P<bad>.)
    """,
    re.VERBOSE,
)


class Token:
    def __init__(self, kind, text):
        self.kind = kind
        self.text = text

    def __repr__(self):
        return f"Token({self.kind}, {self.text!r})"


def tokenize(text):
    tokens = []
    pos = 0
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m:  # pragma: no cover - regex always matches something
            raise CalcError(f"cannot read character at position {pos}")
        pos = m.end()
        kind = m.lastgroup
        if kind == "ws":
            continue
        if kind == "bad":
            raise CalcError(f"unexpected character: '{m.group()}'")
        tokens.append(Token(kind, m.group()))
    return tokens


# --------------------------------------------------------- money parser

class _Parser:
    def __init__(self, tokens, original):
        self.tokens = tokens
        self.pos = 0
        self.original = original

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def next(self):
        tok = self.peek()
        self.pos += 1
        return tok

    def parse(self):
        if not self.tokens:
            raise CalcError("empty expression")
        value = self.expr()
        leftover = self.peek()
        if leftover is not None:
            raise CalcError(f"unexpected token: '{leftover.text}'")
        return value

    def expr(self):
        value = self.term()
        while True:
            tok = self.peek()
            if tok and tok.kind == "op" and tok.text in "+-":
                self.next()
                rhs = self.term()
                value = _add_sub(value, rhs, tok.text)
            else:
                return value

    def term(self):
        value = self.factor()
        while True:
            tok = self.peek()
            if tok and tok.kind == "op" and tok.text in "*/":
                self.next()
                rhs = self.factor()
                value = _mul_div(value, rhs, tok.text)
            else:
                return value

    def factor(self):
        tok = self.peek()
        if tok is None:
            raise CalcError("expression ends early: expected a value")
        if tok.kind == "op" and tok.text == "-":
            self.next()
            return _negate(self.factor())
        if tok.kind == "op" and tok.text == "+":
            self.next()
            return self.factor()
        if tok.kind == "op" and tok.text == "(":
            self.next()
            value = self.expr()
            closing = self.peek()
            if not (closing and closing.kind == "op" and closing.text == ")"):
                raise CalcError("missing closing parenthesis")
            self.next()
            return value
        if tok.kind == "op" and tok.text == ")":
            raise CalcError("unexpected closing parenthesis")
        return self.value()

    def value(self):
        tok = self.next()
        if tok.kind == "symbol":
            num = self.next()
            if num is None or num.kind != "number":
                raise CalcError(
                    f"currency symbol '{tok.text}' must be followed by a number"
                )
            return make_money(num.text, SYMBOLS[tok.text], tok.text + num.text)
        if tok.kind == "word":
            code = tok.text
            if code != code.upper() or len(code) != 3:
                raise CalcError(
                    f"bad currency code: '{code}' "
                    "(use a 3-letter uppercase code like USD)"
                )
            num = self.next()
            if num is None or num.kind != "number":
                raise CalcError(
                    f"currency code '{code}' must be followed by a number"
                )
            return make_money(num.text, code, code + " " + num.text)
        if tok.kind == "number":
            nxt = self.peek()
            if nxt is not None and nxt.kind == "word":
                self.next()
                code = nxt.text
                if code != code.upper() or len(code) != 3:
                    raise CalcError(
                        f"bad currency code: '{code}' "
                        "(use a 3-letter uppercase code like USD)"
                    )
                return make_money(tok.text, code, tok.text + " " + code)
            return _parse_number_text(tok.text, tok.text)
        raise CalcError(f"expected a value, found '{tok.text}'")


def _negate(value):
    if isinstance(value, Money):
        return Money(-value.amount, value.code)
    return -value


def _add_sub(a, b, op):
    sign = 1 if op == "+" else -1
    if isinstance(a, Money) and isinstance(b, Money):
        if a.code != b.code:
            raise CalcError(
                f"currency mismatch: cannot combine {a.code} and {b.code} "
                "(no exchange rates in this tool)"
            )
        return Money(_quantize_money(a.amount + sign * b.amount, a.code), a.code)
    if isinstance(a, Money) or isinstance(b, Money):
        raise CalcError("cannot combine money with a plain number")
    return a + sign * b


def _mul_div(a, b, op):
    if op == "*":
        if isinstance(a, Money) and isinstance(b, Money):
            raise CalcError("cannot multiply money by money")
        if isinstance(a, Money):
            return Money(_quantize_money(a.amount * b, a.code), a.code)
        if isinstance(b, Money):
            return Money(_quantize_money(a * b.amount, b.code), b.code)
        return a * b
    # division
    if isinstance(b, Money) and not isinstance(a, Money):
        raise CalcError("cannot divide a plain number by money")
    if isinstance(a, Money) and isinstance(b, Money):
        if a.code != b.code:
            raise CalcError(
                f"currency mismatch: cannot divide {a.code} by {b.code}"
            )
        if b.amount == 0:
            raise CalcError("division by zero")
        with localcontext() as ctx:
            ctx.prec = 60
            ratio = a.amount / b.amount
        quantum = Decimal(1).scaleb(-SCALAR_DIV_PLACES)
        return ratio.quantize(quantum, rounding=ROUND_HALF_UP)
    if isinstance(a, Money):
        if b == 0:
            raise CalcError("division by zero")
        return Money(_quantize_money(a.amount / b, a.code), a.code)
    if b == 0:
        raise CalcError("division by zero")
    with localcontext() as ctx:
        ctx.prec = 60
        result = a / b
    quantum = Decimal(1).scaleb(-SCALAR_DIV_PLACES)
    return result.quantize(quantum, rounding=ROUND_HALF_UP)


def eval_money(text):
    tokens = tokenize(text)
    with localcontext() as ctx:
        ctx.prec = 100
        value = _Parser(tokens, text).parse()
    if isinstance(value, Money):
        return format_money(value)
    return format_scalar(value)


# ---------------------------------------------------------------- dates

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SLASH_DATE_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}$")
_DATETIME_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})"
    r"(?::(\d{2})(?:\.(\d{1,6}))?)?"
    r"(Z|[+-]\d{2}:\d{2})?$"
)

MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def _is_leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def parse_date(text):
    text = text.strip()
    if _SLASH_DATE_RE.match(text):
        raise CalcError(
            f"ambiguous date: '{text}' — slash dates can mean month/day or "
            "day/month. Use ISO form YYYY-MM-DD"
        )
    if not _DATE_RE.match(text):
        raise CalcError(
            f"bad date: '{text}' — dates must be ISO form YYYY-MM-DD"
        )
    year, month, day = (int(p) for p in text.split("-"))
    if not 1 <= month <= 12:
        raise CalcError(f"invalid calendar date: month {month} does not exist")
    limit = MONTH_DAYS[month - 1] + (1 if month == 2 and _is_leap(year) else 0)
    if not 1 <= day <= limit:
        raise CalcError(
            f"invalid calendar date: {text} does not exist "
            f"({year}-{month:02d} has {limit} days)"
        )
    return date(year, month, day)


def parse_datetime(text):
    text = text.strip()
    m = _DATETIME_RE.match(text)
    if not m:
        if re.match(r"^\d{4}-\d{2}-\d{2}[T ]", text) and (
            "America/" in text or "Europe/" in text or "UTC" in text.split()[-1]
        ):
            raise CalcError("named timezones are not supported")
        raise CalcError(
            f"bad datetime: '{text}' — use ISO form "
            "YYYY-MM-DDTHH:MM[:SS] with an optional offset like +02:00 or Z"
        )
    year, month, day, hour, minute = (int(m.group(i)) for i in range(1, 6))
    second = int(m.group(6)) if m.group(6) else 0
    frac = m.group(7)
    micro = int(frac.ljust(6, "0")) if frac else 0
    offset = m.group(8)
    # validate the date part with the same messages as parse_date
    parse_date(f"{year:04d}-{month:02d}-{day:02d}")
    if hour > 23:
        raise CalcError(f"invalid time: hour {hour} does not exist (0-23)")
    if minute > 59:
        raise CalcError(f"invalid time: minute {minute} does not exist (0-59)")
    if second == 60:
        raise CalcError(
            "leap seconds are not supported: second 60 does not exist here"
        )
    if second > 60:
        raise CalcError(f"invalid time: second {second} does not exist (0-59)")
    tz = None
    if offset == "Z":
        tz = timezone.utc
    elif offset:
        sign = 1 if offset[0] == "+" else -1
        oh, om = int(offset[1:3]), int(offset[4:6])
        if om > 59:
            raise CalcError(f"invalid offset: '{offset}' minutes must be 0-59")
        if oh > 14 or (oh == 14 and om > 0):
            raise CalcError(
                f"invalid offset: '{offset}' is beyond the real range (-14:00 to +14:00)"
            )
        tz = timezone(sign * timedelta(hours=oh, minutes=om))
    return datetime(year, month, day, hour, minute, second, micro, tzinfo=tz)


def _looks_like_datetime(text):
    return "T" in text


def _add_months(d, months):
    total = (d.year * 12 + (d.month - 1)) + months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    if not 1 <= year <= 9999:
        raise CalcError("resulting date is out of range (year 1-9999)")
    limit = MONTH_DAYS[month - 1] + (1 if month == 2 and _is_leap(year) else 0)
    day = min(d.day, limit)  # clamp: Jan 31 + 1 month lands on Feb's last day
    if isinstance(d, datetime):
        return d.replace(year=year, month=month, day=day)
    return date(year, month, day)


def _add_duration(value, count, unit):
    unit = unit.lower().rstrip("s")
    try:
        if unit == "day":
            return value + timedelta(days=count)
        if unit == "week":
            return value + timedelta(weeks=count)
        if unit == "month":
            return _add_months(value, count)
        if unit == "year":
            return _add_months(value, count * 12)
        if unit == "hour":
            if not isinstance(value, datetime):
                raise CalcError("hours can only be added to a datetime, not a date")
            return value + timedelta(hours=count)
        if unit == "minute":
            if not isinstance(value, datetime):
                raise CalcError("minutes can only be added to a datetime, not a date")
            return value + timedelta(minutes=count)
        if unit == "second":
            if not isinstance(value, datetime):
                raise CalcError("seconds can only be added to a datetime, not a date")
            return value + timedelta(seconds=count)
    except OverflowError:
        raise CalcError("resulting date is out of range (year 1-9999)")
    raise CalcError(
        f"unknown unit: '{unit}' (use days, weeks, months, years, "
        "or hours/minutes/seconds for datetimes)"
    )


def _format_value(value):
    if isinstance(value, datetime):
        return value.isoformat()
    return value.isoformat()


def _eval_date_side(text):
    text = text.strip()
    if _looks_like_datetime(text):
        return parse_datetime(text)
    return parse_date(text)


def _eval_range(text):
    parts = text.split("..")
    if len(parts) != 2:
        raise CalcError("a range needs exactly one '..' between two dates")
    start = _eval_date_side(parts[0])
    end = _eval_date_side(parts[1])
    if isinstance(start, datetime) != isinstance(end, datetime):
        raise CalcError("range ends must both be dates or both be datetimes")
    if end < start:
        raise CalcError(
            f"range end before start: {parts[1].strip()} is before {parts[0].strip()}"
        )
    if isinstance(start, datetime):
        if (start.tzinfo is None) != (end.tzinfo is None):
            raise CalcError(
                "cannot mix a datetime with an offset and one without"
            )
        delta = end - start
        hours = Fraction(delta.days * 86400 + delta.seconds, 3600) + Fraction(
            delta.microseconds, 3600 * 1_000_000
        )
        return (
            f"{start.isoformat()}..{end.isoformat()}: "
            f"{_format_hours(hours)} hours"
        )
    days = (end - start).days
    return (
        f"{start.isoformat()}..{end.isoformat()}: "
        f"{days} days ({days + 1} inclusive)"
    )


def _format_hours(hours_fraction):
    dec = Decimal(hours_fraction.numerator) / Decimal(hours_fraction.denominator)
    dec = dec.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    return format_scalar(dec)


def _eval_between(kind, rest):
    m = re.match(r"^(.*?)\s+and\s+(.*)$", rest.strip(), re.IGNORECASE)
    if not m:
        raise CalcError(f"use: {kind} between <start> and <end>")
    a = _eval_date_side(m.group(1))
    b = _eval_date_side(m.group(2))
    if kind == "days":
        if isinstance(a, datetime) or isinstance(b, datetime):
            raise CalcError("'days between' needs plain dates, not datetimes")
        return f"{(b - a).days} days"
    # hours
    if not (isinstance(a, datetime) and isinstance(b, datetime)):
        raise CalcError("'hours between' needs datetimes, not plain dates")
    if (a.tzinfo is None) != (b.tzinfo is None):
        raise CalcError("cannot mix a datetime with an offset and one without")
    delta = b - a
    hours = Fraction(delta.days * 86400 + delta.seconds, 3600) + Fraction(
        delta.microseconds, 3600 * 1_000_000
    )
    return f"{_format_hours(hours)} hours"


_DATE_ARITH_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}(?:T\S+)?)\s*([+-])\s*(.+)$"
)
_COUNT_UNIT_RE = re.compile(r"^(-?\d+)\s+([A-Za-z]+)$")


def _eval_date_arith(text):
    m = _DATE_ARITH_RE.match(text)
    left = _eval_date_side(m.group(1))
    op = m.group(2)
    rhs = m.group(3).strip()
    cu = _COUNT_UNIT_RE.match(rhs)
    if cu:
        count = int(cu.group(1))
        if op == "-":
            count = -count
        return _format_value(_add_duration(left, count, cu.group(2)))
    # otherwise the right side should be a date/datetime: a difference
    right = _eval_date_side(rhs)
    if isinstance(left, datetime) != isinstance(right, datetime):
        raise CalcError("cannot subtract a date from a datetime or the reverse")
    if op == "+":
        raise CalcError("cannot add two dates together; add a count and a unit instead")
    delta = left - right
    if isinstance(left, datetime):
        if (left.tzinfo is None) != (right.tzinfo is None):
            raise CalcError("cannot mix a datetime with an offset and one without")
        hours = Fraction(delta.days * 86400 + delta.seconds, 3600) + Fraction(
            delta.microseconds, 3600 * 1_000_000
        )
        return f"{_format_hours(hours)} hours"
    return f"{delta.days} days"


# ------------------------------------------------------------- dispatch

def evaluate(text):
    """Evaluate one input line. Returns the result string.

    Raises CalcError with a specific message for any bad input.
    """
    if text is None:
        raise CalcError("empty input")
    stripped = text.strip()
    if not stripped:
        raise CalcError("empty input")
    lowered = stripped.lower()
    if _SLASH_DATE_RE.match(stripped):
        # must run before money parsing: 03/04/2026 would otherwise be
        # read as the division 03/04/2026
        raise CalcError(
            f"ambiguous date: '{stripped}' — slash dates can mean month/day "
            "or day/month. Use ISO form YYYY-MM-DD"
        )
    if ".." in stripped:
        return _eval_range(stripped)
    for kind in ("days", "hours"):
        prefix = f"{kind} between "
        if lowered.startswith(prefix):
            return _eval_between(kind, stripped[len(prefix):])
    if re.match(r"^\d{4}-", stripped):
        # anything starting YYYY- is treated as a date/datetime, never as
        # scalar subtraction; malformed ones get a date error below
        if _DATE_RE.match(stripped):
            return parse_date(stripped).isoformat()
        if _DATETIME_RE.match(stripped):
            return _format_value(parse_datetime(stripped))
        if _DATE_ARITH_RE.match(stripped):
            return _eval_date_arith(stripped)
        return _format_value(parse_datetime(stripped))
    return eval_money(stripped)
