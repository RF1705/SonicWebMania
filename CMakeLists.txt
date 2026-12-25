# SonicWebMania: the Sonic Mania decompilation (RSDKv5) packaged as a native
# LG webOS TV app, plus a desktop Linux build of the same code for testing.
# The engine and the game are the Plus forks (RSDKv5-Decompilation-Plus,
# Sonic-Mania-Decompilation-Plus), whose Plus module also plays Sonic 1, 2 and
# CD from the player's packs; this project adds the TV app around them.
#
#   webOS:   cmake -B build-webos -DCMAKE_TOOLCHAIN_FILE=<sdk>/share/buildroot/toolchainfile.cmake
#            cmake --build build-webos && cmake --build build-webos --target webos-package
#   Desktop: cmake -B build && cmake --build build      (needs SDL2 development files)
#
# See README.md for the full walkthrough.

cmake_minimum_required(VERSION 3.21)
project(SonicWebMania VERSION 3.5.0 LANGUAGES C CXX)

set(SWM_ROOT "${CMAKE_CURRENT_SOURCE_DIR}")
list(APPEND CMAKE_MODULE_PATH "${SWM_ROOT}/cmake")

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

# ---------------------------------------------------------------------------
# Target detection: the webosbrew toolchain's compiler reports "*-webos-*".
# ---------------------------------------------------------------------------
execute_process(COMMAND "${CMAKE_C_COMPILER}" -dumpmachine
                OUTPUT_VARIABLE SWM_COMPILER_TARGET OUTPUT_STRIP_TRAILING_WHITESPACE)
if(SWM_COMPILER_TARGET MATCHES "webos")
    set(SWM_TARGET_WEBOS ON)
else()
    set(SWM_TARGET_WEBOS OFF)
endif()
message(STATUS "SonicWebMania target: ${SWM_COMPILER_TARGET} (webOS: ${SWM_TARGET_WEBOS})")

set(SWM_APP_ID "io.github.pustal.sonicwebmania" CACHE STRING "webOS application id")
option(SWM_ENGINE_LOG "Let the engine write log.txt (off by default to spare TV storage)" OFF)

# ---------------------------------------------------------------------------
# Submodules must be present.
# ---------------------------------------------------------------------------
set(SWM_RSDK_DIR "${SWM_ROOT}/external/RSDKv5-Decompilation-Plus")
set(SWM_MANIA_DIR "${SWM_ROOT}/external/Sonic-Mania-Decompilation-Plus")
foreach(required
        "${SWM_RSDK_DIR}/CMakeLists.txt"
        "${SWM_RSDK_DIR}/dependencies/all/tinyxml2/tinyxml2.cpp"
        "${SWM_MANIA_DIR}/SonicMania/Game.c"
        "${SWM_ROOT}/external/cpp-httplib/httplib.h"
        "${SWM_ROOT}/external/ogg/CMakeLists.txt"
        "${SWM_ROOT}/external/theora/lib/decode.c")
    if(NOT EXISTS "${required}")
        message(FATAL_ERROR "Missing ${required}. Run: git submodule update --init && "
                            "git -C external/RSDKv5-Decompilation-Plus submodule update --init")
    endif()
endforeach()

# The engine's platform API this port uses (RSDK::Plus::AddPackFolder() and friends).
file(READ "${SWM_RSDK_DIR}/RSDKv5/RSDK/Plus/Plus.hpp" _swm_plus_header)
if(NOT _swm_plus_header MATCHES "AddPackFolder")
    message(FATAL_ERROR "external/RSDKv5-Decompilation-Plus is too old: it lacks the Plus module's platform API. "
                        "Run: git submodule update --init")
endif()

# ---------------------------------------------------------------------------
# SDL2: the bundled SDL-webOS backport on the TV, the system SDL2 on desktop.
# ---------------------------------------------------------------------------
if(SWM_TARGET_WEBOS)
    include(SDL2WebOSBackport)
else()
    find_package(SDL2 CONFIG QUIET)
    if(NOT TARGET SDL2::SDL2)
        find_package(PkgConfig REQUIRED)
        pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)
        add_library(SDL2::SDL2 ALIAS PkgConfig::SDL2)
    endif()
endif()

