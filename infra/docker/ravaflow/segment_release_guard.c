/* Written by serac; it holds nothing of r.avaflow.
 *
 * GRASS keeps a small map whole in memory and then makes no blocks for it. Its Segment_close() knows
 * that, its Segment_release() does not (version 8.4.1): it gives back blocks that were never made.
 * r.avaflow calls the second at its end, so with small maps it stops with a memory fault after its
 * work is done. For such a map this gives back the memory instead, and leaves all others to GRASS.
 * It is loaded before GRASS's own library (LD_PRELOAD in the Dockerfile).
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stddef.h>
#include <grass/gis.h>
#include <grass/segment.h>

int Segment_release(SEGMENT *segment)
{
    int (*of_grass)(SEGMENT *) = (int (*)(SEGMENT *))dlsym(RTLD_NEXT, "Segment_release");

    if (segment->open != 1 || segment->scb != NULL)
        return of_grass(segment);
    G_free(segment->cache);
    segment->cache = NULL;
    segment->open = 0;
    return 1;
}
