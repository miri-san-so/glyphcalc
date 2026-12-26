"""Per-lookup time between HarfBuzz 'start lookup N' and 'end lookup N' messages (scratch; MEASURED, callback overhead included)."""
import statistics
import sys
import time
import uharfbuzz as hb
from fontTools.ttLib import TTFont


def per_lookup(path, text, rounds=61):
    """Return {lookup index: median microseconds} for text."""
    font = hb.Font(hb.Face(hb.Blob.from_file_path(path)))
    samples = {}
    for _ in range(rounds):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        state = {}

        def on_message(message):
            now = time.perf_counter()
            parts = message.split()
            if message.startswith("start lookup"):
                state[int(parts[2])] = now
            elif message.startswith("end lookup"):
                index = int(parts[2])
                samples.setdefault(index, []).append((now - state.get(index, now)) * 1e6)
            return True

        buffer.set_message_func(on_message)
        hb.shape(font, buffer)
    return {index: statistics.median(values) for index, values in samples.items()}


if __name__ == "__main__":
    text = sys.argv[3]
    base = per_lookup(sys.argv[1], text)
    cand = per_lookup(sys.argv[2], text)
    names = TTFont(sys.argv[2]).get("GSUB")
    rows = sorted(set(base) | set(cand), key=lambda index: -(cand.get(index, 0) - base.get(index, 0)))
    print(f"total base {sum(base.values()):.0f} us cand {sum(cand.values()):.0f} us")
    for index in rows[:12]:
        print(f"lookup {index:4} base {base.get(index, 0):7.1f} cand {cand.get(index, 0):7.1f}")