# ---------------------------------------------------------------------------
# Codecs for the game's FMV cutscenes (Theora video in Ogg), built statically
# so nothing depends on what a given firmware happens to ship.
# ---------------------------------------------------------------------------
set(BUILD_SHARED_LIBS OFF)
set(BUILD_TESTING OFF CACHE BOOL "" FORCE)
set(INSTALL_DOCS OFF CACHE BOOL "" FORCE)
set(INSTALL_PKG_CONFIG_MODULE OFF CACHE BOOL "" FORCE)
set(INSTALL_CMAKE_PACKAGE_MODULE OFF CACHE BOOL "" FORCE)
add_subdirectory(external/ogg EXCLUDE_FROM_ALL)

# Theora has no CMake build. Its decoder plays the cutscenes; its encoder is
# for the engine's Sonic Origins video converter (PLUS_VIDEO_CONVERTER below).
set(_swm_theora_dir "${SWM_ROOT}/external/theora")
add_library(swm_theora STATIC
    ${_swm_theora_dir}/lib/analyze.c
    ${_swm_theora_dir}/lib/encapiwrapper.c
    ${_swm_theora_dir}/lib/encfrag.c
    ${_swm_theora_dir}/lib/encinfo.c
    ${_swm_theora_dir}/lib/encode.c
    ${_swm_theora_dir}/lib/enquant.c
    ${_swm_theora_dir}/lib/fdct.c
    ${_swm_theora_dir}/lib/huffenc.c
    ${_swm_theora_dir}/lib/mathops.c
    ${_swm_theora_dir}/lib/mcenc.c
    ${_swm_theora_dir}/lib/rate.c
    ${_swm_theora_dir}/lib/tokenize.c
    ${_swm_theora_dir}/lib/apiwrapper.c
    ${_swm_theora_dir}/lib/bitpack.c
    ${_swm_theora_dir}/lib/decapiwrapper.c
    ${_swm_theora_dir}/lib/decinfo.c
    ${_swm_theora_dir}/lib/decode.c
    ${_swm_theora_dir}/lib/dequant.c
    ${_swm_theora_dir}/lib/fragment.c
    ${_swm_theora_dir}/lib/huffdec.c
    ${_swm_theora_dir}/lib/idct.c
    ${_swm_theora_dir}/lib/info.c
    ${_swm_theora_dir}/lib/internal.c
    ${_swm_theora_dir}/lib/quant.c
    ${_swm_theora_dir}/lib/state.c
)
target_include_directories(swm_theora PUBLIC "${_swm_theora_dir}/include")
target_link_libraries(swm_theora PUBLIC ogg)
set_target_properties(swm_theora PROPERTIES C_VISIBILITY_PRESET hidden)

# ---------------------------------------------------------------------------
# Port layer: setup screen, transfer server, remote mapping, in-game menu.
# ---------------------------------------------------------------------------
set(SWM_GENERATED_DIR "${CMAKE_CURRENT_BINARY_DIR}/generated")
add_custom_command(
    OUTPUT "${SWM_GENERATED_DIR}/WebPage.generated.h"
    COMMAND "${CMAKE_COMMAND}"
            -DINPUT=${SWM_ROOT}/web/index.html
            -DOUTPUT=${SWM_GENERATED_DIR}/WebPage.generated.h
            -DVARIABLE=kWebPageHtml
            -P "${SWM_ROOT}/cmake/EmbedTextFile.cmake"
    DEPENDS "${SWM_ROOT}/web/index.html" "${SWM_ROOT}/cmake/EmbedTextFile.cmake"
    COMMENT "Embedding the transfer web page"
)

add_library(swm_port STATIC
    src/port/BitmapFont.cpp
    src/port/Md5.cpp
    src/port/ModLibrary.cpp
    src/port/NetInfo.cpp
    src/port/PlusFiles.cpp
    src/port/PortRuntime.cpp
    src/port/RemoteInput.cpp
    src/port/IniEdit.cpp
    src/port/RetroGames.cpp
    src/port/RsdkPack.cpp
    src/port/SettingsChannel.cpp
    src/port/SetupScreen.cpp
    src/port/Storage.cpp
    src/port/TextRenderer.cpp
    src/port/TransferServer.cpp
    src/port/UsbDrives.cpp
    "${SWM_GENERATED_DIR}/WebPage.generated.h"
)
target_compile_features(swm_port PUBLIC cxx_std_17)
set_target_properties(swm_port PROPERTIES CXX_EXTENSIONS OFF)
target_include_directories(swm_port
    PUBLIC "${SWM_ROOT}/src/port"
    PRIVATE "${SWM_GENERATED_DIR}" "${SWM_ROOT}/external/cpp-httplib")
target_compile_definitions(swm_port
    PUBLIC SWM_VERSION="${PROJECT_VERSION}"
    PRIVATE $<$<BOOL:${SWM_TARGET_WEBOS}>:SWM_TARGET_WEBOS=1>)
