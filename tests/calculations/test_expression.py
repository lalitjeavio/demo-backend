from decimal import Decimal

import pytest

from app.calculations.expression import evaluate_expression, format_decimal
from app.errors import DivisionByZeroError, InvalidExpressionError, ResultOutOfRangeError


def calc(expression: str) -> str:
    return format_decimal(evaluate_expression(expression))


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2+3*4", "14"),
        ("10-4/2", "8"),
        ("2*3+4", "10"),
        ("200+10%", "220"),
        ("200-10%", "180"),
        ("200*10%", "20"),
        ("200/10%", "2000"),
        ("50%", "0.5"),
        ("5+3*10%", "5.3"),
        ("2*100+10%", "220"),
        ("100+10%+10%", "121"),
        ("2*3+10%", "6.6"),
        ("0.1+0.2", "0.3"),
        (".5+1", "1.5"),
        ("1/3", "0.3333333333"),
        ("-5+3", "-2"),
        ("5*-3", "-15"),
        ("5--3", "8"),
        ("-5+10%", "-5.5"),
        ("999999999999999", "999999999999999"),
        ("-0.00000000001+0", "0"),
        ("0*-5", "0"),
    ],
)
def test_valid_expressions(expression, expected):
    assert calc(expression) == expected


@pytest.mark.parametrize(
    "expression",
    [
        "5+",
        "+",
        "-",
        "1..2",
        "1.2.3",
        "5**2",
        "%5",
        "5%%",
        "5%5",
        "1234567890123456",
        "5.",
        "",
        "2 + 3",
        "4+-",
    ],
)
def test_malformed_input_is_invalid_expression(expression):
    with pytest.raises(InvalidExpressionError):
        evaluate_expression(expression)


@pytest.mark.parametrize("expression", ["1/0", "5/0%", "0/0", "2*3/0"])
def test_division_by_zero(expression):
    with pytest.raises(DivisionByZeroError):
        evaluate_expression(expression)


@pytest.mark.parametrize("expression", ["999999999999999+1", "999999999999999*999999999999999"])
def test_result_at_or_above_1e15_is_out_of_range(expression):
    with pytest.raises(ResultOutOfRangeError):
        evaluate_expression(expression)


def test_format_decimal_never_uses_exponent_or_trailing_zeros():
    assert format_decimal(Decimal("1E+2")) == "100"
    assert format_decimal(Decimal("0.3000000000")) == "0.3"
    assert format_decimal(Decimal("-0E-10")) == "0"
