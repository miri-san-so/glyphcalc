"""Probe HarfBuzz max_len behaviour with very wide adders (insertion of W+1 slots)."""
import sys, time
from adder import make_fea, decode
from common import BASE_CMAP, build_font, shape

def main():
    """Build adders for widths in argv and test small inputs."""
    try:
        for width in [int(arg) for arg in sys.argv[1:]]:
            fea, glyphs = make_fea(width)
            path = f"adder_W{width}.ttf"
            build_font(path, [name for name in glyphs if name != ".notdef"], BASE_CMAP, fea)
            for text in ["129+871=", "9+1=", "1" * 300 + "+" + "9" * 300 + "="]:
                started = time.time()
                out = shape(path, text)
                print(width, len(open(path,'rb').read()), text[:12], len(text), "->", (decode(out) or "None")[:20], "len(out)=", len(out), f"{time.time()-started:.2f}s")
    except Exception as error:
        print("error", error)
        raise

if __name__ == "__main__":
    main()