target_compile_options(swm_port PRIVATE
    $<$<CXX_COMPILER_ID:GNU,Clang>:-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Wno-sign-conversion>)
find_package(Threads REQUIRED)
target_link_libraries(swm_port PUBLIC SDL2::SDL2 Threads::Threads)

# ---------------------------------------------------------------------------
# Sonic Mania game logic, linked statically into the engine (GAME_STATIC).
# Mirrors external/Sonic-Mania-Decompilation/CMakeLists.txt, which would
# otherwise pull in its own copy of the engine.
# ---------------------------------------------------------------------------
set(GAME_NAME "SonicMania")
set(GAME_STATIC ON)
set(WITH_RSDK ON)
set(GAME_VERSION 6)
set(MANIA_PREPLUS OFF)
set(MANIA_FIRST_RELEASE OFF)
set(GAME_INCLUDE_EDITOR OFF)
set(SWM_GAME_DIR "${SWM_MANIA_DIR}/${GAME_NAME}")

add_library(${GAME_NAME} STATIC
    "${SWM_GAME_DIR}/Game.c"
    "${SWM_GAME_DIR}/Objects/All.c"
)
target_include_directories(${GAME_NAME} PRIVATE "${SWM_GAME_DIR}" "${SWM_GAME_DIR}/Objects")
set_target_properties(${GAME_NAME} PROPERTIES OUTPUT_NAME Game)

