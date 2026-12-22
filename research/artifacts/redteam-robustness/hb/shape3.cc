/* Batch shaper with internal budget report.
 * Usage: shape2 FONT LINESFILE -> per line: "<ok>\t<ops_left>/<ops_budget>\t<len_out>/<max_len>\t<ms>\t<glyph names>" */
#include "hb.hh"
#include "hb-buffer.hh"
#include <hb-ot.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <string>
#include <chrono>
#include <fstream>
extern int hbrt_ops_left_last;
int main (int argc, char **argv)
{
  hb_blob_t *blob = hb_blob_create_from_file (argv[1]);
  hb_face_t *face = hb_face_create (blob, 0);
  hb_font_t *font = hb_font_create (face);
  hb_ot_font_set_funcs (font);
  bool names = !getenv ("NO_NAMES");
  std::ifstream in (argv[2]);
  std::string line;
  hb_buffer_t *buffer = hb_buffer_create ();
  while (std::getline (in, line))
  {
    hb_buffer_clear_contents (buffer);
    hb_buffer_add_utf8 (buffer, line.data (), (int) line.size (), 0, -1);
    hb_buffer_guess_segment_properties (buffer);
    unsigned inlen = hb_buffer_get_length (buffer);
    auto t0 = std::chrono::steady_clock::now ();
    bool ok = hb_shape_full (font, buffer, nullptr, 0, nullptr);
    auto t1 = std::chrono::steady_clock::now ();
    long long budget = (long long) inlen * HB_BUFFER_MAX_OPS_FACTOR;
    if (budget < HB_BUFFER_MAX_OPS_MIN) budget = HB_BUFFER_MAX_OPS_MIN;
    unsigned len = 0;
    hb_glyph_info_t *info = hb_buffer_get_glyph_infos (buffer, &len);
    printf ("%d\t%d/%lld\t%u/%u\t%.3f\t", (int) ok, hbrt_ops_left_last, budget, len, (unsigned) buffer->max_len,
            std::chrono::duration<double, std::milli> (t1 - t0).count ());
    if (names)
      for (unsigned idx = 0; idx < len; idx++)
      {
        char name[128];
        hb_font_get_glyph_name (font, info[idx].codepoint, name, sizeof name);
        printf ("%s%s", idx ? " " : "", name);
      }
    printf ("\n");
  }
  return 0;
}
