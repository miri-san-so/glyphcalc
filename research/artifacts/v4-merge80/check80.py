"""Compare two GlyphCalc font sets on glyph-ID and advance streams over a broad random line set.

Usage: check80.py BASE_DIR NEW_DIR LINES_PER_STYLE JOBS
Labels: MEASURED.
"""
import concurrent.futures
import random
import sys

import uharfbuzz

MINUS = "\u2212"
TIMES = "\u00d7"
DIVIDE = "\u00f7"
NBSP = "\u00a0"
FEATURES = (("plain", {}), ("ss02", {"ss02": True}))
STYLES = ("Regular", "Strict")
SENTINEL = "="
PLUS_MINUS = ("+", "-", MINUS)
MUL_OPS = ("*", TIMES)
DIV_OPS = ("/", DIVIDE)
GUARDS = ["a1+2=", "1+2=x", "(1+2=)", "x1/3=", "1,000+2=", "1_0+2=", "+2+3=", "-2+3=", "2+=", "+3=", "1+1=?",
          "1/3=?", "7/12=?", "1 + 1=", "1 +1=", "1+ 1=", "1/0=", "0/0=", "5/0=?", "0*0=", "00+00=", "1+1==",
          "1+1=2", "1+1=3", "12/4=3", "3*4*5=", "1+2*3=", "6/2*3=", "1.5.2+1=", "1..5+2=", ".5+.5=", "5.+5=",
          "1.5*2=", "2*1.5=", "0.5/0.5=", "1.5/3=", "1/1.5=", "9/7=", "1/3=", "100/3=", "999/999=", "1/10=",
          "5/8=", "1+2+3+4=", "1+2+3+4+5+6=", "12*0=", "0*12=", "007*8=", "000/7=", "7/007=", "0.0+0.0="]


def digits(source, count, lead_zero=False):
    """Return a random digit string."""
    first = source.choice("0123456789" if lead_zero else "123456789")
    return first + "".join(source.choice("0123456789") for _ in range(count - 1))


def number(source, max_len):
    """Return a random number token, sometimes decimal, sometimes with leading zeros."""
    length = source.choice([1, 1, 2, 2, 3, 4, 5, 8, 12, 20][:max_len + 3] if max_len < 20 else
                           [1, 1, 2, 3, 4, 5, 8, 12, 16, 20])
    length = min(length, max_len)
    text = digits(source, length, lead_zero=source.random() < 0.15)
    if source.random() < 0.25 and length >= 1:
        cut = source.randint(0, length)
        text = text[:cut] + "." + digits(source, source.randint(1, 4), True)
        if cut == 0:
            text = "0" + text
    if source.random() < 0.05:
        text = "0" * source.randint(1, 3) + text
    return text


def expression(source):
    """Return one random expression line (without prefix)."""
    kind = source.random()
    if kind < 0.28:
        return number(source, 20) + source.choice(PLUS_MINUS) + number(source, 20) + "="
    if kind < 0.50:
        return digits(source, source.randint(1, 20)) + source.choice(MUL_OPS) + digits(source, source.randint(1, 20)) + "="
    if kind < 0.72:
        divisor = number(source, 4) if source.random() < 0.6 else digits(source, source.randint(1, 4))
        tail = "=?" if source.random() < 0.25 else "="
        return number(source, 20) + source.choice(DIV_OPS) + divisor + tail
    if kind < 0.84:
        parts = [number(source, 12)]
        for _ in range(source.randint(1, 4)):
            parts.append(source.choice(PLUS_MINUS))
            parts.append(number(source, 12))
        return "".join(parts) + "="
    if kind < 0.92:
        return source.choice(GUARDS)
    count = source.randint(2, 4)
    pieces = []
    for _ in range(count):
        pieces.append(number(source, 6) + source.choice(PLUS_MINUS + MUL_OPS + DIV_OPS) + number(source, 4) + "=")
    return " ".join(pieces)


def lines_for(style, chunk, size):
    """Return deterministic lines of one chunk, in typed and (strict) sentinel-prefixed form."""
    source = random.Random(80000 + chunk)
    lines = []
    for _ in range(size):
        text = expression(source)
        if style == "Strict":
            text = " ".join(SENTINEL + part if part and not part.startswith(SENTINEL) else part
                            for part in text.split(" ")) if source.random() < 0.85 else text
        if source.random() < 0.08:
            text = "Total: " + text + " ok"
        elif source.random() < 0.04:
            text = NBSP + text
        lines.append(text)
    return lines


def shape(font, text, features):
    """Return the (glyph ID, advance) stream of a shaping."""
    buf = uharfbuzz.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    uharfbuzz.shape(font, buf, features)
    return [(info.codepoint, pos.x_advance) for info, pos in zip(buf.glyph_infos, buf.glyph_positions)]


def work(task):
    """Compare one chunk; return (shapings, differences, samples)."""
    base_dir, new_dir, style, chunk, size = task
    fonts = []
    for directory in (base_dir, new_dir):
        fonts.append(uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob.from_file_path(f"{directory}/GlyphCalc-{style}.ttf"))))
    shapings = 0
    differences = 0
    samples = []
    for text in lines_for(style, chunk, size):
        for name, features in FEATURES:
            shapings += 1
            if shape(fonts[0], text, features) != shape(fonts[1], text, features):
                differences += 1
                if len(samples) < 5:
                    samples.append((name, text))
    return style, shapings, differences, samples


def main():
    """Run the comparison."""
    base_dir, new_dir, per_style, jobs = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    chunk_size = 1000
    tasks = []
    for style_index, style in enumerate(STYLES):
        for chunk in range(per_style // chunk_size):
            tasks.append((base_dir, new_dir, style, chunk + style_index * 100000, chunk_size))
    totals = {style: [0, 0, 0] for style in STYLES}
    with concurrent.futures.ProcessPoolExecutor(max_workers=jobs) as pool:
        for style, shapings, differences, samples in pool.map(work, tasks):
            totals[style][0] += shapings
            totals[style][1] += differences
            totals[style][2] += shapings // 2
            for sample in samples:
                print("DIFF", style, sample, flush=True)
    for style in STYLES:
        print(f"MEASURED {style}: lines {totals[style][2]}, shapings {totals[style][0]}, differences {totals[style][1]}")


if __name__ == "__main__":
    main()
