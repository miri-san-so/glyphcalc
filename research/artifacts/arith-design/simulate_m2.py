"""Pure-Python simulation of the M2 carry-save schoolbook pass semantics (design check, not a font)."""

import random


def simulate_product(first_operand, second_operand, max_digits):
    """Run BCAST/FETCH/MAC rounds plus RESOLVE exactly as specified; return the integer product."""
    try:
        digits_a = [int(character) for character in str(first_operand).zfill(max_digits)]
        digits_b = [int(character) for character in str(second_operand).zfill(max_digits)]
        slot_count = 2 * max_digits
        accumulator_digits = [0] * slot_count
        pending_carries = [0] * slot_count
        for round_index in range(max_digits):
            multiplier_digit = digits_b[max_digits - 1 - round_index]
            old_carries = list(pending_carries)
            for slot_index in range(slot_count):
                column = slot_count - 1 - slot_index
                source_index = column - round_index
                product = 0
                if 0 <= source_index < max_digits:
                    product = digits_a[max_digits - 1 - source_index] * multiplier_digit
                right_carry = old_carries[slot_index + 1] if slot_index + 1 < slot_count else 0
                total = accumulator_digits[slot_index] + product + right_carry
                assert total <= 99
                accumulator_digits[slot_index], pending_carries[slot_index] = total % 10, total // 10
        result_digits = [0] * slot_count
        transfer = 0
        for slot_index in range(slot_count - 1, -1, -1):
            total = accumulator_digits[slot_index] + transfer
            result_digits[slot_index] = total % 10
            transfer = pending_carries[slot_index] + total // 10
            assert transfer <= 10
        assert transfer == 0
        return int("".join(map(str, result_digits)))
    except Exception as error:
        raise RuntimeError("simulation failed") from error


if __name__ == "__main__":
    random_source = random.Random(1)
    for max_digits in (1, 2, 5, 10, 20, 50):
        trials = 2000
        for _ in range(trials):
            first = random_source.randrange(10 ** max_digits)
            second = random_source.randrange(10 ** max_digits)
            if random_source.random() < 0.1:
                first, second = 10 ** max_digits - 1, 10 ** max_digits - 1
            assert simulate_product(first, second, max_digits) == first * second, (first, second)
        print(f"N={max_digits}: {trials}/{trials} simulated products correct")