# ---------------------------------------------------------------------------
# Sonic 3 & Knuckles game logic (src/sonic3k), linked next to Sonic Mania's.
# The launcher hands the engine the one of the game chosen in the Plus menu's
# Games page (Sonic 3 & Knuckles plays from Sonic Origins' Sonic3ku.rsdk).
# Its player runs the cores reconstructed in tools/sonic3k; their adapters to
# the engine's entities are generated from the cores' declared offsets.
# ---------------------------------------------------------------------------
set(SWM_S3K_GENERATED "${SWM_GENERATED_DIR}/sonic3k/EntityLayout.hpp")
set(SWM_S3K_CORES
    player_air_logic.hpp:s3k_player::AirPlayer
    player_state_air.hpp:s3k_player::AirStatePlayer
    player_state_ground.hpp:s3k_player::GroundStatePlayer,s3k_player::RollPlayer
    player_ground_logic.hpp:s3k_player::GroundPlayer
    player_jump_logic.hpp:s3k_player::JumpPlayer
    player_ground_animation.hpp:s3k_player::GroundAnimPlayer
    player_input.hpp:s3k_player_input::InputPlayer
    player_update.hpp:s3k_player_update::UpdatePlayer
    player_create.hpp:s3k_player_create::CreatePlayer
    player_physics.hpp:s3k_player_physics::PhysicsPlayer
    player_roll_spindash.hpp:s3k_player::RollStatePlayer,s3k_player::RollMovePlayer,s3k_player::SpindashPlayer
    player_tube_roll.hpp:s3k_player::TubePlayer
    player_crouch_lookup.hpp:s3k_player::CrouchPlayer
    player_late_update.hpp:s3k_player_late_update::LatePlayer
    player_abilities.hpp:s3k_player::AbilityPlayer,s3k_player::ShieldEntity
    player_drop_dash.hpp:s3k_player::DropDashPlayer
    player_bubble_bounce.hpp:s3k_player::BubblePlayer
    player_fly.hpp:s3k_player::FlyPlayer
    player_glide.hpp:s3k_player::GlidePlayer
    player_climb.hpp:s3k_player::ClimbPlayer
    player_hammer.hpp:s3k_player::HammerPlayer
    camera.hpp:s3k_camera::CameraEntity,s3k_camera::CameraTarget
    bounds_marker.hpp:s3k_bounds::BoundsMarker,s3k_bounds::BoundsPlayer,s3k_bounds::BoundsCamera
    zone_bounds.hpp:s3k_zone_bounds::ZonePlayer
    player_death.hpp:s3k_player_death::DeathPlayer,s3k_player_death::ZoneFade
    fx_ani_tiles.hpp:s3k_fx_ani_tiles::AniTiles
    plane_switch.hpp:s3k_plane_switch::PlaneSwitchEntity,s3k_plane_switch::Passer
    ring.hpp:s3k_ring::RingEntity,s3k_ring::RingPlayer
    player_hurt.hpp:s3k_player_hurt::Player,s3k_player_hurt::HurtStatePlayer
    spikes.hpp:s3k_spikes::SpikesEntity,s3k_spikes::SpikesPlayer
    aiz_rock_pile.hpp:s3k_rock_pile::RockPileEntity,s3k_rock_pile::RockPlayer
    waterfall_platform.hpp:s3k_waterfall_platform::WaterfallEntity
    zip_rope.hpp:s3k_zip_rope::ZipEntity,s3k_zip_rope::ZipPlayer
    aiz_fire.hpp:s3k_aiz_fire::FireEntity,s3k_aiz_fire::FirePlayer,s3k_aiz_fire::FireMarker
    aiz_fire_burn.hpp:s3k_aiz_burn::BurnEntity,s3k_aiz_burn::BurnDecoration,s3k_aiz_burn::BurnPlayer,s3k_aiz_burn::BurnBreath,s3k_aiz_burn::BurnPiece,s3k_aiz_burn::BurnSpark
    act_transfer.hpp:s3k_act_transfer::StoreEntity,s3k_act_transfer::TrailEntity,s3k_act_transfer::LeadPlayer,s3k_act_transfer::RestoreEntity,s3k_act_transfer::RestoreCamera,s3k_act_transfer::RestorePlayer,s3k_act_transfer::TakeoverLayers,s3k_act_transfer::TakeoverPlayer
    debris.hpp:s3k_debris::DebrisEntity
    spring.hpp:s3k_spring::SpringEntity,s3k_spring::SpringPlayer
    item_box.hpp:s3k_item_box::ItemBoxEntity,s3k_item_box::ItemPlayer
    water.hpp:s3k_water::WaterEntity,s3k_water::WaterPlayer,s3k_water::RunPlayer,s3k_water::BreathPlayer,s3k_water::WaterShield
    player_shield.hpp:s3k_player::ShieldObject,s3k_player::ShieldParent,s3k_player::ShieldSpark,s3k_player::RestoreShield
    player_late_update.hpp:s3k_player_late_update::LateShield
    explosion.hpp:s3k_explosion::ExplosionEntity,s3k_explosion::ExplosionParent,s3k_explosion::ExplosionPlayer
    invincible_stars.hpp:s3k_invincible_stars::StarsEntity,s3k_invincible_stars::StarsPlayer
    music.hpp:s3k_music::MusicEntity,s3k_music::MusicPlayer
    starpost.hpp:s3k_starpost::StarPostEntity,s3k_starpost::StarPostPlayer
    animals.hpp:s3k_animals::AnimalEntity
    score_bonus.hpp:s3k_score_bonus::ScoreBonusEntity
    cyclone.hpp:s3k_cyclone::CycloneEntity
    tulippon.hpp:s3k_tulippon::TulipponEntity
    saruder.hpp:s3k_saruder::SaruderEntity,s3k_saruder::SaruderDebris
    platform.hpp:s3k_platform::PlatformEntity,s3k_platform::ChildEntity,s3k_platform::PlatformPlayer
    collapsing_platform.hpp:s3k_collapsing_platform::CollapsingEntity,s3k_collapsing_platform::PieceEntity,s3k_collapsing_platform::CollapsingPlayer
    breakable_wall.hpp:s3k_breakable_wall::WallEntity,s3k_breakable_wall::WallPlayer
    player_boss_hit.hpp:s3k_player_badnik::BossPlayer
    fire_breath.hpp:s3k_fire_breath::FireBreath,s3k_fire_breath::Piece,s3k_fire_breath::Spawner,s3k_fire_breath::Marker,s3k_fire_breath::Player)
set(_s3k_core_args "")
set(_s3k_core_files "")
foreach(core IN LISTS SWM_S3K_CORES)
    string(REGEX REPLACE ":.*" "" _file "${core}")
    list(APPEND _s3k_core_args "${SWM_ROOT}/tools/sonic3k/${core}")
    list(APPEND _s3k_core_files "${SWM_ROOT}/tools/sonic3k/${_file}")
