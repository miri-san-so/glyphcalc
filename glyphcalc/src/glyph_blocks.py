"""v4 shared glyph-ID layout: HarfBuzz digest residues per category (research/v4-glyph-blocks.md, v4 WIP).

HarfBuzz (hb-ot-layout.cc, hb_ot_map_t::apply) applies a lookup only when the lookup's coverage digest may
intersect the buffer's digest. The digest is three 64-bit masks of the glyph ID shifted by 4, 0 and 6
(hb-set-digest.hh, the same in HarfBuzz 11, 14 and 15); one miss is enough to skip. The shift-6 mask keys on
the residue (ID >> 6) & 63, which repeats every 4,096 IDs (one "lap"). A lookup whose coverage holds only
residues no glyph of a line uses is therefore skipped on that line without walking the buffer.

Each lane tags its glyphs with a category: F (front end and ordinary, the default), M (the x register) or D
(division). arrange() returns a glyph order in which every residue belongs to exactly one category, counted
over all laps:

    lap 0: [F residues 0 .. f-1][M residues f .. f+m-1][D residues f+m .. 63]
    lap 1: [F ...              ][M ...                ][D ...                 ]   ...

Each category keeps its own natural order and fills its residues lap by lap. Empty filler glyphs (gbf{n}) pad
a category's interval when its stream is shorter than the interval, or where a cut would split a protected span.
.notdef stays at ID 0 (F comes first). With no M or D glyph the natural order is returned unchanged, so older
builds stay byte for byte the same.

Sub-categories ("M/P": category M, sub-block P) get residues of their own inside their category's share. The
lookup-level skip only needs F, M and D apart, but inside a lookup that does walk, HarfBuzz checks every buffer
glyph against the lookup's digest (and each subtable's) before its coverage search; a 2,000-cell family packed
into all of M's residues lets every other M glyph pass those checks (v4-mul: 9,777 subtable checks on `7*5=`
against 968 in the natural order, emulated; 46 -> 88 us MEASURED). A lane splits such a family off.

Junctions keep one wildcard class in a single ID range across a category boundary: the left run ends the left
category's stream at the end of its interval in the last lap, and the right run starts the right category's
segment in that lap, so the two runs are adjacent IDs (MUL_LOAD_A's wildcard pad .. eqX, D67).
"""

import itertools
import math

import constants

BLOCK = constants.LAYOUT_BLOCK_SIZE
RESIDUES = constants.LAYOUT_RESIDUES
LAP = constants.LAYOUT_LAP
FRONT = constants.LAYOUT_CATEGORY_FRONT


def residue(glyph_id):
    """Return the shift-6 digest residue of a glyph ID: its 64-ID block modulo 64.

    Args:
        glyph_id: glyph ID.
    """
    try:
        return (glyph_id >> constants.LAYOUT_BLOCK_BITS) & (RESIDUES - 1)
    except Exception as error:
        raise RuntimeError(f"residue({glyph_id}) failed: {error}") from error


def filler_name(index):
    """Return the name of filler glyph number index.

    Args:
        index: filler number.
    """
    try:
        return f"{constants.LAYOUT_FILLER_PREFIX}{index}"
    except Exception as error:
        raise RuntimeError(f"filler_name({index}) failed: {error}") from error


def is_filler(name):
    """Return True for a filler glyph name.

    Args:
        name: glyph name.
    """
    try:
        prefix = constants.LAYOUT_FILLER_PREFIX
        return name.startswith(prefix) and name[len(prefix):].isdigit()
    except Exception as error:
        raise RuntimeError(f"is_filler({name}) failed: {error}") from error


def category_of(categories, name):
    """Return a glyph's category: its tag, F when untagged.

    Args:
        categories: {name: category} of the tagged glyphs.
        name: glyph name.
    """
    try:
        return categories.get(name, FRONT)
    except Exception as error:
        raise RuntimeError(f"category_of({name}) failed: {error}") from error


def top_category(label):
    """Return the category of a label: "M" for "M" and for the sub-category "M/P".

    Args:
        label: a category or sub-category label.
    """
    try:
        return label.split(constants.LAYOUT_SUBCATEGORY_SEPARATOR, 1)[0]
    except Exception as error:
        raise RuntimeError(f"top_category({label}) failed: {error}") from error


def is_active(names, categories):
    """Return True when some glyph of names has a category other than F (the layout then applies).

    Args:
        names: glyph names.
        categories: {name: category}.
    """
    try:
        return any(category_of(categories, name) != FRONT for name in names)
    except Exception as error:
        raise RuntimeError(f"is_active failed: {error}") from error


