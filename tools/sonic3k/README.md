# Sonic 3 & Knuckles (Origins) research

Research and reconstruction of the Origins game logic. Sonic 3 & Knuckles is
listed in the Plus menu's Games page after Sonic 2 and starts in Angel Island
Zone 1, where Sonic walks, runs, rolls and jumps on the engine's own
collision; the rest of the game is not reconstructed yet (see **Engine
integration** at the end). Sonic Mania's logic and the other games are
unchanged. Do not copy the Windows executable, original game assets or
generated binary analysis data into the repository.

## Reproduce the callback inventory

On a development machine with Python 3 and GNU binutils:

```sh
python3 tools/sonic3k/inspect_callbacks.py /path/to/SonicOrigins.exe -o /tmp/s3k-callbacks.json
```

The current tool recognizes the inspected PE32+ build (PE timestamp
2023-09-15 08:51:07 UTC, image base 0x140000000). It is not a generic Origins
version detector. Analysis is static and never executes the PE. Results
describe the original Windows ABI, not native ARM layouts.

Observed: 405 registration records, 2,905 non-null callback slots, 2,432
distinct callback RVAs; all 66 configured global/stage classes for Angel Island
Act 1 are covered by the inventory. Null callbacks are expected. Six helper
classes use a shorter registration sequence.

The callback entry point is not always the implementation. For example,
Player Update (RVA 0x1d7f00) forwards to 0x1ed450, Player Create (0x1d7f40)
to 0x1e0730 and Ring Create (0x1ee080) to 0x1ee0d0. Ring Update forwards to
a shared state dispatcher. Function addresses are useful for analysis only.

## Initial scene compatibility audit

The original Angel Island Act 1 scene contains 104 placed Ring entities,
12 Spring entities and one Player entity. Compare the editable schema with
Sonic-Mania-Decompilation-Plus at d7f4614c7bcb645f953487d6c3cc5b129dc732d3.

| Object | Origins serialized fields (excluding engine filter) | Findings |
| --- | --- | --- |
| Ring | type, planeFilter, moveType, amplitude, speed, angle | Same names as Mania; check enum values, runtime behavior and assets |
| Spring | type, flipFlag, onGround, planeFilter, twirl, swap, passThrough, velOverride | Last four are not registered by the Mania Spring serializer |
| Player | characterID | Same field name; does not establish physics compatibility |

The Origins scene uses int32 (type 5) for several fields registered as enum
in Mania. Both occupy four serialized bytes; semantic compatibility still
needs verification. Spring's additional fields use bool32, uint8, bool32,
and int16 respectively.

## Prototype sequence

1. Confirm asset paths, animation IDs, type values, globals and state-machine
   behavior for the Player, Ring and Spring.
2. Introduce a separate game-logic selection path before loading v5U classes,
   rather than registering incompatible objects alongside Mania classes.
3. Build a minimal native Angel Island Act 1 test with a desktop test target;
   explicitly track unsupported classes and avoid silent placeholder behavior.
4. Implement collision, camera, physics, and stage setup before enabling
   normal gameplay. Preserve the existing Mania and retro game paths.
5. Test on desktop before cross-compiling for webOS ARM.

References: RSDKv5-Decompilation public RegisterObject API and Scene loader;
S3KOEditorLink's public game-link interface. The latter is Windows-specific
and is not a native game implementation.


## Experimental headless movement probe

The standalone probe uses a single point sensor and approximate physics, not
the original Origins player implementation. No sprite rendering, wall or
ceiling collision, loop traversal, moving platforms or game integration yet.
It can replay fixed input sequences against the two foreground layers.

```sh
cd tools/sonic3k
python3 export_aiz.py /path/to/Sonic3ku.rsdk /tmp/aiz.geo
c++ -std=c++17 -Wall -Wextra -Werror geometry_probe.cpp -o /tmp/geometry_probe
c++ -std=c++17 -Wall -Wextra -Werror movement_probe.cpp -o /tmp/movement_probe
python3 test_movement_probe.py /tmp/movement_probe /tmp/aiz.geo
/tmp/movement_probe /tmp/aiz.geo 0 right-jump
```

The movement probe prints CSV per simulated frame. Keep the generated fixture
local. Tested with the supplied pack: both planes pass idle, jump, left,
right and right-jump smoke checks. These are not gameplay fidelity tests.


## Desktop tile viewer

The separate Python viewer renders original GIF tiles and four scene layers
from a locally supplied pack; the native C++ movement probe drives the player
marker through an interactive stdin/stdout protocol. Requires Python 3, Pillow
and (for interactive mode) Tk. No new dependency for the production build.

```sh
cd tools/sonic3k
python3 -m pip install Pillow
c++ -std=c++17 -Wall -Wextra -Werror movement_probe.cpp -o /tmp/movement_probe
python3 viewer.py /path/to/Sonic3ku.rsdk /tmp/movement_probe
# Headless screenshot:
python3 viewer.py /path/to/Sonic3ku.rsdk /tmp/movement_probe --preview /tmp/aiz.png --frames 60
```

Arrows move, Space jumps, Esc exits. Fixed 60 Hz simulation. The viewer uses
the GIF palette, basic parallax and a debug marker, not authentic game rendering.
No animated tiles, scanline palette/scroll changes, sprite animations, walls,
ceiling collisions or platform dynamics yet. Headless rendering and the ten
movement smoke scenarios were tested locally; interactive GUI not yet tested
in a graphical desktop session. Never commit generated screenshots or assets.


## Original Sonic sprite preview

The viewer now loads the local Origins 3K_Players/Sonic.bin animation
definitions and their indexed GIF sheet. The original frame bounds, pivots,
durations, speed and loop indexes drive a basic Idle/Walk/Jog/Run/Jump
preview. Facing is mirrored on input. The point sensor is aligned to the
outer hitbox bottom; this is not yet a full player collision box.
Animation state selection and velocity thresholds are approximations.
No runtime palette changes, rotated sprites or original player state machine.

```sh
python3 test_sprite_animation.py /path/to/Sonic3ku.rsdk
python3 viewer.py /path/to/Sonic3ku.rsdk /tmp/movement_probe --preview /tmp/aiz.png --frames 145
```

Sonic's 77 animation groups / 615 frames parsed successfully in the supplied
pack. Tails and Knux have invalid or unresolved sheet/rectangle references
in their Continue animations; the strict parser rejects those files for now.
No assets are included in this branch.


## Experimental wall, ceiling and fixed ring interactions

The C++ probe now checks wall/roof solidity bits and flipped tile masks with
approximate body sensors and subpixel movement sweeps. Original angle-aware
physics, slopes at high speeds, loops, and dynamic collision are not implemented.
The Python viewer loads 104 fixed normal rings from the original AIZ1 scene,
draws their original sprite frames, counts collected rings and shows sparkles.
Collection bounds and animation timing are approximate; other ring types,
sound, ring loss and native RSDK object integration are not implemented.

After rebuilding the movement probe:
```sh
python3 test_interactions.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
python3 viewer.py /path/to/Sonic3ku.rsdk /tmp/movement_probe --preview /tmp/aiz.png --frames 170
```

Ten previous movement and six sprite tests pass; synthetic wall and roof
scenarios on both planes, fixed ring parsing and collection checks pass.


## Experimental spindash and springs

Hold Down while almost stationary, tap Space to charge, then release Down.
C++ implements charge, rolling and approximate spring impulses; the viewer
loads all twelve AIZ1 spring positions and the original spring animations.
This is not yet original physics: special spring options, slope rotation,
full hitboxes and original spring twirl states are not implemented.
The interactive protocol changed; rebuild the probe before launching the viewer.

```sh
c++ -std=c++17 -Wall -Wextra -Werror movement_probe.cpp -o /tmp/movement_probe
python3 test_springs.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

Local tests passed for charging/release, synthetic vertical and horizontal
spring activation on both planes, original spring inventory, previous
movement, sprite and ring tests. No original assets are committed.


## Experimental monitors, static spikes and Cyclone contacts

The AIZ1 preview loads 11 normal monitors, seven static upward spike objects
and three Cyclone enemies from the local scene. Two moving spike objects are
not implemented. Cyclone remains stationary; its original AI, movement,
attack logic and animations are not reconstructed. Monitor rewards and
damage use approximate contact checks; shield graphics are temporary circles,
not the original shield animations. The preview tracks rings, lives and score,
time-limited immunity and speed shoes, and sends knockback/reset/speed flags
to the C++ movement probe. Lost rings are not scattered or recoverable yet.
Respawning does not restore all stage objects or handle checkpoints; falling
out of the level still uses the previous debug reset. No native game integration.

Rebuild the probe and run the local test:

```sh
c++ -std=c++17 -Wall -Wextra -Werror movement_probe.cpp -o /tmp/movement_probe
python3 test_objects.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

The previous movement, spring, animation and wall/roof/ring tests pass
alongside the new inventory, reward, damage and native action checks.
No original game assets are committed.


## Linear platforms and Cyclone patrol preview

All three AIZ1 linear Platform entities are loaded with original center,
amplitude, speed, sprite frame and top hitbox. The sinusoidal approximation
uses a shared native frame counter. The C++ point sensor can land on, ride
and jump from the platform; side/underside collision, crushing, full
hitboxes and collapsing platforms remain unimplemented.
Cyclone has an experimental bounded patrol and turning animation, not
reconstructed original AI or terrain following.

Rebuild the probe and run:
```sh
c++ -std=c++17 -Wall -Wextra -Werror movement_probe.cpp -o /tmp/movement_probe
python3 test_platforms.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```
Original platform inventory, synthetic horizontal/vertical rider tests
on both planes, patrol and moving contact, and previous movement,
spring, damage, ring and sprite tests passed locally.


## Collision path switches

Read all 14 original AIZ1 PlaneSwitch entities into a local fixture. The
native probe uses the public Mania PlaneSwitch reference for angle, size,
side-specific plane and draw-priority flags and ground-only activation.
The desktop viewer exposes the current plane and approximates foreground
priority. The foot-to-center offset and timing remain preview approximations.
This does not implement angle-aware slope physics, rolling on walls, ceilings
or complete loops. The original loop routes have not been played through.

Rebuild and run:
```sh
c++ -std=c++17 -Wall -Wextra -Werror movement_probe.cpp -o /tmp/movement_probe
python3 test_plane_switches.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```
Original inventory and synthetic bidirectional, rotated, ground-only and
reset tests passed. Previous movement, interactions, springs, objects,
platforms and sprite tests also passed locally. No original assets committed.


## Experimental floor-angle physics

The native probe reads the angle of the contacted floor from TileConfig,
including horizontal and vertical flip transforms. Ground speed is adjusted
by a sinusoidal slope force for walking and rolling. The desktop preview
rotates the original sprite about its foot sensor. Only floor-like angles
(abs(angle) < 48 in 256 units/turn) receive slope acceleration and rotation.
This is a horizontal-speed approximation, not the original tangent-speed
physics, wall/ceiling adhesion or a complete loop implementation.

Rebuild the probe (interactive protocol now includes the angle) and run:
```sh
c++ -std=c++17 -Wall -Wextra -Werror movement_probe.cpp -o /tmp/movement_probe
python3 test_slopes.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

Synthetic slope tests on both planes and mirrored ramps, reset and jump
checks and original sprite rotation tests pass. Previous movement,
interactions, springs, objects, platforms, switches and sprite tests pass.
A real AIZ1 slope was reached in the preview. No original assets committed.


## Experimental four-direction surface probe

A separate native C++17 probe queries floor, right-wall, ceiling and
left-wall boundaries from the existing geometry fixture. It reads the
directional tile angles and applies flip transforms. Its experimental rider
tracks a single contact point using tangent speed and local boundary
selection, detaches on a jump or insufficient ceiling speed. The existing
movement probe and desktop viewer are unchanged.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 surface_probe.cpp -o /tmp/surface_probe
python3 test_surface_probe.py /tmp/surface_probe
python3 export_aiz.py /path/to/Sonic3ku.rsdk /tmp/aiz.geo
python3 test_surface_probe.py /tmp/surface_probe --real /tmp/aiz.geo
```

The asset-free synthetic circular fixture tests all four modes and both
directions of traversal on both collision planes, jump and ceiling
detachment. The optional real AIZ fixture confirms the spawn floor on
both planes. The actual AIZ loop route is not yet verified. Full player
body/sensor pairs, integration with plane switches, airborne collisions
and reattachment, and native game logic remain outstanding. Synthetic
test success does not establish original Origins physics fidelity.


## Original AIZ1 double-loop regression and graphical replay

The standalone surface probe now accepts the original local PlaneSwitch
fixture. The attached rider updates its plane and draw priority with a
rotated approximate body-center offset. This fixes loss of contact at the
top of both original loops in the tested forward route (start x=10480).
The regression tests require all four surface modes, the A-to-B switch
on each ceiling, the return to A after exit, and uninterrupted attachment.
Initial tangent speeds of 8, 10, 12 and 16 pass both loops; 6 detaches
before reaching the ceiling. Disabling switches at speed 10 also fails.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 surface_probe.cpp -o /tmp/surface_probe
python3 test_real_loops.py /tmp/surface_probe /path/to/Sonic3ku.rsdk
python3 loop_replay.py /tmp/surface_probe /path/to/Sonic3ku.rsdk /tmp/aiz-loops.gif
```

The GIF is a deterministic visualization of the contact-point trace with
original tiles and rotated Sonic sprites; it is not interactive gameplay.
No generated images or original game assets are committed. The normal
viewer still uses the original movement probe; merging both physics
implementations, full body sensors, airborne reattachment, reverse
traversal of the actual loops and integration with gameplay remain open.
The synthetic surface tests, ten movement tests, slope tests and sprite
tests also passed locally.


## Opt-in integrated double-loop gameplay preview

The ordinary C++ movement probe and standalone surface probe now share
surface.hpp. Enable experimental tangent tracking in the viewer with
--surface. At grounded speeds of at least 7 px/frame near a plane-changing
switch, the player can hand off to the directional contact tracker.
The viewer continues to run its usual ring, object, damage and animation
updates. It returns to conventional floor movement after leaving the
switch region. The contact point is converted back to an upright foot
sensor on detachment. Rebuild both binaries (interactive protocol changed).

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
c++ -std=c++17 -Wall -Wextra -Werror -O2 surface_probe.cpp -o /tmp/surface_probe
python3 test_integrated_loops.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --gif /tmp/loops.gif
python3 viewer.py /path/to/Sonic3ku.rsdk /tmp/movement_probe --surface --start 10440 750
```

The optional debug spawn overrides only the temporary geometry fixture.
Hold Down, tap Space four times, then release Down and hold Right.
The automated test drives the ordinary viewer input/update path with
the actual AIZ1 rings, springs, platforms, objects and switches. It
observes all four contact modes and both planes in both loops, collects
15 rings, retains three lives, returns to ordinary physics after 192
frames from spindash release, and jumps/lands afterward. The GIF is a
recording of that scripted input, not a prerecorded surface trace.

This remains an opt-in experimental desktop mode. The full route from
the original level start, reverse original loops, general airborne
reattachment to walls/ceilings, full body sensors, spring/platform
contacts while tangent tracking, and native RSDK/webOS integration are
not validated. No original data or generated images are committed.


## Experimental StarPost checkpoints and fatal falls

The single original AIZ1 StarPost (ID 2) is loaded from the local scene
and rendered using the original pole and bulb frames. On proximity contact,
the preview requests a native checkpoint save, including plane and draw
priority. The native probe checks for a floor up to 64 pixels below the
post, stores its contact position, and resets movement/rolling/platform/
surface tracking on respawn. Falling past the scene now costs a life in
the viewer even with rings, shields or invincibility, rather than silently
resetting the debug position. Zero lives stop simulation input.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_checkpoints.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

Rebuild required for the updated interactive protocol. Tests verify the
original post contact and respawn at (10104,624) on both planes, fallback
to original spawn before activation, fatal fall and game-over input guard.
The integrated double-loop regression and previous movement, sprite,
platform, switch, slope, object, ring and spring tests pass.

This is a preview-only checkpoint, not a reconstruction of original
StarPost behavior. No bonus stages, persistent save data, timer restoration,
full stage reload, death animation or recovered scattered rings. Previously
consumed objects stay consumed across lives; score is retained. The native
probe rejects an invalid checkpoint floor rather than searching other planes.
No original assets or generated images are committed.


## Collapsing ledge preview

The four original AIZ1 CollapsingPlatform regions use the separate Platform
tile layer (serialized layer ID 3). The native geometry probe now accepts
an optional third collision layer, limited to those regions. Contact starts
a countdown; the tiles are removed in a staggered direction based on the
serialized type and delay, and the Python renderer draws falling fragments
from the same tiles. A distance/time-based respawn approximation restores
the tiles when the player leaves the region. Original floor masks and plane
flags are retained. The rest of the Platform layer, original exact timing,
full collision sensors, events, ropes and other stage objects are not yet
implemented. No original data are committed.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_collapses.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

All four original regions were tested individually for landing, delay,
collapse and falling. A synthetic plane-B scenario confirms landing on
the lower floor and distance-based restoration. Existing regression
scripts passed with the updated binaries; the full start-to-finish route
and the loop route with every optional stage object enabled remain untested.


## Saruder and Tulippon preview encounters

Load five Saruder and two Tulippon placements from the original AIZ1 scene.
Use the original multipart monkey sprites and plant firing frames. A
proximity timer triggers approximate ballistic coconut/spike projectiles;
contact uses the existing preview damage and defeat logic. Projectile
terrain collision, original timing, enemy AI and the unknown Saruder
serialized field are not reconstructed. This remains Python preview logic,
not native RSDK game logic.

```sh
python3 test_enemies.py /path/to/Sonic3ku.rsdk
```

Local tests confirm inventory, firing, projectile hit and expiry, single
defeat reward, original sprite loading, the existing object regression and
the integrated double-loop regression. No original assets committed.


## Breakable wall preview

Read both original AIZ1 BreakableWall entities and their 2x7 Platform-layer
tile regions. Slot 277 has onlyKnux=1; slot 268 is unrestricted. The
native probe uses an approximate lateral body collision, accepts a grounded
rolling attack at 4.5 px/frame or faster for unrestricted walls, and refuses
Sonic attacks on the restricted wall. A Knuckles permission flag exists in
the local test fixture only, not a playable Knuckles implementation.
The viewer removes original wall graphics and renders falling fragments.
No full wall hitbox, surface-tracker collision, fire shield/super attacks,
stage reload or exact original debris behavior yet.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_walls.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

All 16 synthetic side-contact tests passed across both planes/directions.
The unrestricted original wall was broken by Sonic's spindash using a
debug spawn. The Knuckles restriction was verified in synthetic geometry;
the actual Knuckles route has not been played. The integrated double-loop,
collapse, checkpoint and additional enemy regressions also passed.
No original game assets are committed.


## Swing rope preview

All four original AIZ1 SwingRope entities are read with their serialized
ropeSize and angleOffset. The articulated chain is based on the related
Mania SwingRope reference (11 * sin512, 3 phase units per frame, 16-pixel
segments). The C++ probe and desktop renderer calculate the same approximate
handle position. Airborne proximity grabs the handle, follows it until
jump or knockback, and releases with a directional impulse or partial
horizontal momentum and partial vertical momentum. A 30-frame grab
cooldown prevents immediate reattachment. The original HangGimmick and
rope sprite frames are rendered. The interactive protocol has one new
field; rebuild the probe.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_ropes.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

Tests verify all four actual rope locations on both planes, using debug
spawns near the handles, following the computed chain, directional
release, initial cooldown and reset. The existing 15 regression scripts
also passed. The full route and rope-to-rope transfers were not tested.
No full-body collision while hanging, exact Origins rope physics, sound,
or ZipRope behavior yet. The ZipRope serialized fields and sprite resources
still need identification. No original assets or generated images committed.


## Experimental zip rope

Read the original AIZ1 ZipRope placement and trace the cable in the FG Low
tile layer. The estimated route is (8704,480) to (9616,708).
The native probe implements airborne grabbing, acceleration, following,
jump/automatic release and interruption by knockback or reset.
The two unidentified serialized attributes are not interpreted.
The original cable tiles and Sonic HangGimmick frames are rendered;
the swing-rope handle is a temporary stand-in and returns immediately to
the start when released. The traversal speed, catch bounds and endpoint
are preview approximations, not reconstructed Origins behavior.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_zip_rope.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

Both collision planes pass grab, full traversal (132 frames), automatic
release, jump, knockback and reset from a debug spawn with other optional
native fixtures empty. All 16 earlier regression scripts passed locally.
Full-body collisions while hanging, landing after the zip, transfers
from the swing ropes and the entire level route with all fixtures enabled
remain untested. WaterfallLog still needs implementation. No original
assets or generated images are committed.


## Experimental waterfall log

Load the original AIZ1 WaterfallLog (slot 192), its serialized vertical
fallSpeed (1 px/frame), and the original 48-pixel-wide platform hitbox.
The native movement probe reuses platform riding logic, starts descent
on landing, stops at the first floor below the log across its width on
either plane, and resets the log on player respawn. The desktop viewer
uses the original Idle and Splash1 frames at the reported native position.
The resulting descent is 624 pixels, ending at Y=1392.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_waterfall_log.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

The targeted original-geometry tests verify landing, riding, jumping,
reset, complete descent and stopping on both collision planes with the
other optional fixtures empty. All 17 preceding regression scripts also
pass. The exact Origins activation, stopping and reset behavior is not
reconstructed; the remaining serialized fields and complete zip-to-log
route with all fixtures enabled have not been verified. No original assets
or generated images are committed.


## Original-spawn route smoke test (all fixtures enabled)

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
python3 test_integrated_loops.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

The new 2200-frame scripted-input smoke test uses the original spawn
(5264,1052), without position overrides, and enables every currently
implemented native fixture and the normal viewer object logic. It verifies
all four surface modes and both planes in the additional lower-route
loop near X=8832, after charging a spindash using normal input.
The local run reached X=11095.99, with 12 rings, 3 lives, 100 points and
spring slot 11 activated. The script then gets stuck on the lower route;
it does not reach the checkpoint or boss. This is a partial traversal,
not a proof that the act can be completed or that every object was used.

The existing targeted double-loop test now enables all optional fixtures.
It still collects 15 rings and keeps 3 lives, exits surface tracking at
X=11421.9 after 192 release frames, and verifies a subsequent jump/landing.
That test retains its debug spawn. No movement implementation was changed
and no original assets or screenshots are committed.


## Extended lower-route traversal

The experimental surface tracker may now also engage on an ascending
floor boundary at sufficient speed (7 px/frame), even outside a
PlaneSwitch region. A floor-mode rider is retained on steep slopes
until the existing low-speed exit or a shallow surface outside that
region. This is still a contact-point approximation.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --extended
```

The extended script uses a second spindash and suppresses periodic
jump inputs on the steep approach. From the original spawn with all
current fixtures enabled, it verifies the wall ascent around X=11104
above Y=900, returns to ordinary movement beyond X=11400, and reaches
X=11623.96 with 22 rings, three lives and 100 points. The existing
19 regression scripts and the extended variant pass locally.
The previous ordinary-input route remains reproducible as well.
The next wall is near an unimplemented Cylinder object at (11520,944);
its role in the remaining route has not yet been verified.
The checkpoint, boss and full act completion are still not reached.
No original game assets are committed.


## AIZ1 type-8 rising Cylinder preview

The local scene contains a type-8 Cylinder at (11520,944), with
length=160 and radius=124. Inspection of the local x64 Origins build
identified the create switch table at RVA 0x199ed0, type-8 branch at
0x199c56 and state routine at 0x19d160. The entry region, positive
ground speed threshold (>3), phase advance and upward movement are
informed by that analysis. The native preview uses an approximate
foot sensor, entrance and top-exit handling, sprite frame selection
and draw priority. The exact original collision handling, camera
bounds, layer manipulation and all player states are not reconstructed.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --cylinder
```

The original-spawn route test enables all currently supported fixtures,
observes all three cylinder phases and both draw priorities, verifies
a grounded exit and reaches X=12754 with 22 rings, 3 lives and 100 points.
The earlier extended route and integrated double-loop regression also
passed with the rebuilt binary. The test stops deliberately at X>=12750;
a longer trial using ordinary right/jump inputs fell into a later gap.
The checkpoint, fire sequence, boss and full act completion are not
verified. Rebuild the native probe for the updated interactive protocol.
No original assets or executable code are included in the repository.


## Experimental fire-trigger scene handoff to AIZ2

AIZ1's foreground ends at X=12544. The local scene contains the
S3K_AIZFire marker at (12032,816). FireBreath is placed in the following
AIZ2 scene, at (4480,824) and (4448,1244); there are also two FlameMobile
placements. Inspection of the local EXE's fire state at RVA 0x2b0b70
shows a call to the entity-transfer helper at 0x1ffd80 with fixed-point
offset (12032,128), subtraction of that offset from entity coordinates,
and selection of the next scene (0x2b0f75 onward).

The opt-in desktop preview uses a simplified grounded trigger gate
128 pixels past the original marker, a 60-frame placeholder fade,
and an actual native-probe handoff to the new scene's foreground
and collision masks. Ring count, lives, score and temporary power-up
state are copied to a fresh game state; checkpoint and consumed object
sets are not reused. Only geometry and basic movement are implemented
in Act 2. Original cutscene timing, camera constraints, momentum
transfer, animated tile substitutions (raw atlas placeholders may be
visible), Act 2 objects, platform collision, bosses and music remain
unimplemented.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --fire
python3 viewer.py /path/to/Sonic3ku.rsdk /tmp/movement_probe --surface --transition
```

The scripted run from the original Act 1 spawn crosses the preview
trigger at (12160,911), maps to (128,783) on plane A, keeps 22 rings,
three lives and 100 points, lands and moves right to (213.78125,781),
then jumps and lands. The ordinary cylinder, integrated double-loop
and checkpoint regression tests passed locally. A separate headless
CLI test with a debug spawn also passed. GUI interaction was not
manually tested. This is not a full Act 1 boss/cutscene completion or
a complete Act 2 gameplay implementation. No original data are committed.


## Experimental FireBreath encounter in Act 2

This section describes the movement probe's preview; the original's FireBreath, reconstructed and running in the
engine, is described in "The FireBreath object and the boss hit" below.

The Act 2 preview selects one of the two original FireBreath placements
when the player approaches. It renders original Body, ExhaustFlame,
Hatch, Bomb and FullExplosion frames. Preview-only hover and projectile
behavior, six hit points, a 48-frame hit cooldown, separation between
hits, and a 1000-point defeat reward are not recovered original game
constants. Contact damage uses the existing GameState, with native
knockback, attack bounce and respawn commands. The encounter resets on
death unless already defeated.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_firebreath.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```

Local tests confirm boss state, repeated-hit protection, projectile
damage, defeat and reward. Real Act 2 geometry tests use debug spawns
near each original placement and regular jump/movement inputs on both
planes to land one hit, bounce and respawn. The entire battle was tested
at the state-machine level, not completed by normal inputs. The original
Act 1 spawn -> Act 2 handoff and integrated double-loop regression
also pass. Act 2 terrain objects, the approach from its beginning to
the boss, animated tile substitutions, arena locking, exact boss AI,
the original fire cutscene and post-boss progression remain pending.
No game assets or original executable code are committed.


## Original FXAniTiles substitutions

Read the original scene FXAniTiles objects and their aniID, frameID,
tileID, animate and disable fields. The local AniTiles.bin animation
resource specifies the source rectangles and durations. Recolor indexed
source pixels with the corresponding stage atlas palette before slicing
the animated strips into 16x16 tiles. The desktop preview substitutes
8 tile IDs in Act 1 (701..708) and 23 in Act 2 (114..136), including
both fire animations, four vine animations and flowers. Rendering
uses the native frame clock and retains tile flip bits and collision
geometry. Timing follows the existing preview animator's convention,
not a frame-exact comparison against the commercial runtime.

```sh
python3 test_animated_tiles.py /path/to/Sonic3ku.rsdk
```

All seven original animation placements, frame changes, cycle wrap,
indexed colors, flip bits and static fallback pass. The original-spawn
handoff, FireBreath, integrated double-loop, checkpoint, wall, rope,
zip, waterfall log and collapsing ledge regression scripts also pass.
Other special tile substitutions, palette effects and the scripted
original fire cutscene remain pending. No game assets are committed.


## Act 2 shared object preview

The existing ring, spring, monitor, enemy, checkpoint, moving platform
and plane-switch loaders now take a stage folder, defaulting to AIZ1.
The AIZ2 handoff initializes fresh scene-local collections but retains
the carried GameState, and starts the native probe with Act 2 spring,
platform and switch fixtures. Supported placements: 306 fixed rings,
23 springs, 26 moving platforms, 22 visible monitors, 39 static upward
spikes, 9 Cyclone, 11 Tulippon, 1 Saruder, 5 StarPost and 28 PlaneSwitch.
These counts reflect the supported preview subset, not exact original
behavior or individual testing of every placement. Ten springs with
unsupported configurations, six hidden monitors and 39 differently
oriented/moving spikes are excluded. Other Act 2-specific objects
remain pending.

```sh
python3 test_act2_objects.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --fire
```

The new test checks inventory and shared rewards, actual checkpoint,
spring and platform contact on both planes using debug spawns, and a
2600-frame ordinary-input run from the mapped entry (128,783) with
22 carried rings, 3 lives and 100 points. It reaches X=3447.97 with
29 rings and 3 lives, then stalls at a high wall. The boss is not yet
reached on this route. The existing original-spawn handoff, FireBreath,
animated tile and integrated double-loop tests also pass locally.
No native code was changed and no original game assets were committed.


## Original-spawn route to first FireBreath hit

Five additional Act 2 upward yellow springs have a serialized velOverride
of 11 (slots 11, 48, 49, 50 and 51). The preview treats that value as
upward speed in pixels/frame. The native spring fixture accepts an optional
sixth column, retaining compatibility with older five-column fixtures.
The exact Origins velocity conversion has not been independently recovered.
Other special spring configurations remain unsupported. The supported
Act 2 spring count increases to 28.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --boss
```

This scripted run starts at the original Act 1 spawn, uses the existing
experimental scene handoff, steers a normal jump onto spring 11 at
(3408,1356), and reaches FireBreath slot 625 on the lower Act 2 route.
The first normal-input hit occurs at Act 2 frame 1499 with 32 rings,
3 lives, 200 points and boss HP 5/6. No debug position overrides are
used in this run. Full boss victory with regular inputs remains untested.
The original spring, Act 2 object, FireBreath, double-loop and fire
handoff regression scripts also passed locally. No original assets
are committed.


## Original-spawn FireBreath victory regression

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --victory
```

The new scripted-input test extends the existing original-spawn route
through all six hits of the experimental FireBreath encounter. It uses
ordinary direction and jump commands, retreats during the hit cooldown,
then approaches again. The test asserts that no rings or lives are lost
during the remaining five hits, the reward is awarded exactly once and
projectiles are cleared. Victory occurs 555 frames after the first hit,
with 32 rings, three lives and 1200 points. A further 1600-frame traversal
reaches X=6199.98, ending with three rings and three lives. The next
lower-route obstruction remains unsolved. The existing FireBreath and
integrated double-loop tests also passed. Boss AI and scene handoff
remain preview approximations; no runtime movement or boss mechanics
were changed in this commit. No original assets are committed.


## Lower-route platform passage after FireBreath

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 movement_probe.cpp -o /tmp/movement_probe
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --platform-route
```

The new original-spawn regression extends the FireBreath victory route.
At the obstruction near X=6200, platform slot 465 rises to approximately
Y=1917, but the right ledge starts at Y=1808. Instead of changing the
jump height, the script waits for the platform to rise, jumps left
onto the intermediate ledge, then jumps right across the obstruction.
All commands use normal directional and jump inputs. The test verifies
the platform launch, intermediate landing, wall crossing, continued
boss defeat state and unchanged life count. The local rebuilt-probe
run reaches X=7472.97 after 1311 post-victory frames, with five rings,
three lives and 1200 points. It stops before the next obstructed
spring corridor around X=7480. The complete route to FlameMobile is
not verified; no runtime mechanics were changed in this commit.
No game assets or screenshots are included.


## Act 2 collapsing ledges and spring corridor

Reuse the native collapsing-platform fixture and original Platform-layer
tiles in AIZ2. Resolve the serialized layer ID against the actual layer
order (3 in AIZ1, 6 in AIZ2). Support slots 637..660 (24 ledges) with their
original tile masks and delay/respawn/type fields. Five other AIZ2 ledges
have an unidentified additional flag and are deliberately excluded.
Renderer hides removed tiles and draws the existing falling debris.
Exact Origins behavior remains approximate.

```sh
python3 test_act2_collapses.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
python3 test_full_route.py /tmp/movement_probe /path/to/Sonic3ku.rsdk --spring-corridor
```

The targeted tests verify slots 637, 638 and 653 on plane A, including
landing, delay, collapse and fall; on plane B the same ledges do not
trigger, as their original tile flags specify. The earlier AIZ1 collapse
and synthetic restoration tests, AIZ2 objects, FireBreath and integrated
double loops also passed.

The original-spawn route still defeats FireBreath without ring/life loss
during the boss fight. An earlier jump on the lower approach clears
the horizontal spring corridor. The script reaches X=7604.64 and
then rides platform 471 to reach X=7950.69, with seven rings, three
lives and 1200 points. A longer exploratory run lost a life farther
along the route; FlameMobile has not yet been reached. The route test
does not assert contact with every added ledge. No native C++ changes
or original game assets are committed.


## Experimental Meramora encounters

Load all 14 original AIZ2 Meramora placements and eight sprite frames
from the local pack. The preview uses a sinusoidal hovering patrol,
delayed body segments, an animated exhaust strip, and distinct head
and body contact. Only head attacks defeat the enemy; isolated body
contact damages the player even while attacking. The existing game
state handles shields, rings, invincibility and death. Each defeat
awards 100 points once. This is Python preview logic, not the recovered
Origins AI or native webOS game code.

```sh
python3 test_meramora.py /path/to/Sonic3ku.rsdk
```

The targeted tests were run using the original uploaded pack, the
existing research archive reader, and locally reconstructed SpriteFile
and GameState definitions. All 14 placements passed head attack, body
damage, shield, death and invincibility tests; render changes and culling
were also verified. The integrated Objects hooks have been added to the
branch, but the complete prior local prototype is unavailable in this
session, so the native route and complete regression suite have not
been rerun. In particular the route near slot 497 (7728,1904) remains
unverified with the new enemy enabled. No original assets are committed.


## Shared object integration and unified regression runner

The archive reader, sprite reader, object manager, enemy manager and
Meramora source were restored locally and verified against the branch
blob hashes. The new integration test runs the actual Objects.tick
and Objects.draw methods on the original pack, checks all 14 Meramora
defeats and one-time rewards, stage-local state, and spike damage at
slot 401 (7952,1860). The adjacent spike placements are slots 402
(7984,1860), 403 (8016,1764) and 405 (8112,1764). These are a candidate
for the next route obstruction, not a verified cause of the earlier
life loss.

From a complete checkout, with Python 3, Pillow and a C++17 compiler:

```sh
cd tools/sonic3k
python3 run_regressions.py --suite synthetic
python3 run_regressions.py --suite objects /path/to/Sonic3ku.rsdk
python3 run_regressions.py /path/to/Sonic3ku.rsdk --route
```

The runner uses temporary binaries and fixtures, stops on a failed
command, and never uploads game data. The objects suite passes against
the original pack and hash-matched source. The direct repository clone
and archive download were unavailable in this session; the full native
checkout and the remaining runner modes have not yet been executed.
The previous original-spawn route with Meramora enabled is still
unverified. No gameplay changes or original assets are included.


## Directional and retractable spikes

The remaining two AIZ1 and 39 AIZ2 spike placements are now loaded by
the preview. Keep the existing upward-static collision path unchanged;
load the additional orientations and moving variants from their
serialized fields, including count, stagger and timer. The original
vertical/horizontal sprites supply all four orientations using flips.
The approximate moving cycle uses four 8px extension/retraction steps
and a 128-frame period, inspired by the related Mania Spikes state
machine. The exposed tip contact uses a preview player rectangle;
solid-body collision and exact Origins timing are not implemented.

The combined inventory covers all nine AIZ1 and 78 AIZ2 placements.
Targeted tests exercise all 41 additional placements, damage, shields,
death, invincibility, backside exclusion, rendering and the three moving
traps' extension/retraction. The actual Objects.tick path is also tested
against the ceiling hazard near (7968,1616). The unified objects suite
passes, including Meramora and the earlier object integration test.

```sh
python3 run_regressions.py --suite objects /path/to/Sonic3ku.rsdk
```

The complete native source checkout is still unavailable locally due to
network restrictions. The original-spawn traversal has not been rerun
with the added hazards; no new traversal distance is claimed. No original
game assets are committed.


## Experimental FlameMobile encounter

Read the two original FlameMobile placements (slots 1094 at 19072,448
and 1115 at 16640,1600), the 12 BossBridge placements and their
serialized variant byte, and the 76 original FlameMobile sprite
frames. Read-only inspection of the local Origins EXE identifies eight
HP (RVA 0x272fde), a +/-24px boss hitbox and HP decrement
(0x271f75..0x271fa9), 1000-point reward (0x271fe7), and 32-frame hit
cooldown (0x27221c). The cannon drawing callback 0x2717f0 uses offsets
of +/-20px in X and -4px in Y. The diagonal/downward launch callback
at 0x2723e0 establishes initial +/-3px and +3px velocities.

The experimental encounter uses those recovered constants but an
approximate patrol, activation range and attack scheduler, common
damage rules, and a placeholder defeat explosion. The Act 2 viewer
hooks the second boss after FireBreath is defeated (preview gate),
resets an undefeated boss on death, and displays its HP. The actual
bridge collision, burning/collapse, exact flame shield behavior,
terrain interaction of fireballs, boss AI, camera locking and stage
transition are not yet implemented.

```sh
python3 test_flamemobile.py /path/to/Sonic3ku.rsdk
python3 run_regressions.py --suite objects /path/to/Sonic3ku.rsdk
```

The targeted tests pass for both original arena placements, all eight
hits with invincibility enabled to isolate boss HP, contact separation,
one-time reward, shield damage, three attack directions, individual
projectile hits, rendering and reset. The unified objects suite also
passes, including Meramora, shared integration and extra spikes.
The new Act2Geometry integration hooks have not been executed because
the complete native checkout is still unavailable in the local
environment. The original-spawn route to FlameMobile and a normal-input
victory are unverified. No original assets or executable code are
committed.


## Experimental FlameMobile boss bridge

Read all 12 original BossBridge placements (six per arena) and the nine
original sprite frames. The original executable collision callback
(RVA 0x26ec50) establishes a [-16,-8,16,8] rectangle. The FlameMobile
projectile callback (0x2726f1, 0x272850..0x2728aa) initializes the first
bridge timer to -12. The bridge fall callback (0x26ea80..0x26eb9b) adds
0x3800 to vertical velocity and activates the next slot at timer 8.
The preview schedules the six segments at 12+8*n frames, starts on a
downward projectile reaching the bridge, and renders falling pieces
and original BridgeBurn frames. Ignition conditions, exact animation
state, offscreen cleanup and reset policy are preview approximations.

The scene appends 12 stationary platforms to the existing platform
fixture without changing ordinary platform indices. The native
interactive protocol adds command 0 128 INDEX ENABLED, which can
disable a platform and release a player riding it without advancing
the clock or changing coordinates. Disabled platforms are skipped
when landing. Python restores the disabled platforms on a death/reset
in the Act 2 viewer. Both arenas' states remain independent.

```sh
python3 test_boss_bridge.py /path/to/Sonic3ku.rsdk
c++ -std=c++17 -Wall -Wextra -Werror -O2 test_bridge_platform.cpp -o /tmp/test_bridge_platform
/tmp/test_bridge_platform
python3 test_bridge_native.py /tmp/movement_probe
```

Local tests passed for both actual bridge groups, timing, fixture rows,
gravity, repeat ignition protection, rendering, reset and arena
isolation. The standalone C++ platform-enable helper compiles with
warnings as errors and passes rider release, unchanged position/time,
restoration and invalid-input tests. The earlier object suite (including
FlameMobile) also passed. The full movement-probe source checkout is
still unavailable locally. The integration edits in movement_probe.cpp,
viewer.py and act_transition.py have not been built or executed together;
test_bridge_native.py is syntax checked but awaits a full probe build.
No normal-input boss victory, original-spawn route extension, exact
arena water behavior or stage transition is claimed. No original
game assets are committed.

The bridge test additionally runs the actual FlameMobile preview
projectile scheduler without manually injecting shots or ignition.
Both arenas release their six segments at frames 155, 163, 171, 179,
187 and 195 with isolated test player coordinates. All assertions
passed locally. This is a boss/bridge state integration test, not a
native gameplay replay.


## Hydrocity Act 1 geometry and regular scene progression

Read the regular-stage order directly from the local GameConfig:
AIZ1 -> AIZ2 -> HCZ1 -> HCZ2. Boss Attack scenes are not accepted
as regular progression. Hydrocity's original scene has 896x192
foreground tiles (14336x3072 pixels), four layers, 845 entity
placements and a player at (642,23). Reuse the fixed-ring and
plane-switch readers for all 440 ordinary rings and 54 switches.
Render the original indexed tile atlas, foreground, background,
Platform layer and player/ring sprites. Export the two foreground
layers and collision masks unchanged for the existing C++ geometry
probe. Spring/platform fixtures are empty pending their HCZ-specific
behavior. Special tile substitutions and water palettes are not
implemented.

```sh
python3 hydrocity.py /path/to/Sonic3ku.rsdk --fixture /tmp/hcz1.geo
c++ -std=c++17 -Wall -Wextra -Werror -O2 geometry_probe.cpp -o /tmp/geometry_probe
python3 test_hydrocity.py /path/to/Sonic3ku.rsdk --geometry-probe /tmp/geometry_probe
```

The original geometry.hpp and geometry_probe.cpp were restored and
their Git blob hashes verified. The native floor query finds the first
floor at Y=1568 on both planes, 1545 pixels below the original spawn.
Scene order, fixture bytes, original placement counts, tile flips,
targeted ring collection, stage isolation and rendering passed.
The prior Meramora, shared object, extra spikes, FlameMobile and boss
bridge tests, and standalone C++ platform enable test also passed.

This is a standalone geometry/ring preview with a switch fixture,
not a playable full Hydrocity scene. The full movement probe remains
unavailable locally; the new regression-runner entries have not been
run as a complete suite. The original Angel Island exit, Knuckles
sequence, actual scene handoff, water physics, intro tunnel, special
tiles, other HCZ objects and BigShaker are not implemented. No original
game assets or screenshots are committed.


## Hydrocity water state preview

Decode all 15 original Water placements: the global level at Y=2000,
a pool bounded by (384,1280)..(2688,1568), nine bubblers and four
height triggers. Interpret the serialized type, size, height and speed
fields using the related Mania Common/Water implementation in the
pinned game submodule. Height triggers select the stored left/right
target and approach it at speed/2 pixels per frame.

The standalone Hydrocity preview now uses the common GameState for
rings/lives and ticks WaterState with supplied player coordinates.
It renders original Water.bin waves, bubbles, splash and countdown
sprites with an approximate blue tint. A deterministic bubble schedule
replaces the original random burst logic. Breathing mature large
bubbles and surfacing restore the air timer. Drowning at 1800 frames
uses GameState.die() exactly once. Countdown timing (5 at 1080 frames,
then one number every 120 frames) and entry/exit velocity factors are
based on the related Mania implementation, not independently
recovered Origins runtime constants.

```sh
python3 test_water.py /path/to/Sonic3ku.rsdk
python3 run_regressions.py --suite objects /path/to/Sonic3ku.rsdk
```

All four triggers in both directions, nine bubble sources, air reset,
countdown state, drowning, geometry/ring integration and rendering
pass locally using the original pack. The full seven-script objects
suite also passes. The velocity helper is tested but not connected to
native movement. Underwater jump, acceleration, gravity, automatic
respawn, shield-specific behavior, original palette effects and
audio are not implemented. Hydrocity is not yet a playable native
scene and the Angel Island handoff remains pending. No original
assets are committed.


## Native water physics (experimental integration)

Use the pinned Mania Player.h Sonic underwater table as a reference:
3px/frame top speed, 0x600 ground acceleration, 0xC00 air
acceleration, 0x38000 jump strength and 0x300 rolling friction.
Use 0x1000 gravity underwater, preserving the existing dry probe
parameters. The interactive protocol adds 0 256 WET (0 or 1).
Entry halves vx and quarters vy; exit doubles vy when vy >= -4.
Repeated state commands do not change velocity or advance time.
The ordinary step uses the selected parameters; special surface,
rope, spring and cylinder states are not water-aware. Hydrocity
now exposes start_native and tick_native helpers using its scene
fixtures and WaterState transitions, with basic death/reset handling.
No automatic AIZ-to-HCZ transition is included.

The standalone water_physics.hpp test compiled with C++17 and
-Wall -Wextra -Werror and passed locally. The complete movement
probe and Python/native integration remain unbuilt and untested
because the full local checkout is unavailable and direct GitHub
DNS resolution fails. No gameplay replay or new route distance is
claimed. No original assets are committed.


## Original Hydrocity terrain palette

Read eight sparse palette banks directly from the original local
StageConfig.bin. HCZ1 has 160 explicit colors in bank 1 (rows
0,1,4,5,8,9,10,11,13,14), and 64 in bank 2. Bank 1 selection is based
on the pinned Mania HCZSetup reference, not independently verified
against the Origins setup callback. Use indexed atlas pixels, retaining
index-zero transparency and both tile flips. Undefined bank entries
retain the dry atlas color as a preview fallback. The renderer selects
the wet tile pixels at the current global water level and rectangular
pool boundaries, including partial tiles. The old tint is disabled for
this scene; water effect sprites and player/rings retain their previous
sprite palettes. Exact runtime palette initialization, sprite palette
switching, palette animation and water surface distortion remain open.

```sh
python3 test_stage_palette.py /path/to/Sonic3ku.rsdk
```

Local test with the original pack and research archive reader passed
for every one of the 262144 atlas pixels, including 91349 changed
opaque pixels, as well as transparency, flips and mask clipping.
A separate terrain-only comparison was rendered from the actual
scene layers using the new composition helper. The Hydrocity render
and WaterState.draw integration edits are committed but have not
been executed with the full preview checkout, which is still
unavailable locally due to GitHub DNS restrictions. No new native
movement or full regression result is claimed. No original assets
are committed.


## Hydrocity current data and experimental entrance flood sweep

Read 16 Current placements and both Button placements from the
original HCZ1 scene, plus HCZIntroTunnel slot 638 at (-32,220).
Origins serializes an explicit two-component fixed-point strengthEX
vector. Preserve these values, rectangular regions, tags and filter
fields. The preview selector supports both planes, tag gating and
simplified perpendicular steering. Three currents use tag 1, eight
tag 10 and five tag 20. The entrance button at (992,1464) activates
tag 1 through an approximate contact box. Tags 10/20 are not yet
linked to their original events.

The experimental IntroFlood sweep runs from X=1048 at eight pixels
per frame through X=2432, processing 87 tile columns over 174 ticks.
Its tile transform is based on the investigated intro callback, with
FG Low chosen as a preview layer. The local test confirms 403
foreground substitutions, preserving flags, and reset. Most replaced
tiles are visually identical under the current bank-1 palette, so a
visible original flood effect is not established.

```sh
python3 test_hcz_current.py /path/to/Sonic3ku.rsdk
```

The targeted test passed locally against the original pack for all
16 vectors, tags, both planes, steering, the entrance button and
all 403 tile changes. The Hydrocity observe/render hooks and reset
hooks have been added to the branch, but the complete preview
checkout remains unavailable locally. Native current transport,
the correct runtime layer/collision updates, scripted camera and
entrance sequence, and the later trigger linkage remain pending.
No full native replay or new route distance is claimed. No original
assets are committed.


## Native current transport (experimental integration)

Extract the existing ordinary movement collision block into a shared
C++ helper. Normal movement passes its existing gravity; current
transport supplies a one-frame velocity override with no additional
gravity or ordinary acceleration. Both paths use the same wall,
floor, roof and platform collision code. The interactive protocol
adds 0 512 VX VY; finite components within +/-64 px/frame are
accepted. The command advances one frame and does not teleport the
player or store a persistent current mode. Hydrocity selects the
original strengthEX vector at the player's previous-frame position,
respects the existing tag/plane/water gating and steering, and sends
the current command instead of the ordinary movement command. Up/down
steering is available through the tick_native helper; no GUI controls
have been added.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 test_current_transport.cpp -o /tmp/test_current_transport
python3 test_current_geometry.py /tmp/test_current_transport /path/to/Sonic3ku.rsdk
python3 test_current_native.py /tmp/movement_probe
```

The standalone shared collision helper was compiled locally with
warnings as errors and tested using the hash-matched existing
geometry.hpp. Both synthetic planes passed wall/roof/floor/platform
contact, zero additional current gravity, ordinary gravity and
invalid-input validation. With the original Hydrocity geometry and
all 16 original vectors, 32 one-frame tests found a traversable
point within 24 pixels of each current center (both planes).
The existing current data/intro flood test also passed. The full
movement probe, native command regression and Hydrocity integration
have not been built/executed together because the full local checkout
is still unavailable. These tests are not a full tunnel replay.
Original current capture/release behavior, special object interactions
while in a current, tags 10/20, flood collision changes and the actual
stage intro remain pending. No original assets are committed.


## Experimental Hydrocity Puff and Kapukapu encounters

Load the original 29 Puff (slots 575..603) and nine Kapukapu
(slots 607..615) placements and their four sprite frames each.
Puff's original Main sequence has durations 128,5,64,5. The preview
uses those durations to select an attackable deflated state and
hazardous inflated/transition states. Kapukapu can latch underwater,
drain one ring every 60 frames and release after six alternating
direction reversals, surfacing or invincibility. The patrol, contact
boxes, drain/escape thresholds and release cooldown are preview
approximations, not recovered Origins constants. A defeated enemy
awards 100 points once.

The Hydrocity preview hooks the enemies into observe/render, resets
their temporary state on death and handles pending enemy knockback
in tick_native. Jump attack tracking is deliberately approximate.
Other HCZ1 enemy classes (eight Bunbun and seven YadorinJet placements)
are not included. Jawzun has no placed entities in HCZ1.

```sh
python3 test_hcz_enemies.py /path/to/Sonic3ku.rsdk
```

The targeted test passed locally for all 38 placements using the
original pack, the research archive reader, and locally reconstructed
SpriteFile and GameState definitions from the branch. It checks
Puff's animation and vulnerability, Kapukapu's latch/drain/escape,
death, surfacing, one-time reward and drawing. The full Hydrocity
scene integration and native replay remain untested because the
complete checkout is unavailable locally (GitHub DNS failure).
No full regression or route extension is claimed. No original assets
are committed.


## Experimental Hydrocity Bunbun and YadorinJet encounters

Load eight Bunbun placements (slots 616..623) and seven YadorinJet
placements (795..801), with their 8 and 17 original sprite frames,
respectively. Bunbun uses a preview flying family with two delayed
followers: attacking the parent defeats the family, while contact
with the followers alone remains hazardous. YadorinJet has a
protected rear shell and an attackable body; the preview launches
one shell after the serialized timer (64 or 96 nearby update frames),
with a type-specific approximate velocity. Released shells remain
hazardous even during attacks. The actual Origins AI, movement,
hitboxes, timer interpretation and projectile collision with terrain
are not independently recovered. Some sprite animations are loaded
but not used yet.

Hydrocity observes and draws the additional enemy manager and resets
its temporary states on death. All 53 regular HCZ1 enemy placements
now have preview mechanics; this does not count dynamically spawned
followers as separate scene placements.

```sh
python3 test_hcz_extra_enemies.py /path/to/Sonic3ku.rsdk
python3 test_hcz_enemies.py /path/to/Sonic3ku.rsdk
```

Both targeted tests passed locally on the original pack using the
research archive reader and reconstructed SpriteFile/GameState
definitions. The new tests cover all 15 placements, family contact,
shell protection, launch timing, projectile contact, attackable body,
invincibility, one-time reward and rendering. The complete checkout
is still unavailable locally; the Hydrocity integration and full
native replay have not been tested. No original assets are committed.


## Experimental Hydrocity BigShaker encounter

Load the original BigShaker placement (slot 806 at 14112,1736)
and its 50 sprite frames. Read-only inspection of the local Origins
EXE identifies the initial six HP at RVA 0x1420eb, HP decrement at
0x14296e, 32-frame hit cooldown at 0x1429b7, 1000-point reward at
0x142acb and the initial -328 pixel vertical offset at
0x1420c1..0x1420d1.

The preview uses those constants with an approximate descent,
sinusoidal hover, spin phase, contact boxes, local water-only vortex
and body-part breakup. The vortex returns a bounded two-axis
velocity for the existing native current command. The Hydrocity
scene gives stage currents priority, allows jump input to bypass
the vortex, applies the existing knockback command after a boss hit,
and retains a defeated boss on death. Exact original movement,
agitator collision, attack schedule, water-level/camera control,
vortex capture, sprite rotation and Act Clear progression are open.

```sh
python3 test_bigshaker.py /path/to/Sonic3ku.rsdk
```

The isolated test passed locally against the original pack with
the research archive reader and reconstructed SpriteFile/GameState
definitions. It checks entry, vortex directions/range, agitator
damage, six separated hits with invincibility enabled, cooldown,
one-time reward, shield damage and reset. The two existing HCZ1
enemy scripts also passed (53 regular placements). A separate
arena preview was rendered using original terrain and a sample
water level; it is not a native gameplay screenshot. The new
Hydrocity hooks and complete movement replay remain untested
because the full local checkout is unavailable. No original
assets or executable code are committed.


## Shared Hydrocity stage loader and Act 2 preview

HydroStage extracts the common geometry, layer renderer, indexed
terrain palette and regular scene order from the Act 1 preview.
HCZ2 has six layers, 1160x192 foreground tiles (18560x3072 pixels),
814 entities, a spawn at (272,2092), 259 fixed rings, 44 plane switches,
a global water level of 1696, four water height triggers and one
bubbler. Both backgrounds, foreground and Move layer are drawn;
Move is not dynamically transformed or included in the exported
two-layer collision fixture. The shared enemy/current loaders accept
a stage folder and decode eleven Puff, eight Kapukapu, sixteen
YadorinJet and two Current placements in HCZ2. The nineteen Jawzun
placements and the actual linkage of tag 10 are not implemented.

Hydrocity.next_act() explicitly constructs HCZ2 after BigShaker's
defeat and explosion finish. This preview policy preserves score
and lives while resetting rings, powers and stage-local state.
The original act-clear bonus, camera and scripted movement have
not been recovered. The caller must explicitly invoke the handoff
and start a new native probe; no automatic stage switch is claimed.
The CLI accepts --act 2. Existing water/ring/switch and enemy
managers are wired for HCZ2; the full scene integration is untested.

```sh
python3 test_hcz_stage.py /path/to/Sonic3ku.rsdk
python3 hydrocity.py /path/to/Sonic3ku.rsdk --act 2 --screenshot /tmp/hcz2.png
```

Local tests using the original pack and reconstructed reader and
sprite/GameState dependencies verified both layouts, HCZ2 placement
counts, the new enemy and current loaders, explicit handoff gating
and state transfer with an isolated factory, the exact geometry
fixture and underwater terrain rendering. A standalone C++ query
using geometry.hpp finds the first floor at Y=2112 on both planes.
The previous HCZ1 enemy and current tests also passed with the
parameterized loaders. Full Hydrocity and native movement integration
remain untested due to unavailable complete checkout. No original
assets or executable code are committed.


## HCZ2 Jawzun and moving-wall preview

Load all 19 Jawzun placements and both original frames. The original
serialized triggerDir field is verified in the local executable:
Nearest Player, Left Only, Right Only. All 19 HCZ2 placements select
Nearest Player. The horizontal activation threshold (384px, RVA
0x128611) and horizontal speed (+/-2px/frame, 0x128633 and 0x128678)
are recovered constants. Preview contact bounds, vertical culling,
offscreen reset and common damage/reward behavior remain approximate.

HCZ2WallEvent slot 621 is at (2048,1824). The local EXE initializes
the trigger rectangle at 0x149084, tests player center Y >=1664 at
0x149147 and selects fixed-point movement of 0xe000 or 0x14000
(0.875/1.25px per frame) at player X=2696 (0x149219..0x149283).
The layer displacement stops at 1536px. The Move layer contains
1024 nonempty tiles in a 32x32 region. The preview renders the
original layer at its updated offset and exposes wall/roof mask
queries for both collision planes using the original tile flags,
flips and masks. These queries are not connected to native player
collision yet. Pushing/crushing, camera restrictions, associated
object motion, exact activation frame and sound are open.

```sh
python3 test_hcz2_hazards.py /path/to/Sonic3ku.rsdk
```

Local tests passed against the original pack using the research
archive reader and reconstructed SpriteFile/GameState definitions:
all 19 sharks in both directions, trigger boundary, motion, contact,
reward, shields, ring/life loss, invincibility, rendering; wall trigger,
speeds, final displacement, reset, shifted wall masks on both planes
and rendering. Existing HCZ enemy, current and stage tests also passed.
The Hydrocity observe/render/reset hooks have been committed but the
complete checkout and native replay remain untested. No native wall
collision, complete level run or original assets are included.


## Native moving-wall collision (experimental)

Geometry supports an optional translated tile layer in addition
to its original static layers. The HCZ2 renderer and collision
queries use the same integer raster offset. Interactive command
0 1024 COUNT loads original col/row/value triples once; command
0 2048 OFFSET advances the layer by up to two pixels without
advancing the movement clock. The ordinary wall, roof, floor
and floor-angle queries include the new layer. A body overlap
after a wall advance attempts a rightward push within the swept
distance; an obstructed or unresolved overlap triggers the
existing respawn/fallen path. Respawn restores the offset to zero.
Hydrocity configures the layer and synchronizes its offset after
each observed wall update. The body rectangle, push/crush rule and
rasterization are preview approximations, not recovered original
player collision behavior. Carrying on top of the wall and special
surface/rope interactions are not implemented.

```sh
c++ -std=c++17 -Wall -Wextra -Werror -O2 test_moving_wall.cpp -o /tmp/test_moving_wall
python3 test_moving_wall_geometry.py /tmp/test_moving_wall /path/to/Sonic3ku.rsdk
python3 test_moving_wall_native.py /tmp/movement_probe
```

The standalone C++ test passed both synthetic planes for side/floor
queries, displacement, static obstruction/crush, offset validation
and reset. The original 1024-tile Move layer passed 233928 shifted
wall-mask comparisons across both planes and four offsets. The
existing HCZ2 hazard test also passed. The native protocol test is
syntax checked only. The full movement probe and Hydrocity
integration have not been built or executed together locally
because direct GitHub DNS resolution still fails. No original
assets are committed.


## Experimental Hydrocity ScrewMobile boss

The regular HCZ2 scene has no placed ScrewMobile entity; it contains
two GenericTrigger placements with triggerID=1 (slots 760/761) and
two Capsule placements (777/778). The local Origins binary contains
the name Trigger_SpawnScrewMobile and static coordinate pairs
(17104,2016) and (18272,864) at RVAs 0x14bc4c..0x14bc61. The preview
pairs these anchors with the two scene triggers and capsule heights;
exact runtime spawn dispatch and camera offsets are not established.
Eight HP (0x14c209; decrement 0x14c63e), 32-frame hit cooldown
(0x14c6a0), and 1000-point defeat reward (0x14c7e3) are recovered
constants. Load the original 151-frame HCZ Boss.bin and the shared
26-frame EggMobile and 135-frame Eggman resources locally. The
preview descent, sinusoidal flight, bomb schedule, projectile damage,
water columns, vortex lift and defeat animation are approximate.
Hydrocity now selects the appropriate boss for each act, using its
existing boss tick/render/reset and native current/knockback hooks.

```sh
python3 test_screw_mobile.py /path/to/Sonic3ku.rsdk
```

The isolated test passed in both arena configurations, including
trigger bounds, original sprite resources, entry, timed bombs,
damage priority, upward water-column velocities, eight separated
hits with invincibility, cooldown, one-time reward and rendering.
The five existing HCZ stage/hazard/enemy/current tests also passed.
Tests used the local owned archive, research reader and reconstructed
SpriteFile/GameState definitions. The screenshot is a terrain and
sprite composite, not a native gameplay replay. Native boss
integration, actual gameplay victory, correct scripted water and
camera, capsule release, original act-clear calculation and Marble
Garden handoff remain open. No original assets or executable code
are committed.


## HCZ2 capsule completion and Marble Garden geometry preview

Use the two original Capsule placements (777 at 17104,2016;
778 at 18318,864), 12-frame Capsule.bin and 41-frame Animals.bin.
Only the capsule corresponding to the defeated ScrewMobile arena
is enabled after its explosion finishes. A downward crossing of
the button's approximate top at y-48 opens the capsule. The
preview freezes ordinary movement and advances a 120-frame
release animation before paying a one-time ring bonus of 100
per ring, based on the related Mania ActClear rule. Original
Origins button collision, animal spawning, time/other bonuses,
score/life thresholds, capsule platform collision and the
transition animation are not recovered. Hydrocity.next_zone()
explicitly constructs a fresh Marble Garden Act 1 preview,
preserving score and lives. No automatic native scene switch.
Also remove the incorrect boss.slot lookup for vortex transport:
ScrewMobile has a runtime arena instead of a placed boss slot.

The shared stage loader now accepts 3K_MGZ/Scene1.bin and
Scene2.bin. MGZ1: 768x288 tiles (12288x4608), four layers,
1137 entity placements, spawn (192,3840). MGZ2: 1048x256 tiles
(16768x4096), seven layers, 954 placements, spawn (352,2238).
Use the original indexed tile atlas, foreground geometry, and
two-plane collision masks without the Hydrocity water palette.
The Move/Move Low layers are drawn statically; the Copy layer is
not drawn and no dynamic MGZ object mechanics are implemented.
The original MGZ1 spawn has no floor below it on either plane
in the two-layer fixture; an entry sequence or other setup is
required before a normal playable spawn. MGZ2 has a first floor
at Y=2258 on both planes.

```sh
python3 test_hcz_clear.py /path/to/Sonic3ku.rsdk
python3 marble_garden.py /path/to/Sonic3ku.rsdk --act 1 --fixture /tmp/mgz1.geo
python3 marble_garden.py /path/to/Sonic3ku.rsdk --act 2 --screenshot /tmp/mgz2.png
```

Local tests passed against the original pack with the research
archive reader and reconstructed SpriteFile/GameState definitions:
both capsule gates (boss defeat set in isolated test), downward
contact, wrong arena rejection, original sprite rendering, bonus
idempotence, handoff state and both MGZ layouts, fixture bytes
and rendering. Existing HCZ stage and ScrewMobile tests passed.
A standalone C++ geometry query also checked the original MGZ
spawn floors. Full Hydrocity and native scene integration remain
untested because the complete checkout is unavailable locally.
No original assets or executable code are committed.


## MGZ1 vertical seam and initial fall

The earlier no-floor observation was incomplete: MGZ1 has a
ScreenWrap (slot 739) with type=0, buffer=(0,512), and an enabled
FXTileModifier (slot 1114 at 0,4096). The local executable
ScreenWrap creation callback (RVA 0x1b1199..0x1b11c0) derives the
vertical period from FG High height minus buffer; its state
callback at 0x1b1e4e..0x1b1e73 subtracts the period after
crossing period+buffer/2. The serialized field names buffer,
src1/dst1, src2/dst2, copyOrigin, copyRange, updateRange,
activationTime, activationCount, activationAddOffset, parameter
and activated are verified from the original serialization
callbacks. The initial tile modifier copies 768x32 tiles per
foreground layer from tile origin (0,0) to (0,256). The preview
uses that tile copy, the 4096px period and the 512px overlap;
22627 of 49152 copied tile values differ from the raw archive.
The archive is never modified. The optional native protocol
command 0 4096 BUFFER configures this seam; subsequent movement
shifts the player's Y while preserving velocity. It is not
enabled for other levels. The foot/center offset and lower
boundary tie-breaking are preview approximations. The original
camera state machine, duplicate objects across the seam,
entry trigger, platform state and wrapped object interactions
are still open.

Local original-pack Python tests verified the copy bounds,
idempotence and collision masks, and an isolated gravity/floor
simulation landed at Y=416 after 78 frames from (192,3840)
on both planes. The standalone C++ seam helper compiled with
warnings as errors and passed boundary and validation tests.
The native protocol test is prepared and syntax-checked, not
yet executed against the full movement probe. The synthetic
regression suite now also builds that probe and exercises the
bridge, water/current, moving-wall and vertical-wrap commands
without any original assets. Full gameplay tests remain open.

```sh
python3 test_mgz_wrap.py /path/to/Sonic3ku.rsdk
python3 run_regressions.py --suite synthetic
python3 test_vertical_wrap_native.py /tmp/movement_probe /path/to/Sonic3ku.rsdk
```


## MGZ wheel-linked platform preview

Decode seven DashWheel placements in Act 1 and ten in Act 2.
Match each wheel tag to its PlatformControl buttonTag and resolve
the next two PlatformNode slots and the following Platform slot.
All 37 linked paths (17/20) have original start/end positions and
original solid sprite hitboxes. The speed/4 interpretation follows
the related Mania PlatformControl_ManagePlatformVelocity; it has
not been independently verified in the Origins executable.
The preview activates each matching path once when a rolling
player touches the wheel and clamps motion to its endpoint.
Native command 0 8192 INDEX DX DY RATE starts the platform path
without advancing the clock. The existing top-support and rider
carry mechanics use the translated platform position; respawn
clears path activation. Side and crush collisions for these solid
platforms, actual wheel charge/spin behavior, offscreen reset and
object duplication across the vertical seam remain approximate
or unimplemented.

Load and draw all 16 Koma placements (6/10) with their original
sprite resources; no Koma riding or earthquake logic yet.
Local targeted tests passed for all wheel tags, 37 endpoints,
reset, activation isolation and drawing on the owned archive,
using the research archive reader and reconstructed SpriteFile.
The new native protocol test is syntax checked locally; the
full native compilation and synthetic rider test are delegated
to the existing branch CI. No complete MGZ gameplay replay is
claimed. No original assets are committed.

```sh
python3 test_mgz_wheels.py /path/to/Sonic3ku.rsdk
python3 run_regressions.py --suite synthetic
```

### Marble Garden ending and Carnival Night preview

The MGZ2 flight rescue, landing and act-clear tally are experimental. After a configured local event (`flight: true`) completes the requested terrain descent, the interactive preview changes to the aerial battle. Following the landing, the tally awards an approximate classic-style time bonus and 100 points per retained ring, once only. Space skips the remaining tally. Score and lives carry into the next regular scene from GameConfig; rings, temporary powers and local objects reset. The next scene must identify a supported Carnival Night Act 1 folder. The original trigger, landing and bonus timing still require verification against an owned archive. Carnival Night currently loads terrain and player sprites and runs the native movement probe; zone-specific objects, collision layers, palettes and gimmicks are not reconstructed. The synthetic tests do not establish original-asset compatibility.

### Carnival Night orbit preview

Orbital platforms are opt-in local research fixtures. Use `python3 tools/sonic3k/carnival_night.py <pack> <movement_probe> --folder <CNZ folder from GameConfig> --act 1 --orbits <local JSON>`. The JSON maps `folder/scene_id` to an array of records with `slot`, `sprite` (path relative to Data/Sprites), `animation`, optional `frame` (default 0), `rx`, `ry`, signed `rate` (1/1024 turn per tick) and optional `phase` (0..1023). Slots must match recognized original Platform or candidate rotating-platform objects; the initial placement is the first point on the orbit, not its center. No original orbital parameters are inferred. Native and rendered paths use the same epoch and equation. The MGZ interactive viewer accepts the same file via `--cnz-orbits`. Synthetic tests exercise a full orbit in either direction, rider transport, jump and reset. Actual original-asset compatibility and crushing behavior beyond the preview sensors remain unverified.

### Carnival Night lighting and animated tiles

The shared FXAniTiles reader accepts the current scene ID and a configurable sprite path. CNZ tries `3K_CNZ/AniTiles.bin` and falls back to static tiles if this candidate is missing or unsupported; use `--tiles-sprite` to explicitly select and validate a local resource. Only the already-supported vertical tile strips, unit animation speed and zero loop index are decoded. Collision masks remain unchanged.

Use `--lighting <local JSON>` with the standalone CNZ preview. The JSON maps `folder/scene_id` to an object containing optional `initial` (0..1, default 1) and `regions` (records with `name`, `left`, `top`, `right`, `bottom`, `brightness` and optional `duration` in ticks). A region triggers once per attempt; a later region can restore light. Respawn resets all regions. The HUD is drawn after the brightness effect. The MGZ handoff accepts `--cnz-lighting` and `--cnz-tiles-sprite`. This is a screen-brightness approximation, not the original palette switch. Original CNZ event positions, animation resource names and parameters still require archive verification.

### Carnival Night enemy attacks and boss floor groundwork

Clamer can launch a horizontal spikeball and the experimental Sparkle family can discharge two diagonal shots, provided a recognized, visible projectile animation exists in the local sprite resource. Without that resource, no projectile is spawned. Shot speed, lifetime, contact sizes and vulnerable phases are preview parameters; shots are not yet terrain-aware. Sparkle currently remains at its scene anchor: floor/ceiling links and teleport behavior are not reconstructed. Candidate object names are not verified executable registry names.

The native interactive command `0 524288 COL ROW WIDTH` (client: `break_floor(col,row,width)`) removes a bounded horizontal segment of both foreground collision layers without advancing the simulation clock. Repeated or overlapping removals preserve the original tile words, and respawn restores them. The Bowling Spin controller and corresponding rendered debris/foreground masking are not yet connected. No arena tile coordinates are inferred. Synthetic tests exercise the floor command on both collision planes.

### Bowling Spin Act 1 preview

Use `--bowling <local JSON>` in the Carnival Night viewer or `--cnz-bowling <local JSON>` in the MGZ viewer. The configuration maps `folder/scene_id` to an object containing `slot` (recognized BowlingSpin or CNZ1Boss placement), `left` and `right` (arena world-pixel bounds), `segments` (ordered, nonoverlapping [column,row,width] triples in 16px tiles), `sprite` (path relative to Data/Sprites), `body` and `ball` (animation names). All segments must contain foreground collision tiles. The explicit local configuration is required; no guessed arena is activated automatically. Player attacks expose the core, the detached top returns to the boss and scores the hit. In this preview a missed cycle instead removes the next configured floor segment. Five indirect hits defeat the boss; the reward is paid once. Rendering masks the same foreground cells removed from native collision and draws falling tile debris. Respawn resets the arena in both Python and native code. The actual Origins timing, top physics, descending arena blocks and Act 2 transition remain to be reconstructed; this is not a complete original boss replay.

### Carnival Night Act 2 handoff and water

After the configured Bowling Spin encounter completes, the preview fades and resolves the next regular stage in GameConfig. It accepts both supported CNZ folder layouts, carries score, lives and rings, and resets local objects and temporary powers. The new native process is started before closing the old one. This handoff is available from the standalone CNZ viewer and from the MGZ transition. It does not reconstruct the original cutscene. CNZ reuses WaterState and native water-entry/exit velocity changes for recognized Water placements, including isolated pools without a global level. It uses a preview blue tint, not the original indexed water palette. Unsupported water schemas/resources are reported and not activated. Oxygen and bubble behavior use the existing Hydrocity preview implementation. The asset-free suite covers act transition; pool-only water is tested in the local asset suites. Original CNZ water placements and actual playthrough still require verification.

### Egg Gravitron Act 2 preview

Use `--gravitron <local JSON>` in the CNZ viewer or `--cnz-gravitron <local JSON>` in the MGZ viewer. The configuration maps `folder/scene_id` to an object containing `slot` (candidate EggGravitron, Gravitron or CNZ2Boss placement), `floor`, `left`, `right` in world pixels, `sprite` relative to Data/Sprites, and `body` and `ball` animation names. The model hovers, drops the ball, attracts grounded players during the electric field, descends to collect the ball and retreats. Jumping avoids additional ground attraction. The native `0 1048576 ACCELERATION` command schedules bounded horizontal acceleration for the next ordinary movement step, preserving collision checks. Only the pickup phase accepts attacks, with a cooldown and contact latch; eight hits defeat the boss and award 1000 points once. Original arena placement, ball physics, sprite mapping, field graphics and timing remain unverified approximations; the capsule and next-zone handoff are not yet integrated.

### Carnival Night capsule and IceCap handoff

After Gravitron completes, the CNZ preview enables a single unambiguous unfiltered Capsule placement if the shared capsule/animal sprites resolve. The player must cross its button from above; the controller freezes ordinary gameplay and uses the existing approximate ring/time tally with one-time score payment. Space skips the tally. Once complete, the transition resolves IceCap Act 1 through GameConfig, carries score and lives, and clears ring inventory and temporary powers. The new native process is started before the old one closes. The initial IceCap preview supports the candidate shared/split ICZ folder layouts, foreground terrain, player sprites, fixed rings and the native movement probe. Start it separately with `python3 tools/sonic3k/icecap.py <pack> <movement_probe> --folder <ICZ folder> --act 1`. No original snowboard sequence, ice friction, special terrain layers, enemies, or bosses are implemented yet. Asset-free capsule and transition tests do not establish original archive compatibility; capsule selection, its button position, and IceCap scene schema still need local verification.

### IceCap snowboard preview

Use `--snowboard <local JSON>` in the IceCap viewer, or `--icz-snowboard <local JSON>` in the Carnival Night or Marble Garden viewer. The configuration maps the IceCap Act 1 `folder/scene_id` to an object containing `start`, `end`, `top`, `bottom` (world pixel bounds), `sprite` (path relative to Data/Sprites), `ride` (rider-plus-board animation name) and optional `jump` animation name. All bounds must be inside the loaded scene; the route is opt-in and no original coordinates or sprite names are inferred. Entering the route enables native snowboard mode, automatic forward acceleration, left/down braking, right acceleration, slope acceleration and space to jump. The board remains attached during jumps within the bounds, dismounts at the end or on vertical exit, and is re-enabled on a new attempt after respawn. The native command `0 2097152 ENABLED` changes the mode without advancing time; standard terrain collisions and ring collection remain in use. Preview speed is capped at 12 pixels/tick. This is not the original scripted introduction: the timing, sprite selection, snow effects, original terrain path and eventual dismount sequence need local archive verification.

### IceCap slippery ground preview

Use `--ice <local JSON>` in the IceCap viewer or `--icz-ice <local JSON>` in the Carnival Night/Marble Garden viewers. The JSON maps `folder/scene_id` to an array of objects with `left`, `top`, `right`, `bottom` (world pixel bounds) and optional `planes` (1 = plane 0, 2 = plane 1, 3 = both). Regions apply to the grounded foot sensor, not airborne players or riders on platforms; underwater and snowboard physics take precedence. Preview acceleration is 0.0234375 px/tick², coast/rolling friction 0.0078125, and opposite-direction braking 0.03125. Existing speed above the normal cap is preserved on ice and decays gradually on ordinary ground; jumping retains momentum. Region configuration persists through respawn but transient momentum is reset. The native command `0 4194304 COUNT` reads COUNT rows of LEFT TOP RIGHT BOTTOM PLANES. The original Origins material assignments and friction values are not yet decoded; without local configuration the previous dry movement is unchanged. Synthetic tests exercise both collision planes and exit momentum.

### IceCap breakable blocks preview

Use `--blocks <local JSON>` in the IceCap viewer or `--icz-blocks <local JSON>` in the Carnival Night/Marble Garden viewers. The JSON maps `folder/scene_id` to an array of tile rectangles with integer `col`, `row`, `width`, `height` and optional `attacks` mask (1 = fast rolling, 2 = actual jumping attack, 4 = fast snowboard; default 3). The rectangles must contain original foreground collision tiles and may not overlap. The native collision sensors remove marked blocks on qualifying side or upward contacts, preserving the original tile words for respawn. Rendered foreground and ice fragments follow the native block ages. Downward floor impacts are not yet implemented. Original block locations, material properties and attack requirements remain unverified; no blocks are enabled automatically. Native fixtures exercise walking into an intact wall, all three attack modes, traversing the opening and restoration on both planes.

### IceCap falling icicle preview

Use `--icicles <local JSON>` in the IceCap viewer or `--icz-icicles <local JSON>` in the Carnival Night/Marble Garden viewers. The JSON maps `folder/scene_id` to an array of objects with `slot` (candidate Icicle, FallingIcicle or ICZIcicle placement), `sprite` (path relative to Data/Sprites), `animation`, `tip` (vertical offset from placement to the tip), and optional `half_width`, `range_x`, `range_y`, `delay`, `plane`. The placement and visible sprite frames must resolve before any hazard is enabled. The native read-only command `0 16777216 X TOP BOTTOM PLANE` returns the first live floor coordinate or -1 without advancing the simulation. Falling icicles query the swept tip interval, including changes to breakable foreground terrain, and shatter on impact. They damage the player at most once per fall, on their configured plane, and reset on respawn. The original slot names, timing, hitboxes and animation assignments remain unverified. Moving-platform impacts are not included in this tile-floor query. Synthetic regression cases cover warning, impact, removed floor, damage and reset.

### IceCap moving platforms preview

Use `--platforms <local JSON>` in the IceCap viewer or `--icz-platforms <local JSON>` in the Carnival Night/Marble Garden viewers. The JSON maps `folder/scene_id` to an array of objects containing `slot` (candidate Platform, IcePlatform or ICZPlatform placement), `sprite` relative to Data/Sprites, `animation`, optional `frame`, signed `ax` and `ay` amplitudes in pixels, and integer `rate` in 1/1024-turn units per tick. The sprite frame must have a valid hitbox; the complete travel must remain inside the stage. Native command `0 33554432 INDEX` enables opt-in platform behavior: synchronized sine motion with a respawn-relative epoch, swept horizontal rider motion, ceiling checks on ascent, floor detachment on descent, and horizontal platform velocity inherited when jumping. The hazard floor query also considers enabled ice platform tops at the current simulation tick. This is a one-way platform collision model on both planes; continuously swept relative hazard/platform motion and exact original IceCap placement parameters are not reconstructed. Tests cover a complete motion cycle, jump momentum, floor queries and respawn without original assets.

### IceCap snow and visual effects preview

Use `--weather <local JSON>` in the IceCap viewer or `--icz-weather <local JSON>` in the Carnival Night/Marble Garden viewers. The JSON maps `folder/scene_id` to an object containing optional `regions` (array of world-pixel rectangles with left, top, right, bottom and intensity between 0 and 1), `wind` (-4 to 4), `seed`, `drift` (existing background-layer name to horizontal pixels/tick), and `tiles_sprite` (explicit local FXAniTiles sprite resource relative to Data/Sprites). Snow fades in and out over approximately 30 ticks when entering or leaving configured regions; overlapping regions use maximum intensity. Three depth layers use independent parallax and falling speeds. Grounded snowboard motion emits bounded world-space powder particles; no new trail particles are emitted in midair. All simulation changes happen in tick, not in render, and reset deterministically after respawn. Background drift is applied only to background layers and preserves the existing scene parallax factor. If configured, animated tiles use the existing FXAniTiles reader with its supported frame/timing restrictions. Without configuration the previous visual behavior remains unchanged. Snow, gusts and powder are procedural preview effects, not decoded original IceCap effects; exact layer assignments, line scrolling, region boundaries and sprite mappings still require local archive verification. The Python/native preview is not yet a playable port in the webOS game engine.

### IceCap enemies preview

Use `--enemies <local JSON>` in the IceCap viewer or `--icz-enemies <local JSON>` in the Carnival Night/Marble Garden viewers. The JSON maps `folder/scene_id` to an array of objects containing a recognized unfiltered Penguinator or StarPointer placement `slot`, a local `sprite` resource (relative to Data/Sprites), optional `plane`, `facing`, `travel` and `foot`, and animation names `walk` and `slide` (Penguinator) or `body` and `ball` (Star Pointer). All named animations must have visible frames. Penguinator alternates walking and sliding and queries live floor support ahead of it. Star Pointer orbits four individually tracked ice spheres, fires them toward the player and becomes vulnerable after losing them. Shield contact removes an ice sphere without consuming the shield. Detached shots persist after the enemy is destroyed until contact or expiry. Normal falling is not automatically an attack; actual jump attacks and rolling qualify. Defeat awards 100 points once per life. Enemy positions and projectile state reset on respawn. Original placement names, AI timing, shield rules and sprite mappings are not yet verified; projectile wall collision and exact patrol collision are not reconstructed. These are local preview features, not yet integrated into the webOS game engine.

### Big Icedus Act 1 preview

Use `--icedus <local JSON>` in the IceCap viewer or `--icz-icedus <local JSON>` in the Carnival Night/Marble Garden viewers. The JSON maps the Act 1 `folder/scene_id` to an object containing a recognized unfiltered BigIcedus, Icedus or ICZ1Boss `slot`, world-pixel `floor`, `left`, `right`, optional `plane`, local `sprite` resource, and `body` and `ball` animation names. The preview gathers eight orbiting snowballs, launches them upward and simulates their descent against live terrain and enabled ice-platform tops. The body descends and accepts jump or rolling attacks in its exposed phase, with a contact latch and cooldown. Six hits defeat this preview boss, award 1000 points once and trigger an explosion sequence. Exact original arena, timing, hit points, sprite mapping and snowball trajectories require verification with the local archive. Act 2 handoff is not yet implemented. This is a desktop/headless research preview, not a webOS engine integration.

### IceCap Act 2 transition and freeze vents

The shared transition controller now resolves IceCap Act 2 after Icedus completes, accepting shared and split ICZ scene layouts. Score, lives and rings survive the act handoff; local objects and temporary powers are reset. The original transition cutscene is not reconstructed. Use `--freeze <local JSON>` in the IceCap viewer or `--icz-freeze <local JSON>` in the earlier-zone viewers. The JSON maps the Act 2 `folder/scene_id` to an array of vent rectangles with `left`, `top`, `right`, `bottom` and optional `plane`, `period`, `warning`, `active`, `phase`. Vents warn, emit a freezing region and go idle on a deterministic cycle. The native command `0 67108864 ENABLED` disables movement inputs and horizontal velocity while preserving gravity, terrain and platform carry. Five distinct jump presses free the player; holding jump does not count repeatedly. A 120-tick timeout invokes ordinary damage, and thawing grants 90 ticks of freeze recovery. Respawn clears the frozen state. The ice shell and vent effects are procedural previews. The original vent placements, exact timing and damage rules remain unverified; this is still the desktop/headless research preview, not a playable webOS engine integration.

### Egg Froster Act 2 preview

Use `--froster <local JSON>` in the IceCap viewer or `--icz-froster <local JSON>` from earlier zones. The JSON maps the Act 2 scene to an object containing a recognized unfiltered EggFroster, Froster or ICZ2Boss placement `slot`, world-pixel `left`, `right`, `floor`, optional `gap` and `plane`, `sprite`, `body` animation and a `platform_slot` from the existing ice-platform configuration. The platform travel must stay within the arena and within jumping range. The boss follows the native platform clock; the platform is hidden and nonsolid until activation. Side and downward gas attacks share the freezing controller. Six successful hits detach the platform (including native collision and any rider), then the boss descends and two further hits defeat it. Score is awarded once per encounter. The original sprite mappings, arena, exact gas timing, trajectories, spike hitbox and shield interactions remain unverified. The boss uses an approximate sine path from the existing platform controller. Act 2 capsule and next-zone handoff are not yet integrated. This is a desktop/headless research preview, not yet a webOS game-engine port.

### IceCap completion and Launch Base entry preview

Once Froster's explosion completes, IceCap Act 2 exposes the shared capsule if a single unfiltered original Capsule placement and the shared sprite/animal resources resolve. The player must cross its button from above while not frozen and on the boss plane. The result tally freezes normal gameplay, awards the ring/time bonus exactly once, and can be skipped with jump. The transition resolves the next regular scene from GameConfig, accepts Launch Base Act 1 in the candidate shared or split LBZ layout, and carries score and lives while clearing rings and temporary powers. The new native process must start successfully before the previous one closes. The initial Launch Base preview reads its foreground geometry, original player and ring sprites, supported spring placements and validated PlaneSwitch objects; the shared readers now accept scene IDs instead of always reading Scene1. Start it separately with `python3 tools/sonic3k/launch_base.py <pack> <movement_probe> --folder <LBZ folder> --act 1`. Unsupported spring types are skipped, and unsupported plane-switch schemas fail explicitly. Original capsule and LBZ resource compatibility, special objects and the actual webOS engine integration remain unverified or unimplemented. Synthetic tests cover both candidate handoff layouts, exact tally payment and failed target startup; they do not establish original archive compatibility.

### Launch Base security preview

Use `--security <local JSON>` in the Launch Base viewer or `--lbz-security <local JSON>` from IceCap, Carnival Night or Marble Garden. The JSON maps `folder/scene_id` to an array of sensor configurations containing an unfiltered candidate Alarm, AlarmSensor, LBZAlarm or Flybot767Spawner placement `slot`, local alarm `sprite`, `idle` and `alarm` animation names, `bot_sprite`, `bot` animation name, and optional `plane`, `half_width`, `height`, `range_x`, `interval`. The trigger uses a swept player hitbox, and active sensors flash and spawn a pursuing Flybot at bounded intervals while the player remains nearby. One live bot per sensor and 16 globally prevent unlimited accumulation. Jump/rolling attacks award 100 points and remove the bot; ordinary contact invokes shared damage. Alarm and bot state reset on respawn. Original placement hashes, sound effects, sprite assignments and exact enemy AI remain unverified. No projectile or enemy terrain collision is implemented for this preview. The webOS engine integration is still outstanding.

### Launch Base spiral transport preview

Use `--cylinders <local JSON>` in the Launch Base viewer or `--lbz-cylinders <local JSON>` from earlier zones. The JSON maps `folder/scene_id` to an array of configurations containing a candidate unfiltered Cylinder, SpinTube, LBZCylinder or TransportTube placement `slot`, target foot-coordinate `end_y`, local `sprite` and `animation`, optional `radius`, `duration`, `turns`, `plane` and `exit_direction`. The placement is the entry coordinate; upward routes require grounded entry, downward routes may capture an airborne player at an open shaft. Movement uses the existing native collision-aware current command, not direct position writes, so a blocked route or unexpected plane change aborts transport. Jump releases the rider early, and damage interrupts it. A brief reentry cooldown prevents immediate recapture. During transport the renderer alternates cylinder depth and uses the existing Spring CS player animation when available. The route and depth behavior are approximations, not decoded original Launch Base physics. The original tube placement schema, sprite assignments, shaft clearance and actual game engine integration remain unverified. This does not yet implement closed tube elevators or spiked rotating cylinders. Tests exercise ascent, descent, interruption and obstruction with synthetic fixtures, including both native planes.

### Launch Base closed elevator preview

Use `--elevators <local JSON>` in the Launch Base viewer or `--lbz-elevators <local JSON>` from earlier zones. The JSON maps `folder/scene_id` to an array of configurations containing an unfiltered candidate Elevator, LBZElevator, TubeElevator or TransportElevator placement `slot`, target foot-coordinate `end_y`, local `sprite`, `cabin` and `door` animation names, and optional `duration`, `door_ticks`, `plane`, `exit_direction`. The door animation is interpreted as open-to-closed frame order. Press up or down toward the other station near the cabin to enter. The controller closes the doors, travels with eased acceleration and deceleration using native collision-aware currents, opens the doors at the target, then releases the player. The cabin stays at the destination for a return trip. Normal player input and simultaneous cylinder capture are suppressed during travel. A blocked route, damage or plane change aborts transport, opens the doors and marks the cabin unavailable until respawn. Cabin rotation uses local animation frames during travel; exact original door and cabin animation mappings, elevator placements and timing remain unverified. These are preview controllers, not original game logic or webOS engine integration. Synthetic and native tests cover door sequencing, both directions, obstruction and both collision planes.

### Launch Base rotating spike preview

Use `--spikes <local JSON>` in Launch Base or `--lbz-spikes <local JSON>` from earlier zones. The JSON maps `folder/scene_id` to an array of configurations with a candidate unfiltered SpikedCylinder, SpikeCylinder, LBZSpikeCylinder or RotatingSpikes placement `slot`, local `sprite`, `body` and `spike` animation names, and optional `plane`, `radius_x`, `radius_y`, `count`, `period`, `phase` and `direction`. Bounded elliptical motion is deterministic and resets after respawn. Spikes are drawn behind or in front of the body by depth; each tick sweeps the relative player/spike motion to avoid tunneling during fast traversal, and a plane change only checks the new endpoint. Contact invokes ordinary damage even while rolling, respects invincibility, and interrupts transport. The body is decorative, not a solid cylinder. The candidate placement names, original rotation geometry, timings and sprite mappings are not verified; this remains a desktop/headless preview, not webOS engine integration. Synthetic tests cover swept contact, planes, timing, immunity and reset.

### Launch Base additional Badnik previews

Use `--enemies <local JSON>` in Launch Base or `--lbz-enemies <local JSON>` from earlier zones. The JSON maps `folder/scene_id` to an array of candidate unfiltered SnailBlaster/SnaleBlaster, Orbinaut or Ribot placement `slot`, local `sprite`, `body` and either `open` and `shot` (snail) or `weight` (orb and frog) animation names. Optional fields: `plane`, `facing`, `travel`, `phase`. Snail Blaster patrols vertically, opens its shell, fires two diagonal shots and is vulnerable only during the open phase or to invincibility. Orbinaut tracks horizontal player motion with four orbiting hazards and is vulnerable to invincibility; insta-shield is not yet implemented. Ribot stays in place and swings weights below it. Relative swept contact is plane-aware. Shots persist after defeat, with bounded lifetime and count. Enemy state and defeated slots reset on respawn. Damage interrupts active transport, and transport itself is not a jump attack. Exact placements, sprite mappings, timing, wall/projectile collision and original Ribot variants remain unverified or unimplemented. This is a desktop/headless research preview, not a webOS engine integration.

### Launch Base Corkey preview

The existing Launch Base `--enemies` / `--lbz-enemies` configuration also accepts candidate unfiltered Corkey or Corkery slots. Use `sprite`, `body`, `warning`, `fire`, and optionally `plane`, `facing`, `travel`, `phase`. Corkey patrols horizontally on a configured rail, stops during a warning and fires downward. Native floor queries in intervals of at most 64 pixels cap the beam at the first floor on the selected plane (maximum 256 pixels); this is a center-line query, not full-width laser/terrain intersection. The beam uses a swept player hitbox; after a plane change only the endpoint is tested. Body attacks defeat Corkey and reset clears beam state. The original sprite mappings, rail geometry, timings, beam visual and exact collision are approximations or unverified. Synthetic tests cover warning timing, floor clipping, fast crossings, attack, plane isolation and reset. The webOS engine integration remains outstanding.

### Launch Base Twin Hammer preview

Use `--hammer <local JSON>` or `--lbz-hammer <local JSON>` from earlier zones. The Act 1 scene maps to an object with candidate unfiltered TwinHammer, LBZ1Boss or SwingingSpikes `slot`, world `floor`, `left`, `right`, optional `plane`, local `sprite` and `body`, `link`, `ball` animation names. The single-boss Sonic encounter enters, swings two chains, releases falling balls, retracts and exposes its body. Six distinct hits with cooldown defeat it, award 1000 points once and finish an explosion sequence. Released balls use native floor collision. Knuckles' double encounter, arena locks, exact original sprite mappings, movement, chain and drop patterns are not reconstructed. Act 2 handoff is not yet implemented. Tests are asset-free; this is a desktop/headless research preview, not a webOS engine integration.

### Launch Base Act 2 handoff

After Twin Hammer's explosion completes, the shared transition controller fades out over 90 ticks, resolves the next regular scene from GameConfig, and accepts only Launch Base Act 2 (`3K_LBZ/2` or `3K_LBZ2/1`). Score, lives and rings transfer; temporary powers and local object state reset. The configured Launch Base factory is reused, including any Act 2 enemy, transport and hazard mappings. A new native process must start successfully before the previous process closes. Act 2 has no automatic exit until its own boss and completion logic are implemented. The original elevator/cutscene handoff and original archive compatibility are not reconstructed or verified. Asset-free transition tests cover completion gates, both layouts, configuration reuse, failed startup, wrong scene and retained totals. This is still a desktop/headless research preview rather than webOS engine integration.

### Launch Base water integration

Launch Base now consumes supported original unfiltered Water rows through the existing WaterState reader. Pool-only scenes use a dry global level below the stage; a global level, height triggers and bubble sources use the existing shared schema. Unsupported water variants fail explicitly rather than silently pretending to be dry. Water observations synchronize native underwater physics after each ordinary or transported simulation tick, including damage ticks, and initialize water at spawn and respawn. Drowning uses the shared pending death action; water state, timers, bubbles and splashes reset on respawn. The existing water sprite renderer draws waves, bubbles, splash, oxygen countdown and tint; the HUD reports remaining air. Tests use synthetic Water rows without archive sprites and a mock native controller; native water physics has its existing regression suite. Actual Launch Base scene rows, resource compatibility and exact original water palette/timing remain unverified. This is the desktop/headless research preview, not a webOS engine integration.

### Launch Base moving platform preview

Use `--platforms <local JSON>` in Launch Base or `--lbz-platforms <local JSON>` from earlier zones. The JSON maps `folder/scene_id` to an array of configurations with unfiltered candidate Platform, LBZPlatform, MovingPlatform or LBZMovingPlatform `slot`, local `sprite`, `animation`, optional nonnegative `frame`, signed world-pixel amplitudes `ax`, `ay`, and integer `rate` in 1/1024-turn units per tick. The shared IceCap platform controller validates the sprite hitbox and complete travel bounds, emits native fixtures and enables one-way collision with synchronized sinusoidal motion. Horizontal and vertical/diagonal travel, rider carry, obstruction, jump momentum inheritance, and hazard floor queries use the existing native controller. Platforms render at the same native clock position, with a respawn-relative epoch, including underwater scenes. The local factory carries the configuration across the Act 1/2 handoff. This implements only sinusoidal one-way platforms on both planes, not all original Launch Base variants, exact paths, sprites or entity schemas. Asset-free loading/fixture tests complement the existing native platform regression in both planes. The actual webOS engine integration remains outstanding.

### Launch Base Ball Shooter (Egg Cannon) preview

Use `--ball-shooter <local JSON>` or `--lbz-ball-shooter <local JSON>` from earlier zones. The Act 2 scene maps to an object containing a candidate unfiltered BallShooter, EggCannon or LBZ2Boss placement `slot`, world `floor`, `left`, `right`, optional `plane`, local `sprite` and `body`, `closed`, `open`, `ball` animation names. The preview alternates lower and upper cannonballs, opens a native one-way hatch platform for the lower-shot recovery window, and closes it again before the upper shot. The platform is appended after configured moving platforms, disabled at startup, and detached on closure or defeat. Eight distinct hits during the open phase award 1000 points once and trigger an explosion. Balls use swept contact and native floor queries for rolling; the exact original ramp trajectories, hatch geometry, timings, sprite mappings and cockpit position are not decoded. The static native hatch collides on both planes; boss and projectile contact are plane-specific. The later bosses and original Egg Mobile transition are not yet integrated. Tests use synthetic fixtures and mocked native commands; this is a desktop/headless research preview, not a webOS engine integration.

### Return to original logic and archive-backed Launch Base

The Windows PE is a **development-only** reverse-engineering reference. The target must use a user-supplied Sonic3ku.rsdk at runtime, never the EXE, and must not ship extracted assets or original machine code. The current Python/C++ preview is not the native webOS game engine. Do not equate passing synthetic CI with game compatibility.

Rechecked the supplied PE (SHA-256 `22ef3382bb47add9c628acc6939f1c377c828dcd7159527903c54d2f159b3e72`) and RSDK (`7cfbf6ea230db3d5d69db40be2e3865f23fbe2d495c8b9bf063960386cdbdb5b`). The original scenes are `3K_LBZ1/1` and `3K_LBZ2/1`; Act 2 has two Player placements with masks 0x0b and 0x04. Sonic uses the unfiltered placement with bit 0 set. The actual enemy registration names are Moeve, Denden, Uni and Keroppo, not the previously hypothesized English aliases. They are now recognized by the scene reader; their original AI still needs reconstruction. No guessed aliases are treated as verified.

BallShooter's registration is at RVA 0x3bb90, Update 0x249040, Create 0x249090 -> 0x2498d0. State_Base_Rise (0x24a4e0) moves 0.25px/tick by 56px; State_Base_HatchClose (0x24a0f0) decrements Platform type 3 angles to 192, State_Base_HatchOpen (0x24a210) delays 17 updates before incrementing to 256 and fires; both add one angle unit when the stage timer is divisible by 16. State_Base_HatchWait (0x24a470) waits 128 updates. StaticLoad (0x2490c0) initializes eight shot types; State_Base_HatchOpen establishes the three spawn offsets and velocities. State_Ball (0x249e80) establishes the initial movement-only interval and 0x2000 gravity increment; Create and Update (0x2498d0 and 0x2492c0) establish 8 HP and a 32-tick hit delay. State_Destroy (0x24a5f0) uses a postincrement threshold of 160. These constants replace the old alternating-shot synthetic cycle. Full original ball collision/bounce, boss activation, Eggman and backing state, platform rotation/collision, and destruction/escape choreography are not yet reconstructed.

The archive contains three BallShooter placements (types 0/1/2), four Platform type 3 hatch parts with original amplitude/frame fields, `3K_LBZ/BallShooter.bin` (Base, Threads, Ball) and `3K_LBZ/Platform.bin` (Hatch). The loader now reads these from the RSDK; the local JSON needs only `floor`, `left`, `right`, optional `slot` and `plane`. The preview uses a static native one-way surface only at the fully open angle, with approximate rotated positions during animation; it is not the original per-segment collision. The previous section's custom animation names and alternating-shot cycle are superseded. The local pack check can be run with `python3 test_lbz_original.py /path/to/Sonic3ku.rsdk` (requires Pillow). Synthetic tests do not require the PE or archive.

### BeamRocket native state research

Static analysis of the same development-only Origins PE establishes the BeamRocket registration at RVA 0x3bcf0. State_Init (0x24c250) sets HP=9, initial vertical speed -0x10000 and a 32-tick initial timer. The shared update (0x24b380) decrements HP on confirmed attack, sets a 32-tick hit delay (0x24cac0), and enters State_Collapse at remaining HP 5 and 1, with 40px distance (0x24b5a4). State_Collapse (0x24c1e0) integrates 16.16 velocity with gravity 0x3800, clamping the last displacement. State_Normal (0x24c600) moves vertically by +/-1px/tick outside hit delay and chooses a new side at camera top minus 196px, reversing below camera bottom plus 64px; the side offsets are 48px, or 100px in the observed special 424px-wide mode. The hit reaction sets vertical velocity to +/-4px/tick. The shared turret update (0x24bdb2 onward) arms 96 ticks when animation frame 8 is reached and HP>1, emits at 16 remaining, one laser or two when HP>5, and resets animation at zero. State_Laser (0x24c420) attaches 40px to the parent side and derives its collision extent from the animation frame; the second emitter is 40px lower. State_Retreat (0x24c7c0) moves up by 1px/tick, emits explosions every three ticks while below camera top minus 32px, and triggers the next sequence above camera top minus 196px. The actual RSDK places BeamRocket at slot 784 (17568,1556) and BigArm at slot 785 (17596,1144), in 3K_LBZ2/1. BeamRocket.bin has 14 Body frames, 17 LaserTurret frames and 6 Laser frames (8 to 48px widths), among other animations.

`lbz_beam_logic.hpp` is a portable C++17 state core with a regression executable, not an integrated or playable boss. It deliberately takes confirmed attack, turret animation frame, camera and side-choice inputs from the caller. The activation gate, animation engine semantics, exact hitboxes/attack arbitration, detached pieces, spike ball, laser entity lifetime, and original EggMobile/BigArm stage choreography still require reconstruction. The caller must enforce hitbox and state eligibility and consume output events. No EXE or original assets are included or needed to compile this code; the actual game still requires the user's RSDK. The preview's real-archive checks now also assert the two boss placements.

### BeamRocket laser and detached parts

Rechecked State_Laser at RVA 0x24c420 against the supplied PE. At a non-final frame it processes the animator, adds the parent vertical velocity only if the parent's hit timer is zero, copies facing, and replaces the integer x coordinate with parent x +/-40. At the final frame it travels independently by +/-8px per update and requests a Sparkle entity at its new position (the original additionally randomizes sparkle y). The hitbox passed to the shared Player collision routine is (-8*(frame+1), -5, 0, 5), before direction mirroring. The RSDK Laser animation is speed 1, loop 5, six duration-1 frames, pivots matching that hitbox. The original upper emitter starts at the parent's position, lower at +40px y (0x24bf71). Charge flicker starts with period 16, timer 0 and shortens the period when the counter exceeds half the current period (0x24be74). These observations are represented by Laser and the flash counter, with animation advancement supplied by the caller. The portable overlap adapter is not a replacement for the shared Player collision/damage API. Laser lifetime/offscreen disposal and Sparkle randomness remain unverified and are left to integration rather than inventing timers.

Collapse at HP 5 or 1 spawns Body frames 5/6/7/8 and current LaserTurret frame, with Debris velocity-table indices 2/3/0/1/6 (0x24b5ae-0x24b829). Final defeat creates Body frames 9/10/3/4/12/13 and the current SpikeBall frame (indices 4/5/2/3/0/1/6, 0x24b8da-0x24bc50); the spike part uses the independently calculated spike position. The shared Debris static initialization (0x1c5aae-0x1c5b30) gives signed 16.16 velocity pairs (-1,-1), (1,-1), (-2,-2), (2,-2), (-3,-2), (3,-2), (-2,-2) pixels per tick; helper 0x1c61e0 mirrors vx on facing flag. Falling Debris update 0x1c6460 toggles visibility and integrates position before adding gravity 0x3800. The collapse/defeat events now carry part counts and the corresponding descriptor arrays identify the actual sprite frames. The caller provides original anchor coordinates and dynamic frame; generic debris animation/disposal is not reconstructed. Unit tests cover position, hitbox, mirroring, frame-dependent travel and falling debris. The local archive test also verifies sprite dimensions and pivots. These are native research components, still not integrated into a playable game or the webOS build. No original executable or extracted data is shipped.

### BeamRocket spike and collision geometry

Rechecked the supplied PE at 0x24b3b7-0x24b420: the angle is decremented and masked to 8 bits on each shared-state update. The two 256-angle trig calls return integer samples scaled by 256, multiplied by 8192 in 16.16 units, giving a 32px radius around (boss.x, boss.y-20px). When the pre-advance SpikeBall animation frame equals the last frame, the draw flip counter increments modulo four. Draw at 0x24affa temporarily uses that flip value and the cached position. The independent 12x12 collision rectangle is set at 0x24bd44-0x24bd7d. Final defeat uses the same cached position for spike debris (0x24bbd6). Archive verification: SpikeBall has five frames, speed 1, loop 0, durations 2/2/2/2/1. This is not a chain or a separately simulated Badnik. The portable SpikeOrbit accepts the engine's lookup functions and pre-advance animation frame instead of assuming exact floating point trig or animator semantics. The test provider uses standard math only for regression; the actual engine adapter must supply the original-compatible lookup table.

The shared player collision routine first tests the core rectangle (-24,-24,24,24), followed, on its miss path, by rectangles (-32,-24,32,24) starting at y+8 and stepping 40px (0x24b49e, 0x24bc5f-0x24bd44). At HP>5 the two upper sections exist; at HP>1 one remains; the bottom two regions are present while HP>0. The final lower region invokes a distinct callback at 0x1dd960; its semantics are not yet reconstructed and it is tagged separately rather than assumed to be ordinary damage. The spike is checked separately. The shared update skips player collision during nonzero hit delay. The new header exposes geometry, not attack eligibility or full player collision ordering; a caller must apply the original conditions. The new C++ regression covers angle wrap, cardinal positions, animation flip, cached debris anchor and HP-dependent contact regions. This is an independently tested native research module, not an integrated or playable boss. No executable, original sprites or extracted binary data are shipped.

### BigArm native movement and arm pose research

Static inspection of the supplied development PE: registration 0x3be50, Create wrapper 0x24cb40 -> 0x24cf80; State_Init 0x24fd30 initializes 8 HP. The actual state names are confirmed from embedded diagnostic strings, rather than inferred from the game's display name. The two entry helpers (0x24dc00, 0x24dcd0) flip the direction and enter from camera left-112 or right+96, with +/-3px horizontal velocity. The original signed height and velocity tables at RVAs 0x285aa48 and 0x285aa50 decode to (104,24,168,136) px below camera top and (0,+2,-2,0) px/tick. State_Swoop (0x250e50) subtracts 0x400 from vy for variants 1 and 3, adds 0x800 for variant 2 until vy reaches zero then switches to 0x200; variant 0 retains velocity. It integrates before decrementing the width/3+208 timer. After 2 passes (4 when character selector is 4) it enters patrol. State_Patrol (0x250330) reverses at the camera-center limits of half-width minus 76 or 44 according to vertical position, stops after 196+random(0,128), waits another 32 updates, then requests the bounce or grab state. The hit interruption at 0x250f02 starts State_Grab with timer 64 if a surviving boss has a nonzero hit timer. Shared update 0x24d560 decrements the timer before contact; attack at 0x24d83e..0x24d89b decrements HP, sets 32 on a nonlethal hit and 2 on defeat (0x24dac9). The four local collision rectangles at 0x24d842, 0x24d8c4, 0x24d92a and 0x24da3e are exposed separately; their callbacks and grab eligibility are not replaced with guessed generic damage. Arm tracking at 0x24d576..0x24d5c3 uses the previously cached hand y, with angle 0..48. The arm and hand positions at 0x24d5f9..0x24d765 use 256-angle lookup values, 25px x and -6px y offsets and integer scale factors 0x1400, 0x1100, 0x1600; the engine provides the trig functions and additional hand offsets. The actual archive contains 3K_LBZ/BigArm.bin with Body (16), FrontHand (6), BackHand (6), Bomb (1). The local archive test now checks these animations.

The C++ module models only the inspected movement, arm geometry, and confirmed hit transitions. Bounce, grab/slam, initialization cutscene, palette/animation changes, Player callbacks, defeat choreography, and native game integration are not implemented. The external caller supplies camera, random samples and confirmed hits. The test executable checks all four flight variants, character-dependent pass counts, patrol stop/transition, hit timing and mirrored pose. No original executable or extracted data is needed at runtime; original resources remain user-provided via RSDK.

### BigArm original grab, slam and recoil fragments

Rechecked the supplied PE directly; diagnostic strings identify State_Grab (0x24fb00), State_Slam (0x250d10), State_Recoil (0x250840). The successful-grasp branch (0x24d92a..0x24da33) sets the player position to the cached hand, adds +/-76px in x, zeros player velocity and ground velocity, disables arm tracking/animation, resets the boss timer and switches to State_Grab. Player state transition and sound are left to the engine. In State_Grab the held-player path increases the 16-bit grip field by 2 until 8 and advances both hand frame indices on odd stage ticks (1..3 decrement; 4..5 increment modulo 6). At timer >=64 it moves x by +/-3 and y by -4 pixels, with the timer frozen until y<=camera top-244. When a player is held, it switches sides, replaces the integer coordinates with camera top-96 and left+96 or right-96 according to the old facing, resets arm angle and enters State_Slam. Otherwise, it increments toward 184 and chooses the next swoop/patrol using the existing pass count. After the shared update, the held player is pinned to hand x +/-76 and hand y-1. State_Slam adds 8px y per tick, performs the shared update, pins the player, and invokes the original tile collision API with y offset 0xf0000 (15px); a successful query starts State_Recoil at timer 0 and triggers shake/sound. The actual engine tile query and player state remain adapter inputs, not invented collision geometry.

State_Recoil (0x250857..0x250998) increments the timer: ticks 1..4 add 4px y and subtract 4px from hand y offset. At 16 it invokes shared Player damage; if the callback returns zero the original switches player state and assigns vy=-4px/tick. The boss sets vx to +/-4 opposite its facing movement and vy=-6. Ticks 17..79 integrate vx/vy then add 0x3800 to vy, restoring the hand offset in 4px steps. At 260 it resumes patrol if pass=0, otherwise resets the pass and starts swoop. `lbz_big_arm_grab.hpp` implements these motion/timing fragments and explicit callbacks for the actual shared update, held-state check, pinning, floor query and damage. Tests cover both the held and unheld path, callback order, impact, recoil, fallback and restart. The exact player state callbacks, grab eligibility (including the original character/ability exclusions), draw offsets beyond these fields, shake/sound dispatch and original runtime integration remain outstanding. No original executable or extracted data is shipped. The RSDK remains required for gameplay.

### BigArm State_Drop

Verified directly in the local PE disassembly: the diagnostic string at RVA 0xb0c270 identifies State_Drop (0x24edc0). State_Patrol enters this state at 0x2503f8..0x250429, clearing vertical velocity, timer, substate and the extra body drawing flag (0x149), setting field 0x14c to 0x1c00 and the adjacent tracking/hand-animation bytes at 0x138 to 0/1 respectively. This corrects the earlier prototype which disabled both tracking and hand animation. The draw routine checks flag 0x149 at 0x24d1c2. The state increases vertical velocity by 0x2000 (0.125px/tick per tick) then adds velocity to position until descending below camera top+200 (strict greater than); it enables flag 0x149 and enters substate 1. Substate 1 subtracts 0x8000 (0.5) from velocity before moving until ascending above camera top+232; substate 2 adds 0x4000 (0.25) before moving until descending below camera top+216. Substate 3 waits 32 updates, then restores horizontal velocity +/-3px/tick, sets the timer to 196+Rand(0,128) and switches directly to State_Patrol without teleporting or changing direction. All branches tail-call the shared update (0x24d560). The implementation preserves these strict signed pixel comparisons and fixed-point increments; no floor collision or damage behavior is invented for this state. Tests cover both directions, all three movement phases, strict threshold, stationary delay and in-place patrol resume. The shared player contact/animation/draw adapter and webOS engine integration remain pending. No original executable or extracted data is shipped.

### BigArm State_Defeated and State_Breakdown

Direct static inspection of the local PE: diagnostic strings at 0xc17268/0xc17278/0xc17288 identify State_Defeated (0x24ebe0), State_Breakdown (0x24e290) and State_ExplosionCreep (0x24ef10). The lethal-hit branch at 0x24dac9..0x24db36 sets the hit timer to 2, clears timer 0x11c, selects State_Defeated and awards 1000 score. State_Defeated increments the timer and calls the shared explosion/palette routine 0x1c8e10 on updates 1..59. At 60 it decrements byte 0x118 (zero to 0xff), clears timer, calculates vx toward the camera center by signed fixed-point division by 53 (magic multiplier 0x4d4873ed), and sets vy=-0x50000. Five Debris helper calls at 0x24eccb..0x24ed49 use Body frames 6,15,4,5,14 and velocity indices 2,2,5,3,3. Their spawn anchors are cached entity vectors at 0x12c (four) and 0x124 (one); frames 6/15 force flip=1. The helper at 0x24d4a0 sets gravity 0x3800 and adds parent vx/vy to the selected debris velocity. The portable descriptors deliberately leave actual anchor resolution and helper execution to the integration layer.

State_Breakdown adds vx/vy to position, then 0x3800 to vy. Only marker 0xff and positive updated vy invoke the RSDK tile collision callback with 15px y offset at 0x24e2d6..0x24e30f. A successful floor query decrements the marker to 0xfe, clears timer and field 0x50, arithmetically halves vx and sets vy=-3px/tick. It requests shake/sound and five more debris entities (Body frames 9/10/11/12/13; velocity indices 0/1/5/4/2). Mode field 0x110 equal to 1 switches immediately to State_ExplosionCreep; otherwise y>camera bottom+192 triggers either the nonzero-mode branch into ExplosionCreep or the mode-zero wait. That wait issues an audio call at 30 and a results-object creation at 90 (0x24e617..0x24e753). The new C++ module emits one-shot branch events instead of pretending to implement the scene or loading Mushroom Hill. The mode value must come from the original initialization logic. The actual engine explosion helper, floor query, debris creation, player release, audio/shake, results object and ExplosionCreep/ClearSky sequence remain to be integrated. Tests exercise mirrored horizontal motion, one-time score, both sets of debris, one-time floor impact, both branches and timer thresholds. No executable or extracted data is shipped.

### BigArm ExplosionCreep and ClearSky timeline

Fresh static inspection of the supplied PE (not executed): State_ExplosionCreep RVA 0x24ef10, State_ClearSky 0x24e820; their diagnostic names and the referenced strings `3K/Victory.ogg` and `Halfway` were read from the PE. ExplosionCreep centers player 0 using the two directional flags (0x24ef58..0x24eff3), integrates the defeated boss only while y<camera bottom+192, and uses the pre-increment timer range [240,600) to update the falling-debris interval (increment the counter, reset at threshold, increase interval by 2). The entry values of fields 0x154/0x158 remain explicit inputs. The post-increment timeline requests paired effects at 210 (0x24f218), background field updates at 300 and 600 (0x24f30c, 0x24f348), background motion on ticks 441..829 except 600, adding 0xe0 to vy and capping at 0x3800, and a falling Death Egg sequence at 770 (0x24f3a9). The spawn position is relative to the screen center and top. At 940 (0x24f578) it resets the timer, requests the victory music, palette call and transitions to ClearSky. The actual RSDK entity creation, moving effect and randomized debris parameters remain external. Secondary-player boundary handling remains external as well.

ClearSky first decrements positive field 0x2c by four and issues palette calls without advancing its timer. On the first non-fade update it sets Player states/animation 31. At timer 105 it requests stage setup (0x24e991). At 630 it places the controller at the live stage sky height once, then searches for an entity running State_FleeingEggman (0x24f790); if absent it decrements the timer to 629 and retries, otherwise requests audio. From timer 1231 it subtracts 0x1c00 from vy when vy>-0x30000 (condition before subtraction), moves vertically and applies separately truncated vy/2+vy/4 to the selected entity class, updating camera bounds. At 1290 it requests the `Halfway` track instead of moving on that tick. The C++ timeline models these verified arithmetic and branch conditions, not the complete cutscene: State_FallingDeathEgg, State_FleeingEggman, palette/scene/player adapters and the eventual GameConfig next-scene handoff remain outstanding. The 0x24e820 routine does not itself request a direct Mushroom Hill load at any of the inspected timer values; no guessed transition is introduced. Unit tests cover old vs new timer semantics, interval, velocity, fade, readiness gate and sky scrolling. No original executable or extracted data is shipped; gameplay still requires RSDK.

### Falling Death Egg and fleeing Eggman/EggRobo

Rechecked the supplied PE disassembly at 0x24f610 (diagnostic string State_FallingDeathEgg at 0xc17370) and 0x24f790 (State_FleeingEggman at 0xc17358). At spawn (0x24f3dc..0x24f45d), the Death Egg x is camera left + screen width + 96, **not** screen center + 96 as the previous timeline assumed; y is camera top - 48. State_FallingDeathEgg adds 0x1c00 to y and increments timer 0x11c every update, spawns two effects every 16 updates, using Rand(-12,13) for y then x; both share the position, animation indices 3 and 4, draw group 2. The second receives vy=-0x4000 and field 0x10c=128. The effect entities themselves are not yet reconstructed.

The spawn helper (0x24cd70, 0x24ce06..0x24cf1c) places fleeing Eggman at camera left + width + 20, camera top + 288, selects animation 5 or 6 for character selector 4, delay 32, vx=-0x80000, vy=-0x4a000 and scales 0x300. The escape update decrements the delay, plays an audio event and requests Player animation 41 frame 1 at zero. It increments vx by 0x2800 when below 0x8000 and vy by 0xc00 when below 0x4000 (pre-check, not clamping). It integrates the cached position fields 0x118/0x11c, subtracts the signed integer quotient 100/(age+4) in fixed-point units from both rendered coordinates, and reduces both scales by 3 when scale_x>0x1c0 and by an additional 1 when positive. Once scale_x<0x100, it iterates active FallingDeathEgg entities and adjusts cached y by +/-0x4000, with the original 4px upper comparison and clamps. This is after the current visible position was computed. The Player animation frame branches use truncation of (age-15)/20 clamped 0..19 for nonzero Player field 0x36c, or 11-clamp((age-15)/10,0,9) otherwise. The adapter must supply original cached position initialization, player field, state callbacks, draw and audio; positive vx emits a separate scene flag event (0x24f89d). No next-scene load is invented. The actual RSDK contains `3K_LBZ/DeatheggMini.bin` with eight animations (DeathEgg, DeathEggDebrisSmall, DeathEggDebris, ExplosionMini, Smoke, EggmanFlyAway, EggRoboFlyAway, Flame); verified locally by parsing the original resource. Added local archive assertions and native regression for spawn, paired effect cadence, acceleration, shrink, cached y correction and player frames. The original executable is used only for development, no assets or machine code shipped; the actual webOS engine integration and final next-scene trigger remain pending.

### Launch Base exit gate and original Mushroom Hill inventory

Fresh local inspection of GameConfig.bin in the supplied Sonic3ku.rsdk (Build 049) confirms the Regular Stages order: index 11 `3K_LBZ2/1`, index 12 `3K_MHZ/1`, index 13 `3K_MHZ/2` (zero-based category indices). Re-disassembled State_ClearSky at 0x24e820..0x24ebd0. Its final branch updates vertical camera bounds and returns; it contains no direct next-stage load. The actual original exit trigger outside this routine remains to be traced. `prepare_handoff` is an explicit transactional preview adapter: requires a confirmed final exit, correct source and GameConfig destination, live player with no pending action, fresh scene and successful native startup. It does not fire automatically, does not mutate or close the old scene/native, and transfers score/lives with the existing preview policy of resetting rings and temporary powers. The caller must commit the prepared pair and close the previous native process. The Ball Shooter completion flag must not be used as the exit signal. The complete LBZ ending adapter remains unimplemented.

Both original Mushroom Hill scenes were independently parsed locally, including every serialized entity and all layer records. Act 1 foreground is 1120x184 tiles (17920x2944px), 1049 entities; Act 2 is 1186x168 (18976x2688px), 1085 entities. Sonic spawns at (400,1388) and (336,1964); Act 1 also has a Knuckles-only spawn at (128,1664). There are 360/338 fixed normal rings, 149/146 supported plane switches, 37/40 springs of which the current shared spring loader accepts 25/24. The 12/16 other spring configurations remain unsupported. Mushroom count is 118/93, PlatShroom 9/6, JetMobile 0/30. The verified object registration names are now recognized by the shared loader; their behavior has not been implemented. `mhz_stage.py` reuses the existing experimental native movement probe, fixed rings, supported springs, original tiles and Sonic animation. Act 2 Pillar and Flying Battery layers are retained in the scene inventory but not animated or rendered as a complete outro; seasonal palette, mushrooms, gimmicks, hazards, enemies and bosses are not implemented. This is a limited geometry preview, not production webOS gameplay. To validate the new code against a local archive, run `python3 test_lbz_mhz_handoff.py /path/to/Sonic3ku.rsdk`; for a still render use `python3 mhz_stage.py /path/to/Sonic3ku.rsdk --act 1 --screenshot /tmp/mhz.png`. The CI path without an archive runs the synthetic handoff tests; the original assets remain local. No original executable or resources are shipped.

### Mushroom original contact/animation state

Fresh static inspection of the locally available Origins PE: Mushroom registration RVA 0x400c0, Update 0x297ba0, Create 0x297ff0, shared contact/animation helper 0x297c20, serialization 0x2982a0. Update calls its state, integrates velocity, then invokes the contact/animation helper twice (0x297bcb and 0x297bd8). The helper skips objects with nonzero ignore field 0x6c, iterates players, obtains the sprite frame ID (not the animator index), copies the cached idle hitbox, and moves its top upward by four pixels for tracked players on bounce IDs 49/50. At ID 50 it invokes the engine collision-motion callback with y=-0x40000. For nonnegative vertical velocity it checks a top collision if the player is already tracked or not grounded. It saves the pre-contact velocity on first contact, clears Player fields 0x1d4 and 0x250, starts bounce animation 2*aniID+1 if idle, and on tracked contact at frame ID 49 requests Player animation 17, state callback 0x1e63a0, onGround=0 and the jump sound. The rebound is -0x66000 for incoming <=0x66000, -0x76000 for incoming <=0x76000, otherwise -0x86000 (6.375, 7.375, 8.375 px/tick upward), confirmed at 0x297e83..0x297ec1. Negative vertical velocity clears the per-player bit and saved fields. After ProcessAnimation, the last bounce frame returns to idle. The portable core models those decisions and explicitly delegates actual player collision, animation processing, engine movement and sound; it does not yet execute them in the viewer or webOS engine.

The local RSDK was parsed directly: Mushroom serialized fields are filter, aniID, aniTileCF, dg and ignore (names also confirmed from PE serializer strings). Act 1 has 56 variant-0 and 62 variant-1 placements, two ignored; Act 2 has 43/50, none ignored. The original sprite has Idle1/Bounce1/Idle2/Bounce2, one/20/one/20 frames; idle hitbox (-16,-8,16,2), bounce frame IDs 32,50,49 on the first three frames. The shared sprite parser now preserves frame_id while retaining existing constructor compatibility. The optional local archive regression checks these facts. Animated-tile linking through aniTileCF, actual collision/animation adapter, and PlatShroom physics remain pending. The development EXE and original assets are not included in the repository or runtime; the RSDK is still required.

### PlatShroom original contact and fall state fragments

Direct local disassembly: registration 0x404e0, Create 0x29a220 -> 0x29a2d0, Update 0x29a280, Draw 0x29a210 -> 0x29a3c0, serializer 0x29a5b0. The serializer names are aniID, dir, falls (also confirmed by matching hashes to the original scene fields). Create selects shared Platform type 1 when falls is nonzero, otherwise type 0. Update copies draw position to the cached stem when y equals entity y, else adds vx/vy only when vy is positive, then jumps to shared Platform update 0x1aebe0. Draw emits animation frame 1 at the cached stem and frame 0 at the draw position. StateCollide_Platform at 0x29a6e0 uses eight hitboxes from the current sprite frame, adjusting player vy by the platform delta only in the gravity-dependent direction. It loops i=7..1; if player x is at or outside the corresponding left/right edge, it temporarily adds i pixels to player y and increments the attempted-hitbox index, calling shared collision 0x1dfab0. Failed preliminary calls restore position; a nonzero result breaks. It then invokes the collision helper again with the attempted index and registers riding via 0x1a5f80 only for result 1, otherwise restoring initial vy. The native callback model preserves that sequence, with the original helper's player-side effects supplied by the adapter. The shared update changes deflection field 0xc0 by +/-4 toward 64 or 0 based on previous contact, then calls the platform state. Shared type 1 state at 0x1ab630 counts down the contact timer (set by 0x1a5f80 to 30 or exceptional eligible player state 1); switches to the 30-tick delay state at 0x1ab7b0; both delay and fall state 0x1ab6d0 integrate y then add gravity 0x3800. On delay expiry it assigns prior riders vy=platform vy-1px. The stationary states 0x1ab630/0x1ab8b0 calculate draw y from the original trig callback times 1024. Offscreen falling resets or destroys per field 0x28; the actual inactive/reset state is not implemented. Shared trig, engine collision helpers, carry, activation and drawing are external; this is not yet a movement-probe or production engine integration.

Fresh local RSDK parse: all 15 placements have aniID=0, dir 0 or 1. Act 1 has 9 falling, Act 2 has 2 falling and 4 fixed. 3K_MHZ/PlatShroom.bin contains Platform and Stem, each one frame; Platform has eight collision rectangles from (-15,-12,15,-4) to (-28,-5,28,3). The archive reader and optional local regression check them; native unit tests exercise the contact-selection callback order, rider velocity adjustment, stem tracking and falling state. The development PE and original RSDK resources remain outside the repository. No EXE is needed to compile the native core.

### Fungipult coupled platform state

Fresh local static inspection of the supplied PE: registration 0x3f9e0, Update 0x28c500, Create wrapper 0x28c4e0 -> 0x28c5a0, serializer 0x28c9c0. Serializer strings at 0xc60070, 0xc88e7c, 0xabd4e4, 0xc88e88 decode as dir, extent, speed, hasWeight. State_Init (0x28ce10) creates two Platform-compatible children (types 2 and 3) and a weight (type 1, hidden if hasWeight is false). Type 2 begins lowered at the manager position, type 3 is offset +/-64px in x and -extent in draw y; weight is placed at manager y-20. State_Platform (0x28d1e0) checks the movement flag 0x90; if unset, a raised child (or type 2 with an attached weight) can start both children moving when its contact mask includes 0x81. It propagates the maximum of the five saved impact fields at 0x108, 0x110, 0x118, 0x120, 0x128 to the opposite child's 0x12c. The raised moving child adds extent/speed to its integer draw y and subtracts it from the opposite child. The shared update checks both endpoints, clamps to lower/upper limits, clears movement and updates raised flags. A newly raised child releases tracked players with velocity -0xd0000 or -0xe8000, selected by signed high word of 0x12c <9, adds the release velocity to player y and requests animation/state/sound. The C++ core outputs rider masks and velocity; actual player-state mutation remains external. StateCollide_Platform at 0x28cb50 uses the same eight stepped hitboxes as PlatShroom, with opposite-platform contact exclusions, saved landing velocity fields and rider masks that must be supplied by the engine adapter.

State_Weight (0x28d610) integrates position, adds gravity 0x1400+(extent/speed)*256 when unattached, tests a projected collision with the first platform when descending, caches an attachment offset on successful contact, and follows the draw position while attached. On a raised transition it releases the weight with vy=-4 or -5px/tick using the same signed threshold. The module implements inspected integration/follow/release fragments, not the predictive engine collision or manager lifetime logic. The actual RSDK was parsed locally: 2 Fungipult managers in MHZ1 and 5 in MHZ2, all dir=0, extent=24, speed=3, hasWeight=1. Fungipult.bin has Platform (two identical cap frames with the eight verified PlatShroom rectangles) and Weight (one frame, first hitbox -10,-6,10,8). Added native state tests and optional owned-archive checks. The core is not yet attached to the movement probe or production webOS engine. No original machine code or assets are shipped; RSDK remains required for gameplay.

### ParaShroom original capture and flight fragments

Directly inspected the local PE with GNU objdump: registration RVA 0x40220, Create wrapper 0x298550 -> 0x298b10, Update wrapper 0x298570, State_Init 0x299450, State_Idle 0x299330, State_FlyAway 0x2992f0, PlayerState_Shrooming 0x298cf0 (names verified from referenced strings at 0xaae428/0xaae438/0xaae498/0xc9d740). Serializer 0x2991b0 references startDir at 0xb3da68; MD5 matches the serialized field. Capture routine 0x2986d0 checks player bit, positive vy and exact air-state callback 0x1e63a0; adjusts the player hitbox top by the integer high word of vy, sets bottom=top+8, then performs an engine overlap test against Handle. On contact it selects animation 57, zeros velocity, snaps x to the mushroom and y to handle.top+absolute current player hitbox bottom; primary player receives vx +/-2 and vy +3, and mushroom caches integer offset. It assigns PlayerState_Shrooming with delay 32 and records the player bit. The core assumes confirmed overlap and a supplied new-animation hitbox bottom; actual animation scan for sprite ID 50, secondary player synchronization and related flags remain external.

The shared horizontal helper 0x298a50 adds or subtracts engine lookup*32, adjusts angle by one and clamps velocity to +/-2px/tick. PlayerState_Shrooming reduces the delay and enables collision at zero, moves vy toward 0x8000 by 0x2800 with clamp, takes right input before left, computes horizontal velocity using the mushroom facing, calls the shared external lift routine 0x298580, and derives mushroom position from player position + cached offset + velocity. The adapter supplies the side-probe and external lift interactions; the original then updates player animation and checks jump. A jump with down not held sets vy=-0x38000, requests animation 15 and the airborne state, and sets the mushroom to State_FlyAway. With down held the current vy remains. State_FlyAway calls horizontal helper, lift helper and integrates position. The portable core reconstructs those inspected fragments, not the actual Player ABI, animation processing, terrain probes, external lift geometry, secondary-player state or activation lifetime. Idle's release on external player-state changes remains to be implemented. No invented offscreen lifetime is included.

Parsed the actual local RSDK: one ParaShroom in Act 1, three in Act 2; all startDir=0. Sprite path 3K_MHZ/ParaShroom.bin has one Idle frame, two hitboxes named Solid (-32,-24,32,0) and Handle (-8,19,8,27). The optional archive test checks exact placements and sprite metadata. Native regression tests cover capture, horizontal clamps, sink approach, 32-tick gate, jump and free flight. Not yet integrated into the movement probe or production webOS engine. No executable or original assets are shipped.

### PathInverter original movement fragments

Direct local GNU objdump inspection of SonicOrigins.exe: registration RVA 0x40380, Update 0x2997c0, Create 0x2997f0 -> 0x299ad0, serializer 0x299db0, state 0x299ec0, shared path routine 0x299820. The serializer offsets 0x60 and 0x62 match aniID and dir in the actual RSDK. Create reads the sprite hitbox right/bottom into 0x80/0x84, doubles them for dimensions. State skips collision modes 1/3; it requires strict abs(dx)<56px and abs(dy)<48px (sprite bottom+32). The regular entry branch checks grounded and abs(groundVel)>=0x20000, then vx sign and the strict left/right 8px gate. Direction mask bit 1 permits above/positive vx or below/nonpositive vx; bit 2 permits the inverse. The entry sets draw direction based on rolling-state identity and side. Already tracked players and the dedicated state take separate branches. The core retains a per-player record. On first entry 0x299820 saves ground velocity, calculates signed amplitude (hitbox bottom+16)*128 with sign chosen by x/y quadrant, derives vx and vy using the two engine lookup calls (0x160 and 0x158, product arithmetic shift by 8) and clamps vx to +/-8 or +/-12 for the rolling state. On each path update relative = signed integer (origin.x-player.x)+56, phase=relative*256/112, y=origin.y+amplitude*engine_lookup_0x138(phase). The animation frame calculation uses half the supplied animation frame count, flips its progress depending on collision mode/amplitude, wraps, and on regular entry overrides it with the middle frame. Animation 15 with nonzero player field 0x1e0 skips the animation selection. At the outer trigger exit 0x29a0d2..0x29a1a2 it clears tracking, restores negative saved groundVel, negates vx, changes collision mode by 2 modulo 4, adds 128 to angle modulo 256, sets field 0x2a4 to 8, invokes the rolling/ground state and updates draw direction after that callback when grounded. The native model emits callback events rather than assuming player ABI semantics; the exact callback, trig tables, animation transition, state/direction side effects and movement-probe integration are still pending. No new collision plane flag is invented.

Fresh local RSDK parse confirms four placements in MHZ1 and seven in MHZ2 (aniID=0, dir 1/2), and 3K_MHZ/PathInverter.bin with one Horizontal frame and Trigger rectangle (-56,-16,56,16). The local archive test checks all slots and coordinates; synthetic tests exercise directional entry, phase arithmetic, velocity clamps and reversal on exit. The EXE is a development reference only, never executed or shipped; RSDK remains required. This is a standalone native research module, not a playable PathInverter yet.

### UncurlPlant segment deformation

Inspected the local PE directly with objdump: registration RVA 0x407a0, Update wrapper 0x29cda0 -> 0x29d4c0, static load 0x29cdc0, geometry 0x29ce70, serializer 0x29d3c0, stage load 0x29d3f0. Eight relative angles in the rest table at static +0xc are 0,16,64,96,112,144,160,192; prefix target at +0x4c is 0,-24,8,8,8,8,8,8; suffix at +0x2c is 0,-8,32,64,64,64,64,64. Update uses previous contact state, selects prefix for indices below previous contact count and suffix for the remainder. For nonzero speed class the target is assigned directly, otherwise the target approaches by arithmetic (desired-current)>>2. Blend increases by 32 on contact or immediately reaches 256 for class 2; without contact it decreases by 16. The displayed angles interpolate from rest by arithmetic shift >>8. Geometry accumulates the relative angles and places each segment using the two engine lookup results times 1024; x is mirrored for nonzero direction. Runtime collision at 0x29d800 iterates players and segments, stops when cumulative angle reaches 144, temporarily relocates entity to segment, calls 0x1dfab0 with static hitbox (-8,-12,8,8), and on result 1 adds 4px to player y. At a new furthest contact, speed class is 2 for abs(player field +0x18)>=12px/tick or 1 for >=4px/tick; below that the prior class in the same update is retained. The final count is furthest+1, moving by one toward it when contact persists; without contact count is zero. Entity position is restored. The portable core models this update order with engine trig and collision callbacks. It does not directly set rolling state; player-side collision effects, draw/animation and activation are external. Initial create-time pose before the first update and exact engine lookup tables are not modeled.

Parsed the actual local Sonic3ku.rsdk: 12 UncurlPlant placements in MHZ1, 11 in MHZ2, all dir=0. Sprite 3K_MHZ/UncurlPlant.bin has Idle with two identical 16x16 segment frames at (60,28), pivot (-8,-8), frame ID 32, no serialized hitboxes (the collision box is set by code). Optional original archive checks verify all placements and frame metadata. Native synthetic tests exercise eight-segment geometry, mirroring, collision cutoff, speed thresholds, progressive deformation and recovery. No executable or original assets are included; not yet integrated into the movement probe or webOS engine.

### VineTrap original attachment and retraction fragments

Inspected the supplied local PE directly: registration RVA 0x40900, Create 0x29d9f0, Update 0x29dcd0, Draw 0x29da80, serializer 0x29ddb0 references string count at 0xb94534. State_Init (0x29e310) sets the player slot to -1 and selects State_Idle (0x29e230); Idle skips player field 0x20c nonzero, tests the sprite hitbox and saves the first successful player's slot 0x196, then selects State_Attached (0x29ded0). Attached skips three player callbacks, computes scaled dx=(entity.x-player.x)*(count>>2), dy=entity.y-player.y, uses the engine angle and two lookup functions to derive movement samples abs(dx high word)*lookup*4 and *2. It calls shared collision movement 0x2d61d0 for the horizontal displacement and restores the original grounded field. Grounded speed magnitude above 2px/tick loses 0x100, and is halved if abs(horizontal sample>>8)*256 exceeds the resulting magnitude. The airborne branch can perform an additional vertical movement of abs(vertical sample) unless special field 0x1e0 or animation 17. Tip copies resulting player position and adds field 0x214 unless the player state is 0x1eba50. Animation 15, abs(integer ground speed)>6, and abs(scaled dx integer)>=count*32-32 select State_Retract (0x29e350), setting vx=0 and vy=-6px/tick. Retract integrates position, uses old tip relative to origin to set horizontal integer velocity +/-3 (preserving fraction), accelerates vertically toward origin by 0x3800, clamps on crossing and returns to Idle at exact origin. Draw divides fixed-point endpoint delta by count, emits animation 0 at the origin, animation 1 on subsequent segment positions and animation 2 at the final interpolated point. No assumed player damage or release callback. Player state identity, real movement callback, original integer overflow semantics outside observed level ranges, activation/reset bounds and engine rendering remain external.

The local RSDK scene parser confirms 3 VineTrap placements in MHZ1 and 4 in MHZ2, all count=8; the count field hash matches e2942a04780e223b215eb8b663cf5353. The original sprite header includes a Latin-1 animation name (byte f1 in Jalapeño Slice); existing strict UTF-8 decoding fails. Added explicit animation_encoding option retaining UTF-8 default for other resources. Three one-frame animations, Hitbox (-8,-8,8,8) on animation 0. Added native synthetic tests and optional owned archive assertions. The native logic is not yet attached to the movement probe or production webOS engine. No original executable or assets shipped.

### FlingRamp invisible launch trigger

Verified against the actual local PE disassembly (objdump, saved locally as flingramp.asm): registration RVA 0x31da0, Update wrapper 0x1a21b0 -> 0x1a23e0, StageLoad 0x1a2370, serializer 0x1a2340. StageLoad sets the four signed 16-bit collision bounds to (-16,-16,16,16). The strings at RVA 0xab1ac0, 0xb83a70, 0xabd2bc, 0xabd2c4 identify direction, Omni, Right, Left, respectively. It loads Editor/EditorIcons.bin; no dedicated gameplay sprite is required for this trigger. The visibility byte is set from global field 0x2230; the editor/debug draw chooses icon index 6 or 12. Update calls an engine function with 3K_SPZ1 (RVA 0xb83a68); the returned nonzero flag relaxes direction restrictions and changes the boost branch. The portable core accepts this flag explicitly; it is not guessed from character identity. At 0x1a2475 the player grounded field must equal one. In the regular branch Omni accepts direction 0 with vx>=0x40000 or direction 1 with vx<=-0x40000; Right and Left accept their respective directions and signs. The original overlap helper 0x1dff50 must return exactly 1. On success it adds +/-0x40000 to player vx, sets vy=-0x70000, clears grounded and field 0x30, requests animation 28, frame 0. No direct state callback or sound is issued by this routine. In the special branch explicit Right/Left override the boost direction; for the callback identity 0x1eba50 it subtracts player field 0x214 from y. Tests cover direction/speed combinations, grounded requirement, strict collision return, one-time grounded launch and special branch. Actual engine overlap, animation and Player ABI remain external. This is a standalone native fragment, not integrated in the viewer or webOS runtime.

Fresh local RSDK parse verified the two serialized fields filter and direction (MD5 ef72c37be9d1b9e6e5bbd6ef09448abe). All five Mushroom Hill placements have filter=255 and direction=1: Act 1 slots 490/491/492, Act 2 slots 644/645. The optional archive test checks exact positions. No EXE or original assets are committed; runtime still requires the user's RSDK.

### GymBar original hanging and swing fragments

Direct local inspection: GymBar registration RVA 0x3fb40, Update wrapper 0x28d8b0 -> 0x28d9e0, Create 0x28df40, Draw 0x28e060, serializer 0x28eaa0. Serialized type, size, aniID, noSwing strings at 0xab528c/0xab54b8/0xb643bc/0xc8c4f8 match the scene hashes. Create sets horizontal hitbox (-4*size,0,4*(size-2),8) and hang bounds x-4*size+5, x+4*size-12; vertical hitbox (0,8-4*size,0,4*size-16). Draw has one start, size-1 middle and one end frame spaced 8px from origin-4*size to origin+4*size. Update skips animation 22 and callback identities 0x1e69b0/0x28e610/0x28e8a0. Vertical precheck runs a separate top collision and field 0x50 check; these plus adjusted player overlap rectangles remain adapter inputs. The overlap helper must succeed and per-player cooldown be zero; cooldown is set to 16 on attach and decremented only on missed eligible overlap. Horizontal contact clamps x and snaps y; abs(vy)>=4 with noSwing=0 enters 0x28e610 with animation 37 and animation speed abs(vy)>>12 +256, otherwise (if field 0x2ac is zero) enters hang 0x28e410 with speed zero. Vertical contact requires abs(vx)>=4, snaps x, selects animation 38 with speed abs(vx)>>12+224, saves vx and selects 0x28e8a0. It subtracts player offset 0x214 from y for state 0x1eba50. Shared success clears vx/vy/groundVel and requests audio. Player ABI state assignments remain external. Hang requests animation 45 idle/46 moving and +/-1px collision movement within the bounds, with jump helper 0x28d900 setting vy=-5 unless field 0x2ac is nonzero, requesting animation 15 and the airborne state. Swing routines use sprite IDs 48/49/50 to select draw group bar-1/bar+1/bar; other IDs restore saved group. Horizontal swing counts entry into last frame for positive saved vy (one cycle), or frame_count/6 for nonpositive saved vy (two cycles). Release chooses animation 5 or 17 and sets vy=saved+SAR(saved,abs(saved)>>18 + abs(saved)>>20). Vertical swing counts one entry into last frame; vx=saved+SAR(saved,abs(saved)>>18), groundVel=vx+vx/4 (toward zero), animation 5 and a 6px downward movement callback. Both restore original draw group when leaving. The portable core covers these fragments; same-tick jump/automatic release interaction, real player collision, animation processing, contact exclusions, actual state callbacks and production integration remain outstanding.

Fresh local RSDK parse verified 14 GymBar placements in MHZ1 (3 vertical) and 12 in MHZ2 (2 vertical); all size=7, noSwing=0, horizontal aniID=0/1, vertical aniID=2. 3K_MHZ/GymBar.bin contains Left/Right/Up/Down, three 8x8 frames per animation, pivot (-4,-4), no serialized hitboxes. Synthetic native tests cover layout, contact, cooldown, hanging, frame counting and release arithmetic; optional original archive test checks resources and placements. No EXE or original assets committed; this is not yet a playable object in the movement probe or webOS runtime.

### HoistPulley native fragments

Direct local GNU objdump inspection of SonicOrigins.exe: registration RVA 0x3fe00, Update 0x292a30 -> 0x293f60, Create 0x293340, shared update 0x292ad0, serializer 0x293b60, PlayerState_Hangin 0x293a10. Decoded serializer strings limit, speedPull, speedMove, root[0..2], extent[0..2], teeth[0..2] at RVAs 0xb36c34 and 0xc93360..0xc933e8. Shared update iterates two handles, tests positive vy and not grounded before the engine overlap with a player box whose top is reduced by the integer vy and bottom set to top+8. Capture uses animation 33, clears velocity and ground velocity, snaps x and integer y to handle y+hitbox.top+2*abs(player animation bottom), saves collision field, clears it and sets per-handle rider mask. The final pass pins hanging players at the moved handle. Per-player animation counter increments/decrements with pulling input, clamped to 0..5*(frameCount-1), frame index counter/5. At 0x292fe3..0x2930bc the two extension fields increase/decrease by speedPull, clamp to max/zero; on upward extension before limit, tooth phase loses speedMove. At 0x2930bc..0x29319c the reference is clamped against old entity y-third extent; when neither handle is pulling and reference integer modulo sum(teeth) is zero, entity y decreases by twice speedMove, reverses that step if the third rope bound is exceeded, and clamps to initial y-limit. Otherwise the tooth phase takes reference integer+speedMove. These arithmetic fragments are modeled with separate inputs; the exact shared collision iteration, pull-flag generation, clamp rendering and tooth animation selection at 0x29319c, secondary-player restrictions, offscreen reset and engine state transitions remain external. PlayerState_Hangin gives right precedence, jumps with vy=-0x38000 unless down, sets vx +/-2 or zero, selects animation 15 and the airborne callback. Shared update clears rider bit and restores collision field when observing an external state change. No complete gameplay claim.

Fresh local RSDK parse verified eight HoistPulley placements, four per act. Limits 496/224/416/352 and 192/496/288/656 pixels; all speedPull=4, speedMove=2, roots (-50,5)/(50,5)/(0,40), extents (0,64) each and teeth 3/6/7. HoistPulley.bin has Body/Handle/Clamp/Rope with 1/2/3/3 frames and Handle hitbox (-8,34,8,42). The reader keeps the signed fixed-point vectors. Native tests cover grip tracking, extension, clamp, animation counter and jump; optional archive tests verify exact original placement data. No original executable or assets shipped. Not yet integrated with the movement probe or production engine.

### FlingSwing rotation and release fragments

Direct local objdump inspection of SonicOrigins.exe: registration RVA 0x3f880, Update 0x28b660 -> 0x28c230, Create 0x28bb30, player contact 0x28b6b0, PlayerState_Swingin 0x28bec0 (diagnostic string at 0xc85850). Serializer uses dir, From Left and From Right. Init 0x28c1e0 sets angle 128 and zero velocities. Contact uses the player animation hitbox top with bottom=top+8, extends top by -16 if signed integer vx >=4 from left or <=-4 from right. Primary fast capture starts angular speed +/-8, clears motion mode and damping; overlap alone is sufficient for ordinary capture. Sets animation 62, zero velocities, x at handle and integer y at handle top+abs(new player hitbox bottom), saves collision and draw group. On later state change restores saved fields and starts 40-update cooldown. Occupied player pin uses angle*2 rotation relative to 128 and radius from saved integer y offset. At 0x28c230 the rotating branch adds signed angular speed to angle; occupied sound crosses 160 forward or 96 backward. Empty rotation crosses 64 forward or 192 backward to begin damping with angular speed +/-5 if original magnitude >=5, divisor 3. Damping computes angle=128-lookup(phase)/(divisor+1), advances phase, increases divisor by 2 on crossing 128, settles at 128 and clears motion at divisor>=16. Frame arithmetic uses 256/frame count, shifted by half the count and mirrored for dir; handle follows two lookup calls multiplied by 4096. PlayerState_Swingin release when rotating uses abs(angular speed), lookup at angle*4 and scales 64/96 for vx/vy, reverses both for dir. Other states use vy=-0x38000 unless player field 0x2ac is set. The exact secondary-player auto-jump predicate, post-release animation-speed field, engine state and collision APIs, draw and activation/reset remain outside this standalone core. No production integration claimed.

Fresh local RSDK parse verified five FlingSwing placements in MHZ1 and two in MHZ2, all dir=0; the sprite 3K_MHZ/FlingSwing.bin has four ordered animations Rope/Handle/Pivot/Rope (32/1/1/32 frames) and handle rectangle (-8,0,8,8). The duplicate name is present in the original resource. The parser now accepts an explicit index alias, preserves original names and otherwise still rejects duplicate names. Added synthetic regression and optional owned archive test. The supplied EXE and archive remain local; no original assets or executable shipped.


### Tonba flight and segmented tail

Direct local GNU objdump inspection of the supplied SonicOrigins.exe: Tonba registration RVA 0x3f300 (name at 0xc7b540), Create 0x287ca0 -> 0x287f30, serializer 0x288450, StageLoad 0x2884d0, State_Init 0x288650, State_Move 0x2886f0, collision routine 0x287cd0 and draw 0x2880d0. The sprite and state code show a flying segmented enemy, not the woodcutting enemy. Serializer fields at 0x60..0x62 are dir, dist, speed (strings at 0xc60070/0xadc718/0xabd4e4). Zero speed defaults both dist and speed to 64 and 4 (editor path); all observed original placements have these values. Init selects phase 0 or 512 depending on dir, chooses animation 0 or 1, starts on the last body frame and immediately invokes Move. Move adds twice speed to horizontal phase and speed to vertical phase, halving vertical increment for the inclusive old phase ranges 226..286 and 738..798. Both wrap modulo 1024. Body x is origin plus engine lookup +0x138(horizontal phase+64)*3072; body y is origin plus lookup +0x108(vertical phase)*dist*64. The seven tail points use horizontal phase-25+13*i and vertical phase-103+13*i, with the same multipliers; flip flag is 2 when (tail vertical phase+256)&1023 is below 512, else 0. Body animation 0/1 switches at the same half-cycle boundary applied to the body phase. The collision routine tests body first; a successful engine defeat emits seven tail debris (first uses frame 1, the rest frame 0, field +0xf4=0x3800) then destroys the entity. If body contact fails, only segments at integer y differences <=-16 or >=16 enter the tail overlap/hurt calls. The original restores body position after tail checks. Move resets to original position and recreates the state only when both the entity and original-position range checks fail. The portable core models the inspected motion, callback gates and reset request; exact engine lookup tables, initial animator timing, player collision APIs, debris movement, multi-player ordering, actual offscreen behavior and drawing are external. No production integration claimed.

Fresh local parse of the original Sonic3ku.rsdk verified 12 placements in MHZ1 (slots 478..489) and 15 in MHZ2 (629..643), all filter=255, dir=0, dist=64, speed=4. Tonba.bin contains Down/Up/Wings/Tail (5/5/4/2 frames), with first Down hitbox (-8,-8,8,8) and first Tail hitbox (-4,-2,4,3). Native regression tests cover phase arithmetic, wrapping, slowdown boundaries, seven segment positions, animation choice, reset predicates and collision gates. Optional owned archive assertions verify all placements and sprite metadata. No EXE or original assets committed.


### TefuTefu original pursuit and mission wait fragments

Direct local GNU objdump inspection of SonicOrigins.exe: registration block at 0x3f1b0 (name pointer at 0x3f1ca to 0xc77f10), Create wrapper 0x2873c0 -> 0x2873f0, Update wrapper 0x2873b0 -> 0x287a20, serializer 0x287650, StageLoad 0x2876b0. Serialized type 9 vectors accel and speedCap at offsets 0x60 and 0x68 match strings 0xc77f1c and 0xbc4c38. Create sign-extends the high 16 bits of each accel component, leaving caps fixed-point, saves origin and sets range to 128px in both axes. Init 0x2877d0 sets visible and active=2, selects animation 0, sets State_Move 0x287920. Move gets engine entity slot 0, compares each coordinate before integrating, subtracts/adds accel and clamps the corresponding signed side to cap; equality takes the positive branch. Direction is 1 if target.x>=entity.x. Animation is processed before Update integrates velocity. StageLoad stores the first animation hitbox statically; later frames do not change this collision box. Update calls overlap and defeat functions in order; ordinary confirmed defeat destroys the entity. The mission branch (global +0x4c3510==4, flag +0x4c3538 bit 2) instead restores origin, hides the entity, sets active=1 and enters State_MissionWaitOutOfScreen 0x287830. When helper 0x3a8a60 returns false, it stores clock seconds+60*minutes, sets active=4 and enters State_MissionWaitReborn 0x2878a0. Unsigned elapsed time must be strictly greater than 20 and the helper false before visibility is restored and Init selected. Update skips movement/collision while either wait state remains active. A separate mission achievement callback under additional exact player/global conditions is not modeled. Normal active=2 reset requires both current entity and saved origin range checks false, then restores origin, hides, sets active=4 and selects Init without clearing velocity. State_Orkal at 0x2879d0 separately subtracts both accelerations with negative caps, uses vx>0 for direction, processes animation; no normal transition into that routine was established. Portable core models these fragments with external collision/visibility predicates; actual engine callbacks, player ordering, mission scoring, rendering and activation scheduling remain external. No production integration claimed.

Fresh local parse of the original Sonic3ku.rsdk verified 24 placements in MHZ1 slots 509..532 and one in MHZ2 slot 664, all filter=255, accel=(0x4000000,0x4000000) and speedCap=(0x10000,0x10000). Runtime accel is 1024 (1/64 px per tick squared), cap 1 px/tick on each axis. TefuTefu.bin contains Flying (8 frames, speed 1, loop 0, rotation 0), first frame hitbox (-8,-6,8,12). Native tests cover acceleration, equality, caps, reset, mission clock boundary and separate Orkal arithmetic. Optional original archive checks verify all placements and sprite metadata. No EXE or original assets committed.


### MoguMogu enemy, hole and throw fragments

Direct local GNU objdump inspection of SonicOrigins.exe: registration RVA 0x3eb10, Create 0x281750 -> 0x281770, Update 0x2816d0 -> 0x282bd0, serializer 0x281fc0 (type at offset 0x60), State_Init 0x282280, State_Hole 0x282110, State_Wait 0x282b30, State_Rise 0x282420, State_Throw 0x282980, State_Retreat 0x282390, projectile routines 0x282490/0x282800. Type 0 is the enemy; type 1 is the separate hole and type 2 a spawned mushroom. Init selects animation 0 and hides the enemy, shifts integer y by abs(sprite top)+abs(bottom)=32 and records burial depth. Wait decrements positive timer and returns, otherwise reads entity slot 0, selects Rise on inclusive abs(dx)<=160px and sets direction from strict target.x>entity.x. Rise subtracts one integer pixel each update, clamps to original y and clears throw flag on entry to Throw. Throw processes animation first, faces primary player until throw flag set, tests engine current-frame ID exactly 49 (not frame index), then spawns type 2, copies direction, offsets by the difference of frame pivots (animation 3 frame 0 minus spawned sprite frame), mirrors x for nonzero direction, negates spawned vx for direction zero and requests sound. Once throw flag set, last frame selects Retreat, which adds one pixel per update and clamps at origin.y+burial depth, hides, resets animation and sets timer 63. Update executes the state before integrating vx/vy. The projectile random-zero Create branch initializes vx=0x38000, vy=0x20000; its free-flight state adds 0x1c00 to vy before collision/terrain checks. The nonzero random branch, mushroom/player attachment and spring behavior, terrain response, defeat, actual frame timing and offscreen behavior are not reconstructed here. Hole calls engine solid collision, then if player fields 0x50 and 0x1e0 are nonzero and strict integer bottom penetration and inclusive horizontal edge conditions pass, repeats with top reduced by 16. The core exposes the second-pass predicate in integer pixel coordinates rather than implementing collision response. No production engine integration claimed.

Fresh local parse of the original Sonic3ku.rsdk: 22 entries in MHZ1 (slots 822..843), six in MHZ2 (923..928), paired type 0 and 1 at each coordinate, all filter 255. MoguMogu.bin animations Enemy/Hole/Shroom/ShroomOffset have 7/1/8/1 frames; first hitboxes (-8,-26,8,6), (-18,-4,18,4), (-6,-6,6,6) respectively. Native synthetic tests exercise inclusive proximity, rise/retreat, exact throw ID and one-shot flag, 63-update wait, free-flight arithmetic and hole gates. Optional owned archive tests assert placement and sprite metadata. No executable or original assets committed.


### HeyHo encounter: entrance, hover and selected chop fragments

Direct local GNU objdump inspection of SonicOrigins.exe: registration RVA 0x3fcb0 (name pointer at 0x3fcca), Create 0x28f840, serializer 0x28ff20, Update 0x292700. Serialized type byte at 0x60 and testMode 32-bit at 0x64 match the strings at 0xab528c and 0xc8fb50 and the RSDK schema. Create initializes range 128px, type 0 selects animation 0 and State_Init 0x2912f0; type 1 selects animation 36 and State_Tree 0x291d00 (no state body beyond debug label); type 2 selects animation 35 and active=2; type 3 selects animation 33, both secondary animators 34, active=2. Init enables active=2, branches to State_Test 0x291a50 for nonzero testMode, else hides and searches for a type 1 object with nonzero testMode, saves its slot and selects State_WaitStart 0x2921a0. WaitStart requires camera right edge >= scene threshold and top <= second threshold, then reveals, sets y high word to cameraY-height/2+height/16, initializes hover and requests an engine callback plus switches active TefuTefu to their State_Orkal. Descend 0x2906b0 processes animation, increases integer y one pixel and clamps to saved origin, initializes hover and switches to State_WaitHover 0x292120.

Shared hover at 0x28edb0 starts with velocity and limit 0x8000, step 0x1000, positive=1, turn count 0. Adds/subtracts step; on >=limit or <=-limit flips direction and undoes that step (not simply clamping); writes vy and increments turn byte on change. In animation 0/3 it advances twice if pre-call positive and 0<frame<=count-1, or negative and frame<=count/2. WaitHover on >=5 turns clears x fraction, sets vx=4px/tick, resets timer, requests sound and selects State_GoOffscreen 0x290990. Selected later fragments: State_Turnaround 0x291d10 advances animator then selects animation 3 and Rise 0x2918b0 on last frame; Rise moves -0.5px/tick, increments timer and at >=56 resets hover/timer and selects WaitForHead 0x291fc0. Its zero-timer branch invokes hover; nonzero branch advances animation, clears velocities, rises 2px/tick and at integer y<=cameraY+48 snaps y, sets timer 31 and selects PrepSwoop. State_ChopIn 0x290460 and State_ChopHead 0x290240 use frame IDs 49/50 respectively to increment the linked tree animation frame and chop count, Head also spawns type 3. Last frame selects animation 24/9 respectively and ChopOut/Turnaround. ChopOut 0x290540 uses hover and animator, then clears velocities and sets vy=2 on last frame before selecting the next lowering state. The portable core exposes these fragments and callback requests, not a connected encounter; GoOffscreen, complete axe/head/log/debris physics, scene/camera restructuring, exact linked-object callbacks, damage, test state, animation advancement ordering and rendering are not implemented. No original assets or executable committed.

Fresh local RSDK parse verified three HeyHo entries in MHZ1, slots 880/881/882 (type 0,1,1; testMode 0,0,1), and one tree entry in MHZ2 slot 988 (type 1, testMode 1). HeyHo.bin contains 38 animations and 351 frames, including separate paired front/back flame animations, head, log, tree and debris; original first body hitbox (-18,-20,18,20). Optional archive assertions validate exact placements and animation metadata. Synthetic native tests cover entrance thresholds, hover reversals, descent, 56-update rise, selected animation gates and type setup. Not yet wired to the movement probe or production runtime.


### HeyHo later encounter: log, head landing and lowering fragments

Re-inspected the local SonicOrigins.exe, PE image base 0x140000000, using GNU objdump. State_Log RVA 0x2914e0 increments entity rotation (+0x30) by 32, adds the per-entity gravity (+0x34) to vy and only queries terrain when vy>0. A successful terrain callback negates vy without damping and requests impact FX using the current sprite frame; impact audio is conditional on byte +0x5e. The subsequent range check can destroy the entity. Type 2 Create halves the initial 128px range to 64px; the original Update integrates velocities after the state unless +0xe8 blocks integration (0x2927b8..0x2927d9). The model leaves gravity as a spawn-supplied value, permits terrain callbacks to adjust position and exposes the impact and destroy events.

State_Head RVA 0x290da0 advances the animator first and checks a special parent state before normal phase dispatch. The first two falling phases at 0x290f60..0x2910b4 add 0x1c00 to vy, skip terrain while vy<0 (zero does query), and on the first terrain hit halve vx toward zero, negate arithmetic half of nonnegative vy, increment phase and request impact FX. The second terrain hit clears the velocity pair, timer +0xf4 and field +0xec and increments phase. The portable fragment stops at phase 2; later phases 2..6, special parent-state debris and spawn geometry are not claimed complete.

State_MoveDown RVA 0x291650 uses saved origin y plus signed chop count times 32px. For count<4, reaching the target snaps y, resets hover, requests animation 21 and selects ChopIn without explicitly clearing vy. For count>=4 it subtracts 16 from the integer target, snaps at that height, zeros vy and timer, resets hover, and selects animation 30 / ChopHead if the mode byte equals 4, otherwise animation 27 / ChopStuck. State_ChopStuck RVA 0x2905b0 calls hover only when timer is zero, advances the animator, and on frame ID 50 snaps to origin+32*count-16, clears vy and sets timer 1. Frame ID 51 clears both velocities, sets vx using the global scalar times the original single-precision constant -819.20001220703125 (read at RVA 0xc8fd40), sets vy=-4px/tick, field +0xec=1 and selects Unstuck. The scalar is an explicit adapter input, not a guessed camera width. Native tests cover zero/positive terrain gates, log bounce, range removal, head two-hit sequence, exact lowering thresholds, mission branch and stuck frame IDs. No original assets or executable committed. Full head behavior, log spawning/impact rendering, later Unstuck and camera/scene callbacks and real integration are still pending.


### HeyHo head return and destruction timing

Fresh direct GNU objdump inspection of local SonicOrigins.exe (PE base 0x140000000), State_Head RVA 0x290da0, phase dispatch 0x2910b5..0x2912d8. Phases 2, 3 and 4 each increment timer to >=32 then reset it and advance phase. Phase 3 subtracts 2 from integer y on every update; phase 4 assigns head draw group to parent group +1 when it finishes. Phase 5 at 0x291200..0x291279 clears vy, subtracts 1 from integer y, enters phase 6, computes vx as signed (parent.x with integer word reduced by 6 minus head.x)/97 (verified magic multiplier 0x151d07eb and shift 3), sets vy=-3px/tick and requests audio. Phase 6 adds 0x1000 to vy; negative vy returns immediately. Otherwise target y is parent.y-5px with its integer word increased by signed sprite frame field +0xa divided by 2 toward zero. The exact semantic name of that frame field remains an adapter input. On projected y>=target y, caps animator frame at count/2+1, snaps y and clears vy. If vx<0 OR x>=parent.x-10px, snaps x, clears both velocities, hides the head, selects the shared state at 0x290740, requests parent animation 0 with current frame, increments parent timer and requests audio. Field +0xec is then set to 1 even on the attachment path. The earlier parent-state comparison at 0x290def takes precedence and requests head debris and hiding when parent already uses 0x290740. This module models normal return phases, adapter events and the debris frame selection; the shared state callback and parent lookup remain external. It does not claim a connected boss runtime.

The shared routine 0x290740 advances the body animator only for animations 6/9, increments timer, on exactly 64 hides and requests debris using animation 37 and invokes the impact callback. For body animations 3/9 it discards debris frame ID 53; the separate head debris path retains only ID 53, with gravity field 0x3800. At timer >=184 the body invokes scene callbacks, conditionally changes global state and destroys itself; nonzero object type reaching this routine is destroyed directly. The portable ending model exposes the timing and predicates, not the actual global/camera callbacks, debris allocation or velocities. Native tests verify exact 32-tick transitions, signed division, frame clamp, attachment conditions and 64/184-tick ending gates. No original executable or assets committed.


### HeyHo flight and camera handoff fragments

Direct local GNU objdump inspection of SonicOrigins.exe (PE base 0x140000000): the diagnostic strings in the image identify State_PrepSwoop 0x2917d0, State_Swoop 0x291950, State_GoOffscreen 0x290990, State_GoToTree 0x290be0, State_WaitForCamera 0x291f20 and State_WaitForWrap 0x2920a0. PrepSwoop increments timer and at exactly 32 resets the shared hover fields with direction flag zero; for timer>32 it calls the hover helper and waits for more than three reversals. It then clears timer/velocities, sets vx to the supplied engine scalar times the original float -819.20001220703125, vy=7px/tick, switches to Swoop and requests audio. Swoop processes animation, subtracts 0x4800 from vy with lower limit -7px/tick, and when projected y<=screenY-128 clears both velocities. It checks the old timer before increment (>=16); then repositions to (screenX+48, screenY-80), sets both velocities to 4px/tick, invokes scene setup 0x28f6d0, enters GoOffscreen and requests audio. No implicit timer reset at that transition.

GoOffscreen vertical fragment 0x290a16..0x290b0a clamps projected y to saved origin, or for positive vy reduces it by 0x1000 and requests animation 12 when integer vy<=1 and current animation!=15. After that, with direction byte zero and y strictly greater than origin-16px, nine qualifying updates clear timer/vy, snap y, request callbacks for players with field +0x1a0==2, set field +0xf8=1 and select GoToTree. The original additionally aligns integer x via signed remainder 3 using integer vx as divisor; that alignment and the preceding animator and hover branches are explicitly not modeled in this fragment.

GoToTree calls the animator/hover branch before fetching the primary player's vx. When direction is zero it increments timer and sets integration block from timer>=2*(integer own vx+2*integer player vx); other direction clears timer/block. If projected x>=tree.x-64px, it subtracts 0x2000 from vx unless blocked, requests animation 12 when current animation is 0, and when vx<=0 clears x fraction, resets hover only for animation 15/18/24, and selects WaitForCamera. Adapter must supply the actual current animation after any animation callback; the standalone model emits the request (the affected animation 0/12 does not change the reset predicate). WaitForCamera invokes hover, checks screenX+screenWidth>=required right edge, clears field +0x100, selects WaitForWrap, registers this entity slot and resets the previous linked tree animator frame to zero. The portable model emits the transition requests; the actual slot storage, field +0x100 and previous tree lookup are not implemented. WaitForWrap invokes hover and waits until registered slot is zero, then clears field +0xf8, requests animation 21 and selects ChopIn. Synthetic tests cover exact gates, signed acceleration, projected coordinates, reset and callback requests. Actual camera wrapping, scene setup, animation processing, x-alignment and all production integration remain outstanding. No original executable or assets committed.


### Kekko original inhale, exhale and wind fragments

Direct local GNU objdump inspection of SonicOrigins.exe (PE base 0x140000000): registration name reference RVA 0x3e87a, Create 0x27f590 -> 0x27f880, static table initializer 0x27f610, serializer 0x27fd10 (dir byte +0x60 and parameter int +0x64), StageLoad 0x27fd70, Init 0x2804b0, Idle 0x280320, Inhale 0x280400, Exhale 0x27fed0 and Update 0x280630. Create saves origin, selects animation 0 and range 128px; Init activates and selects Idle. Idle checks primary player's integer y within inclusive +/-72px, and fixed x from -128px to static idle hitbox right for dir=0, or static left to +128px for dir=1. Inhale processes animation and on last frame selects animation 2, clears counter and plays Mist.wav. Exhale processes animation; last frame selects Idle and animation 0, and otherwise only frames strictly below count-3 execute wind/particle branches. Counter increments even on last frame. Every seventh update reads engine random, chooses one of eight offset pairs from the four static patterns, and skips the remainder of that update if the chosen y offset is zero (including player wind). On other updates the player wind pass still runs. Particle position mirrors x by direction; integer vx is signed 6..9, rotation increment +/-32, vy table {-384,-512,-640,-768}*256 indexed by signed vx low two bits. The model emits the scheduled particle request and separate wind gate; adapter must suppress wind on a due particle with zero offset. Leaf variant selection, spawned entity state, terrain and particle lifetime are external.

Player pass excludes animation IDs satisfying ((id-4)&0xffef)==0 and a specific state callback, checks current animation hitbox side (not static idle hitbox), then strict integer absolute dx<256 and dy<64. Signed displacement is (floor(abs(dx)/16)&15)-16 for dir zero, or its negation for dir one; vertical displacement is player field +0x50 times 4 pixels. The original passes this vector through movement helper 0x2d61d0 with real player hitboxes and flags; this is a displacement request, not direct velocity or damage. Body collision uses the static idle hitbox and engine defeat callbacks; ordinary defeat destroys, mission flag bit 2 can hide and restore origin. WaitOut 0x2804e0 and WaitReborn 0x280550 use engine visibility predicate and strict unsigned elapsed >20 seconds before calling Create; active=2 normal reset requires both range predicates false. The portable core covers these transitions and requests, not mission scoring, actual sound state, animator processing, player ABI, rendering or runtime integration.

Fresh local parse of the original Sonic3ku.rsdk verified zero Kekko placements in MHZ1 and 13 in MHZ2 slots 947..959, all filter 255, two right-facing, parameters 0..3. Sprite Kekko.bin has Idle/Inhale/Exhale/Vane (1/5/11/1 frames), idle hitbox (-8,-10,8,10). Native synthetic tests cover directional gates, animation boundaries, static particle tables, wind distance/mask tests and reset. Optional original archive checks assert exact placements and sprite metadata. No EXE or original assets committed.


### JetMobile original flight and departure fragments (MHZ2)

Direct local objdump inspection of SonicOrigins.exe (PE base 0x140000000): registration at RVA 0x3ff60, name reference 0x3ff8a -> 0xc93428, Create 0x2947f0, Update wrapper 0x294070, serializer 0x2952e0, StageLoad 0x295380. Serialized type and subtype signed bytes (+0x60/+0x61), zdepth int (+0x38) and fixed point offset vector (+0x64) match names read at RVAs 0xab528c/0xb60140/0xc96a40/0xb0fae4. Shared hover helper 0x2940b0 adds or subtracts step 0x1000 to current velocity, flips direction and undoes the step on reaching +/-0xc000, increments a byte on reversal and writes vy. These are the defaults verified at retreat reset 0x296e22.

State_WaitBegin 0x297030 calls hover, checks signed integer x strictly greater than screenX+width/2+screenExtra and selects Begin with vx=2. Begin 0x296010 calls hover, subtracts 2 from integer x (retaining fraction) and when x<=screenRight+64 selects Left and vx=1. Left 0x296c80 adds subtype-1 plus an extra one if global +0x30<=0 and mode byte +4==4. It selects Right and vx=2 at x<=screenRight-32. Right 0x296e60 adds subtype plus the same conditional increment and selects Left/vx=1 at x>=screenRight+64. All four finish with the shared damage helper 0x294150; actual damage logic and update/integration order are not modeled here. The names Left/Right are original debug strings, not inferred directions. The engine autoscroll, screen fields and player callbacks remain external. Retreat 0x296d20 calls hover, conditionally stops audio if field +0x5e is zero, checks range and if out of range requests player callbacks, clears motion/timer/f4, restores origin+offset, resets hover fields and selects WaitBegin.

Additional departure fragment at 0x296860 starts timer 63 when global +0x18>0 and timer zero, decrements on that same update, sets field +0x4c=1 and at zero sets timer 38, requests sound and linked callback with argument 9, selects State_Rise 0x296f00. Rise subtracts 2 from integer y each update; timer zero sets 64, resets hover and selects 0x296f80. That state invokes hover and at timer zero sets vx=4, divides both range components by 8 toward zero, selects Retreat and requests sound. Portable core keeps these pieces separate, with explicit inputs rather than assuming scene/engine semantics. Actual propeller/dish/beam animation, damage, autoscroll, destruction, connected state dispatch and production integration are not implemented.

Direct local parse of the original Sonic3ku.rsdk confirmed 0 placements in MHZ1 and 30 in MHZ2 (slots 996,997,1008..1035; type counts 1/1/27/1). This is an Act 2 encounter, not Act 1. JetMobile.bin has 34 frames in nine animations: Body/Backing/Dish/Pulse/Coil/Beam/BG/Debris/Propellers (3/2/1/5/6/4/4/6/3). First body hitbox (12,-54,36,-28). Added optional owned archive checks and synthetic tests of hover, signed integer movement, boundary gates, reset and departure timers. No executable or original assets committed.


### JetMobile damage, beam collision and defeat gates

Direct GNU objdump inspection of the local SonicOrigins.exe (PE base 0x140000000) confirms Create at 0x294854 initializes signed health word +0xe8=8 and cooldown dword +0xec=0. Update 0x297a90 dispatches the state first, then when word +0x3e is nonzero integrates velocity and invokes the collision helper 0x2944a0. That helper returns immediately if field +0x4c is zero. For visible (+0x5d) type 0 it decrements positive cooldown before checking health and iterating players. For each player with cooldown<=0 it checks current hitboxes from animator +0x80 then +0xa0 via 0x1dffe0, short-circuiting on success. A body overlap must pass a separate attack callback 0x1dad10; failure does not fall through to beam collision. A confirmed attack adds the scene-supplied field +0x220 to player vx, decrements health and sets cooldown=32. Nonzero global +0x4c354c forces health zero; nonzero entity field +0xf4 then restores health to 1 if it would otherwise be nonpositive. Sound is requested on a confirmed hit. At nonpositive health the scene field +0x3c is cleared and optional feedback calls occur if supported. When neither body box overlaps, signed word +0x1a (integer high word of vx, not animation index) must be >=2 before checking animator +0xc0 using the separate overlap function 0x1dff50 and invoking 0x1dd960 on contact. Runtime type 4 uses the linked parent's +0x1a>=2 and its own beam hitbox, independent of body cooldown. Its follow state 0x295f90 copies parent position and group-1; destroys when parent state equals 0x296090, parent field +0x50 nonzero and its own word +0xf0==63.

The separate helper 0x294150, called from the flight states before Update decrements cooldown, triggers only if health<=0 and cooldown==1. It iterates type 2 objects with signed depth +0x28 strictly between zero and global +0x38. Enabled objects restore x from +0x64 and emit debris using their stored animation/frame/group, with gravity 0x3800 and incrementing spawn ordinal. All eligible objects have +0x5d cleared. It calls player callbacks, sets global +0x30=1, sets linked entity animation 11 with resource selected from table offset 6 or 8 (mode 4), changes linked state, clears boss vx and field +0x50, sets word +0x1a to 1, assigns state 0x296090 and invokes it immediately. Scene field +0x3c is then cleared and the player score callback is called with 1000. Portable fragments preserve ordering and expose events; real callbacks, debris allocation, player ABI, subsequent terrain-dependent escape, energy animation and autoscroll are not implemented. Synthetic tests verify hitbox short circuit, cooldown edges, final hit overrides, linked beam gate, debris depth and follow behavior. No EXE or original assets committed.


### JetMobile ending and separate dish destruction fragments

Fresh local GNU objdump inspection of SonicOrigins.exe (PE base 0x140000000), routine RVA 0x296090. Nonzero type invokes destruction directly. Type 0 fetches linked slot +0x110; while +0x50==0 it calls hover, adds signed subtype plus conditional mission increment to the integer high word of x, then adds vx. Saves that x, advances animator +0xa0 and invokes engine terrain query +0x430 with current frame signed field +4 shifted to fixed point. On success it sets body draw group from scene +0x25f and linked group one below, sets +0x50=1, clears both velocities and timer +0xf0, sets byte +0x115=1 and invokes callbacks/audio and adjusts group of scene objects whose byte +0x84 is 2 or 7. Restores saved x after the terrain test (y may be changed by terrain). At 0x296276..0x2962ce, it computes linked position from body position, mirrored stored offsets +0xf8/+0xfc (x negated for direction 1/3, y for 2/3) and velocity, then copies direction. When grounded phase starts with timer zero it requests linked animation 12 using resource table offset 6/8 depending on mode. Timer increments on the same update as landing; at >=64 it clears linked velocities, sets linked vy=-2px/tick and state 0x2951e0, requests body animation 7, emits debris in descending animator-frame order with gravity 0x3800 and spawn argument frame+2, invokes effect and optional scene callbacks and destroys the body. Core exposes these events; actual terrain query arguments, draw group updates, linked direction copy, animation system, debris allocation, callbacks and production integration remain external. Frame count must be supplied from animation 7 after selection.

The separate routine at 0x296490 advances the three animators +0x80/+0xa0/+0xc0; if signed timer +0xf0<=0, calls engine random(0,16), adds 8 to its returned value, stores timer and requests audio; otherwise decrements it. It selects animation 2 for temporary hitbox retrieval, iterates players and requires both overlap and attack callbacks. On first success at 0x29661b it spawns debris from animations 4 and 2, both frame zero, gravity 0x3800, field +0x110 values 2 and 64, spawn helper arguments 4 and 2, shared state 0x294c10, and requests effect callbacks. If scene object pointer is available it copies its y to static +0x10 and sets static +0x18=16. Finally invokes audio/effect and destroys the original. This is a separate attackable object routine; no assumption about global scroll semantics is made. Portable model supplies random and confirmed attack as inputs, emits requests rather than implementing effects. Tests cover terrain mutation and restoration, same-update timer, mirrored offsets, 64-update release, descending debris arguments and randomized dish sound timer. No original assets or executable committed. Autoscroll and actual energy rendering remain outstanding.


### JetMobile State_AutoScroll: activation, player bounds and release

Direct inspection of local SonicOrigins.exe using GNU objdump confirms the diagnostic string State_AutoScroll at RVA 0xc96aa0 and state routine 0x2955a0. Inactive field +0x38 remains zero until signed integer entity x<=screenX+screenWidth/2. Activation sets +0x38=1, replaces x high word with that midpoint (preserving fraction), sets scene +0x220 to signed subtype*65536 plus 65536 when mode byte +4==4. It searches type 2/subtype 0 markers with signed offset high word matching static +0x38; stores a slot and marker coordinate differences in static +0x24..0x2c. Static +0x50=origin.x+offset.x and +0x54=offset.y; a resource lookup for Pillar (string RVA 0xc96ab4) follows. The portable core emits marker/resource requests rather than implementing them.

At 0x29579f..0x29582e every active update adds subtype plus one only if static +0x30<=0 and mode 4, to x high word. In that phase, if integer x>=linked marker integer x minus screen field +0x96010 plus 32, the engine stores the current entity slot at static +0x1c. Subsequent player loop is entered through an entity with field +0x1a0==5. At 0x29592d..0x2959f1, for phase<4 each player's left bound becomes integer scroll x minus half screen width; for phase<3 right bound is x plus half width. Scene arrays +0x190 and (phase==0 only) +0x1a0 are (left+24)*65536 and (right-16)*65536. For player x strictly beyond scroll x+(2-slot)*16 pixels, player field +0x34 is capped at player +0x220, and a negative displacement to that edge is passed to the existing collision movement helper 0x2d61d0, not directly applied to position. After that callback, in phases 1/2 if the right bound is at least the integer y-independent controller coordinate at +0xa minus 32 plus signed field +0x19e, the bound is set to that limit and phase becomes 3. Here +0xa is the integer high word of x; the adapter supplies that controller x (not necessarily the current player). The subsequent phase 3 gate at 0x295b60..0x295bc7 checks scroll x>=screenX+screenWidth+96, clears x fraction, sets subtype zero, phase 4 and scene +0x220 zero. Core exposes these verified arithmetic fragments, not the entire player iteration, marker association, camera callbacks, phase-4 handling, energy animation or production engine integration. Native regression tests cover start equality, fixed-point fractions, conditional increment, player bounds, strict edge and final release. Original EXE and RSDK remain local; no assets committed.


### JetMobile special fall, background contacts and energy draw gates

Direct local GNU objdump inspection of SonicOrigins.exe (PE base 0x140000000) confirms EggMobileState_SpecialFall at RVA 0x2951e0 (diagnostic string 0xc96ae0). Integrates both coordinates from current velocity, then adds 0x3800 to vy. When old signed integer vy is <2 and new integer vy is >=2, iterates the scene object class and destroys entries with byte +0x84==7. When integer y>=screenY+screenHeight+32, static +0x30 is set to 5 and the entity destroyed. Both events can occur on one update. The portable core emits these requests and tests the strict crossing and inclusive bottom boundary.

State_BG at 0x295e80 (string 0xc96a90) only runs its contact loop for nonzero +0x50 and byte +0x5d exactly 1. Saves the position pair, replaces x with +0x64, iterates players using animator +0x80 current hitbox and overlap helper 0x1dff50. On overlap calls 0x1de910, then continues the iteration. Finally restores both saved coordinates. Core uses a temporary collision position and supplied callbacks; actual hitbox lookup and player response remain external.

Draw routine 0x294c30 obtains parent slot +0x10c. If either entity cooldown low bit is set, copies palette entries 224..239 bank 2 into bank 0 before drawing (restoration follows draw). Type 0 draws animators +0x80 and +0xa0; +0xc0 only when signed own vx high word>=2 and scene +0x14c bit 0 is clear. Type 4 draws +0x80, then +0xc0 only when parent's signed vx high word>=2 and the scene bit is set. Type 2 draws +0x80 at stored x and current y; type 3 draws +0x80 at current position. Type 1 at 0x294d6a draws a temporary animation 2 frame 1, +0xc0, then three copies of +0xa0, starting at current position and adding the stored +0x64/+0x68 offsets after each draw; each next frame index is increased by frameCount/2 and wraps by subtracting frameCount when greater than frameCount-1. Restores direction byte and draws +0x80 last. The model exposes the simple branch orders and coil positions/frames, not actual sprite rendering or palette operations. The caller must implement the full type 1 draw sequence in that order. Also confirmed Update pre-state bounds copy 0x297aa3..0x297b62: when type 0 and static +0x30==0, for each eligible player slot scene +0x190 is left bound *65536, +0x1a0 is (right bound-14)*65536. Native tests cover special fall timing, temporary background contact position, energy draw predicates, coil wrapping and pre-state bounds. No original executable or assets committed. Complete engine integration and actual energy animation processing remain pending.


### S3K_MHZ2Outro: initial flight and player approach fragments

Direct local GNU objdump inspection of SonicOrigins.exe: registration RVA 0x42130 (name 0xcbcb30), Create 0x2b3c40, Serialize 0x2b4480, Update 0x2b4ef0. Serializer field names verified at RVAs 0xb64648, 0xcc0140, 0xcc0150, 0xcc0160, 0xcc0170: targetLayer.id, frontSize, propCount, propSpacing (unsigned 16-bit each), playerTarget (vector). Direct local RSDK parse verified exactly one instance, MHZ2 slot 1039 at (17196,692), filter 255, values 7/16/8/256, target (1633px,0). MHZ1 has zero entries. Create on normal global condition sets layer 7, reads its dimensions, caches tiles row-major and selects state 0x2b4640. That state initializes player callbacks, saves origin, sets vx=1px/update, vy=0, fields +0xb4=0x2800 and +0xb8=0x80, selects state 0x2b47f0. Update calls state then integrates x/y. At 0x2b482b vx increases by 0xc0 and caps at 3px/update. At 0x2b4858..0x2b4965, before first spawn, computes signed word edge from (frontSize-layerWidth)*8 minus current animator frame field +8 plus integer x and (propCount-1)*signed propSpacing if count>1. When >=screenX+screen field +0x96010, spawns an entity at (screenX-32,screenY+64), clears its velocity then sets vx=3, requests callbacks and sets own field +0x38=1. Model emits request rather than guessing child type semantics. At 0x2b4ac9 phase-zero player approach uses origin.x+playerTarget.x-24px*player index, clamps at inclusive crossing, sets player phase 1, clears timer/vx/ground speed and requests player callbacks. At 0x2b4b2d phase one increments timer, on >=1 chooses a prop offset from the same base as spawn gate, advancing by propSpacing until player.x<=outro.x+offset, then subtracting one spacing, or exhausting count; subtracts 64px*player index, sets phase 2 and clears timer. At 0x2b4c1a ground branch uses outro.x-16px+target offset, with separate companion offset logic preceding it. Portable fragments cover these arithmetic and timing rules only; tile cache, hover, player ABI, later airborne/attachment states, audio, rendering and actual Flying Battery scene switch remain unimplemented. No original executable or assets committed.


### MHZ2 outro player attachment and final ascent

Direct local GNU objdump inspection of SonicOrigins.exe, PE base 0x140000000, at RVAs 0x2b4bd8..0x2b4edd. In player phase 2 with nonzero +0x50 the companion branch (+0x20c nonzero) reads primary player +0x310, subtracts 64px per index +0x196 and stores its target. When player x<=outro.x-16px+target, it calls 0x1e4250 with 1, clears both velocities and ground speed, sets input fields +0x2b8/+0x2bc, calls 0x1ddbb0 and writes +0x2b4/+0x2b8=1. Model emits the jump request; the actual callbacks remain external.

In airborne phase 2, if +0x1a8 !=2, callback +0xf0 must differ from 0x2b4430 and vy must be nonnegative. It adds player vx to x, adds signed remainder of integer x divided by integer outro vx to x high word, retaining fraction. It registers callback 0x1e31d0 at +0x120, clears velocities, enters phase 3, stores negative target offset and outro.y-player.y, sets callback +0xf0 to 0x2b4430, sets global byte +0xa=2 and requests sound. Callback 0x2b4430 sets direction byte +0x56=1 and selects player animation 50. The model exposes requests and defensively rejects zero divisor (not an original branch). If +0x1a8==2, callback 0x1e80b0 instead sets input +0x2b8 from signed scene field +0x14c modulo 8; other callbacks with vy>=-1px set input 1 and global phase 2 only for the primary player. Phase 3 and beyond at 0x2b4d8f follow the moving outro via saved offsets. Animation 50 additionally subtracts signed frame field +4 and adds +8 to integer x, adds half outro vx toward zero, and clears both coordinate fractions. The portable follow method targets phase 3, the verified entry phase; other unexpected phase values are not modeled.

At 0x2b4e45 global phase<2 clears outro timer +0xb0 and calls hover helper 0x3a8a20. Otherwise it subtracts +0xb8 (initial 0x80) from vy, clamps at -fieldB4-fieldB4/2 (initial -0x3c00), increments timer, and only when its OLD value equals 64 calls 0x1fcde0(10,0), requests audio stop and calls 0x1d4e30 with a float argument. Inspection of 0x1fcde0 confirms that it configures entity slot 12 with callbacks and parameters 10/0; the downstream scene loader and exact destination mapping have not been independently established. The model emits transition, audio and fade requests without claiming a completed Flying Battery scene switch. Native tests cover companion target, inclusive jump gate, signed remainder, attachment state, frame correction, alternate airborne states, ascent clamp and exact 65th-update callback. No executable or original assets committed.


### Flying Battery initial geometry and Mine fuse

Direct local parsing of Sonic3ku.rsdk confirmed 3K_FBZ Scene1 and Scene2; FG Low/High dimensions 784x192 and 984x216 tiles respectively, original indexed 16x16384 tile atlas. Both have BG In/BG Out and Move; Outside Mask and Act 2 End Clouds/New Layer 7 also exist. HydroStage now admits these two scenes for geometry/resource inspection only; its generic layer draw order is not a reconstruction of FBZ masking or scene setup. Added named object hashes for subsequent analysis. Original Mine placements: 32 in Act 1, 28 in Act 2; all filter=255 and no other fields. Original Mine.bin contains Idle, two frames, animation speed/loop/rotation zero, no embedded hitbox. The hitbox instead comes from EXE StageLoad.

Direct GNU objdump inspection of local SonicOrigins.exe, PE base 0x140000000: Mine registration RVA 0x2b660 (name reference at 0x2b68a to 0xb0fea8), Update wrapper 0x13d800 -> 0x13dad0, Create 0x13d830, StageLoad 0x13da20. Resource string at 0xb0feb0 is 3K_FBZ/Mine.bin. Create selects active=4, visible=1, scene draw group +0x25e and range 64px each axis unless scene field +0x2c==1. StageLoad sets static hitbox (-12,-6,12,0) at +6 and loads Stage/Explosion2.wav. When timer +0x60<=0, player touch via 0x1dff50 sets active=2 and timer=31. When positive, XORs field +0x70 with one and decrements timer. Only on zero executes explosion branch: first iterates a separate target class (class pointer at 0x143db3030), requiring kind field +0x70==2 and engine collision callback result 1. First success decrements target health +0x7c; at <=0 destroys target and plays its sound. Spawns explosion type 3 at mine y+3, assigns scene draw group +0x25f, requests sound and destroys mine. If no eligible target overlaps, iterates players using the original touch helper; after overlap, callback 0x0ddde0 with 0x400 and player field +0x368 determines whether to call damage helper 0x1de910 or clear player field +0x50. Then creates explosion type 1 at y-3, plays sound and destroys mine. Non-detonating updates perform separate final player overlap 0x1dffe0, requiring field +0x1a8==16 and +0x2c4>1 to set timer=1 (also possible on initial unarmed update). Core represents callback ordering, flash field, fuse, target priority and player event counts; engine class identity, actual collisions, response callbacks and rendering remain external. Original assets and EXE are not committed. Synthetic C++ and optional owned archive tests added.


### Flying Battery ElectroMagnet timing and shield pull fragments

Fresh local GNU objdump inspection of SonicOrigins.exe: registration 0x2a5e0, Create 0x133700, Serialize 0x133b20, StageLoad 0x133c10, Wait 0x134240, Active 0x133ce0, Draw 0x1337e0. Serializer strings interval/intervalOffset/duration at 0xac7d20/30/40, height/shieldRange/invisible at 0xb0c2c0/c8/d8. Create defaults zero interval to 600, sets active=4 and visibility to !invisible, range x=128px and y=height+64, builds boxes with left/right -64/+64, top 0 and bottom height or shieldRange. Wait computes signed remainder of scene timer +0x14c plus offset modulo interval, switches to Active when remainder<=duration, sets timer=duration-remainder and active=2. Active with positive timer decrements before processing object and optional shield passes (even when it becomes zero). On next call with nonpositive timer performs optional player release pass and returns to Wait/active=4. Draw while Active uses frame indices sceneTimer&3 and 4+(sceneTimer&1). Actual draw calls remain external.

Player shield fragment 0x133f79..0x134131: second box used only when its bottom differs from top (top zero, so shieldRange=0 disables this pass); overlap callback must equal 1. Player +0x1a8==4 with callback 0x1e6c50 or 0x1eaba0, or callback 0x1e69b0 alone, clears +0x1e4. Otherwise shield byte +0xe8 must equal 4; if collision mode +0x5a!=2 clears ground flag +0x50, sets +0x1e4=1. If callback !=0x1ec280, subtracts twice player +0x240 from vy only when vy>-0x68000 (no clamp after subtraction), calls ceiling terrain helper with y offset -22px. Success sets ground=1, mode=2, ground speed=-vx, rotation=128; failure requests callback 0x1e63a0 and animation 15. End pass clears +0x1e4 and ground for overlapping players whose flag equals 1. Object class passes at 0x133d17..0x133f79 are not yet modeled, except as a request. Engine ABI and collision callbacks, platform/ball motion, sounds and actual rendering remain external. Original RSDK parse verified 21 and 28 magnets in Acts 1/2, timing 600/0/300, all shieldRange=0 and invisible=false. Sprite Main contains six frames, speed 0 and no embedded hitboxes. No original executable or assets committed.


### Flying Battery MagPlatform and MagSpikeBall movement fragments

Direct GNU objdump inspection of local SonicOrigins.exe: MagPlatform registration name reference RVA 0x2b3ca, Create 0x13cc30, Serialize 0x13d100 (length at +0xf4, string 0xad23c0), Update 0x13cda0, State_Wait 0x13cbb0, State_Fall 0x13d160, State_Magnetized 0x13d230. Editor update defaults length<=0 or >224 to 224; Create shifts serialized length left 16 in normal scene mode (the portable constructor uses the editor-normalized length). Active ElectroMagnet 0x133eb4..0x133f39 iterates MagPlatform class pointer 0x143db3298; overlap result exactly 1 installs State_Magnetized and sets active=2. Magnetized adds vy to internal y +0xac, copies it temporarily to position.y, subtracts 0x3800 from vy, calls ceiling terrain helper with -4px offset and zeros vy on success. If internal y<=origin.y (+0xa4)-length, clamps internal y, requests Chain.wav if vy<-2px/tick and clears vy. Restores old display y and unconditionally selects Fall. Thus continued attraction requires renewed magnet overlap. Fall adds vy to internal y then adds 0x3800 to vy; if new vy<=0 calls ceiling helper, clears vy on hit; clamps internal y below origin-length, and at >=origin sets internal y=origin, vy=0, active=4 and Wait. Shared platform dispatcher 0x1aebe0 and ride/collision callback 0x13cee0 are outside this model; displayed position synchronization, player carrying, chain draw geometry and actual engine callback flags are not implemented. Chain draw reads (origin.y-motion.y)>>16 as a signed frame field (0x13cd20..45). The local RSDK has 7/13 platforms in Acts 1/2, lengths 208px (16 entries) or 192px (4 entries). No separate MagPlatform.bin exists at the candidate archive path; Create uses shared animation resource and animation 3 rather than an invented dedicated sprite file.

MagSpikeBall Update 0x13d4d0. ElectroMagnet active pass 0x133e2a..0x133ead sets ball direction byte +0x56=1 and active=2 on overlap result 1. Ball integrates y then either subtracts 0x3800, calls ceiling with -12px, zeros vy on hit and clears magnet flag, or adds 0x3800, checks ceiling only if new vy<=0, then floor +12px and platform collisions. The ordinary branch ORs results of floor and platform callbacks and clears vy/sets active=4 only if combined result equals 1. Platform overlap uses temporary internal position minus displacement, restores saved origin coordinate after callback. Portable model supplies this entire platform pass as one callback. Player overlap result 1 invokes damage directly if ground==1 and vy>0, otherwise only if helper 0x0ddde0 returns zero. Static hitbox (-12,-12,12,12) at StageLoad 0x13d450. RSDK verified 8/6 ball placements, no extra attributes, MagSpikeBall.bin animation SpikeBall one frame, no embedded hitbox. Native tests cover attraction pulse, limits, ceiling/floor ordering, collision-result gate and damage condition; optional archive tests verify exact original placement metadata. Engine coupling and rendering remain external. No original executable or assets committed.


### Flying Battery Propeller and PropellerShaft

Direct local GNU objdump inspection of SonicOrigins.exe (PE base 0x140000000) and original Sonic3ku.rsdk. Propeller registration 0x2b7c0, Create 0x13dee0, Update 0x13e140, Serialize 0x13e0a0 (fanEnabled +0x78), StageLoad 0x13e0d0. Create initializes range 128px, both boxes x=-104..104 and animation 0. Update advances animator, calls engine trig helper +0x158 with twice scene timer, sets lift box top to arithmetic result>>4 minus 64; sound box top=-96 and both bottoms=-8. For each player animation !=39 and !=22, fanEnabled==1 and lift overlap result exactly 1 selects animation 30 and callback 0x1e63a0, clears ground and vy, adds arithmetic (fan.y+liftTop*65536-player.y)>>4 to player y. Independent sound-box pass uses byte +0x7c slot bits, plays FBZFan.wav only when new overlap and lift succeeded; clears bit outside. Separate harmful-frame pass uses current animator hitbox; animation 39 supplies special player box (-10,-15,15,10) and engine overlap helper, other animations use 0x1dff50. On result 1 calls damage helper. Actual engine trig, animation and overlap calls remain adapter inputs; safe slot bounds for byte latch. 

PropellerShaft registration 0x2b920, Create 0x13e450, Update 0x13e6b0, LateUpdate 0x13e5c0, Serialize 0x13e680 (size +0x60). Box (-8,-size,8,size), range (64,size). Update uses bitset +0x64 and per-player countdown +0x68. Unattached animation 22 skips; otherwise nonzero countdown decrements, or overlap==1 sets bit, requests sound, clears velocity and ground speed, aligns x, clamps y using old y to [shaft.y+(9-size)px, shaft.y+(size-9)px], selects animation 39 and callback 0x15fa20, clears rotation, direction, ground and extra callbacks. Attached overlap==1 allows up/down at one pixel per update with strict y bounds +/- (size-8). Jump clears bit, sets cooldown 30, sets vx=-16px when left input==1 else +16px, vy=-1px, animation 15 and air callback 0x1e63a0, restores scene group. Losing overlap also clears bit and sets cooldown 30, requests air callback unless animation 22. LateUpdate selects scene group +0x260 or group-3 according to player field +0x140 > (field +0x36c nonzero ? 5 : 2). Core exposes the verified arithmetic and state requests; external player callbacks and flags, collision tests, real animation/rendering and scene integration remain pending. The archive has 11 propellers slots 477..487 (fanEnabled=0 on all serialized entries) and 11 shafts slots 466..476 in Act 1, none in Act 2. Propeller.bin shared resource contains Main (4 frames) and Shaft (1), Harmful hitbox first frame (-104,-8,104,0). Optional archive tests and native synthetic boundary tests added. Original files not committed.


### Flying Battery missile launchers and FlameSpring charge fragments

Fresh local GNU objdump inspection of SonicOrigins.exe: FBZMissile registration RVA 0x2aa00 (name 0xb0f980), Create 0x134760, StageLoad 0x134d40, HatchWait 0x135030, HatchOpen 0x134f20, LaunchWait 0x135370, Launched 0x135460, VerticalUp 0x135a00, VerticalDown 0x1354a0, Horizontal 0x135100. Create defaults interval=240/count=2/delay=16 if interval zero and type!=2. HatchWait starts when (sceneTimer+offset)%interval==0, sets timer=41, animation frame and loop field 3, selects HatchOpen; execution continues to the even scene timer branch that sets remaining=count and timer=0. HatchOpen predecrements timer and spawns only on negative, reloads delay, requests sound and type 3 at current position, draw group minus one, vy=-6px/update, horizontal drift from shared eight-entry cursor at RVA 0xb0f960 (fixed point values 0x10000,0xe000,0x12000,0x14000,0x10000,0xe000,0xc000,0xe000), advances cursor modulo eight. Predecrements remaining and closes only when negative (therefore count+1 launches if initialized from count), sets animation fields to 6. LaunchWait type 1 spawns type 4 on exact interval, vx=-4px when direction zero else +4px, moves launcher opposite projectile by 500000 fixed units and sets timer 62. Launched predecrements, returns to Wait at <=0, otherwise moves back by 0x2000 per update. VerticalUp integrates y then adds 0x1800 to vy, selects Down at nonnegative, integrates x only when vy>-0x1d000. VerticalDown integrates y then adds 0x1000, increments frame if phase zero and frame<5, toggles phase and integrates x only when vy<0x1d000. Horizontal integrates x. Offscreen check follows movement. Downward missile collision/explosion, Hull behavior, tile collision and engine callback wiring are not implemented here.

FlameSpring registration 0x2acc0, Create 0x1362d0, State_Main 0x136b50, State_Fireball 0x136a30. Normal Create sets vy=-10px or -16px according to force low bit, frame=2 for serialized type>2, normalizes type modulo 3. Main resets contact flag each update; platform contact result 1 and nonnegative player vy sets frame 1/timer 0 when frame 0, and contact flag for frame<=1. Frame 1 resets to 0 if no eligible contact, otherwise increments byte timer and after >=60 runs second player overlap pass. Launch preserves animation IDs 5,9,11,13 according to the original mask (excluding 7), otherwise saves 5; requests animation 17 or 16 depending on playerAni, air callback, clears ground, assigns spring vy or half if player +0x1dc nonzero, requests sound. The model exposes separate charge and launch passes, not a combined guessed overlap. Non-frame-1 branch requests sound every eight scene ticks and enters fireball spawn logic every four. Fireball integrates x, processes player overlap/damage callback and animator, destroys at last frame. Nozzle trigonometry, spawn geometry, actual animation, engine collisions and integration are pending. RSDK verified 14 missile objects in FBZ1, none FBZ2; 8/12 FlameSpring entries, exact serialized fields. Missile.bin contains Launcher/Horizonal/Vertical/Hull (7/2/6/1 frames; original spelling Horizonal), FlameSpring.bin Main/Nozzle/Flame (3/2/17 frames). No original assets or executable committed.


### Flying Battery folding platforms and twisting doors

Static GNU objdump analysis of local SonicOrigins.exe and direct original Sonic3ku.rsdk parsing. FoldingPlatform registration RVA 0x2ae20, Create 0x137100, serializer 0x137260, synchronization 0x1373d0, State_Appear 0x137320, State_Vanish 0x137380. Create defaults zero interval/duration to 480/240. Synchronization computes signed remainder of scene timer plus intervalOffset modulo interval. If phase<duration, sets active=2, timer=phase, frame=phase>>1 for phase<=8 else 4 and Appear; else if phase<duration+8 sets active=2, timer=phase-duration, frame=4-(timer>>1), Vanish; otherwise sets frame=0 without changing callback. Installs shared collision callback 0x1a7760 only for frame 4 and sets collision mode byte +0x95 to 0 for frame 4 else 4. Calls shared platform dispatcher 0x1aebe0 after this selection. Appear increments timer, increments frame on even timer if frame<4, switches to Vanish on exact duration. Vanish decrements timer, decrements frame on even timer if frame>0, switches to shared idle 0x1ab8b0 and active=4 at frame zero. Portable model separates synchronization and state execution, and rejects negative preview phase instead of emulating unsupported negative scene time. Actual shared platform collisions, rider/child updates and draw remain external. Original RSDK: 7/4 placements, interval 512 and duration 120 for all, childCount zero, varying offsets/directions. Shared Platform.bin animation Folding has five frames; frame 4 hitboxes (-16,-16,16,-8) and (-16,-16,16,16).

TwistingDoor registration 0x2be20, Create 0x140d20, serializer 0x141140, Wait 0x141440, opening 0x1413a0, open 0x141320, closing 0x1412a0, main dispatcher 0x1414d0. Create chooses signed one-pixel speed: types 0/3 vertical, direction zero negative, otherwise positive and shifts direction byte left one; types 1/2 horizontal, direction zero positive else negative. Searches matching buttonTag (+0x8c) and stores pointer, extends range to absolute button displacement+64px. Wait checks linked button field +0x74==1, requests sound and starts opening for 64 updates (type<2) or 128 (type>=2), active=2, clears velocity. Separate post-dispatcher autoOpen gate checks primary player eligibility and strict distance <64px along both axes, with signed side determined by autoOpen==1 or other nonzero; vertical door checks x side, horizontal door checks y side. This path does not request the button sound. Opening processes animator, sets velocity and advances internal position on selected axis by signed speed, predecrements timer. At zero enters open state, active=4 if close==0, otherwise timer=180. Open clears velocity and only close==1 counts down and starts closing at zero. Closing decrements frame wrapping negative to 7, subtracts speed from internal position but stores original speed in velocity field, decrements timer, returns to Wait/active=4 at zero. Draw temporarily XORs direction with 2 (vertical) or 1 (horizontal) when mirror nonzero. Core exposes these phases and position arithmetic; actual button lookup, player eligibility, shared platform collision/animation/rendering and engine integration remain external. Archive contains 4/18 doors, all autoOpen and close zero, two mirror entries in Act 2. TwistingDoor.bin includes Vertical, Horizonal, Horizonal Long, Vertical Long with 4/4/4/0 frames respectively (original spelling). No original assets or executable committed.


### Flying Battery Launcher and TetherBall transport fragments

Direct static GNU objdump inspection of local SonicOrigins.exe and independent local RSDK scene parse. Launcher registration name RVA 0xb0fe50 referenced at 0x2b26a; Create 0x13c6b0, contact callback 0x13c7e0, State_Launch 0x13ca70, State_Retract 0x13cb60, State_Wait 0x13cbb0 (state names confirmed by strings), StageLoad 0x13ca40 loads Stage/Launch.wav. Contact callback saves previous byte rider mask and clears current mask; overlap result exactly 1 sets current bit. Wait contact sets active=2, vx +/-1px based on direction, timer=12, boost=4, requests sound and Launch. Non-Retract contact sets player x to internal x +0xa8, direction, vx=0, ground speed clamped +/-6px, clears additional player fields and requests callback 0x1ea160 unless existing callback 0x1eba50. Retract contact adds shared displacement +0xb0. Lost previous contact outside Retract transfers full launcher vx to player vx and ground speed. Launch postdecrements boost, doubles vx if old boost positive, predecrements timer, integrates internal x only while timer>1. Otherwise transfers full vx to current riders and switches to Retract. From initial 1px speed this gives four doublings to 16px, ten motion updates totaling 126px, then release on update eleven. Retract moves one pixel toward origin per update, exact equality returns active=4/Wait. Shared platform dispatcher 0x1aebe0 and animation, real contact queries and extra player fields are external. Portable slot bound prevents aliasing byte rider mask.

TetherBall registration name reference 0x2bcea; Create 0x13ffe0 maps types 0/1/2/3 to direction 0/2/0/1, sets range 256px, length field chainCount*1024+512, static box +/-40px, starts at serialized angleStart and sorts bounds. Wait 0x140a40 uses temporary endpoint coordinates, overlap result 1, skips player +0x20c==1 and requires ground==0 and +0x1e0==1. Angle quadrant (angle>>8)&3 selects player angle inclusive windows 113..143, 241..271, 369..399 or outside 16..496 and source velocity vy,-vx,-vy,vx respectively. Initial angular velocity = source*8/chainCount (signed truncation). Portable model rejects zero chain count instead of dividing by zero. Swing 0x1407d0 integrates fixed angle, extracts signed integer angle, adds -0x1800 for angle 257..767 inclusive, otherwise +0x1800. Uses new velocity sign to check sorted endpoints, clamps and requests endpoint sound, selects cooldown 0x140790 (8 updates). Rider rotation=(angle>>2)+64 modulo 256; ground speed=(chainCount*angularVelocity)>>3. Actual endpoint calculation, trigonometric rider transform, release position/collision mode, jump, animation and engine callback integration remain unimplemented; core covers initial capture and angular motion only. RSDK independent parser verified 6/5 Launchers, 0/4 Cranes (distance 357, two playerType variants), 0/6 TetherBalls (four type0 angle -512..0, two type2 -256..256, all chainCount6). Crane metadata only; movement analysis remains next. No original executable or assets committed.


### Flying Battery Crane state machine

Static local disassembly of SonicOrigins.exe (PE base 0x140000000), registration 0x2a480, Create 0x132580, StageLoad 0x132cd0, player grab helper 0x1329f0, state callbacks verified by their embedded names: Init 0x132f80, Wait 0x133420, Extend 0x132e80, GrabWait 0x132ef0, RetractHolding 0x133010, TransportSpeed 0x133340, TransportSlow 0x1331e0, Drop 0x132e30, ReturnSpeed 0x133160, ReturnSlow 0x1330e0, Hold 0x132f20. StageLoad resource 3K_FBZ/Crane.bin, sounds Global/Grab.wav and Stage/Chain.wav; trigger box (-8,0,8,128), grab box (-8,0,8,16). Init active=2, startType 0 enters Wait and immediately checks trigger, nonzero moves down 64px and sets timer=-1/GrabWait. Wait trigger result exactly 1 sets timer=32/Extend. Extend calls grab and range helpers first, then predecrements timer regardless of state change; only if still Extend, moves down 2px for nonnegative timer, otherwise enters GrabWait. Grab helper requires empty rider pointer, playerType 0 with player field +0x20c !=1 or playerType 1 with nonzero field, and overlap exactly 1. PlayerType 1 visibility follows presence of nonzero player field. Grab requests sound, sets rider pointer, closed flag, animation 30, zeros player velocity/ground speed/ground/rotation, sets direction, requests callback 0x15fa20 and extra callbacks. It does not reset extension timer. RetractHolding preincrements timer, moves up 2px while timer<32, otherwise sets delay=1, timer=16, vx=0 and TransportSpeed. TransportSpeed adds 0x1000 to vx, integrates signed x, enters TransportSlow at signed displacement >= distance<<15 (half the serialized distance in fixed units). TransportSlow subtracts 0x1000 before moving, at vx<=0 requests air callback 0x1e63a0 if rider valid, animation IDs 2/3, Chain.wav, delay=30 and Drop. Rider pointer remains stored; same update still synchronizes a valid rider. During transport and retract motion the rider is positioned at crane x +/-2px and y+14px, rotation zero. Drop predecrements delay, selects ReturnSpeed at <=0, calls grab helper. ReturnSpeed subtracts 0x1000 before moving, transitions at signed displacement <= distance<<15; ReturnSlow adds 0x1000 before moving and when vx>=0 clears rider pointer, selects Wait or Extend(timer32) based on startType. For original distance 357 this gives 76 acceleration updates and 76 braking updates, 361px total travel (no invented clamp), then 30-update delay and symmetric return. Range helper 0x133580 checks current position, then origin only if current result zero; restores current position if origin result exactly 1, otherwise leaves origin, clears visible/rider/timers, restores direction, enters Hold. Hold calls Create again when range result zero. Portable core takes collision/range/eligibility inputs and models a single eligible candidate per update; original iteration over all players, paired entity creation, animator processing, draw, engine callback wiring and camera interaction remain external. Original RSDK directly checked: no Act1 placements; Act2 slots 724/725 at (2504,1176), 726/727 at (9928,2200), all direction=0, distance=357, startType=0, paired playerType 0/1. Crane.bin has 14 frames, animations Crane Open F/B, Crane Close F/B, Chain, Rail (3/3/3/3/1/1), no embedded hitboxes. Synthetic tests cover complete cycle, early grab, direction and player eligibility, range reset. Archive checks extend previous transport test with exact slots and resource schema. No original executable or assets committed.


## Player ground movement (first Player core)

Static local disassembly of SonicOrigins.exe (PE base 0x140000000); the portable core is `player_ground_logic.hpp`. Player state callbacks are found through their embedded name strings (State_Ground 0x1ea160, State_GroundFalse 0x1ea480 (loads its own name, then jumps to State_Ground), State_Air 0x1e63a0, State_Roll 0x1eba50), which agrees with the callback addresses used by the earlier object notes. State_Ground (0x1ea160) is a dispatcher: it calls the sprite rotation smoother 0x1e5530 and the ground movement 0x1dec10, then handles landing, crouch/look/slide transitions; only the two helpers and 0x1e5010 are reconstructed so far.

Entity fields used (x64 build, 960-byte Player): vx +0x18, vy +0x1c, slope angle +0x28 (0..255), drawn rotation +0x30 (0..511), ground speed +0x34, on-ground flag +0x50, flags byte +0x56 (bit0 = facing left), collision mode byte +0x5a, draw mode byte +0x151, turn timer +0x1d4, input-swap flag +0x1e4, top speed +0x220, acceleration +0x224, friction +0x228, deceleration +0x234, control lock +0x2a4, left input +0x2b0, right input +0x2b4, state callback +0xf0. Engine inputs: Sin256/Cos256 at engine API +0x158/+0x160, the scene byte at static pointer 0x144000210 +0x4c34ac (floor mode: effective angle = (floorMode<<6)+angle; mode 2 swaps left/right like +0x1e4==1) and the Zone static (0x143db5ce0) +0x220 which, when nonzero, suppresses the skid turn.

0x1dec10: effective angle byte = (floorMode<<6)+angle. Lock timer >0: decrement, return if input-swap==1, else add sin(angle)<<13>>8 to ground speed. Otherwise left role (esi) lowers speed: unless speed <= -top, positive speed brakes by deceleration (to exactly -deceleration when speed < deceleration), otherwise accelerates; braking from more than 4px/frame with collision mode == floor mode and Zone+0x220==0 clears the facing bit and sets the turn timer to 0x18; afterwards speed<=0 with turn timer<1 sets facing left. The right role mirrors this (skid sets the facing bit, speed>=0 with timer<1 clears it). No input: friction toward zero without overshoot; unless swapped, speed beyond +-0x2000 adds the slope force; then effective angle 0xc1..0xe3 or 0x1d..0x3f with |speed|<1px sets the 30-frame lock. With input and not swapped the slope force is added after acceleration, and the lock is set when only right is held at 0xc1..0xe3 with -2px<speed<2.5px or only left at 0x1d..0x3f with -0x27fff<=speed<=0x1ffff. Finally effective angle 0x40..0xc0 with |speed|<2px calls 0x1e5010. 0x1e5010 sets vx=cos(angle)*speed>>8, vy=sin(angle)*speed>>8, on-ground=0, angle=floorMode<<6 and collision mode=floorMode. 0x1e5530: draw mode 5 gives rotation=2*angle; angles 5..0xfb ease rotation toward 2*angle (0 outside angle 0x11..0xe7) by the wrap-aware difference shifted by 2 (speed<=6px) or 1; other angles use floorMode<<7.

`diff_player_ground.py` runs the three original routines in the Unicorn CPU emulator on random states, boundary cases back-solved onto every threshold and directed slope scenarios, and compares every field with the core (needs `pip install unicorn` and your local executable): 200000/200000 identical per routine, and deliberately changed constants (off-by-one thresholds, lock length, rotation mask) are all detected. The tables are the test's own, so it verifies the logic, not the engine's trig tables. Remaining Player work: State_Ground's own transitions, State_Air (0x1e63a0), State_Roll (0x1eba50), jump, spindash, sensors/collision, shields and character actions. No original executable or assets committed.


## Player air movement

Static local disassembly of SonicOrigins.exe; portable core `player_air_logic.hpp`. State_Air 0x1e63a0 copies a scene field (+0x4c34a8) to player +0x48, calls air control 0x1deb50 and, while on-ground +0x50 is zero, installs the airborne tile callback 0x1e31e0 at +0x120 and (unless animation +0x144 is 20) State_Ground as the landing state at +0x110; it then picks the falling animation by the animation id through a jump table at 0x1e6644 (animation 7 when falling from ids 0x10/0x11, 0x1c or 0x38, keeping the jump/roll animations) and on landing (+0x50 nonzero) switches +0xf0 to State_Ground and +0x120 to 0x1e31a0. Animation selection, the jump-table cases and landing are reconstructed in the next section.

0x1deb50 (air control): with -4px < vy < 4px it applies drag vx -= vx>>5. If vx > -top speed (+0x220) and left (+0x2b0) is 1, it subtracts air acceleration (+0x22c); left also sets the facing bit (cleared instead in floor mode 2) even at the speed limit. Right (+0x2b4) adds air acceleration only while vx < top speed and always clears the facing bit (sets it in floor mode 2). Unlike the ground code there is no input swap.

0x1e31e0 (airborne update): if the pointer at +0x130 is set, that entity gets +0xbc=1 and +0xb8=0x200000. vy += gravity (+0x240). Variable jump height: in floor mode 0 with vy < jump cap (+0x24c, -4px for a normal jump), or floor mode 2 with vy > -cap, while animation +0x144 is 15 (jump), jump hold +0x2bc is 0 and +0x2c0 is 1, vy is set to the cap and vx gets the same drag vx -= vx>>5. Rotation +0x30 eases upright by 4 per update after offsetting by floorMode<<7: values below 0x100 step down (<=0 becomes 0), 0x100..0x1ff step up without clamping (0x1fe becomes 0x202, the next update resets to 0), 0x200 and above become 0. With draw mode 5 in floor mode 0 the same easing runs without offset; in other floor modes the rotation is normalised to 0..0x1ff and eased toward 0x100. Collision mode +0x5a becomes the floor mode and +0x1d8 is cleared.

`diff_player_air.py` runs both routines in the Unicorn emulator (reusing the setup of `diff_player_ground.py`, which now also maps the page holding the debug state-name pointer these routines store) on random states, including values placed exactly on the top speed and on the jump cap after gravity: 100000/100000 identical per routine. Of ten deliberately changed constants and comparisons, nine are detected; the tenth (clamp `>` to `>=` before assigning the same value) does not change behaviour. Remaining: jump start, State_Roll, spindash, sensors and collision. No original executable or assets committed.

## Player State_Air

Static local disassembly of SonicOrigins.exe; portable core `player_state_air.hpp` (includes `player_air_logic.hpp`). Callback names come from the embedded debug strings each routine stores at 0x142e8c1d0: 0x1ebb40 State_Spindash, 0x1e31e0 Gravitytrue (the airborne update above), 0x1e31a0 Gravityfalse, 0x1e31d0 Gravitynull. Animation ids are the indices in 3K_Players/Sonic.bin of the local Sonic3ku.rsdk (0 Idle, 3 Look Up, 4 Crouch, 5 Walk, 7 Fall, 9 Jog, 15 Jump, 16 Spring Twirl, 17 Spring Diagonal, 18 Skid, 19 Skid Turn, 20 Spindash, 28 Spring CS, 56 Spring CS Rev). The player animator sits at +0x138 (frame +0x140, animation +0x144, speed +0x148); SetSpriteAnimation is engine API +0x388 called with sprite set +0x190, animation, animator, force 0 and a start frame.

State slots are 16 bytes: callback, timer +8, priority +0xf. The setter 0x1400ad920 replaces the callback, clears the timer and stores the new priority unless the new priority is lower than the stored one or the stored one is 0xff (returns 0 then). The runner 0x1400ad8f0 decrements a nonzero timer, then calls a non-null callback with the player. Player slots: +0xf0 state, +0x110 state entered on landing, +0x120 gravity callback, +0x2c8 jump ability.

0x1e63a0 (State_Air): copies scene +0x4c34a8 to +0x48 and runs air control. On landing (+0x50 nonzero) it sets State_Ground and Gravityfalse and returns. Otherwise it sets Gravitytrue and, unless the animation is Spindash, State_Ground as landing state. When moving away from the floor (vy>0 in floor mode 0, vy<0 in floor mode 2) Spring Twirl/Diagonal switch to the animation stored at +0x194 from frame 0, and Spring CS/CS Rev switch to Fall when on frame 0 and +0x194 is not Spring CS. Then, by the animation id as it is now (jump table 0x1e6644, ids 0..20): Idle and Walk fall keeping the frame and an animator speed of at least 0x40; Jog falls from frame 0 keeping the speed; Look Up, Crouch and Skid Turn fall keeping the frame (the engine reloads the speed); Skid counts +0x1d4 down while it is at least 1 and falls only at 0 or below; Spindash makes landing enter State_Spindash unless the landing state is already State_Ground; Jump runs the ability slot, if one is set, once vy >= jump cap (floor mode 2: vy <= -cap; other floor modes never). All other animations stay.

`diff_player_state_air.py` runs State_Air in the Unicorn emulator together with air control and the slot helpers; a stub stands in for SetSpriteAnimation (same rule on both sides: no change for the current animation unless forced) and for the ability callback, so the test compares every field and the order and arguments of the engine calls: 100000/100000 identical, and the setter alone, with random priorities, 100000/100000. Fourteen deliberately changed thresholds, cases and slot rules are all detected (the 0xff lock only by the direct setter test, as State_Air always uses priority 0). `test_player_state_air.cpp` covers the main cases synthetically. Remaining: State_Roll, State_Spindash, the abilities, sensors and collision. No original executable or assets committed.

## Player jump start

Static local disassembly of SonicOrigins.exe; portable core `player_jump_logic.hpp`. State_Ground (0x1ea160) calls 0x1ddbb0 when jump press +0x2b8 is 1 and the state is still State_Ground; afterwards it tests +0x1f0. The routine does not store a debug name.

0x1ddbb0 (jump start): clears control lock +0x2a4, on-ground +0x50 and the 64-bit field +0x78. Standing in collision mode 0 and not in State_Roll (0x1eba50) it adds the jump offset +0x214 to y (+0xc). With jump strength +0x248 and ground speed +0x34 it sets vx = (sin(angle)*strength + cos(angle)*speed) >> 8 and vy = (sin(angle)*speed - cos(angle)*strength) >> 8 (32-bit products, arithmetic shifts; Sin256/Cos256 through API +0x158/+0x160). A linked entity (+0x130) gets +0xbc=1 and +0xb8=0x200000. It sets animation 15 (Jump) from frame 0 without force, then the animator speed: 0x78 when +0x1a8 is 2 (Tails), otherwise 0x30 + |speed|*0xf0/0x60000 (signed division, 16-bit result) limited to 0xf0. The angle becomes floorMode<<6, collision mode the floor mode, +0x1d4 is cleared, +0x2c0 and +0x2c4 become 1. The jump sound (id at Player static 0x143db5958 +0x124c, API +0x4d0 with loop 0 and priority 0xff) plays unless +0x20c is nonzero while +0x5e and +0x1cc are both zero. Finally State_Air is set with priority 0 and +0x1f0 becomes 1.

`diff_player_jump.py` runs the routine with the slot setter in the Unicorn emulator; stubs stand in for Sin256/Cos256 (the test's own tables), SetSpriteAnimation and PlaySfx, and the test compares every field and the engine calls: 100000/100000 identical, including ground speeds placed on every animation speed step. Of fourteen deliberately changed constants and conditions, thirteen are detected; the fourteenth (`<` to `<=` before the 0xf0 limit) gives the same result. `test_player_jump_logic.cpp` covers flat, running, wall and rolling jumps and the sound rule. Remaining: State_Roll, State_Spindash, the abilities, sensors and collision. No original executable or assets committed.

## Player State_Ground and roll start

Static local disassembly of SonicOrigins.exe; portable core `player_state_ground.hpp`. Debug strings name 0x1e74e0 State_Crouch and 0x1eb2f0 State_LookUp. The core reaches the routines State_Ground calls through the engine (rotation 0x1e5530, ground movement 0x1dec10, jump 0x1ddbb0, roll 0x1de460 and the ground animation selection 0x1e0e00, which is not reconstructed yet), so an integration can hand its player object to the verified cores.

0x1ea160 (State_Ground): off the ground (+0x50 zero) it sets State_Air and Gravitytrue and returns. Otherwise it updates the push counter +0x1d8 from the ground speed before movement: at speed 0 left (+0x2b0 exactly 1) decrements and right (+0x2b4 exactly 1) increments it, anything else clears it; while moving it is cleared when neither direction is held or |speed| > 1px. It is also cleared when the collision mode differs from the floor mode. Then rotation smoothing, ground movement and Gravityfalse; the ground animation runs while +0x36c and +0x370 are both zero. Jump press (+0x2b8 exactly 1) calls the jump only from State_Ground and clears the 64-bit field +0x1ac if +0x1f0 stays zero. Otherwise, with the speed after movement: at |speed| >= 1px (2px in State_Crouch) holding down alone (+0x2ac exactly 1, no left/right) rolls from State_Ground and plays the roll sound (Player static +0x124e). Slower, from State_Ground and on a level surface (collision mode equal to floor mode and angle within the window 0xe1..0x1f, 0x21..0x5f, 0x61..0x9f or 0xa1..0xdf for floor modes 0..3, or +0x1e4 set with angle 0x80), up at speed 0 looks up (animation 3, forced, frame 1, State_LookUp) and down below 1px crouches (animation 4, forced, frame 1, State_Crouch); both clear +0x1ac.

0x1de460 (roll start): animation 15 from frame 0 without force, then by collision mode 0..3 it moves the position by the jump offset +0x214 toward the surface (y+, x+, y-, x-); in modes 0 and 2 a linked entity (+0x130) gets the signed offset at +0xc4. It clears the push counter and sets State_Roll.

`diff_player_state_ground.py` runs State_Ground in the Unicorn emulator with its callees replaced by logging stubs (the movement stub sets a new ground speed and the jump stub the +0x1f0 flag, so the test also checks which values are read after these calls) and the roll start with the original code: 100000/100000 identical each. Of seventeen deliberately changed conditions, fifteen are detected; the other two cannot change behaviour in the original either (the 2px State_Crouch threshold only selects between two branches that both return without effect outside State_Ground, and the crouch check |speed| < 1px repeats a condition that already holds there). `test_player_state_ground.cpp` covers the transitions synthetically. Remaining: State_Crouch, State_LookUp, the abilities, sensors and collision (State_Roll and State_Spindash: next section). No original executable or assets committed.

## Player ground animation

Static local disassembly of SonicOrigins.exe; portable core `player_ground_animation.hpp`. State_Ground calls 0x1e0e00 while +0x36c and +0x370 are zero; it calls the idle animation 0x1e1940. Animation ids are the indices in 3K_Players/Sonic.bin (1 Bored 1, 2 Bored 2, 5 Walk, 9 Jog, 11 Run, 13 Dash, 18 Skid, 19 Skid Turn, 21 Push, 25/26 Balance 1/2). Engine calls: SetSpriteAnimation (+0x388), PlaySfx (+0x4d0), CreateEntity (+0x70) and ObjectTileGrip (+0x438, entity, collision layers +0x58, mode, plane +0x59, x/y offset, tolerance). The balance mask +0x250 is cleared on every exit.

0x1e0e00: with the skid timer +0x1d4 above zero: in Skid the skid continues while the ground speed has the sign of the facing direction (bit 0 of +0x56 set: negative), otherwise Walk from frame 0 and timer 0, keeping the animator speed either way; when not in Skid Turn and in State_Ground a skid starts (Skid, timer reduced by 8 below 6px, otherwise animator speed 0x90 below 10px or 0x40; skid sound at Player static +0x1260; a dust entity of the class behind 0x143db5520 at the player position, its slot +0x60 set to 0x1c7520); otherwise at the last frame (+0x14e minus 1) the facing flips and Walk starts. The timer then decrements. With a push counter +0x1d8 outside -2..2 it is clamped to -3..3 and Push is shown. At ground speed 0 on level ground (floor mode shifted angle (floorMode<<6)+angle within 0xe1..0x1f as a byte, or +0x1e4 exactly 1), unless +0x250 is negative, five ObjectTileGrip probes (tolerance 10, mode = floor mode 0..3) at the offsets +0x254..+0x264 along the floor and +0x268 into it (floor mode 1: x=depth, y=offset; 2: y=-depth; 3: x=-depth) set bits 0..4 of +0x250, and the probed position is restored. Masks 1 and 16 show Balance 2 for Sonic or Amy (characters 1 and 8) unless +0x1f4 is 2, otherwise Balance 1; masks 2, 3, 8 and 24 show Balance 1; masks 1-3 set the facing bit and 8, 16, 24 clear it in floor mode 0 (mirrored in the others); every other mask calls the idle animation. Moving (or not level) clears the 64-bit field +0x1ac (with the idle timer +0x1b0) and picks by |speed| with thresholds raised by 2px when +0x1f4 is 2: below +0x178 Walk (from Jog only at frame 9, from Fall at the same frame, otherwise frame 0; +0x178=6px, +0x17c=7px or 10px with +0x36c, animator speed 0x14+|speed|*60/0x60000); from +0x17c Dash for Tails, and for Sonic when scene +0xc2cb4 bit 2 is set (+0x178=5.5px, +0x17c=9.5px with +0x36c, else 9.5px when scene bit 2 and scene +0x4 is 1, otherwise 6.5px); otherwise Run (speed |speed|*80/0x60000 capped at 0x200 with +0x36c, else 0x50 up to 6px+2*acceleration +0x224, 0xa0 below 7px, 0xf0; thresholds as Dash but 10px with +0x36c).

0x1e1940 (idle, by character +0x1a8): Sonic with +0x36c counts the idle timer, Idle below 240, Bored 1 after (timer reset at frame 0x29), and at exactly 720 with +0x1e8 zero and +0x1f4 not 2 Bored 2 (reset at frame 0x43); without +0x36c Bored 1 from 240 while +0x1f4 is zero, without counting further. Tails and Knuckles: Idle while counting to 240, then Bored 1; with +0x36c the timer resets at frame 0x2d (Tails) or 0x45 (Knuckles), Knuckles without it resets at the animation's last frame. Amy: Bored 2 at exactly 1087 with +0x1e8 zero, otherwise counting with Idle below 240 and Bored 1 after. Other characters: nothing.

`diff_player_ground_animation.py` runs 0x1e0e00 in the Unicorn emulator with stubs for the four engine calls; the probes return values chosen by the test and move the player, so the test also checks the position restore. It compares every field, the dust entity's slot and the order and arguments of all engine calls: 100000/100000 identical, with directed idle scenarios and speeds placed on every threshold. Of 44 deliberately changed constants, conditions and statements, 43 are detected; the other (`<=` to `<` before the 0x200 cap) gives the same value. `test_player_ground_animation.cpp` covers the main cases synthetically. No original executable or assets committed.

## Player State_Roll, roll movement and State_Spindash

Static local disassembly of SonicOrigins.exe; portable core `player_roll_spindash.hpp`. The state names come from the debug name pointer each state stores at 0x142e8c1d0 (State_Roll 0x1eba50, State_Spindash 0x1ebb40, State_TubeRoll 0x1ec680; Dust State_SpinDash 0x1c77d0; Camera State_FollowY 0x1c2560). Calls into routines covered elsewhere (rotation smoothing 0x1e5530, jump start 0x1ddbb0, roll start 0x1de460, leaving the ground 0x1e5010) go through the engine parameter.

0x1eba50 (State_Roll): rotation smoothing, roll movement 0x1deef0, then +0x2c0 is cleared. Without ground contact (+0x50 zero) State_Air and Gravitytrue are set and nothing else happens. On the ground the animator speed is 0x78 for Tails, otherwise 0x30+|speed|*0xf0/0x60000 capped at 0xf0; Gravityfalse is set and a jump press (+0x2b8 exactly 1) calls the jump start.

0x1deef0 (roll movement): the effective angle is (floorMode<<6)+angle as a byte; left and right swap when +0x1e4 is 1 or the floor mode is 2. Pressing against the direction of travel subtracts the roll deceleration +0x23c (forward below zero first, then back above zero, on the updated speed). Then the roll friction +0x238 pulls toward zero and the slope adds (sin*5<<shift)>>8 with shift 12 when the slope points along the motion and 10 against it (at speed 0 always 12); the speed is capped at ±18px. In collision mode 0 (floor) and 2 (ceiling, unless +0x1e4 is 1) the roll ends when the speed reaches zero or changes sign: speed 0, State_Ground, Idle forced from frame 0 and y moved by the jump offset +0x214 (up on the floor, down on the ceiling). In State_TubeRoll a speed within ±1px is replaced by 4px in the direction chosen by bit 1 of +0x56 instead. With the effective angle in 0x40..0xc0 and |speed| below 2px the player leaves the ground (0x1e5010).

0x1ebb40 (State_Spindash): on the first update (on ground and +0x1e0 zero) the air slot is set to State_Air; at angle 0x20 or more the state returns to State_Ground, otherwise, unless a dust entity with State_SpinDash and this player as parent already exists (entity foreach +0x18 over the dust class at 0x143db5520), one is created at the player position with animation 1, State_SpinDash and the player's draw group, and the ground speed is cleared. Later updates charge on a jump press: +0x1b4 += 2px up to 9px, the count +0x1b8 up to 12, Spindash forced from frame 0, the charge sound (Player static +0x1250) with volume 1.0, pan 0 and the pitch from the float table at Player static +0x1128 indexed by the count; without a press the charge decays by charge>>5. While down is held (+0x2ac) the state stays. On release: Jump (not forced), ProcessAnimation, camera lag 15 and Camera State_FollowY unless Zone static +0x220 is set, speed 8px (11px when +0x1f4 is 2) plus (charge>>1) with the low 15 bits cleared, negated when facing left, times 1.5 (truncated) when scene +0 is 3 and bit 3 of scene +0x4c33f0 is clear; the charge sound stops, the release sound (+0x1252) plays and the roll start runs.

`diff_player_roll_spindash.py` runs the three routines in the Unicorn emulator; logging stubs replace the callees (the roll movement stub also sets ground speed and contact, so values read afterwards are checked) and the engine calls (foreach, CreateEntity, SetSpriteAnimation, ProcessAnimation, PlaySfx, StopSfx and SetChannelAttributes with the float arguments compared bit for bit). It compares every field and the order and arguments of all engine calls: 100000/100000 identical for each routine, including back-solved speeds that land exactly on the stop and cap boundaries. Of 35 deliberately changed constants, conditions and statements, 33 are detected; the other two change the slope shift only when the sine is 0, where the slope force is 0 either way. `test_player_roll_spindash.cpp` covers the main cases synthetically. Remaining: the abilities, sensors and collision (State_Crouch and State_LookUp: next section). No original executable or assets committed.

## Player State_TubeRoll and State_TubeAirRoll

Static local disassembly of SonicOrigins.exe; portable core `player_tube_roll.hpp`. A cork floor's tube roll (0x23e8f0) and the tube objects put a player into State_TubeRoll (0x1ec680) or State_TubeAirRoll (0x1ec590): rolling without a jump.

- **State_TubeRoll** (0x1ec680): rotation smoothing (0x1e5530), the roll movement (0x1deef0, which keeps a tube roll going one way, see above) with left and right (+0x2b0, +0x2b4) hidden while the control lock +0x2a4 counts down (then restored), +0x2c0 cleared. Off the ground State_TubeAirRoll and Gravitytrue (0x1e31e0) called at once; on it the animation speed as State_Roll, the linked camera's +0xbc and +0x2c4 cleared. No jump.
- **State_TubeAirRoll** (0x1ec590): the same with air control (0x1deb50) for the movement; the slot +0x110 set to State_TubeRoll; in the air Gravitytrue, on the ground State_TubeRoll and the camera's +0xbc and +0x2c4 cleared.

`diff_player_tube_roll.py` runs both states in the Unicorn emulator with logging stubs for the four callees (the movement stubs log the inputs they see and set a new ground speed and contact) and a linked camera or none: 20000/20000 identical each, every line and branch covered; all 17 mutants are detected. `test_player_tube_roll.cpp` checks the rolling on, the control lock, the switch to the air and back, the camera's hold and a locked state slot.

## Player State_Crouch and State_LookUp

Static local disassembly of SonicOrigins.exe; portable core `player_crouch_lookup.hpp`. Debug names: State_Crouch 0x1e74e0, State_LookUp 0x1eb2f0. Calls into routines covered elsewhere (ground movement 0x1dec10, jump start 0x1ddbb0, State_Ground 0x1ea160, slot runner 0x1400ad8f0) go through the engine parameter. Both states set +0x30 to 0x80 when +0x1e4 is 1, Gravityfalse in the gravity slot and State_Air in the air slot (+0x100).

0x1e74e0 (State_Crouch): left and right (+0x2b0/+0x2b4) are cleared before the ground movement runs. While down (+0x2ac) is exactly 1: Crouch (not forced, frame 1); at frame 4 the animator speed is set to 0 so the pose holds. The timer +0x1ac counts to 60; after that, with a camera at +0x130, its offset +0xb0 moves by 2 per update toward +0x60 (looking down), or toward -0x60 when +0x1e4 is nonzero or the floor mode is 2. A jump press starts the spindash: a dust entity of the class behind 0x143db5520 (CreateEntity at the player position, animation 1 forced, Dust State_SpinDash, the player's draw group), Spindash forced from frame 0, State_Spindash, charge and charge count (+0x1b4, +0x1b8) cleared, the charge sound (Player static +0x1250) and ground speed 0. When down is released: with +0x36c the animator speed becomes 0x80 and the state returns to State_Ground at frame 0 or with left/right set (cleared above, so in practice at frame 0), and a jump press still calls the jump start; without +0x36c State_Ground is set, Idle forced from frame 0 and State_Ground runs at once.

0x1eb2f0 (State_LookUp): while up (+0x2a8) is exactly 1: LookUp (not forced, frame 1), left and right cleared, the ground movement, animator speed 0 at frame 5. The timer counts to the signed delay at Player static +0x12c4; after that the camera offset moves by 2 per update toward minus the signed limit at +0x12c6 (looking up), reversed as above. A jump press runs the slot at +0x2d8 when it holds a callback (through the slot runner, which counts its timer down), otherwise the jump start. When up is released: with +0x36c the ground movement runs, the animator speed becomes 0x40, a jump press calls the jump start, otherwise the state returns to State_Ground at frame 0 or with left or right exactly 1; without +0x36c as for State_Crouch.

`diff_player_crouch_lookup.py` runs both states in the Unicorn emulator with logging stubs for the movement (which logs the inputs and animator speed it sees and writes a new frame, so the order of the reads is checked), jump start, State_Ground and the +0x2d8 callback, and engine stubs for CreateEntity, SetSpriteAnimation and PlaySfx. It compares every field, the camera offset, the dust entity and the order and arguments of all engine calls: 100000/100000 identical for each state, with camera offsets and timers placed on the limits. Of 34 deliberately changed constants, conditions and statements, 33 are detected; the other (State_Crouch's `!=0` input check after release to `==1`) cannot change behaviour, as the inputs are cleared before it. `test_player_crouch_lookup.cpp` covers the main cases synthetically. Remaining: the ability states, sensors and collision (the ability triggers: next section). No original executable or assets committed.

## Player ability triggers (Action_DblJump*)

Static local disassembly of SonicOrigins.exe; portable core `player_abilities.hpp`. State_Air runs the ability slot +0x2c8, which holds one of four routines named by their debug strings: Action_DblJumpSonic 0x1dbdc0, Action_DblJumpTails 0x1dc370, Action_DblJumpKnux 0x1dbb80, Action_DblJumpAmy 0x1db9d0. They decide whether a press starts the move and set up its state; the states themselves (State_Fly 0x1e80b0, State_GlideLeft 0x1e9290, State_GlideRight 0x1e9930, State_DropDash 0x1e7c20, State_BubbleBounce 0x1e66a0, Amy's unnamed hammer drop 0x1ea5e0) are not reconstructed yet. Engine calls: GetEntity (+0x38), GetEntitySlot (+0x40), ResetEntity (+0x60), an optional hook at +0x608 (called with an id and three flags when player 1 is the matching character; Origins statistics), SetSpriteAnimation, PlaySfx and StopSfx; super dash 0x1dd9f0 and transformation 0x1de520 (player, 0, 0) go through the engine parameter. The transform press is +0x64 of the player's controller state (table at 0x142e70198, stride 0x90, index +0x2a0); the routine 0x1f0f40 called before it only returns a value that is not used. Sidekicks (input callback +0x290 = Input_AI_Follow 0x1e3a90) need up held and scene +0 not 1.

Tails (0x1dc370): with jump press and +0x2c4 both exactly 1 (and the sidekick rule), unless +0x1e4 is 1: hook 0x8e (player 1 Tails), +0x244 = 0x800, +0x2c4 = 0, +0x1ac/+0x1b0 cleared, animation 0x4b (0x50 with +0x1dc), State_Fly, Gravitynull, landing and air slots cleared. Without the press a transform press of exactly 1 calls 0x1de520.

Knuckles (0x1dbb80): same trigger; +0x244 = 4px, +0x2c4 = 0, hook 0xa5 (player 1 Knuckles). On floor mode 0 the vertical speed gets +2px and a result below 0 becomes 0 (a rise ends, a fall gets 2px faster); on floor mode 2 the same mirrored, with the facing reversed. Facing left: State_GlideLeft, vx -4px, +0x1ac = 0x100; right: State_GlideRight, vx 4px, +0x1ac/+0x1b0 cleared; both Gravitynull. Other floor modes set no glide state. Landing and air slots cleared, animation 0x47 from frame 2 (6 with +0x36c).

Amy (0x1db9d0): a shield with up held blocks it (unless +0x20c is set or +0x1f4 is 2). Trigger with jump press and +0x2c4 nonzero (sidekick: up nonzero); a nonzero transform press otherwise. Hook 0xa5 (player 1 Amy), sound Player static +0x128a, then 0x1e36b0 (+0x3b4 = 0, the drop dash sound +0x1258 stops, +0x3b8 = scene +0xc2cb4 bit 4 clear), animation 0x46 keeping frame and animator speed, the hammer drop state and the landing slot cleared.

Sonic (0x1dbdc0): blocked like Amy, ignoring bit 2 of the shield type. With +0x2c4 above 1 (drop dash) and jump held exactly 1 it counts up and, above 21, starts State_DropDash (slots cleared, animation 0x46, sound +0x1258). With +0x2c4 exactly 1 (sidekick rule): no press means a nonzero transform press calls 0x1de520; with +0x3a4 and jump held the super dash 0x1dd9f0 runs and +0x2c4 becomes 2 unless scene bit 4 is set (otherwise 0). Then the shield entity is GetEntity(Player static +0x1174 + slot). While invincible (+0x1c4 nonzero) nothing happens unless that entity is the shield class showing animation 0xb (the insta-shield): instead +0x2c4 = 2 unless scene bit 4. By shield type: none with scene bit 3: insta-shield (+0x1c4 = -8 when at most 0, 8 when below 8; sound Shield static +0xe, ResetEntity, with scene +0x4c34dc nonzero entity +0x5c = 3 and +0x2c = 0x100, animation 0xb forced, Shield State_Insta 0x1f3ac0); none and blue end with +0x2c4 = 2 unless scene bit 4. Bubble: vy = 8px (floor mode 0) or -8px (2), vx halved when scene +0x4c34dc is 1, otherwise 0 (other floor modes keep both); State_BubbleBounce, slots cleared, shield animations 7 (second animator) and 8, Shield State_BubbleDrop 0x1f3820, sound +0x10. Fire: +0x2c4 = 0, vx = 8px forward (floor mode 2 mirrored, other modes unchanged), vy = 0, animation 2, Shield State_FireDash 0x1f3a10, the shield takes the facing flags, camera lag 15 and Camera State_FollowY (only if the camera slot holds a state) unless Zone +0x220 is set, sound +0x12. Lightning: vy = -5.5px (5.5px with +0x1e4 = 1 or floor mode 2), +0x2c4 = 0, Shield State_LightningSparks 0x1f3c40, sound +0x14. Other types: nothing.

`diff_player_abilities.py` runs the four routines in the Unicorn emulator with the slot setter and 0x1e36b0 original and stubs for the rest, comparing every player field, the shield entity, the camera slot and the order and arguments of all engine calls: 100000/100000 identical for each routine, with a directed share of triggering shield moves. All 57 deliberately changed constants, conditions and statements are detected. `test_player_abilities.cpp` covers the main cases synthetically. Remaining: the ability states, sensors and collision (Knuckles' glide states: next section). No original executable or assets committed.

## Knuckles' glide states

Static local disassembly of SonicOrigins.exe; portable core `player_glide.hpp`. Debug names: State_GlideLeft 0x1e9290, State_GlideRight 0x1e9930, State_GlideDrop 0x1e8fc0, State_GlideSlide 0x1e9f70 (the landing parts contain an inlined routine that stores the name Gravityfalse: camera +0xbc and +0x2c4 cleared). Engine calls: Cos512 (+0x138), ObjectTileCollision (+0x430: entity, layers +0x58, mode, plane +0x59, x offset, y offset, set position), CreateEntity, SetSpriteAnimation and PlaySfx; air control 0x1deb50, Gravitytrue 0x1e31e0, the jump start and the camera shake 0x1c1f30 (called with 0, 8, 0, 1, 1) go through the engine parameter. The glide angle +0x1ac runs from 0 (right) to 0x100 (left); vx = Cos512(angle) * speed +0x244 >> 9.

State_GlideLeft / State_GlideRight (mirror images; differences noted): on the ground see landing below; with jump held (+0x2bc) not exactly 1 the glide is released. At the target angle (0x100 left, 0 right) the animator speed is 1 and the speed grows by 0x400 (0x800 with +0x1f4 = 2) while below 24px; while turning the animator speed is 0, the speed grows by 0x1000 while below 4px and the angle moves 4 toward the target. vy moves 0x2000 toward 0.5px down (floor mode 2: up). In floor modes 0 and 2 the facing bit follows the angle (set from 0x80) unless +0x36c is set. On the side the glide faces, two ObjectTileCollision probes (mode 3 left / 1 right, x offset ∓12px, y offsets -2px and 11px, or -1px and 3px with +0x1e8; negated in floor mode 2) run from x + vx, each from that same start; x is restored afterwards. vx is then recomputed, at 4px when it starts from 0. Without +0x36c the frame follows the angle (0 in 0x57..0xa9, 1 in 0x2d..0x56 and 0xaa..0xd3, otherwise at least 2). The opposite direction pressed exactly 1 switches to the other glide state (with +0x36c also the facing bit, frame 0 and +0x14a). Otherwise, from a standstill at the target angle with a probe hit: if both probes stopped at the same x Knuckles grabs the wall (State_Climb 0x1e6c50, vx = vy = 0, x ±1px into the wall, +0x1ac/+0x1b0 cleared, sound Player static +0x1262; left also clears +0x244, right instead the ground speed; with +0x3a4 and a starting speed of at least 0x45555 first +0x3a4 = 5, the camera shake and sound +0x1288), otherwise the glide is released with +0x1b0 cleared. Release: vx >>= 2, limited by Zone +0x220 (left: when below -1px, vx at most 1px - value; right: when above 1px, vx at least value - 1px), speed 0, animation 0x48, State_GlideDrop. Landing: with collision mode +0x5a equal to the floor mode State_GlideSlide, animation 0x4a, ground speed = vx (negated in floor mode 2), a dust entity with State_GlideTrail 0x1c7670; otherwise State_Ground, camera and +0x2c4 and the skid timer cleared. Finally, with y within 16px below the top bound (floor mode 0; Zone static +0x1b0 + 4 * the entity slot at scene info +0x26) or above the bottom bound (+0x1c0, floor mode 2), vx and the speed are cleared.

State_GlideDrop: in the air air control, Gravitytrue and animation 0x48. Landed: sound +0x1274 when +0x1ac is 0, camera and +0x2c4 cleared; with |Zone +0x220| at most 2px ground speed and vx 0 and animation 0x49, otherwise both become that value moved 2px toward zero and +0x1ac = 16. At +0x1ac 16 or more State_Ground (skid timer, +0x1ac/+0x1b0 cleared); otherwise a jump press with down held starts a spindash (dust, Spindash, charge cleared, sound +0x1250), a jump press alone calls the jump start and clears +0x1ac/+0x1b0, and no press counts +0x1ac up.

State_GlideSlide: off the ground (+0x50 not exactly 1) State_GlideDrop with animation 0x48. Sliding (ground speed nonzero and Zone +0x220 zero): sound +0x1276 whenever +0x1ac is 0, +0x1ac counts modulo 8, at frame 2 the animator speed and +0x14a are 0, the speed moves 1/8px toward zero; once it stops or turns, or jump is released, the speed is 0 and the frame 2 (3 with +0x36c). Stopped: camera and +0x2c4 cleared, animator speed 1, a jump press calls the jump start (returning if +0x1f0 is then set), +0x1ac counts to 16 and then State_Ground. Finally down with a nonzero frame switches to State_Crouch.

`diff_player_glide.py` runs the four states in the Unicorn emulator with logging stubs for the callees and the engine (the collision stub moves the player by a chosen amount and returns a chosen result, so the grab comparison is exercised), comparing every field, the camera, the dust entity and all engine calls: 100000/100000 identical for each state, with directed wall grabs and frame boundaries. Of 80 deliberately changed constants, conditions and statements, 77 are detected; the other three cannot change behaviour (the right turn's `a > 0` only runs when a is not the target 0; `frame < 2` to `< 3` sets frame 2 either way; reloading +0x1ac and the speed after the slide sound, which changes neither). `test_player_glide.cpp` covers the main cases synthetically. Remaining: the other ability states, sensors and collision (State_Climb and State_LedgePullup: next section). No original executable or assets committed.

## Knuckles' climb and ledge pull-up

Static local disassembly of SonicOrigins.exe; portable core `player_climb.hpp`. Debug names: State_Climb 0x1e6c50, State_LedgePullup 0x1eaba0. Engine calls: GetHitbox (+0x3b0 on the animator +0x138; the outer hitbox is the one at +0x198 when set, otherwise id 0; id 1 is the inner one), ObjectTileGrip (+0x438: entity, layers +0x58, mode, plane +0x59, x offset, y offset, tolerance), ObjectTileCollision (+0x430), ProcessAnimation (+0x3c8), SetSpriteAnimation and PlaySfx, plus the hitbox movement helper 0x2d61d0 (player, animator, outer hitbox, inner hitbox, player +0x60, velocity {x, y}, 0, 0, 0; with the byte at 0x14285ab3c clear it simply adds the velocity to the position), which goes through the engine parameter.

State_Climb: on the ground State_Ground, camera +0xbc and +0x2c4 cleared. Otherwise up (+0x2a8; floor mode 2: down +0x2ac) exactly 1 sets vy to -1px (-2px with +0x1f4 = 2) and keeps y at least 20px below the top bound (Zone static +0x1b0 + 4 * the entity slot at scene info +0x26) in floor mode 0; in floor mode 2, y above the bottom bound (+0x1c0) - 20px is also set to the top bound + 20px (the original reuses that register). Down (floor mode 2: up) exactly 1 sets vy to 1px (2px), neither 0. A jump press (+0x2b8) exactly 1 jumps off: animation 15 forced from frame 0, animator speed 0x78, State_Air, +0x2c0 = 0, +0x2c4 = 1, sound Player static +0x124c; floor mode 0: vx = ground speed = 4px away from the wall (facing bit toggled), vy = -3.5px; floor mode 2 the mirror image with vy = 3.5px; +0x1dc = 1 halves vx, vy and the ground speed. Otherwise two grips with tolerance 8 run from the same x (restored after the first): facing right mode 1 at the hitbox right edge, facing left mode 3 at the left edge (the second 1px further out); y offsets -10px (hands) and 11px (feet), or -4px and 4px with +0x1e8; floor mode 2 swaps the modes and edges and negates the offsets (without the 1px). If climbing up (down in floor mode 2) and the second grip moved x further into the wall than the first, vy = 0. The helper then moves by {0, vy}, and ObjectTileCollision (mode 2, x offset ±4px toward the wall, y offset -20px or -12px with +0x1e8, set position; floor mode 2: mode 0 and positive y) returning 1 clears vy. Hands free: y rounded down to 16px, then 10px down through the helper (or 1px up with +0x1e8), x back to the start, State_LedgePullup with +0x1ac = 1. Feet free: animation 0x48 from frame 2 and State_GlideDrop. Otherwise animation 0x4c (vy < 0), 0x4d (vy > 0) or 0x4b. vy ends at 0.

State_LedgePullup: left and right inputs cleared. Without +0x36c animation 0x46 (frame 0) and, in floor modes 0 and 2, by frame: frame 0 counts +0x1ac to 6, then frame 1 and moves 10px up and 9px toward the wall; frame 1 counts to 5, then frame 2 and 2px up and 5px forward; frame 2 counts to 5, then the idle animation, +0x50 = 1, State_Ground, 10px up and +0x48 = scene +0x4c34a8. In floor mode 2 up is +y, the x steps are mirrored and come first. Each counter reset also clears +0x1b0. With +0x36c animation 0x46 from frame 1, ProcessAnimation runs on a saved copy of the animator: a new frame below 6 becomes +0x1ac and moves 5px toward the wall and 8px up (4px each with +0x1e8; the sign of y is not mirrored in floor mode 2); frame 6 sets +0x50 = 1 and +0x48; the last frame State_Ground. The animator is then put back as saved.

`diff_player_climb.py` runs both states in the Unicorn emulator with the slot setter original and stubs for the helper (logging both hitboxes and the velocity, then moving the player) and the engine (the grip and collision stubs move the player by chosen amounts and return chosen results; ProcessAnimation writes a chosen frame and changes the rest of the animator), comparing every field, the camera and all engine calls: 100000/100000 identical for each state. Of 78 deliberately changed constants, conditions and statements, 76 are detected; the other two cannot change behaviour (`y < top` to `<=` writes the same y; `vy < 0` to `<= 0` clears a vy that is already 0). `test_player_climb.cpp` covers the main cases synthetically. Remaining: the drop dash, the bubble bounce, the hammer drop, the shield objects, sensors and collision (Tails' flight: next section). No original executable or assets committed.

## Tails' flight

Static local disassembly of SonicOrigins.exe; portable core `player_fly.hpp`. Debug name: State_Fly 0x1e80b0 (next to it State_FlyBoss 0x1e8540 and State_FlyToPlayer 0x1e89e0; the leader's State_Carried is 0x1e69b0). Engine calls: GetEntity (+0x38, slot 0: the leading player), SetSpriteAnimation; air control 0x1deb50 and the carry routine 0x1db2d0 (Tails, leader: picks the leader up into State_Carried with sound +0x1262) go through the engine parameter.

State_Fly: air control first; on the ground State_Ground and the gravity slot +0x120 Gravitytrue. Otherwise, in floor modes 0 and 2, the vertical acceleration +0x244 becomes 0.03125px (0x800) once vy rises faster than 1px (vy < -1px; floor mode 2: vy > 1px) or after 60 updates of hovering (+0x1bc counts while vy is within -1px..0, mirrored 0..1px); vy += +0x244 (floor mode 2: -=). Within 16px of the top bound (Zone static +0x1b0 + 4 * index; floor mode 2 the bottom bound +0x1c0) a rising vy is cleared, in State_FlyBoss only when the leader's +0x30c is 3; the index is the entity slot (scene info +0x26), or 0 when +0x20c is 1. Unless scene +0 is 3 or +0x1e8 is set on Tails or the leader, the carry routine runs. After 480 updates (+0x1ac) Tails is tired: animation 0x4c (0x4f carrying; underwater 0x51 / 0x52) and nothing else. Otherwise animation 0x4b (carrying: 0x4d rising, 0x4e otherwise) with wing speed 0x80 rising and 0x40 otherwise (doubled with +0x36c = 1); underwater 0x50 with 0x40 / 0x20 (0x80 / 0x40), carrying 0x52 with the speed unchanged. +0x1ac counts up (reaching 480 switches to the tired animation at once); a jump press exactly 1 sets +0x244 to -0.125px and clears +0x1bc, except underwater while carrying.

`diff_player_fly.py` runs the state in the Unicorn emulator with the slot setter original and stubs for air control (writes a chosen on-ground flag), the carry routine (writes a chosen leader state and vy), GetEntity and SetSpriteAnimation, comparing every field, the leader state and all engine calls: 100000/100000 identical, with vy, the timers and the bounds placed on their limits. All 49 deliberately changed constants, conditions and statements are detected. `test_player_fly.cpp` covers the main cases synthetically. Remaining (the carry routine 0x1db2d0 and State_Carried: next section): State_FlyBoss, State_FlyToPlayer, the drop dash, the bubble bounce, the hammer drop, the shield objects, sensors and collision. No original executable or assets committed.

## Tails carrying the leader

Static local disassembly of SonicOrigins.exe; portable core `player_carry.hpp`. The carry routine 0x1db2d0 (no debug name of its own; called from State_Fly with Tails and the leader, entity slot 0) and State_Carried 0x1e69b0. Engine calls: GetHitbox (+0x3b0, may return null), GetTileLayer (+0x3d8), ProcessObjectMovement (+0x440: entity, outer hitbox, inner hitbox), or with the byte at 0x14285ab3c set the routine 0x2c07f0 (entity, an animator, outer, inner, that animator's owner +0x60), GetEntity (+0x38), SetSpriteAnimation and PlaySfx.

Carry routine: Tails' cooldown +0x2e8 counts down to 0. The leader's hang point is 28px below Tails (floor mode 2: above; other modes Tails' own y), farther by Tails' jump offset +0x214 while the leader shows the jump animation. A leader not yet carried is grabbed when airborne, in State_Ground, State_Air, State_Crouch, State_LookUp or State_Roll and not in animation 0x1e, less than 12px from the hang point on both axes (absolute values, 32-bit), with Tails' cooldown 0 and down (+0x2ac) not held: animation 0x23, State_Carried, the slots +0x100 and +0x110 cleared, sound Player static +0x1262. While the leader is carried: Tails moves through the object movement with his hitboxes and the leader's +0x2ec/+0x2f0 take his new position with the fractions cleared; Tails then gets back his position and velocity. The leader is put at Tails' old position, 28px lower when Tails' collision mode is 0 (higher when 2), with Tails' velocity, and moves through the object movement with his own hitboxes (a missing one replaced by the static hitbox at 0x144000218; the alternative movement gets Tails' animator). Before each movement, an entity whose collision layers +0x58 meet Zone static +0x254 sets the tile layer Zone +0x246 offset to -(+0x26c) >> 16, -(+0x270) >> 16. After each movement Tails on the ground (+0x50 = 1) sets bit 0 (collision mode 0) or bit 1 (mode 2) of the leader's +0x21c. Finally the leader takes Tails' plane +0x59 and flags +0x56, and his velocity is 0.

State_Carried (Tails is entity slot 1): unless Tails is in State_Fly or State_FlyBoss, and when +0x2ec differs from +0x2f4, State_Air; on the ground (+0x50 = 1) moving down or not at all (floor mode 2: up or not at all) State_Ground. If Tails is in State_FlyBoss: still carried, a jump press exactly 1 lets go (vy 4px up, 2px underwater; floor mode 2 down), +0x2c4 = 1, down, +0x1ac and +0x1b0 cleared, +0x1f0 = 1, vx = Tails' vx and his 0, his cooldown 60 and his jump press 1, the jump sound +0x124c, State_Air and the jump animation; no longer carried only Tails' cooldown 60. Otherwise: no longer carried Tails' cooldown 30; still carried, jump and down both exactly 1 let go (the same vy, State_Air, jump animation).

`diff_player_carry.py` runs both routines in the Unicorn emulator on two player entities with the slot setter original and engine stubs (the movement stubs log the entity and hitboxes and move it by its velocity plus a chosen amount, which also becomes the new velocity, and write a chosen on-ground flag and collision mode), comparing every field of both entities, the tile layer and all engine calls: 100000/100000 identical for each routine, with the leader placed on the grab limits. Of 79 deliberately changed constants, conditions and statements, 76 are detected; the other three cannot change behaviour (Tails' `vy < 0` to `<= 0` only matters for a grounded leader, who is never grabbed; either of the two +0x21c updates alone gives the same bits, as the leader's movement does not change Tails). `test_player_carry.cpp` covers the main cases synthetically. Remaining (State_FlyBoss and State_FlyToPlayer: next section): the drop dash, the bubble bounce, the hammer drop, the shield objects, sensors and collision. No original executable or assets committed.

## Tails' scripted flights: State_FlyBoss and State_FlyToPlayer

Static local disassembly of SonicOrigins.exe; portable core `player_fly_scripted.hpp`. Debug names: State_FlyBoss 0x1e8540 (it ends in State_Fly 0x1e80b0, `player_fly.hpp`, now a template over the player type) and State_FlyToPlayer 0x1e89e0. Engine calls: GetEntity (+0x38, slot 0), Sin512 (+0x130), SetSpriteAnimation, PlaySfx; through the engine parameter the input restore 0x1e46c0 (leader), the carry routine 0x1db2d0, the camera retarget 0x1c2000 (screen +0x78 of the camera, marker) and the arrival 0x1dde30 (Tails, target). Screen info pointer 0x142e70190: position y +0x96004, size +0x96008/+0x9600c, center +0x96010/+0x96014. Water object 0x143db5258 (level +4).

State_FlyBoss (the end-of-act flight that carries the leader off): top = screen height - 56 + screen y, bottom = screen height + 64 + screen y; y comparisons use the pixel word. With +0x196 set the script phase is the leader's +0x30c: 0 sinks (vy += 0x1c00, hover timer 99, up/down/jump cleared) until below bottom - 24, then snaps there with both stopped and both facing bits 0 cleared, puts the leader 14px below Tails, Tails takes the leader's x, restores the leader's input, and goes to phase 2 if he is already carried, else State_Air and phase 1. Phase 1 holds Tails at bottom - 24; a leader below the bottom is put 18px below Tails at his x and the carry routine runs; once carried, Tails' vy pixel word becomes -1, +0x1c4/+0x1cc cleared, +0x5d = 1, jump pressed, both facing bits 0 cleared, phase 2. Phase 2 presses jump until above the top, then phase 3. Phase 3 lets the carried leader steer: jump = his up; with down not held, a fall at 0x10c00 or more is capped there with jump pressed; past the bottom Tails snaps to it, stops, phase 4 with sound Player static +0x1264; then lower than 48px above the bottom jump is pressed and phase 2 again (so the phase 4 just set is always overwritten at once, as in the original). Phase 4 holds Tails at the bottom. Afterwards a leader not in State_Static, in phase 2 or later and more than 32px below the bottom is held there: stopped, inputs cleared, the input slot +0x290 saved to +0x378 unless it is Input_NULL 0x1e4590, Input_NULL, Gravitynull and State_Static, phase 0. Without +0x196 Tails runs his own +0x30c the same way (phase 0 goes straight to 2; phase 1 only lifts; phase 3 falls back to 2 below the bottom) and is himself reset at 32px below the bottom. Finally +0x1ac = 120 and State_Fly.

State_FlyToPlayer (the partner flying back in): the target is the Zone stand-in entity (Zone static +0x2c8) without +0x196, else entity slot 0; Player static +0x1218 and +0x48/+0x4c are cleared. Animation 0x47 for Knuckles (character 4), the jump animation for Sonic, for Tails 0x4b (0x50 with the marker below the water); Tails and Knuckles reset the scale to 0x200 and clear draw flag 4. The draw group is the target's when it is underwater above the water level, else Zone static +0x261 (the original reads the water object here without a null check). The marker object +0x328, when outside the box of (screen size + center) pixels around the target, restarts at the target with y = screen y - 128 (floor mode 2: screen height + 128 + screen y). A camera +0x130, unless scene +0 is 1 or it already follows the marker (+0x70), takes the marker's position and is retargeted to it. Sonic (any character but 2 and 4) first drops in: marker x = Player static +0x120c, y = screen y + center y + 32 plus (center y - 32) * Sin512(+0x28) << 8 (floor mode 2: screen y + center y - 32 minus (center y + 32) * sin << 8), draw flag 4, scale 0x2000 - 24 * angle (at least 0x200), angle += 3; done at angle 0x200, or from 0x170 once the marker reaches the target (floor mode 2: from below); then +0x308 = 1, scale 0x200, flag 4 cleared and Tails at the marker. Otherwise the marker flies: 1/16 of the x distance to +0x120c (1.5 times for non-fliers); more than 2px left of it faces right (flags bit 0, inverted with scene +0x4c34a8 = 1) with the step capped at 12px plus 1px, mirrored to the right; then Zone static +0x220 is added. Vertically 3px per update toward +0x1210 for Sonic, 1px for Tails and Knuckles (2px with scene +0 = 1); wing speed 1 / 2 (animation 0x4b) or 0x3c / 0x28 (0x50) going down / up. The player stays at the target. The arrival runs when the target's +0x3e matches Player static +0, it is not in State_Death 0x1e7ac0, State_Drown 0x1e7f80 or State_TubeRoll, |x distance| + Zone +0x220 is at most 32px and the y distance under 32px.

`diff_player_fly_scripted.py` runs both states (State_FlyBoss with the original State_Fly behind it) in the Unicorn emulator with the slot setter original, stubs for the five routines above and the engine calls, and the leader, Zone stand-in, marker, camera, screen and water objects in test memory, comparing every field of the player, the leader and the stand-in, the marker, camera and +0x1218 and all calls: 100000/100000 identical for each, every instruction of both routines reached. Of 92 deliberately changed constants, conditions and statements, 90 are detected; the other two cannot change behaviour (the phase 4 of the leader's phase 3 is always overwritten by the 48px check; a leader in phase 1 is never left more than 32px below the bottom, as phase 0 and 1 both move him up to Tails). `test_player_fly_scripted.cpp` covers the main cases synthetically. Remaining (the drop dash: next section): the bubble bounce, the hammer drop, the shield objects, sensors and collision. No original executable or assets committed.

## Sonic's drop dash

Static local disassembly of SonicOrigins.exe; portable core `player_drop_dash.hpp`. Debug name: State_DropDash 0x1e7c20 (Action_DblJumpSonic 0x1dbdc0 charges it and switches here; `player_abilities.hpp`). Engine calls: GetHitbox (+0x3b0, the player animator, id 0), CreateEntity (+0x70: the Dust class, Dust static 0x143db5520 +0, with the player as data, at his position), SetSpriteAnimation, PlaySfx and StopSfx; air control 0x1deb50, the camera shake 0x1c1f30 and the roll start 0x1de460 (a tail call) go through the engine parameter. The other DropDash debug strings (State_DropDashMimmick, ...Wait, ...Go, ...Drop, Next_DropDashRev, ...Release) belong to another object, not the player.

In the air with jump held exactly 1 (+0x2bc): air control, Gravitytrue in +0x120 and the animation speed +0x148 grows by 8 up to 0x100. Otherwise, only while the state is State_DropDash itself: +0x2c4 = 0, the jump animation (not forced) and State_Air. On the ground (+0x50 exactly 1): Gravityfalse; left and right (+0x2b0/+0x2b4, swapped with +0x1e4 = 1 or floor mode 2) exactly 1 set the facing bit 0 (right first, then left wins). Speed 8px with a cap of 12px; super (+0x1f4 = 2) 12px capped at 13px and, with a camera (+0x130), the camera shake (camera screen +0x78, 6, 6, 1, 1). Facing right and vx not negative: ground speed = ground speed / 4 + speed, capped; vx negative: on a slope (+0x28 nonzero) ground speed / 2 + speed, on flat ground just the speed (mirrored for facing left, with vx positive as the turn). With a camera and Zone static +0x220 clear: camera lag +0x1d0 = 8 and Camera State_FollowY 0x1c2560 in the camera slot +0x60. The dust: animation 2 of Dust static +4 forced from frame 0, Dust State_DustPuff 0x1c74b0, moved down by the hitbox bottom (floor mode 2: up by it plus one subpixel, facing flipped; other floor modes neither moved nor facing copied), the player's draw group. Then the charge sound Player static +0x1258 stops, +0x1252 plays (super +0x1256) and the roll start runs.

`diff_player_drop_dash.py` runs the state in the Unicorn emulator with the slot setter original and stubs for the three routines and the engine calls, the hitbox, dust entity, camera, Dust static and sounds in test memory, comparing every player field, the dust entity, the camera slot and all calls: 100000/100000 identical, every instruction reached. All 52 deliberately changed constants, conditions and statements are detected. `test_player_drop_dash.cpp` covers the main cases synthetically. Remaining (the bubble bounce: next section): the hammer drop, the shield objects, sensors and collision. No original executable or assets committed.

## The bubble shield bounce

Static local disassembly of SonicOrigins.exe; portable core `player_bubble_bounce.hpp`. Debug name: State_BubbleBounce 0x1e66a0 (Action_DblJumpSonic 0x1dbdc0 starts the dive with the shield in State_BubbleDrop 0x1f3820; that shield state was labelled State_BubbleBounce in the ability section before, its debug string is State_BubbleDrop, and the constant is now `kShieldBubbleDrop`). Engine calls: Sin256/Cos256 (+0x158/+0x160), SetSpriteAnimation, GetEntitySlot (+0x40), GetEntity (+0x38) and PlaySfx; air control 0x1deb50 goes through the engine parameter.

Without the bubble shield (+0xe8 not 2), while invincible (+0x1c4 nonzero) or super (+0x1f4 = 2) the state becomes State_Air and nothing else happens. In the air (+0x50 = 0): air control, and +0x2a4 is cleared while vy is negative. On landing: +0x2a4 and +0x50 cleared; with b = 7.5px (4px with +0x1dc exactly 1) and the angle +0x28, vx = (cos * ground speed + sin * b) >> 8 and vy = (sin * ground speed - cos * b) >> 8 (32-bit products); a camera (+0x130) gets +0xbc = 1 and +0xb8 = 32px. The jump animation (not forced) runs at |ground speed| * 240 / 0x60000 + 0x30 (32-bit, truncating; capped at 0xf0 afterwards). The shield entity GetEntity(Player static +0x1174 + slot) shows animation 10 of Shield static +4 forced from frame 0 on its first animator +0x88 (with scene +0x4c34dc nonzero: the second animator +0xa8) and clears the other one (frames 0xffff, animation 0, forced); its slot +0x68 becomes Shield State_BubbleBounce 0x1f36f0. The angle becomes floor mode * 0x40, the collision mode +0x5a the floor mode, +0x2c0 = 1, +0x2c4 = 1 (the bubble can bounce again), the sound Shield static +0x10 plays and the state becomes State_Air.

`diff_player_bubble_bounce.py` runs the state in the Unicorn emulator with the slot setter original, a stub for air control and the engine calls (Sin/Cos from the test's tables), the shield entity, camera and Shield static in test memory, comparing every player field, the shield entity, the camera fields and all calls: 100000/100000 identical, every instruction reached. All 40 deliberately changed constants, conditions and statements are detected. `test_player_bubble_bounce.cpp` covers the main cases synthetically. Remaining (the hammer drop: next section): the shield objects, sensors and collision. No original executable or assets committed.

## Amy's hammer drop and hammer rush

Static local disassembly of SonicOrigins.exe; portable core `player_hammer.hpp`. Neither routine stores a debug name: the hammer drop 0x1ea5e0 (set by Action_DblJumpAmy 0x1db9d0) and the hammer rush 0x1ea4a0 it switches to after a charged landing. Engine calls: SetSpriteAnimation, PlaySfx and StopSfx; air control 0x1deb50 goes through the engine parameter. The charge reset 0x1e36b0 (+0x3b4 = 0, sound Player static +0x1258 stopped, +0x3b8 = scene +0xc2cb4 bit 4 clear) is part of the core, as in Action_DblJumpAmy. The routine after these, 0x1ea720 (+0x3b9 latch, 0x14009da10 at frame 1, State_Ground or State_Air at the animation's end), is a different state and not part of this section.

Hammer drop: air control first. With jump held (+0x2bc nonzero) and the charge flag +0x3b8 set, +0x3b4 counts up; reaching exactly 20 clears the flag and plays the charge sound +0x1258. Without jump held, a count of 20 or more is dropped (+0x3b4 = 0, the sound stopped). On the ground (+0x50 nonzero): with a count of 20 or more the slam sound +0x128c plays, the ground speed becomes 6px left when the flags byte +0x56 is exactly 1 or 3, else 6px right, the charge is reset, animation 0x47 (not forced) and the hammer rush; otherwise State_Ground.

Hammer rush: Gravitytrue in the air, Gravityfalse on the ground; +0x3b4 counts up. While jump is held, the count is under 60 and the ground speed is nonzero: right (+0x2b4) faces right (floor mode 2: left), else left (+0x2b0) faces left (floor mode 2: right), the ground speed is set as above (6px), and the rush goes on in floor mode 0 unless the angle +0x28 is within 0x41..0xc0 (unsigned), in floor mode 2 only while it is; other floor modes keep it as is. Otherwise +0x3b4 = 0 and State_Air (in the air) or State_Ground.

`diff_player_hammer.py` runs both states in the Unicorn emulator with the slot setter and the charge reset original, a stub for air control and the engine calls, comparing every field and all calls: 100000/100000 identical for each, every instruction of both reached. All 43 deliberately changed constants, conditions and statements are detected. `test_player_hammer.cpp` covers the main cases synthetically. Remaining (the shield objects: next section): sensors and collision. No original executable or assets committed.

## The Shield object

Static local disassembly of SonicOrigins.exe; portable core `player_shield.hpp`. Registered at 0x140035360 as "Shield" (entity size 0xc8, static size 0x16, static 0x143db5a70): Update 0x1f3ce0, Draw 0x1f30d0 and Create 0x1f2f30 (each behind a small wrapper at 0x1f2ee0, 0x1f2ed0 and 0x1f2ef0), StageLoad 0x1f3550, EditorLoad 0x1f3290 (3K_Global/Shields.bin) and the static initialiser 0x1f2f10 (+0 = 0, +4..+0x15 = 0xffff). StageLoad picks the sprite sheet by scene +0x4c3404 (0 and 1: S1_, 2: S2_, 3: Global/, 4 and 5: 3K_) into static +4 and loads the sounds into +6 BlueShield, +8 BubbleShield, +0xa FireShield, +0xc LightningShield, +0xe InstaShield, +0x10 BubbleBounce, +0x12 FireDash and +0x14 LightningJump. States: State_Default 0x1f3990, State_BubbleBounce 0x1f36f0, State_BubbleDrop 0x1f3820, State_FireDash 0x1f3a10, State_Insta 0x1f3ac0, State_LightningFlash 0x1f3b50 (set from 0x1bab35, another object) and State_LightningSparks 0x1f3c40; the spark spawner 0x1f32c0 is also reached by a jump from 0x1ddba5. Engine calls: SetSpriteAnimation, ProcessAnimation (+0x3c8), GetFrameID (+0x3b8), DrawSprite (+0x2e8), GetHitbox (+0x3b0), ResetEntity (+0x60), CreateEntity (+0x70), GetPaletteEntry/SetPaletteEntry (+0x280/+0x278) and the Origins draw hook 0x1b1230 (0x1f30d0, 0).

Create (data: the player): active 2, visible, the type +0x78 = the player's shield +0xe8 when his class matches Player static +0, the parent +0x60 = data, draw flags 1 and State_Default. Types 1 and 6 (blue): animation 0 of static +4, ink 3 with scene +0x4c34dc nonzero, alpha 0x80. Types 2 and 7 (bubble): with +0x4c34dc animation 5 on the second animator +0xa8, then animation 6, alpha 0x100. Types 3 and 8 (fire): animation 1. Types 4 and 9 (lightning): animation 3. All forced from frame 0; type 5 (insta) sets none.

Update: a set state slot runs first (its timer counted down, then the callback). State_Default animates both animators; the frame id & 7 becomes +0x80 and its low two bits the direction. State_BubbleBounce does the same and, when the layer ends (+0xa8 with +0x4c34dc, else +0x88: frame = frame count - 1), sets animation 5 on +0xa8 (with +0x4c34dc), animation 6 and State_Default. State_BubbleDrop animates +0x88 (and +0xa8 with +0x4c34dc); with +0x4c34dc at the end of +0xa8: animation 10 there, +0x88 cleared (frames 0xffff, animation 0) and State_BubbleBounce, else at the end of +0x88: animation 6 and State_Default. State_FireDash keeps the direction and after 25 updates (+0x7c above 24) clears +0x7c, sets animation 1 and State_Default. State_Insta keeps the player invincible (+0x1c4 = 1) and destroys the entity at its last frame. State_LightningFlash fills the 256 colours of the water object's (0x143db5258) bank +0xd0 with colour 0x10 of bank 0 for three updates, then restores them from +0xd4, clears +0x4d4 and destroys the entity. State_LightningSparks moves to the player, spawns four Debris sparks (Debris static 0x143db5470 class, data 1, at the shield) with lifetime 0x16, velocity 2px diagonally (up-left, up-right, down-left, down-right), Zone static +0x261 as draw group and animation 4 forced, copying draw flag 4 and the scale when the shield has it, then State_Default. With a parent the draw group is his minus one while +0x80 has no bit 2 (behind him), else his; visible is his visibility and +0x84, which is set afterwards (so the first update hides the shield), and always hidden with +0x38 set.

Draw: nothing for type 5 or while the player (class Player static +0) is super (+0x1f4 1 or 2). The direction is flipped (^3) in floor mode 2 while drawing. With a parent: with +0x1e8 clear draw flag 4 and the scale follow his, else flag 4 and scale 0x100; the position is his, moved by the centre of his hitbox (animator +0x138, id 0) when there is one, mirrored by his direction bits and, vertically, also by +0x1e4. With +0x4c34dc the bubble (type 2 only) first draws +0xa8 with ink 3, then sets ink 1; then +0x88 is drawn, the direction restored and the draw hook called.

**The restore** (0x1e3040, `shield_restore`): the player's shield entity made again, called by the item boxes, the player's Create, the end of invincibility and of the super form. A sidekick (+0x20c == 1) stands for player 0. With a shield, unless super (+0x1f4 == 2) or invincible (+0x1c4 > 0): the slot (GetEntitySlot of the player plus Player static +0x1174) is reset to a Shield with the player as data, and when the old entity's type +0x78 was the player's shield (sign-extended), its animator's animation and frame (+0x94, +0x90) are set again (forced). Without a shield, a Shield in that slot is destroyed unless its state is State_Insta. `diff_shield_restore.py` runs it in the Unicorn emulator with stubs for GetEntity, GetEntitySlot, ResetEntity (writing a new type and animator, as Create would) and SetSpriteAnimation on random players, slots and shield entities: 20000/20000 identical; all 19 deliberately changed conditions, arguments and statements are detected.

`diff_player_shield.py` runs Create, Update (all seven states and the spawner through the original state runner) and Draw in the Unicorn emulator with stubs for the draw hook and the engine calls (ProcessAnimation advances by a chosen step, GetFrameID returns a chosen value), the player, the four sparks, the water object and the statics in test memory, comparing every shield and player field, the sparks, the water flag and all calls including the 256 palette writes: 100000/100000 identical for each routine, every instruction of the three routines, the states and the spawner reached. All 83 deliberately changed constants, conditions and statements are detected. `test_player_shield.cpp` covers the main cases synthetically. Remaining (the tile sensors: next section): ProcessObjectMovement with its air and path-grip passes, ObjectTileCollision and ObjectTileGrip. No original executable or assets committed.

## The engine's tile sensors

Static local disassembly of SonicOrigins.exe; portable core `collision_sensors.hpp`. The player's tile collision is the engine's (RSDK, linked into the executable), not game logic: the API table filled at 0x0dd000 points ProcessObjectMovement (+0x440) to 0x0dfcc0, ObjectTileCollision (+0x430) to 0x0e39a0, ObjectTileGrip (+0x438) to 0x0e3360 and GetHitbox (+0x3b0) to 0x0dc170. ProcessObjectMovement runs 0x0de180 on the ground (the path-grip pass, calling all eight sensors) or 0x0ded90 / 0x0df510 in the air (calling the last four). These eight sensor routines are this section: floor 0x0e1a10, left wall 0x0e1c80, right wall 0x0e1e90 and roof 0x0e20a0 find the path position (RSDK Find*Position, `find_*_position`), and floor 0x0e22e0, left wall 0x0e2500, right wall 0x0e2700 and roof 0x0e2900 are the air collision sensors (RSDK *Collision, `*_collision`). An earlier version of this section had the two groups swapped.

A sensor is 16 bytes: position (16.16), collided +8, angle +0xc. Engine state: the collision entity 0x143363150 (tile collision mode +0x48, layer bits +0x58, plane +0x59), the collision tolerance 0x14336316c, the minimum distance 0x14285656c (16.16), the angle tolerances 0x142856578 (floor), 0x142856579 (walls) and 0x14285657a (roof), eight tile layers at 0x143d97160 (0x3458 bytes each: width shift +5, size in tiles +8/+0xa, position +0xc/+0x10, layout +0x3448), the collision masks 0x1432d3150 (per plane and tile 64 bytes: floor, left wall, right wall and roof masks by column or row, 0xff for none) and the tile info 0x143353150 (8 bytes: floor, left wall, right wall and roof angle). A layout word is solid for a sensor when it is not 0xffff and has its bit: the floor uses 0x1000 (plane 1: 0x4000) in tile collision mode 1, else 0x2000 (0x8000), the roof the other one, the path wall sensors both (0x3000 / 0xc000) and the air collision wall sensors 0x2000 / 0x8000; the mask and info index is plane * 0x1000 + (word & 0xfff). Positions are the pixel words.

Path sensors: each enabled layer (bit l of +0x58), when the sensor's other coordinate lies inside the layer, looks at three tiles starting one tile before the sensor's (floor: above, going down; roof: below, going up; left wall: left, going right; right wall: right, going left). A tile's surface (tile position + mask) counts when it is within the collision tolerance of the sensor and the angle fits: the floor accepts the tile angle within 0x30 of the sensor's, or within the floor tolerance across a full turn (compared as the low byte of |d +- 0x100|); the walls and the roof use |sensor angle - tile angle| against their tolerances, without wrapping. The first fitting tile of a layer ends that layer; once a sensor has collided (its own flag on entry counts), a later surface must not be worse (floor: not lower, roof: not higher, left wall: not further right, right wall: not further left). A hit sets collided = 1, the angle and the position.

Air collision sensors: the floor looks at the sensor's tile and then the one below it, or the one above if that tile's floor is not higher than the best so far; the layout pointer moves down one row per step in either case, as in the original, so after such an upward step it reads the row below. The highest floor of all layers is taken when it is at or above the sensor by at most the minimum distance. The roof is mirrored: from one tile below the sensor, up a row per step, the lowest roof, taken when at or below the sensor by at most the minimum distance. The walls look at three tiles like the path walls and take a wall at or beyond the sensor's position (left wall: at or left of it) within 14px, without an angle or tolerance check; every layer may replace an earlier hit.

`diff_collision_sensors.py` runs the eight routines in the Unicorn emulator on random tile layers (sizes, width shifts, positions, padded layouts), masks, tile info, entity and tolerances in test memory, with directed cases for equal surfaces on two layers, angles on the window edges and a second floor hit after the first: 100000/100000 identical for each, every instruction reached. All 76 deliberately changed constants, conditions and statements are detected. `test_collision_sensors.cpp` covers the main cases synthetically. Remaining (ProcessObjectMovement: next section): ObjectTileCollision and ObjectTileGrip. No original executable or assets committed.

## ProcessObjectMovement

Static local disassembly of SonicOrigins.exe; portable core `object_movement.hpp` on top of `collision_sensors.hpp`. ProcessObjectMovement (API +0x440, 0x0dfcc0) takes the entity, the outer and the inner hitbox (left, top, right, bottom as int16) and returns at once if any is missing. Tile collision mode 0 (+0x48) only adds the velocity (+0x18/+0x1c) to the position (+0x8/+0xc). Otherwise the angle (+0x28) is cut to its low byte, the collision tolerance 0x14336316c becomes the high tolerance 0x142856574 when the ground speed (+0x34) is at least 6px or the angle is not 0, else the low tolerance 0x142856570, the hitboxes are copied to 0x143363158 and 0x143363160, the entity pointer to 0x143363150, and the air step shift 0x143363168 is 19 for an outer bottom of at least 14, else 17. In the air (+0x50 = 0) the sensor offset 0x143363170 is 0 and the air pass runs (0x0ded90 for tile collision mode 1, 0x0df510 otherwise); on the ground the offset is 8px when the angle is 0 (mode 1) or 0x80 (other modes), else 0, and the path-grip pass 0x0de180 runs. Afterwards an entity on the ground (+0x50 = 1) gets vx = cos(angle) * ground speed >> 8 and vy = sin(angle) * ground speed >> 8 from the tables 0x143c77450 / 0x143c77050 (int32[256], 256 = 1.0, read through 0x0f40e0 / 0x0f5830); one in the air gets ground speed = vx.

Path-grip pass: the path position starts at the entity's; three path sensors start with the entity's angle. SetPathGripSensors (0x0e2c70) places, by collision mode (+0x5a, byte: 0 floor, 1 left wall, 2 roof, 3 right wall, others nothing), the three path sensors across the inner width (inner left - 1px, centre, inner right) at the outer bottom, rotated with the mode (left wall: x + bottom; roof: y - bottom - 1px; right wall: x - bottom - 1px), and the wall sensor in the moving direction at the outer right (or outer left - 1px, mirrored by the mode) and the sensor offset. The ground speed is walked in steps of 4px along the entity's angle (cos and sin << 10), the remainder (|speed| & 0x3ffff) last (* table >> 8), negated for a negative speed. In each step the path position and the wall sensor move; the wall sensor runs the air collision sensor across the path (floor: left wall sensor moving right, right wall sensor moving left; left wall: roof / floor; roof: right / left wall; right wall: floor / roof). A wall hit ends the walk and drops that step's motion across the wall (floor and roof also pull the outer path sensor 2px back from the wall). The path sensors move and run the Find*Position sensor of the mode; of those that hit, the first, then a later one that is higher (floor: smaller y; or equal with an angle within 8 of 0), further left (left wall), lower (roof) or further right (right wall) is taken. Its position and angle go to all three, and the path position follows: across from the centre sensor at the surface minus the bottom (floor, left wall) or plus bottom + 1px (roof, right wall). Without a hit the walk ends. The angle then switches the mode: floor 0x81..0xdd to left wall, 0x23..0x7f to right wall; left wall above 0xe2 to floor, below 0x9e to roof; roof above 0xa2 to left wall, below 0x5e to right wall; right wall below 0x1e to floor, above 0x62 to roof. A hit stores the angle and replaces the sensors at the new path position (with the new mode). The mode of the last step decides the result: without any path sensor hit the entity falls off (not on the ground, mode 0, or 2 and angle 0x80 for other tile collision modes; velocity from the ground speed along the old angle, vy clamped to +-16px; floor and walls also set ground speed = vx). After a wall hit the position stops against it (floor: x = wall - right, or - left + 1px; roof: x = wall + right / + left; walls: y = wall + right + 1px / + left, or - right / - left + 1px) and the ground speed becomes 0 (floor: vx too; walls: vy too, and the entity leaves the ground). Otherwise the entity takes the path position (falling off the floor: plain motion).

Air passes: wall sensors at the outer right (moving right or still) and the outer left - 1px (moving left or still), at the sensor offset below (mode 1) or above the position; floor sensors at outer left + 1px and outer right - 2px on the outer bottom when falling (mode 1; the up pass: when rising, or |vx| > 1px); roof sensors at the same x on outer top - 1px when |vx| > 1px or rising (up pass: when falling or still). The velocity is cut into max(|vx|, |vy|) >> shift + 1 equal steps, the remainder in the last. In each step a moving wall sensor hits with the left / right wall collision sensor; then vx, its steps and the ground speed become 0, x stops against the wall and the floor and roof sensors follow. The floor and roof sensors that have not hit yet move and run the floor / roof collision sensors; a hit ends the sweep. Without wall hits x moves by vx; without floor or roof hits y moves by vy. Landing (down pass: floor; up pass: roof): on the ground, y from the higher floor (lower roof; ties to the right sensor) minus bottom (roof: minus top plus 1px), its angle; steep angles switch to the wall modes with x moved 4px (down: 0xa1..0xdd left wall, 0x23..0x5f right wall; up: 0xa3..0xdf, 0x21..0x5d), and the ground speed comes from vx, vy or half vy by the angle, clamped to +-24px, with vx = ground speed and vy = 0. The other pair only lands on steep ceilings (down pass: roof angle 0x40..0x61 or 0x9f..0xc0 while vy < -|vx|; up pass: floor angle 0x1f..0x40 or 0xc0..0xe1 while vy > |vx|): on the ground at that angle in the wall mode, x moved 4px, y moved up 2px, ground speed from vy (half near the edge of the range); in any case vy toward that surface is then cleared.

`diff_object_movement.py` runs ProcessObjectMovement in the Unicorn emulator with the original passes, SetPathGripSensors, sensors and table lookups, on the random tile layers of `diff_collision_sensors.py` (plus tile angles on every threshold), blocks of uniform tiles with every angle threshold on their faces, random and real cosine and sine tables, hitboxes, tolerances and entities on the ground and in the air in every mode, comparing all entity fields and the engine state it leaves: 100000/100000 identical, all instructions reached except padding, two branches that cannot be taken (a ceiling or floor landing state without a sensor hit) and the case of a ground speed of -2^31 (where the walk never starts and the original reads uninitialised sensors). Of 152 deliberately changed constants, conditions and statements, 141 are detected (at 20000 iterations); the other eleven cannot change the result: values ProcessObjectMovement overwrites afterwards (vx and the ground speed after a landing, a wall stop or falling off from the roof, the angle when a wall ends the walk), the sensor offset in the air (always 0), sensors that cannot have hit yet, and a step size or a return that is no longer used. `test_object_movement.cpp` covers the main cases synthetically. Remaining (ObjectTileCollision and ObjectTileGrip: next section): nothing else of the engine's tile collision. No original executable or assets committed.

## ObjectTileCollision and ObjectTileGrip

Static local disassembly of SonicOrigins.exe; portable core `tile_collision.hpp`. ObjectTileCollision (API +0x430, 0x0e39a0) and ObjectTileGrip (API +0x438, 0x0e3360) take the entity, a layer mask (16 bits, layers 0..7 used), a collision mode (0 floor, 1 left wall, 2 roof, 3 right wall; others return 0 and change nothing), a plane, an x and a y offset (16.16) and a last argument: the set-position flag for ObjectTileCollision, the tolerance in pixels for ObjectTileGrip. Both probe one point, the entity position plus the offsets in pixels, and return whether any layer had a hit.

For each enabled layer whose extent contains the point across the mode's direction, up to three tiles are scanned along it: floor from one tile above the point downward, left wall from one tile left of it rightward, roof from one tile below upward, right wall from one tile right leftward, skipping rows or columns outside the layer and empty or non-solid layout words. The floor uses the solid bit 0x1000 (plane 1: 0x4000), the other modes 0x2000 (0x8000). The mask is looked up by the tile id alone (layout word & 0xfff, the plane 0 masks), by the point's column (floor, roof) or row (walls) inside the tile; the surface is the tile position plus the mask entry. The point moves to the surface found and is carried to the next layer, so a later layer searches from it.

ObjectTileCollision takes the first surface that is at or beyond the point in the mode's direction (floor: at or above, left wall: at or left of it, roof: at or below, right wall: at or right of it) and at most 14px away; it does not skip empty mask entries (0xff), which only lie too far away. When the set-position flag is exactly 1 and a layer hit, the entity's y (floor, roof) or x (walls) becomes the surface << 16 minus the offset. ObjectTileGrip ends a layer's scan at the first tile with a mask entry other than 0xff and takes that surface when it is within the tolerance on either side; a hit always sets the position.

`diff_tile_collision.py` runs both routines in the Unicorn emulator on the random tile layers and masks of `diff_collision_sensors.py`, with random layer masks, modes (including invalid ones), planes, offsets, flags and tolerances, and garbage in the unused upper halves of the arguments, comparing the return value and the entity position: 100000/100000 identical for each, all 819 instructions reached. All 49 deliberately changed constants, conditions and statements are detected. `test_tile_collision.cpp` covers the main cases synthetically. With this section the engine's tile collision API (+0x430, +0x438, +0x440) is complete. Remaining (Object collision: next section): the object collision checks. No original executable or assets committed.

## Object collision

Static local disassembly of SonicOrigins.exe; portable core `object_collision.hpp`. The four checks take two entities with their hitboxes (left, top, right, bottom as int16): `self`, the object, and `other`, usually the player, which Box and Platform move. Touch, Box and Platform return 0 (Box: no side) at once when an entity or a hitbox is missing.

The hitbox helper 0x0e2b90 turns a hitbox into 16.16 and mirrors it by the entity's direction (+0x56, byte): 1 swaps and negates left and right, 2 top and bottom, 3 both, 0 leaves it; for other values it writes nothing (so the differential test gives Touch and Box only directions 0..3). CheckObjectCollisionTouch (API +0x410, 0x0e3f90) returns whether both mirrored boxes overlap strictly on both axes. CheckObjectCollisionCircle (API +0x418, 0x0e4080) takes two entities and two radii (16.16): the position difference and the sum of the radii are cut to whole pixels (arithmetic shift), and it returns whether dx^2 + dy^2 < r^2, all in wrapping 32-bit arithmetic.

CheckObjectCollisionBox (API +0x420, 0x0e2f90) has a last argument, set values. The boxes must overlap inclusively (edges touching count). From the centre of `self`'s box it picks the quadrant of `other`'s position (left when x < centre, above when y < centre) and compares the horizontal overlap with the vertical one of that quadrant (both absolute): above left, LEFT (2) when the horizontal overlap is smaller, else TOP (1); below left, BOTTOM (4) when the horizontal overlap is at least the vertical, else LEFT; above right, TOP when the horizontal overlap is at least the vertical, else RIGHT (3); below right, BOTTOM or RIGHT by the same rule. A TOP or BOTTOM hit is dropped when |other x - centre x| exceeds half the summed box widths less 4px; a LEFT or RIGHT hit is kept only when |other y - centre y| is below half the summed box heights less 4px. Only with set values exactly 1 is `other` changed: TOP sets y to `self`'s top minus `other`'s bottom, clears a downward vy and, in tile collision mode 1 (+0x48) off the ground with vy >= 0 (after the clear), lands it (ground speed = vx, angle 0, on ground); LEFT sets x to `self`'s left minus `other`'s right and stops vx and the ground speed when the speed moving in (the ground speed on the ground, negated in collision mode 2, else vx) is positive; RIGHT moves x out to the right edge (only if that is further right) and stops a negative speed the same way; BOTTOM sets y below `self`, clears an upward vy and, in tile collision mode 2 off the ground with vy <= 0, lands it on the ceiling (angle 0x80, ground speed = -vx). The side is returned either way.

CheckObjectCollisionPlatform (API +0x428, 0x0e15d0) mirrors both hitboxes in place by their entities' directions (int16; direction 1 in x, 2 in y, 3 both, any other value not at all; a hitbox passed twice is mirrored twice) and mirrors them back before it returns. It works on the integer pixel parts (high words) of the positions; the position before the frame is (y - vy) >> 16. In tile collision mode 1 it hits when `other`'s bottom is at or below `self`'s top now, was at or above `self`'s bottom before, the boxes overlap strictly in x and vy >= 0: y is snapped onto the top (`self`'s top minus `other`'s bottom, in pixels, plus `self`'s 16.16 y) even without set values, and with set values exactly 1 vy is cleared and an entity off the ground lands (ground speed = vx, angle 0). In any other mode the check runs upside down on `self`'s box mirrored in y: `other`'s top (y - bottom) must have been at or below the mirrored top before and be at or above the mirrored bottom now, with vy <= 0; y is snapped below and with set values exactly 1 vy is cleared and an entity off the ground lands on the ceiling (angle 0x80, ground speed = -vx).

`diff_object_collision.py` runs all four routines in the Unicorn emulator on random entity pairs (positions, fractions, velocities, angles, tile collision and collision modes, directions, ground flags) and hitboxes, including one hitbox passed for both, missing entities or hitboxes, placements just across a platform surface and at a box corner with equal overlaps, comparing the return value, both entities and both hitboxes: 100000/100000 identical for each, all instructions reached except two in Box after the side compare, which a side of 0 would need there; the quadrant compare always gives a side. Of 82 deliberately changed constants, conditions and statements, 79 are detected; the other three cannot change the result (clearing the local vy after a TOP clear, where vy >= 0 holds either way, the RIGHT edge test, never false for overlapping boxes, and the order of the two independent restoring flips). `test_object_collision.cpp` covers the main cases synthetically. Remaining (the player's object collision wrappers: next section): the game functions that check the player against objects. No original executable or assets committed.

## The player's object collision wrappers

Static local disassembly of SonicOrigins.exe; portable core `player_object_collision.hpp` on top of `object_collision.hpp`. Objects do not call the engine's object collision checks for the player directly but through game functions next to the player code, which choose the player's hitbox and add player side effects. They take the player, the object and the object's hitbox, and call the engine through the API table (pointer at 0x142e70150) with the object as `self` and the player as `other`. The player's hitbox is the one at +0x198 when set, else GetHitbox (+0x3b0) of the player's animator (+0x138) with id 0, else the static default hitbox at 0x144000218 (filled at run time). The floor mode is the byte at scene +0x4c34ac (0 floor, 2 ceiling).

Touch: 0x1dff50 (283 callers) returns 0 while the player is a ghost (+0x304), else the engine Touch (+0x410) with the player's hitbox; 0x1dfa70 (40 callers) the same with the default hitbox; 0x1dfee0 (2 callers) takes a hitbox id as its second argument, passes it to GetHitbox and uses that hitbox (or the default), without the override and the ghost check.

Box: 0x1dfe20 (163 callers) returns 0 for a ghost or with the byte +0x2fc set; it copies the player's hitbox, moves the copy's top 6px down while the player is on the ground (+0x50) and calls 0x1dfcb0 with it. 0x1dfcb0 runs the engine Box (+0x420) with set values 1 and acts on the side: top (1) stores the object at +0xb0 and, in floor mode 0, calls the side handler for the top; left (2) and right (3) store it at +0xa0 and +0x98 and end the control lock (+0x2a4) in floor modes 0 and 2; bottom (4) stores it at +0xa8 and, in floor mode 2, calls the side handler for the top (standing upside down). It returns the side (0 for none).

The side handler 0x1e1ca0 (player, object, object hitbox, side; called only for the top) ends the control lock, sets the collision mode (+0x5a) to the floor mode and marks the balance bits for the top; for left and right it only ends the control lock, for bottom nothing; it returns the side, or 0 for other values. Balance bits: the object's x range (its hitbox in 16.16 around its x, mirrored when its direction has bit 0) is compared with the player's x plus each of the five probe offsets +0x254..+0x264; bit i of +0x250 is set when probe i lies inside it, inclusive (bits are only set, never cleared here).

Platform: 0x1dfab0 (47 callers) returns 0 for a ghost, else runs the engine Platform (+0x428) with set values 1 on the player's hitbox (which the engine mirrors in place and back). On a hit it ends the control lock, sets the collision mode to the floor mode, marks the balance bits as above and, in floor mode 0, sets bit 0 of +0x21c (standing on a floor) when the object's vy <= 0; in floor mode 2 bit 1 when its vy >= 0. It returns 1.

`diff_player_object_collision.py` runs all seven functions in the Unicorn emulator together with the original engine checks behind the API table and a GetHitbox stub, on random players and objects near each other (velocities, ground and tile collision state, directions 0..3 (the platform any), probes inside and outside the object, previous objects in the side slots, the hitbox override, a missing animator hitbox, ghost and box flags, every floor mode, missing objects or object hitboxes, placements just across a platform surface), comparing the return value, the player and object fields, the four side slots and all four hitboxes: 100000/100000 identical for each, all 421 instructions of the functions reached. Of 53 deliberately changed constants, conditions and statements, 51 are detected; the other two cannot change the result (taking the animator hitbox again when the override and the animator hitbox are both missing, and returning the bottom side through the default case). `test_player_object_collision.cpp` covers the main cases synthetically. Remaining (Player_Hurt and Player_CheckHit: next section): damage, then the badnik touch check (0x1dffe0). No original executable or assets committed.

## Player_Hurt and Player_CheckHit

Static local disassembly of SonicOrigins.exe; portable core `player_hurt.hpp` (with the state-slot setter of `player_state_air.hpp`). Player_CheckHit (0x1de910, 119 callers; player and entity) does nothing and returns 0 while the player's state (+0xf0) is State_Hurt (0x1eaa20), the death state 0x1e7ac0 or the drowning state 0x1e7f80, or the invincibility (+0x1c4) or blink timer (+0x1cc) runs; otherwise it sets vx to -2px when the player's x is at or left of the entity's, else +2px, calls Player_Hurt without force and returns 1. 0x1e36a0 (8 callers) is Player_Hurt with force 0.

Player_Hurt (0x1e3360; the player and a force-kill byte) picks a damage kind. A sidekick (+0x20c) is only knocked back (kind 1). For the player the engine looks up its slot (API +0x40) and the entity at the player count (Player static +0x1174) plus that slot (API +0x38), before anything else: a shield value (+0xe8, signed byte) of 5 or more is reduced modulo 5 (kind 1); otherwise, if that entity is of the Shield class (the id at *0x143db5a70), the shield becomes 0 and the entity is reset (API +0x60, class 0; kind 1); otherwise the player loses its rings (+0xd0; kind 2) or, with none (rings <= 0), dies (kind 3). The player's flag in the "got hit" array (Player static +0x1298, by player id +0x196) is set to 1 if it was 0. Then the next air and ground states (+0x100, +0x110) are cleared through the slot setter (so a slot with a higher or locked priority keeps its state), the player's cool bonus (scene +0xc33c4, by player id) drops by 1000 when positive, and a nonzero force byte makes the kind 3.

Kinds 1 and 2: State_Hurt is set (priority 0), the hurt animation 0x16 is started (API +0x388 with the animator +0x138, no force, frame 0), vy becomes -4px in floor mode 0 or +4px in floor mode 2 (unchanged otherwise), the player leaves the ground, its tile collision mode becomes scene +0x4c34a8 and the blink timer 120; under water (+0x1dc) vx and vy are halved (arithmetic shift). Kind 1 then plays the hurt sound (Player static +0x125c). Kind 2 drops the rings through 0x1ee8c0 when the hyper ring (+0xe4) is set, else 0x1eea60 (both with the position, the ring count and the bytes +0x59 and +0x57), clears the hyper ring and the rings, sets +0xdc to 100, clears +0xe9 in game mode 3 (scene +0) and plays the ring loss sound (+0x125a). Kind 3 only sets the death flag +0x2fc to 1 (the player update handles the death; the box checks ignore a player with it set). Every kind ends by setting the slot +0x120 to 0x1e31d0. Sounds go through API +0x4d0 with loop 0 and priority 0xff.

`diff_player_hurt.py` runs the three routines in the Unicorn emulator with the original slot setter, stubs for the engine calls and the two ring loss routines, on random players (states including the three excluded ones, timers, shields from -128 to 127, rings, hyper ring, sidekick, underwater, slot priorities including locked ones), entity slots and classes, statics and scene values, comparing every player field, both arrays, the return value and the order and arguments of all calls: 100000/100000 identical for each, all 210 instructions reached. All 56 deliberately changed constants, conditions and statements are detected. `test_player_hurt.cpp` covers the main cases synthetically. Remaining (Player_CheckBadnikTouch: next section): the badnik touch check.

**State_Hurt** (0x1eaa20, the state Player_Hurt sets; `state_hurt` in `player_hurt.hpp`). In the air the collision mode (+0x5a) becomes the gravity flag (scene +0x4c34ac), the camera (+0x130, if any) holds its vertical dead zone at 32 px (+0xbc 1, +0xb8 0x200000), the player falls by 0x3000 a frame (0xf00 under water, +0x1dc; with the flag 2 upwards, with any other flag not at all; the hurt has nulled the gravity slot +0x120, so this is the only gravity), +0x1ac counts up and +0x1d4 is cleared. On landing +0x1ac is cleared, the state becomes State_Ground (0x1ea160) with priority 0, the ground speed (+0x34) loses 2 px a frame towards zero from an x speed beyond ±2 px (else it is 0), +0x1d8, +0x2a4 and +0x1d4 are cleared and the gravity slot is Gravityfalse (0x1e31a0) again. `diff_player_state_hurt.py` runs it in the Unicorn emulator with the original slot setter on random players (air or ground, speeds at and around ±2 px, under water, the flag 0, 2 or another, a camera or none, locked slot priorities): 20000/20000 identical; all 18 deliberately changed constants, conditions and statements are detected; `test_player_hurt.cpp` checks it too. No original executable or assets committed.

## Player_CheckBadnikTouch

Static local disassembly of SonicOrigins.exe; portable core `player_badnik.hpp` on top of `object_collision.hpp`. Player_CheckBadnikTouch (0x1dffe0, 112 callers; player, badnik, badnik hitbox) returns whether the player touches the badnik; the caller then decides between destroying it and hurting the player.

Amy (character +0x1a8 == 8) first runs the hammer check 0x09d600 (badnik, hitbox, out = null): when the badnik is on screen (API +0x88 with its position and range 0), the active-entity iterator (API +0x18) walks the class of Amy's hammer objects (the id at *0x1428bdcd0, 0 when that is null); the first whose animator hitbox (GetHitbox of +0x70, id 0) touches the badnik (engine Touch +0x410, badnik first) records the badnik's slot (API +0x40) in its hit list (+0x98, 16-bit slots, count +0xd8: appended unless already present, nothing when the count is not below 32 as an unsigned value), is given back through `out` when that is set, ends the iteration (API +0x28) and the check returns 1.

Then a ghost (+0x304) touches nothing. The player's hitbox: when the entity at the player count (Player static +0x1174) plus the player id (+0x196) (API +0x38) is of the Shield class (*0x143db5a70) in its insta-shield attack (state +0x68 = 0x1f3ac0), a copy of the insta-shield hitbox at Player static +0x115c, each value halved (toward zero) when +0x1e8 is set; else for Amy in the animations 0x46 and 0x47 her animator's hitbox 2 (GetHitbox of +0x138, id 2; null stays null and then touches nothing); else the usual player hitbox (+0x198, GetHitbox id 0, the default at 0x144000218).

Super forms (+0x3a4 nonzero), when the badnik is on screen: for each entry of the Zone's class list (Zone static +0x8a0: signed 16-bit count; +0x8a4: 16 bytes each, class id, then flags for form 2, form 3 and super flicky targets) with the badnik's class (+0x3e): in form 2 with its form 2 flag (form 3: form 3 flag) the check returns 1 at once. With the target flag the badnik is entered in the super flicky target table (Zone static +0x10a4, 128 entries of 0x20 bytes: slot, class, active, hitbox, x, y, a word): the first entry with the badnik's slot refreshes its hitbox, position and word (8) when the class matches and it is active (left alone when inactive), and is cleared (slot -1, word 0xffff, the rest 0) when the class differs, the scan going on; otherwise the first free entry (slot -1) takes the badnik inactive. The slot is looked up once more (unused). Then the iterator walks the super flickies (class *0x143fba590, its hitbox at that static +0x10): one in the attacking state (+0x60 = 0x317bf0) with timer +0xc0 at 0 and a target (+0xc4 not -1) whose entry is active: if the entity in the entry's slot still has the entry's class, the check returns 1 when the flicky's hitbox touches the entry's stored hitbox placed on the badnik; otherwise the entry is cleared and the flicky gives up (target -1, timer 0x78, +0xc8 0). Without a hit the next class entry follows. Finally the engine Touch of the badnik with its hitbox against the player with the chosen hitbox gives the result.

`diff_player_badnik.py` runs the check in the Unicorn emulator together with the original hammer check and engine Touch, with stubs for the on-screen test, the iterator and its break, GetHitbox, GetEntitySlot and GetEntity, on random players (Amy and others, hammer animations, ghost, override, missing hitboxes, every super form), badniks, Shield entities (with an attacking insta-shield placed on the badnik's edge, halved or not), three hammers with hit lists (including the badnik's slot, full and negative counts), four super flickies, class lists with negative counts, and target tables (free, matching, stale, full, free only at the end, negative slots other than -1), comparing the return value, every entity field, the hitboxes, the target table and the order and arguments of the engine calls: 100000/100000 identical, all instructions reached except the store through `out` (null from this caller). Of 64 deliberately changed constants, conditions and statements, 62 are detected; the other two swap the two sides of a Touch check, which is symmetric. `test_player_badnik.cpp` covers the main cases synthetically. Remaining (Player_CheckBadnikBreak: next section): what happens once the badnik is touched. No original executable or assets committed.

## Player_CheckBadnikBreak

Static local disassembly of SonicOrigins.exe; portable core `player_badnik_break.hpp` on top of `player_badnik.hpp`. Player_CheckBadnikBreak (0x1dd0d0, 38 callers; player, badnik, destroy) is called after Player_CheckBadnikTouch and decides whether the touched badnik breaks or the player is hurt; it returns 1 when it breaks.

The player attacks in the animations 0x14 (rolling) and 0xf or while invincible (+0x1c4). Super forms (+0x3a4 nonzero): for each entry of the Zone's class list with the badnik's class, form 2 with the entry's form 2 flag (form 3: form 3 flag) breaks it; the badnik's slot is looked up (API +0x40, unused); with the target flag the iterator (API +0x18) walks the super flickies, and one in the attacking state with timer 0 and a target whose entry is active either breaks the badnik, when the entity in the entry's slot (API +0x38) still has the entry's class and the flicky touches the entry's hitbox placed on the badnik (engine Touch; then the entry is cleared and +0xc8 set to 0), or, when the class differs, just clears the entry; in both cases the flicky gets timer 0x78 and target -1. A flicky that misses leaves everything alone.

Amy (character 8) runs 0x09d950 with the badnik's slot instead: the iterator walks her hammer objects (class *0x1428bdcd0, 0 when null), and one whose hit list (+0x98, count +0xd8) holds the slot ends the iteration (API +0x28) and breaks the badnik; this replaces any super form result. Her hammer sound is used when that is so or in the animations 0x46 and 0x47. Without such a break the character decides: Sonic (1) also attacks in 0x46 and remembers whether he is in the state 0x1eba50; Tails (2), unless already attacking, in 0x4b..0x4e, but in floor mode 0 (scene +0x4c34ac) only from below (player y greater than the badnik's) and in floor mode 2 only from above (smaller); Knuckles (4) in 0x4a and 0x47; Amy in 0x47 and 0x46.

In the scene mode 4 (+0x4c3510) nothing breaks while the setting at *0x142e70188 +0x3c is 0. A player that does not break the badnik is hurt, unless in the hurt, death or drown state, invincible, blinking (+0x1cc) or with +0x368 set: vx becomes -2 px when its x is not past the badnik's, else +2 px, and Player_Hurt (0x1e3360) runs, forced in mode 4 with sub-mode (+0x4c3534) 8; the result is 0.

A break: Rand(0, 0x20) chooses one of the animal types (Animals static +8, index r >> 4), and an animal (data: that type + 1), an explosion (data 1, the Zone's draw group from +0x25f at +0x57) and the sound (Amy's hammer at Player static +0x128e, else the Explosion static +0x10) follow. Unless a super form or hammer broke it, the player bounces: in floor mode 0 falling (vy > 0) the speed is reflected when above the badnik, else slowed by 1 px; rising and below, slowed by 1 px; floor mode 2 mirrors this. The scorer is the player in game mode 3 (scene +0), else the player in slot 0. A score bonus (data null, draw group, its +0x70 the scorer's combo +0x210) follows; a combo of 0..15 (unsigned) gives 100, 200, 500, 1000 ... and 10000 at 15 through Player_GiveScore (0x1e2fb0: a sidekick's score goes to slot 0; capped at 9999999; at the extra life score +0xe0 the extra life 0x1e2d90, and that score moves up past the score in steps of 50000), and a combo below 15 counts up. With destroy 1 a scorer that is no sidekick counts the badnik (+0x390), a Cyclone (class found by name, API +0xd8) in +0x398 and a kill in the state 0x1eba50 in +0x394; the badnik is reset (API +0x60) and its +0x54 set to 0xff. In mode 4 sub-mode 0xb unlocks achievement 0x84 (API +0x608 when present) and sub-mode 8 sets the scene flag +0x4c352c.

`diff_player_badnik_break.py` runs the check in the Unicorn emulator together with the original hammer check, Player_GiveScore and engine Touch, with stubs for the other engine calls, Player_Hurt and the extra life, on random players (every character, attack animations, states, timers, super forms, combos from -1 to 20, scores near an extra life and the cap, sidekicks, a leader in slot 0 or the player itself), badniks, hammers with hit lists holding the badnik's slot (also just past the count), Tails' tail attack level with the badnik, scores landing exactly on an extra life step, super flickies with live targets, class lists, target tables, scene modes, floor modes and statics, comparing the return value, both players, every entity, the spawned objects, the target table, the scene flag and the order and arguments of all calls: 100000/100000 identical, all 584 instructions of the three routines reached. Of 103 deliberately changed constants, conditions and statements, 102 are detected; the other one treats every negative flicky target like -1, where the original would read before the start of the target table. `test_player_badnik_break.cpp` covers the main cases synthetically. Remaining (player input: next section): the input states that feed the player's controls. No original executable or assets committed.

## Player input

Static local disassembly of SonicOrigins.exe; portable core `player_input.hpp` on top of the state-slot setter of `player_state_air.hpp`. The player's input state slot (+0x290, run every frame) fills the control fields up, down, left, right (+0x2a8..+0x2b4), jump press (+0x2b8) and jump hold (+0x2bc) from the engine's controller tables: per controller id (+0x2a0, valid 0..4) twelve buttons of 0xc bytes (down at +0, pressed at +4) at *0x142e70198 (stride 0x90) and the stick's four directions in the same layout at *0x142e701a0 (stride 0x48). The three input states below also store their name for the engine's debug view at 0x142e8c1d0, which the core leaves out.

- 0x1e42a0, player 1: for a valid controller each direction is the button's down value ORed with the stick's; left and right both exactly 1 clear both. Jump press: any of A, B, C (+0x34, +0x40, +0x4c) pressed; jump hold: any of them down. In game mode 1 (scene +0) the button pressed at +0x64 (exactly 1) plays the sound at Player static +0x127e; before it, when *0x143db5688 +0x20 is 0, the predicate 0x1df450 is called and its result ignored. Then the parked state 0x1e4590 runs.
- 0x1e43f0, a second human player: for a valid controller the engine is asked whether it is connected (API +0x588). Connected, the controls are read as for player 1, with X (+0x54/+0x58) jumping too; any direction or jump hold (a press alone does not count) resets the idle counter at Player static +0x121c, otherwise it counts up and stays under human control below 600. Unplugged or idle for 600 frames, the input state becomes the sidekick AI 0x1e3a90 and the controller is unassigned (API +0x580 with -1).
- 0x1e4590, the parked state: debug mode starts on controller 1 when the setting *0x142e70188 +0x34 is 1, the player is not in the state 0x1ec280, controller 1's X is pressed (exactly 1) and the game mode is not 2: the class becomes DebugMode's (*0x143db54c8), vx, vy and +0x34 are cleared, the draw group comes from Zone static +0x261, animation 7 is set (forced, frame 0), API +0xb0 is called with 1, jump press and hold are cleared, the saved input state is restored (0x1e46c0), +0x5d becomes 1, +0x54 2 and DebugMode static +0x2230 1. Whatever happened, player id 0 (+0x196) sets Player static +0x12cc to 1.
- 0x1e4250 (122 callers; player, park): clears the six control fields; when parking, saves the 16-byte input slot to +0x378 unless it already holds the parked state, then sets the parked state with priority 0 (refused, as always, by a slot with a higher priority or locked with 0xff).
- 0x1e46c0 (47 callers): when the saved state is one of the sidekick AI states 0x1e3a90, 0x1e3f30, 0x1e4030 or 0x1e4110, sets +0x1ac to -15 and the input state to 0x1e4110; otherwise copies the saved slot back whole.
- 0x1df450 (42 callers): whether the player can act: of the Player class (Player static +0), the flag +0x2fc clear and not in one of the states 0x1e7bf0, 0x1e7ac0 (death), 0x1e7f80 (drown), 0x1ea790, 0x1e89e0, 0x1eb890, 0x1ec280.

`diff_player_input.py` runs all six routines in the Unicorn emulator with the original slot setter and stubs for the engine calls, on random players (controller ids including invalid ones, states, input and saved slots with every priority, garbage in the rest of the entity), controller and stick tables (all quiet, left and right exactly 1 from buttons and stick), idle counters around 600, game modes, settings and statics, comparing every modelled player field, the statics and the order and arguments of all engine calls: 100000/100000 identical for each, all 298 instructions reached. Of 77 deliberately changed constants, conditions and statements, 76 are detected; the other one reads X from the player's own controller instead of controller 1 in the debug entry, the same since that requires controller 1. `test_player_input.cpp` covers the main cases synthetically. Remaining (the sidekick AI: next section): the AI input states 0x1e3a90, 0x1e3f30, 0x1e4030 and 0x1e4110. No original executable or assets committed.

## The sidekick AI

Static local disassembly of SonicOrigins.exe; portable core `player_sidekick.hpp` on top of `player_input.hpp`. Without a second human player the sidekick's input state slot (+0x290) runs one of four AI states; the leader is the player in slot 0 (API +0x38). Every state ends, except where noted, by checking whether a second player joins (0x1df700): outside game mode 1, for a valid controller (+0x2a0 at most 4) and while Player static +0x1220 is 0, any held direction, A, B, C or X (the down values, not the presses) or stick direction makes the input state 0x1e43f0 (player_input.hpp).

- 0x1e2a80, delayed inputs: six 16-bit shift registers at Player static +0x1178 (up, down, left, right, jump press, jump hold) take the low 16 bits of the leader's control fields, ORed in after a shift by one; while the leader hangs from the sidekick (state 0x1e69b0) all but up keep only the new value (shifted to bit 15). Unless the sidekick waits in the catch-up state, its six controls are the registers' bit 15, the leader's input of 15 frames before. When the leader can act (0x1df450), its position goes into a ring of 16 positions (+0x118c, write index +0x1188) and both indices (read +0x1184) move on, modulo 16; the target (+0x120c, +0x1210) is the leader itself when in the air with +0x1e0 equal to 1, else the position at the read index. A leader that cannot act leaves the ring alone and the target is the newest position kept.
- 0x1e3a90, following: after the delayed inputs, a flying sidekick (0x1e80b0, 0x1e8540) carrying the leader copies the leader's controls as they are. Otherwise, with a leader of the Player class: on ground flat for the floor mode (the compare of the angle +0x28 rounded with the angle less the floor mode's quarter turn holds only for an angle whose low five bits are 0 in a floor mode that is a multiple of 4), a delayed left (exactly 1) is dropped when more than 8 px left of the leader and not moving right, a right the other way round. Unless the leader is carried, the target x is used, 32 px behind a leader on the ground (+0x1e0 or +0x50 exactly 1) slower than 2 px per frame (behind: opposite to its facing in floor mode 0, mirrored in floor mode 2). At least 48 px to one side of the target the sidekick holds that direction alone. Moving (ground speed +0x34 nonzero) and facing toward the target, it is nudged by the collision-checked move 0x1402d61d0 with (+-0xc0 * Sin256(angle), 0xc0 * Sin256(angle)) (API +0x160, called twice) and keeps only the position it gives: vx, vy, +0x50 and +0x78 are restored. Then the jump: pushing (animation 0x15) counts the jump timer (Player static +0x1214) up, restarting when the leader pushes the same way; more than 32 px below the target counts it up as well; each holds jump until 30 (pushing) or 64 frames, when an on-ground sidekick (+0x50 exactly 1) presses jump unless it already holds it, holds it, +0x2c0 is cleared and the timer restarts. Otherwise the timer is 0. A control lock (+0x2a4 positive) with a ground speed under 0.5 px on the floor or the roof (collision mode +0x5a 0) starts the AI spindash.
- 0x1e3f30, spindash part 1: clears the six controls; off the floor and the roof (collision mode other than 0 and 2) back to following (without the join check). With the control lock run out, on the ground and slower than 0x4000: the ground speed becomes 0, part 2 starts with the jump timer at 1 and, unless already rolling (animation 0x14), the sidekick crouches (down) facing the target (left when the target is not to its right).
- 0x1e4030, spindash part 2: not on the floor, back to following (without the join check). For 64 frames of the jump timer it holds down and presses jump every 16 frames, then releases both, clears the timer and follows again.
- 0x1e4110, catch-up (started by the restore 0x1e46c0 with +0x1ac at -15): after the delayed inputs, a leader 48 px away or more (the 16-bit pixel difference) clears +0x1ac and +0x1b0 and the sidekick follows. Otherwise any control of the leader turns a timer at or below 0 into its negation (15 when that is not positive); a positive timer counts down, and reaching 0, like flying with the leader (0x1e8540), the sidekick follows again.

`diff_player_sidekick.py` runs the six routines in the Unicorn emulator with the original predicate 0x1df450 and slot setter, and stubs for GetEntity, Sin256 (a random table) and the move (which shifts the position and scrambles the fields the caller restores), on random sidekicks and leaders near each other (distances on the 8, 32 and 48 px thresholds, angles on the quadrant edges, every floor mode, directions, ground speeds on the 0.5 px, 2 px and 0x4000 thresholds, -2^31, states, animations, controls, control locks, collision modes, catch-up timers, input slot priorities, garbage in the rest of the entities, a catch-up state with controls other than 0 and 1, a leader exactly 8 px away), the input and position history (also a whole ring on the 48 px and 32 px thresholds), its indices, the target, the jump timer around 30 and 64, the join flag and controller tables, comparing both entities, the Player static and the order and arguments of all calls: 100000/100000 identical for each, all 618 instructions reached. Of 141 deliberately changed constants, conditions and statements, 137 are detected; the other four cannot change the result: two other floor mode shifts in the flat-ground compare (it still holds only for floor mode multiples of 4), testing d <= 0 where d is not 0, and an arithmetic instead of a 16-bit pixel distance (equal for 32-bit positions). `test_player_sidekick.cpp` covers the main cases synthetically. Remaining (player physics: next section): the physics values the movement states use. No original executable or assets committed.

## Player physics values

Static local disassembly of SonicOrigins.exe; portable core `player_physics.hpp`. 0x1e5670 (20 callers) loads the player's movement fields from the character's table: +0x220 top speed, +0x224 acceleration, +0x228 friction, +0x22c air acceleration, +0x230 (not named yet), +0x234 deceleration, +0x238 roll friction, +0x23c roll deceleration (always 0x2000), +0x240 gravity, +0x248 jump strength, +0x24c jump cap; +0x244 is left alone.

- The tables are not data of the rsdk or the executable's data sections: the Player static's initialiser 0x1d8270 (reached from 0x1d7f2e) writes them, at Player static +0x4 for Sonic, +0x164 Tails, +0x2c4 Knuckles and +0x624 Amy (character id +0x1a8 1, 2, 4, 8; any other value uses Sonic's). Each holds eight rows of eight values (top speed, acceleration, air acceleration, +0x230, deceleration, roll friction, jump strength, jump cap), row = underwater | super << 1 | speed shoes << 2, and three competition rows at +0x100 (normal, speed shoes, slowed down). Sonic, Tails and Amy share the normal rows; Knuckles jumps with 0x60000 (0x30000 underwater) and has a deceleration of 0x8000 in his last row. The core holds them as constants.
- Outside game mode 3: underwater (+0x1dc nonzero) picks the underwater rows with a gravity of 0x1000 (0x2000 when slowed down, +0x1c8 negative), else 0x3800 (0x5800 slowed down). The super form (+0x1f4 equal to 2) picks the super rows and the friction is the acceleration shifted right by 2; speed shoes (+0x1c8 positive) pick the shoes rows with a shift of 1 instead; otherwise the friction is the acceleration. Floor modes 1 and 2 negate the gravity. Slowed down, all but friction, jump strength and jump cap are halved (arithmetic shift). With +0x1e8 equal to 1, top speed and jump strength and cap lose an eighth, acceleration and air acceleration a sixteenth.
- Game mode 3 (competition): gravity 0x3800. With scene flag +0x4c33f0 bit 3 the normal row 0 is used and every field, gravity and roll deceleration included, is multiplied by 1.25 with speed shoes and 0.75 slowed down (float, truncated); otherwise the competition row, all multiplied by 1.5. Underwater, super and the floor mode play no part there.

`diff_player_physics.py` first runs the initialiser in the Unicorn emulator (over zeroed and random memory) and compares the four tables with the core's constants: identical. Then it runs 0x1e5670 on random players (character ids including invalid ones, speed shoes, underwater, super states and +0x1e8 values including extremes, random old field values, garbage in the rest of the entity), game modes, floor modes and scene flags, half with the real tables and half with random ones (so the scaling also overflows), comparing all twelve fields: 100000/100000 identical, all 273 instructions reached. Of 83 deliberately changed constants, conditions and statements, 82 are detected; the other drops the core's out-of-range case of the float conversion, which the compiled cast handles the same way on x86. `test_player_physics.cpp` covers the main cases synthetically. Remaining (Player_Create and Player_Update: next section): the routines that set a player up and drive it every frame. No original executable or assets committed.

## Player_Create and Player_Update

Static local disassembly of SonicOrigins.exe; portable cores `player_create.hpp` and `player_update.hpp`. Both reach the engine and the subroutines that are not part of them through an engine interface, so a port supplies them (the physics is `player_physics.hpp`, the input and sidekick states `player_input.hpp` and `player_sidekick.hpp`, the movement and collision the earlier sections).

**0x1e0730, Player_Create.** With settings +0x2c equal to 1 it only shows Sonic's sprite set (Player static +0x123c, animation 0, forced) and makes the character 1. Otherwise:

- +0xcc takes the byte at 0x143db8c92 and +0x196 the entity slot (API +0x40).
- Per character (+0x1a8): Tails (2) takes the sprite sets at Player static +0x1240 and +0x1242 (his tails), +0x214 0x10000, the ability state 0x1dc370 even in competition, is moved 4 px down and gets +0x268 0x100000. Knuckles (4) +0x1244, 0x50000, ability 0x1dbb80, 0x140000. Amy (8) +0x1246, 0x20000, ability 0x1db9d0, 0x110000 and 3 px down when the qword at 0x143fb9178 is set. Any other value is Sonic: +0x123c, 0x50000, ability 0x1dbdc0, 0x140000; with scene +0xc2cb4 bit 2 also the slot +0x2d8 state 0x1dddb0 and the frames 1 to 4 of animations 0xd and 0xe overwritten (0x52 bytes each, API +0x3a8) with frames 0 to 3 of animations 0x4b and 0x4c. Except for Tails a second sprite set +0x192 of 0xffff. In competition (game mode 3) without scene flag +0x4c33f0 bit 3 the ability state is not set.
- Common values: +0x254 0xa0000, +0x258 0x50000 (as a qword), +0x260 -0x50000, +0x264 -0xa0000, +0x54 2, +0x48 from scene +0x4c34a8, visible, the draw group +0x57 from Zone static +0x260, scale 0x200 both ways, and the ground state 0x1ea160 unless scene +0x4c3410 is 2.
- Input: the controller +0x2a0 is the slot plus 1 (a byte). With a second player in settings +0x26 outside competition the device is assigned (API +0x580 with -1), the input state is the catch-up state 0x1e4110 and +0x20c becomes 1, except with setting 1 in two-player mode (game mode 2), where the input slot is left alone; else the input state is player 1's 0x1e42a0. The controller's stick dead zone (stick table +0x3c) is set to 0.3.
- Carried over from the Player static: the rings +0x1224 (then 0) and +0x1228 (then 100) into +0xd0 and +0xdc; bit 6 of the flags +0x122c into +0xe4 and cleared; flags from 0x80 up (signed) enter the state 0x1ebec0 and drop bit 7; a rest from 5 up is taken modulo 5; a nonzero rest is the shield +0xe8 and the shield is restored (0x1e3040). The flags end as 0. Lives +0xd4, score +0xd8 and the next extra life score +0xe0 come from +0x1230..+0x1238; in game mode 2 lives are 1, score 0 and the next life at 50000; in game mode 3 the score is 0 and the next life at 50000. The next life score then moves up in steps of 50000 past the score.
- Finally the collision layers +0x58 from Zone static +0x240, +0x5b 3, animation 0 of the sprite set (forced), the physics (0x1e5670), +0x178/+0x17c 0x60000/0xa0000 (0x40000/0x60000 with +0x36c set), +0x180 0xc0000 and a copy of the input slot at +0x378.

**0x1ed450, Player_Update.** Every frame, in this order:

- Clears the byte 0x143db8c93. Unless the state is 0x15fa20, direction bit 1 follows floor mode 2. A player in slot 0 (+0x196) clears Player static +0x12cc. The parked input slot +0x280 and the input slot +0x290 run (each decrementing a running timer).
- A sidekick (+0x20c equal to 1) while the player in slot 0 is of the Player class: within the screen centre plus 96 px in both directions (screen +0x96010/+0x96014 around +0x96000/+0x96004; the distance by the sign of the wrapped difference) Player static +0x1218 is cleared, else counted up; at 240 frames it restarts and the sidekick respawns: state 0x1ea790, +0x300 set, position (-64, -64) px, +0x308 0, slots +0x100 and +0x110 cleared, input state 0x1e2a80 (the delayed inputs), scale 0x200, vx, vy, ground speed and +0x48 0, +0x5b bit 2 cleared, blink timer 0, visible, +0x1c0 0.
- The camera entity +0x130: with +0x1d0 positive it counts down and at 0, or moving right at least screen right less 32 px, or moving left at most screen left plus 32 px, the camera enters state 0x1c2280; else, unless looking up or crouching, its look offset +0xb0 moves 2 toward 0.
- Invincibility +0x1c4 counts toward 0; reaching it restores the shield and, unless a sidekick in game mode 1, starts music 1 (0x1d6e70 with 1, 1) when no player (entity iteration, API +0x18) is invincible any more. Speed shoes +0x1c8 likewise: at 0 the physics are reloaded and, when no player has shoes left, music 2 in scene +0x4c3408 mode 3, else the music static's slot +0x288 runs; a slow-down (negative) reaching 0 reloads the physics. In competition the end of either sets +0xe9 to 4 with rings, else 0.
- The blink timer +0x1cc counts down outside the hurt state, the player visible when its bit 2 is clear; a negative timer counts up and keeps it visible. Character 0x20 outside its state 0x1eb880 with +0x304 clear clears Player static +0x1290 and +0x1294. +0x368 counts down. The super form handler (0x1df7d0) runs.
- Tails outside flight clears his flight acceleration +0x244. Super Amy (+0x1f4 2, +0x3a4 1) pressing button 8 when 0x14009d5f0 allows it and not in one of four states (list at 0x140b93d68): from animations up to 4 and 0x19/0x1a animation 0x48 and state 0x1ea720 start (+0x3b9 cleared); from 5..0xf, 0x14, 0x15, 0x30 and 0x46 the hammer is queued (0x14009da10).
- Plane switching: +0x2fc is set when +0x218 or +0x21c was 3, both are cleared. When the collision layers share a bit with Zone static +0x254: the tile layer of +0x246 (API +0x3d8) is scrolled to minus +0x26c and +0x270 (integer pixels). Two tile probes at the hitbox's bottom (API +0x430 with +0x254 at left + 1 px, then at right - 1 px; the hitbox from API +0x3b0, read three times): no hit and +0x78 other than Zone +0x246 adds the layers +0x250. Otherwise the player is moved by the change of +0x274/+0x278 against +0x26c/+0x270 (when not zero, 0x1402d61d0), probed again with the layers +0x250, and on a hit (or +0x78 equal to Zone +0x244) a positive +0x18 of that tile layer with +0x50 nonzero removes the layers +0x250.
- With +0x300 set the state becomes 0x1ea790 again and the gravity slot 0x1e31d0. With +0x1ec set outside state 0x1ec280: in the air or ground state that state is entered; otherwise entity slot 9 is reset (API +0x60), +0x1ec cleared, the super sound stopped (API +0x4d8 with Player static +0x127a), +0x1f4 becomes 3 and the physics are reloaded. The state runs, except state 0x1e89e0.
- A Player-class entity with +0x1f0 clear: +0x250 at least 0 becomes 0, +0x1e4 0; with +0x3ac clear +0x1e0 takes +0x50 and the object movement runs (API +0x440, or 0x2c07f0 with the byte 0x14285ab3c set) with the hitboxes +0x198/+0x1a0, taking them from the animator's boxes 0 and 1 when +0x198 is empty (and emptying it again), then the layers +0x254 are removed. On the ground (+0x50 equal to 1) +0x21c gets bit 0 in collision mode 0 and bit 1 in mode 2.

`diff_player_create.py` runs 0x1e0730 in the Unicorn emulator with the original slot setter, the physics and shield restore patched to return and the engine API stubbed (GetFrame returns random frames, whose copies are checked), on random players (characters including invalid ones, slots, slot priorities, garbage in the rest of the entity), settings, game modes, scene and zone values and Player static values (the shield flags around bits 6 and 7 and the modulo, scores around the 50000 steps): 100000/100000 identical, all 336 instructions reached. `diff_player_update.py` runs 0x1ed450 with the original slot setter and runner, every subroutine and state callback patched to return and the engine API stubbed (the entity iteration over random other players and the player itself, random tile probe results, random hitboxes, a POM that changes the ground flag), on random players (state callbacks and priorities, timers on 0, 1 and -1, cameras, sidekicks on the screen box edges and in their last off-screen frame, super Amy on the hammer button with every animation class, layers sharing only bit 7), statics, zone layers and screens: 100000/100000 identical, 674 of 676 instructions reached (the other two handle a missing Player static). Of 94 and 169 deliberately changed constants, conditions and statements, 91 and 161 are detected. The other three create mutations cannot change the result, since the flags are never negative after their mask (an arithmetic shift for bit 6, the modulo without its guard, > 0 instead of != 0); the other update mutations cannot either (a decrement tested for <= 0 instead of == 0 where it cannot go below, the integer x as a 16-bit or 32-bit shift, the negated wrapped distance, +0x250 > 0 instead of >= 0, the layers reread instead of saved). `test_player_create.cpp` and `test_player_update.cpp` cover the main cases synthetically. Remaining (the super form: next section): the super form handler 0x1df7d0 and the palette cycles it drives. No original executable or assets committed.

## The super form

Static local disassembly of SonicOrigins.exe; portable core `player_super.hpp`. The super state +0x1f4 is 2 while super, 3 for the frame of turning back, 4 while the colours fade back and 0 again when they are normal. The palette position +0x208 (a signed byte) walks over the character's colour table, timed by +0x204; +0x3a8 is the hyper flag (Sonic's other table and limits).

- 0x1df7d0, run by Player_Update every frame: with a super state other than 0 the character's palette cycle advances (Sonic 1, Tails 2, Knuckles 4, Amy 8; others none). Super with settings +0x3c set: +0x1f8 counts down and keeps the invincibility +0x1c4 at 60; at 0 it restarts at 60 and a ring (+0xd0) goes, and with no rings left (cleared to 0) the player turns back. With settings +0x3c clear the super form ends at once unless the qword at 0x143fb9120 is set. Turning back: +0x3a4 cleared, the character's ability state again (as in Player_Create), and when no player of the Player class is still super (entity iteration), neither qword 0x143fb9120 nor 0x143fb9178 is set, settings +0x3c is set and the music static's +0x258 is negative, the music slots are reset (0x1d5820: ResetEntity on slots 0x28..0x2f) and the music fades (0x1d4d00 with 0.0175). Sonic without +0x1e8 gets his normal sprite set back (Player static +0x123c) and his current animation restarted, forced, at its frame (frame 0 for animation 0). Invincibility ends, a shield comes back (0x1e3040), the state becomes 4 and the physics are reloaded.
- The palette cycles (player, unused, apply); with apply 0 they advance, otherwise they write the current colours with SetPaletteEntry (API +0x278: bank, index, colour) into bank 0 and, when the object at 0x143db5258 exists with +0x4d4 clear, bank 1 (each bank its own table). The indices are the low bytes of Player static dwords.
  - 0x1ece50 Sonic: super: steps of 3 every 2 frames below position 0x12, then every 7 (hyper 5), from 0x1e (hyper 0x36) back to 0x12. Fading (state 4 only): steps of -3 every 4 frames; above 0 a hyper position is held at most 0x12; at or below 0 the cycle ends (position, state and hyper 0). Colours from +0xbd8/+0xbe0 (hyper +0xbe8/+0xbf0) at position 0..2 to indices +0x784, +0x788, +0x78c.
  - 0x1ed1d0 Tails: d is 1 when the object at 0x143fb8e68 exists with +0x78 set. Super: steps of 3 + d every 12 frames (8 with d), from 0x12 (0x18 with d) back to 0, with d after a 16-frame pause. Otherwise (any other state) steps of -3 - d every 8 frames until the cycle ends. Colours +0xcd0/+0xcd8 to +0x79c..+0x7a4, and with d a fourth colour of bank 0 to +0x7a8.
  - 0x1ecc60 Knuckles: super: steps of 3 every 3 frames, from 0x21 back to 3 after a 9-frame pause; otherwise -6 every 8 frames until the end. Colours +0xe70/+0xe78 to +0x7b4..+0x7bc.
  - 0x1ecae0 Amy: super: steps of 5 every 7 frames, from 0x37 back to 5 after a 5-frame pause; otherwise -10 every 8 frames until the end. Five colours +0x1118/+0x1120 to +0x7cc..+0x7dc, both banks per colour.
  - Tails', Knuckles' and Amy's timer runs in every state, Sonic's only in states 2 and 4.

`diff_player_super.py` runs the handler (with the original palette cycles and slot setter) and each palette cycle in both modes in the Unicorn emulator, with the shield restore, physics and both music routines patched to return and the entity iteration, SetSpriteAnimation and SetPaletteEntry stubbed, on random players (characters, every super state, palette positions and timers on their limits and negative, the hyper flag, rings and ring timers around 0 and 1, shields, animations, ability slot priorities), other players, settings, music, both objects, random colour tables and palette indices (garbage in the upper bytes), comparing the player and the order and arguments of all calls: 100000/100000 identical for each of the nine, 620 of 621 instructions reached (the other one handles a missing Player static). Of 94 deliberately changed constants, conditions and statements, 93 are detected; the other one, the byte add written as a plain int addition, cannot change the result (the narrowing to a signed byte wraps the same way). `test_player_super.cpp` covers the main cases synthetically. No original executable or assets committed.

## Player_LateUpdate

Static local disassembly of SonicOrigins.exe; portable core `player_late_update.hpp`. 0x1e4730 runs after every entity's update (the engine's late update), in this order:

- A player in the state 0x1e89e0 (flying in to the player) runs its state slot +0xf0 once more. In the hurt state 0x1eaa20 the player stays below the zone's top bound for its player id (Zone static +0x1b0 + 4 * +0x196) plus 16 px: higher up, y takes that value and an upward vy becomes 0. With +0x1f4 equal to 1 outside the state 0x1ec280 the super transformation 0x1de520 (player, 0, 0) runs. Carried (state 0x1e69b0), the position goes to +0x2f4/+0x2f8 with its fraction cleared.
- With the death flag +0x2fc set: +0x308 is cleared; invincibility +0x1c4 and speed shoes +0x1c8 end (a sidekick, +0x20c equal to 1, or game modes 1 and 3 keep at most 1 frame of each). The player becomes visible, leaves the ground, ground speed and vx are 0, the slots +0x110 and +0x100 are cleared, so are +0x48 and +0x4c; outside game mode 3 +0x54 becomes 1. The shield +0xe8, +0x218, +0x21c and +0x1dc are cleared, the physics are reloaded (0x1e5670) and the entity in slot Player static +0x1174 plus the player's own slot (API +0x40; the shields follow the players) is reset.
  - 1 (death) and 2 (the same without the sound): the sound Player static +0x125c plays for death type 1 when not a sidekick, or a sidekick in range (API +0x80 with the update range +0x20) and on screen (+0x5e). +0x2fc is cleared, vy is -6.5 px in floor mode 0 and 6.5 px in floor mode 2 (scene +0x4c34ac), the state 0x1e7ac0 and gravity slot 0x1e31d0 are set, and the draw group comes from Zone static +0x261 unless +0x5b bit 2 is set with scale +0x10 other than 0x200.
  - 3 (drowning): +0x2fc is cleared, +0x240 becomes 0x1000, vy 0, the water object's sound (+0xaa of the object at 0x143db5258) plays, the state 0x1e7f80 and gravity slot 0x1e31d0 are set. A player 1 in game mode 3 starts music 7 (0x1d6e70 with 7, 0).
  - For player 1 (not a sidekick) the stage then stops: in game mode 1 only when scene +0x4c33e4 is 0 and entity slot 1 has class 0; never in game mode 3; then API +0xb0 with 3 and SceneInfo +0x3c (the time) is cleared.
  - Whatever the type, the camera (+0x130) is let go: +0x1d0 becomes 2 and the camera's state slot +0x60 is cleared.
- On the ground (+0x50 equal to 1) with a queued ground state +0x110: if the player's shield entity (slot Player static +0x1174 plus +0x196) is of the Shield class (*0x143db5a70) in the insta-shield state 0x1f3ac0, it jumps to its animation 0xb's last frame (forced) and invincibility ends. The 16-byte slot +0x110 is copied whole to the state +0xf0, then cleared; the gravity slot becomes 0x1e31a0, +0x1b0 and +0x1d4 0, and +0x210 of the player (of entity slot 0 for a sidekick) 0. In the jump animation 0xf the lift-off distance +0x214 is taken back against the floor direction (collision mode 0: y minus, 1: x minus, 2: y plus, 3: x plus). The camera's +0xc4 is cleared on the ground unless in the jump animation. In the air a queued air state +0x100 is copied likewise, cleared, and the gravity slot becomes 0x1e31e0.
- The gravity slot +0x120 runs unless +0x1f0 is set, which is cleared instead. Amy's hammer state +0x3a4 goes from 2 or 3 to 1 and from 4 or 5 to 2.
- With a tail sprite set +0x192 (not 0xffff), the tail animator +0x158 follows the body's animation +0x144: cleared (0xffff) while moving in the state 0x1ec560, else animations 0..4 give tail animation 0 (with the body's direction and rotation), 0x12 5, 0x14 3, 0x15 4, 0x21, 0x23 and 0x3f 9, 0x24 6 with +0x36c set, 0x2c 7 with scene +0x4c3404 equal to 3 (rotation plus 0x20 facing left, minus 0x20 facing right), 0x4b..0x4f 8 (speed 2 while rising, else 1), the jump animation the rolling tail 0x1dea70, all others none. Each sets the tail's direction +0x18c from +0x56; then the tail animates (API +0x3c8). 0x1dea70 sets tail animation 1; on a surface (+0x38 equal to 1, or on the ground with +0x38 other than 2) the tail takes the body's rotation and faces the ground speed's direction (bit 0 set while it is negative, else the body's direction); in the air its rotation is twice ATan2(vx, vy) (API +0x198), less 0x100 modulo 0x200 facing left.
- The body animates (API +0x3c8). In debug mode (*0x142e70188 +0x34 equal to 1), the player's controller (+0x2a0, stride 0x90) pressing Y (+0x64) outside the state 0x1ec280 and not super (+0x1f4 0 or 2) flips gravity (0x1db770).

`diff_player_late_update.py` runs 0x1e4730 (with the original slot setter and runner and 0x1dea70) in the Unicorn emulator, with the transformation, physics, music, gravity flip and every state callback patched to return and the engine API stubbed, on random players (states and queued states with priorities, every death type, ground flags, animations of every tail class, collision modes, cameras, sidekicks, tails, hammer states, timers on their limits), game modes, floor modes, zone top bounds around the player, the shield entity and debug buttons: 100000/100000 identical, all 530 instructions reached. Of 121 deliberately changed constants, conditions and statements, 119 are detected; the other two let the camera go once instead of twice, which cannot change the result (the second time sets the same values). `test_player_late_update.cpp` covers the main cases synthetically. In the engine (`src/sonic3k/Player.cpp`) it replaces the stand-in; the shield, the transformation, the gravity flip and API +0xb0 are still stand-ins there (the top bounds are the camera's). No original executable or assets committed.

## The Camera object

Static local disassembly of SonicOrigins.exe; portable core `camera.hpp`. The Camera class (registered with Create 0x1c1c80, LateUpdate 0x1c1e40, StaticUpdate 0x1c2720 and StageLoad 0x1c20c0, no Update and no Draw; entity 0x108 bytes, static 0x14) descends from Sonic Mania's Camera with its own layout and S3K's follow speeds.

- **StageLoad 0x1c20c0** resets one camera per screen in use (API +0xf0 with 12) into the entity slots 60 on, with its screen as data, and sets the Camera static's speed limits: horizontally 16 px a frame (24 px with scene +0x4c33f0 bit 5), vertically 24 px, both as the current and the usual value. **StaticUpdate 0x1c2720** lets lowered limits recover by 0.25 px (horizontal) and 0.5 px (vertical) a frame.
- **Create 0x1c1c80** (data: the screen; nothing in the editor): an 8 px horizontal dead zone (+0xb4), the target 104 px below the screen's top (+0xc0), the engine's camera point (API +0xe8 with the entity's +0x7c and the screen's center, only if the camera is not already active, so the engine's second create pass adds none), bounds speeds 3 and 2, active normally. Without the special mode (scene +0x4c3410) the camera's bounds +0xf4..+0x100 come from the Zone static's camera bounds for its screen (+0x150..+0x18c), its position from the target (+0x70), and its state is State_FollowXY for a player, State_Center for any other target and State_MapView without one. With the special mode only the speed limits change (8 px, 4 px).
- **LateUpdate 0x1c1e40**: remembers the position, runs the state slot +0x60 (timer, then callback), takes the movement as its velocity, places the screen, advances both shakes and eases the vertical dead zone +0xb8 back by an eighth a frame unless +0xbc holds it.
- **Screen placement 0x1c1820**: the screen's top left is the camera minus the screen center (vertically minus +0xc0), plus the look offsets +0xac/+0xb0, kept inside the camera's bounds. Moving away from a bound lets the opposite bound give way to a screen's width; the shake is added after the clamp, and +0x7c/+0x80 become the screen's center in the world. 0x1c1b30 does only the horizontal part, against the Zone's camera bounds (for other objects).
- **Moving bounds** 0x1c2770 (left and right) and 0x1c29b0 (top and bottom), run by the follow states: a bound the screen is past moves out to the Zone's at once; one inside moves in step by step, by a speed that grows by one every fourth tick of the Zone timer (+0x14c) plus the camera's own movement, and resets when reached. The players' bounds (Zone +0x190..+0x1cc, 16.16) follow the camera's. Two quirks are kept: a top bound with the Zone's above it follows the screen or steps without being clamped to the Zone's, and moving up while the top bound comes down moves the bottom bound.
- **The states.** State_Center 0x1c2170 sits on the target with the target at the screen's center. State_FollowX 0x1c21d0 and State_FollowY 0x1c2560 follow one axis: toward the target (plus +0x84/+0x88, vertically less +0xc4) once it leaves the dead zone, at most the speed limit a frame. State_FollowXY 0x1c2280 follows both; while the limits are at their usual values, a target faster than them raises them in proportion to how far it is ahead, catching up fully at 80% of a screen half, and a move clears the fraction of a pixel on that axis (a screen center below 2 px divides by zero in the original). State_MapView 0x1c2630 moves the camera with controller 1 (4 px a frame, 16 px with A), kept between the screen center and the Zone's right and bottom bounds.
- **ShakeScreen 0x1c1f30** (the first active camera of the screen): the shake starts at minus the amplitude with a period per axis; the sign flips every update, and each period on the positive side the amplitude drops by a pixel. **SetTargetEntity 0x1c2000** (the first camera of the screen) sets the target and moves the camera onto it. The player's stage load (0x1e5d76) binds player 1's camera this way and keeps it at +0x130.

`diff_camera.py` runs all 15 routines in the Unicorn emulator, with the original slot setter and runner and the engine API stubbed and logged (the entity loops yield the camera once), on random cameras, targets, screens, Zone and Camera statics, scene flags and controller input, 30% of them with values exactly on the comparisons' edges: 100000/100000 identical, comparing the camera and target entities, all four screens, both statics and every API call byte by byte; 1118 of 1120 instructions reached (the other two run only without a Camera static). Of 117 deliberately changed constants, conditions and statements, 115 are detected; the other two are equivalent (a comparison on a value that returned earlier, a clamp to the same value). `test_camera.cpp` covers the main cases synthetically.

## The BoundsMarker object

Static local disassembly of SonicOrigins.exe; portable core `bounds_marker.hpp`. The BoundsMarker class (registered at 0x1400334aa: entity 0x1a8 bytes; Update 0x1c15a0, LateUpdate 0x1bf5f0, Draw 0x1c06d0 with the debug lines, EditorLoad 0x1c07e0, Serialize 0x1c0b10, StageLoad 0x1c0cd0) narrows the Zone static's bounds per player while a player is near it. The scene's attributes (Serialize): `type` u8 +0x90 (0 any height, 1 above, 2 below, 3 below at any height), `alignFrom` u8 +0x91 (0 the player, 1 the screen's left edge, 2 its right edge), `width` +0x94, `offset` +0x98, `restoreSpd` +0x9c and `restoreAccel` +0x190 (vectors), `lockLeft` +0xa4 and `lockRight` +0xa8 (0 none, 1 at the marker's edge, 2 with the screen, 3 half a screen from the marker), `vsDisable` +0xac, `deactivated` +0xb0, `onExit` u8 +0x18c (0 restore, 1 restore step by step, 2 destroy, 3 keep) and `parameter` +0x1a0. AIZ1 has 16 of them, mostly above and below markers at the act's floor and ceiling heights.

- **Create 0x1c0530** (nothing in the editor; with vsDisable destroyed in competition): active in bounds (4 with a lock, else 5), the Zone's draw group, half the width in 16.16 as the width and horizontal update range (a width of 0 or less counts in screens: -width screen widths), with a lock 1.5 times the offset vertically (24 px with none), the locks cleared, the restore acceleration reduced to its integer part, State_Init.
- **Update 0x1c15a0**: visible in debug mode; unless deactivated, the first time it saves what the Zone holds per player (camera bounds, active flags, death bound), runs the state slot (State_Restore only in the late update), then the exit check. **LateUpdate 0x1bf5f0** (and 0x1c0af0, the same with the entity as argument) runs the slot only while it holds State_Restore.
- **State_Init 0x1c0d90** makes a marker with a lock active normally; **State_Apply 0x1c0d00** applies the marker for each player. **Apply 0x1bf630** (per player slot, only for one that can act (0x1df450: a player, alive, not in one of seven states), with a camera, not a sidekick): the player is in range by its distance to the marker or by the screen's edge (alignFrom); then by type the bottom bounds and the death bound (above, any height) or the top bounds (below) become the marker's height, above and below only while the player is past the offset; then the locks set the left or right bound (also the camera's own with a lock at the edge), marking the side in force. With +0x178 the marker remembers it is in force for that player. **ApplyAllBounds 0x1bfb40** does this for every marker and also moves the camera's own bounds (called by player code not reconstructed yet).
- **The exit check 0x1bfe20** (active normally only): when no player (by slot, not a sidekick) has the marker within its screen plus the update range, it becomes active in bounds again and, unless onExit destroys or keeps, puts back what it saved for each player it is in force for; then by onExit it starts over with State_Init (restore and keep), restores step by step with State_Restore or is destroyed. A sidekick check there never fires: it reads player 0's flag after clearing it.
- **State_Restore 0x1c0dd0**: for each player it is in force for, the active flags come back at once, and the locked sides and the bound of its type move back by the restore speed (growing by the acceleration for each player) until they reach the saved value or half a screen beyond the screen; once every such player with a camera is done, everything saved comes back, the marker deactivates and, with +0x188, is destroyed. **Restore 0x1bfc20** does this at once or starts State_Restore; **ReleaseLock 0x1c0210** puts one side back, **OpenLock 0x1c03a0** opens it to the stage's start or the FG layer's end; **0x1c0a20** finds the nearest active marker horizontally. Those four are for other objects.
- **StageLoad 0x1c0cd0** jumps into the executable's protected `.debug` section and cannot be read statically.

`diff_bounds_marker.py` runs the 13 routines in the Unicorn emulator, with the original slot setter and runner and the engine API stubbed and logged, on random markers, players with cameras, screens and Zone statics, with values exactly on the comparisons' edges in a part of them: 100000/100000 identical, comparing markers, players, cameras, the Zone static, every API call and the result byte by byte; of 1623 instructions 1603 are reached (the rest: the null checks of the entity slot lookups and the 0x1c0af0 variant of the late update). Of 105 deliberately changed constants, conditions and statements, 101 are detected; the other four are equivalent (a state check that the can-act check already covers, a width of 0 taking either branch to the same value, and the sidekick check that never fires). `test_bounds_marker.cpp` covers the main cases synthetically.

## The players' bounds

Static local disassembly of SonicOrigins.exe; portable core `zone_bounds.hpp`. The Zone object's Update 0x1fd520 (registered at 0x140035dfc, through the thunk 0x1fc890) handles the players' bounds 0x200860 only for the Zone entity in slot 12, then runs its state slot; the rest of that update is not reconstructed. As in Sonic Mania's Zone, 0x200860 keeps each active player inside the Zone static's player bounds that are in force, by its entity slot (a sidekick uses player 0's), with frame hitbox 0 of its animator (API +0x3b0; without one the engine's empty default hitbox):

- **Left** (+0x1e0 in force, bound +0x190): once the hitbox's left edge is at or past the bound, the player is put against it. On the ground a ground speed below the scroll speed (Zone +0x220) becomes it, as both speeds, and the push counter +0x1d8 is cleared; with +0x218 set the player is killed (crushed by a scrolling bound). In the air an x speed below the scroll speed becomes it and the ground speed 0. A sidekick is only put back while within its speed plus a pixel of the bound less the scroll speed, so it can come in from beyond. **Right** (+0x1f0, +0x1a0) the same, mirrored, without the crush.
- **Top** (+0x200, +0x1b0): at most 20 px above the bound, the y speed cleared. **Bottom** (+0x210, +0x1c0): at most 20 px below it, the y speed cleared, on the ground.
- **Death** (between the two): unless in State_Death (0x1e7ac0), State_DeathHold (0x1e7bf0) or a tube (PlayerState_Tubing 0x210ae0), or already dying (+0x2fc), on a normal floor (scene +0x4c34ac 0) a player below the larger of the bottom and the death bound (+0x1d0) dies (+0x2fc 1) and the bottom bound is no longer in force; with reversed gravity (2) one above the smaller of the top and the death bound dies and the top bound goes out of force.

`diff_zone_bounds.py` runs 0x200860 in the Unicorn emulator, with the active entity loop, GetEntitySlot and the hitbox stubbed and logged, on up to four players with random positions, speeds, states, flags and hitboxes (or none), random Zone bounds, flags and scroll speed and the floor modes, with values exactly on the comparisons' edges in a part of them: 100000/100000 identical, comparing the players, the Zone static and every API call byte by byte; 217 of 218 instructions reached (the other runs only without a Player static). All 45 deliberately changed constants, conditions and statements are detected. `test_zone_bounds.cpp` covers the main cases synthetically.

## The players' colours

`zone_palette.hpp`. Neither the stages' palettes nor the global palette's bank 0 have rows 0..5, which the player sprites are drawn with (Sonic's sheet uses indices 0..0x10 of row 0). The Zone's stage load copies them in (at 0x1fee2c..0x1fee86, after the draw groups and before the act's palette setup 0x140a58d94): by the stage kind (scene +0x4c3400) a block of the global palette goes to bank 0 from index 0 with CopyPalette (API +0x290). Kinds 0 and 1: bank 7 from 0x00, 0x40 colours; 2: bank 7 from 0x40, 0x40; 3: bank 6 from 0x00, 0x80; 4 and 5: bank 7 from 0x80, 0x60, so for Sonic 3 & Knuckles' stages (kind 4) the global rows 8..13, Sonic's colours in row 8 (0x6060e0, 0x2040c0, 0x202080 the body, 0xe00000/0x800000 the shoes, 0xe0a000.. the skin, 0xc0c0e0.. the gloves), then the other characters'. Any other kind copies nothing. (The player's draw 0x1e2090 also sets the three body colours (indices from Player static +0x784, colours from its tables at +0xbd8/+0xbe8) for the super form, restoring the palette after each player; the engine's draw is still a stand-in without it.)

`diff_zone_palette.py` runs that part of the stage load in the Unicorn emulator (the switch through its jump table, CopyPalette stubbed and logged) against the core for the kinds -3..9 and 200 random ones: 213/213 identical; 8 of 8 deliberately changed cases, blocks and counts are detected. `test_zone_palette.cpp` checks every kind. The engine's Zone stage load runs it for kind 4: before, rows 0..5 kept the title scene's colours and Sonic was drawn green and orange.

## The players' sprite sets

Static local disassembly of SonicOrigins.exe; portable core `player_sprites.hpp`. 0x1e50a0 takes a Player entity and loads the sprite sets of its character (+0x1a8) with LoadSpriteAnimation (API +0x378, the stage's scope) into the Player static (0x143db5958): Sonic +0x123c, super Sonic +0x123e, Tails +0x1240, his tails +0x1242, Knuckles +0x1244, Amy +0x1246; the entity's +0x36c becomes 1 for Sonic Mania's sprites, else 0. The stage kind (scene +0x4c3400) picks the folders: kinds 0 and 1 Sonic's from S1_Players and Tails' from S2_Players, kind 2 Sonic's and Tails' from S2_Players, kinds 4 to 6 everything from 3K_Players (Sonic.bin, SuperSonic.bin, Tails.bin, TailSprite.bin, Knux.bin, Amy.bin); Knuckles and Amy come from 3K_Players on every kind but 3. Kind 3 takes everything from SM_Players, and there Amy loads Sonic's and super Sonic's sets after hers. Characters 2, 4 and 8 have their own sets, any other value Sonic's; a kind above 6 (as unsigned) loads nothing and leaves +0x36c. The players' placement 0x1e3700 calls it for the leader as it takes the scene's Player and for the sidekick it makes, and the competition setup for each player; the player's create then gives each character its set.

`diff_player_sprites.py` runs 0x1e50a0 in the Unicorn emulator with the API's loader stubbed (logging the path and the scope, returning a new id) and the Player static in mapped memory, against the core, on the kinds -3..9 with the characters 0..17 and 20000 random pairs: 20234/20234 identical (the loads in order, the six fields, +0x36c). 19 of 21 deliberately changed cases are detected; the two others are equivalent (Tails' kind test after kind 3 has returned, and the kind's conversion to unsigned that the assignment makes anyway). `test_player_sprites.cpp` checks every kind and character (100% of the lines).

## The PlaneSwitch object

`plane_switch.hpp`. A switch (registered at 0x140034d6a, entity 0x90 bytes) sets the collision plane and draw group of the players passing it, which is how they run through loops and behind and in front of the scenery. Create (0x1d7640): active in bounds, its update range from its size and angle (|size * Sin256(angle) << 11| + 32 px wide, the same with Cos256 high), hidden, in the Zone's objects' draw group, the angle negated as a byte. Update (0x1d7bc0): visible while DebugMode is on; each active player's position is turned about the switch and its speed about the origin by that angle (0x1fdf00); if onPath lets it (0 always, 1 on the ground, 2 in the air) and it is within 24 px across and size * 8 px along, its turned x plus its turned x speed picks the side: left, the plane is flags bit 1 and the draw group the high one if bit 0; right, bit 3 and bit 2. The players' draw groups are the Zone's +0x260 and +0x261; a second loop does the same for the CompItem class with +0x25e + 1 and +0x25f. Serialize (0x1d7af0): flags, size, angle, onPath. The stage load is in the protected code (only its sprites, for DebugMode); the Draw only shows the switch to DebugMode.

The draw groups come from the Zone's stage load (0x1fef08): +0x25c..+0x262 are 0, 6, 2, 8, 4, 12, 14, so the players draw in 4 (between FG Low, 1, and FG High, 6) or, switched, in 12 (in front of FG High), and the objects in 14. The engine's Zone sets them; the player's create, late update and death read them (they had a stand-in 2).

`diff_plane_switch.py` runs Create and Update in the Unicorn emulator (the active entity loop, Sin256 and Cos256 from a random table, SetSpriteAnimation logged) on random switches with up to six players and CompItems, plus edge cases (no turn, passers exactly at and one inside the box's edges, distances across the 32-bit wrap): 3000/3000 identical; 32 of 32 deliberately changed conditions, bits, shifts, groups and boundaries are detected. `test_plane_switch.cpp` checks the range, the sides, the speed, onPath, the other class and a turned switch. In AIZ1 Sonic, put before the loop at 8832, takes plane 1 at the switch there, runs the loop (wall and ceiling modes) and takes plane 0 again at 8992.

## The Ring object

`ring.hpp`. A ring (registered at 0x14003501a, entity 0xe8 bytes, static 0x143db59b8: +4 the hitbox -8..8, +0xc the next sound's side, +0x10 the sprites, +0x12 the sound) is collected by the players that touch it. Its Update and Draw run the state slots +0x60 and +0x70.

- **Create** (0x1ee0d0): visible, in the Zone's draw group +0x25e + 1, or +0x25f + 1 when planeFilter - 1 has bit 1 (planeFilter > 0); a big ring (type 1) is flipped (drawFX 1) and worth 5. A lost ring (data set) is active 2 in animation 0 and gets its state from its maker. Else its type's animation, active in bounds, the amplitude >> 10, and by moveType: 4 linear and 5 circular (range |amplitude| << 10 + 64 px, State_Linear / State_Circular), 6 track (<< 9), 7 path (inactive, State_Path), any other still (State_Normal); a moving ring draws at its drawn position (Draw_Oscillating), a still one keeps its origin and draws in place (Draw_Normal).
- **The moving states** set the drawn position from the Zone's timer (+0x14c): linear amplitude × Sin1024(timer × speed); circular Cos1024/Sin1024 of timer × speed + angle × 4; track a back-and-forth on bit 16 of timer << 7 by the direction, (timer << 7 & 0xffff) × amplitude >> 6; path moves by its speed towards the entity in the slot of its speed, held at it. Then the collection, at the drawn position, then the Zone's ring frame (+0x148).
- **The collection** (0x1ef020): each active player touching it (0x1dff50, the player's hitbox, none as a ghost) on its plane (planeFilter - 1 bit 0 against the collision plane, when planeFilter > 0); a sidekick's rings go to player 1. A big ring adds amount / 100 × 100 twice to the next extra life's count. The rings are given (0x1e2e20): clamped to 0..999, an extra life at each extra-life count (+100, over 300 → 1000; not in game modes 1 and 2, the 1-up jingle 0x1d50a0, with the life only below 99), the ring sound panned right then left in turn (static +0xc), in game mode 3 +0xe9 = 4. A sparkle is made where the ring was: with the ring style 3 (Mania's) 4, for a big ring 8, scattered by Rand (in y, then x), animations 2..4 in turn, the first ones glowing (alpha 0xe0, half their frames), speed Rand(6, 8), delayed 2 frames each; else one, animation 2. In a mission (scene +0x4c3510 4, flags bit 1) a still ring waits to come back after the scene's time; otherwise it goes (ResetEntity, group 0x8000). A player with the lightning shield (shield % 5 == 4) within 80 px instead draws the ring in (State_Attracted, active 2, the player kept).
- **State_Attracted** (0x1ef7d0): towards its player by 0x3000 (0xc000 when turning back) a frame in x and y; without the shield it is lost (State_Lost, alpha 0x100, animation speed 0x80, ink 2). **State_Sparkle** (0x1f0090): moves, hidden while its timer runs, then animated until its last frame, then gone. **Draw_Sparkle** (0x1ee3d0): a glowing sparkle is first drawn 16 frames on, added.
- **The Zone's ring frame** (Zone StaticUpdate 0x1ff770): with S3K's rings every fourth frame of the Zone's timer one of 8.
- **StageLoad** (0x1ef660): the sprites by ring style (S3K: "3K_Global/Ring.bin"), the hitbox, "Global/Ring.wav", a DebugMode entry; **Serialize** (0x1ef570): type, planeFilter, moveType, amplitude, speed, angle.

`diff_ring.py` runs Create (both ways), the seven states, the collection and the ring giving in the Unicorn emulator (the active entity loop, Sin1024 and Cos1024 from random tables, Rand from a random sequence, the animator's calls, the circle check, the touch 0x1dff50 and the jingle hooked, the sounds and their pan logged) on random rings and up to four players: 20000/20000 identical, comparing every ring and player field, the created sparkles, the sounds, jingles and resets; every instruction of the eleven routines is reached except the class id 0 for a missing Player static and, in the ring giving, a mission's statistics call (scene +0x4c3510 4, +0x4c3534 0x1e, shield 4: API +0x608 with 0x84, absent here). 74 of 76 deliberately changed conditions, constants and statements are detected; the other two are equivalent (a sidekick check that the collection already did before the call, and a clamp to 999 at 999). `test_ring.cpp` checks the moves, the collection, the extra lives, the plane filter, Mania's sparkles, the lightning shield and the sparkle.

**The lost rings.** A hurt player without a shield loses its rings (Player_Hurt 0x1e3360 calls 0x1eea60, or 0x1ee8c0 with the hyper ring +0xe4, then clears the count):

- **Ring_LoseRings** (0x1eea60, the position, count, plane, draw group): rings made with CreateEntity's data set (Create's lost branch), in circles: the 16 after the first 16 slowly (speed Cos256/Sin256 << 9, centred straight up and turned by the gravity flag scene +0x4c34ac), then the first 16 fast (<< 10, centred straight up), 0x10 apart; each in State_Lost with Draw_Normal, animation speed 0x200, blended (ink 2, alpha 0x100), permanent, on the plane and in the draw group, moveType 0, half the Zone's auto-scroll speed (+0x220) added to its x speed. In competition (scene +0x4c34dc) the 16 after 32 more as an effect: << 11, the big ring's animation, scale 0x100, drawFX 5, **State_LostFX** (0x1efea0: falls by 0x1800, grows by 0x10 a frame, gone after 64 frames).
- **Ring_LoseHyperRings** (0x1ee8c0): rings / 4 big rings (1..8), each worth rings / that many, 0x20 apart upwards at 3 × 256 the Cos256/Sin256 speed, animation speed 0x180, angle 64 × its index, drawFX 5, in **State_Combi** (0x1ef9b0): falls by 0x1200, turns by its animation speed >> 6, wobbles (its scale 0x180 ∓ Sin256(angle) / 2; after 240 frames it squashes, the larger side growing by 8 and the other losing an eighth), bounces within its size and sparkles at a random point within it each 16th angle; the animation slows by 8 each 8 frames down to 0x80; collected after 72 frames, gone after 256.
- **State_Lost** (0x1efcc0): the gravity flag's fall (0x1800 down, up with 2), then the bounce (moveType 0) or, for a drawn-in ring that lost its shield, only a landing (a quarter of the speed back, at least 1 px a frame). The animation slows by 0x10 each 8 frames down to 0x40; collected from 64 frames on, fading by 16 from 240, gone after 256.
- **The bounce** (0x1f01d0, the reach out x and y): the side bits of every active Platform (0x1eee50), Bridge (between its ends and falling: a hitbox 8 px over or under its sag, (Sin512 of the place along it × its depth >> 9) - 8 px, and on touching it the ring sits on it) and Spikes (CheckObjectCollisionBox, moving the ring). Then against its x speed a wall (side bit, else ObjectTileCollision with setPos, mode 1 or 3, the reach out) turns it; falling, a floor (top bit or tile mode 0) sends it back up at three quarters (at least 1 px a frame; any other gravity flag: the same speed), rising a ceiling (bottom bit or mode 2) back down (with the flag 2 at three quarters, at least 1 px).

`diff_ring.py` covers these as well (State_Lost, State_LostFX, State_Combi, the bounce, both ring losses; the Platform side hooked, the Bridge touch, Spikes box and tile collision as fixed functions of their arguments that move the ring, ResetEntity zeroing the entity as the engine does): 20000/20000 identical, 1714 of the 1728 instructions of all the routines reached (the rest: the statistics call above, and the class id 0 the loops take for a missing Player or Spikes static). 77 of 83 deliberately changed constants, conditions and statements in the lost rings are detected; the other six are equivalent (a clamp at its own limit, an unreachable negative count, the Bridge's middle, where both ways give 128, a tile result that is only ever 0 or 1, and side numbers above 7, which the box never gives).

**State_MissionWaitReborn** (0x1eff20): a mission's collected still ring waits at its origin. While the static's hitbox around its pixel position touches the first screen (0x1403a8a60: from the screen's position to its clip edges X2/Y2, ScreenInfo +0x96024/+0x96028) the wait starts again from the scene's time in seconds (SceneInfo minutes × 60 + seconds); 20 seconds (unsigned) after it was last seen the state is cleared and Create runs again. `diff_ring.py` runs it as a further entry (the screen at, just inside and just outside each edge; the timestamp now, 19, 20 and 21 seconds back, ahead or random): every line covered; 12 of 13 deliberately changed conditions, constants and statements detected, the other equivalent (the state cleared before Create, which sets it with the same priority). `test_ring.cpp` checks the edge and the 20 seconds. The glue runs the state; outside the missions (scene +0x4c3510 4, never here) no ring enters it.

## The Spikes object

Static local disassembly of SonicOrigins.exe; portable core `spikes.hpp` (entity 0xb0 bytes, static 0x143db5b78 of 0x68 bytes).

- **Create** (0x1f72c0, data in place of the type): drawn flipped, visible, active in bounds, alpha 0x80, the draw group by planeFilter (Zone static +0x25f for the filters whose bit 1 is set after less one, else +0x25e). Bit 1 of the type chooses a row of upright spikes (type 1 up, 4 down when bit 0 flips them; update range (count + 6) × 16 px by 96 px, hitbox ±count × 8 by ±16, velocity ∓8 px in y, direction 2 when flipped) or a column of sideways ones (type 3 right, 2 left; the ranges and hitbox the other way round, velocity ±8 px in x, direction bit 0). A moving one (+0x64) starts in move state 1, drawn in by four times its velocity.
- **Update** (0x1f7b20): move state 1 waits until the Zone's timer (+0x14c) bit 6 matches the stagger (+0x69) and its low six bits the timer (+0x6a) (state 3 waits for the timer alone), then moves on, with the move sound if on screen; 2 moves out by its velocity in four steps of 8 px (+0x74), 4 back in, 5 in by 40 px. Unless drawn in (state 1) every Player entity (API +0x20) on its plane (if filtered) with interaction is box-checked (Player_CheckCollisionBox 0x1dfe20, the spikes at their position less their offset +0x78/+0x7c): on the top bit 0 of +0x21c (and off the ground while 8 px out), below it bit 1, on the left bit 0 of +0x218, on the right bit 1; a player on top is carried by the offset. A player moving into the points (by its speed after the check against +0x388/+0x38c, 0 for the players) or met while the spikes move out is hurt.
- **The hurt** (0x1f6f20): none while hurt (State_Hurt 0x1eaa20), not a valid player (0x1df450: the Player class, no death flag +0x2fc, none of seven states), invincible (+0x1c4) or blinking (+0x1cc > 0). The player is knocked 2 px a frame away from the spikes' x and hurt (Player_Hurt 0x1e36a0); a death is marked (+0x2fc 2) with the spike sound; a shield or a sidekick takes the hit with the spike sound in place of the hurt one; otherwise the hurt's own sounds. Amy (character 0x10) with her hammer animations (0xf, 0x14, 0x46) bounces off instead (by the side and her speed before the check: up, sideways or down, the PimPom sound, a roll on the points at speed), as in the original.
- **Draw_Normal** (0x1f7470): count spikes centred on the position, two to a sprite 32 px apart (the static's animator +0x18 for upright spikes, +0x38 for sideways ones), an odd last one 16 px back. StageLoad (0x1f7950: the sprites by folder and ring style, both animators, the SpikesMove and Spike sounds), StaticUpdate (0x1f7ae0: both animators run) and Serialize (0x1f7860: type, moving, count, stagger, timer, planeFilter) are the engine's.

`diff_spikes.py` runs Create, Update, the hurt and Draw_Normal in the Unicorn emulator with the original validity check and slot setter, stubs for the engine calls, the box check (a side and a push from the scenario) and Player_Hurt (a death flag, state and shield from the scenario), on random spikes (all types and move states, counts, offsets, plane filters, the Zone's timer matching or not) and up to three players (valid or not, Amy's animations, shields, sidekicks, timers): 20000/20000 identical, 581 of 582 instructions reached (the missing one: no Player static); all 61 deliberately changed constants, conditions and statements are detected. `test_spikes.cpp` covers the main cases synthetically. No original executable or assets committed.

## The AIZRockPile and Debris objects

Static local disassembly of SonicOrigins.exe; portable cores `aiz_rock_pile.hpp` (entity 0xc8 bytes, static 0x143db7780 of 0x23c bytes) and `debris.hpp` (the global Debris object, entity 0x148 bytes, as far as the pile's pieces use it).

- **StaticLoad** (0x26cd80): the pieces' offsets and speeds for the three sizes (4, 5 and 8 pieces): for each the offsets from the pile, then the speeds for a smash from the top, from the right and from the left (16.16 pairs). The last set ends a word short: its eighth piece's y speed is the static's +0x230, the -0x10000 StaticLoad leaves there.
- **Create** (0x26d2b0): animation 0 of the zone's Platform.bin at frame (act + 1) × 3 + size; outside the editor the piece count and tables by size (another size keeps none), active in bounds, visible, the low draw group (Zone static +0x25e), 128 px range, its start (+0xb8).
- **Update** (0x26d910): for each active player the box check with hitbox 1 of the pile's frame (Player_CheckCollisionBox 0x1dfe20). onlyKnux (+0x70) and onlyMighty (+0x74) leave the others only the solid box. On a side, a player (not a sidekick) pushing (animations 0x14, 0x15) against a pushable pile (+0x64, a signed range in px) moves it 1 px each 17 frames within its range from the start, with the push sound each 34 frames unless at a limit, and moves along (its x rounded to the pixel). With smashSides (+0x68) a roll at 4.5 px a frame on the ground, a fire shield's dash (the shield entity's animation 2), Knuckles, super Sonic (+0x1f4 2) or character 8's hammer (0x46, 0x47) breaks it, the player's position and speeds as before the check, the pieces flying away from it. On the top with smashTop (+0x60) a roll, Knuckles with onlyKnux (or gliding or falling, 0x47 to 0x4a), Sonic's 0x46, character 0x10's drop (0x1e7c10) or character 8's 0x46 break it when landing (+0x1e0 clear or the collision mode 1 or 3 before): the player bounces up 3 px a frame (character 0x10 by its speed less 1 px; Knuckles with onlyKnux into the air state rolling). Otherwise a SuperHammer touching it (0x9d600) breaks it by its speed.
- **The break** (0x26d6b0): each piece a Debris of type 2 at its offset, in the pile's animation act + 1, with its speed, the high draw group (+0x25f), 128 px range and the gravity 0x1800; the break sound, the pile reset, the player loop ended.
- **Debris** (Create 0x1c5e80, Update 0x1c6aa0, State_Move 0x1c6460): created drawn rotated and flipped in the high draw group with its type (the data) and its state by type (type 2 moving, active normally); a delay (+0x110) holds it hidden; moving it adds its speed, turns by +0x100 and falls by +0xf4, blinks with +0xf8, goes at its animation's frame 0x39 or when its timer (+0x10c) runs out, and active normally off screen. StageLoad (0x26d820: <zone folder>/Platform.bin, LedgeBreak3 and Push), Serialize (0x26d5c0: size, smashTop, pushable, smashSides, onlyKnux, onlyMighty) and the Draw (0x1288d0, and Debris' draw slot 0x1c6390) are the engine's.

`diff_aiz_rock_pile.py` runs the original StaticLoad (its tables compared with the core's), Create, Update with the break, and Debris' Create and Update in the Unicorn emulator with the original slot setter and runner, stubs for the engine calls, the box check (a side and a deterministic push that moves the player and changes its speeds and animation), the SuperHammer check, ScreenWrap and Debris' other states, on random piles (all sizes, pushable ranges at and beyond their ends, the only-Knuckles and only-Mighty flags) with up to three players (all characters, rolls, pushes, shields, sidekicks) and random pieces: 20000/20000 identical, 738 of 739 instructions reached (the missing one: no Player static); all 83 deliberately changed constants, conditions and statements are detected (two only at 20000 iterations). `test_aiz_rock_pile.cpp` covers the main cases synthetically. No original executable or assets committed.

## The Spring object

Static local disassembly of SonicOrigins.exe; portable core `spring.hpp` (entity 0xb8 bytes, static 0x143db5bd0: the class id, the sprites at +4, the sound at +6).

- **Create** (0x1f7e70): drawn flipped (drawFX 1); outside the editor the type (+0x70) modulo 6, or from the data its low byte with the flip flag (+0x74) in its second byte; animation = type (its speed 0), active in bounds, visible, 96 px range, the draw group by planeFilter (+0x78: the high one, Zone static +0x25f, for 3 and 4). By type / 2 the direction (the flip flag), the speed and the hitbox (+0xa8): vertical 10 or 16 px a frame (type bit 0), up unless flipped, {-16,-8,16,8}; horizontal the same, right unless flipped, {-8,-16,8,16}; diagonal 7.25 or 11.25 px a frame on both axes, up for directions 0 and 1, left for odd ones, {-12,-12,12,12}. A positive velOverride (+0xb4) replaces the speed's whole pixels. With a ScreenWrap object (0x1b1110) active normally.
- **Update** (0x1f98d0): the sound timer (+0x84) runs down, the state slot runs, the animator (+0x88) runs and stops on its last frame.
- **State_Vertical** (0x1f8fd0): for each active player on its plane (planeFilter) while the spring's +0x4c is set. Up: the box check (Player_CheckCollisionBox 0x1dfe20) on the hitbox one px higher, or the platform check (Player_CheckCollisionPlatform 0x1dfab0) with passThrough (+0xb0) or the platform types 0xfe and 0xff (0xff only for a player rising faster than 5 px a frame); without a hit, a player on the ground not rising that touches (0x1dff50) the 8 px over its face. On the top: the player's animation kept for later (+0x194: 5, 9, 11 or 13, else 5); a carried player (0x1ec590, 0x1ec680) stays carried, another one goes into the air state with the twirl (+0x7c: 0x10 when super, else 0x1c or 0x38 by its direction) or the spring animation 0x11 (not with the gravity turned, scene +0x4c34ac), a roll (0xf) lifted by its jump offset (+0x214); then off the ground with the spring's y speed, its tile mode (+0x48) the scene's +0x4c34a8, its rotation 0x100 (0 in tile mode 1), the spring animating (speed 0x80, frame 1), the sound once in 8 frames and the plane swap (+0x80). Down the same from below (the box's bottom, on the ground the 8 px under its face), without the animations; with the gravity turned it works as the up spring mirrored.
- **State_Horizontal** (0x1f8b50): a player on the ground standing still that touches the 8 px before its face, or (a flag kept for the following players) the box check on its face side; an onGround spring (+0x50) only takes players on the ground. The player gets its x speed (its ground speed negated in collision mode 2), the ground or air state unless rolling or carried, animation 5 unless walking or running (9, 11, 13, 15), the control locked for 16 frames (+0x2a4), +0x1d4 cleared, facing the spring's way, and the spring's part as above.
- **State_Diagonal** (0x1f8790): a player touching its hitbox, unless rising off the ground more steeply than it moves sideways: a roll lifted (lowered with the gravity turned) by its jump offset, the air state (animation 5 unless walking or running) or still carried, for the upward springs the kept animation and the twirl or spring animation, facing the spring's way, both speeds (the x speed an eighth faster with a shield of 5 or more), off the ground, and the spring's part.
- StageLoad (0x1f86a0: the sprites and sound by the ring style, scene +0x4c3404: for S3K's 4 and 5 3K_Global/Springs.bin and Global/Spring3.wav), Serialize (0x1f8570: type, flipFlag, onGround, planeFilter, twirl, swap, passThrough, velOverride) and the Draw (0x1f7e00) are the engine's. Left out: the S3K_BS_GachaSetup scene's part of State_Vertical (its static 0x143db1e40 is null elsewhere), the gacha spring state (0x1f8af0), the ScreenWrap position wrap (0x1b1230), the DebugMode entry.

`diff_spring.py` runs the original Create and Update with the three states in the Unicorn emulator with the original slot setter and runner, stubs for the engine calls (the entity loop, SetSpriteAnimation, ProcessAnimation, PlaySfx) and the player checks (box, platform and touch: a result from the scenario and a deterministic push of the player), the hitboxes passed logged, on random springs (all types, data, flip flags, plane filters, velocity overrides, the platform types, passThrough, the gravity turned) with up to three players (planes, speeds at the limits, animations, rolling and carried states, shields, the super flag): 20000/20000 identical, 1100 of 1172 instructions reached (the missing ones: the gacha block and no Player static); all 76 deliberately changed constants, conditions and statements are detected (two only at 20000 iterations). `test_spring.cpp` covers the main cases synthetically. No original executable or assets committed.

## The ItemBox object

Static local disassembly of SonicOrigins.exe; portable core `item_box.hpp` (entity 0x138 bytes, static 0x143db57e8 of 0x24 bytes: the class id, the box and hidden hitboxes at +4 and +0xc, the broken frame counter +0x14, the sprites +0x18, the sounds Destroy, Teleport, HyperRing, PowerDown and Recovery at +0x1a..+0x22).

- **Create** (0x1d1d40): the type (+0x70) from the data. Outside the Done state the four animators (box +0xa8 animation 0, contents +0xc8 2, overlay +0xe8 3, sparkle +0x108 4) and the type by the game mode (scene +0): an extra life (7, 8, 9, 15, 16, 19) is rings in mode 2, the character swap 0x12 in mode 1, 0x11 without lives (scene +0x4c34d4), else the leader's character's (Sonic 7, Tails 8, Knuckles 9, Mighty 15, Ray 16, Amy 0x13); the swap box 12 stays only in modes 1 and 3, the random box 13 also with scene +0x4c33f0 bit 7, else they remove themselves; the contents frame is the type. Drawn flipped; outside the editor the direction doubled (flip y), active in bounds, 64 px range, visible, the draw group by planeFilter (+0xa0: the high one for 3 and 4), +0x2c 0xff. Then Done shows the broken box with its frame, a hidden box (+0x9c) has no state, a falling one (+0x94) falls (active normally), others are Idle.
- **StageLoad** (0x1d3d90): the sprites and hitboxes by the ring style (scene +0x4c3404; S3K's 4..6: 3K_Global/ItemBox.bin, {-12,-16,12,16} and {-12,-24,12,16}); in competition all boxes random or swaps (scene +0xb2ca8 1 or 2), else all random with bit 7, the elemental shields blue with bit 8, every box removed with bit 11; the five sounds. **StaticUpdate** (0x1d4670) cycles the palette's colours 60..63 for ring style 3; **Draw** (0x1d2160): a hidden box none; while its contents rise, only the box, the contents drawn again in the players' group (Zone +0x261) through AddDrawListRef; else the box, the contents 5 px over it (3 px outside S3K's styles, under it when flipped), ring style 3's overlay with ink 3, the sparkle.
- **Update** (0x1d46d0): the state slot; a character swap box (0x12) shows the characters still to come (animation 7, in mode 1 the next frame whose character bit, scene +0x4c33e8, is clear; 8 when all five came).
- **State_Idle** (0x1d4520) and **State_Falling** (0x1d4320, first the fall below, to Idle on landing): the contents' position, the players, the overlay animator (the contents' for the swap box) and the sparkle (ring style 3: at random intervals).
- **The fall** (0x1d31c0): only unflipped; the move from the velocity (its offset kept in +0x7c for the players, the Platform link cleared when moving), 0x3800 gravity while falling (by the scene's gravity, +0x4c34ac), on the tiles (ObjectTileCollision, 16 px under its centre) the box stops and becomes active in bounds again.
- **The players** (0x1d3730): each active player on its plane while the box's +0x4c is set. Mighty's ground pound (+0x2c4 > 1) makes boxes up to 128 px below fall (a 256 px circle). Not as a sidekick, an attack breaks the box: a roll (0xf) falling onto it, or any roll with S3K's styles, on the ground or against a flipped box; Sonic's 0x46, Knuckles' 0x47 and 0x4a, Amy's 0x46, 0x47 or a hammer (0x9d600, ending the loop), Mighty's 0x46 or pound. With ring style 4 the hitboxes widen to 13 px while the player runs at it. The break happens when it touches (Player_CheckBadnikTouch 0x1dffe0) and comes from above (its hitbox's bottom and speed past the box's top) or is not moving away; else the box is solid (Player_CheckCollisionBox 0x1dfe20, on its place before the move): a player standing on it moves with it, one pushing from below makes it fall (unless carried), and a player on the ground who would end under it keeps his place.
- **The break** (0x1d17e0): a blank entity; the player bounces (his y speed negated; in Mighty's pound 1 px a frame is taken off instead); the player kept (+0x88), +0x2c 0x100, the contents rising at 3 px a frame, active normally, State_Break; the broken box with the static's frame counter (0, 1, 2 in turn); no overlay or sparkle; an Explosion (16 px higher for ring style 3) in the high group, the Destroy sound. A random box (13, not in mode 1) draws its contents (RSDK.Rand 0..13): an extra life becomes the player's (drawn again in mode 2), the others' lives and the swap outside competition are drawn again, the elemental shields are blue with bit 8.
- **State_Break** (0x1d41c0): the contents rise, slowing by 0x1800 a frame, then are given and animate away (animation 5, **State_IconFinish** 0x1d4480) until their last frame, then gone (**State_Done** 0x1d4260, the time kept in +0x130). With the respawn option (scene +0x4c3510 4, +0x4c3538 bit 0) the box is made again 20 seconds after it was last on screen (0x3a8a60).
- **The contents** (0x1d26c0): 10 rings (0x1e2e20); the blue, bubble, fire and lightning shields (+0xe8, 0x1e3040, their sounds from the Shield static; the bubble one refills the air, +0x1c0, and plays the music 7; achievement 0x91 for the elemental ones); invincibility (unless super: InvincibleStars in the player's shield slot, +0x1c4 0x4ec, the jingle); the speed shoes (+0x1c8 0x4b0, the physics 0x1e5670, unless super the jingle or the Music's state, ImageTrail with scene +0x4c3400 3); an extra life (0x1e2d90); Eggman (Player_CheckHit 0x1de910); the hyper ring (+0xe4, its sound); super (50 rings, the transformation 0x1de520); the swaps of mode 1 (the queue at scene +0x4c33e4, an explosion and PowerDown) and competition (the Teleport sound); the character swap box: before its last animation the frame picks blue, bubble, fire or lightning shield, hyper ring, swap or random contents; in mode 1 the character joins (a sidekick flying or dropping in, with Dust and the HUD's notice, or queued) unless it came already; outside it an explosion and PowerDown.
- Left out: the Platform part (0x1d3380, 0x1d3480: without the Platform class its static is null), ring style 3's debris and sparkles at the break (Mania's look), the DebugMode entry, the editor; 0x98b20 (the character change) is an empty function in the executable; the random swap's (13) shuffle loop never runs (its list, 0x140b93640, holds only 0xff).

`diff_item_box.py` runs the original Create, Update (all five states, the players and the break, the contents of every type) and Draw in the Unicorn emulator with the original slot setter and runner and the screen check, stubs for the engine calls (the entity loop and its break, GetEntity, GetEntitySlot, ResetEntity, CreateEntity, AddDrawListRef, Rand, DrawSprite, SetSpriteAnimation, GetHitbox, ProcessAnimation, TouchCircle, ObjectTileCollision, PlaySfx, the achievement), the player functions (box, badnik touch, hammer, rings, shield, life, hit, transformation, physics) and the music, on random boxes (all types and states, game modes, ring styles, the scene's options, characters and swap queue, the respawn at the screen's edges, the gravity turned) with up to three of four players (planes, speeds, characters and their attacks, sidekicks, Mighty's pound, the ground, feet level with the box): 20000/20000 identical, 1786 of 2057 instructions reached (the missing ones: the jump tables' data, the dead shuffle of 13, the endless swap search, the unflipped-only fall branches, no Player static, ring style 3's break, three rare life types of the random draw); all 122 deliberately changed constants, conditions and statements that can differ are detected (seven more cannot: four change nothing, two touch branches the original never reaches, one ring style 3's break). Two infinite loops of the original are kept out of the scenarios: a swap box in mode 1 whose characters 0..4 all came without the scene's value being 0x1f, and a random draw that only ever yields redrawn types. `test_item_box.cpp` covers the main cases synthetically. No original executable or assets committed.

## The Explosion object

Static local disassembly of SonicOrigins.exe; portable core `explosion.hpp`. Registered as "Explosion" (entity size 0xd0, static size 0x50 at 0x143db55d0): Update 0x1cbf90, LateUpdate 0x1cbb90, StaticUpdate 0x1cbf80, Draw 0x1cb620, Create 0x1cb970, StageLoad 0x1cbe30, Serialize 0x1cbd40 and the static's initialiser 0x1cb670. The static: +4 the sprites, +6 the hurting hitbox, +0xe the explosion sound, +0x10 Global/Destroy.wav, +0x14 the frames since a spawner's last explosion sound, +0x18 the chain's seven offsets.

- **Create** (data: the type, its low byte): in the editor only type 10. A placed explosion (type 10) takes its animation aniID (+0xb8), waits hidden and active normally (4). Any other is active 2 and visible, in the low draw group (Zone static +0x25e; +0x25f when +0x80 - 1 has bit 1, +0x80 > 0), without a parent (+0x88), its sound allowed (+0xb0 0), and types below 7 take the animation of their type.
- **Update** by the type. The plain explosion (0..4, 11 on) animates, moves, speeds up by +0xc0/+0xc4 and is gone at its last frame; with +0xac it burns the players. Type 5 waits hidden for its timer (+0xaa), then moves and animates and rises by 0x8000 a frame at the frame with id 0x31. Type 6 runs in the LateUpdate. Type 7 counts its timer down on its parent (+0x88 at the offset +0x98/+0x9c, plus the screen's position with +0xc8 == 1; gone when the parent's class is 0) and every +0xa8 frames makes an explosion of the type +0x85 at a random offset (RandSeeded with the Zone's seed, static +0x890: ±the pixels of +0x92 and +0x96) one draw group higher; type 9 moves and makes +0x28 + 1 of them at a time; both are gone when the timer runs out. Type 8 makes, every fourth frame, one of the chain's seven hurting explosions (type 2) at the static's offsets, gone after the seventh. A spawner of type-2 explosions (+0xb0 clear) plays the explosion sound at most every two frames (stopped first; static +0x14 counted by the StaticUpdate). Type 10 waits while parameter (+0xb4) is set and for its timer, then shows its animation with its sound (soundID +0xbc: 1 Destroy, 2 the explosion), moves and is gone at its last frame.
- **LateUpdate** (type 6): after its delay (+0xaa) it follows its parent (by an offset moving by its velocity, at the position +0xa0 points to when set, in the parent's draw group), or that position alone, or moves; then animates, is gone at its last frame and burns.
- **The burn** (0x1dd960): each active player touching the static's hitbox (0x1dff50), unless with the fire shield (3), hurt, dead or drowning, invincible or blinking, is knocked 2 px a frame away from the explosion's x and hurt (Player_Hurt 0x1e3360).
- **Draw**: types below 7 and 10. **StageLoad**: by the ring style the sprites (S1, S2, Global or 3K_Global/Explosions.bin) and Explosion.wav (S1, S2) or Explosion2.wav, the hitbox 0 of animation 2, Destroy.wav. **Serialize**: type, drawGroup, timer, parameter, aniID, soundID.

`diff_explosion.py` runs Create, Update (every type), LateUpdate (type 6 on a parent, a position or alone), Draw, StaticUpdate and StageLoad (every ring style) in the Unicorn emulator with stubs for the engine calls, the touch 0x1dff50 and Player_Hurt; the burn is the original's. It compares the entity, the static, the players, the explosions made and every call with the core: 20000/20000 identical; 50 of 50 mutants of the core are detected. `test_explosion.cpp` covers each type.

## The InvincibleStars object

Static local disassembly of SonicOrigins.exe; portable core `invincible_stars.hpp`. Registered as "InvincibleStars" (entity size 0x138, static size 6 at 0x143db5738): Create 0x1d0370, Update 0x1d09e0 and Draw 0x1d0530 (each behind a small wrapper passing SceneInfo's entity), StageLoad 0x1d0950 and the static's initialiser 0x1171d0 (the sprites 0xffff). The item boxes' invincibility makes it in the slot after the player (the shield's), with the player as data.

- **Create** (nothing in the editor; without a player it is reset at once): active 2, visible, the player's slot (+0x60), its position in all eight trail entries (+0x64..+0xa3), drawFX 1, the angles 0xb4 (+0xa4, the leading pair) and 0 (+0xa8), ink 2 (3 in competition, scene +0x4c34dc), alpha 0xff, the four animators (+0xb8, +0xd8, +0xf8, +0x118) in animations 0..3.
- **Update**: with scene +0x4c3410 the animations are set again at their frames (visible, ink, alpha as in Create). The four animators run; two counters (+0xac mod 12, +0xb0 mod 10) count without a reader. The trail moves on by one, the newest entry the player's position moved to its hitbox's centre (the body animator +0x138's hitbox 0, scene +8 without one): mirrored in x when the player's direction has bit 0, in y with bit 1 unless +0x1e4 is 1. The angles turn by 0x90 and 0x10 a frame (backwards while the direction has any bit but bit 1), kept to 0..0x1ff. Under 0x20 frames of invincibility (+0x1c4) the alpha is eight times the frames left and at 0 the stars are inactive (0); they take the player's draw group and visibility, the radius shift becomes 11 (16 px) and super (+0x1f4 2) also makes them inactive.
- **Draw**: the size follows the player's (drawFX bit 2 and the scale) unless its +0x1e8 is set (bit 2 and 0x100). Eight stars at Cos512/Sin512 of their angle shifted by the radius: animation 3 twice on the eighth trail entry (+0xa8 + 0x74, + 0x174), 2 on the sixth (+0xa8, + 0x100), 1 on the fourth (+0xa8 + 0xa8, + 0x1a8) and 0 on the newest (+0xa4, + 0x100).
- **StageLoad**: the sprites by the ring style (S1, S2, Global or 3K_Global/Invincible.bin).

`diff_invincible_stars.py` runs Create, Update, Draw and StageLoad in the Unicorn emulator with stubs for the engine calls (Sin512 and Cos512 as arbitrary functions of the angle, so each star's angle shows in its position). It compares the entity, the static and every call (each star's animator and position, the size it is drawn at) with the core: 20000/20000 identical; every line of the core runs, and 42 of 43 mutants are detected (the survivor sets the visibility in the reload branch, which the update overwrites with the player's before it ends). `test_invincible_stars.cpp` covers Create, the trail, the turning, the fade and the draw.

## The Music object

Static local disassembly of SonicOrigins.exe; portable core `music.hpp`. Registered as "Music" at 0x140034a2a (entity size 0xd8, static size 0x2a0 at 0x143db5848): Create 0x1d4a60, the Update 0x108c90 (the engine's state runner on +0x60), StageLoad 0x1d5dd0, Serialize 0x1d5c90 (trackFile +0x70, soundTestTitle +0x80, trackID +0x90, trackLoop +0x94, playOnLoad +0x98) and the static's initialiser 0x1d49d0. It is Sonic Mania Plus' music stack with Sonic 3 & Knuckles' tracks: 0 the zone, 1 invincibility, 2 speed shoes, 3 mini boss, 4 boss, 5 Knuckles, 6 act clear, 7 drowning, 8 game over, 9 super, 10 the sound test, 11 the 1up. The static holds the track names (+4, 32 bytes each) and loops (+0x204), the start position +0x244, the channel +0x248, the active +0x24c, queued +0x250, previous +0x254 and restart +0x258 tracks.

- **Create** (nothing in the editor): active 1, or 2 unless the engine is frozen; a string at static +0x260 replaces the trackFile; with a file and a track but the sound test's the name and loop are set, and the entity plays on load (playOnLoad 1, State_PlayOnLoad) or is gone.
- **StageLoad**: the tracks by the game mode (scene +0x4c3408, 4 by default): 4 and 6 the Knuckles versions (3K/InvincibilityK.ogg, MiniBossK, KnucklesK), 5 Sonic 3's (Invincibility3, MiniBoss3, Knuckles3), with Sneakers, Boss, ActClear, Drowning, GameOver, Super and the 1up (3K/Medallion.ogg with scene +0x4c34d4) and their loop points; the zone's track again unless the scene suppresses it (+0xb2cb0, then the restart track +0xc3344 if set, which is cleared); the queue emptied unless static +0x270, the restart track -1, the editor icons, the two state slots +0x278 and +0x288 cleared.
- **PlayJingle** (0x1d50a0): the track's old stack entry removed, the first free stack slot (40..47) taken, State_Jingle (fade 0.08); the power ups (priority 100, the other power up lowered to 10), drowning (10000, 960 frames), super (1000) and the 1up (100000, 224 frames); the entry playing the active track keeps its position, else the static keeps it and queues the active track; a higher entry silences it, otherwise it plays from the start.
- **PlayTrack** (0x1d5590) and **PlayTrackPtr** (0x1d5720, the entity's file as track 0): the act clear clears the stack; while the stack's last entry with a priority (0x1d5010) is the invincibility the track is only queued; the mini boss, boss and Knuckles become the restart track; the music slot 9 is emptied, the previous track kept. **TransitionTrack** (0x1d4ec0): over the super track the stack is cleared; the slot 9 fades the music out (State_PlayOnFade) and starts the queued track. **FadeOut** (0x1d4e30, not while drowning: State_StopOnFade). **JingleFadeOut** (0x1d6e70): the track's entry fades out (0.05, State_JingleFade) or ends next frame.
- **After a power up** (0x1d4d00 faded, 0x1d54b0 at once): the invincibility again while the first player is invincible and an InvincibleStars entity is active, the super track for a super player, after the super track the restart track, else the zone's; the restart track is then forgotten (-1).
- **FinishJingle** (0x1d5870): under a fade on slot 9 the entry only goes; a higher entry keeps the music; otherwise the stack's highest entry plays on from its position (faded in from 0) or the queued track does (with its position: the slot 9 fades it in, State_FadeTrackIn); restarting jingles start it from 0. Vape mode (scene +0x4c33ec) plays everything at 0.75 speed.

`diff_music.py` runs all 17 entry points in the Unicorn emulator on the music slots 9, 40..47 and a scene entity (random classes, states, priorities, volumes and positions), a random static and scene, with stubs for the engine calls (the iterator, entities, the strings, the sprites and the audio channel calls). It compares every field of the music slots, the static (the track names byte for byte), the scene's flags, the result and every call (the stream's name, position and loop, each channel's volume and speed) with the core: 20000/20000 identical. `test_music.cpp` plays the zone's track on load, the invincibility with a 1up over it and back, the fades and the restore after a power up.

## The StarPost object

Static local disassembly of SonicOrigins.exe; portable core `starpost.hpp`. Registered as "StarPost" at 0x140035a40 (entity size 0x110, static size 0x70 at 0x143db5c28): Create 0x1f9b80, Draw 0x1f9d40, the Update 0x108c90 (the engine's state runner on +0x60: State_Idle 0x1fb370, State_Spinning 0x1fb3d0), StaticUpdate 0x1fb520, StageLoad 0x1fa7a0, Serialize 0x1fa720 (id +0x70, direction +0x56, vsRemove +0x74), the static's initialiser 0x1f9990 and ResetStarPosts 0x1fa650 (the game over's continue, 0x1bd870). The entity has three animators (pole +0xa0, ball +0xc0, bonus stars +0xe0), the ball's angle +0x28 and speed +0x78, its turns +0x7c, the stars' timer +0x80, bonus stage +0x84, angles +0x88/+0x8c and radius +0x90, their hitbox +0x100..+0x106 and the players that passed it (a bit each) +0x108. The static keeps the hitbox (-8, -44, 8, 20), each player's post (slot +0x34, position +0x10, direction +0x30), the stored time (+0x3c..+0x3e), the players' bits +0x3f, the frames and sounds, and player 1's counters +0x390..+0x3a1 (+0x4c).

- **Create**: gone in competition (scene +0 2, or 3 with vsRemove); outside the editor visible in the Zone's draw group (+0x25e), active by bounds (64 px), State_Idle with the ball at 0x100; the pole's animation, the ball's (1, or 2 spinning slowly for a passed post).
- **Draw**: the pole; the ball 40 px from its arm's end at the angle (Cos1024/Sin1024, 14 px up); with a bonus stage the four stars round the post (Sin512/Cos512 at their angles, tilted by the second angle, at their radius, 50 px up).
- **CheckCollisions** (0x1f9fc0): for each active player but a sidekick that has not passed it and touches it (Player_CheckCollisionTouch 0x1dff50): State_Spinning, the earlier posts passed (the ball's animation 2), the post's slot, position and direction kept for the player; outside competition the time and player 1's counters kept (statistics callback 0x95); SPZSetup's values copied; the save's post id (SaveGame +0x174), the save routines (0x1f1320, 0x1400f0ca0, 0x1f08b0); the ball's speed by the player's (competition: pushed by its speed, else 0x40 against its direction); outside competition the bonus stars by the scene's kind (+0x4c340c: 2 at 50 rings stage 4, 3 at 25 or 50 rings and 4 at 20 rings stage 1..3 by each 15 rings, 5 at 50 rings stage 3, 6 at 20 rings stage 1..2), their animation 3..5; the player's bit, active always, the StarPost sound.
- **State_Idle**: the collisions, the bonus stars (CheckBonusStageEntry 0x1f9a10), the ball's animation. **State_Spinning**: the ball turns by its speed; in competition it slows by 8 each turn until 0x20 (10 turns set the static's +0xc), else it stops after two turns; then idle at 0x100 (active by bounds without stars).
- **CheckBonusStageEntry**: the stars turn and grow for 128 frames and shrink from 0x1d8; at 600 frames they are gone; after 60 frames player 1 touching them (their radius / 4 wide) is stored (0x1f27a0) and warped (the SpecialWarp sound, API +0xb0 with 3) to the bonus stage (0x1fd400 Rotating Slot, 0x1fd300 Glowing Spheres, 0x1fd2a0 Gachapon) unless the scene took the bonus (+0xc32d0 1).
- **StageLoad**: the frames by the ring style (S1_Global, S2_Global, Global, 3K_Global), the players' bits, DebugMode's entry; for each player with a kept post the earlier posts passed and, unless the scene says (+0xc), the time and counters back (when SceneInfo's time is 0 or not the scene's restart time), the player at the post 16 px down with its direction, the sidekick beside player 1 with the trail on it; for player 1 without one the save's post the same way (the time capped at 9:59.99 from 10 minutes, lives, rings and shield from the save, 0x1f1170); in modes 1 and 3 the players' places kept. The time cap flag, the sounds (StarPost, SpecialWarp).
- **StaticUpdate**: with AIZSetup on the first two frames, the save's AIZ flag: the intro's start, then Angel Island 1 from its start.

`diff_starpost.py` runs the ten entry points in the Unicorn emulator on four players and twenty posts (random states, ids, angles, speeds, turns, timers, bonus stages, interactions, rings and speeds), a random static, save and SPZSetup and the scene's values, with stubs for the engine calls (the iterators, entities, the animations, the trigonometry, the touch check, the sounds and the save routines). It compares every field of the posts and players, the static byte for byte, the save, SPZSetup, the scene and every call with the core: 20000/20000 identical, every line covered; 99 of 104 mutants detected, the other 5 equivalent. `test_starpost.cpp` touches a post, spins it, respawns the player there after a death, loads a post from the save and warps through the bonus stars.

## The HUD object

Static local disassembly of SonicOrigins.exe; portable core `hud.hpp`. Registered as "HUD" at 0x1400342a0 (entity size 0x340, static size 0x34 at 0x143db5688): Create 0x1ce310, Update 0x1cfc50 (inlined into its wrapper 0x1ce0d0), LateUpdate 0x1cf730, Draw 0x1ce730, StageLoad 0x1cf940, the static's initialiser 0x10d9e0, the super buttons 0x1ce110 and DrawNumbers 0x10e170. The entity keeps the positions of score, time, rings and lives (+0x70..+0x8c, per screen +0xf8..+0x174), each player's last life icon and lives as shown (+0x90, +0xa0), the super prompt's slide +0xb4, the competition's screen states (+0xb8, 0x10 each), the blinking (+0x18c..+0x195), thirteen animators from +0x198 (labels, numbers, hyper numbers, life icon, lives numbers, the lives' frame, the marker, the prompt's back, three buttons, their frame and animated button) and the centiseconds flag +0x338. The static keeps the frames (HUD.bin +4, SuperButtons.bin +6, never stored by StageLoad), the Click and StarPost sounds, the prompt in mode 2 (+0xc), the debug marker's timer +0x20 and the character swap's icon timers +0x24..+0x33.

- **Create**: nothing in the editor; the time blink flag (static 0x143db52b0 +0x39) cleared, active always, visible in the Zone's draw group (+0x262); score at (16, 9), time and rings 16 px apart below it, lives 8 px above the first screen's bottom, the same for every screen; the prompt out of sight (-32 px); the animators (the lives numbers 0xe for the S3K ring styles 4..6, the marker 0xd in mode 1), the buttons, "Show HUD" for the dev menu (API +0x600).
- **The buttons**: with a pad (input type 0x1400ddde0 1 or 9..12) the button frame (0x1400f0ca0) of player 1's controller's keys (+0x68 twice, +0x80; controller 1 for an unassigned device, API +0x530 -2), animation 1; else the type's animation, frames 3, 3 and 4.
- **Update**: the blinking cleared; the prompt's button animated while its animation is 0xb.
- **LateUpdate**: in competition (scene +0 3) each screen's state (API +0xf0 with 12 the count; the state runner 0x1400ad8f0), else the entity's own; in modes 0 and 1 the prompt slides in (8 px a frame up to 24) while the time runs with 50 rings, no super form and all emeralds in the save (0x1f0f40 +0xd0 0x7f), out to -32 otherwise; in mode 2 by the static's +0xc, out to -64. While it slides in the buttons follow the device (global 0, 3 or 0xff).
- **StageLoad**: HUD.bin and SuperButtons.bin by the ring style (S1_Global 0..1, S2_Global 2, 3K_Global 4..6, else Global), the sounds, the prompt off.
- **Draw** (with the scene's +0x4c34e4; mode 4 of +0x4c3510 hides it, mode 2 only shows the lives, both set +0x4c3524): for the screen's player the debug marker while its timer runs (competition: the other players' markers), the score (99 px right of its label, 11 px down), the time (9:59 from ten minutes or capped, +0xc3350; blinking in the ninth minute outside the option +0xc2cb4 0x20 or with the static's flag; with +0x338 the centiseconds), the rings (blinking red at none; the hyper numbers with the hyper ring); with SceneInfo's debug mode the camera's and the player's positions in hex instead of the prompt (its back, the button dimmed with ink 1 when the player may not turn super, Player static +0x12b8). Then the lives (+0x4c34e8): the character's icon (its top bit; with the option 0x40 the last frame and the scene's +0x4c34e0; the generic icon with 0x14285ab3c 0), a player without one keeps its last; in mode 1 the sidekick's icon (hidden while dying with +0x308) and the next three characters of the swap queue (+0x4c33e4), each blinking by its timer; else the S3K layout (the frame, "SONIC" and the lives numbers, the name left with +0x4c3528) or the generic one.
- **DrawNumbers**: right to left from x, each digit's width back; with no count given at least one digit.

`diff_hud.py` runs the eight entry points in the Unicorn emulator on four players, the HUD, four cameras, a random static and the scene's, SceneInfo's, the screens' and the globals' values, with a random frame table under the animators and stubs for the engine calls (the iterator, entities, the screen count, the sprites and animations, the device, the viewable variable) and the routines of others (the state runner, the save RAM, the input type, the button frame, Player static +0x12b8). It compares every field of the HUD and the players, the static, the scene and every call (with the frame drawn) with the core: 20000/20000 identical, every line covered but one (two minute digits with the option 0x20, unreachable: from ten minutes the time is 9:59); 122 of 124 mutants detected, the other 2 equivalent. `test_hud.cpp` covers the loads, Create, the buttons, the score, time, rings and lives, 9:59, the prompt sliding in and out, the hyper ring and the hidden HUD.

## The TitleCard and FXFade objects

Static local disassembly of SonicOrigins.exe; portable core `title_card.hpp`. The time starts when the act's title card has left: its State_MoveOut sets SceneInfo's timeEnabled (+0x3c), which the engine's timer and the HUD read.

TitleCard is registered with entity size 0x150 and static size 0x48 (0x143db5c88): Create 0x1fb950, Draw 0x1fbc80, StageLoad 0x1fc010, Serialize 0x1fbf90, the static's initialiser 0x1fb8f0, the generic Update 0x108c90 with the states State_Init 0x1fc0e0, State_MoveIn 0x1fc2b0, State_Wait 0x1fc7d0, State_WaitFade 0x1fc850 and State_MoveOut 0x1fc410. The entity keeps the zone's name (String +0x70, its width +0x80), the act +0x84, four flying parts of 0x14 bytes (banner +0x88, name +0x9c, "ZONE" +0xb0, act +0xc4: x, y, target, delay, speed), the wait +0xd8, the frames out +0xd9, the parts in place +0xda, the fade +0xe0, three animators from +0xe8 (banner, act, font) and noBanner +0x148. The static keeps the frames (+4) and the strings "ZONE" (+8) and "ZOO" (+0x18).

FXFade is registered at 0x140030640 with entity size 0xa8 and static size 6 (0x143db4808): Create 0x188100, Draw 0x1881f0, Serialize 0x1882c0, the static's initialiser 0x1171d0, the generic Update with State_FadeIn 0x188410, State_FadeInBlack 0x188460, State_FadeOut 0x1884f0 and State_Wait 0x1885a0. Its fields from +0x70: timer, speedIn, wait, speedOut, color, oneWay, eventOnly, overHUD, fadeOutBlack, transitionScene and the three channels' offsets.

- **TitleCard Create**: gone with scene +0x4c3410 2; active always, visible one group above the Zone's (+0x262); "UNTITLED" without a name; the positions for the screen's size (offset by half of what it exceeds 320x224): the banner drops from above in 11 steps to y 176, the name, "ZONE" and the act come in from the right a twentieth of the screen's width a frame (to x 288, 288 and 232) and leave 1, 3, 5 and 7 frames after the start of State_MoveOut; without the banner the name is centred. With scene +0x4c3510 2 or 4 the time runs at once and the card is gone; else State_Init.
- **State_Init**: the animators (the banner's frame by the ring style: 5 S3, 6 S&K, else 2; act 1 as 0 with +0x4c3414), the statistics callback (API +0x608, 0x3ee), State_MoveIn; unless +0x4c3410 an FXFade (API +0x70) black (timer 0x200, speed in 0x20) in the Zone's group, and the engine paused (SetEngineState 2).
- **State_MoveIn**: the banner down by its speed (its y compared as a 16.16 value with the pixel target, as the original does), the others left by theirs, each flagged in place; with all four State_Wait.
- **State_Wait**: 90 frames; then the fade clears (State_FadeIn), State_WaitFade and the engine runs again (SetEngineState 1). **State_WaitFade**: State_MoveOut once the fade is gone.
- **State_MoveOut**: each part leaves after its delay at twice its speed (the banner up, the others right) until off screen; then the time runs and the card is gone; with scene +0x18 the players' cameras (slot 60's camera on State_FollowXY with the player as target) and bounds (the screen's left and the foreground layer's width) set up again and +0x18, +0x4c3410 and the Zone's +0x18 and +0x224 cleared.
- **Draw**: with the banner the red bar (API +0x2b8, 64 px wide, 0xe00000) and the banner; the act unless it is 2..4; the name right-aligned; "ZONE" for acts 0..2, "ZOO" from 4.
- **FXFade**: Create (not in the editor) visible, active 2, group 14 in the menus, 15 without a Zone, else the Zone's (one lower unless overHUD); speeds 0x20 by default, the colour from the data, State_FadeOut with a timer else State_FadeIn. Draw fills the screen (API +0x320) by the timer less each channel's offset. FadeIn counts down, then stops (oneWay) or is gone; FadeOut counts up to 0x200, then stops (loading the scene with transitionScene), waits or fades in (to black with fadeOutBlack 1); FadeInBlack takes the highest channel of the colour down until black.

`diff_title_card.py` runs the eleven entry points in the Unicorn emulator on four players, the card, its fade, five cameras, random statics and the scene's, SceneInfo's, the first screen's and the Zone's values, with stubs for the engine calls (the iterator, entities, SetEngineState, CheckSceneFolder, LoadScene, strings, rectangles, sprites, text, FillScreen, animations, string widths, the tile layer, the statistics callback). It compares every field of the card, the fade, the players and cameras, both statics, the scene and every call with the core: 20000/20000 identical, every line covered but the two runners' fallback for foreign states (the original never sets one); 124 of 126 mutants detected, the other 2 equivalent (the sign of a 16.16 value's pixel row is the value's own). `test_title_card.cpp` runs a whole card with its fade on a 424x240 screen (moving in for 29 frames, 90 waiting, 17 clearing, as in the game) and the fade's states on their own.

## The Animals and ScoreBonus objects

Static local disassembly of SonicOrigins.exe; portable cores `animals.hpp` and `score_bonus.hpp`. A destroyed badnik (Player_CheckBadnikBreak 0x1dd0d0) leaves an animal (its data points at the type + 1), an explosion and its points.

Animals is registered with entity size 0xb0 and static size 0xd8 (0x143db5308): Update 0x1bdab0, Draw 0x1bdbb0, Create 0x1bdb20 (to 0x1bde60), StageLoad 0x1be470, Serialize 0x1be410, the static's initialiser 0x1bdb10 (to 0x1bdc10); the states State_Fall 0x1be5e0, State_Bounce 0x1be4d0, State_Fly 0x1be770, State_IntroBounce 0x1bea20, State_IntroFly 0x1beb40, State_Placed 0x1bed50 and State_FlyAround 0x1be840; CheckDirection 0x1bddc0 and the ground check 0x1beed0. The entity keeps the parent slot +0x38, the tile collisions +0x48, the state +0x60, the timer +0x70, type +0x74, behaviour +0x78, the animator +0x80, the hitbox +0xa0 and the offset +0xa8. The static keeps the frames (+4), whether Platforms (+0x10) and Bridges (+0x14) are loaded, and four tables of twelve types: the hitbox's half height (+0x18), the gravity (+0x48: 0x1800 for the flyers 0 and 8, else 0x3800), the hop (+0x78) and the run (+0xa8).

- **Create**: active 4 for behaviour 2, else 2; visible, flipped, 64 px range, the Zone's group +0x25e. A type 0 animal is type 2 one time in 256 (RandSeeded with the Zone's seed +0x890 0x15); the scene's flag +0x4c33f0 bit 0 makes every animal type 2. With data: 4 px a frame up (down with floor mode 2), State_Fall, an 8 px wide hitbox of the type's height, animation 2 × type. Without: behaviour 1 hops or flies at once (types 0, 5 and 8 fly) away from player 1 with the scene's tile collisions (+0x4c34a8); the others State_Placed, behaviour 3 the intro's hop or flight; animation 2 × type + 1. Always faced left at the end.
- **Update**: the state; behaviour 0 off screen (API +0x80) is gone. **Draw**: upside down with floor mode 2.
- **State_Fall**: falls by 0x3800; on the ground the running animation, behaviour 1 one group below player 1, hopping or flying off. **State_Bounce** and **State_Fly**: move with the type's gravity; on the ground the next hop (CheckDirection: behaviour 1 away from player 1, 2 at random); the hop's frame by its direction, the flyers animated.
- **State_IntroBounce** and **State_IntroFly**: fall by 0x3800 (0x1800); on the floor 8 px down a hop of 1 px plus up to 2 px a frame, one time in three to the right when carried (+0x38), else to the left; the flyer's frame from the timer.
- **State_Placed**: carried at its offset by the entity in slot +0x38 while the timer runs; then behaviour 4 flies around (State_FlyAround: towards player 1 by 0xc00 a frame, at most 2.5 px, 64 px over it, bobbing by Sin512), the others fall; one group up (+0x25f).
- **The ground check**: the tiles (ObjectTileCollision, the type's height down, up with floor mode 2, not while moving away from the floor); the Platforms (not in the states 0x1ab6d0 and 0x1ac9c0; at their drawn position for the check: the box for the solid ones, the touch and the 0x3800 speed test for type 2, which also scrolls the Zone's layer +0x246 when the animal is on the layers +0x254); the Bridges (between the ends, the sag of Sin512 × depth at the position, a hitbox 8 px over or under it by the speed).
- **StageLoad**: 3K_Global/Animals.bin; the Platform and Bridge flags by their statics (0x143db4ee8, 0x143db4968). **Serialize**: type and behaviour.

ScoreBonus is registered with entity size 0x88 and static size 6 (0x143db5a18): Update 0x1f2c50, Draw 0x10f600, Create 0x1f2c30 (to 0x1f2d10), StageLoad 0x1f2df0, the static's initialiser 0x1171d0. Create sets animation 0 (the maker sets the frame, +0x70, to the combo) and, outside the editor, active 2, visible in the Zone's group +0x25e (flipped in mode +0x4c3510 3), 3 px a frame up and the timer 0x18. Update: with Mania's rings (style 3) 2 px a frame up and gone after the timer; with S3K's (4..6) up with 0x1800 gravity and gone when it falls. StageLoad: ScoreBonus.bin of S1_Global (styles 0, 1), S2_Global (2), Global (3) or 3K_Global (4, 5).

`diff_animals.py` runs the nine entry points in the Unicorn emulator on player 1, the animal, three Platforms, three Bridges and two carriers with random statics and the scene's and Zone's values, with stubs for the engine calls (the iterator, SetEditableVar, GetEntity, ResetEntity, CheckOnScreen, Sin512, RandSeeded, DrawSprite, the animations, GetHitbox, the tile layer, the touch, the box and ObjectTileCollision, the collisions fixed functions of their arguments that may move the animal). It compares every field of the animal, the Platforms, both statics, the layer's scroll and every call with the cores: 20000/20000 identical, every line covered but the runner's fallback for a foreign state; 111 of 118 mutants detected, the other 7 equivalent (the speed tests at the Platforms and Bridges the tile check's own direction test already decides, the Bridge's two slopes meeting at its centre, the fly-around's two steps that cancel at the target, the types past 11). The animal types of a zone are the Animals static's +8 and +0xc, set by the zone's setup (S3K_AIZSetup's StageLoad 0x276410: 0 and 5). `test_animals.cpp` follows a badnik's animal from the fall to its hops, a flyer, the type 2 chance, the placed, intro and flying-around animals, the ground on a Platform and a Bridge, and the points with S3K's and Mania's rings.

## The Cyclone object

Static local disassembly of SonicOrigins.exe; portable core `cyclone.hpp`. The Cyclone (Rhinobot, three in AIZ act 1) is registered with entity size 0xe8 and static size 0x10 (0x143db7ba0): Update 0x27c550, Draw 0x27c540 (to 0x27ca40), Create 0x27c5b0 (to 0x27c8e0), StageLoad 0x27cd20, Serialize 0x27cc90 (direction), the static's initialiser 0x1078f0 (no frames, no sound: 0xffff). Two state slots: the state at +0x60 (State_Init 0x27d020, State_Move 0x27d0d0, State_Huff 0x27d2a0, State_Charge 0x27ce60, State_Fall 0x27cf00) and a second at +0x70 for the next step (the skid 0x27cb70, the turn 0x27d380, the charge's start 0x27ccc0). The entity keeps the timer +0x84, the way it faces +0x88 and moves +0x8c, the dust +0x90, the acceleration +0x94, the top speed +0x98, its start +0x9c/+0xa0 and start direction +0xa4, the body's animator +0xa8 and the dust's +0xc8. The static keeps the hitbox (-14, -9, 23, 15) at +4, the frames +0xc (`<zone folder>/Cyclone.bin`) and Stage/Huff.wav +0xe.

- **Create**: visible in the Zone's group +0x25e, active 4, 128 px range, its start kept, flipped by its direction; animations 0 (body) and 2 (dust); State_Init (active 2, moving and facing its start direction, 0x1000 acceleration to a top speed of 3 px a frame).
- **State_Move**: the ground check (0x27c5d0: ObjectTileGrip 4 px ahead and 15 px down; without floor ahead a wall (ObjectTileCollision) or the floor under it gone (State_Fall) decides; then the FG High tile 4 px ahead and 19 px down, else FG Low's, whose angle over 0x10 (under 0xf1) against its way turns it back) turns it at once at an edge, a wall or a steep slope. With the nearest player (0x1e2990: the least |dx| + |dy|, else slot 0) within 32 px up or down and 96 px in front, not skidding: State_Huff (32 frames, the dust and Stage/Huff.wav when on screen), then the charge at 4 px a frame until an edge or a wall. Otherwise it speeds up; at its top speed (or 0) the second slot runs: the skid (animation 1, faces back, acceleration and top speed turned), and at a standstill the turn (moves the other way, animation 0). Skidding below 2.5 px a frame it huffs once.
- **State_Fall**: falls by 0x3800 until it grips the floor 16 px down, lands with a huff and runs on.
- Each state ends with the animations, the touch (Player_CheckBadnikTouch, then Player_CheckBadnikBreak with destroy 1) and the off-screen check: off screen with its start off screen (API +0x80, +0x88) it starts again there. In scene mode 4 (+0x4c3510) it is removed behind the Zone's +0x190. **Draw**: the dust 13 px behind it while moving (at it otherwise), then the body.

`diff_cyclone.py` runs the five entry points in the Unicorn emulator on four players and the Cyclone with random statics, Zone values and tiles, with stubs for the engine calls (the iterator, GetEntity, SetEditableVar, ResetEntity, CheckOnScreen, CheckPosOnScreen, the animations, DrawSprite, GetTile, GetTileAngle, ObjectTileGrip and ObjectTileCollision as fixed functions of their arguments that may move it, the sound) and the touch, break, debug list and class list hooked: 20000/20000 identical, every line covered but the runners' fallbacks for a foreign state; all 77 mutants detected. `test_cyclone.cpp` follows the patrol, the huff and charge, an edge, a fall, a break and the restart.

## The Tulippon object and Player_ProjectileHurt

Static local disassembly of SonicOrigins.exe; portable cores `tulippon.hpp` and `player_projectile.hpp`. The Tulippon (Bloominator, two in AIZ act 1) is registered with entity size 0x98 and static size 0x18 (0x143db7fc0): Update 0x108c90 (the state slot +0x60), Draw 0x2201c0 (the animator +0x78), Create 0x288980 (to 0x2889a0), StageLoad 0x288c40, the empty Serialize 0x98b20, the static's initialiser 0x12ad30 (no frames, no sound: 0xffff). The static keeps the flower's hitbox (-12, -20, 12, 20) at +4, the ball's (-4, -4, 4, 4) at +0xc, the frames +0x14 (`<zone folder>/Tulippon.bin`) and Stage/Shot.wav +0x16; the entity a timer at +0x70.

- **Create**: visible one draw group over the Zone's +0x25e, active 4, 128 px range, flipped. Without data the flower (animation 0, State_Init 0x289000: active 2, the timer 0, State_Idle at once); with data a ball (the Zone's group, animation 2, State_Ball 0x2892d0).
- **State_Idle** (0x288f50): on screen (+0x5e) it counts to 60, then animation 1 again and State_Shoot. **State_Shoot** (0x288dc0): at 14 a ball to the left, at 44 one to the right (CreateEntity with data 1, 1 px left of and 22 px above the flower, 1 px a frame sideways and 5 px a frame up, Stage/Shot.wav), at 29 animation 1 again, at 49 State_Idle with the timer -60, so the salvos come every 120 frames. Each of the flower's states ends with the animation, the touch (0x288ba0: Player_CheckBadnikTouch, then Player_CheckBadnikBreak with destroy 1) and, off screen (API +0x80), Create again without data.
- **State_Ball**: off screen (API +0x80 not 1) it is gone (API +0x60); else it moves, falls by 0x3800, is animated, and a player it touches (Player_CheckCollisionTouch 0x1dff50 with the ball's hitbox) gets Player_ProjectileHurt.
- A second set of states (0x289050: two balls at once; 0x289180, 0x289210, 0x289290: removed behind the Zone's +0x190) belongs to another object's script (0x3acc05) and is not part of the object's own behaviour.

**Player_ProjectileHurt** (0x1de0f0; player, shot) returns 1 when the shot bounces off: the fire, lightning or bubble shield (+0xe8 2..4); character 4 in the animations 0x47, 0x49 or 0x4a; character 2 in the animations 0x4b..0x4e with the shot above it (below it with the scene's gravity +0x4c34ac 2, at any height with another non-zero value); or the player's Shield entity (slot Player static +0x1174 plus the player id +0x196) in the insta-shield's attack (+0x68 0x1f3ac0). The shot then flies away from the player at 4 px a frame (ATan2 of the player's position from it, -Cos256 and -Sin256 of the angle << 11) and its interaction (+0x4c) is cleared. Otherwise it returns 0, and a player not hurt, dead or drowning, invincible or blinking gets 2 px a frame away from the shot (to the left unless past it) and Player_Hurt (0x1e3360 with 0).

`diff_tulippon.py` runs the five entry points in the Unicorn emulator on four players, the flower and the ball it makes, with stubs for the engine calls (the iterator, ResetEntity, CreateEntity, CheckOnScreen, DrawSprite, the animations, GetSfx, PlaySfx) and the touch, break, player touch, ProjectileHurt, debug list and class list hooked: 20000/20000 identical, every line covered but the runner's fallback for a foreign state. `diff_player_projectile.py` runs 0x1de0f0 on random characters, animations, shields, states, timers, positions, Shield entities and gravity, with stubs for GetEntity, ATan2, Cos256 and Sin256 and Player_Hurt hooked: 20000/20000 identical, every line covered. 78 of 80 mutants are detected; the other two are equivalent (the ball's animation and its fall swapped, nothing reading between them; the animation test written as 0x47 or 0x49 of the 16-bit animation). `test_tulippon.cpp` follows the wait, the two salvos, the remake off screen, the break, a ball's flight, its hurt and the bounces.

## The Saruder object (Monkey Dude)

Static local disassembly of SonicOrigins.exe; portable core `saruder.hpp`. The Saruder (five in AIZ act 1) is registered with entity size 0x160 and static size 0x80 (0x143db7e60): Update 0x108c90 (the state slot +0x60), Draw 0x2851f0 (through 0x284fb0), Create 0x284fe0 (through 0x284fc0), StageLoad 0x2859c0, Serialize 0x285810 (direction, nummoves +0x108), the static's initialiser 0x284f20 (no frames, no sound). The static keeps the monkey's hitbox (-10, -21, 7, 4) at +4, the coconut's (-4, -4, 4, 4) at +0xc, three animators (+0x18 the arm's segment, +0x38 animation 1 at the hands, +0x58 the coconut in the hand), the frames +0x78 (`<zone folder>/Saruder.bin`) and Stage/Drop.wav +0x7a.

- **Create**: visible in the Zone's +0x25e, active 4, 128 px range, flipped, its start (+0xf4, +0xf8, the direction +0xfc), three moves if none set. Without data the monkey (animation 0, the hand +0x138 animation 3, State_Init 0x285e10); with data a coconut (animation 4, State_Coconut 0x285d00).
- **State_Init**: active 2, 1 px a frame down, the hands (+0x100) at its height, one move, State_Wait 0x285fa0 at once; then the four segments straight down, waiting 0, 8, 16 and 24 frames, each running its own state slot (+0x80, +0x90, +0xa0, +0xb0); and its body, a Debris (CreateEntity with data 3, permanent +0x44, animation 1, the Zone's +0x25f) running 0x2850f0, which keeps it at the monkey's x and hands' height. The two keep each other's slot in +0x38.
- **Climbing**: State_Wait counts down, then State_ClimbHands (0x2860a0) moves the hands for 8 frames, State_ClimbBody (0x286010) the body for 8; after the moves (+0x104) it turns, waits 60 frames and takes `nummoves` moves again.
- **The arm**: each segment first turns out to 0x80 at 4 a frame (0x285bc0); once all four are done (+0x74 0xf) they swing (0x285c60) towards a target, each after a wait of its index x4: the first's target its angle moved by Rand(0, 0x60) the other way, within 0x20..0x80.
- **The throw** (the monkey's states end with 0x2854d0): the nearest player (0x1e2990) ahead, at most 128 px away, below a line 32 px above it and at most 128 px below, with it on screen, starts it (+0x10c 1): the segments swing back to 0xb0 at 5 a frame (2), then forward to 0x60 (3), and with the last at 0xa4 or less a coconut leaves the hand 2 px a frame ahead and 4 px up with Stage/Drop.wav (4). One coconut a life. The same function breaks it on a player's touch (Player_CheckBadnikTouch, Player_CheckBadnikBreak with destroy 1; its body goes if the link is still there, which a destroy has cleared, so the body is left following an empty slot until it is off screen) and, off screen with its start too (API +0x80, +0x88), clears its body and makes it again at its start.
- **State_Coconut**: it moves, falls by 0x3800, is gone off screen, else animates and calls Player_ProjectileHurt on a player it touches (hitbox +0xc).
- **Draw**: a coconut its animator; the monkey its arm's root 13 px ahead and 2 px up (4 with the body's frame not 0), the four segments along their angles (Sin256 and Cos256 << 11), the last the coconut until thrown, then the body and the hands.

`diff_saruder.py` runs Update, Draw, Create, the Debris' state, StageLoad and the static's initialiser in the Unicorn emulator on four players, the monkey, its coconut, its Debris and a linked entity, with stubs for the engine calls (the iterator, GetEntity, GetEntitySlot, ResetEntity, CreateEntity, CheckOnScreen, CheckPosOnScreen, Sin256, Cos256, Rand, DrawSprite, the animations, GetSfx, PlaySfx) and the touch, break (with or without clearing the monkey), player touch, ProjectileHurt, nearest player, debug list and class list hooked: 20000/20000 identical, every line covered but the runners' fallback for a foreign state. 99 of 101 mutants are detected; the other two are equivalent (the distance's sign test with 0 included; the throw's counter set to 4 where it is always 3). `test_saruder.cpp` follows the climb, the arm's swing, the throw and the coconut, the break, the return to its start and the drawing.

## The Platform object

Static local disassembly of SonicOrigins.exe; portable core `platform.hpp`. The Platform (three in AIZ act 1, all type 2 with collision 0: AIZ's floating grass blocks) is registered with entity size 0x148 and static size 0x80 (0x143db4ee8): Update 0x1aebe0 (through 0x1117c0), StaticUpdate 0x1aeb30, Draw 0x1a60a0, Create 0x1a4d70 (through 0x1a4cc0), StageLoad 0x1aa700, Serialize 0x1aa580 (type, amplitude, speed, hasTension, frameID, collision, tileOrigin, childCount, angle, chainDir). Origins' Platform grew from Mania's: 25 types instead of 16, 22 collision modes instead of 16, a stood player kept only while on the ground, and the player moved by the collision-checked move 0x2d61d0. The static keeps the frames (+4), the players' stood positions this frame (+8), the sounds (+0x28..+0x3a, the pulley's +0x34), the chain's first link's distance (+0x70, in 16 px) and type 12's offsets (+0x74, +0x78).

- **Create**: active in bounds, the amplitude shifted down by 10, visible, the Zone's +0x25e plus one (in game the animation frame's character '1' to '4' picks +0x25e, +0x25f, +0x25e - 1 or +0x260 + 1), the centre and drawn position at its position. Per type the update range and the state: 0 fixed (0x1ab8b0), 1 falls (0x1ab630, amplitude x 0x3800), 2 linear (0x1acb50, the angle becomes the rotation), 3 circular (0x1aac50), 4, 12 and 14 swing on a chain (the angle from the timer, the drawn position on the chain), 5 to 11 and 13 to 25 their own states. A frame past the animation's frame count goes on to the next animations. In game the hitbox from the animation (hitbox 1 for every collision but 0 and 4; (-32, -16, 32, -8) without one; 8 px deep for the platform collision), the collision slot (+0x70) from a table of 22, the children's tile collision off and the update range y at least their distance plus 128 px.
- **Update**: the position the drawn position's whole pixels; with tension the stood angle (+0xc0) sinks the platform 4 a frame up to 0x40 while stood, back while not; the offset (+0xb0) is the move this frame in whole pixels; the collision runs unless the state is 0x1ab6d0 or 0x1ac9c0. The children in the following slots move with it (a monitor is held at its place, a Spikes keeps the move, a Platform moves its centre). Then the animation (collision 0x1a8050 counts its frame down by the Zone's timer unless it moves forward).
- **State_Fixed** stays at its centre, **State_Linear** moves along the amplitude by Sin1024(Zone timer x speed + rotation); both sink by the stood angle's Sin256 << 10.
- **Collision_Platform** (0x1a7760): every player whose +0xe8 is below 5 that falls onto the animation's hitbox 0 (Player_CheckCollisionPlatform), its velocity raised by a rising platform, stands on it (0x1a5f80): on the ground, the platform marks it (+0xc4), a falling platform's timer starts (30; 1 for Mighty's hammer drop); the first platform under a player keeps its position, and it is moved by the platform's offset.
- **Draw**: a swing's chain (links every 1024 << 6 from the static's distance, flipped in turn, rotated, the anchor at the centre), then the platform at its drawn position (a rectangle 64 x 32 without frames).
- **StaticUpdate**: the stood positions cleared each frame (paused: the pulley's sound stopped).

Not reconstructed: the other 40 states and collisions (their addresses are set and their slots run nothing), type 23 (ICZ's chain of platforms it makes in the following slots; here a fixed platform), the zone-specific StageLoad.

`diff_platform.py` runs Update (with State_Fixed, State_Linear, Collision_Platform and the stood handler), Create (every type but 23), Draw and StaticUpdate in the Unicorn emulator on four players, the platform and four children, with stubs for the engine calls (the iterator, GetEntity, GetEntitySlot, Sin1024, Cos1024, Sin256, DrawRect, DrawSprite, SetSpriteAnimation, GetHitbox, GetFrameID, ProcessAnimation, StopSfx, IsSfxPlaying), Player_CheckCollisionPlatform (that may move the player), the move 0x2d61d0, the ScreenWrap check and hook, and the other states and collisions hooked: 20000/20000 identical, every line and branch covered. 125 of 130 compiling mutants are detected (three more do not compile); the other five are equivalent (only types 4 and 12 reach the swing's type test; a distance of 0 either way; the offset is always whole pixels; a zero offset subtracted; the animation speed's sign for a product tested against 0). `test_platform.cpp` follows a linear platform's float, a player landing, sinking it and riding it, the angle coming back, a falling platform's timer, a fixed platform, the drawing of a platform and a swing's chain, and the stood positions cleared.

## The CollapsingPlatform object

Static local disassembly of SonicOrigins.exe; portable core `collapsing_platform.hpp`. The CollapsingPlatform (four in AIZ act 1, at (7536, 1008), (8688, 640), (9328, 944) and (9616, 908): types 1, 1, 1 and 0, 96 x 64 px (the last 96 x 80), respawning, target layer 3, delay 10) is registered with entity size 0x2d8 and static size 0x58 (0x143db4b20): Update 0x192770 (to 0x194600), Draw 0x192860 (to 0x193b30), Create 0x192840 (to 0x192870), StageLoad 0x194570, Serialize 0x194420 (size, respawn, targetLayer.id, type, delay, eventOnly, mightyOnly, buttonTag, shift) and the static's initialiser 0x192780. A ledge's tiles lie in the stage's "Platform" layer (AIZ1: layer 3), which the Zone's stage load (0x1fefa4..0x1ff0c4) adds to the collision layers (+0x240) with FG Low and FG High; the platform reads them (up to 256) and, when it breaks, hands each to a BreakableWall piece. The entity keeps the size +0x70, respawn +0x78, the target layer +0x7c, type +0x7e, delay +0x80, eventOnly +0x84, mightyOnly +0x88, buttonTag +0x8c, shift +0x90, the timer +0x98, the tiles +0x9c, the hitbox +0x29c, the stood position +0x2a4, its origin +0x2a8, the wrap flag +0x2b0, the setup flag +0x2b4 and the fall factor (float) +0x2d0.

- **Create**: visible, the Zone's +0x25e, the origin; outside the editor the position snapped to 8 px, the draw group the Zone's +0x25f, or with scene +0x4c34dc the layer +0x242 (target 0, draw group +0x25e) or +0x244, else the target layer's own draw group; a size from the data, the fall factor 1, 0.5 for a buttonTag in ICZ and HPZ (in LBZ only without eventOnly), 1.5 in LBZ without one and in AIZ 0.75 (1.25 with a shift); the wrap flag for a ScreenWrap above it; active in bounds, 128 px range; the tiles read (0x193a20) row by row from the target layer, the hitbox the size's halves (16 px higher on top), with the wrap flag the wrapped rows written; the state by type: 0 Left 0x193430, 1 Right 0x1936b0, 2 to 9 their own.
- **The setup** (0x193ef0, on the first Update): with a buttonTag the Buttons and TurretSwitches of that tag are linked (the switch list, growing by 0x149f00) and the update range widened to reach them.
- **Update**: visible only in debug mode (DebugMode's +0x2230). A broken respawning platform (active 2) writes its tiles back once off screen. Otherwise, with the timer at 0, every player on it (Player_CheckCollisionTouch on the hitbox) on the ground, in collision mode 0, no sidekick, without eventOnly and with a delay below 0xffff (for mightyOnly only Mighty's hammer drop) marks it: the delay starts (a delay of 0 breaks at once), Mighty's hammer breaks it; with the timer running it counts down. Breaking (not type 8) runs the state, plays LedgeBreak (LedgeBreak3 from scene +0x4c3404 4) and, respawning, clears the timer and goes inactive (2), else the entity is reset. With eventOnly a linked switch pressed starts the delay.
- **Left / Right** (types 0 and 1): a BreakableWall (data 2) per tile at the tile's centre, with the tile, the layer, the draw group, the wrap flag, its tile position and the timer ((2 x column - row + rows) x 3 x the fall factor, the column counted from the falling side, both shifted down by the shift).
- **Draw**: the outline (four DrawLine, 0xe0e0e0) and a TicMark at each corner (direction 0 to 3).
- **StageLoad**: Global/TicMark.bin and the sound.

BreakableWall (entity size 0xd8, static size 0x148 at 0x143db4910): Update 0x108c90 (the state +0x60), Draw 0x189b40 (to 0x18a990: the draw state +0x70, then a wrapped wall's tiles), Create 0x189b50 (to 0x18a570), StageLoad 0x18c020 ("Far Plane" into the static's +0x12e). A piece (data 2) is visible, rotated when it has a speed, active normally, with a spin of Rand(-8, 8) and a 64 px range. It waits (0x18cc50), counting its timer down while on screen (off screen it clears its tile and goes); at 0 it clears its tile in the target layer (and the wrapped row), and the Far Plane's behind a low draw group, and falls (0x18cbb0: the speed and 0x3800 gravity, the spin, until off screen, or 120 frames for a low one), drawn as its tile (0x18c890). Data 1 falls at once.

Not reconstructed: the collapse types 2 to 9 (their slots run nothing), the editor. BreakableWall's wall (data 0): see below.

`diff_collapsing_platform.py` runs Update (with the Left and Right states and the setup), Create, Draw, StaticLoad, StageLoad, and BreakableWall's Create (data 1 and 2), Update (wait, fall, draw) and Draw in the Unicorn emulator on four players, the platform, four switches and the pieces it makes. It stubs the engine calls (the iterator, BreakForeachLoop, CreateEntity, ResetEntity, CheckOnScreen, CheckSceneFolder, GetTile, SetTile, GetTileLayer, DrawLine, DrawSprite, DrawTile, Rand, the animations and sounds), Player_CheckCollisionTouch and the switch list's growth, and hooks the other states: 20000/20000 identical, every line covered but the wall's return. 121 of 128 compiling mutants are detected (six more did not compile and were replaced by compiling ones, all detected); the other seven are equivalent (the 8 px snap that leaves the tile row as it is, a column test the loop repeats, a switch distance of 0 either way, a range set to its own value, a draw group both branches set, an empty switch list, the last corner reached either way). `test_collapsing_platform.cpp` follows AIZ1's first ledge: Create, a player starting the delay, the break into 24 pieces from the right, the pieces clearing their tiles and falling, the respawn, a ledge without respawn, a piece off screen and the Draw.

## The BreakableWall object

Static local disassembly of SonicOrigins.exe; portable core `breakable_wall.hpp` (the pieces are `collapsing_platform.hpp`'s). HCZ act 2 has 35 side walls (type 0, mostly 2 x 4 tiles, targetLayer 4: FG High, five for Knuckles only), the first at (2128, 1568). AIZ act 1 has two BreakableWalls, both floors (type 1) of 2 x 7 tiles in the Platform layer (targetLayer 2): (10432, 1144), topOffset 18, under an AIZRockPile, and (5120, 1112), topOffset 28, Knuckles only. AIZ act 2 has five ceilings (type 5, 2 x 7, topOffset 24, the first at (576, 824)) besides six floors, LBZ five ceilings, ICZ act 2 seven cork floors (type 6, 2 x 7, repeat 4, topOffset 14, the first at (12336, 1560)); the burrowing floors (types 2 to 4) are in no S3K scene. The wall keeps type +0x80, onlyKnux +0x84, onlyMighty +0x88, the size +0x8c (whole tiles once created), unbreakableThrowingHammer +0x94, the layer +0x9a, the gravity +0xac, the hitbox +0xb0, its start +0xb8, the wrap flag +0xc0, the layer's draw group +0xc4, reverseX +0xc8, reverseY +0xcc, repeat +0xd0 and topOffset +0xd1 (Serialize 0x18bea0); the static (0x143db4910) the TicMark animator +8, the frames +0x28, the break sound +0x12c, the Far Plane +0x12e and Scratch +0x130 layers and the zone flags +0x134 (CNZ and AIZ), +0x138 (outside LBZ), +0x13c (how the pieces fly: 1 AIZ, 2 CNZ and LBZ, 3 MGZ, 4 ICZ) and +0x140 (set). The Platform layer's tiles carry no solidity: a floor is solid only through its box.

- **Create** (0x18a570, data 0 in game): the start and gravity 0x3800, hidden and flipping, the wrap flag for a ScreenWrap whose +0x78 x 1.5 is at or below it, active in bounds with a 128 px range; the layer by targetLayer (0 FG Low with the Zone's +0x25e, 2 the Platform layer with +0x25f + 1, else FG High with +0x25f), drawn in that group (with the wrap flag the layer's own); the size's whole parts; the states by type (0: 0x18ce70 with 0x18c8e0, 2 x 4 tiles by default; 1 State_Floor 0x18cb80, 2 x 2; 2 and 3: 0x18c110, 4: 0x18c140, 2 wide; 5 State_Ceiling 0x18c2f0, 2 x 2, all four drawn by 0x18c5f0; 6: 0x18c320 with 0x18c350, 2 x 8); the hitbox the size's halves, its top lowered by topOffset.
- **State_Wall** (0x18ce70, then 0x18add0): visible in debug mode or with the wrap flag. A thrown hammer touching it (unless unbreakableThrowingHammer or onlyKnux) breaks it from the hammer's side. A player that may (as the floor's eligibility) and is no sidekick, with no hammer break, touching it (Player_CheckCollisionTouch) breaks it from its side when rolling on the ground at 4.5 px or faster, with a shield value of 5 or more or a dashing fire shield (the shield entity's animation 2), as super Sonic, as Knuckles or as Amy swinging her hammer: the pieces from the far edge, the sound, the wall gone, no score and the player unchanged, but gliding Knuckles loses a quarter of his glide and x speed and below 3 px drops (State_GlideDrop), sliding he loses a quarter too. Any other player is boxed (Player_CheckCollisionBox) and marks the side in +0x21c (bit 0 on it, bit 1 under it) or +0x218 (bit 0 pushing from the left, bit 1 from the right). Its draw State_DrawWall (0x18c8e0) is the floor's.
- **State_Floor** (0x18cb80, then 0x18bbb0): visible in debug mode only. A thrown hammer touching it (0x9d600, unless unbreakableThrowingHammer or onlyKnux) breaks it for its thrower. Each player is boxed against it (Player_CheckCollisionBox); unless from below, and only with the static's +0x138, a player landing on top that may (onlyMighty: Mighty, onlyKnux: Knuckles, a shield value of 5 or more past onlyMighty) breaks it when rolling or jumping, drop-dashing (Sonic, Amy), hammer-dropping (Mighty) or with a shield value of 5 or more; in CNZ and AIZ only falling or standing, elsewhere also as Knuckles (not with +0x1e0 set off the floor and ceiling modes); never a sidekick. The player leaves the ground and bounces 3 px up (a hammer-dropping Mighty keeps his speed less 1 px).
- **The break** (0x189b80): the pieces (0x189d50, from its bottom middle), the sound, a combo score (0x1e1ba0) outside CNZ and AIZ and the zones with a kind, the wall reset.
- **The pieces** (0x189d50, mode 0 to 3: from the right edge, the left, the bottom, the top): a BreakableWall (data 1) per tile at its centre (rows and columns reversed by reverseY and reverseX) with the tile, drawn in the Zone's +0x261; flung by ATan2 from the break point with Sin256 and Cos256 scaled by the distance, the mode and (from the bottom) the kind (AIZ: 16, 2, 4, 13 and gravity 0x2000; MGZ and ICZ raise the pieces by the height, LBZ and CNZ widen their range); the tile cleared.
- **The burrowing floors** (State_BurrowFloor 0x18c110 for types 2 and 3, then 0x18b1b0; State_BurrowFloorUp 0x18c140 for type 4): visible in debug mode only. A thrown hammer breaks a row (for its thrower). A player landing on a type 2 (type 3: only on collision plane 1), no sidekick, that may (as the floor) and rolls, drop-dashes as Sonic or hammer-drops as Mighty, in the air or in a wall mode, leaves the ground and breaks a row (0x189c10: the row's pieces from 0x18a4e0, which first sets the height to one row, the sound, a combo score; the wall a row shorter and 8 px lower, gone at no rows: so always gone at once), then stops falling (a hammer-dropping Mighty keeps his speed less 1 px). Type 4 breaks the same way from below (0x189ca0: two rows, or the last), for any player (onlyKnux: Knuckles, onlyMighty: Mighty) but a sidekick, who keeps his speed.
- **State_Ceiling** (0x18c2f0, then 0x18b470): visible in debug mode only. A thrown hammer (the check asked without a thrower) breaks it; so does a player that may (as type 4) hitting it from below while in one of the rising animations (animations 0xf to 0x11, 0x1c, 0x38, 0x46): the pieces from its bottom, the sound, the wall gone, the player's speed kept, no score.
- **State_CorkFloor** (0x18c320, then 0x18b660, drawn by 0x18c350, the floor's draw): visible in debug mode only, for the players on its plane (+0x59 bits 0 or 2), touched (Player_CheckCollisionTouch) with its top 1 px higher (once broken, and not rolling or drop-dashing, only its bottom rows). Rising into it with its box 4 px deeper, a player is stopped, pushed 8 px down at 2 px a frame, put into a tube roll (0x23e8f0: the roll animation and sound, the two other state slots cleared, State_TubeRoll 0x1ec680 or TubeAirRoll 0x1ec590, at least 4 px along the wall) and then into State_Roll (0x1eba50) through it, the wall keeping that box. Landing on it a player that may (as the floor) and rolls (as the floor, also Knuckles but not with +0x1e0 off the floor and ceiling modes; in CNZ and AIZ only falling) breaks it: back 3 px (on the ground along it, both at a 64th for the leader); with repeat (and the Scratch layer) its tiles are kept in the Scratch layer at (4, 4) around the break and put back, its box raised by topOffset, the player lifted by half of it and of his speed, topOffset halved; the pieces from its start, the sound; with repeat left the wall 16 px lower, else gone. Any other player is boxed.
- **Draw** (0x18c5f0, types 1 to 6): with the wrap flag only in debug mode, the outline (0xe0e0e0) and a TicMark at each corner.
- **StaticUpdate** (0x18ceb0): once the Zone's timer reaches 2, the zone flags by folder. **StageLoad** (0x18c020): TicMark.bin, LedgeBreak (LedgeBreak3 from scene +0x4c3404 4), the Far Plane and Scratch layers. **StaticLoad** (0x189b10): cleared, no frames, no sound.


`diff_breakable_wall.py` runs Create, Update (State_Floor with the break and the pieces, State_Wall, the burrowing floors, State_Ceiling and State_CorkFloor with the tube roll), the pieces in every mode, Draw (the debug draw and a wrapped wall's tiles), StaticUpdate, StageLoad and StaticLoad in the Unicorn emulator on four players, the wall, a thrown hammer and the pieces it makes. It stubs the engine calls (the iterator, GetEntity, CreateEntity, ResetEntity, CheckSceneFolder, ATan2, Sin256, Cos256, GetTile, SetTile, CopyTileLayer, GetTileLayer, GetTileLayerID, BreakForeachLoop, DrawLine, DrawSprite, DrawTile, the animations and sounds), and hooks Player_CheckCollisionBox (moving the player and its collision mode), Player_CheckCollisionTouch, the hammer check, the combo score and the pieces' states: 20000/20000 identical, every line covered but three the original never reaches (a burrowing floor left with rows, the tube roll on the ground). 83 of 91 mutants of the floor and the pieces are detected (four did not compile and were replaced by compiling ones), all 38 of the side wall (one replaced) and 60 of 65 of the other types (four that did not compile were replaced by compiling ones, all detected); the other eight of the floor are equivalent (an order of independent writes, a sign extension reached either way, a 16-bit truncation the shift drops, a halving of a size the loop never runs with, a distance never negative, two boundary cases where both branches pass the same angle, a break point no mode uses), and so are the other five of the other types (the height, the box and the position of a burrowing floor that is always gone after its first row, a tube roll speed check after the speed was zeroed, a division by 16 of a multiple of 16). `test_breakable_wall.cpp` follows AIZ1's floor: Create, a rolling player breaking it into 14 pieces, a walking player, a sidekick and one from below breaking nothing, onlyKnux, LBZ's floors and the hammer, the zone flags and the Draw; and HCZ2's side wall: a fast roll breaking it (a slow one pushing on it), Knuckles, super Sonic and a fire shield dash breaking it walking, gliding Knuckles dropping, a hammer from the right and the wrap flag; AIZ2's ceiling broken by a jump but not by a fall, a walk or Sonic at a Knuckles-only one; the burrowing floors; and ICZ2's cork floor breaking four times with its tiles kept in the Scratch layer, and putting a player through it from below.

## S3K_AIZFire: the end of Angel Island Act 1

Static local disassembly of SonicOrigins.exe; portable core `aiz_fire.hpp`. Debug names (stored at 0x142e8c1d0): State_Init 0x2b0ab0, State_Enter_Arena 0x2b0520, State_Next_Stage 0x2b0b70, and for the fire in Act 2 State_Wait 0x2b0fa0, State_Mini 0x2b0b10, State_Fire_Enter 0x2b06e0, State_Fire_Up 0x2b0840, State_Fire_Wait 0x2b0a50, State_Fire_Out 0x2b0760, State_BG 0x2b0510. AIZ1 places one entity at (12032,816); Act 2's S3K_AIZSetup (0x276ab0, when scene +0x4c3418 is 1 and +0x4c3410 2) creates the one that runs the fire.

- **Create** (0x2b0120): active 4, visible, update range 128 px both ways, draw group 1; in the editor the first animation of "<zone folder>/FireBreath.bin" (static +0x4, loaded by the StageLoad 0x2b0450, which also clears the static's timer +0x8), else State_Init, which sets that animation and State_Enter_Arena.
- **State_Enter_Arena**: nothing while player 1 (GetEntity 0) is not of the Player class, its input slot +0x290 is the parked state 0x1e4590 or S3K_AIZSetup +0xcb4 is set. A BoundsMarker with parameter (+0x1a0) 1 and type 0 whose x plus half width less 32 px the players' right bound (Zone +0x1a0) reaches sets the camera's right bound (+0x160) to its x plus half width in pixels. With such a marker and player 1 past the right bound less half a screen and a pixel: State_Next_Stage, the right bounds of players 1 and 2 in force (+0x1f0, +0x1f4), the music fading at 0.0175.
- **State_Next_Stage**: over all players (API +0x20). The leader (+0x20c clear) is parked (0x1e4250, saving his input); short of the right bound less half a screen plus a pixel he stops (ground speed, x speed, direction and left cleared) and holds up, and the camera's top bound becomes its bottom less the screen's height; else he holds left. He counts as busy while holding left, in the air (gravity slot 0x1e31e0) or not looking up (animation 3), unless parked and looking up. A sidekick on the ground moving left at or behind player 1 brakes by three times its acceleration (+0x224); once player 1 holds up, a sidekick stops and holds up too when the fire entity's x plus x speed is at or past player 1 and that speed is not negative; one flying in (0x1e89e0) on screen is busy and joins player 1 (0x1dde30) once 32 px below the screen's top; else, with the fire entity on screen, one not looking up is busy and one looking up faces right. The entity's timer +0x90 and the static's +0x8 count the frames; from 60, while busy and the static's count is below 210, the timer goes back to 50. Then the music stops (0x1d6f10), the scene's +0x4c3410 becomes 2 and +0x4c3418 1, the act's entities are stored 12032 px left and 128 up (0x1ffd80), +0xb2cb0 is set, player 1's checkpoint (StarPost static +0x34, +0x10, +0x14, +0x30) and the time (SceneInfo +0x46..+0x44) are kept in the globals (+0xc334c, +0xc32e0, +0xc32e4, +0xc3310, +0xc3320..+0xc3328), the entity is reset, API +0x628 is called with 1 and the scene after "Angel Island Zone 1" is loaded.

`diff_aiz_fire.py` runs the four routines in the Unicorn emulator with the original slot setter; the entity loops, GetEntity, ResetEntity, SetSpriteAnimation, SetScene, LoadScene, API +0x628 and the five callees are stubbed and logged. 20000/20000 identical each (random fire entities, up to four players, markers, the statics, screen, globals and time), every line and branch covered (the original reads the leader's +0x20c again after parking him; the park leaves it alone, so the core returns there); all 80 mutants are detected. `test_aiz_fire.cpp` checks the creation, the marker and the start at the bound, the leader looking up and the load with the time and checkpoint kept, and the wait of up to 210 frames.

The store and Act 2's takeover are `act_transfer.hpp` (below), the fire states `aiz_fire_burn.hpp` (below).

## The fire in the burning jungle (S3K_AIZFire in 3K_AIZ2)

Static local disassembly of SonicOrigins.exe; portable core `aiz_fire_burn.hpp`. The burning jungle's scene (3K_AIZ2: layers "Background", "Airship", "AIZ1" (Act 1's jungle), "Flames", "FG Low", "FG High", "Platform") places no fire: S3K_AIZSetup's takeover makes it at (0, 688) in State_Wait, active 2.

- **StaticLoad** (0x2b0000, 0x2b0010): the 0x90-byte static cleared, its sprite +0x4 none (0xffff), and the nine pieces of jungle: delays +0xc (240 ×3, 150 ×3, 0 ×3), start offsets +0x18 (x from the screen's left, y; three rows at 656, 668 and 680 px, 8 to 176 px left of the screen), speeds +0x60 (2, 1.5 and 1 px a frame by row) and frames +0x84 (0, 1, 2 by row).
- **State_Wait** (0x2b0fa0). Its first frame (timer +0x90 0): S3K_AIZSetup +0xca8 4, +0xcac and +0xcb0 0; the Decorations with animation 1 or 2 hidden, those with 6 set back a frame (forced, API +0x388 on +0x60); with the scene's +0x4 (the players: 0x201 Sonic and Tails, 4 Knuckles) 4, layer 2's scroll moved down by a third of its height in tiles × 16; layer 2 ("AIZ1") draw group 0, the Zone's +0x242 layer (FG Low) 0x10 (hidden); +0x4c3418 1; players looking up (animation 3) keep their last frame; the list position back by one (to Act 1's), S3K_AIZSetup +0xcb4 0, +0xc3348 4, +0x4c3410 and +0x18 0. Its first two frames: with the players 4 the palette bank 4's 0x20 colours from 0xa0 copied to bank 0; each sidekick (+0x20c, not flying in) parked with its input saved and holding up, on the second frame the Player static's +0x1218 set to 240 and 0x1df580 called. Then the timer counts: at 30 the fire's track (Music 0x1d5590, track 3), FireBreath at the camera's right bound less 48 px and 64 px above the screen (+0xd4 1, +0xa4 the camera's bottom bound less 116 px, +0xac 255, visible, its state 0x2705a0) and the nine pieces (Debris with data 3, FireBreath's animation 10 at the static's frame, the speed and delay +0x10c, draw group 1, +0x44 1, the update range doubled, State_Mini); at 140 the players' right bound in force (Zone +0x1f0) and every player's input back (0x1e46c0); from 320 the timer 0, the wall's speed +0x1c 4 px, layer 3 ("Flames") draw group 13, State_Fire_Enter.
- **State_Fire_Enter** (0x2b06e0): the speed falls by 1/32 px a frame while above 1 px, the wall's height +0x94 rises by it; from 120 px the speed 0, the music fades at 0.0175, State_Fire_Wait. **State_Fire_Wait** (0x2b0a50): 60 frames, then State_Fire_Up. Both run the waves and the sparks.
- **State_Fire_Up** (0x2b0840): the speed rises by 1/32 px a frame below 8 px; from 1024 px layer 2 hidden (0x10), layer 4 and FG Low draw group 1, palette bank 3's 0x40 colours from 0x80 to bank 0, FXAniTiles' animation 7 on S3K_AIZSetup's animator +0x8 drawn at tile 0x2ec, S3K_AIZSetup +0xc9c 0, +0xcac and +0xcb0 1, the speed 8 px, State_Fire_Out, the Decorations 1 and 2 shown and those with 6 a frame on. Only the waves.
- **State_Fire_Out** (0x2b0760): the wall rises 8 px a frame; from 1536 px the Flames hidden, the camera's right bound layer 4's width × 16 (the players' too, 16.16), their top bounds 0, the act's music set (0x1d5d50: track 0, "3K/AngelIsland1.ogg", loop 0x2739c) and played at once (0x1d54b0), State_BG (0x2b0510, nothing), active 2. Only the waves.
- **The waves** (0x2b0370): every 6 frames (+0x98) the Flames' scroll position moves 96 px and the angle +0x28 back by 0x180; the angle masked to 9 bits; the Flames' first eight scroll lines get the wall's height plus the sine (API +0x130) of the angle's low byte × 1024, the angle a quarter on per line; the angle then 8 on.
- **The sparks** (0x2b0190): an Explosion (data 2) at the screen's corner moved by a random x up to the screen's width and y up to its height (RandSeeded with the Zone's seed), draw group 8, +0x84 2; every third Zone frame the explosion sound stopped and played again.
- **State_Mini** (0x2b0b10, a Debris' state): while the delay +0x10c is positive it counts down; then the piece moves by its speed and is destroyed (ResetEntity) from 32 px past the screen's right.

`diff_aiz_fire_burn.py` runs the eight routines in the Unicorn emulator with the original waves, sparks and slot setter; the entity loops, CreateEntity, ResetEntity, SetSpriteAnimation, GetTileLayer, CopyPalette, DrawDynamicAniTiles, RandSeeded, Sin, the sounds and the seven callees are stubbed and logged. 20000/20000 identical each (StaticLoad 200; random fire entities, pieces, up to six decorations and four players, eight layers, the statics, screen and globals; the wall's height also around each limit), every line covered; of the generated mutants (each constant one up, each comparison and compound assignment turned, each statement left out) all are detected but those that only enlarge a table's array. `test_aiz_fire_burn.cpp` runs the whole fire: the first frame, the held sidekick, FireBreath and the nine pieces, the players freed, the wall's rise, wait, ascent and exit with the burnt jungle and the act's music, and a piece's flight.

## The FireBreath object and the boss hit

Static local disassembly of SonicOrigins.exe; portable cores `fire_breath.hpp` and `player_boss_hit.hpp`. FireBreath (entity 0x140, static 0x143db7888 of 0xf0 bytes) is Eggman's flame craft: the miniboss of the burnt jungle (3K_AIZ2, x 4448, y 1244) and the craft S3K_AIZFire makes to fly over the jungle (+0xd4 1). Update 0x26ed10 runs the state slot +0x60, then the three hatches' slots (+0xe8, +0x108, +0x128; each hatch at +0xd8 + 0x20i: offset, frame, timer, state) with +0x138 the hatch; Create 0x26f750, Draw 0x26f820 (the craft, Eggman and the flame in its group, the hatches in the group below, which StaticUpdate 0x271270 adds), StageLoad 0x2703b0, StaticLoad 0x26edb0/0x26ede0 (the bombs' columns, kinds, x by column, the burst's offsets and delays).

- **The miniboss**: State_Init 0x270b90 waits for player 1 touching a box (-0x400, -0x100, 0x100, 0x40) and right of it; then the arena from the camera's right bound, the palette's 0xc0/0xd0, health 6, the boss music (track 3, the other modes 4), the other FireBreaths gone, 120 frames, State_Decend 0x2705a0 (1 px a frame to its height), State_WaitToLaunch 0x271120 (five hover turns, 0x3a8a20; with Knuckles the hatches too), State_WaitToFire 0x270fc0 (five flames 0x2702b0 below it with delays 1, 2, 4, 8, 12), State_WaitToAscend 0x270ee0, State_Ascend 0x270530 (0x60 px up), State_WaitToMove 0x271210, State_Move 0x270e30 (across the arena at the screen's centre / 160), State_WaitToDecend 0x270f60, and down again.
- **The hits** 0x270030: a player touching it (Player_CheckBadnikTouch, ±24) hits it through Player_CheckBossHit 0x1dad10, else touching its flame from below (-24, 0x1c, 24, 0x24) burns (0x1dd960); a hit blinks the palette for 32 frames with the boss hit sound; the sixth gives player 1 1000 points (0x1e2fb0), starts an Explosion of type 7 (0x1cb8d0) and State_Exploding 0x2706b0 and stops the time: at 40 frames the hatches fly apart, at 80 four pieces (Debris' speeds 0x1c61e0 from its static +0x238) and the craft hides, at 90 its bombs fall (Debris' State_Move) and the music returns, at 180 the SignPost drops (0x1f4e60), ActClear's +0x10 and the Zone's +0x18 and state 0x275bd0 end the act.
- **The fly-over**: from above the screen it comes down, its hatches (HatchState_Delay 0x26fc90, _Opening 0x26ffc0, _Open 0x26fd10, _Closing 0x26fc20) throw bombs up with a flash at 25 frames, the fly-over's again three frames later; after six hover turns (State_FireEvent_Firing 0x270a80) it leaves to the right (State_FireEvent_Retreat 0x270b00) and goes off the screen. The bombs (BombState_FlyUp 0x26f460) rise 4 px a frame; above the screen each takes its column (twelve in turn, its x the column's offset scaled by the screen's centre / 160 plus the bound and, as a fraction, the stack word the player loop left), its kind and delay; the fly-over's twelfth ends it. BombState_Wait 0x26f6e0, BombState_FallDown 0x26f0c0 (kind 1 falls off the screen; the others burst on the ground into seven explosions with their delays), BombState_ExplosionWait 0x26f070, BombState_Explosion 0x26ef60 (kind 0 burns), BombState_Flash 0x26f3b0 (on its hatch) and FireState_Main 0x26fab0 (a flame on the craft, burning) are Debris states.
- **The boss hit** 0x1dad10: the caller found the boss touched. A rolling or spindashing player (0x14, 0xf), an invincible one, Sonic's drop dash (0x46), Tails flying from below (0x4b..0x4e), Knuckles gliding (0x47) or punching (0x4a), Amy's hammer, a super form's class or attacking super flicky hit it: the speeds are negated, Knuckles gliding drops (animation 0x48, state 0x1e8fc0), a player in 0x1e7c10 or 0x1eb880 goes into the air (0x1e63a0, animation 0xf, at most 4 px a frame up). Else the player is hurt (0x1e3360, knocked 2 px a frame away), unless already hurt, dead, drowning, invincible or blinking.

`diff_fire_breath.py` runs 33 routines in the Unicorn emulator (the states, the hatches, the bombs, flash and flame, the hits, Create, Draw, StaticUpdate, StageLoad, StaticLoad, the spawner, the hover, the Debris speed and its table 0x1c5770) with the original slot setter and runner; the entity loops, CreateEntity, ResetEntity, the animations, the drawing, the palette, the touches, the sounds, the music and the callees are stubbed and logged. 20000/20000 identical each (StaticLoad, StageLoad and the table 200; random crafts, pieces, markers and players, the static and the screen). `diff_player_boss_hit.py`: 20000/20000 identical. Every line covered but the dispatches' `default: return false`, which the test covers. Of the generated mutants all are detected (by the diffs or `test_fire_breath.cpp`) but those that only change a field's default value or enlarge a table, and three equivalent ones: the return at State_Init's 60th frame and the hover turns set to 0 when already 0 (twice in the original). `test_fire_breath.cpp` runs the miniboss's round, the hits and the end, the fly-over with its hatches, bombs, flashes and bursts, the dispatch, and the boss hit (Knuckles' glide drop, the side the player is knocked to, a super flicky with no target).

## The WaterfallPlatform object

Static local disassembly of SonicOrigins.exe; portable core `waterfall_platform.hpp`. WaterfallPlatform (entity 0xc8, static 0x143db7af0: the sprites +0x4, the splash sound +0x6) is a ledge in AIZ's waterfalls that comes out of the water and goes back in on a beat of the zone's timer (Zone static +0x14c). Its attributes (Serialize 0x27aa20): frequency +0x60, frequencyOffset +0x64, outTime +0x68; the state slot is at +0x70, the ledge's animator at +0x80, the splash's at +0xa0, the start at +0xc0. In the burnt jungle two of them (2624,1264 and 2732,1208; frequency 256, outTime 200, offsets 168 and 0) are the steps out of the water below the waterfall; four more are at x 13384..13632.

- **Create** (0x27a7b0): outside the editor active in bounds (4), visible, 128 px range across and 64 down, the Zone's draw group +0x25e, its start, State_Init, the ledge on animation 0 and the splash on animation 2 (both forced, frame 0). In the editor nothing.
- **The beat**: (timer - frequencyOffset - 1) % frequency (32-bit, signed). **State_Init** (0x27ac80): visible, active (2), the ledge on the last frame of animation 1 (in the water) when the beat has reached outTime, else of animation 0 (out), then State_Idle. **State_Idle** (0x27ab70): both animators run; on the beat's first frame (0) the ledge comes out again (animation 0) with the splash sound at its position (0x187d70), unless already out; out, from its loop frame on, once the beat reaches outTime it goes in (animation 1).
- **Update** (0x27ad50): the state (the runner 0x1ad8f0); while the ledge's frame has a hitbox 1 (not empty) every active player is box-checked against it (0x1dfe20), so it carries the players only out of the water; active and with it and its start off screen (CheckOnScreen, CheckPosOnScreen) it goes back to the start in State_Init, hidden and active in bounds.
- **Draw** (0x27a880): the ledge, then the splash while the ledge is out from its loop frame on or on the first frame of going in.
- StageLoad 0x27aaa0 loads "<zone folder>/WaterfallPlatform.bin" and Stage/Splash3.wav; the editor's are 0x27a970 and 0x27a900. A frequency of 0 faults in the original's division; the core takes the beat as 0 there.

`diff_waterfall_platform.py` runs Create, Update (State_Init, State_Idle and another callback through the original slot runner and setter) and Draw in the Unicorn emulator; the entity loop, the screen checks, the animations (written by fixed rules), the hitbox, the drawing, the box check and the sound are stubbed and logged: 20000/20000 identical (random beats on and off their first frame, empty and full hitboxes, up to three players, on and off screen). Every line covered, and all 34 deliberately changed constants, conditions and statements are detected by `test_waterfall_platform.cpp`, which covers the beat, the create, the way in and out with the splash, the box check, the reset off screen and the splash's drawing.

## The ZipRope object

Static local disassembly of SonicOrigins.exe; portable core `zip_rope.hpp`. ZipRope (entity 0x158, static 0x143db7b48: the sprites +0x4) is AIZ's vine that a player in the air grabs at its end and slides down on to the right; at the end of its run it swings the player round its end until the player jumps off, or, set to catch fire, burns and falls away and throws the player off. Its attributes (Serialize 0x27bd50): catchFire +0x130 (VAR_BOOL), limit +0x134 (VAR_INT32, the frames it slides). In the burnt jungle one at 2170,692 (limit 88) takes Sonic over the waterfall; another at 7680,864 burns (limit 32).

- **Create** (0x27af10): visible, the Zone's draw group +0x25e, active in bounds, 128 px range; three segments, its start, State_Init. **State_Init** (0x27c070) puts the segment, handle and anchor animators (+0xd0, +0xf0, +0x110) on animations 0, 1 and 2; **State_Idle** (0x27c000) sways it (+0xa4 by 4, the swing three times Sin512 of it).
- **The end** (0x27bdb0): each segment 16 px along its angle (swing >> 6, stepping by +0xa0), the handle as far again. **The grab** (0x27b900): a player in the air touching the handle (-10, -8, 10, 24) is carried (State_CarriedByObject 0x15fa20, animation 0x21, the grab sound) below the end by its hitbox's top, its draw group kept; a held player that still touches (-8, -4, 8, 20) jumps off with jump (in the air, animation 15, the jump sound, 2 px a frame by left or right or half the rope's speed, the rope's y speed less 3.5, a cooldown of 30 frames), else is kept for the late update. An idle rope starts to slide.
- **State_Slide** (0x27c240): 8 px right and 2 px down a frame, the swing up by 0x20 to 0x800; at the limit **State_Spin** (0x27c410: the swing round by 0x1c6 a frame, the player turned with it round the end, animation 0x3e, 0x27b590), or with catchFire **State_Falling** (0x27bfa0: the players thrown off, a Debris of type 3 4 px above it while it falls by 0x3800 a frame). With nobody held **State_LetGo** (0x27c130) runs the spin down below 0x400, then **State_Rest** (0x27c1c0) sways with an amplitude of 16 that dies down to 3.
- **LateUpdate** (0x27b440) puts the players kept at the end and runs their camera's LateUpdate (0x1c1e40) at once. **Update** (0x27c490): the state; off screen with its start off screen too its Debris goes, it goes back to the start and is created again. **Draw** (0x27b070): the segments rotated by the swing, the handle at the end unless a player spins on it, the anchor.
- StageLoad 0x27bee0 loads "<zone folder>/SwingRope.bin" and adds it to the debug list (0x27afc0, 0x27b010); the editor's are 0x27b220 and 0x27b390.

`diff_zip_rope.py` runs Create, Update (every state and another callback through the original slot runner), LateUpdate and Draw in the Unicorn emulator; the player loop, the touch checks, the hitboxes, the animations, the sounds, Sin512/Cos512, the Debris, the screen checks, the camera's LateUpdate and the drawing are stubbed and logged: 20000/20000 identical (random states, swings, cooldowns, limits and catchFire, up to four players held, kept, in the air or on the ground, on and off screen). Every line covered; of 57 deliberately changed constants, conditions and statements 56 are detected by `test_zip_rope.cpp`, the last (the draw effect set while the end is worked out, always overwritten before it is read) is equivalent. The test covers the create, the sway, the end, the grab, the slide with its limit, the jump off in three directions, the spin, the let-go and the rest, the burning rope with its Debris, the reset off screen, the late update and the drawing.

## The act transfer: Angel Island Act 1 into the burning jungle

Static local disassembly of SonicOrigins.exe; portable core `act_transfer.hpp`. The scene's globals (0x144000210) carry the act over: +0x18 stored, +0x1c the count, +0x20 the slots (288), +0x4a0 the kept entities (0x8a0 bytes each), +0x4c3410 the mode (2: the act's end), +0x4c347c/+0x4c3480 the offset, +0x4c34a4 the Zone's timer, +0x4c341c..+0x4c344c the screen's bounds, +0x4c345c/+0x4c3460 the camera, +0xc3334, +0xc332c, +0xc32dc player 1's lives, score and shield.

- **The store** (0x1ffd80): over the active Players, Shields, InvincibleStars, SignPosts, ItemBoxes, Capsules, Animals, SuperFlickies, SuperSparkles and ImageTrails (API +0x18, in that order, up to 288): each moved by the offset's negative, its slot kept and the entity copied (CopyEntity). The first Player also keeps the screen's bounds less the offset's pixels and its camera's (+0x130) position less the offset. A SuperFlicky keeps its state slot at +0x70, goes to 0x317f70 and takes the SuperFlicky static's +0x4 at +0x38, then is made inactive; an ImageTrail's position is moved twice, its seven past ones (+0x74..+0xab) once. Then player 1's lives, score and shield, the count, stored 1.
- **The restore** (0x1fd780, here with offset 0 and mode 1): each kept entity back in its slot (below 28) or in a new one (CreateEntity of no class): a Player whole (0x1708e0: all but the padding) with its animation, speed and shield (0x1e3040), only its shield outside mode 2; a Shield's header and body (mode 2) or its animation; anything else copied whole; then moved by the offset. A SignPost is made again (0x1f4600) a draw group below the players', an ItemBox (0x1d1d40) keeps its draw group, a Capsule is set up again (0x1c2d10, 0x1c5200). The kept area is cleared (count × 0x114 bytes), the Zone's +0x224 set; in mode 1 the camera (slot 60) takes the kept bounds and position back, and either follows nothing with the bounds of a scene mode 1 or follows (0x1c2280) with the Zone's camera, player and death bounds; the Player static gets the lives, score and shield; every player stands (on the ground, +0x1e0, State_Ground 0x1ea160).
- **The takeover** (0x276ab0, from S3K_AIZSetup's first StaticUpdate 0x276e50 when +0x4c3418 is 1 and the mode 2, after it held the title cards back (+0x84) and set the act's music): the restore; layer 2 ("AIZ1") draw group 1, layer 4 (FG Low) 0; palette bank 2's 0x40 colours from 0x80 to bank 0; FXAniTiles' animation 8 on S3K_AIZSetup's animator +0x8 drawn at tile 0x2ec, +0xc9c 1; the kept time into the StarPost static (+0x3c..+0x3e) and SceneInfo; player 1's nine stats (+0x390..+0x3a1) into the StarPost static's +0x4c; every player's collision layers the Zone's +0x240, +0xcc 0, its shield again; the title cards' +0x84 0; players looking up keep their last frame; the S3K_AIZFire at (0, 688) in State_Wait, active 2.

`diff_act_transfer.py` runs the three routines in the Unicorn emulator with the original player copy 0x1708e0, header copy 0x1fc970 and slot setter, over a pool of entities of every class (0x48 fixed slots and made ones); the entity loops, GetEntity, GetEntitySlot, CreateEntity, CopyEntity, SetSpriteAnimation, GetTileLayer, CopyPalette, DrawDynamicAniTiles and the six callees (memset included) are stubbed and logged. Identical in every byte of the pool, the kept copies, the globals, the Zone, the statics and the calls: 20000/20000 each; every line covered. Of the generated mutants the survivors are equivalent ones (offsets in comments of fields the harness fills itself, default values, the camera hook 0x98b20 that does nothing); the 288-entity limit and the restored animation speed are caught by the synthetic test. `test_act_transfer.cpp` stores two players, a shield and an item box at Act 1's end and takes them over: the players whole at their place, the shield's body, the item box made again, the camera and bounds, the stats, the burnt jungle, the time and the fire.

## The player's death

Static local disassembly of SonicOrigins.exe; portable core `player_death.hpp`. The late update starts a death (Player_LateUpdate, above: State_Death with the y speed -0x68000, the zone's stage stopped) or drowning (+0x2fc 3: State_Drown with no y speed, the gravity +0x240 0x1000, the drowning sound); the states and the handling that follow:

- **State_Death** (0x1e7ac0): the body falls in the death animation (0x17) without x speed, the gravity (+0x240) added each frame; a super form ending (+0x1f4 2) becomes 3, a blink timer (+0x1cc) ends visibly. Not for a sidekick, with a camera (+0x130), the fall is held 384 px below the camera's y less its +0x88 (with reversed gravity, scene +0x4c34ac 2: 384 px above) and the camera is stopped (+0x1d0 = 2). Falling faster than 16 px a frame (rising, with reversed gravity) the death is handled (0x1dc4f0). **State_Drown** (0x1e7f80) is the same routine in the drowning animation (0x18), held 256 px from the camera instead of 384; with the gravity 0x1000 the body sinks for 257 frames before the death is handled. **State_DeathHold** (0x1e7bf0) only sets the global 0x143db5908.
- **The death handling** (0x1dc4f0). With scene +0x4c355c set (not for a sidekick, and scene +0x4c3510 not 2) +0x4c3554 becomes -1, the statistics callback (API +0x608) gets 0x99 and the player holds (State_DeathHold); otherwise it gets 0x80, and with +0x4c3510 4 the player holds and the Zone's mission fails (0x1fd360, State_MissionFailed).
- **A sidekick** comes back: Player static +0x1218 cleared, a Dust entity (data 1) made at it, hidden and inactive (+0x44 1), 128 px above the screen (below it with reversed gravity). In the character-swap mode (scene +0 1) with the leader dead or drowning it holds out of the way (0xffe00000, 0xffe00000); otherwise it respawns (0x1ea790, its input slot +0x290 0x1e2a80, the other slots cleared) hidden on the leader, without speeds, the Dust in +0x328, in the Zone's draw group (static +0x261), active 2.
- **The leader** loses a life unless it has none, in mode 2, or with the infinite lives option (scene +0xc2cb4 bit 0x40). Its lives, score and next-life score go to Player static +0x1230..+0x1238 (the next act starts with them, Player_Create) and the lives to scene +0xc3334[id]; outside mode 1 the rings, the extra-life ring count, +0x390..+0x3a3 and scene +0xc32d4 are cleared and +0xc32d8 is 100; scene +0xc33c4[id] is cleared. In mode 1 the character's bit leaves scene +0x4c33e8 (the bit index 0x1cf6c0); with characters left the next one comes in (+0x4c33e4 >> 8, or entity 1 is removed).
- **Game over** with no lives (or no characters) left: the player is removed (in competition, scene +0 3, only with +0x4c34dc), its camera follows itself (+0x70), and a GameOver entity is made in slot 16 for the player's entity slot (+0x74), the camera's screen's bit set in the GameOver static (+4); then API +0xb0 with 3 and SceneInfo +0x3c cleared. With +0x4c3510 2 the player only holds.
- **Lives left**: with the Zone static's +0x228 1 the player is removed and, outside competition with a save, the save RAM (0x1f0f40) takes the lives, score, next life and scene +0xc33bc and the GameOver entity is made (ResetEntitySlot, data 1). Otherwise the save RAM takes them (written for a save slot, scene +0xa28a4 not -1, 0x1f1f50), the music fades (0x1d4e30 at 0.035) and the act restarts (0x1fded0: API +0x618, Zone_StartFadeOut(16, colour 0), the music again), and the player is removed. In mode 1 the save also takes the characters (unreachable: mode 1 never comes here).
- A player that **stays** a player (its class): +0x308 cleared, the competition hooks (0x1de2c0 with scene +0x4c34dc, else 0x313310 with the global 0x143fba480 set, and +0x2fc 1), its BoundsMarkers applied again (0x1bfb40), and every Water entity of type 3 reset (0x1ba310), the Water static's +4 set to its +0xc.
- **The Zone's fade**: Zone_StartFadeOut (0x1fcde0) puts the Zone entity in slot 12 into State_Fade (0x1ff640) and Draw_Fade (0x1fcd50), timer +0x80 4, fade +0x84 0, speed +0x88, colour +0x8c, visible in draw group 15, and clears scene +0x4c3410 and +0x18. State_Fade adds the speed; past 0x400 the scene is loaded again (API +0xd0), to "Boss Attack" first (scene +0x4c34f8 with the leader dead or drowning, clearing +0x4c34fd..+0x4c350b). Draw_Fade fills the screen with the colour at (fade, fade - 0x80, fade - 0x100).

`diff_player_death.py` runs the seven routines in the Unicorn emulator with the engine API and the called routines stubbed and logged, on random leaders and sidekicks, lives, game modes, options, cameras, scene values, statics, a save RAM or none, Water entities, the leader's state and the Zone entity: 100000/100000 identical, comparing every touched region byte by byte and every call; 701 of 733 instructions reached (the other 32 are the mode-1 blocks of the two save paths, which mode 1 never reaches). 136 of 137 deliberately changed constants, conditions and statements are detected; the other is equivalent (in competition both ways of +0x4c34dc go on to the same end). `test_player_death.cpp` covers the main cases synthetically.

## FXAniTiles

Static local disassembly of SonicOrigins.exe; portable core `fx_ani_tiles.hpp`. The object (registered at 0x1400303aa, entity 0x98 bytes, static 0x143db47a8: +0 the class id, +4 the animation file) animates a strip of the stage's tiles. Its Serialize (0x186f10) names the scene's attributes: aniID (+0x80), frameID (+0x84), tileID (+0x88), animate (+0x8c), disable (+0x90) and controlFlag (+0x94); its animator is at +0x60.

- **Create** (0x186e20): in the editor only animate is set. Otherwise the entity is active (+0x54 2) and its animator gets the static's animation file's animation aniID at frame frameID, forced (API +0x388).
- **Update** (0x187120): with animate the animator runs (API +0x3c8); unless disable its frame is drawn into the stage's tile set from tileID on (API +0x318, the engine's DrawDynamicAniTiles), a 16 px wide strip of as many tiles as the frame is high.
- **StageLoad** (0x187000): the animation file (scope stage) is "<zone folder>/AniTiles.bin", "AniTiles1.bin" or "AniTiles2.bin" by the act (the Zone static's +4) when the Zone static's +0x898 is set; the zone folder is the first string of the zone table entry (0x140b60df0, 0x6c bytes each) the Zone static's +0x894 names. Every zone's folder in the pack has AniTiles.bin except Lava Reef (AniTiles1.bin and AniTiles2.bin) and Death Egg's final zone (none).
- The editor callbacks draw icon frame 10 of "Editor/EditorIcons.bin" (0x186ee0, 0x186e80).

`diff_fx_ani_tiles.py` runs the three routines (StageLoad with the C runtime's string copies it calls) in the Unicorn emulator with the engine API stubbed and logged, on random entities, the editor flag, every zone table entry with the per-act flag and acts: 20000/20000 identical, comparing the entity byte by byte, every call and the path loaded; all 89 instructions reached, and all 18 deliberately changed constants, conditions and statements are detected. `test_fx_ani_tiles.cpp` covers AIZ1's three objects, the editor, disable and the paths.

## The Water object

Static local disassembly of SonicOrigins.exe; portable core `water.hpp`. The class (registered at 0x140032f02, entity 0x128 bytes, static 0x143db5258 of 0x518 bytes) has the water level, pools, bubblers, height triggers and the entities the water makes; Update and Draw run the state slots +0x60 and +0x70. Its Serialize (0x1b8e90) names the attributes: type (+0x80), numDuds (+0x98), size (+0xa4), height (+0xac), speed (+0xb4), buttonTag (+0xb8), r, g, b (+0xbc..+0xbe), priority (+0xc4), destroyOnTrigger (+0xc8) and surfaceWaves (+0x100); its animator is at +0x108.

- **Create** (0x1b7ad0, via 0x1b7390): visible; in the editor nothing more. The CreateEntity data, if any, is the type. Type 0, the water level: removed in competition (scene +0 3) in CPZ; active 2, the Zone static's draw group +0x262 less 1, with surfaceWaves the waves' animation (0) and ink 3 with alpha 0x60 in AIZ (0xe0 elsewhere), ink 2 with alpha 0xa0 for stage kind 4 (scene +0x4c3404); State_Water and Draw_Water (0x1b82e0); size.x becomes its whole pixels (the waves' height) and the static's level base +8 and target +0xc are its y. Type 1, a pool: active 4, draw FX 1, the draw group by priority (Zone +0x25e less 1, +0x260, +0x261, +0x262 less 1), the update range and hitbox from size, waves at alpha 0xb8, 0x1ba550 and 0x1b81a0. Types 2 and 4, a bubbler (0x1b9c60, animation 2); 3, a height trigger (active 2 with a button tag, else 4; invisible; 0x1ba310, called at once); 5 (0x1b93d0, Zone +0x25e, no draw); 6, a splash (State_Splash, animation 1, Zone +0x262 less 2); 7, a breath bubble (0x1b93e0, animation 5, scale 0x200, draw FX 4); 8, a countdown number (0x1ba020 and 0x1b80d0, animation 7). Ink 3 for 2, 4, 7 and 8 in competition (scene +0x4c34dc).
- **StageLoad** (0x1b9050): "3K_Global/Water.bin" for the S3K stage kinds (4..6, else "Global/Water.bin"), the level, base and target out of reach (0x7fffffff), the bubble and player hitboxes (-2,-2,2,2 and -1,-1,1,1), the sounds (Stage/Splash, Breathe, Warning, Drown, DrownAlert and 3K_HCZ/Skim) and, in HCZ, the wake animation (on the static's animator +0x4f0) and in Mania's HCZ also its big bubble, water-level and DNA sounds.
- **State_Water** (0x1ba610): the level is the base plus Sin512(Zone timer × 2) × size.x. For every player (Player static +0x1170) that interacts: a FlyToPlayer player takes its target's position (+0x328); its run-on-water x (static +0x4d8) is cleared; a player that can act (0x1df450, not carrying in 0x1ec560) or flies to the leader is under water below the level or in a pool (type 1) it touches (API +0x410 with the static's player hitbox; the pool's +0x88 links it, the player's +0x1dc is the pool's slot), not with +0x304 1. **Entering**: the physics change (0x1e5670); falling or rising, a splash at the surface or the pool's top (unless the static's +0x4d5) and the y speed quartered; the air timer +0x1c0 restarts, the breath timer +0x14[slot] is 0x34. **Under water** without invincibility (+0x1c4): the fire shield goes out (the shield entity reset, four dust puffs 12 px apart rising at 2 px a frame on the surface); the lightning shield goes out and flashes the palette white (the bank's 256 colours saved in the static, the shield entity's state 0x1f3b50). Without the bubble shield or +0x3a4: breath bubbles (0x1b8b40: a round every 60 frames, at random one in four a second after 8..24 frames, else after 512; 6 px ahead, rising at 1 px a frame or 0x8800 in competition) and the air: the warning sound at 360, 660 and 960 frames (not for a sidekick), the countdown number 5 at 1080 with the drowning music (0x1d50a0, 7; in modes 1 and 3 the alert sound instead), 4..0 every 120 frames to 1680 and the alert sound between, and at 1800 drowned (+0x2fc 3, the Zone's draw group +0x261). **Leaving**: the physics change back; with a y speed a splash (unless +0x4d5), its countdown numbers removed, and rising slower than 4 px a frame the y speed doubled (at most 16 px a frame). **On the surface** a player in neither, not falling and at least 7 px a frame fast, within a pixel of the surface (its hitbox's bottom: the override +0x198, else the animation's hitbox 0), runs on the water (0x1b8d50, its air state slot cleared, facing its way); the static keeps its x and direction for the wake. After 1080 frames of air the zone music comes back (0x1d6e70) and the timer restarts.
- **Running on the water** (0x1b8d50, the player's state): the air control (0x1deb50) and a jump (0x1ddbb0) as in the air; on the surface and fast enough it keeps there, slowing by 0xc00 a frame without left or right; else the ground state (0x1ea160, 0x1eba50 with animation 15).
- **State_Splash** (0x1ba580): on the water level, or its pool's top (+0x88); removed after its animation's last frame.
- **The bubbles** (0x1b93e0, for a player's breath bubbles and a bubbler's growing bubbles): gone after the pop animation (6) ends; a player (+0x88) in 0x1ec820 pushes it 4 px on before frame 3. Unless its speed (+0xb4) is -1 it accelerates by it (its wobble centre +0x90 moving with it) and moves (0x1b77d0: by +0xec/+0xf0 if either is set, else its velocity, plus +0xe4/+0xe8; wobbling around +0x90 by Sin512 × 512, 4 a frame, in animations 4 and 5, 3 before frame 12 and an empty 7; above the water level and in no pool it goes, a growing one (3) from frame 13 pops in animation 6 and stops, a big one (7) pops: 0x1b75c0, unless +0xdc is above 0, the pop animation, the DNA burst sound, its players (a bit each in +0xe0) out in the air state, from 0x15fa20 in animation 0x2f in animation 7, their shields visible again); with tile collisions (+0x48 1) it is pushed out of the floor 16 px below (Zone +0x240's layers) or the roof 16 px above a pixel at a time. From frame 4 (or in animation 7): a popping big one (+0xd4) turns big (BigBubble.bin animation 7, scale 0x180) at +0xd8 16, counts it down and then waits (0x1b93c0, +0xe0 cleared). Otherwise every active player that can act (or flies to the leader), is under water, has no bubble shield and is in no held bubble, within 16 px across and above it by up to 16 px (16 px either way in animation 0x1e) breathes it: the leader takes it (0x1b9b40: +0x9c and the y speed cleared, linked), a sidekick only once (+0x96 bit 0). Unless riding (0x197900, 0x197820, 0x1979e0, 0x197740) the player stops, takes the breathing pose (0x30; not in Tails' flying and Knuckles' gliding animations nor 0x1e and 0x32; for the leader +0xa0 1) and leaves a carry (0x1e69b0, with player 2's +0x2e8 0x1e; 0x1e7c10) for the air state; its air timer restarts, the zone music comes back for the leader (0x1d6e70) and the breathing sound plays. Off screen (its update range, API +0x80) it goes, unless its speed is -1.
- **A breathed bubble** (0x1b9b40) shrinks by 0x18 a frame, still accelerating, and goes; its player keeps the breathing pose while it can act and is not in 0x1eaa20, and then gets animation 5.
- **A countdown number** (0x1ba020) rises with the player's speed in animation 0x1e and wobbles as the bubbles do; when its animation 7 ends, or above the water level and in no pool, it shows its digit (animation 8 + the number, +0x9c) and keeps its offset from its player's camera (+0x130, else the player) in +0xa4/+0xa8 (whole pixels). Then (0x1ba240) it pulses (its scale 0x200 plus half Sin256 of its angle, and of the angle + 0x80, the angle 6 a frame up to 0x280), shrinks by 8 a frame and goes (or at once on a frame whose ID is 0x39). Its draw (0x1b80d0) is at its position while rising, then at the camera plus the offset; with scene +0x4c3510 3 mirrored (draw FX 1, direction 1).
- **Draw_Water** (0x1b82e0), the water level's draw: with surfaceWaves (+0x100) its frame (the waves, animation 0) along the level across the screen, from the screen's x less its remainder by the frame's width w plus half of w, screen width / w + 2 of them w px apart; then the wake (the static's animator +0x4f0) of every player running on the water (static +0x4d8 > 0) at its x on the level, flipped by its direction (+0x4e8), with draw FX 1 and ink 0 while it draws; afterwards draw FX 1 is cleared and the ink is 2.
- **The underwater palette** is not the Water object's own: S3K_HCZSetup and S3K_CNZSetup register two draw-group hooks of it. 0x1bb320 (draw group 0) makes the static's palette bank (+0xd0) active from the line where the level's whole pixels are on the screen (clamped to 0..its height) down, and that line is the screen's water draw position (+0x9602c); 0x1b79e0 (the Zone's draw group +0x262) makes bank 0 active on the whole screen again. AIZ registers neither.
- **StaticUpdate** (0x1bb000): while the base level (+8) is not its target (+0xc) it moves by the static's +0x10 toward it, never past it, and in HCZ (CheckSceneFolder) with +0xc8 set the volume +0xcc counts up by 1 a frame; at the target +0xc8 is cleared and the volume comes down (to 30 at once, then 1 a frame). While HCZ's two level sounds play (+0xc4) their channels (+0xb8 panned fully left, +0xbc fully right, speed 1) get the volume (at most 30) / 30; with a volume they start (looping from sample 1, priority 0xff, at volume 0), at 0 they stop. While a player runs on the water (+0x4d8 > 0) the wake's animator (+0x4f0) animates, unless the scene is frozen (SceneInfo state 3), and the skim sound (+0xac) loops from sample 0xdf2 (+0x514); when nobody runs it stops.
- **StaticLoad** (0x1b73d0, via 0x1b73c0): the static cleared (0x518 bytes), the bubblers' size table at +0x44 (18 sizes: 2, 4, 2, 2, 2, 2, 4, 2, 4, 2, 2, 4, 2, 4, 2, 2, 4, 2), the sprites (+0x8c, +0x8e, +0x90) and all the sounds (+0xa2..+0xb4) 0xffff.
- **A bubbler** (types 2 and 4, 0x1b9c60) is seen below the water level, or in a pool it touches (the static's +0x9a hitbox against the pool's). Seen and on the screen (CheckOnScreen 1) its timer (+0x9c) counts down; past 0 it lets a bubble out. A new round (+0x96 0) takes one Rand(0, 0x10000): bits 2 and 3 pick the size table's row (+0x97); its low byte as a signed byte, remainder by 6, is the bubbles still to come (+0x94, -5..5). When the rounds to a big bubble (+0x95, a signed byte) go below 0 (then numDuds +0x98 again) the round may have one (+0x96 bit 1). Each bubble: the timer Rand(0, 0x20); a breath bubble (type 7) 2 px above. Its size comes from +0x44 + 4 × (+0x94 + +0x97); with a negative count that is the four-byte field before the table (+0x30..+0x40), as in the original. In competition the size's low byte is its animator's loop frame (+0x120) and that + 1 the frame count; otherwise the animation is 5 less (size - 2) / 2. A type 4 bubbler's bubbles pop (+0xd4 1, +0xd8 16). The bubble gets x ± Rand(-8, 9) px, angle 2 × Rand(0, 0x100), y speed -0x8800, its start x and no player. In a big bubble's round, when Rand(0, 4) is 0 or it is the last bubble, the first such bubble is the big one (animation 3, +0x44 1, +0x96 bit 2). After the last bubble the round ends and the timer gets 0x80 + Rand(0, 0x80) more. Its animator always animates.
- **A pool** (0x1ba550) animates its waves with surfaceWaves; its draw (0x1b81a0) puts them along its top, from its left plus half the frame's width w, (its width's whole pixels, as int16) / w of them, then its colour (+0xbc r, +0xbd g, +0xbe b) as a rectangle over it, subtracted (ink 4, alpha 0x100, in the world).
- **A height trigger** (type 3, State_HeightTrigger 0x1ba310, which Create also runs once at its end) does nothing with a tagged button (+0xf8; this game has no button path, the branch that would read the trigger's y is unreachable). Otherwise it goes through the Player class's entities (GetAllEntities), then the DebugMode class's: one in entity slot 0 nearer to it than its half size (+0x20, +0x24; the distance as the wrapped difference or its wrapped negation) on both axes triggers it, and of several the last one found counts. Then the target level (static +0xc) is the right height (+0xb0) if that one is right of the trigger, else the left height (+0xac). A speed (+0xb4) of 0 or more is the level's speed (static +0x10, speed << 15, so 2 is a pixel a frame); a negative one sets the level and the base level to the target at once, -1 also clearing the speed. With destroyOnTrigger (+0xc8) the trigger goes (ResetEntity). A player routine (around 0x1dc92e) also runs it for every type 3 water. Type 5's state (0x1b93d0) only stores its debug name.

`diff_water.py` runs Create, StageLoad, State_Water (with the breath bubbles 0x1b8b40 and the countdown number 0x1b7a20 it calls), State_Splash, the run-on-water state, the bubbles' state (with 0x1b77d0 and 0x1b75c0), the breathed bubble, both countdown states and the countdown's draw, Draw_Water, the two palette hooks, StaticUpdate, StaticLoad (memset answered in Python), the bubbler, the pool's state and its draw (DrawRect stubbed), the height trigger (a DebugMode static and a DebugMode object in slot 0 beside the players) and type 5's state in the Unicorn emulator with the engine API and the called routines stubbed and logged, on random water entities of every type, up to four players (in and out of the water, in pools, with shields, at every air timer step, on the surface, at a bubble, in a big bubble), pools and held bubbles, the statics and the scene's values: 30000/30000 identical, comparing every touched region byte by byte and every call; 3015 of 3030 instructions reached (the others: eight null-static branches, unreachable while the class is loaded; the pop with its released flag, which only other routines ask for; the empty held state, and the height trigger's unreachable button branch). 270 of 281 deliberately changed constants, conditions and statements are detected (rare paths checked with `WATER_ENTRIES`, which limits the run to the listed entry points, and up to 30000 cases); the other eleven are equivalent (the height trigger's distance as `-d` instead of the wrapped negation, the same in two's complement, and `> 0` instead of `>= 0` before it, a difference of 0 giving 0 either way; StaticUpdate's `<` against `<=` inside its `!=`, and `> target` against `>= target + 1`, which the compiler folds, signed overflow being undefined; Draw_Water's y read from the static again, and the int16 of the level's whole pixels, which its arithmetic shift already is; the fire shield's reload of the shield, which can only be 0 there; facing left at speed 0, which cannot run on the water; CheckSceneFolder's 1 against any true; and the two slowing clamps on the water, which a speed of at least 7 px a frame never reaches). `test_water.cpp` covers the height trigger (from Create, inside its box on either side, player 2 and the edge not counting, a DebugMode object found last, the speeds, destroyOnTrigger and a tagged button), StaticLoad, a bubbler's round (with the negative count and a big bubble, seen in a pool, off the screen), a pool's waves and colour, drowning, leaving the water, the shields, a pool, running on the water, Create and StageLoad, a breath bubble breathed and one leaving the water, a countdown number rising, shown at its camera offset, pulsing and gone, the waves and a wake drawn, the palette hooks' clamped line, and StaticUpdate's level moving up and down with HCZ's sounds coming in, fading and stopping, and the wake and skim sound.

## Engine integration (Angel Island Zone 1)

The reconstructed Player cores now run inside the real engine, as the game logic of the pack `retro/sonic3-origins.rsdk` (Sonic Origins' `Sonic3ku.rsdk`, uploaded on the transfer page under the retro games).

- PlaneSwitch (`PlaneSwitch.cpp`): the core on the scene's switches, for the players (there is no CompItem class); the Zone's draw groups as the original sets them.
- The player's damage (`Player_Hurt` 0x1e3360 and `Player_CheckHit` 0x1de910 for the objects that hurt, State_Hurt in the state dispatch): knocked back with the hurt animation, the rings lost (Ring_LoseRings, or the hyper rings) with the LoseRings sound, or killed without rings; blinking for 120 frames once landed. In AIZ1, hit from the right with rings, Sonic flies back 2 px a frame left and 4 up, his rings scatter, he lands 86 px further left in the ground state and collects some of them again; hit without rings, he dies. Stand-ins: no Shield class (a shield cannot take the hit), the got-hit flags and cool bonus kept here (no results screen yet); the Spikes hurt the player, no badniks yet.
- Spikes (`Spikes.cpp`): the stage's spikes, drawn and solid on every side (Player_CheckCollisionBox 0x1dfe20, now public), hurting at their points; moving ones go out and in by the Zone's timer; the lost rings bounce off them. In AIZ1, dropped onto the spikes at 7296,960 with 10 rings, Sonic is knocked back left, loses his rings and lands blinking; walking right he pushes against their side without being hurt. Stand-ins: S3K's sprites (3K_Global/Spikes.bin) whatever the folder; the moving ones of AIZ1 (10464 and 10512) lie behind the act's camera bounds and were checked only against the original.
- AIZRockPile and Debris (`AIZRockPile.cpp`, `Debris.cpp`): the piles of rocks, solid, pushed along or smashed into pieces that fly and fall off screen, with the break and push sounds. In AIZ1 Sonic pushes against the pile at 6528, jumps onto it with a run-up, smashes it into four pieces and bounces up off it. Stand-ins: the sprites of AIZ's folder (3K_AIZ/Platform.bin), the act fixed at 0; no SuperHammer or Shield class (no smash by a hammer or a fire dash); Debris runs only its moving type, without its own StageLoad or player check.
- Spring (`Spring.cpp`): springs up, down, sideways and diagonally, launching the players with the spring sound; the Player's platform check (Player_CheckCollisionPlatform 0x1dfab0) joins its box and touch checks. In AIZ1 all 12 springs are created; the one at 6472 throws Sonic up at 10 px a frame in the twirl again and again, the one at 6776 sends him back left at 10 px a frame when he runs against it. Stand-ins: S3K's sprites and sound (3K_Global/Springs.bin, Global/Spring3.wav); no ScreenWrap class, no gacha scene.
- Shield (`Shield.cpp`): the players' shields in the slot after the players, made by Shield_Restore (0x1e3040) from the item boxes, the player's Create, the end of invincibility and the super form; the abilities' moves set the real entity up (the insta-shield, the fire dash, the bubble's drop and bounce, the lightning's sparks as Debris), LateUpdate ends an insta-shield on landing, the water puts the fire shield out and flashes the palette for the lightning one, a hit removes the shield. In AIZ1 the bubble box at 9172 gives Sonic the bubble, which follows him and bounces him off the ground; the insta-shield shows on a second jump. Stand-ins: S3K's ring style (3K_Global/Shields.bin); scene +0x4c34dc 0 (one layer for the bubble, the blue shield opaque); no ScreenWrap draw hook; the editor left out.
- ItemBox (`ItemBox.cpp`): the monitors, solid, broken by a roll or jump into their contents: 10 rings (Ring_GiveRings), the shields, invincibility, the speed shoes, an extra life (Ring_GiveLife), Eggman, the hyper ring, super's 50 rings. In AIZ1 all 11 boxes are created; Sonic falling onto the box at 6064 breaks it, bounces and gets 10 rings; jumping into the one at 8748 makes him invincible (0x4ec frames). Stand-ins: S3K's ring style; game mode 0 without the scene's options or the respawn; no ImageTrail or Platform classes (no trail); no transformation. The shields are the Shield object's, the explosions the Explosion object's, the invincibility's stars the InvincibleStars object's, the jingles the Music object's.
- Explosion (`Explosion.cpp`): the explosions of the item boxes (and of anything else that makes them), the delayed, following, spawning and chained ones and the placed ones, burning the players unless with the fire shield; the Zone's seed for their random offsets is its stage load's time. In AIZ1 the ring box at 6064 broken from above shows the explosion (animation 0 of 3K_Global/Explosions.bin, its six frames, then gone). Stand-in: S3K's ring style.
- InvincibleStars (`InvincibleStars.cpp`): the stars of the invincibility in the slot after the player, made by the item boxes with the player as data, following its last positions in four turning pairs and fading out with the timer. In AIZ1 the box at 8748 broken from above puts the stars round Sonic; after 0x4ec frames they fade by 8 a frame and become inactive. Stand-ins: S3K's ring style, no competition ink, no reload flag.
- Music (`Music.cpp`): the scene's Music entity starts the zone's track (AIZ1 "3K/AngelIsland1.ogg", AIZ2 "3K/AngelIsland2.ogg", in place of the Zone's stand-in table); the item boxes' invincibility and speed shoes, the drowning and the 1up are jingles on the music stack, the death fades the music out, the end of a power up fades its jingle. The engine plays the Sonic Origins cue for each name. The core keeps the slots it touches as structs, loaded once per call, stored at its end and reloaded after a reset. Stand-ins: game mode 4, no medallions or vape mode; nothing sets the static's string or its two state slots (the zones' speed shoes music).
- TitleCard and FXFade (`TitleCard.cpp`): AIZ1 starts with the card (banner "SONIC 3 & KNUCKLES", "ANGEL ISLAND ZONE", "ACT 1") over black with the engine paused; after it the fade clears, the card leaves and the time runs. The cores keep the card, the fade, the players and cameras as structs, stored around the engine's calls on the animators. Stand-ins: scene +0x4c3410, +0x4c3414, +0x4c3510 and +0x18 are 0 and the ring style 4, so the end never sets the cameras up again; no statistics callback.
- Badnik touch and break (`Badnik.cpp`): Player_CheckBadnikTouch and Player_CheckBadnikBreak for the badniks: the insta-shield's hitbox while the Shield attacks; a break leaves an animal of AIZ's types (0, 5), an explosion and the combo's points, else the player is hurt. Stand-ins: no super forms' class list, no Amy hammers, no achievements.
- Platform (`Platform.cpp`): the fixed and linear platforms and the platform collision run; a player stands on AIZ's floating grass blocks and rides them. The other types are placed as the original places them but stand still. Stand-ins: AIZ's sprite folder, a player moved by a plain add (the classic path of 0x2d61d0), type 23 fixed.
- CollapsingPlatform (`CollapsingPlatform.cpp`, with BreakableWall's pieces): AIZ's crumbling ledges; a player standing on one starts its delay, then it breaks tile by tile into falling pieces and comes back once off screen. The Zone now also collides with the "Platform" layer. Stand-ins: no ScreenWrap, no Button or TurretSwitch linked, the collapse types 2 to 9 inert.
- S3K_AIZFire (`AIZFire.cpp`): at AIZ1's right end the players are held, the music fades, Sonic stops and looks up, then the act's players are stored (`ActTransfer.cpp`) and the burning jungle (3K_AIZ2) is loaded; there the fire runs all its states: the pieces of jungle (Debris running State_Mini) fly off, the players get their input back, the fire wall rises with its waves and sparks (Explosions with their sound), covers the screen and leaves the burnt jungle (its palette, layers and animated tiles) and the act's music behind. Stand-ins: Decoration (the burnt decorations) is not reconstructed; a sidekick flying in or held off screen is only reported; API +0x628 does nothing; the scene's players are Sonic's (+0x4 1).
- FireBreath (`FireBreath.cpp`, the boss hit `Player_CheckBossHit` and `Player_GiveScore` in `Badnik.cpp`, the burn `Player_FireHurt` in `Explosion.cpp`): after the fire the craft comes down over the jungle, throws twelve bombs that fall back and burst, and leaves; in the burnt jungle at x 4448 the miniboss comes down with the boss music, fires its flames, rises and crosses the arena, is hit (1000 points on the sixth) and falls apart. Its bombs, flashes and flames are Debris entities whose states Debris runs through `FireBreath_RunPiece`. Stand-ins: the act's end after the miniboss (the SignPost, ActClear, the Zone's state and the next scene) and the BoundsMarkers' release are only reported; the super forms' class list is not kept; the scene's players are Sonic's.
- WaterfallPlatform (`WaterfallPlatform.cpp`): the ledges in AIZ's waterfalls come out of the water and go back in on the zone's beat with a splash, carrying the players while out. Stand-ins: AIZ's folder for the sprites; the splash sound plays without the original's volume and pan by its place on the screen.
- The players' sprite sets (`Player_LoadSprites` in `Player.cpp`): the leader's set (0x1e50a0, kind 4) is loaded as the scene's Player takes the leader's character, so Tails, Knuckles and Amy are drawn with their own sprites and their animations exist (with Sonic's set Knuckles' glide animation was missing and the engine's animation step never ended). Stand-in: the leader is still Sonic (scene +4 is not chosen yet) and no sidekick is made.
- ZipRope (`ZipRope.cpp`): the vine in the burnt jungle: a player in the air grabs it, slides down on it with the camera following, swings round its end and jumps off; a burning one falls away with its Debris. Stand-ins: AIZ's folder for the sprites; no debug list. The players' draw groups and the players kept (arrays the layout leaves to the caller) are copied by the glue.
- The act transfer and S3K_AIZSetup (`ActTransfer.cpp`, the scene's globals in `SceneGlobals.hpp`): the store keeps the active Players, Shields, InvincibleStars, ItemBoxes and Animals (whole engine entities, 288 kept outside the scene); S3K_AIZSetup's first StaticUpdate in 3K_AIZ2 holds the title card back, sets the act's music and takes them over. In the game Sonic reaching AIZ1's end at x 12260, y 889 stands in the burning jungle at 228, 761 with his rings, score, lives and time (the HUD's time goes on from 0:12), the camera on the kept bounds; the fire burns the jungle around him and he runs on into the burnt act. The views of the entities the cores keep are `EntityViews.hpp` (written back around each engine call). Stand-ins: no SignPost, Capsule, SuperFlicky, SuperSparkle or ImageTrail class (none stored); S3K_AIZSetup runs only that part of its StaticUpdate (not the zone's intro, palettes or deformations); the Zone's +0x224 kept in the glue. New engine helpers: `ItemBox_Setup`, `StarPost_StoredTime`, `StarPost_Stats`, `Music_SetTrack`, `Music_RestoreNow`, `Player_RestoreInputs`, `Player_SavedStats` (the flags +0x122c a player is made with now kept).
- BreakableWall (`CollapsingPlatform.cpp`): AIZ's breakable floors and HCZ's side walls; a player rolling or jumping onto a floor breaks it into pieces flung from its bottom middle and bounces up, a fast roll (or Knuckles, super Sonic, a fire shield dash) breaks a side wall, which otherwise pushes the player back. AIZ2's and LBZ's ceilings break on a jump into them, ICZ2's cork floors on a roll onto them, four times; the burrowing floors too. Stand-ins: no thrown hammer, no combo score, LedgeBreak.wav.
- Saruder (`Saruder.cpp`): AIZ's Monkey Dude climbs its trunk, swings its arm and throws a coconut at a player ahead and below; its body is a Debris that follows it (`Debris.cpp` runs its state). Stand-ins: AIZ's sprite folder, no debug list.
- Tulippon (`Tulippon.cpp`): AIZ's Bloominator shoots its balls every two seconds while on screen; a ball hurts a player or bounces off its shield (Player_ProjectileHurt, in `Badnik.cpp`). Stand-ins: AIZ's sprite folder, no debug list.
- Cyclone (`Cyclone.cpp`): AIZ's Rhinobot patrols, huffs and charges at a player in front of it, and breaks. Stand-ins: AIZ's sprite folder, no debug list.
- Animals and ScoreBonus (`Animals.cpp`): the animals and points a destroyed badnik leaves: they fall, land and hop or fly away from player 1; the points rise and are gone. Stand-ins: the floor down, no scene flags, ring style 4; Platform and Bridge are not reconstructed, so the stage load leaves their checks off.
- HUD (`HUD.cpp`): score, time, rings and lives drawn for the screen's player in the S3K layout (3K_Global/HUD.bin); in AIZ1 the rings count up as Sonic collects them and the lives show Sonic's icon. The core keeps the HUD as a struct; the players are read by their original offsets. Stand-ins: game mode 0, the HUD and lives shown, ring style 4, no options, no time cap, the Zone's timer for the scene's frame counter, the character's life icon, no SaveGame (no emeralds, so no super prompt), the keyboard's buttons, no competition states; the frames' sizes through GetFrame.
- StarPost (`StarPost.cpp`): the checkpoints: a player touching one spins its ball, the post and the earlier ones are passed and the post, the time and the counters kept; after a death the act's reload puts the player back at the post (the static lasts while the scene's folder does). In AIZ1 Sonic at the post at 10104 passes it and, killed, starts again there. The core keeps the posts and players it touches as structs. Stand-ins: no SaveGame class (a local slot, cleared with the static), no bonus stars or stages, game mode 0, one player, no AIZSetup, SPZSetup or DebugMode, API +0xb0 not identified.
- Ring (`Ring.cpp`): the core on the scene's rings and the sparkles they make: S3K's sprites (3K_Global/Ring.bin) and ring sound, the Zone's ring frame, the touch with the player's hitbox (`Player_CheckCollisionTouch`, 0x1dff50), the sound panned in turn. In AIZ1 the rings turn, Sonic collects them with a sparkle each and the count rises. The lost rings (`Ring_LoseRings`, `Ring_LoseHyperRings` for the player's damage) scatter, bounce off the tiles (ObjectTileCollision) and are collected again: 11 lost, 10 picked up again while Sonic stood among them, the last one gone after 256 frames. Stand-ins: no DebugMode entry, gravity always down, no Platforms, Bridges or Spikes to bounce off; the player's damage (State_Hurt) is not in the engine yet, so nothing calls the ring loss.
- The players the scene places: as the stage load's 0x1e3700 outside competition, each Player whose characterID (a mask) has the leader's character takes it and becomes player 1 in the first slot, the others are reset (AIZ2 places Sonic at 6300,1242 and Knuckles at 4464,1275; Knuckles' used to die at once and reload the act). The leader is Sonic until the save's character is wired up.
- **Game selection.** `patches/sonic3-game.patch` (applied to the engine's build overlay by `cmake/Sonic3GamePatch.cmake`, the submodule stays untouched) adds `sonic3` to the Plus module's game list right after Sonic 2. It is an RSDKv5 game: the pack is accepted with a v5 header, needs no earlier release and is played standalone. `src/port/RetroGames.*`, the transfer server and `web/index.html` know it as such (Origins pack only). `src/main.cpp` links the logic per game: `sonic3` links `s3k::LinkGameLogic` (`src/sonic3k`), every other game Sonic Mania's logic as before.
- **Entity layout.** The engine's Entity and Animator have the Origins x64 layout (header up to +0x5f, animator +0x138, frame +0x140). `gen_entity_layout.py` reads the `// +0xNN` comments of the cores' structs and generates `EntityLayout.hpp` (at build time), with `load`/`store` between an entity's bytes and each core struct. With 32-bit pointers (webOS on ARM) the header is 4 bytes shorter: `host()` maps the original's header offsets, and the animator sits 4 bytes later so its frame is still at +0x140; everything after the header keeps the original offsets.
- **Glue.** `src/sonic3k/Player.cpp` implements the cores' engine calls on the RSDK API (animations, sounds, tile grip and collision, ProcessObjectMovement, hitboxes, input, entity iteration) and dispatches the state slots by their original addresses: the input 0x1e42a0, ground, air, roll, the tube rolls (0x1ec680, 0x1ec590), spindash, crouch and look-up, the gravity slots 0x1e31a0/0x1e31d0/0x1e31e0, the four abilities of slot +0x2c8 (0x1dbdc0, 0x1dc370, 0x1dbb80, 0x1db9d0) and the states they start: State_DropDash, State_BubbleBounce, State_Fly, the glide states, State_Climb and State_LedgePullup, and Amy's hammer drop and rush. A state that is not reconstructed yet is reported once in the log (for example State_Carried, which needs a second player). Scene +0xc2cb4 holds 8, the value its reset 0x1403a8710 writes: the insta-shield on, the drop dash allowed. In AIZ1 a jump and a press in the air give the insta-shield (its sound, +0x1c4 counting up from -8); holding jump then charges the drop dash, which releases into a roll at almost 8px a frame on landing.
- **Layout.** `gen_entity_layout.py` maps a field only if its comment starts with the offset. A field of another entity (`// camera +0x60`) or a pointer test (`// +0x130 non-null`) is filled by the glue.
- **Camera.** `src/sonic3k/Camera.cpp` runs `camera.hpp` as the Camera class (entity with the original layout, the target +0x70 a native pointer), with ScreenInfo as the screens and the Zone stand-in's static (`Zone.cpp`: the timer counting as the zone update 0x1401ff770 does, and camera and player bounds) as the Zone static. The player stage load binds player 1's camera (+0x130) as 0x1e5d76 does. While a player core runs, its camera fields (`has_linked`, `linked_state`, `camera_offset`, `linked_bc`, the `camera` structs, ...) are filled from that camera and what the core changed is written back byte by byte, so looking up and crouching move the screen by up to 96 px, a jump widens the vertical dead zone, and the super drop dash and the super glide's wall grab shake it. The players' top bound (Zone +0x1b0) is now the camera's. In AIZ1 the screen follows Sonic with the 8 px dead zone and 104 px from the top; going right it keeps him about 226 px from the left edge.
- **BoundsMarker.** `src/sonic3k/BoundsMarker.cpp` runs `bounds_marker.hpp` as the BoundsMarker class (entity with the original layout, the scene's attributes as Serialize 0x1c0b10 names them), with the players and their cameras (+0x130) as the markers see them and the Zone stand-in's bounds, death bounds and active flags as the Zone static. In AIZ1 the screen's bottom stays at the markers' floor heights: at the start the screen stops at y 912 (its bottom at 1152, marker 194) instead of following Sonic to 947 (104 px above him), and from x 5888 at 944 (marker 195's 1184). Its stage load (protected) does nothing here, the player count is the players in the first four slots, never competition, and the debug Draw is left out.
- **Players' bounds.** `Zone.cpp`'s stage load puts the Zone entity in slot 12 (always active), and its update runs `zone_bounds.hpp` there, after the players, on every active player's entity with its body animator's hitbox. In AIZ1, running left from the start Sonic now stops at x 4874 (marker 194's left lock at 4864 plus his hitbox's 10 px), the screen at 4864; before, he ran on past it. The scroll speed is 0 and the floor normal; a death it starts (+0x2fc) goes to the player's late update, which runs `player_death.hpp` (below). The fly, glide and climb states now read the Zone's top and bottom player bounds by entity slot (before: none).
- **Death.** The player's state dispatch runs State_Death, State_Drown and State_DeathHold (`player_death.hpp`); the Zone entity in slot 12 runs State_Fade and Draw_Fade, and `Zone_StartFadeOut` starts it. In AIZ1 a death (+0x2fc set) now plays out as in the original: Sonic jumps up in the death pose, falls, is held 384 px below the camera's top, and past 16 px a frame a life is lost, he is removed and the screen fades to black (65 frames at 16) before the act loads again; he starts it with the lives left (3, 2, 1). Drowning (+0x2fc 3, as the Water object will set it) sinks him in the drowning pose for 257 frames, with the drowning sound, before the same. With the last one the game is over and, until the GameOver object exists, a new game starts the act again with 3 lives. The lives, score and next-life score outlive the reload in the Player glue; the title starts a new game. Stand-ins of the death: a normal game (scene +0 0, the options 8), no save slot or save RAM, no GameOver or Dust class (the Water class came later: see Water), no statistics callback, the Zone static's +0x228 0, the music's fade does nothing (the reload starts the zone track again), API +0xb0 and +0x618 do nothing.
- **Stand-ins** (not the original routines yet): the title scene goes straight to AIZ1 (`TitleSeq.cpp`); `Zone.cpp` sets the FG layer mask, starts the zone track and makes the camera and player bounds the whole foreground layer for every screen (the left and right player bounds in force, the death bound at the bottom, draw group 2, no scroll speed), which the BoundsMarker objects narrow; the sprite is drawn unrotated; StageLoad (0x1e5b90) loads Sonic's sprites and the player's and shield moves' sounds (names and static offsets as in 0x1e5b90 and the Shield's 0x1f3550) and moves the scene's player to slot 0; dust and shields do nothing (the abilities set up a scratch shield entity), the super dash 0x1dd9f0 and carrying 0x1db2d0 do nothing, the collision-checked move 0x2d61d0 of the climb is ProcessObjectMovement with the given velocity, and the music is the Zone stand-in's zone track.
- **FXAniTiles.** `src/sonic3k/FXAniTiles.cpp` runs `fx_ani_tiles.hpp` as the FXAniTiles class (entity with the original layout, the animator at +0x60 placed as the player's so its frame is at +0x68, the attributes as Serialize 0x186f10 names them) on the engine's SetSpriteAnimation, ProcessAnimation and DrawDynamicAniTiles. In AIZ1 the scene's three objects (tiles 704, 701 and 707) now animate the vines and flowers in the foreground (from about x 7450 on): the vines curl up and open again. Stand-in: without the original Zone object the stage load takes the zone folder and the act from the scene's stage folder ("3K_AIZ1": "3K_AIZ", act 1), per act only in Lava Reef; the editor callbacks are left out.
- **Water.** `src/sonic3k/Water.cpp` runs `water.hpp` as the Water class (entity with the original layout, the animator at +0x108 placed so its frame is at +0x110, the attributes as Serialize 0x1b8e90 names them); the static is the core's WaterStatic (the pack has no static-variables file for it) with the wake's animator. Every entity the core touches (the water entity, the players, the pools, the splashes it makes) is loaded once into its core struct and written back at the end, and around each engine call on it (physics, touch, reset). The Player glue runs the run-on-water state, and the death handling now resets the Water static's level to its target. In AIZ1 the scene's water level (slot 130, type 0) sits at y 1284 below the playable ground; with the level moved above Sonic for a test, the air counted up, he drowned at 1800 frames in the drowning pose and the act restarted. The breath bubbles and countdown numbers run their own states and draw: in the same test the bubbles rose from his mouth and wobbled up, and from 1080 frames the numbers 5 to 0 grew out of a bubble above his head every two seconds, pulsed and shrank, before he drowned. Draw_Water draws the surface waves and the wakes; AIZ1's water level has surfaceWaves 0, so as in the original none are drawn there (with the attribute set for a test, the waves lay half transparent across the screen on the level). The palette hooks are `Water_DrawHook_Underwater` and `Water_DrawHook_Restore` for the HCZ and CNZ setups, which do not exist yet. StaticUpdate runs every frame: with the level started at y 1150 and its target set to 1000 for a test, it rose 1 px a frame and stopped at 1000; in the normal AIZ1 nothing but the level's own Create sets a target, so only a player running on the water would show (the wake and its skim sound). The bubblers and pools run their own states and draws, and StaticLoad sets the static up at the start of StageLoad (AIZ1 has neither a bubbler nor a pool, so they are not seen there). The height triggers set the level's target and speed (AIZ2's rising water; AIZ1 has none); their loop over DebugMode's objects finds none, as there is no DebugMode class here. Type 5's state does nothing, as in the original. Stand-ins: there are no Dust and Shield classes (no dust puffs; a scratch shield), the drowning music and the music do nothing, and the scene values are a normal game in an S3K stage (scene +0x4c3510 0: the numbers not mirrored) with the original Zone's draw groups (+0x25e 2, +0x260 4, +0x261 12, +0x262 14, as 0x1fef16 sets them). The editor callbacks are left out.
- **Sound.** Sonic Origins' own audio for the game, converted by the Plus module like the other games' (the transfer page's **Sonic Origins audio**): `STH3_sfx.acb` (the sound effects), `Music03_S3K.acb` with `Music03_S3K.awb` (the music) and the shared `HITE_sfx.acb`, from Sonic Origins' `image/x64/raw/sound`, become `retro/sonic3-origins-audio.rsdk`. Their HCA audio uses Sonic Origins' own key (1991062320220623, as in vgmstream's list) times each file's AFS2 subkey, which the converter finds by test-decoding. Which cue each file the game asks for ("Global/Jump.wav", "3K/AngelIsland1.ogg") plays is Sonic Origins' own table in `raw/rfl/rfl_resident.pac`: `make_origins_audio_table_s3k.py` reads it from your copy (with the engine's `make-origins-audio-table.py`) and writes `src/sonic3k/PlusOriginsTableSonic3.hpp` (names only, committed: 358 entries, 107 of them music), which CMake copies into the engine (`SWM_S3K_AUDIO_TABLE`). A conversion makes 350 sounds; the other 8 (Mighty's and Ray's, and one Mania menu sound) have no cue in S3K's files. In AIZ1 the game asks for two sounds without a cue: `Global/OuttaHere` (Mania's) and `Global/Earthquake`. Without the header the game is listed but its audio is not converted. The Music object plays them by the scene's Music entities (AIZ1 and AIZ2).
- **Trace.** With `SWM_S3K_TRACE=1` the player's position, speeds, ground flag, mode, angle, state, gravity slot, animation and the screen's position are logged every 10 frames (`[S3K trace]`).

Player_LateUpdate (0x1e4730) is the reconstructed core (see above). The ability dispatch, the Camera and the BoundsMarker objects are wired in (see Glue, Camera and BoundsMarker). The players' bounds (0x200860) run in the Zone entity's update. The player's death and drowning (0x1e7ac0, 0x1e7f80, 0x1dc4f0) and the Zone's fade out restart the act. FXAniTiles animates the stage's tiles. The Water object puts the players under water, breathes out bubbles, counts down and drowns them, and draws its surface. The Music object plays the zone's track and the jingles. The StarPost object keeps the checkpoints. The HUD shows score, time, rings and lives. The title card starts the act and the time. Badniks break (Player_CheckBadnikTouch and Player_CheckBadnikBreak); the Cyclone, the Tulippon and the Saruder run in AIZ. AIZ's floating platforms carry the players, its ledges crumble and its floors break, HCZ's walls, AIZ2's and LBZ's ceilings and ICZ2's cork floors too. At AIZ1's end the players stop and look up, are carried into the burning jungle and the fire burns it around them. After the fire Eggman's craft bombs the jungle, the ledges in its waterfalls come out of the water and go back in, its vine carries the players over the waterfall, and in the burnt jungle the FireBreath miniboss fights. Next: the choice of the characters (scene +4) with the sidekick, the rest of Sonic's way to the miniboss (from the vine on, and the Meramora), the act's end after the miniboss (SignPost, ActClear) and the Decorations, then the original StageLoad and Draw.