endforeach()
find_package(Python3 REQUIRED COMPONENTS Interpreter)
add_custom_command(
    OUTPUT "${SWM_S3K_GENERATED}"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${SWM_GENERATED_DIR}/sonic3k"
    COMMAND Python3::Interpreter "${SWM_ROOT}/tools/sonic3k/gen_entity_layout.py" "${SWM_S3K_GENERATED}" ${_s3k_core_args}
    DEPENDS "${SWM_ROOT}/tools/sonic3k/gen_entity_layout.py" ${_s3k_core_files}
    COMMENT "Generating the Sonic 3 & Knuckles entity adapters"
)
add_library(swm_sonic3k STATIC
    src/sonic3k/Camera.cpp
    src/sonic3k/BoundsMarker.cpp
    src/sonic3k/FXAniTiles.cpp
    src/sonic3k/Game.cpp
    src/sonic3k/PlaneSwitch.cpp
    src/sonic3k/Ring.cpp
    src/sonic3k/Spikes.cpp
    src/sonic3k/AIZRockPile.cpp
    src/sonic3k/WaterfallPlatform.cpp
    src/sonic3k/ZipRope.cpp
    src/sonic3k/AIZFire.cpp
    src/sonic3k/ActTransfer.cpp
    src/sonic3k/FireBreath.cpp
    src/sonic3k/Debris.cpp
    src/sonic3k/Spring.cpp
    src/sonic3k/ItemBox.cpp
    src/sonic3k/Shield.cpp
    src/sonic3k/Explosion.cpp
    src/sonic3k/InvincibleStars.cpp
    src/sonic3k/Music.cpp
    src/sonic3k/StarPost.cpp
    src/sonic3k/HUD.cpp
    src/sonic3k/TitleCard.cpp
    src/sonic3k/Animals.cpp
    src/sonic3k/Badnik.cpp
    src/sonic3k/Cyclone.cpp
    src/sonic3k/Tulippon.cpp
    src/sonic3k/Saruder.cpp
    src/sonic3k/Platform.cpp
    src/sonic3k/CollapsingPlatform.cpp
    src/sonic3k/Player.cpp
    src/sonic3k/TitleSeq.cpp
    src/sonic3k/Water.cpp
    src/sonic3k/Zone.cpp
    "${SWM_S3K_GENERATED}"
)
target_compile_features(swm_sonic3k PUBLIC cxx_std_17)
target_include_directories(swm_sonic3k
    PUBLIC "${SWM_ROOT}/src/sonic3k"
    PRIVATE "${SWM_GAME_DIR}" "${SWM_ROOT}/tools/sonic3k" "${SWM_GENERATED_DIR}/sonic3k")
target_compile_options(swm_sonic3k PRIVATE $<$<CXX_COMPILER_ID:GNU,Clang>:-Wall -Wextra>)

# ---------------------------------------------------------------------------
# The engine. Its CMakeLists includes platforms/${PLATFORM}.cmake; this
# relative path leads from its platforms/ folder to our platform file.
# ---------------------------------------------------------------------------
set(PLATFORM "../../../cmake/RSDKPlatform-webOS" CACHE STRING "RSDK platform file" FORCE)
set(RETRO_REVISION 3 CACHE STRING "RSDK revision (3 = v5U)" FORCE)
# The engine's Plus module (the retro games, the Plus menu) needs v5U and the mod loader.
set(RETRO_MOD_LOADER ON CACHE BOOL "Needed by the engine's Plus module" FORCE)
set(RETRO_PLUS ON CACHE BOOL "The engine's Plus module: retro games, the Plus menu" FORCE)
# The official Plus DLCs stay available, but off until the player turns them on
# (Settings.ini Game:plusDLC, the web page or the Plus menu), as the decompilation
# licence requires of builds given to anyone.
set(RETRO_DISABLE_PLUS OFF CACHE BOOL "" FORCE)
if(SWM_ENGINE_LOG)
    set(RETRO_DISABLE_LOG OFF CACHE BOOL "" FORCE)
else()
    set(RETRO_DISABLE_LOG ON CACHE BOOL "" FORCE)
endif()
set(RETRO_OUTPUT_NAME "SonicWebMania" CACHE STRING "Executable name" FORCE)
# Sonic Origins' video converter: the engine builds libvpx's VP9 decoder; Theora's encoder is in swm_theora.
set(PLUS_VIDEO_CONVERTER ON CACHE BOOL "" FORCE)
set(PLUS_THEORA_ENCODER_LINKED ON CACHE BOOL "" FORCE)

add_subdirectory("${SWM_RSDK_DIR}" rsdk)

target_link_libraries(RetroEngine ${GAME_NAME})
target_link_libraries(RetroEngine swm_sonic3k)
# Our launcher and port headers use C++17.
set_target_properties(RetroEngine PROPERTIES CXX_STANDARD 17 CXX_STANDARD_REQUIRED ON)

# ---------------------------------------------------------------------------
# webOS packaging: stage the IPK layout and run ares-package.
# ---------------------------------------------------------------------------
if(SWM_TARGET_WEBOS)
    include(WebOSPackage)
endif()
