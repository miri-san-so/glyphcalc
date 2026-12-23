"""Substitution mappings the GlyphCalc program defines but no input can ever make fire.

test_coverage.py asserts, per top-level lookup, that observed U unreachable == defined and that
observed n unreachable is empty. So every entry here is a claim "no input produces this mapping" with a
one-line proof, and a corpus line that does produce one fails the test: the claim is wrong.

The mappings are grouped by rule family and generated from the glyph naming patterns instead of
being listed one by one. Glyph names are those of the compiled font (see glyph_inventory.py).

Families (lookup: input -> output, why it cannot happen):
  CONFIRM  aT{d}_N -> aV{d}                the tag of an operand's N-th digit has no valid digit to its left
  LOCAL    dx{b} -> sg..P                  a column where A is exhausted never follows a decided-positive sign
  MUL_CSA  xf{K}_a_b -> xs{K}_lo_hi        carry-in sum lo + hi of a cell can not exceed 9 + a
  ZEROS    ra0_1 -> bq                     a zero digit with carry-out is never a leading zero
  ZEROS    rs0_1 -> hMinus                 a decided-positive column is never followed by a negative one
  ZEROS    <state> -> dead                 RIPPLE rewrites every state but the ones after an overflow
  SEAL     hErr / hMinus / hRem -> sealed  these glyphs are never the last result glyph
  REVEAL   hsErr -> resErr                 hErr is never sealed (see SEAL)
  REVEAL   hs{x} -> h{x}  (re-hide, D50)   needs SEAL stopped inside an expression: only an ops abort (12.0-15.1)
                                           or a refused nested call (<= 11.x) does that, and this corpus never
                                           aborts. ABORT-ONLY, not impossible: tests/test_abort_engines.py
                                           exercises it (without it, blocks stay on 2.6.4 and 14.2.1)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402,F401  (puts src/ on the path)
import constants  # noqa: E402
import glyph_inventory as inventory  # noqa: E402

LOOKUP_CONFIRM = constants.LOOKUP_CONFIRM
LOOKUP_LOCAL = constants.LOOKUP_LOCAL
LOOKUP_MUL_CSA = constants.LOOKUP_MUL_CSA
LOOKUP_ZEROS = constants.LOOKUP_ZEROS
LOOKUP_SEAL = constants.LOOKUP_SEAL
LOOKUP_REVEAL = constants.LOOKUP_REVEAL
GLYPH_DEAD = inventory.GLYPH_DEAD
GLYPH_BLANK = "bq"
TAG_NAME_TEMPLATE = "aT{digit}_{position}"
VALID_NAME_TEMPLATE = "aV{digit}"
EXHAUSTED_DIFFERENCE_TEMPLATE = "dx{digit}"
FILLED_TEMPLATE = "xf{kind}_{a_value}_{b_value}"
SUM_TEMPLATE = "xs{kind}_{low}_{high}"
SUM_STATE_TEMPLATE = "s{total}"
SUM_EXHAUSTED_TEMPLATE = "sx{digit}"
RIPPLE_ADD_TEMPLATE = "ra{digit}_{carry}"
RIPPLE_SUB_TEMPLATES = ("rs{digit}_{borrow}", "rn{digit}_{borrow}")
ADD_ZERO_WITH_CARRY = "ra0_1"
SUB_ZERO_POSITIVE_WITH_BORROW = "rs0_1"
MAX_CARRY_IN_ABOVE_A = 9
MAX_COLUMN_SUM = 18
RADIX = constants.RADIX

WHY_CONFIRM = ("a tag at position N is the farthest digit of an N-digit operand; its left neighbour is the reverted "
               "overflow digit or a non-digit, never a confirmed operand digit, so only the first-digit rule applies")
WHY_LOCAL = ("columns above A's top digit are all to the left of the columns that hold A digits, so every column "
             "left of a dx is dx, stop or both-exhausted: the sign there is undecided or negative, never positive")
WHY_CSA = ("high(j,k) <= a_k by induction over the rows (h0 = floor(a*b/10) <= a; h' <= a gives "
           "floor((9 + 9a + a) / 10) = a) and low <= 9, so lo + hi <= 9 + a, while this mapping needs more")
WHY_ZERO_CARRY = ("a zero digit with carry-out feeds the column to its left, whose result is nonzero or again a "
                  "zero with carry-out, up to the top rod ra1_0: the blank/'=' left context never matches")
WHY_ZERO_BORROW = ("sign is decided left to right and stays: a decided-positive column (rs) is never followed by "
                   "a negative column (rn), and hMinus needs an rn digit after the zero")
WHY_DEAD_ADD = ("RIPPLE (Type 8, no context) rewrites every sum state, sx{b} and sxx before ZEROS runs, so none "
                "can follow the dead top rod")
WHY_DEAD_SUB_STATES = ("after an overflowed + / - top rod one operand covers every lower column, so LOCAL's "
                       "left context (stop, both-exhausted, sign) never matches; RIPPLE rewrites every sign "
                       "state, so none of these reach ZEROS")
WHY_DEAD_RIPPLE_SUB = ("an overflowed subtraction never gets a sign (LOCAL cannot start), so RIPPLE never "
                       "produces rs / rn digits there")
WHY_DEAD_BOTH_EXHAUSTED = ("RIPPLE rewrites both-exhausted rods straight to the blank; and with one operand "
                           "longer than W no column has both operands exhausted")
WHY_SEAL_LAST = ("{glyph} is always followed by a result glyph ({reason}), so it is never the last result "
                 "glyph, which is the only one SEAL turns into a visible glyph")
WHY_ERR_LAST = ("division by zero ends in hErr (eqD0 -> eqD0 hErr), and no sealable glyph can follow it: a "
                "digit after '=' guards the '=', so hErr is always last and never takes the sealed form")
WHY_REVEAL = "hsErr only exists if hErr is sealed, which never happens (see SEAL)"
WHY_REHIDE = ("abort-only (D50): a sealed glyph has a hidden right neighbour only when SEAL stopped inside its "
              "expression, i.e. after an ops abort (HarfBuzz 12.0-15.1) or a refused nested call (<= 11.x); "
              "an unaborted shaping seals every result to its END. Exercised by tests/test_abort_engines.py")


def signed_glyph_names():
    """Return every LOCAL sign-state glyph name (sg + signed difference + P or M)."""
    try:
        return [inventory.signed_difference_glyph(value, sign) for sign in inventory.SIGNS
                for value in inventory.signed_range()]
    except Exception as error:
        raise RuntimeError(f"signed_glyph_names failed: {error}") from error


def confirm_family(max_digits):
    """Return CONFIRM aT{d}_N -> aV{d} (N = the widest position tag).

    Args:
        max_digits: N.
    """
    try:
        return {(TAG_NAME_TEMPLATE.format(digit=digit, position=max_digits),
                 (VALID_NAME_TEMPLATE.format(digit=digit),)): WHY_CONFIRM for digit in range(RADIX)}
    except Exception as error:
        raise RuntimeError(f"confirm_family failed: {error}") from error


def local_family():
    """Return LOCAL dx{b} -> the decided-positive sign glyph of the difference -b."""
    try:
        return {(EXHAUSTED_DIFFERENCE_TEMPLATE.format(digit=digit),
                 (inventory.signed_difference_glyph(-digit, inventory.SIGN_POSITIVE),)): WHY_LOCAL
                for digit in range(RADIX)}
    except Exception as error:
        raise RuntimeError(f"local_family failed: {error}") from error


def csa_family():
    """Return MUL_CSA xf{K}_a_b -> xs{K}_lo_hi for every carry-in sum lo + hi above 9 + a."""
    try:
        family = {}
        for kind in constants.MUL_CELL_KINDS:
            for a_value in range(RADIX):
                for b_value in range(RADIX):
                    for carry_in in range(MAX_CARRY_IN_ABOVE_A + a_value + 1, MAX_COLUMN_SUM + 1):
                        total = a_value * b_value + carry_in
                        family[(FILLED_TEMPLATE.format(kind=kind, a_value=a_value, b_value=b_value),
                                (SUM_TEMPLATE.format(kind=kind, low=total % RADIX, high=total // RADIX),))] = WHY_CSA
        return family
    except Exception as error:
        raise RuntimeError(f"csa_family failed: {error}") from error


def zeros_family():
    """Return the ZEROS mappings that no input reaches (zeros with carry or borrow, states after 'dead')."""
    try:
        family = {(ADD_ZERO_WITH_CARRY, (GLYPH_BLANK,)): WHY_ZERO_CARRY,
                  (SUB_ZERO_POSITIVE_WITH_BORROW, (inventory.HIDDEN_MINUS,)): WHY_ZERO_BORROW}
        dead = (GLYPH_DEAD,)
        for total in range(inventory.MAX_ADD_SUM + 1):
            family[(SUM_STATE_TEMPLATE.format(total=total), dead)] = WHY_DEAD_ADD
        for digit in range(RADIX):
            family[(SUM_EXHAUSTED_TEMPLATE.format(digit=digit), dead)] = WHY_DEAD_ADD
        family[(inventory.BOTH_EXHAUSTED[constants.OPERATOR_ADD], dead)] = WHY_DEAD_ADD
        family[(inventory.BOTH_EXHAUSTED[constants.OPERATOR_SUB], dead)] = WHY_DEAD_BOTH_EXHAUSTED
        for glyph_name in signed_glyph_names() + [inventory.GLYPH_SIGN_UNDECIDED]:
            family[(glyph_name, dead)] = WHY_DEAD_SUB_STATES
        for template in RIPPLE_SUB_TEMPLATES:
            for digit in range(RADIX):
                for borrow in range(2):
                    family[(template.format(digit=digit, borrow=borrow), dead)] = WHY_DEAD_RIPPLE_SUB
        return family
    except Exception as error:
        raise RuntimeError(f"zeros_family failed: {error}") from error


def seal_family():
    """Return the SEAL and REVEAL mappings of result glyphs that are never the last or never sealed, and
    REVEAL's abort-only re-hide mappings (D50)."""
    try:
        seal = {
            (inventory.HIDDEN_ERROR, (inventory.HIDDEN_TO_SEALED[inventory.HIDDEN_ERROR],)): WHY_ERR_LAST,
            (inventory.HIDDEN_MINUS, (inventory.VISIBLE_MINUS,)): WHY_SEAL_LAST.format(
                glyph=inventory.HIDDEN_MINUS, reason="the first nonzero digit of the magnitude"),
            (inventory.HIDDEN_REMAINDER, (inventory.VISIBLE_REMAINDER,)): WHY_SEAL_LAST.format(
                glyph=inventory.HIDDEN_REMAINDER, reason="the nonzero remainder digit"),
        }
        reveal = {(inventory.HIDDEN_TO_SEALED[inventory.HIDDEN_ERROR], (inventory.VISIBLE_ERROR,)): WHY_REVEAL}
        for hidden_name, sealed_name in inventory.HIDDEN_TO_SEALED.items():
            reveal[(sealed_name, (hidden_name,))] = WHY_REHIDE
        return seal, reveal
    except Exception as error:
        raise RuntimeError(f"seal_family failed: {error}") from error


def unreachable_mappings(max_digits):
    """Return {lookup name: {(input glyph, output glyph tuple): one-line justification}}.

    Args:
        max_digits: N of the font (the widest operand position tag).
    """
    try:
        seal, reveal = seal_family()
        return {
            LOOKUP_CONFIRM: confirm_family(int(max_digits)),
            LOOKUP_LOCAL: local_family(),
            LOOKUP_MUL_CSA: csa_family(),
            LOOKUP_ZEROS: zeros_family(),
            LOOKUP_SEAL: seal,
            LOOKUP_REVEAL: reveal,
        }
    except Exception as error:
        raise RuntimeError(f"unreachable_mappings failed: {error}") from error
