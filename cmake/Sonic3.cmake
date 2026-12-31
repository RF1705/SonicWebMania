# Sonic 3 & Knuckles' game logic is not part of this repository. A build gets it from a checkout of its own: the
# folder SWM_SONIC3_DIR, by default external/sonic3-decomp (ignored by git). That folder's CMakeLists.txt makes the
# library swm_sonic3k, whose sonic3k/Sonic3K.hpp gives the launcher s3k::kGameId and s3k::LinkGameLogic().
# Without it the port is built as before, and Sonic 3 & Knuckles is offered nowhere.
set(SWM_SONIC3_DIR "${SWM_ROOT}/external/sonic3-decomp" CACHE PATH "Checkout of the Sonic 3 & Knuckles game logic (optional)")
if(EXISTS "${SWM_SONIC3_DIR}/CMakeLists.txt")
    set(SWM_HAS_SONIC3 ON)
    message(STATUS "Sonic 3 & Knuckles: game logic from ${SWM_SONIC3_DIR}")
    add_subdirectory("${SWM_SONIC3_DIR}" sonic3k)
    target_compile_definitions(swm_port PUBLIC SWM_HAS_SONIC3=1)
else()
    set(SWM_HAS_SONIC3 OFF)
    message(STATUS "Sonic 3 & Knuckles: not in this build (no game logic at SWM_SONIC3_DIR)")
endif()
