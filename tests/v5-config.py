"""Host regression tests for the generic RSDKv5 metadata parser; no game data required."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / "src/port/v5"

harness = r"""
#include "config.h"
#include <assert.h>
#include <string.h>

static void stage_test(void)
{
    const uint8_t stage[] = {'C','F','G',0, 1,3, 1,'A', 1,'B', 1,'A'};
    SwmClasses classes;
    uint8_t globals;
    assert(swm_stage_classes(stage, sizeof stage, &classes, &globals));
    assert(globals == 1 && classes.count == 3);
    assert(classes.names[0].length == 1 && classes.names[0].bytes[0] == 'A');
    assert(classes.names[1].length == 1 && classes.names[1].bytes[0] == 'B');
    assert(classes.names[2].length == 1 && classes.names[2].bytes[0] == 'A');
    for (size_t n = 0; n < sizeof stage; ++n)
        assert(!swm_stage_classes(stage, n, &classes, &globals));
    uint8_t malformed[sizeof stage];
    memcpy(malformed, stage, sizeof stage);
    malformed[4] = 2;
    assert(!swm_stage_classes(malformed, sizeof malformed, &classes, &globals));
    memcpy(malformed, stage, sizeof stage);
    malformed[7] = 0;
    assert(!swm_stage_classes(malformed, sizeof malformed, &classes, &globals));
}

static void scene_test(void)
{
    uint8_t scene[512] = {'S','C','N',0};
    size_t pos = 23; /* empty metadata name, zero layers */
    scene[pos++] = 1; /* one synthetic object group */
    memset(scene + pos, 0xAB, 16);
    pos += 16;
    scene[pos++] = 13; /* implicit field + every supported serialized type */
    size_t type_offset = pos + 16;
    for (uint8_t type = 0; type < 12; ++type) {
        pos += 16;
        scene[pos++] = type;
    }
    scene[pos++] = 1;
    scene[pos++] = 0; /* one instance */
    pos += 10; /* object slot and coordinates */
    const uint8_t widths[] = {1,2,4,1,2,4,4,4,0,8,4,4};
    for (uint8_t type = 0; type < 12; ++type) {
        if (type == 8) {
            scene[pos++] = 2;
            scene[pos++] = 0;
            pos += 4; /* two UTF-16 code units */
        } else {
            pos += widths[type];
        }
    }
    SwmObjectGroup groups[1];
    size_t count = 0;
    assert(swm_scene_groups(scene, pos, groups, 1, &count));
    assert(count == 1 && groups[0].instances == 1);
    for (size_t i = 0; i < 16; ++i)
        assert(groups[0].hash[i] == 0xAB);
    for (size_t n = 0; n < pos; ++n)
        assert(!swm_scene_groups(scene, n, groups, 1, &count));
    assert(!swm_scene_groups(scene, pos, groups, 0, &count));
    assert(!swm_scene_groups(scene, pos + 1, groups, 1, &count));
    scene[type_offset] = 12;
    assert(!swm_scene_groups(scene, pos, groups, 1, &count));
}

int main(void)
{
    stage_test();
    scene_test();
    return 0;
}
"""

with tempfile.TemporaryDirectory() as working:
    tmp = Path(working)
    (tmp / "test.c").write_text(harness)
    subprocess.run(
        ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", src,
         tmp / "test.c", src / "config.c", "-o", tmp / "test"],
        check=True,
    )
    subprocess.run([tmp / "test"], check=True)
    print("RSDKv5 metadata parser checks passed")