class Plan:
    """One candidate layout: laps, residues per category and the resulting glyph order."""

    def __init__(self, laps, counts, order, fillers):
        """Store a plan.

        Args:
            laps: number of 4,096-ID laps.
            counts: {category: residues}, in residue order.
            order: glyph names in ID order (fillers included).
            fillers: number of filler glyphs.
        """
        try:
            self.laps = laps
            self.counts = counts
            self.order = order
            self.fillers = fillers
        except Exception as error:
            raise RuntimeError(f"Plan failed: {error}") from error

    def key(self):
        """Return the sort key: fewest IDs, then fewest fillers, then the counts."""
        try:
            return (len(self.order), self.fillers, tuple(self.counts.values()))
        except Exception as error:
            raise RuntimeError(f"Plan.key failed: {error}") from error


def category_streams(names, categories, residue_order):
    """Return {category: names in natural order} for every category of residue_order.

    Args:
        names: glyph names in natural order.
        categories: {name: category}.
        residue_order: categories in residue order.
    """
    try:
        streams = {category: [] for category in residue_order}
        for name in names:
            category = category_of(categories, name)
            if category not in streams:
                raise ValueError(f"glyph {name} has unknown category {category}")
            streams[category].append(name)
        return streams
    except Exception as error:
        raise RuntimeError(f"category_streams failed: {error}") from error


def apply_junctions(streams, counts, junctions, junction_laps, residue_order):
    """Return (streams, left runs) with each junction's runs taken out of the left stream and the right run moved
    to the start of the right stream's segment in its lap, or None when a junction cannot hold.

    Args:
        streams: {category: names}.
        counts: {category: residues}.
        junctions: (left category, left run, right category, right run) tuples.
        junction_laps: the lap of each junction.
        residue_order: categories in residue order.
    """
    try:
        work = {category: list(names) for category, names in streams.items()}
        left_runs = {}
        for (left, left_run, right, right_run), lap in zip(junctions, junction_laps):
            if residue_order.index(right) != residue_order.index(left) + 1 or left in left_runs:
                return None
            left_set = set(left_run)
            right_set = set(right_run)
            if not left_set <= set(work[left]) or not right_set <= set(work[right]):
                return None
            work[left] = [name for name in work[left] if name not in left_set]
            left_runs[left] = (lap, list(left_run))
            rest = [name for name in work[right] if name not in right_set]
            position = counts[right] * BLOCK * lap
            if position > len(rest):
                return None
            work[right] = rest[:position] + list(right_run) + rest[position:]
        return work, left_runs
    except Exception as error:
        raise RuntimeError(f"apply_junctions failed: {error}") from error


def safe_end(stream, start, end, span_of):
    """Return a cut position at most end that does not split a protected span (or end when none fits).

    Args:
        stream: names of one category.
        start: first index of the segment.
        end: the full segment's end index.
        span_of: {name: span id}.
    """
    try:
        if end >= len(stream) or end <= start:
            return end
        before = span_of.get(stream[end - 1])
        if before is None or before != span_of.get(stream[end]):
            return end
        cut = end - 1
        while cut > start and span_of.get(stream[cut - 1]) == before:
            cut -= 1
        return cut if cut > start else end
    except Exception as error:
        raise RuntimeError(f"safe_end failed: {error}") from error


def build_plan(streams, residue_order, counts, laps, junctions, span_of, junction_laps=None):
    """Return a Plan for fixed residue counts and laps, or None when the streams do not fit.

    Args:
        streams: {category: names in natural order}.
        residue_order: categories in residue order.
        counts: {category: residues}.
        laps: number of laps.
        junctions: junction tuples (see apply_junctions).
        span_of: {name: span id} of the protected spans.
        junction_laps: the lap of each junction (default: the last lap).
    """
    try:
        if junction_laps is None:
            junction_laps = [laps - 1] * len(junctions)
        applied = apply_junctions(streams, counts, junctions, junction_laps, residue_order)
        if applied is None:
            return None
        work, left_runs = applied
        segments = {category: [] for category in residue_order}
        for category in residue_order:
            stream = work[category]
            capacity = counts[category] * BLOCK
            cursor = 0
            for lap in range(laps):
                run_lap, run = left_runs.get(category, (None, []))
                if lap == run_lap:
                    room = capacity - len(run)
                    if room < 0:
                        return None
                    end = safe_end(stream, cursor, min(cursor + room, len(stream)), span_of)
                    head = stream[cursor:end]
                    segments[category].append((head, room - len(head), run))
                    cursor = end
                    continue
                end = safe_end(stream, cursor, min(cursor + capacity, len(stream)), span_of)
                segments[category].append((stream[cursor:end], 0, []))
                cursor = end
            if cursor < len(stream):
                return None
        order = []
        fillers = 0
        for lap in range(laps):
            for category in residue_order:
                head, gap, tail = segments[category][lap]
                capacity = counts[category] * BLOCK
                order += head + [filler_name(fillers + index) for index in range(gap)]
                fillers += gap
                order += tail
                rest = capacity - len(head) - gap - len(tail)
                order += [filler_name(fillers + index) for index in range(rest)]
                fillers += rest
        while order and is_filler(order[-1]):
            order.pop()
            fillers -= 1
        return Plan(laps, dict(counts), order, fillers)
    except Exception as error:
        raise RuntimeError(f"build_plan failed: {error}") from error


