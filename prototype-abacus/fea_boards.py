"""Generate the multi-board ("several abacus boards") variant of the fixed-frame calculator.

The frame of W = boards x board_width rods is split into boards. Board g (1 = least
significant) owns operand positions p in [(g-1)*board_width + 1, g*board_width] and the
rods of the same columns. During the computation every operand glyph and every rod is a
GDEF mark, so a lookup with UseMarkFilteringSet = "board g" sees only board g's glyphs
(plus base glyphs such as the space that separates expressions).

Pipeline (split variant with the two long reads replaced by 2 x boards short reads):

    TAG, CONFIRM            as in fea_abacus (positions 1..W)
    RODS                    "=" inserts: top rod (already rab.op.0.0) + per-board rods,
                            board `boards` first (most significant on the left)
    READ_B_Gg  (g = 1..B)   Type 8, filter set = B digits of board g + rods of board g:
                            rod c reads b_c exactly board_width glyphs back
    READ_A_Gg  (g = 1..B)   Type 8, filter set = A digits of board g + rb glyphs of board g:
                            rod c reads a_c exactly board_width glyphs back
    COMBINE, CARRY, FINAL   as in the split variant (window 1 / ripple, no flags)

Type 8 is used for the reads because its backtrack sees the *unprocessed* input: the
rods to the left of rod c are still board-g rods (inside the filter set), so the window
length is the constant board_width. A forward pass would already have turned them into
rab glyphs, which are outside the set, and the distance would vary with c.
"""

import constants as const
import fea_abacus
import glyph_names as names


def board_positions(board, board_width):
    """Return the operand positions (1-based, from the right) that belong to `board`."""
    try:
        first = (board - 1) * board_width + 1
        return list(range(first, first + board_width))
    except Exception as error:
        raise RuntimeError(f"board_positions({board}, {board_width}) failed: {error}") from error


def board_rod(board, operator):
    """Return the name of an empty rod of `board` for `operator`."""
    try:
        return const.BOARD_ROD_TEMPLATE.format(board=board, operator=operator)
    except Exception as error:
        raise RuntimeError(f"board_rod({board}, {operator}) failed: {error}") from error


def board_rod_with_b(board, operator, b_value):
    """Return the name of a rod of `board` that has read b."""
    try:
        return const.BOARD_ROD_WITH_B_TEMPLATE.format(board=board, operator=operator, b_value=b_value)
    except Exception as error:
        raise RuntimeError(f"board_rod_with_b({board}, {operator}, {b_value}) failed: {error}") from error


def board_glyphs(boards):
    """Return every per-board rod glyph (empty rods and rods holding b) for `boards` boards."""
    try:
        glyph_list = []
        for board in range(1, boards + 1):
            glyph_list += [board_rod(board, operator) for operator in const.OPERATORS]
            glyph_list += [board_rod_with_b(board, operator, value)
                           for operator in const.OPERATORS for value in const.DIGIT_VALUES]
        return glyph_list
    except Exception as error:
        raise RuntimeError(f"board_glyphs({boards}) failed: {error}") from error


def boards_glyph_order(boards, board_width):
    """Return the glyph order: the split variant's glyphs plus the per-board rods."""
    try:
        frame_width = boards * board_width
        return names.all_glyph_order(frame_width, const.VARIANT_SPLIT) + board_glyphs(boards)
    except Exception as error:
        raise RuntimeError(f"boards_glyph_order({boards}, {board_width}) failed: {error}") from error


def boards_mark_glyphs(boards, board_width):
    """Return the GDEF marks: operands, operator, "=", per-board rods and all rab glyphs."""
    try:
        frame_width = boards * board_width
        rab_glyphs = [glyph for operator in const.OPERATORS for glyph in names.rods_with_ab(operator)]
        return (
            names.tagged_digits(const.OPERAND_A, frame_width)
            + names.mark_glyphs(frame_width, const.VARIANT_SPLIT)
            + board_glyphs(boards)
            + rab_glyphs
        )
    except Exception as error:
        raise RuntimeError(f"boards_mark_glyphs({boards}, {board_width}) failed: {error}") from error


