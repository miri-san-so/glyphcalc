"""MEASURED, cheap: run test_coverage's own LookupObserver on coverage_serial.confirm_lines() only and report the
CONFIRM mappings kdEqT{b} -> equal / kdEq0 that fire (the 16 the full Regular run did not observe), both styles."""
import sys

sys.path.insert(0, "tests")
import uharfbuzz  # noqa: E402

import coverage_serial  # noqa: E402
import test_coverage  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402


def main():
    """Print the CONFIRM '=' mappings observed on the confirm lines and the 16 targets' status."""
    try:
        targets = {(f"kdEqT{width}", (constants.GLYPH_EQUAL,)) for width in range(5, 20)}
        targets.add(("kdEqT17", (constants.KDIV_GLYPH_EQ_ZERO,)))
        for style in (constants.STYLE_REGULAR, constants.STYLE_STRICT):
            paths = constants.font_paths(style)
            max_digits, display_map = testlib.load_display_map(paths["display_map"])
            boundary = test_harfbuzz.STYLE_BOUNDARY[style]
            oracle = testlib.Oracle(max_digits, boundary)
            top_level, _tier1 = testlib.build_options(paths["display_map"])
            lookup_names, defined, glyph_order = test_coverage.extract_program(paths["ttf"], top_level)
            with open(paths["ttf"], "rb") as handle:
                font = uharfbuzz.Font(uharfbuzz.Face(handle.read()))
            observer = test_coverage.LookupObserver(lookup_names, glyph_order, defined)
            prefix = test_harfbuzz.sentinel_prefix(boundary)
            lines = [(coverage_serial.SUITE_SERIAL, prefix + line) for line in coverage_serial.confirm_lines()]
            wrong, aborted, _pairs = test_coverage.observe_lines(observer, uharfbuzz, font, glyph_order, display_map,
                                                                 oracle, lines)
            seen = {(glyph_order[glyph], tuple(glyph_order[out] for out in outputs))
                    for name, glyph, outputs in observer.observed if name == constants.LOOKUP_CONFIRM}
            defined_confirm = defined[constants.LOOKUP_CONFIRM]
            eq_seen = sorted(mapping for mapping in seen if mapping[0].startswith("kdEqT"))
            print(f"{style}: {len(lines)} lines, wrong {len(wrong)}, aborted {aborted}; kdEqT mappings observed "
                  f"{len(eq_seen)}; targets defined {len(targets & defined_confirm)}/16, observed "
                  f"{len(targets & seen)}/16, missing {sorted(targets - seen)}")
            for item in wrong[:3]:
                print("   wrong", item)
    except Exception as error:
        raise RuntimeError(f"confirm_cover failed: {error}") from error


if __name__ == "__main__":
    main()
