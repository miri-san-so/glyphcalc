"""Count lookups HarfBuzz skips by digest for a line (scratch, MEASURED)."""
import sys
import uharfbuzz as hb
for path in sys.argv[2:]:
    font = hb.Font(hb.Face(hb.Blob.from_file_path(path)))
    counts = {"start": 0, "skipped": 0}
    def on_message(message):
        if message.startswith("start lookup"):
            counts["start"] += 1
        elif message.startswith("skipped lookup"):
            counts["skipped"] += 1
        return True
    buffer = hb.Buffer(); buffer.add_str(sys.argv[1]); buffer.guess_segment_properties()
    buffer.set_message_func(on_message)
    hb.shape(font, buffer)
    print(f"{sys.argv[1]:12} {path.split('/')[-1]:28} lookups started {counts['start']}  skipped by digest {counts['skipped']}")
