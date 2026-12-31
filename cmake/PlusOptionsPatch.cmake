# Plus options, with no submodule mutation: patches/plus-options.patch lets the
# Sonic Origins converters take one game (the page's and the menu's choice) and
# puts the mod loader's blue windows behind a setting (Plus.ini modWindows, off).
# Applied to the engine source overlay an earlier patch made, or to one of its own.
find_program(SWM_PLUS_PATCH_EXECUTABLE patch REQUIRED)
set(_plus_patch "${SWM_ROOT}/patches/plus-options.patch")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_plus_patch}")
if(DEFINED _s3k_overlay)
    set(_plus_overlay "${_s3k_overlay}")
elseif(DEFINED _sfx_overlay)
    set(_plus_overlay "${_sfx_overlay}")
elseif(SWM_ORIGINS_AUDIO_TEST_FIX AND DEFINED SWM_RSDK_OVERLAY)
    set(_plus_overlay "${SWM_RSDK_OVERLAY}")
else()
    set(_plus_overlay "${CMAKE_BINARY_DIR}/rsdk-plus-options-overlay")
    file(GLOB_RECURSE _plus_engine_sources CONFIGURE_DEPENDS "${SWM_RSDK_DIR}/RSDKv5/*")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${_plus_engine_sources})
    file(REMOVE_RECURSE "${_plus_overlay}/RSDKv5")
    file(MAKE_DIRECTORY "${_plus_overlay}")
    file(COPY "${SWM_RSDK_DIR}/RSDKv5" DESTINATION "${_plus_overlay}")
    get_target_property(_plus_sources RetroEngine SOURCES)
    list(TRANSFORM _plus_sources REPLACE "^RSDKv5/" "${_plus_overlay}/RSDKv5/")
    set_property(TARGET RetroEngine PROPERTY SOURCES "${_plus_sources}")
    target_include_directories(RetroEngine BEFORE PRIVATE "${_plus_overlay}/RSDKv5")
endif()
execute_process(COMMAND "${SWM_PLUS_PATCH_EXECUTABLE}" -p1 --batch --forward --fuzz=0 -i "${_plus_patch}"
                WORKING_DIRECTORY "${_plus_overlay}"
                RESULT_VARIABLE _plus_patch_result OUTPUT_VARIABLE _plus_patch_out ERROR_VARIABLE _plus_patch_err)
if(NOT _plus_patch_result EQUAL 0)
    message(FATAL_ERROR "Plus options patch does not match the engine revision:\n${_plus_patch_out}\n${_plus_patch_err}")
endif()

# The settings' "Player 1" and "Player 2": the devices the players use (PlusInput.cpp), on top of the options above.
set(_devices_patch "${SWM_ROOT}/patches/player-devices.patch")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_devices_patch}")
execute_process(COMMAND "${SWM_PLUS_PATCH_EXECUTABLE}" -p1 --batch --forward --fuzz=0 -i "${_devices_patch}"
                WORKING_DIRECTORY "${_plus_overlay}"
                RESULT_VARIABLE _devices_patch_result OUTPUT_VARIABLE _devices_patch_out ERROR_VARIABLE _devices_patch_err)
if(NOT _devices_patch_result EQUAL 0)
    message(FATAL_ERROR "Player devices patch does not match the engine revision:\n${_devices_patch_out}\n${_devices_patch_err}")
endif()
