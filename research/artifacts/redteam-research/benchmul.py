"""Time one max-length N x N product in the M2 fonts and fit the growth exponent."""
import time, math, uharfbuzz as hb
D = "/Users/miri/Desktop/apps/font-calculator/research/artifacts/arith-design/mulnn%d.ttf"
prev = None
for N in (3, 5, 10, 20, 30):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(D % N)))
    text = "9" * N + "*" + "9" * N + "="
    base = "x"
    def t(s, reps):
        best = 1e9
        for _ in range(5):
            a = time.perf_counter()
            for _ in range(reps):
                b = hb.Buffer(); b.add_str(s); b.guess_segment_properties(); hb.shape(font, b, {})
            best = min(best, (time.perf_counter() - a) / reps)
        return best
    reps = max(2, 400 // (N * N))
    tm = t(text, reps)
    msg = f"N={N:3d} {tm*1e3:8.2f} ms"
    if prev: msg += f"  local exponent {math.log(tm/prev[1])/math.log(N/prev[0]):.2f}"
    print(msg); prev = (N, tm)
