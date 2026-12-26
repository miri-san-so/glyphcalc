"""Substitution mappings the GlyphCalc program defines but no input can ever make fire.

test_coverage.py asserts, per top-level lookup, that observed U unreachable == defined and that
observed n unreachable is empty. So every entry here is a claim "no input produces this mapping" with a
one-line proof, and a corpus line that does produce one fails the test: the claim is wrong.

The mappings are grouped by rule family and generated from the glyph naming patterns instead of
being listed one by one. Glyph names are those of the compiled font (see glyph_inventory.py).

Families (lookup: input -> output, why it cannot happen):
  CONFIRM  aT{d}_N -> aV{d}                the tag of an operand's N-th digit has no valid digit to its left
  CONFIRM  xT{M}_d / xI{M}_d / ptT{M} -> cd{M}H_d / cp{M}H
                                           operand M of a chain has no operator to its left (D-SYNTAX)
  FETCH_t, NORMALIZE, LOCAL                the chain column model of coverage_chain.py (D-CHAIN): rod states
                                           that never exist before a pass, steps no column takes, column
                                           sums with impossible carries, impossible left contexts
  MUL_CSA  xf{K}_a_b -> xs{K}_lo_hi        ripple grid (v3.4): carry-in d + c of a cell can not exceed
                                           9 + b (9 for a tail, kind Q); csa grid (v3.3): lo + hi can not exceed 9 + a
  MUL_XB_p, MUL_ACC_p, MUL_SHIFT_p         register (v4, D67, the default): the model of coverage_mul_register.py: at
                                           place 0 every running digit is 0 and a carry-in is at most x - 1; at place
                                           p >= 1 a carry-in is at most x; MUL_SHIFT_p's cells come from the exhaustive
                                           searches of places 0 and 1 and, from place 2 on, the arithmetic bound
  RIPPLE   pU -> pRP1 / pRM1               the first non-zero digit right of an undecided point never borrows
  ZEROS    rs0_{b} -> hMinus               a decided-positive column is never followed by a negative one
  ZEROS    pRU1 -> *                       RIPPLE never writes pRU1
  SEAL     hErr / hMinus / hRem / hPoint -> sealed  these glyphs are never the last result glyph
  SEAL     hDivPt{r} -> resDivPt{r}        a division point is always followed by its fraction (D55)
  SEAL     hBar{v} -> hsBar{v}             a barred digit that only ever ends a repetend (3, 6: 1/3, 2/3,
                                           1/6, 5/6 ...) is never followed by another result glyph (D55)
  REVEAL   hsErr -> resErr                 hErr is never sealed (see SEAL)
  REVEAL   hsBar{v} -> resBar{v}           the same barred digits are never sealed (D55)
  REVEAL   hs{x} -> h{x}  (re-hide, D50)   needs SEAL stopped inside an expression: only an ops abort (12.0-15.1)
                                           or a refused nested call (<= 11.x) does that, and this corpus never
                                           aborts. ABORT-ONLY, not impossible: tests/test_abort_engines.py
                                           exercises it (without it, blocks stay on 2.6.4 and 14.2.1)
  KDIV_*, ZEROS, CONFIRM, PAD, SEAL, REVEAL  (multi-digit division build only, v3 item 2.1): the grid model
                                           and claim families of coverage_div.py; the barred-digit families above
                                           then also count the grid's decimals (every divisor up to K digits)
  KDIV_COPY  kdslot{t} / kd2slot{t} -> kdnull  (v3.3 null pre-pass) the fail-closed net behind KDIV_NULLS: only a
                                           budget cut inside KDIV_NULLS, a refused nested call (<= 11.x) or an engine
                                           that skips the pass leaves a raw slot past A. ABORT-ONLY, not impossible
  KDIV_NULLS kdslot1 / kd2slot1 -> kdnull  slot 1 reads A's last digit (|A| >= 1), so it is never null
  (v3.3 shared grid: kd2slot{t} -> kd2cp{v} / kd2cpL{v} and the CASCADE dummies kd2x / kd2xF are model mappings,
  so they are witnessed, not claimed; coverage_div.record_slots and shared_dummy_mappings)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402  (puts src/ on the path; decimal_quotient for the D55 claims)
import constants  # noqa: E402
import coverage_chain  # noqa: E402
import coverage_div  # noqa: E402
import coverage_mul_register  # noqa: E402
import coverage_serial  # noqa: E402
import glyph_inventory as inventory  # noqa: E402

LOOKUP_CONFIRM = constants.LOOKUP_CONFIRM
LOOKUP_MUL_CSA = constants.LOOKUP_MUL_CSA
LOOKUP_RIPPLE = constants.LOOKUP_RIPPLE
LOOKUP_ZEROS = constants.LOOKUP_ZEROS
LOOKUP_SEAL = constants.LOOKUP_SEAL
LOOKUP_REVEAL = constants.LOOKUP_REVEAL
GLYPH_DEAD = inventory.GLYPH_DEAD
TAG_NAME_TEMPLATE = "aT{digit}_{position}"
VALID_NAME_TEMPLATE = "aV{digit}"
FILLED_TEMPLATE = "xf{kind}_{a_value}_{b_value}"
SUM_TEMPLATE = "xs{kind}_{low}_{high}"
MAX_CARRY_IN_ABOVE_A = 9
MAX_COLUMN_SUM = 18
RADIX = constants.RADIX

WHY_CONFIRM = ("a tag at position N is the farthest digit of an N-digit operand; its left neighbour is the reverted "
               "overflow digit or a non-digit, never a confirmed operand digit, so only the first-digit rule applies")
WHY_CONFIRM_LEFTMOST = ("operand M is the leftmost operand of a chain: no operator stands left of it, so no "
                        "hyphen-signed digit or point of operand M ever exists for the continuation rules")
WHY_CSA = ("high(j,k) <= a_k by induction over the rows (h0 = floor(a*b/10) <= a; h' <= a gives "
           "floor((9 + 9a + a) / 10) = a) and low <= 9, so lo + hi <= 9 + a, while this mapping needs more")
# v3.4 (research/mul-ripple.md section 2): the ripple grid's cell adds d (previous row's digit) and c (the right
# neighbour's carry). Replaces WHY_CSA for a ripple build; a `--mul-grid csa` build keeps the v3.3 claims.
WHY_MUL_RIPPLE = ("carry(j, k') <= b_j by induction along the row (the tail's carry-in is 0; c' <= b gives "
                  "s' <= 9 + 9b + b, so c = floor(s'/10) <= b) and d <= 9, so d + c <= 9 + b, while this mapping "
                  "needs more")
WHY_MUL_RIPPLE_TAIL = ("a tail (k' = 0, kind Q) reads the previous row's head or '=' as its right neighbour: "
                       "carry-in 0, so d + c = d <= 9, while this mapping needs more")
MAX_RIPPLE_CARRY_IN = 18
WHY_RIPPLE_POINT = ("pU means every integer column is zero; the first non-zero column right of the point is decided "
                    "by its own sign, so |digit| - borrow >= 0 and it never borrows (zero columns become rs0_0 or rnz)")
WHY_ZERO_BORROW = ("sign is decided left to right and stays: a decided-positive column (rs) is never followed by "
                   "a negative column (rn) or a negative point, and hMinus needs one after the zero")
WHY_POINT_BORROW = "RIPPLE turns pU into pRU0, pRM* or pRP*: pRU1 is never written"
WHY_SEAL_LAST = ("{glyph} is always followed by a result glyph ({reason}), so it is never the last result "
                 "glyph, which is the only one SEAL turns into a visible glyph")
WHY_ERR_LAST = ("division by zero ends in hErr (eqD0 -> eqD0 hErr), and no sealable glyph can follow it: a "
                "digit after '=' guards the '=', so hErr is always last and never takes the sealed form")
WHY_TIER1_OVERFLOW_DEAD = ("ovf1 (tiered rods) is replaced by EXPAND, a forward Type 2 pass with no condition, in "
                           "every expression; it can reach ZEROS only if shaping stopped before EXPAND (an abort or "
                           "the output cap), which this corpus never does. ABORT-ONLY, not impossible: RT6-A's max_len "
                           "sweep stops inside EXPAND and shows no result there")
WHY_REVEAL = "hsErr only exists if hErr is sealed, which never happens (see SEAL)"
WHY_POINT_LAST = ("a result point is followed by its fraction digits (a point with no fraction digit after it "
                  "is the blank bq), so hPoint is never the last result glyph")
WHY_DIVISION_POINT_LAST = ("REM_INSERT writes the division point (D55) only for a nonzero remainder r, and always "
                           "together with the 1..6 fraction digits of r/d after it, so it is never the last result glyph")
WHY_BARRED_ONLY_LAST = ("in every repetend of r/d (d = 2..9) this barred digit occurs only as the last digit (the test "
                        "oracle's number theory, enumerated over all 36 pairs), so no result glyph follows it and SEAL "
                        "always writes it as the visible END, never in its sealed form")
WHY_BARRED_NEVER_SEALED = "this barred digit is never sealed (see SEAL), so REVEAL has nothing to uncover"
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
    """Return CONFIRM aT{d}_N -> aV{d} (N = the widest position tag) and the chain's operand-M hyphen tags.

    Args:
        max_digits: N.
    """
    try:
        family = {(TAG_NAME_TEMPLATE.format(digit=digit, position=max_digits),
                   (VALID_NAME_TEMPLATE.format(digit=digit),)): WHY_CONFIRM for digit in range(RADIX)}
        leftmost = constants.DEFAULT_CHAIN_OPERANDS
        for digit in range(RADIX):
            target = (inventory.confirmed_digit(leftmost, inventory.TERM_HYPHEN, digit),)
            family[(inventory.tag_digit(leftmost, digit), target)] = WHY_CONFIRM_LEFTMOST
            family[(inventory.tag_integer_digit(leftmost, digit), target)] = WHY_CONFIRM_LEFTMOST
        family[(inventory.tag_point(leftmost), (inventory.confirmed_point(leftmost, inventory.TERM_HYPHEN),))] = \
            WHY_CONFIRM_LEFTMOST
        return family
    except Exception as error:
        raise RuntimeError(f"confirm_family failed: {error}") from error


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


def mul_ripple_family():
    """Return the ripple MUL_CSA xf{K}_a_b -> xs{K}_lo_hi for every carry-in d + c above 9 + b (9 for a tail)."""
    try:
        family = {}
        for kind in constants.MUL_CELL_KINDS:
            is_tail = kind == constants.MUL_CELL_TAIL
            for a_value in range(RADIX):
                for b_value in range(RADIX):
                    largest = RADIX - 1 if is_tail else RADIX - 1 + b_value
                    for carry_in in range(largest + 1, MAX_RIPPLE_CARRY_IN + 1):
                        total = a_value * b_value + carry_in
                        family[(FILLED_TEMPLATE.format(kind=kind, a_value=a_value, b_value=b_value),
                                (SUM_TEMPLATE.format(kind=kind, low=total % RADIX, high=total // RADIX),))] = \
                            WHY_MUL_RIPPLE_TAIL if is_tail else WHY_MUL_RIPPLE
        return family
    except Exception as error:
        raise RuntimeError(f"mul_ripple_family failed: {error}") from error


def ripple_family():
    """Return the RIPPLE point mappings that need a borrow right of an undecided point."""
    try:
        undecided = inventory.point_signed(inventory.POINT_UNDECIDED)
        return {(undecided, (inventory.point_rippled(letter, 1),)): WHY_RIPPLE_POINT
                for letter in (inventory.SIGN_POSITIVE, inventory.SIGN_NEGATIVE)}
    except Exception as error:
        raise RuntimeError(f"ripple_family failed: {error}") from error


def zeros_family():
    """Return the ZEROS mappings that no input reaches (a positive zero before a negative digit, pRU1)."""
    try:
        family = {(f"rs0_{borrow}", (inventory.HIDDEN_MINUS,)): WHY_ZERO_BORROW for borrow in range(2)}
        never_written = inventory.point_rippled(inventory.POINT_UNDECIDED, 1)
        family[(never_written, (GLYPH_DEAD,))] = WHY_POINT_BORROW
        family[(never_written, (inventory.HIDDEN_POINT,))] = WHY_POINT_BORROW
        return family
    except Exception as error:
        raise RuntimeError(f"zeros_family failed: {error}") from error


def seal_family(div_digits=1):
    """Return the SEAL and REVEAL mappings of result glyphs that are never the last or never sealed, and
    REVEAL's abort-only re-hide mappings (D50).

    Args:
        div_digits: K of a multi-digit division build (its decimals have more repetends), else 1.
    """
    try:
        seal = {
            (inventory.HIDDEN_ERROR, (inventory.HIDDEN_TO_SEALED[inventory.HIDDEN_ERROR],)): WHY_ERR_LAST,
            (inventory.HIDDEN_MINUS, (inventory.VISIBLE_MINUS,)): WHY_SEAL_LAST.format(
                glyph=inventory.HIDDEN_MINUS, reason="the first nonzero digit of the magnitude"),
            (inventory.HIDDEN_REMAINDER, (inventory.VISIBLE_REMAINDER,)): WHY_SEAL_LAST.format(
                glyph=inventory.HIDDEN_REMAINDER, reason="the nonzero remainder digit (ss02, D55)"),
            (inventory.HIDDEN_POINT, (inventory.VISIBLE_POINT,)): WHY_POINT_LAST,
        }
        reveal = {(inventory.HIDDEN_TO_SEALED[inventory.HIDDEN_ERROR], (inventory.VISIBLE_ERROR,)): WHY_REVEAL}
        for remainder in inventory.DIVISION_REMAINDERS:
            seal[(inventory.division_point_glyph(inventory.HIDDEN_PREFIX, remainder),
                  (inventory.division_point_glyph(inventory.VISIBLE_PREFIX, remainder),))] = WHY_DIVISION_POINT_LAST
        for digit in repetend_digits_only_last(div_digits):
            seal[(inventory.barred_glyph(inventory.HIDDEN_PREFIX, digit),
                  (inventory.barred_glyph(inventory.SEALED_PREFIX, digit),))] = WHY_BARRED_ONLY_LAST
            reveal[(inventory.barred_glyph(inventory.SEALED_PREFIX, digit),
                    (inventory.barred_glyph(inventory.VISIBLE_PREFIX, digit),))] = WHY_BARRED_NEVER_SEALED
        for hidden_name, sealed_name in inventory.HIDDEN_TO_SEALED.items():
            reveal[(sealed_name, (hidden_name,))] = WHY_REHIDE
        return seal, reveal
    except Exception as error:
        raise RuntimeError(f"seal_family failed: {error}") from error


def repetend_digits_only_last(div_digits=1):
    """Return the digits that occur in some repetend of a division but only as its last digit: single-digit
    divisors (D55), and in a multi-digit division build every divisor up to K digits as the grid shows it
    (testlib.cut_decimal_quotient: an expansion cut after F digits shows no bar).

    Computed with testlib.decimal_quotient (number theory), not with the font generator's long division.

    Args:
        div_digits: K of a multi-digit division build, else 1.
    """
    try:
        last_only, elsewhere = set(), set()
        shown = {divisor: testlib.decimal_quotient for divisor in range(2, RADIX)}
        if div_digits > 1:
            shown.update({divisor: testlib.cut_decimal_quotient for divisor in range(RADIX, RADIX ** div_digits)})
        for divisor, quotient_text in shown.items():
            for remainder in range(1, divisor):
                text = quotient_text(remainder, divisor)
                if constants.CHAR_PERIOD not in text:
                    continue
                fraction = text.split(constants.CHAR_PERIOD, 1)[1]
                units = testlib.result_units(fraction)
                for index, unit in enumerate(units):
                    if unit.endswith(constants.CHAR_COMBINING_OVERLINE):
                        (last_only if index == len(units) - 1 else elsewhere).add(int(unit[0]))
        return sorted(last_only - elsewhere)
    except Exception as error:
        raise RuntimeError(f"repetend_digits_only_last failed: {error}") from error


def unreachable_mappings(max_digits, tier1_digits=None, defined=None):
    """Return {lookup name: {(input glyph, output glyph tuple): one-line justification}}.

    Args:
        max_digits: N of the font (the widest operand position tag; testlib.OperandWidths carries K as .divisor).
        tier1_digits: W1 of a tiered-rod build (research/v3-tiers-v2.md), or None (the single frame).
        defined: {lookup name: defined mappings} (test_coverage.extract_program); only a multi-digit division
            build uses it (coverage_div.div_claims claims what its grid model never writes).
    """
    try:
        div_digits = getattr(max_digits, "divisor", 1)
        serial = getattr(max_digits, "div_path", None) == constants.DIV_PATH_SERIAL
        # v4 serial division: only a typed divisor of 2..3 digits shows repetend bars (a longer divisor shows
        # none), so SEAL / REVEAL's bar families come from those divisors, not from all 10^20 of them.
        seal, reveal = seal_family(min(div_digits, constants.SERIAL_SHORT_DIVISOR_DIGITS) if serial else div_digits)
        # v3.4: the grid mode comes from the display map (testlib.load_display_map); the ripple grid has its own
        # carry-in bound (research/mul-ripple.md), v3.3's csa grid keeps csa_family, v4's register its model.
        mul_grid = getattr(max_digits, "mul_grid", constants.DEFAULT_MUL_GRID)
        claims = {
            LOOKUP_CONFIRM: confirm_family(int(max_digits)),
            LOOKUP_RIPPLE: ripple_family(),
            LOOKUP_ZEROS: zeros_family(),
            LOOKUP_SEAL: seal,
            LOOKUP_REVEAL: reveal,
        }
        if mul_grid == constants.MUL_GRID_REGISTER:
            # v4 (D67): the register has no MUL_CSA; its claims come from coverage_mul_register's model.
            claims.update(coverage_mul_register.register_claims(int(max_digits)))
        else:
            claims[LOOKUP_MUL_CSA] = mul_ripple_family() if mul_grid == constants.MUL_GRID_RIPPLE else csa_family()
        claims.update(coverage_chain.chain_claims(tier1_digits))
        if tier1_digits is not None:
            claims[LOOKUP_ZEROS][(inventory.GLYPH_TIER1_OVERFLOW, (GLYPH_DEAD,))] = WHY_TIER1_OVERFLOW_DEAD
        if serial:
            # v4 serial division: the serial machine's claims (coverage_serial.py), merged per lookup.
            for lookup_name, lookup_claims in coverage_serial.serial_claims(defined or {}).items():
                claims.setdefault(lookup_name, {}).update(lookup_claims)
            # The result glyphs (cut marker, hNull, re-hides) are the grid's: SEAL / REVEAL claim the same.
            for lookup_name, lookup_claims in coverage_div.seal_reveal_claims().items():
                claims.setdefault(lookup_name, {}).update(lookup_claims)
        elif div_digits > 1:
            # Multi-digit division build (v3 item 2.1): the grid's claims (coverage_div.py), merged per lookup.
            for lookup_name, lookup_claims in coverage_div.div_claims(max_digits, div_digits, defined or {}).items():
                claims.setdefault(lookup_name, {}).update(lookup_claims)
        return claims
    except Exception as error:
        raise RuntimeError(f"unreachable_mappings failed: {error}") from error
