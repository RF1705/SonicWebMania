#pragma once
// Sonic 3 & Knuckles game logic for the RSDKv5U engine: the engine interface.
//
// The logic is linked next to Sonic Mania's and chosen at start (see Sonic3K.hpp). To keep both in one
// executable, the engine's game API header from the Sonic Mania decompilation is included inside the
// namespace s3k: its function table, scene info and entity types are the same, but every global of this
// logic (RSDK, SceneInfo, ...) is s3k::..., apart from Sonic Mania's.
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdarg>

#ifndef RETRO_REVISION
#define RETRO_REVISION (3)
#endif
#define RETRO_REV01 (RETRO_REVISION == 1)
#define RETRO_REV02 (RETRO_REVISION >= 2)
#define RETRO_REV0U (RETRO_REVISION >= 3)
#ifndef RETRO_USE_MOD_LOADER
#define RETRO_USE_MOD_LOADER (1)
#endif
#ifndef RETRO_MOD_LOADER_VER
#define RETRO_MOD_LOADER_VER (2)
#endif
#define VER_100 (0)
#define VER_105 (5)
#define VER_106 (6)
#define VER_107 (7)
#ifndef GAME_VERSION
#define GAME_VERSION VER_106
#endif
#define MANIA_USE_PLUS (GAME_VERSION >= VER_105)
#define MANIA_USE_EGS (GAME_VERSION == VER_107)
#ifndef GAME_INCLUDE_EDITOR
#define GAME_INCLUDE_EDITOR (0)
#endif

namespace s3k {
#include "GameLink.h"

extern RSDKFunctionTable RSDK;
extern APIFunctionTable API;
extern RSDKSceneInfo *SceneInfo;
extern RSDKGameInfo *GameInfo;
extern RSDKControllerState *ControllerInfo;
extern RSDKAnalogState *AnalogStickInfoL;
extern RSDKScreenInfo *ScreenInfo;
} // namespace s3k
