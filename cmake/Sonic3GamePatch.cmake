# Sonic 3 & Knuckles in the Plus menu's Games page, with no submodule mutation:
# patches/sonic3-game.patch adds the game after Sonic 2 and accepts its Sonic
# Origins pack (an RSDKv5U pack, retro/sonic3-origins.rsdk) and its Sonic Origins
# audio files to the converter. Applied to the
# engine source overlay the Origins SFX patch made, or to an overlay of its own.
find_program(SWM_S3K_PATCH_EXECUTABLE patch REQUIRED)
set(_s3k_patch "${SWM_ROOT}/patches/sonic3-game.patch")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_s3k_patch}")
if(DEFINED _sfx_overlay)
    set(_s3k_overlay "${_sfx_overlay}")
else()
    set(_s3k_overlay "${CMAKE_BINARY_DIR}/rsdk-sonic3-overlay")
    file(GLOB_RECURSE _s3k_engine_sources CONFIGURE_DEPENDS "${SWM_RSDK_DIR}/RSDKv5/*")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${_s3k_engine_sources})
    file(REMOVE_RECURSE "${_s3k_overlay}/RSDKv5")
    file(MAKE_DIRECTORY "${_s3k_overlay}")
    file(COPY "${SWM_RSDK_DIR}/RSDKv5" DESTINATION "${_s3k_overlay}")
    get_target_property(_s3k_sources RetroEngine SOURCES)
    list(TRANSFORM _s3k_sources REPLACE "^RSDKv5/" "${_s3k_overlay}/RSDKv5/")
    set_property(TARGET RetroEngine PROPERTY SOURCES "${_s3k_sources}")
    target_include_directories(RetroEngine BEFORE PRIVATE "${_s3k_overlay}/RSDKv5")
endif()
execute_process(COMMAND "${SWM_S3K_PATCH_EXECUTABLE}" -p1 --batch --forward --fuzz=0 -i "${_s3k_patch}"
                WORKING_DIRECTORY "${_s3k_overlay}"
                RESULT_VARIABLE _s3k_patch_result OUTPUT_VARIABLE _s3k_patch_out ERROR_VARIABLE _s3k_patch_err)
if(NOT _s3k_patch_result EQUAL 0)
    message(FATAL_ERROR "Sonic 3 & Knuckles game patch does not match the engine revision:\n${_s3k_patch_out}\n${_s3k_patch_err}")
endif()
# Its Sonic Origins audio table (names only), generated from the player's own Sonic Origins files by
# tools/sonic3k/make_origins_audio_table_s3k.py; without it the converter leaves the game out.
set(SWM_S3K_AUDIO_TABLE "${SWM_ROOT}/src/sonic3k/PlusOriginsTableSonic3.hpp" CACHE FILEPATH
    "Sonic 3 & Knuckles' Sonic Origins audio table")
set(_s3k_table_copy "${_s3k_overlay}/RSDKv5/RSDK/Plus/PlusOriginsTableSonic3.hpp")
if(EXISTS "${SWM_S3K_AUDIO_TABLE}")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${SWM_S3K_AUDIO_TABLE}")
    configure_file("${SWM_S3K_AUDIO_TABLE}" "${_s3k_table_copy}" COPYONLY)
    message(STATUS "Sonic 3 & Knuckles listed in the Games page, with its Sonic Origins audio table")
else()
    file(REMOVE "${_s3k_table_copy}")
    message(STATUS "Sonic 3 & Knuckles listed in the Games page (no Sonic Origins audio table: its audio is not converted)")
endif()
