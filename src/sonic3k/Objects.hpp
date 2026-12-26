#pragma once
// The object classes of the Sonic 3 & Knuckles logic. Only the classes listed here exist; the engine
// reports every other class of the game's configuration as unimplemented and creates none of them.
#include "S3KLink.hpp"
#include "water.hpp"

namespace s3k {

/** Registers every implemented class with the engine. */
void RegisterObjects();

// ---------------------------------------------------------------------------------------------------
// Player. Its entity is laid out as the original's: the reconstructed cores read and write their
// fields at the original offsets (generated/EntityLayout.hpp), so the entity is the engine header
// followed by the rest of the original Player entity.
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kPlayerEntitySize = 0x460;

struct EntityPlayer {
    RSDK_ENTITY
    uint8 body[kPlayerEntitySize - 0x5f];   // the original's +0x5f onwards, at the same offsets
};
// The engine's header is the original's, 4 bytes shorter with 32-bit pointers (s3k_layout::host() maps it).
constexpr std::size_t kHeaderShift = 8 - sizeof(void *);
static_assert(offsetof(EntityPlayer, position) == 0x8 - kHeaderShift, "the entity header must match the original layout");
static_assert(offsetof(EntityPlayer, onGround) == 0x50 - kHeaderShift, "the entity header must match the original layout");
static_assert(offsetof(EntityPlayer, collisionMode) == 0x5a - kHeaderShift, "the entity header must match the original layout");
static_assert(offsetof(EntityPlayer, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

// The body animator: the original's at +0x138 (frame +0x140, animation +0x144, speed +0x148). The engine's
// Animator starts with a pointer, so with 32-bit pointers it starts 4 bytes later for its frame to be at +0x140.
constexpr std::size_t kPlayerAnimator = 0x140 - offsetof(Animator, frameID);

struct ObjectPlayer {
    RSDK_OBJECT
    // The players' sprite sets (0x1e50a0, see player_sprites.hpp), at the original static's +0x123c..+0x1246.
    uint16 sonicFrames;      // +0x123c
    uint16 superSonicFrames; // +0x123e
    uint16 tailsFrames;      // +0x1240
    uint16 tailSpriteFrames; // +0x1242
    uint16 knuxFrames;       // +0x1244
    uint16 amyFrames;        // +0x1246
    uint16 sfxJump;       // +0x124c and on in the original static
    uint16 sfxRoll;
    uint16 sfxSkid;
    uint16 sfxCharge;
    uint16 sfxRelease;
    uint16 sfxHurt;  // Player static +0x125c
    uint16 sfxLoseRings; // Player static +0x125a
    uint16 sfxPimPom;    // Player static +0x125e: Stage/PimPom.wav (Amy's hammer off spikes)
    uint16 sfxDrown; // Stage/Drown.wav, for when there is no Water static (its +0xaa)
    // The abilities' sounds, at their original static offsets: Player static +0x1256 PeelRelease (super
    // drop dash), +0x1258 DropDash, +0x1262 Grab, +0x1274 Land, +0x1276 Slide, +0x1288 Earthquake,
    // +0x128a HammerJump, +0x128c HammerDash (the shield moves' are the Shield static's).
    uint16 sfxPeelRelease, sfxDropDash, sfxGrab, sfxLand, sfxSlide, sfxEarthquake, sfxHammerJump, sfxHammerDash;
    int32 leaderSlot;     // the entity slot of player 1 (the screen follows it)
    int32 offscreenTimer; // +0x1218: a sidekick's frames off screen
    int32 idleTimer;      // +0x121c: a second player's frames without input
    int32 flag12cc;       // +0x12cc
    uint8 debugFlag;      // DebugMode static +0x2230
};
extern ObjectPlayer *Player;

void Player_Register();
/** 0x1e4250: the six control fields cleared; with @p park the input slot saved (+0x378) and set to the parked state. */
void Player_DisableInputs(uint8 *player, bool park);
/** 0x1e46c0: the input slot saved by Player_DisableInputs back (a sidekick's AI starts its catch-up). */
void Player_RestoreInputs(uint8 *player);
/** The Player static's lives, score (+0x1230, +0x1234) and flags with the shield (+0x122c) the players are made with. */
void Player_SavedStats(int32 **lives, int32 **score, int32 **flags);
/** A new game: the lives, score and next-life score the players start an act with (Player static +0x1230..+0x1238)
 * go back to 3 lives and no score. They outlive the reload of an act after a death. */
void Player_NewGame();
/** The bottom of a player's outer hitbox: its override (+0x198) or its animation's hitbox 0, else 0. */
int16 Player_HitboxBottom(uint8 *player);
/** Player_CheckCollisionBox 0x1dfe20: the box check of @p player (not a ghost, +0x304, nor with +0x2fc set) against
 * @p entity's @p hitbox, with the player's hitbox (6 px lower on the ground), moving the player out; on a side the
 * player stores the entity (+0x98 right, +0xa0 left, +0xa8 bottom, +0xb0 top), standing on its top lands it (0x1e1ca0)
 * and a side ends the control lock. 0 none, 1 top, 2 left, 3 right, 4 bottom. */
uint8 Player_CheckCollisionBox(uint8 *player, void *entity, Hitbox *hitbox);
/** Player_Hurt 0x1e3360: knocked back (a shield or a sidekick), losing the rings, or killed (none, or @p forceKill). */
void Player_Hurt(uint8 *player, bool32 forceKill);
/** Player_CheckHit 0x1de910: unless hurt, dead or blinking, knocked away from @p entityX and hurt; whether it was. */
bool32 Player_CheckHit(uint8 *player, int32 entityX);
/** Player_CheckCollisionTouch 0x1dff50: whether @p player (not a ghost, +0x304) touches @p entity's @p hitbox, with
 * the player's hitbox (the override +0x198, else its body animation's hitbox 0, else none). */
bool32 Player_CheckCollisionTouch(uint8 *player, void *entity, Hitbox *hitbox);
/** Player_CheckBadnikTouch 0x1dffe0: whether @p player touches the badnik @p badnik's @p hitbox (the insta-shield's
 * hitbox while its Shield attacks). */
bool32 Player_CheckBadnikTouch(uint8 *player, void *badnik, Hitbox *hitbox);
/** Player_CheckBadnikBreak 0x1dd0d0: an attacking @p player breaks @p badnik (reset with @p destroy 1): an animal, an
 * explosion, the bounce and the combo's points; else the player is hurt. Whether it broke. */
bool32 Player_CheckBadnikBreak(uint8 *player, void *badnik, int32 destroy);
/** Player_CheckBossHit 0x1dad10: an attacking @p player (touching @p boss) hits it and bounces off (returns 1), or
 * is hurt. */
bool32 Player_CheckBossHit(uint8 *player, void *boss);
/** Player_GiveScore 0x1e2fb0: @p score points for @p player (a sidekick's for player 1), a life at the next-life score. */
void Player_GiveScore(uint8 *player, int32 score);
/** The fiery hurt 0x1dd960: unless @p player has the fire shield or is hurt, dead, drowning, invincible or blinking,
 * knocked away from @p entity's x and hurt; whether it was. */
bool32 Player_FireHurt(uint8 *player, void *entity);
/** Player_ProjectileHurt 0x1de0f0: a badnik's shot touching @p player bounces off its protection (returns 1) or hurts
 * it. */
bool32 Player_ProjectileHurt(uint8 *player, void *projectile);
/** Player_CheckCollisionPlatform 0x1dfab0: the platform check of @p player (not a ghost, +0x304) with its hitbox on
 * @p entity's @p hitbox, landing it: the control lock ends, the collision mode becomes the floor mode, the balance
 * bits are marked and +0x21c gets bit 0 (an entity not moving down; bit 1 with the gravity turned, not moving up). */
bool32 Player_CheckCollisionPlatform(uint8 *player, void *entity, Hitbox *hitbox);

// ---------------------------------------------------------------------------------------------------
// Zone: the stage's collision layers (not the original object yet).
// ---------------------------------------------------------------------------------------------------
// The Zone entity (slot 12) has the original's layout up to its fade: the state slot +0x60, the draw slot +0x70,
// the fade's timer +0x80, level +0x84, speed +0x88 and colour +0x8c.
constexpr std::size_t kZoneEntitySize = 0x90;

struct EntityZone {
    RSDK_ENTITY
    uint8 body[kZoneEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityZone, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectZone {
    RSDK_OBJECT
    uint8 fgLayers; // the foreground layers, as a mask of layer IDs (FG Low, FG High)
    // The original static's camera part (+0x14c..+0x1cc): the timer, the zone's camera bounds per screen
    // (pixels) and the players' bounds the cameras write (16.16), in its order.
    int32 ringFrame; // +0x148: the rings' frame
    int32 timer;
    int32 cameraBoundsL[4], cameraBoundsR[4], cameraBoundsT[4], cameraBoundsB[4];
    int32 playerBoundsL[4], playerBoundsR[4], playerBoundsT[4], playerBoundsB[4];
    // +0x1d0..+0x21c: the death bound per player (16.16) and whether each player bound is in force.
    int32 deathBoundary[4];
    int32 playerBoundActiveL[4], playerBoundActiveR[4], playerBoundActiveT[4], playerBoundActiveB[4];
    int32 autoScrollSpeed; // +0x220: the speed the left and right bounds push the players with (16.16)
    uint16 fgLayer;  // +0x244: the layer BoundsMarker's OpenLock measures (FG Low)
    // +0x25c..+0x262: the draw groups the stage load sets (0x1fef08: 0, 6, 2, 8, 4, 12, 14); +0x260 and +0x261
    // are the players' low and high ones, +0x262 the objects'.
    uint8 drawGroups[7];
    int32 randSeed; // +0x890: the stage load's time (0x1fee88), the seed of the explosions' random offsets
};
extern ObjectZone *Zone;

void Zone_Register();
/** Zone_StartFadeOut 0x1fcde0: the Zone entity (slot 12) fades the screen to @p colour by @p speed a frame, then
 * reloads the scene. */
void Zone_StartFadeOut(int32 speed, int32 colour);

// ---------------------------------------------------------------------------------------------------
// Camera: one per screen (entity slots 60 on), following its target (player 1's camera is the
// player's +0x130). The entity has the original's layout, as the Player's.
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kCameraEntitySize = 0x108;

struct EntityCamera {
    RSDK_ENTITY
    uint8 body[kCameraEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityCamera, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectCamera {
    RSDK_OBJECT
    int32 maxX, maxY;         // +0x4, +0x8: the follow speed limits now
    int32 defaultX, defaultY; // +0xc, +0x10: their usual values
};
extern ObjectCamera *Camera;

void Camera_Register();
/** SetTargetEntity 0x1c2000: the first camera of @p screen follows @p target; returns that camera, or null. */
EntityCamera *Camera_SetTargetEntity(int32 screen, void *target);
/** The Camera's LateUpdate (0x1c1e40) run on @p camera now (for an object that moves its player late). */
void Camera_LateUpdateEntity(void *camera);
/** ShakeScreen 0x1c1f30: the first camera of @p screen shakes. */
void Camera_ShakeScreen(int32 screen, int32 x, int32 y, int32 periodX, int32 periodY);

// ---------------------------------------------------------------------------------------------------
// BoundsMarker: narrows the Zone's camera and player bounds while a player is near it (the original's
// layout, as the Player's).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kBoundsMarkerEntitySize = 0x1a8;

struct EntityBoundsMarker {
    RSDK_ENTITY
    uint8 body[kBoundsMarkerEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityBoundsMarker, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectBoundsMarker {
    RSDK_OBJECT
};
extern ObjectBoundsMarker *BoundsMarker;

void BoundsMarker_Register();

// ---------------------------------------------------------------------------------------------------
// PlaneSwitch: switches the collision plane and draw group of the players passing it (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kPlaneSwitchEntitySize = 0x90;

struct EntityPlaneSwitch {
    RSDK_ENTITY
    uint8 body[kPlaneSwitchEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityPlaneSwitch, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectPlaneSwitch {
    RSDK_OBJECT
};
extern ObjectPlaneSwitch *PlaneSwitch;

void PlaneSwitch_Register();

// ---------------------------------------------------------------------------------------------------
// Ring: the stage's rings, their sparkles and the players' ring count (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kRingEntitySize = 0xe8;

struct EntityRing {
    RSDK_ENTITY
    uint8 body[kRingEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityRing, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectRing {
    RSDK_OBJECT
    Hitbox hitbox;   // +4: -8..8
    int32 panLeft;   // +0xc: the next ring sound to the left
    uint16 aniFrames; // +0x10
    uint16 sfxRing;   // +0x12
};
extern ObjectRing *Ring;

void Ring_Register();
/** Ring_LoseRings 0x1eea60: @p count rings scattered from (@p x, @p y) on @p plane in @p drawGroup (a hurt player). */
void Ring_LoseRings(int32 x, int32 y, int32 count, uint8 plane, uint8 drawGroup);
/** Ring_LoseHyperRings 0x1ee8c0: with the hyper ring, 1..8 big rings sharing @p count. */
void Ring_LoseHyperRings(int32 x, int32 y, int32 count, uint8 plane);
/** Player_GiveRings 0x1e2e20: @p amount rings for @p player (its leader for a sidekick), an extra life at each 100, the
 * ring sound if @p playSound. */
void Ring_GiveRings(uint8 *player, int32 amount, bool32 playSound);
/** Player_GiveLife 0x1e2d90: an extra life for @p player. */
void Ring_GiveLife(uint8 *player);

// ---------------------------------------------------------------------------------------------------
// Spikes: rows and columns of spikes that hurt at their points, some moving out and in (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kSpikesEntitySize = 0xb0;

struct EntitySpikes {
    RSDK_ENTITY
    uint8 body[kSpikesEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntitySpikes, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectSpikes {
    RSDK_OBJECT
    Animator verticalAnimator;   // +0x18 (after the draw slot +0x8): the upright spikes, animation 0
    Animator horizontalAnimator; // +0x38: the sideways spikes, animation 1
    uint16 aniFrames;            // +0x58
    int32 unknown5c, unknown60;  // +0x5c, +0x60: 0x100000 (read by none of S3K's objects here)
    uint16 sfxMove;              // +0x64: Global/SpikesMove.wav
    uint16 sfxSpike;             // +0x66: Global/Spike.wav
};
extern ObjectSpikes *Spikes;

void Spikes_Register();

// ---------------------------------------------------------------------------------------------------
// AIZRockPile: piles of rocks, solid, pushed along or smashed by the right moves into Debris (the original's layout).
// Debris: the pieces of broken things, flying and falling until off screen.
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kAIZRockPileEntitySize = 0xc8, kDebrisEntitySize = 0x148;

struct EntityAIZRockPile {
    RSDK_ENTITY
    uint8 body[kAIZRockPileEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityAIZRockPile, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct EntityDebris {
    RSDK_ENTITY
    uint8 body[kDebrisEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityDebris, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectAIZRockPile {
    RSDK_OBJECT
    uint16 aniFrames; // static +0x234: <zone folder>/Platform.bin
    uint16 sfxBreak;  // +0x236: Stage/LedgeBreak3.wav
    uint16 sfxPush;   // +0x238: Stage/Push.wav
};
extern ObjectAIZRockPile *AIZRockPile;

struct ObjectDebris {
    RSDK_OBJECT
};
extern ObjectDebris *Debris;

void AIZRockPile_Register();
void Debris_Register();

// ---------------------------------------------------------------------------------------------------
// Spring: springs up, down, sideways and diagonally, launching the players (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kSpringEntitySize = 0xb8;

struct EntitySpring {
    RSDK_ENTITY
    uint8 body[kSpringEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntitySpring, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectSpring {
    RSDK_OBJECT
    uint16 aniFrames; // static +0x4: 3K_Global/Springs.bin (by the ring style)
    uint16 sfxSpring; // +0x6: Global/Spring3.wav
};
extern ObjectSpring *Spring;

void Spring_Register();

// ---------------------------------------------------------------------------------------------------
// ItemBox: the monitors, solid, broken by an attack into their contents (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kItemBoxEntitySize = 0x138;

struct EntityItemBox {
    RSDK_ENTITY
    uint8 body[kItemBoxEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityItemBox, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectItemBox {
    RSDK_OBJECT
    Hitbox hitboxItemBox; // static +0x4
    Hitbox hitboxHidden;  // +0xc
    int32 brokenFrame;    // +0x14: the next broken box's frame (0..2)
    uint16 aniFrames;     // +0x18: 3K_Global/ItemBox.bin (by the ring style)
    uint16 sfxDestroy;    // +0x1a
    uint16 sfxTeleport;   // +0x1c
    uint16 sfxHyperRing;  // +0x1e
    uint16 sfxPowerDown;  // +0x20
    uint16 sfxRecovery;   // +0x22
};
extern ObjectItemBox *ItemBox;

void ItemBox_Register();
/** ItemBox Create 0x1d1d40 on @p itemBox with the type @p type (the act transfer's restore). */
void ItemBox_Setup(uint8 *itemBox, int32 type);

// ---------------------------------------------------------------------------------------------------
// Shield: the players' shields (blue, bubble, fire, lightning) and the insta-shield, in the slot after the players
// (the original's layout).
// ---------------------------------------------------------------------------------------------------
// Player static +0x1174, the number of players: the shields' entity slots follow them. Stand-in for
// the stage load 0x1e5b90, with the one player of these scenes in slot 0.
constexpr std::uint16_t kPlayerCount = 1;

constexpr std::size_t kShieldEntitySize = 0xc8;

struct EntityShield {
    RSDK_ENTITY
    uint8 body[kShieldEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityShield, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectShield {
    RSDK_OBJECT
    uint16 aniFrames;          // static +0x4: 3K_Global/Shields.bin (by the ring style)
    uint16 sfxBlueShield;      // +0x6
    uint16 sfxBubbleShield;    // +0x8
    uint16 sfxFireShield;      // +0xa
    uint16 sfxLightningShield; // +0xc
    uint16 sfxInstaShield;     // +0xe
    uint16 sfxBubbleBounce;    // +0x10
    uint16 sfxFireDash;        // +0x12
    uint16 sfxLightningJump;   // +0x14
};
extern ObjectShield *Shield;

void Shield_Register();
/** 0x1e3040: the player's shield entity made again for their shield (or a shield there destroyed without one). */
void Shield_Restore(uint8 *player);
/** The shield's animators: 0 at +0x88, 1 at +0xa8 (laid out as the original's). */
inline Animator *Shield_Animator(void *shield, int which)
{
    return reinterpret_cast<Animator *>(static_cast<uint8 *>(shield) + (which ? 0xa8 : 0x88) + 8 - offsetof(Animator, frameID));
}

// ---------------------------------------------------------------------------------------------------
// Explosion: the explosions of broken things and their spawners (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kExplosionEntitySize = 0xd0;

struct EntityExplosion {
    RSDK_ENTITY
    uint8 body[kExplosionEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityExplosion, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectExplosion {
    RSDK_OBJECT
    uint16 aniFrames;       // static +0x4: 3K_Global/Explosions.bin (by the ring style)
    Hitbox hitboxHurt;      // +0x6: animation 2's hitbox 0, for the hurting explosions
    uint16 sfxExplosion;    // +0xe: Stage/Explosion2.wav
    uint16 sfxDestroy;      // +0x10: Global/Destroy.wav
    int32 soundTimer;       // +0x14: the frames since a spawner's last explosion sound
    int32 chainOffsets[14]; // +0x18: the chain's seven offsets (16.16 pairs)
};
static_assert(sizeof(ObjectExplosion) == 0x50, "the static must match the original layout");
extern ObjectExplosion *Explosion;

void Explosion_Register();

// ---------------------------------------------------------------------------------------------------
// InvincibleStars: the stars around an invincible player, in the slot after the players (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kInvincibleStarsEntitySize = 0x138;

struct EntityInvincibleStars {
    RSDK_ENTITY
    uint8 body[kInvincibleStarsEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityInvincibleStars, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectInvincibleStars {
    RSDK_OBJECT
    uint16 aniFrames; // static +0x4: 3K_Global/Invincible.bin (by the ring style)
};
extern ObjectInvincibleStars *InvincibleStars;

void InvincibleStars_Register();

// ---------------------------------------------------------------------------------------------------
// Music: the scene's track and the music stack (slots 40..47) with the music slot 9 (the original's layout; the
// static's fields live in Music.cpp).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kMusicEntitySize = 0xd8;

struct EntityMusic {
    RSDK_ENTITY
    uint8 body[kMusicEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityMusic, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectMusic {
    RSDK_OBJECT
};
extern ObjectMusic *Music;

void Music_Register();
void Music_PlayJingle(int32 track);                  // 0x1d50a0
void Music_PlayTrack(int32 track, bool stop);        // 0x1d5590
void Music_TransitionTrack(int32 track, float speed); // 0x1d4ec0
void Music_FadeOut(float speed);                     // 0x1d4e30
void Music_Stop();                                   // 0x1d6f10: the music's channel stopped
void Music_JingleFadeOut(int32 track, int32 transition); // 0x1d6e70
void Music_ClearStack();                             // 0x1d5820
void Music_RestoreFade(float speed);                 // 0x1d4d00
void Music_SetTrack(int32 track, const char *path, uint32 loop); // 0x1d5d50 (SetMusicTrack)
void Music_RestoreNow();                             // 0x1d54b0: the stage's (or the power up's) music at once

// ---------------------------------------------------------------------------------------------------
// StarPost: the checkpoints (the original's layout; the static's fields live in StarPost.cpp).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kStarPostEntitySize = 0x110;

struct EntityStarPost {
    RSDK_ENTITY
    uint8 body[kStarPostEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityStarPost, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectStarPost {
    RSDK_OBJECT
};
extern ObjectStarPost *StarPost;

void StarPost_Register();
void StarPost_ResetStarPosts(); // 0x1fa650
/** The StarPost static's checkpoint of player 1: position (+0x10, +0x14), direction (+0x30), post slot (+0x34). */
void StarPost_Checkpoint(int32 *x, int32 *y, uint8 *dir, uint16 *id);
/** The StarPost static's stored time: minutes, seconds and centiseconds (+0x3c..+0x3e). */
uint8 *StarPost_StoredTime();
/** The StarPost static's nine stats of player 1 (+0x4c..+0x6f). */
int32 *StarPost_Stats();

// ---------------------------------------------------------------------------------------------------
// HUD: score, time, rings and lives (the original's layout; the static's fields live in HUD.cpp).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kHudEntitySize = 0x340;

struct EntityHUD {
    RSDK_ENTITY
    uint8 body[kHudEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityHUD, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectHUD {
    RSDK_OBJECT
};
extern ObjectHUD *HUD;

void HUD_Register();

// ---------------------------------------------------------------------------------------------------
// TitleCard and FXFade: the act's title card and the screen fade (the original's layouts; the statics' fields live
// in TitleCard.cpp).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kTitleCardEntitySize = 0x150;
constexpr std::size_t kFXFadeEntitySize    = 0xa8;

struct EntityTitleCard {
    RSDK_ENTITY
    uint8 body[kTitleCardEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityTitleCard, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct EntityFXFade {
    RSDK_ENTITY
    uint8 body[kFXFadeEntitySize - 0x5f];
};
static_assert(offsetof(EntityFXFade, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectTitleCard {
    RSDK_OBJECT
};
struct ObjectFXFade {
    RSDK_OBJECT
};
extern ObjectTitleCard *TitleCard;
extern ObjectFXFade *FXFade;

void TitleCard_Register(); // TitleCard and FXFade

// ---------------------------------------------------------------------------------------------------
// Animals and ScoreBonus: the animals a destroyed badnik sets free and its points (the original's layouts; the
// statics' fields live in Animals.cpp).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kAnimalsEntitySize    = 0xb0;
constexpr std::size_t kScoreBonusEntitySize = 0x88;

struct EntityAnimals {
    RSDK_ENTITY
    uint8 body[kAnimalsEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityAnimals, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct EntityScoreBonus {
    RSDK_ENTITY
    uint8 body[kScoreBonusEntitySize - 0x5f];
};
static_assert(offsetof(EntityScoreBonus, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectAnimals {
    RSDK_OBJECT
};
struct ObjectScoreBonus {
    RSDK_OBJECT
};
extern ObjectAnimals *Animals;
extern ObjectScoreBonus *ScoreBonus;

void Animals_Register(); // Animals and ScoreBonus

// ---------------------------------------------------------------------------------------------------
// Cyclone (Rhinobot): AIZ's running badnik (the original's layout; the static's fields live in Cyclone.cpp).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kCycloneEntitySize = 0xe8;

struct EntityCyclone {
    RSDK_ENTITY
    uint8 body[kCycloneEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityCyclone, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectCyclone {
    RSDK_OBJECT
};
extern ObjectCyclone *Cyclone;

void Cyclone_Register();

// ---------------------------------------------------------------------------------------------------
// Tulippon (Bloominator): AIZ's shooting flower and its balls (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kTulipponEntitySize = 0x98;

struct EntityTulippon {
    RSDK_ENTITY
    uint8 body[kTulipponEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityTulippon, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectTulippon {
    RSDK_OBJECT
};
extern ObjectTulippon *Tulippon;

void Tulippon_Register();

// ---------------------------------------------------------------------------------------------------
// Saruder (Monkey Dude): AIZ's climbing, coconut-throwing monkey and its coconuts (the original's layout); its body
// is a Debris that follows it.
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kSaruderEntitySize = 0x160;

struct EntitySaruder {
    RSDK_ENTITY
    uint8 body[kSaruderEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntitySaruder, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectSaruder {
    RSDK_OBJECT
};
extern ObjectSaruder *Saruder;

void Saruder_Register();
/** The Debris state 0x2850f0 a Saruder gives its body: @p debris follows the entity it links to. */
void Saruder_DebrisFollow(uint8 *debris);

// ---------------------------------------------------------------------------------------------------
// Platform: the moving platforms that carry the players (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kPlatformEntitySize = 0x148;

struct EntityPlatform {
    RSDK_ENTITY
    uint8 body[kPlatformEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityPlatform, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectPlatform {
    RSDK_OBJECT
};
extern ObjectPlatform *Platform;

void Platform_Register();

// ---------------------------------------------------------------------------------------------------
// CollapsingPlatform: a ledge of the stage's tiles that breaks into falling pieces under a player, and
// BreakableWall's falling tile pieces (the original's layouts).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kCollapsingPlatformEntitySize = 0x2d8;

struct EntityCollapsingPlatform {
    RSDK_ENTITY
    uint8 body[kCollapsingPlatformEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityCollapsingPlatform, body) == 0x5f - kHeaderShift,
              "the entity header must match the original layout");

struct ObjectCollapsingPlatform {
    RSDK_OBJECT
    Animator animator; // the TicMarks (the original static's +8)
    uint16 aniFrames;  // +0x28
    uint16 sfxBreak;   // +0x2a
};
extern ObjectCollapsingPlatform *CollapsingPlatform;

constexpr std::size_t kBreakableWallEntitySize = 0xd8;

struct EntityBreakableWall {
    RSDK_ENTITY
    uint8 body[kBreakableWallEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityBreakableWall, body) == 0x5f - kHeaderShift,
              "the entity header must match the original layout");

struct ObjectBreakableWall {
    RSDK_OBJECT
    Animator animator;   // the TicMarks (the original static's +8)
    uint16 aniFrames;    // +0x28
    uint16 sfxBreak;     // +0x12c
    uint16 farPlane;     // +0x12e: the "Far Plane" layer
    uint16 scratch;      // +0x130: the "Scratch" layer
    int32 noScore;       // +0x134: in CNZ and AIZ (no combo score, floors break only falling)
    int32 floors;        // +0x138: floors break (outside LBZ)
    int32 kind;          // +0x13c: how the pieces fly (1 AIZ, 2 CNZ and LBZ, 3 MGZ, 4 ICZ)
    int32 zoneSet;       // +0x140: the zone flags are set
};
extern ObjectBreakableWall *BreakableWall;

void CollapsingPlatform_Register();

// ---------------------------------------------------------------------------------------------------
// FXAniTiles: animates a strip of the stage's tiles from the zone's AniTiles animation (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kFXAniTilesEntitySize = 0x98;

struct EntityFXAniTiles {
    RSDK_ENTITY
    uint8 body[kFXAniTilesEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityFXAniTiles, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectFXAniTiles {
    RSDK_OBJECT
    uint16 aniFrames; // the static's +4: the zone's AniTiles animation
};
extern ObjectFXAniTiles *FXAniTiles;

void FXAniTiles_Register();

// ---------------------------------------------------------------------------------------------------
// Water: the water level, the players under water and drowning, and the splashes (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kWaterEntitySize = 0x128;

struct EntityWater {
    RSDK_ENTITY
    uint8 body[kWaterEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityWater, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectWater {
    RSDK_OBJECT
    s3k_water::WaterStatic body; // the reconstructed static (its own class ID and active flag included)
    Animator wakeAnimator;       // the original's +0x4f0
};
extern ObjectWater *Water;

void Water_Register();
/** The water level (Water static +4), or null without the Water class. */
std::int32_t *Water_Level();
/** The level the water level's Create set (Water static +0xc). */
std::int32_t Water_TargetLevel();
// The underwater palette's draw-group hooks (0x1bb320, 0x1b79e0), for a stage setup to register.
void Water_DrawHook_Underwater(void);
void Water_DrawHook_Restore(void);

// ---------------------------------------------------------------------------------------------------
// TitleSeq: the title screen's sequence. Not the original yet: there is no title screen, so the title
// scene goes straight on to Angel Island Act 1.
// ---------------------------------------------------------------------------------------------------
struct EntityTitleSeq {
    RSDK_ENTITY
};

struct ObjectTitleSeq {
    RSDK_OBJECT
};
extern ObjectTitleSeq *TitleSeq;

void TitleSeq_Register();

// ---------------------------------------------------------------------------------------------------
// S3K_AIZFire: the end of Angel Island Act 1 (the players held and looking up, then Act 2 loaded).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kS3K_AIZFireEntitySize = 0xa8;

struct EntityS3K_AIZFire {
    RSDK_ENTITY
    uint8 body[kS3K_AIZFireEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityS3K_AIZFire, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectS3K_AIZFire {
    RSDK_OBJECT
};
extern ObjectS3K_AIZFire *S3K_AIZFire;

void S3K_AIZFire_Register();
/** 0x2b0b10, State_Mini of a piece of jungle the fire throws (a Debris): whether it was destroyed. */
bool S3K_AIZFire_PieceMini(uint8 *debris);

// ---------------------------------------------------------------------------------------------------
// FireBreath: Eggman's flame craft, Angel Island Act 1's miniboss (in the burnt jungle) and the craft that bombs
// the jungle after S3K_AIZFire. Its bombs, flashes, flames and pieces are Debris entities.
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kFireBreathEntitySize = 0x140;

struct EntityFireBreath {
    RSDK_ENTITY
    uint8 body[kFireBreathEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityFireBreath, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectFireBreath {
    RSDK_OBJECT
};
extern ObjectFireBreath *FireBreath;

void FireBreath_Register();

// ---------------------------------------------------------------------------------------------------
// WaterfallPlatform: a ledge in AIZ's waterfalls that comes out of the water and goes back in on a beat of the
// zone's timer, solid while its frame has a hitbox (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kWaterfallPlatformEntitySize = 0xc8;

struct EntityWaterfallPlatform {
    RSDK_ENTITY
    uint8 body[kWaterfallPlatformEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityWaterfallPlatform, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectWaterfallPlatform {
    RSDK_OBJECT
    uint16 aniFrames; // static +0x4: <zone folder>/WaterfallPlatform.bin
    uint16 sfxSplash; // +0x6: Stage/Splash3.wav
};
extern ObjectWaterfallPlatform *WaterfallPlatform;

void WaterfallPlatform_Register();

// ---------------------------------------------------------------------------------------------------
// ZipRope: AIZ's vine that a player in the air grabs and slides down on, then swings round its end or burns and
// falls away (the original's layout).
// ---------------------------------------------------------------------------------------------------
constexpr std::size_t kZipRopeEntitySize = 0x158;

struct EntityZipRope {
    RSDK_ENTITY
    uint8 body[kZipRopeEntitySize - 0x5f]; // the original's +0x5f onwards, at the same offsets
};
static_assert(offsetof(EntityZipRope, body) == 0x5f - kHeaderShift, "the entity header must match the original layout");

struct ObjectZipRope {
    RSDK_OBJECT
    uint16 aniFrames; // static +0x4: <zone folder>/SwingRope.bin
};
extern ObjectZipRope *ZipRope;

void ZipRope_Register();
/** One of FireBreath's Debris states (a bomb's, a flash's or a flame's) on @p debris: whether it is FireBreath's
 * (@p handled) and whether the debris was destroyed. */
bool FireBreath_RunPiece(uint8 *debris, std::uint64_t state, bool *handled);

// ---------------------------------------------------------------------------------------------------
// S3K_AIZSetup: Angel Island's setup; here only the takeover of Act 1's players in the burning jungle (3K_AIZ2).
// ---------------------------------------------------------------------------------------------------
struct EntityS3K_AIZSetup {
    RSDK_ENTITY
};

struct ObjectS3K_AIZSetup {
    RSDK_OBJECT
    int32 initDone;   // static +0x4: the first StaticUpdate ran
    Animator aniTiles; // +0x8: the burnt jungle's animated tiles
    int32 c9c;        // +0xc9c: the jungle's animated tiles burnt (the takeover) or not (the fire's end)
    int32 ca8, cac, cb0, cb4; // +0xca8..+0xcb4 (cb4: a cutscene runs)
};
extern ObjectS3K_AIZSetup *S3K_AIZSetup;

void S3K_AIZSetup_Register();

} // namespace s3k

