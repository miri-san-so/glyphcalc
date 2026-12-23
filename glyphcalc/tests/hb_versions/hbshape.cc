/* Batch shaper for the GlyphCalc HarfBuzz version matrix (public HarfBuzz API only).
 *
 * Usage: hbshape FONT CASES [SCRIPT [LANGUAGE]]
 *   FONT      path of the TTF
 *   CASES     text file, one case per line; a case is a space-separated list of hexadecimal code points
 *             (an empty line is the empty text), so that any text is representable
 *   SCRIPT    optional ISO 15924 tag (e.g. Arab); direction is forced to LTR when given
 *   LANGUAGE  optional BCP 47 tag (e.g. ar)
 * Prints one line per case: "<hb_shape_full status 0|1>\t<glyph name>=<cluster>|<glyph name>=<cluster>|..."
 * Clusters are code point indexes (the buffer is filled with UTF-32).
 * The first output line is "VERSION\t<hb_version_string>".
 * With the sanitizer patch (patch_sanitizer.py) and HB_SAN_REPORT=1 the sanitizer budget report goes to stderr.
 */
#include <hb.h>
#include <hb-ot.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vector>
#include <string>

int main (int argc, char **argv)
{
  if (argc < 3) { fprintf (stderr, "usage: %s FONT CASES [SCRIPT [LANGUAGE]]\n", argv[0]); return 2; }
  hb_blob_t *blob = hb_blob_create_from_file (argv[1]);
  hb_face_t *face = hb_face_create (blob, 0);
  hb_font_t *font = hb_font_create (face);
  hb_ot_font_set_funcs (font);
  FILE *cases = fopen (argv[2], "rb");
  if (!cases) { fprintf (stderr, "cannot open %s\n", argv[2]); return 2; }
  printf ("VERSION\t%s\n", hb_version_string ());
  hb_buffer_t *buffer = hb_buffer_create ();
  std::string line;
  int ch;
  bool pending = false;
  while (true)
  {
    ch = fgetc (cases);
    if (ch != EOF && ch != '\n') { line.push_back ((char) ch); pending = true; continue; }
    if (ch == EOF && !pending) break;
    std::vector<uint32_t> codepoints;
    const char *cursor = line.c_str ();
    char *next = NULL;
    while (*cursor)
    {
      unsigned long value = strtoul (cursor, &next, 16);
      if (next == cursor) break;
      codepoints.push_back ((uint32_t) value);
      cursor = next;
    }
    hb_buffer_clear_contents (buffer);
    hb_buffer_add_utf32 (buffer, codepoints.data (), (int) codepoints.size (), 0, (int) codepoints.size ());
    if (argc > 3)
    {
      hb_buffer_set_script (buffer, hb_script_from_string (argv[3], -1));
      hb_buffer_set_direction (buffer, HB_DIRECTION_LTR);
      if (argc > 4) hb_buffer_set_language (buffer, hb_language_from_string (argv[4], -1));
    }
    else
      hb_buffer_guess_segment_properties (buffer);
    int status = (int) hb_shape_full (font, buffer, NULL, 0, NULL);
    unsigned count = 0;
    hb_glyph_info_t *infos = hb_buffer_get_glyph_infos (buffer, &count);
    printf ("%d\t", status);
    for (unsigned index = 0; index < count; index++)
    {
      char name[128];
      if (!hb_font_get_glyph_name (font, infos[index].codepoint, name, sizeof name))
        snprintf (name, sizeof name, "gid%u", infos[index].codepoint);
      printf ("%s%s=%u", index ? "|" : "", name, infos[index].cluster);
    }
    printf ("\n");
    line.clear ();
    pending = false;
    if (ch == EOF) break;
  }
  return 0;
}