def define_board_classes(writer, boards, board_width):
    """Define the per-board rod classes and the two mark-filtering sets of every board."""
    try:
        for board in range(1, boards + 1):
            positions = board_positions(board, board_width)
            rods = [board_rod(board, operator) for operator in const.OPERATORS]
            rods_with_b = [board_rod_with_b(board, operator, value)
                           for operator in const.OPERATORS for value in const.DIGIT_VALUES]
            b_digits = [names.tagged_digit(const.OPERAND_B, value, position)
                        for position in positions for value in const.DIGIT_VALUES]
            a_digits = [names.tagged_digit(const.OPERAND_A, value, position)
                        for position in positions for value in const.DIGIT_VALUES]
            writer.define_class(const.CLASS_ROD_BOARD_TEMPLATE.format(board=board), rods)
            writer.define_class(const.CLASS_RB_BOARD_TEMPLATE.format(board=board), rods_with_b)
            writer.define_class(const.CLASS_SET_B_TEMPLATE.format(board=board), b_digits + rods)
            writer.define_class(const.CLASS_SET_A_TEMPLATE.format(board=board), a_digits + rods_with_b)
    except Exception as error:
        raise RuntimeError(f"define_board_classes({boards}, {board_width}) failed: {error}") from error


def emit_boards_gdef(writer, boards, board_width):
    """Emit GDEF with the multi-board mark list (feaLib adds MarkGlyphSetsDef by itself)."""
    try:
        marks = boards_mark_glyphs(boards, board_width)
        mark_set = set(marks)
        bases = [glyph for glyph in boards_glyph_order(boards, board_width) if glyph not in mark_set]
        writer.emit("table GDEF {")
        writer.emit(f"    GlyphClassDef {fea_abacus.fea_class(bases)}, , {fea_abacus.fea_class(marks)}, ;")
        writer.emit("} GDEF;")
    except Exception as error:
        raise RuntimeError(f"emit_boards_gdef({boards}, {board_width}) failed: {error}") from error


def emit_board_rod_lookups(writer, boards, board_width):
    """Emit the Type 2 insertions (top rod + board rods) and RODS, which skips B to find the operator."""
    try:
        for operator in const.OPERATORS:
            sequence = [names.rod_with_ab(operator, 0, 0)]
            for board in range(boards, 0, -1):
                sequence += [board_rod(board, operator)] * board_width
            lookup_name = const.LOOKUP_INSERT_BOARDS_TEMPLATE.format(operator=operator)
            writer.emit(f"lookup {lookup_name} {{")
            writer.emit(f"    sub {const.EQUAL_TAGGED} by {const.EQUAL_TAGGED} {' '.join(sequence)};")
            writer.emit(f"}} {lookup_name};")
        writer.emit(f"lookup {const.LOOKUP_RODS} {{")
        writer.emit(f"    lookupflag UseMarkFilteringSet [@OP_TAG {const.EQUAL_TAGGED}];")
        for operator in const.OPERATORS:
            lookup_name = const.LOOKUP_INSERT_BOARDS_TEMPLATE.format(operator=operator)
            writer.emit(f"    sub {names.tagged_operator(operator)} {const.EQUAL_TAGGED}' lookup {lookup_name};")
        writer.emit(f"}} {const.LOOKUP_RODS};")
    except Exception as error:
        raise RuntimeError(f"emit_board_rod_lookups({boards}, {board_width}) failed: {error}") from error


def emit_board_read_b(writer, board, board_width):
    """Emit READ_B_Gg: Type 8, rod c of board g reads b_c board_width glyphs back (filtered)."""
    try:
        rod_class = "@" + const.CLASS_ROD_BOARD_TEMPLATE.format(board=board)
        middle = " ".join([f"[@B_TAG {rod_class}]"] * (board_width - 1))
        lookup_name = const.LOOKUP_READ_B_BOARD_TEMPLATE.format(board=board)
        rods = [board_rod(board, operator) for operator in const.OPERATORS]
        writer.emit(f"lookup {lookup_name} {{")
        writer.emit(f"    lookupflag UseMarkFilteringSet @{const.CLASS_SET_B_TEMPLATE.format(board=board)};")
        for value in const.DIGIT_VALUES:
            targets = [board_rod_with_b(board, operator, value) for operator in const.OPERATORS]
            prefix = f"@{const.OPERAND_B}_VAL{value} {middle}".rstrip()
            writer.emit(f"    rsub {prefix} {fea_abacus.fea_class(rods)}' by {fea_abacus.fea_class(targets)};")
        fallback = [board_rod_with_b(board, operator, 0) for operator in const.OPERATORS]
        writer.emit(f"    rsub {fea_abacus.fea_class(rods)}' by {fea_abacus.fea_class(fallback)};")
        writer.emit(f"}} {lookup_name};")
    except Exception as error:
        raise RuntimeError(f"emit_board_read_b({board}, {board_width}) failed: {error}") from error


