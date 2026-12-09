import re
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

from app.errors import DivisionByZeroError, InvalidExpressionError, ResultOutOfRangeError

MAX_NUMBER_DIGITS = 15
RESULT_LIMIT = Decimal(10) ** 15
RESULT_PLACES = Decimal("1e-10")
PRECISION = 28
PERCENT_DIVISOR = Decimal(100)
OPERATORS = "+-*/%"

_NUMBER = re.compile(r"^(\d+(\.\d+)?|\.\d+)$")
_TOKEN = re.compile(r"[0-9.]+|[+\-*/%]")


def _tokenize(expression: str) -> list[str]:
    tokens = _TOKEN.findall(expression)
    if not expression or "".join(tokens) != expression:
        raise InvalidExpressionError()
    for token in tokens:
        if token in OPERATORS:
            continue
        if not _NUMBER.match(token) or len(token.replace(".", "")) > MAX_NUMBER_DIGITS:
            raise InvalidExpressionError()
    return tokens


class _Parser:
    def __init__(self, tokens: list[str]) -> None:
        self._tokens = tokens
        self._position = 0

    def parse(self) -> Decimal:
        value = self._parse_expression()
        if self._peek() is not None:
            raise InvalidExpressionError()
        return value

    def _peek(self) -> str | None:
        return self._tokens[self._position] if self._position < len(self._tokens) else None

    def _advance(self) -> str:
        token = self._tokens[self._position]
        self._position += 1
        return token

    def _parse_factor(self) -> tuple[Decimal, bool]:
        """'-'? number '%'? -> (signed number, has_percent)."""
        negative = self._peek() == "-"
        if negative:
            self._advance()
        token = self._peek()
        if token is None or token in OPERATORS:
            raise InvalidExpressionError()
        number = Decimal(self._advance())
        if negative:
            number = -number
        has_percent = self._peek() == "%"
        if has_percent:
            self._advance()
        return number, has_percent

    @staticmethod
    def _divide(left: Decimal, right: Decimal) -> Decimal:
        if right == 0:
            raise DivisionByZeroError()
        return left / right

    def _operand(self) -> Decimal:
        number, has_percent = self._parse_factor()
        return number / PERCENT_DIVISOR if has_percent else number

    def _parse_term(self) -> tuple[Decimal, Decimal | None]:
        number, has_percent = self._parse_factor()
        value = number / PERCENT_DIVISOR if has_percent else number
        percent_base = number if has_percent else None
        while self._peek() in ("*", "/"):
            operator = self._advance()
            operand = self._operand()
            value = value * operand if operator == "*" else self._divide(value, operand)
            percent_base = None
        return value, percent_base

    def _parse_expression(self) -> Decimal:
        total, _ = self._parse_term()
        while self._peek() in ("+", "-"):
            operator = self._advance()
            term_value, percent_base = self._parse_term()
            if percent_base is not None:
                addend = total * percent_base / PERCENT_DIVISOR
            else:
                addend = term_value
            total = total + addend if operator == "+" else total - addend
        return total


def _check_range(value: Decimal) -> None:
    if abs(value) >= RESULT_LIMIT:
        raise ResultOutOfRangeError()


def evaluate_expression(expression: str) -> Decimal:
    tokens = _tokenize(expression)
    with localcontext() as context:
        context.prec = PRECISION
        value = _Parser(tokens).parse()
        _check_range(value)
        value = value.quantize(RESULT_PLACES, rounding=ROUND_HALF_EVEN)
        _check_range(value)
        return Decimal(0) if value == 0 else value


def format_decimal(value: Decimal) -> str:
    if value == 0:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text
