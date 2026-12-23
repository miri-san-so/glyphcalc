/* RT4-B probe: batch shaper with a budget override and an ops report (public HarfBuzz API plus
 * three globals added by rt4_patch_budget.py).
 *
 * Usage: rt4probe FONT CASES [FEATURES]
 *   FONT      path of the TTF
 *   CASES     text file, one case per line, each a space-separated list of hexadecimal code points
 *   FEATURES  optional comma-separated hb_feature_from_string items, e.g. "ss01" or "ss01,-rlig"
 * A case line may start with "!<max_ops> " and/or "~<max_len> " to set the two variables below for that case.
 * Environment (read by the patched hb-buffer.cc / hb-ot-shape.cc at every shaping):
 *   RT4_MAX_OPS  replaces max_ops for the shaping (any engine version, so an abort can be put anywhere)
 *   RT4_MAX_LEN  replaces max_len (the output growth cap)
 *   RT4_FRESH    if set, every case gets a new hb_buffer_t (max_len is only enforced when the buffer grows,
 *                so a reused buffer hides it)
 *   RT4_ONLY     comma-separated glyph-name prefixes: print only those glyphs (the total count goes to stderr)
 * Prints "VERSION\t<v>" first, then per case:
 *   "<hb_shape_full && hb_buffer_allocation_successful>\t<ops budget>\t<ops left>\t<max_len>\t<glyph>=<cluster>|..."
 */
#include <hb.h>
#include <hb-ot.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vector>
#include <string>

extern int rt4_ops_initial;
extern int rt4_ops_left;
extern unsigned rt4_len_cap;

/* Parse "ss01,-rlig" into HarfBuzz features. */
static std::vector<hb_feature_t> parse_features (const char *text)
{
  std::vector<hb_feature_t> features;
  std::string all (text ? text : "");
  size_t start = 0;
  while (start <= all.size () && !all.empty ())
  {
    size_t comma = all.find (',', start);
    std::string item = all.substr (start, comma == std::string::npos ? std::string::npos : comma - start);
    hb_feature_t feature;
    if (!item.empty () && hb_feature_from_string (item.c_str (), -1, &feature))
      features.push_back (feature);
    if (comma == std::string::npos) break;
    start = comma + 1;
  }
  return features;
}

int main (int argc, char **argv)
{
  if (argc < 3) { fprintf (stderr, "usage: %s FONT CASES [FEATURES]\n", argv[0]); return 2; }
  hb_blob_t *blob = hb_blob_create_from_file (argv[1]);
  hb_face_t *face = hb_face_create (blob, 0);
  hb_font_t *font = hb_font_create (face);
  hb_ot_font_set_funcs (font);
  std::vector<hb_feature_t> features = parse_features (argc > 3 ? argv[3] : NULL);
  FILE *cases = fopen (argv[2], "rb");
  if (!cases) { fprintf (stderr, "cannot open %s\n", argv[2]); return 2; }
  printf ("VERSION\t%s\n", hb_version_string ());
  hb_buffer_t *buffer = hb_buffer_create ();
  std::string line;
  int character;
  bool pending = false;
  while (true)
  {
    character = fgetc (cases);
    if (character != EOF && character != '\n') { line.push_back ((char) character); pending = true; continue; }
    if (character == EOF && !pending) break;
    std::vector<uint32_t> codepoints;
    const char *cursor = line.c_str ();
    char *next = NULL;
    /* Optional per-case budget prefix: "!<max_ops> " and/or "~<max_len> " (sets the env var for this case). */
    unsetenv ("RT4_MAX_OPS");
    unsetenv ("RT4_MAX_LEN");
    while (*cursor == '!' || *cursor == '~')
    {
      const char *name = *cursor == '!' ? "RT4_MAX_OPS" : "RT4_MAX_LEN";
      long value = strtol (cursor + 1, &next, 10);
      char number[32];
      snprintf (number, sizeof number, "%ld", value);
      setenv (name, number, 1);
      cursor = next;
      while (*cursor == ' ') cursor++;
    }
    while (*cursor)
    {
      unsigned long value = strtoul (cursor, &next, 16);
      if (next == cursor) break;
      codepoints.push_back ((uint32_t) value);
      cursor = next;
    }
    if (getenv ("RT4_FRESH")) { hb_buffer_destroy (buffer); buffer = hb_buffer_create (); }  /* max_len is checked only when the buffer grows */
    hb_buffer_clear_contents (buffer);
    hb_buffer_add_utf32 (buffer, codepoints.data (), (int) codepoints.size (), 0, (int) codepoints.size ());
    hb_buffer_guess_segment_properties (buffer);
    rt4_ops_initial = rt4_ops_left = 0;
    rt4_len_cap = 0;
    /* Status 1 only if hb_shape_full returned true AND the buffer is still "successful": 12.x-15.x
     * report a max_ops abort only through hb_buffer_allocation_successful(), not the return value. */
    int status = (int) hb_shape_full (font, buffer, features.data (), (unsigned) features.size (), NULL);
    status = status && hb_buffer_allocation_successful (buffer);
    unsigned count = 0;
    hb_glyph_info_t *infos = hb_buffer_get_glyph_infos (buffer, &count);
    printf ("%d\t%d\t%d\t%u\t", status, rt4_ops_initial, rt4_ops_left, rt4_len_cap);
    /* RT4_ONLY=res,hs prints only glyphs whose names start with one of the prefixes (huge lines). */
    const char *only = getenv ("RT4_ONLY");
    unsigned printed = 0;
    for (unsigned index = 0; index < count; index++)
    {
      char name[128];
      if (!hb_font_get_glyph_name (font, infos[index].codepoint, name, sizeof name))
        snprintf (name, sizeof name, "gid%u", infos[index].codepoint);
      if (only)
      {
        bool keep = false;
        std::string prefixes (only);
        size_t start = 0;
        while (start <= prefixes.size ())
        {
          size_t comma = prefixes.find (',', start);
          std::string prefix = prefixes.substr (start, comma == std::string::npos ? std::string::npos : comma - start);
          if (!prefix.empty () && strncmp (name, prefix.c_str (), prefix.size ()) == 0) { keep = true; break; }
          if (comma == std::string::npos) break;
          start = comma + 1;
        }
        if (!keep) continue;
      }
      printf ("%s%s=%u", printed++ ? "|" : "", name, infos[index].cluster);
    }
    if (only) fprintf (stderr, "glyphs\t%u\n", count);
    printf ("\n");
    fflush (stdout);
    line.clear ();
    pending = false;
    if (character == EOF) break;
  }
  return 0;
}
