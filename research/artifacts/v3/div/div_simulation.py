#!/usr/bin/env python3
"""Cell-level simulation of the v3 division grid arithmetic (research/v3-research.md §1.2).

Usage:
    python3 research/artifacts/v3/div/div_simulation.py

Runs, for K in (1, 2, 3, 4, 8), 20,000 random A / B (A up to 20 digits, B up to K digits) and every
A < 200 with every B < min(10^K, 120), and checks the grid's quotient and remainder against divmod.
Each phase has rows 8B (subtract), +-4B, +-2B, +-B (subtract if the row before is >= 0, else add)
and a correction row (add B if row 4 is negative). Rows hold K+2 ten's-complement digits; a row is
negative when its top digit is >= 5; carries are signed and must stay in [-8, 8] (the grid's glyph
classes assume this), and every quotient digit must be in 0..9.
"""

import random

TRIAL_WEIGHTS = (8, 4, 2, 1)
RADIX = 10
NEGATIVE_TOP_DIGIT = 5
CARRY_LIMIT = 8
RANDOM_SEED = 5
RANDOM_CASES = 20000
DIVISOR_DIGIT_COUNTS = (1, 2, 3, 4, 8)
MAX_DIVIDEND_DIGITS = 20
EXHAUSTIVE_DIVIDEND_LIMIT = 200
EXHAUSTIVE_DIVISOR_LIMIT = 120


def apply_row(previous_digits, divisor_digits, weight, operation_sign, width):
    """Apply one row, x + operation_sign * weight * b, digit by digit with a signed carry.

    Args:
        previous_digits: the row before, least significant digit first.
        divisor_digits: B, least significant digit first, width digits.
        weight: the row's weight (8, 4, 2 or 1).
        operation_sign: -1 subtract, +1 add, 0 copy.
        width: K+2.
    """
    try:
        digits = []
        carry = 0
        for column in range(width):
            total = previous_digits[column] + operation_sign * weight * divisor_digits[column] + carry
            digit = total % RADIX
            carry = (total - digit) // RADIX
            if not -CARRY_LIMIT <= carry <= CARRY_LIMIT:
                raise ValueError(f"carry {carry} out of range")
            digits.append(digit)
        return digits
    except Exception as error:
        raise RuntimeError(f"apply_row failed: {error}") from error


def is_negative(digits):
    """Return True if the ten's-complement row is negative (top digit >= 5).

    Args:
        digits: row digits, least significant first.
    """
    try:
        return digits[-1] >= NEGATIVE_TOP_DIGIT
    except Exception as error:
        raise RuntimeError(f"is_negative failed: {error}") from error


def grid_divide(dividend, divisor, divisor_digit_count):
    """Divide as the grid does; return (quotient, remainder).

    Args:
        dividend: A >= 0.
        divisor: B >= 1 with at most divisor_digit_count digits.
        divisor_digit_count: K.
    """
    try:
        width = divisor_digit_count + 2
        divisor_digits = [(divisor // RADIX ** column) % RADIX for column in range(width)]
        remainder_digits = [0] * width
        quotient = 0
        for dividend_char in str(dividend):
            if remainder_digits[-1] != 0:
                raise ValueError("remainder overflows its row")
            digits = apply_row([int(dividend_char)] + remainder_digits[:-1], divisor_digits,
                               TRIAL_WEIGHTS[0], -1, width)
            partial = TRIAL_WEIGHTS[0]
            for weight in TRIAL_WEIGHTS[1:]:
                negative = is_negative(digits)
                digits = apply_row(digits, divisor_digits, weight, 1 if negative else -1, width)
                partial += -weight if negative else weight
            negative = is_negative(digits)
            digits = apply_row(digits, divisor_digits, 1, 1 if negative else 0, width)
            if is_negative(digits):
                raise ValueError("correction row left a negative remainder")
            quotient_digit = partial - (1 if negative else 0)
            if not 0 <= quotient_digit < RADIX:
                raise ValueError(f"quotient digit {quotient_digit}")
            quotient = quotient * RADIX + quotient_digit
            remainder_digits = digits
        remainder = sum(digit * RADIX ** column for column, digit in enumerate(remainder_digits))
        return quotient, remainder
    except Exception as error:
        raise RuntimeError(f"grid_divide({dividend}, {divisor}, K={divisor_digit_count}) failed: {error}") from error


def main():
    """Run the random and exhaustive checks; print ok."""
    try:
        random_source = random.Random(RANDOM_SEED)
        for divisor_digit_count in DIVISOR_DIGIT_COUNTS:
            for _ in range(RANDOM_CASES):
                divisor = random_source.randint(1, RADIX ** random_source.randint(1, divisor_digit_count) - 1)
                dividend = random_source.randint(0, RADIX ** random_source.randint(1, MAX_DIVIDEND_DIGITS) - 1)
                if grid_divide(dividend, divisor, divisor_digit_count) != divmod(dividend, divisor):
                    raise ValueError(f"mismatch {dividend} / {divisor}")
            for dividend in range(EXHAUSTIVE_DIVIDEND_LIMIT):
                for divisor in range(1, min(RADIX ** divisor_digit_count, EXHAUSTIVE_DIVISOR_LIMIT)):
                    if grid_divide(dividend, divisor, divisor_digit_count) != divmod(dividend, divisor):
                        raise ValueError(f"mismatch {dividend} / {divisor}")
        print("ok")
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
