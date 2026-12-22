"""Scale test of the O(1)-pass adder: correctness at max width plus per-shape timing."""
import random
import subprocess
import sys
import time
from adder import make_fea, decode
from common import BASE_CMAP, build_font, shape


def time_shape(path, text, iterations):
    """Return mean milliseconds per shaping call measured with hb-shape -n.

    :param path: font path
    :param text: input text
    :param iterations: hb-shape iterations
    :return: ms per call (startup subtracted using a 1-iteration baseline)
    """
    try:
        def run(count):
            """Run hb-shape count times and return wall seconds."""
            started = time.time()
            subprocess.run(["/opt/homebrew/bin/hb-shape", "-n", str(count), "-o", "/dev/null", path, text], check=True)
            return time.time() - started
        base = run(1)
        many = run(iterations + 1)
        return 1000 * (many - base) / iterations
    except subprocess.CalledProcessError as error:
        raise RuntimeError(error) from error


def main():
    """Build adders for each width in argv and report size, correctness and timing."""
    try:
        for width in [int(arg) for arg in sys.argv[1:]]:
            fea, glyphs = make_fea(width)
            path = f"adder_W{width}.ttf"
            started = time.time()
            build_font(path, [name for name in glyphs if name != ".notdef"], BASE_CMAP, fea)
            build_seconds = time.time() - started
            rng = random.Random(1)
            left = str(rng.randint(10 ** (width - 1), 10 ** width - 1))
            right = str(rng.randint(10 ** (width - 1), 10 ** width - 1))
            full = f"{left}+{right}="
            ok_full = decode(shape(path, full)) == str(int(left) + int(right))
            ok_nines = decode(shape(path, "9" * width + "+1=")) == str(10 ** width)
            ok_small = decode(shape(path, "129+871=")) == "1000"
            size = len(open(path, "rb").read())
            iterations = 20 if width >= 2000 else 200
            ms_small = time_shape(path, "129+871=", iterations)
            ms_full = time_shape(path, full, max(2, iterations // 10))
            print(f"W={width} build={build_seconds:.1f}s size={size}B ok(full,nines,small)={ok_full},{ok_nines},{ok_small} "
                  f"shape small={ms_small:.2f}ms full={ms_full:.1f}ms glyphs={len(glyphs)}")
    except Exception as error:
        print("error:", error)
        raise


if __name__ == "__main__":
    main()