def renumber_fillers(order):
    """Return order with the fillers renamed gbf0, gbf1, ... in ID order.

    Args:
        order: glyph names in ID order.
    """
    try:
        result = []
        count = 0
        for name in order:
            if is_filler(name):
                result.append(filler_name(count))
                count += 1
            else:
                result.append(name)
        return result
    except Exception as error:
        raise RuntimeError(f"renumber_fillers failed: {error}") from error


def plan_layout(names, categories, protected=(), junctions=()):
    """Return the best Plan for names (fewest IDs, then fewest fillers), or None when no M or D glyph exists.

    Args:
        names: glyph names in natural order (.notdef first).
        categories: {name: category}; untagged glyphs are F.
        protected: name sequences (consecutive in the natural order) no cut may split.
        junctions: (left category, left run, right category, right run) tuples.
    """
    try:
        if not is_active(names, categories):
            return None
        present = {category_of(categories, name) for name in names}
        known = [category for category in constants.LAYOUT_CATEGORIES if category in present]
        known += sorted(present - set(known), key=lambda label: (constants.LAYOUT_CATEGORIES.index(top_category(label))
                                                                 if top_category(label) in constants.LAYOUT_CATEGORIES
                                                                 else len(constants.LAYOUT_CATEGORIES), label))
        streams = category_streams(names, categories, known)
        span_of = {}
        for span_id, span in enumerate(protected):
            for name in span:
                span_of[name] = span_id
        total = len(names)
        best = None
        first_laps = max(1, math.ceil(total / LAP))
        # F first (.notdef keeps ID 0); the other categories in every order a junction allows.
        orders = [[known[0]] + list(rest) for rest in itertools.permutations(known[1:])]
        for laps in range(first_laps, constants.LAYOUT_MAX_LAPS + 1):
            low = {category: max(1, math.ceil(len(streams[category]) / (BLOCK * laps))) for category in known}
            for residue_order in orders:
                # from the fewest residues that fit in these laps up to the residues that fit the stream in one lap
                choices = [range(low[category], max(low[category], math.ceil(len(streams[category]) / BLOCK)) + 1)
                           for category in residue_order[:-1]]
                for combo in itertools.product(*choices):
                    counts = dict(zip(residue_order[:-1], combo))
                    last = RESIDUES - sum(combo)
                    if last < low[residue_order[-1]]:
                        continue
                    counts[residue_order[-1]] = last
                    for junction_laps in itertools.product(range(laps), repeat=len(junctions)):
                        candidate = build_plan(streams, residue_order, counts, laps, list(junctions), span_of,
                                               list(junction_laps))
                        if candidate is not None and (best is None or candidate.key() < best.key()):
                            best = candidate
            if best is not None:
                break
        if best is None:
            raise ValueError(f"no layout fits {total} glyphs in {constants.LAYOUT_MAX_LAPS} laps")
        best.order = renumber_fillers(best.order)
        check_partition(best.order, categories)
        if best.order[0] != names[0]:
            raise ValueError(f"{names[0]} must stay glyph 0")
        return best
    except Exception as error:
        raise RuntimeError(f"plan_layout failed: {error}") from error


def arrange(names, categories, protected=(), junctions=()):
    """Return the glyph order: names unchanged when no glyph is M or D, else plan_layout's order.

    Args:
        names: glyph names in natural order.
        categories: {name: category}.
        protected: name sequences no cut may split.
        junctions: junction tuples.
    """
    try:
        plan = plan_layout(names, categories, protected, junctions)
        return list(names) if plan is None else plan.order
    except Exception as error:
        raise RuntimeError(f"arrange failed: {error}") from error


def residue_owners(order, categories):
    """Return {residue: set of categories} of the non-filler glyphs of an order.

    Args:
        order: glyph names in ID order.
        categories: {name: category}.
    """
    try:
        owners = {}
        for glyph_id, name in enumerate(order):
            if is_filler(name):
                continue
            owners.setdefault(residue(glyph_id), set()).add(category_of(categories, name))
        return owners
    except Exception as error:
        raise RuntimeError(f"residue_owners failed: {error}") from error


def check_partition(order, categories):
    """Raise ValueError when a residue holds glyphs of two categories (fillers excepted).

    Args:
        order: glyph names in ID order.
        categories: {name: category}.
    """
    try:
        shared = {value: sorted(owners) for value, owners in residue_owners(order, categories).items()
                  if len(owners) > 1}
        if shared:
            raise ValueError(f"residues shared by categories: {dict(sorted(shared.items())[:4])}")
        return True
    except Exception as error:
        raise RuntimeError(f"check_partition failed: {error}") from error
