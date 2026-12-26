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

F/S holds the front end's states once the layout is active (glyph_inventory.front_state_categories): F keeps only
the glyphs plain text carries, so a lookup that reads only states is skipped on prose as in v3.4's natural order
(v4-mul without it: `a` x 400 walked CONFIRM, PAD, FETCH_1..4, NORMALIZE and ZEROS, 103 us against 25 MEASURED).

Junctions keep one wildcard class in a single ID range across a category boundary: the left run ends the left
category's interval in one lap (the planner tries each), and the right run starts the right category's segment in
that lap, so the two runs are adjacent IDs (MUL_LOAD_A's wildcard pad .. eqX, D67). The junction categories are
re-read from the tags (normalize_junctions), so the runs follow a sub-category such as F/S.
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


class LaneStream:
    """One category's glyphs as the planner cuts them: the natural stream without its junction runs, with a right
    run inserted at a position that depends on the residue count (a virtual list: no copy per candidate)."""

    def __init__(self, base, insert_run=()):
        """Store the stream.

        Args:
            base: the category's names in natural order, junction runs taken out.
            insert_run: the right run of a junction this category ends (inserted by place()), or ().
        """
        try:
            self.base = list(base)
            self.insert_run = list(insert_run)
            self.position = 0
        except Exception as error:
            raise RuntimeError(f"LaneStream failed: {error}") from error

    def place(self, position):
        """Set where the right run goes; return False when the position lies past the stream.

        Args:
            position: index of the run's first glyph.
        """
        try:
            if position > len(self.base):
                return False
            self.position = position
            return True
        except Exception as error:
            raise RuntimeError(f"LaneStream.place failed: {error}") from error

    def __len__(self):
        """Return the number of glyphs."""
        try:
            return len(self.base) + len(self.insert_run)
        except Exception as error:
            raise RuntimeError(f"LaneStream.__len__ failed: {error}") from error

    def name_at(self, index):
        """Return the glyph at index of the virtual list.

        Args:
            index: position.
        """
        try:
            if index < self.position or not self.insert_run:
                return self.base[index]
            if index < self.position + len(self.insert_run):
                return self.insert_run[index - self.position]
            return self.base[index - len(self.insert_run)]
        except Exception as error:
            raise RuntimeError(f"LaneStream.name_at({index}) failed: {error}") from error

    def names(self, start, end):
        """Return the glyphs start..end-1.

        Args:
            start: first index.
            end: end index.
        """
        try:
            return [self.name_at(index) for index in range(start, end)]
        except Exception as error:
            raise RuntimeError(f"LaneStream.names failed: {error}") from error


def lane_streams(streams, junctions):
    """Return ({category: LaneStream}, {category: left run}) with every junction run taken out of its stream.

    Args:
        streams: {category: names in natural order}.
        junctions: normalized junction tuples.
    """
    try:
        left_runs = {}
        right_runs = {}
        for left, left_run, right, right_run in junctions:
            if left in left_runs or right in right_runs:
                raise ValueError(f"two junctions share category {left} or {right}")
            left_runs[left] = list(left_run)
            right_runs[right] = list(right_run)
        lanes = {}
        for category, names in streams.items():
            removed = set(left_runs.get(category, ())) | set(right_runs.get(category, ()))
            lanes[category] = LaneStream([name for name in names if name not in removed], right_runs.get(category, ()))
        return lanes, left_runs
    except Exception as error:
        raise RuntimeError(f"lane_streams failed: {error}") from error


def safe_end(lane, start, end, span_of):
    """Return a cut position at most end that does not split a protected span (or end when none fits).

    Args:
        lane: LaneStream of one category.
        start: first index of the segment.
        end: the full segment's end index.
        span_of: {name: span id}.
    """
    try:
        if end >= len(lane) or end <= start:
            return end
        before = span_of.get(lane.name_at(end - 1))
        if before is None or before != span_of.get(lane.name_at(end)):
            return end
        cut = end - 1
        while cut > start and span_of.get(lane.name_at(cut - 1)) == before:
            cut -= 1
        return cut if cut > start else end
    except Exception as error:
        raise RuntimeError(f"safe_end failed: {error}") from error


def cut_segments(lanes, left_runs, residue_order, counts, laps, junction_lap, span_of):
    """Return {category: [(start, end, gap, run length) per lap]} for fixed counts, or None when a stream does not fit.

    Args:
        lanes: {category: LaneStream} (right runs already placed).
        left_runs: {category: left run}.
        residue_order: categories in residue order.
        counts: {category: residues}.
        laps: number of laps.
        junction_lap: {category: lap of its left run}.
        span_of: {name: span id}.
    """
    try:
        segments = {}
        for category in residue_order:
            lane = lanes[category]
            capacity = counts[category] * BLOCK
            run = left_runs.get(category, ())
            run_lap = junction_lap.get(category)
            cursor = 0
            cuts = []
            for lap in range(laps):
                if lap == run_lap:
                    room = capacity - len(run)
                    if room < 0:
                        return None
                    end = safe_end(lane, cursor, min(cursor + room, len(lane)), span_of)
                    cuts.append((cursor, end, room - (end - cursor), len(run)))
                else:
                    end = safe_end(lane, cursor, min(cursor + capacity, len(lane)), span_of)
                    cuts.append((cursor, end, 0, 0))
                cursor = end
            if cursor < len(lane):
                return None
            segments[category] = cuts
        return segments
    except Exception as error:
        raise RuntimeError(f"cut_segments failed: {error}") from error


def segments_size(segments, residue_order, counts, laps):
    """Return the glyph-ID count of a cut (trailing fillers trimmed).

    Args:
        segments: cut_segments' result.
        residue_order: categories in residue order.
        counts: {category: residues}.
        laps: number of laps.
    """
    try:
        last_real = 0
        position = 0
        for lap in range(laps):
            for category in residue_order:
                start, end, gap, run_length = segments[category][lap]
                content = (end - start) + (gap + run_length if run_length else 0)
                if content:
                    last_real = position + content
                position += counts[category] * BLOCK
        return last_real
    except Exception as error:
        raise RuntimeError(f"segments_size failed: {error}") from error


def materialize(lanes, left_runs, segments, residue_order, counts, laps):
    """Return the glyph order of a cut, fillers gbf{n} included and trailing fillers trimmed.

    Args:
        lanes: {category: LaneStream}.
        left_runs: {category: left run}.
        segments: cut_segments' result.
        residue_order: categories in residue order.
        counts: {category: residues}.
        laps: number of laps.
    """
    try:
        order = []
        fillers = 0
        for lap in range(laps):
            for category in residue_order:
                start, end, gap, run_length = segments[category][lap]
                head = lanes[category].names(start, end)
                tail = list(left_runs[category]) if run_length else []
                if not run_length:
                    gap = 0
                rest = counts[category] * BLOCK - len(head) - gap - len(tail)
                order += head + [filler_name(fillers + index) for index in range(gap)]
                fillers += gap
                order += tail + [filler_name(fillers + index) for index in range(rest)]
                fillers += rest
        while order and is_filler(order[-1]):
            order.pop()
        return order
    except Exception as error:
        raise RuntimeError(f"materialize failed: {error}") from error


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


def normalize_junctions(junctions, categories):
    """Return the junctions with their categories read from the tags (a lane names the runs; the categories follow
    the final tags, so a sub-category such as F/S is honoured), or raise when a run mixes categories.

    Args:
        junctions: (left category, left run, right category, right run) tuples.
        categories: {name: category}.
    """
    try:
        result = []
        for _left, left_run, _right, right_run in junctions:
            sides = []
            for run in (left_run, right_run):
                labels = {category_of(categories, name) for name in run}
                if len(labels) != 1:
                    raise ValueError(f"junction run at {run[0]} mixes categories {sorted(labels)}")
                sides.append(labels.pop())
            result.append((sides[0], tuple(left_run), sides[1], tuple(right_run)))
        return result
    except Exception as error:
        raise RuntimeError(f"normalize_junctions failed: {error}") from error


def residue_orders(known, junctions):
    """Return the residue orders worth trying: known[0] (the category of .notdef) first, then one canonical order
    for each choice of the last category (only the last category's tail in the last lap is trimmed, so the other
    positions do not change the ID count), with each junction's left category directly before its right one.

    Args:
        known: categories in canonical order.
        junctions: normalized junction tuples.
    """
    try:
        follower = {left: right for left, _left_run, right, _right_run in junctions}
        leader = {right: left for left, right in follower.items()}
        blocks = []
        for category in known:
            if category in leader:
                continue
            block = [category]
            while block[-1] in follower:
                block.append(follower[block[-1]])
            blocks.append(block)
        first = [block for block in blocks if block[0] == known[0]]
        if not first:
            return []
        rest = [block for block in blocks if block[0] != known[0]]
        orders = []
        for index in range(len(rest)):
            tail = rest[index]
            orders.append(first[0] + [category for block in rest[:index] + rest[index + 1:] for category in block] + tail)
        if not rest:
            orders.append(first[0])
        return [order for order in orders if len(order) == len(known)]
    except Exception as error:
        raise RuntimeError(f"residue_orders failed: {error}") from error


def count_choices(residue_order, low, high):
    """Yield {category: residues} for one residue order: every category but the last from its minimum up to the
    residues that hold its stream in one lap, the sum never over 64; the last one takes the remaining residues (at
    least its minimum).

    Args:
        residue_order: categories in residue order.
        low: {category: fewest residues that fit its stream}.
        high: {category: residues that fit its stream in one lap}.
    """
    try:
        head = residue_order[:-1]
        last_low = low[residue_order[-1]]
        minimum_after = [sum(low[category] for category in head[index + 1:]) for index in range(len(head))]

        def extend(index, chosen, used):
            """Yield the count tuples of head[index:] given the residues used so far.

            Args:
                index: position in head.
                chosen: counts chosen for head[:index].
                used: residues those counts take.
            """
            try:
                if index == len(head):
                    yield chosen
                    return
                category = head[index]
                ceiling = min(max(low[category], high[category]), RESIDUES - used - minimum_after[index] - last_low)
                for value in range(low[category], ceiling + 1):
                    yield from extend(index + 1, chosen + (value,), used + value)
            except Exception as error:
                raise RuntimeError(f"count_choices.extend({index}) failed: {error}") from error

        for combo in extend(0, (), 0):
            counts = dict(zip(head, combo))
            counts[residue_order[-1]] = RESIDUES - sum(combo)
            yield counts
    except Exception as error:
        raise RuntimeError(f"count_choices failed: {error}") from error


def plan_layout(names, categories, protected=(), junctions=()):
    """Return the best Plan for names (fewest IDs, then fewest fillers), or None when no M or D glyph exists.

    Args:
        names: glyph names in natural order (.notdef first).
        categories: {name: category}; untagged glyphs are F.
        protected: name sequences (consecutive in the natural order) no cut may split.
        junctions: (left category, left run, right category, right run) tuples; the categories are re-read from the
            tags (normalize_junctions).
    """
    try:
        if not is_active(names, categories):
            return None
        junctions = normalize_junctions(junctions, categories)
        present = {category_of(categories, name) for name in names}
        first_category = category_of(categories, names[0])
        known = [first_category] + [category for category in constants.LAYOUT_CATEGORIES
                                    if category in present and category != first_category]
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
        orders = residue_orders(known, junctions)
        lanes, left_runs = lane_streams(streams, junctions)
        right_of = {right: left for left, _left_run, right, _right_run in junctions}
        for laps in range(first_laps, constants.LAYOUT_MAX_LAPS + 1):
            low = {category: max(1, math.ceil(len(lanes[category]) / (BLOCK * laps))) for category in known}
            high = {category: max(1, math.ceil(len(lanes[category]) / BLOCK)) for category in known}
            if sum(low.values()) > RESIDUES:
                continue
            for residue_order in orders:
                for counts in count_choices(residue_order, low, high):
                    for junction_laps in itertools.product(range(laps), repeat=len(junctions)):
                        run_lap = {left: lap for (left, _a, _b, _c), lap in zip(junctions, junction_laps)}
                        placed = all(lanes[right].place(counts[right] * BLOCK * run_lap[left])
                                     for right, left in right_of.items())
                        if not placed:
                            continue
                        segments = cut_segments(lanes, left_runs, residue_order, counts, laps, run_lap, span_of)
                        if segments is None:
                            continue
                        size = segments_size(segments, residue_order, counts, laps)
                        if best is None or size < best[0]:
                            best = (size, list(residue_order), dict(counts), laps, dict(run_lap))
            if best is not None:
                break
        if best is None:
            raise ValueError(f"no layout fits {total} glyphs in {constants.LAYOUT_MAX_LAPS} laps")
        size, residue_order, counts, laps, run_lap = best
        for right, left in right_of.items():
            lanes[right].place(counts[right] * BLOCK * run_lap[left])
        segments = cut_segments(lanes, left_runs, residue_order, counts, laps, run_lap, span_of)
        order = renumber_fillers(materialize(lanes, left_runs, segments, residue_order, counts, laps))
        best = Plan(laps, {category: counts[category] for category in residue_order}, order, len(order) - total)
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
