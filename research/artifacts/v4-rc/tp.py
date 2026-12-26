"""Precise interleaved timing of a few lines across several fonts (scratch)."""
import statistics
import sys
import time
import uharfbuzz as hb

LINES = {"hello": "hello world", "a400": "a" * 400, "fox": "The quick brown fox jumps over the lazy dog. " * 10}


def load(path):
    """Return a uharfbuzz font."""
    return hb.Font(hb.Face(hb.Blob.from_file_path(path)))


def shape(font, text):
    """Shape text once."""
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer)


fonts = {f"{index}:" + path.split("/")[-3][:10]: load(path) for index, path in enumerate(sys.argv[1:])}
for key, text in LINES.items():
    reps = 2000 if key == "hello" else 100
    samples = {label: [] for label in fonts}
    for _round in range(60):
        for label, font in fonts.items():
            start = time.perf_counter()
            for _rep in range(reps):
                shape(font, text)
            samples[label].append((time.perf_counter() - start) * 1e6 / reps)
    base = statistics.median(samples[next(iter(fonts))])
    print(key, "  ".join(f"{label} {statistics.median(values):.3f} ({(statistics.median(values) / base - 1) * 100:+.1f}%)" for label, values in samples.items()))
