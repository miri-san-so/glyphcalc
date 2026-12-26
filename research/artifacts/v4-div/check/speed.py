"""MEASURED uharfbuzz shaping time (best of 5 rounds of 300 shapings, microseconds) of a few lines on several fonts."""
import sys
import time

import uharfbuzz

LINES = [("1000/37=", None), ("1000/37=", {"ss02": True}), ("123/456=", None), ("1/7=", None), ("12+34=", None),
         ("123456*789=", None), ("1/1234=", None), ("12345678901234567890/98765432109876543210=", None)]


def timing(font, text, features, repeat=300):
    """Return the best per-shaping time in microseconds."""
    try:
        rounds = []
        for _round in range(5):
            start = time.perf_counter()
            for _shape in range(repeat):
                buffer = uharfbuzz.Buffer()
                buffer.add_str(text)
                buffer.guess_segment_properties()
                uharfbuzz.shape(font, buffer, features or {})
            rounds.append((time.perf_counter() - start) / repeat * 1e6)
        return min(rounds)
    except Exception as error:
        raise RuntimeError(f"timing failed: {error}") from error


def main():
    """Print one row per line, one column per font."""
    try:
        fonts = [uharfbuzz.Font(uharfbuzz.Face(open(path, "rb").read())) for path in sys.argv[1:]]
        for text, features in LINES:
            cells = " ".join(f"{timing(font, text, features):8.1f}" for font in fonts)
            print(f"{text[:26]:28} {'ss02' if features else 'plain':6} {cells}")
    except Exception as error:
        raise RuntimeError(f"speed failed: {error}") from error


if __name__ == "__main__":
    main()
