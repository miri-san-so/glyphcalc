"""Check HarfBuzz HB_MAX_CONTEXT_LENGTH: chain rules with input length 64 vs 65, lookahead 500."""
from common import build_font, shape, BASE_CMAP
def main():
    """Build and test context-length probe fonts."""
    try:
        for n in (64, 65):
            fea = "lookup ONE { sub d1 by d2; } ONE;\nlookup C { sub " + " ".join(["d1'"] * n) + " lookup ONE; } C;\nfeature calt { lookup C; } calt;"
            build_font(f"ctx{n}.ttf", [f"d{i}" for i in range(10)] + ["plus","minus","times","equal","space","period"], BASE_CMAP, fea)
            print("input", n, shape(f"ctx{n}.ttf", "1" * n)[:2])
        fea = "lookup C { sub d1' " + " ".join(["d0"] * 500) + " d9 by d2; } C;\nfeature calt { lookup C; } calt;"
        build_font("la500.ttf", [f"d{i}" for i in range(10)] + ["plus","minus","times","equal","space","period"], BASE_CMAP, fea)
        print("lookahead 501", shape("la500.ttf", "1" + "0" * 500 + "9")[:1], shape("la500.ttf", "1" + "0" * 499 + "9")[:1])
    except Exception as error:
        print("error", error)
if __name__ == "__main__":
    main()