def emit_board_read_a(writer, board, board_width):
    """Emit READ_A_Gg: Type 8, rod c of board g reads a_c board_width glyphs back (filtered)."""
    try:
        rb_class_name = const.CLASS_RB_BOARD_TEMPLATE.format(board=board)
        middle = " ".join([f"[@A_TAG @{rb_class_name}]"] * (board_width - 1))
        lookup_name = const.LOOKUP_READ_A_BOARD_TEMPLATE.format(board=board)
        rods_with_b = writer.class_members[rb_class_name]
        writer.emit(f"lookup {lookup_name} {{")
        writer.emit(f"    lookupflag UseMarkFilteringSet @{const.CLASS_SET_A_TEMPLATE.format(board=board)};")
        for a_value in const.DIGIT_VALUES:
            targets = [names.rod_with_ab(rod_name.split(".")[2], a_value, int(rod_name.split(".")[3]))
                       for rod_name in rods_with_b]
            prefix = f"@{const.OPERAND_A}_VAL{a_value} {middle}".rstrip()
            writer.emit(f"    rsub {prefix} @{rb_class_name}' by {fea_abacus.fea_class(targets)};")
        targets = [names.rod_with_ab(rod_name.split(".")[2], 0, int(rod_name.split(".")[3])) for rod_name in rods_with_b]
        writer.emit(f"    rsub @{rb_class_name}' by {fea_abacus.fea_class(targets)};")
        writer.emit(f"}} {lookup_name};")
    except Exception as error:
        raise RuntimeError(f"emit_board_read_a({board}, {board_width}) failed: {error}") from error


def boards_lookup_order(boards):
    """Return the top-level pass order of the multi-board font."""
    try:
        reads = []
        for board in range(1, boards + 1):
            reads.append(const.LOOKUP_READ_B_BOARD_TEMPLATE.format(board=board))
            reads.append(const.LOOKUP_READ_A_BOARD_TEMPLATE.format(board=board))
        return [const.LOOKUP_TAG, const.LOOKUP_CONFIRM, const.LOOKUP_RODS] + reads + [
            const.LOOKUP_COMBINE, const.LOOKUP_CARRY, const.LOOKUP_FINAL]
    except Exception as error:
        raise RuntimeError(f"boards_lookup_order({boards}) failed: {error}") from error


def emit_boards_features(writer, boards):
    """Register the compute passes under calt and rlig and BEADS under ss01."""
    try:
        for feature_tag in const.COMPUTE_FEATURE_TAGS:
            writer.emit(f"feature {feature_tag} {{")
            for lookup_name in boards_lookup_order(boards):
                writer.emit(f"    lookup {lookup_name};")
            writer.emit(f"}} {feature_tag};")
        writer.emit(f"feature {const.BEAD_FEATURE_TAG} {{")
        writer.emit(f"    lookup {const.LOOKUP_BEADS};")
        writer.emit(f"}} {const.BEAD_FEATURE_TAG};")
    except Exception as error:
        raise RuntimeError(f"emit_boards_features({boards}) failed: {error}") from error


def generate_boards_fea(boards, board_width):
    """Return the feature file text for `boards` boards of `board_width` rods each."""
    try:
        if boards < 1 or board_width < 1:
            raise ValueError("need at least one board of width >= 1")
        frame_width = boards * board_width
        writer = fea_abacus.FeaWriter()
        for script_tag, language_tag in const.LANGUAGE_SYSTEMS:
            writer.emit(f"languagesystem {script_tag} {language_tag};")
        fea_abacus.define_classes(writer, frame_width, const.VARIANT_SPLIT)
        define_board_classes(writer, boards, board_width)
        emit_boards_gdef(writer, boards, board_width)
        fea_abacus.emit_tag_lookup(writer, frame_width)
        fea_abacus.emit_confirm_lookup(writer)
        emit_board_rod_lookups(writer, boards, board_width)
        for board in range(1, boards + 1):
            emit_board_read_b(writer, board, board_width)
            emit_board_read_a(writer, board, board_width)
        fea_abacus.emit_combine_lookup(writer)
        fea_abacus.emit_carry_lookup(writer)
        fea_abacus.emit_final_lookup(writer)
        fea_abacus.emit_bead_lookup(writer, const.VARIANT_SPLIT)
        emit_boards_features(writer, boards)
        return writer.text()
    except Exception as error:
        raise RuntimeError(f"generate_boards_fea({boards}, {board_width}) failed: {error}") from error
