#ifndef SWM_NATIVE_CONFIG_H
#define SWM_NATIVE_CONFIG_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Views borrow the decoded resource until the caller releases it. */
typedef struct {
    const uint8_t *bytes;
    size_t length;
} SwmName;

typedef struct {
    SwmName names[255];
    size_t count;
} SwmClasses;

typedef struct {
    SwmName folder;
    SwmName id;
    uint8_t filter;
} SwmScene;

typedef struct {
    uint8_t hash[16];
    uint16_t instances;
} SwmObjectGroup;

/* Walk the serialized object table without decoding graphics or tile data. */
int swm_scene_groups(const uint8_t *data, size_t length, SwmObjectGroup *groups,
                     size_t capacity, size_t *count);

/* Reads the v5U configuration through the scene list. Any following global
 * variable data belongs to the engine. All outputs are invalid on failure. */
int swm_game_config(const uint8_t *data, size_t length, SwmClasses *globals,
                    SwmScene *scenes, size_t capacity, size_t *count);

/* Read the registration prefix only. Preserve order and duplicate slots.
 * The caller prepends globals exactly when include_globals is set. */
int swm_stage_classes(const uint8_t *data, size_t length, SwmClasses *locals,
                      uint8_t *include_globals);

#ifdef __cplusplus
}
#endif
#endif
