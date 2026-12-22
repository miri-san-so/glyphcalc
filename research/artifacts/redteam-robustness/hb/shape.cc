/* Minimal shaper: shape.bin FONT TEXTFILE|-t TEXT [reps] -> glyph names (space separated), shape_full status, time per shape. */
#include <hb.h>
#include <hb-ot.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <string>
#include <chrono>
int main (int argc, char **argv)
{
  if (argc < 3) { fprintf (stderr, "usage: %s FONT (-t TEXT | TEXTFILE) [reps] [-q]\n", argv[0]); return 2; }
  std::string text;
  int argi = 2;
  if (!strcmp (argv[2], "-t")) { text = argv[3]; argi = 4; }
  else { FILE *fp = fopen (argv[2], "rb"); char buf[65536]; size_t got; while ((got = fread (buf, 1, sizeof buf, fp)) > 0) text.append (buf, got); fclose (fp); argi = 3; }
  int reps = argc > argi ? atoi (argv[argi]) : 1;
  bool quiet = argc > argi + 1;
  hb_blob_t *blob = hb_blob_create_from_file (argv[1]);
  hb_face_t *face = hb_face_create (blob, 0);
  hb_font_t *font = hb_font_create (face);
  hb_ot_font_set_funcs (font);
  bool ok = true;
  double best = 1e30;
  hb_buffer_t *buffer = hb_buffer_create ();
  for (int rep = 0; rep < reps; rep++)
  {
    hb_buffer_clear_contents (buffer);
    hb_buffer_add_utf8 (buffer, text.data (), (int) text.size (), 0, -1);
    hb_buffer_guess_segment_properties (buffer);
    auto t0 = std::chrono::steady_clock::now ();
    ok = hb_shape_full (font, buffer, nullptr, 0, nullptr);
    auto t1 = std::chrono::steady_clock::now ();
    double ms = std::chrono::duration<double, std::milli> (t1 - t0).count ();
    if (ms < best) best = ms;
  }
  unsigned len = 0;
  hb_glyph_info_t *info = hb_buffer_get_glyph_infos (buffer, &len);
  if (!quiet)
    for (unsigned idx = 0; idx < len; idx++)
    {
      char name[128];
      hb_font_get_glyph_name (font, info[idx].codepoint, name, sizeof name);
      printf ("%s%s", idx ? " " : "", name);
    }
  printf ("\n");
  fprintf (stderr, "STATUS shape_full=%d glyphs=%u best_ms=%.3f hb=%s\n", (int) ok, len, best, hb_version_string ());
  return 0;
}
