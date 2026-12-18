#include "config.h"

#include <string.h>

typedef struct {
    const uint8_t *next;
    size_t left;
} Reader;

static int skip(Reader *r, size_t n)
{
    if (n > r->left)
        return 0;
    r->next += n;
    r->left -= n;
    return 1;
}

static int byte(Reader *r, uint8_t *value)
{
    if (!r->left)
        return 0;
    *value = *r->next;
    return skip(r, 1);
}

static int word(Reader *r, uint16_t *value)
{
    if (r->left < 2)
        return 0;
    *value = (uint16_t)(r->next[0] | ((unsigned)r->next[1] << 8));
    return skip(r, 2);
}

static int signature(Reader *r)
{
    return r->next && r->left >= 4 && !memcmp(r->next, "CFG\0", 4) && skip(r, 4);
}

static int name(Reader *r, SwmName *out)
{
    uint8_t n;
    if (!byte(r, &n) || n > r->left)
        return 0;
    out->bytes = r->next;
    out->length = n;
    while (out->length && !out->bytes[out->length - 1])
        --out->length;
    return !memchr(out->bytes, 0, out->length) && skip(r, n);
}

static int classes(Reader *r, SwmClasses *out)
{
    uint8_t n;
    if (!byte(r, &n))
        return 0;
    for (size_t i = 0; i < n; ++i)
        if (!name(r, &out->names[i]) || !out->names[i].length)
            return 0;
    out->count = n;
    return 1;
}

int swm_stage_classes(const uint8_t *data, size_t length, SwmClasses *locals,
                      uint8_t *include_globals)
{
    Reader r = { data, length };
    return locals && include_globals && signature(&r) && byte(&r, include_globals)
           && *include_globals <= 1 && classes(&r, locals);
}

int swm_game_config(const uint8_t *data, size_t length, SwmClasses *globals,
                    SwmScene *scenes, size_t capacity, size_t *count)
{
    Reader r = { data, length };
    SwmName unused;
    uint8_t sounds, categories;
    uint16_t total;
    size_t used = 0;
    if (!globals || !scenes || !count || !signature(&r))
        return 0;
    *count = 0;
    for (unsigned i = 0; i < 3; ++i)
        if (!name(&r, &unused))
            return 0;
    if (!skip(&r, 3) || !classes(&r, globals))
        return 0;

    /* Eight palettes, each with a bit mask of stored 16-colour RGB rows. */
    for (unsigned i = 0; i < 8; ++i) {
        uint16_t rows;
        if (!word(&r, &rows))
            return 0;
        for (; rows; rows >>= 1)
            if ((rows & 1) && !skip(&r, 48))
                return 0;
    }
    if (!byte(&r, &sounds))
        return 0;
    for (unsigned i = 0; i < sounds; ++i)
        if (!name(&r, &unused) || !skip(&r, 1))
            return 0;
    if (!word(&r, &total) || total > capacity || !byte(&r, &categories))
        return 0;
    for (unsigned i = 0; i < categories; ++i) {
        uint8_t entries;
        if (!name(&r, &unused) || !byte(&r, &entries) || entries > total - used)
            return 0;
        for (unsigned j = 0; j < entries; ++j) {
            SwmScene *scene = &scenes[used++];
            if (!name(&r, &unused) || !name(&r, &scene->folder) || !scene->folder.length
                || !name(&r, &scene->id) || !byte(&r, &scene->filter))
                return 0;
        }
    }
    if (used != total)
        return 0;
    *count = used;
    return 1;
}

static int compressed_block(Reader *r)
{
    uint16_t lo, hi;
    if (!word(r, &lo) || !word(r, &hi))
        return 0;
    uint32_t length = lo | ((uint32_t)hi << 16);
    return length >= 4 && skip(r, length);
}

int swm_scene_groups(const uint8_t *data, size_t length, SwmObjectGroup *groups,
                     size_t capacity, size_t *count)
{
    static const uint8_t widths[] = { 1, 2, 4, 1, 2, 4, 4, 4, 0, 8, 4, 4 };
    Reader r = { data, length };
    uint8_t layers, n, fields, types[254];
    uint16_t size;
    SwmName unused;
    if (!data || !groups || !count || length < 4 || memcmp(data, "SCN\0", 4))
        return 0;
    *count = 0;
    if (!skip(&r, 20) || !name(&r, &unused) || !skip(&r, 1) || !byte(&r, &layers))
        return 0;
    for (unsigned i = 0; i < layers; ++i)
        if (!skip(&r, 1) || !name(&r, &unused) || !skip(&r, 10) || !word(&r, &size)
            || !skip(&r, 6u * size) || !compressed_block(&r) || !compressed_block(&r))
            return 0;
    if (!byte(&r, &n) || n > capacity)
        return 0;
    for (unsigned i = 0; i < n; ++i) {
        if (r.left < 16)
            return 0;
        memcpy(groups[i].hash, r.next, 16);
        if (!skip(&r, 16) || !byte(&r, &fields) || !fields)
            return 0;
        --fields; /* the implicit first field has no serialized descriptor */
        for (unsigned j = 0; j < fields; ++j)
            if (!skip(&r, 16) || !byte(&r, &types[j]) || types[j] >= sizeof widths)
                return 0;
        if (!word(&r, &groups[i].instances))
            return 0;
        for (unsigned k = 0; k < groups[i].instances; ++k) {
            if (!skip(&r, 10))
                return 0;
            for (unsigned j = 0; j < fields; ++j) {
                if (types[j] == 8) {
                    if (!word(&r, &size) || !skip(&r, 2u * size))
                        return 0;
                } else if (!skip(&r, widths[types[j]])) {
                    return 0;
                }
            }
        }
    }
    if (r.left)
        return 0;
    *count = n;
    return 1;
}
