// Sonic 3 & Knuckles CollapsingPlatform and BreakableWall's pieces: the engine glue around the reconstructed core
// (tools/sonic3k/collapsing_platform.hpp).
//
// A CollapsingPlatform is a ledge of the stage's tiles: once a player stands on it, its delay counts down, then it
// breaks tile by tile into BreakableWall pieces (data 2) that clear their tile from the layer and fall, the left one
// first (type 0) or the right one (type 1). A respawning platform (AIZ's) puts its tiles back once off screen. The
// platform itself is drawn (its outline and TicMarks) only in debug mode.
//
// Stand-ins: no ScreenWrap (the wrap flag stays clear), no Button or TurretSwitch to link (eventOnly platforms wait),
// the scene's +0x4c34dc 0 (the target layer's own draw group), the Zone's +0x242 and +0x244 the FG Low and FG High
// layers; the collapse types 2 to 9 break without pieces; BreakableWall's wall (data 0) stays inert.
#include "Objects.hpp"

#include <cstring>

#include "EntityLayout.hpp"
#include "collapsing_platform.hpp"

namespace s3k {

ObjectCollapsingPlatform *CollapsingPlatform = nullptr;
ObjectBreakableWall *BreakableWall           = nullptr;

namespace {

namespace cp = s3k_collapsing_platform;

// The generated adapters skip the tiles (+0x9c), the hitbox (+0x29c) and the fall factor (+0x2d0).
void Load(cp::CollapsingEntity &e, const uint8 *raw)
{
    s3k_layout::load(e, raw);
    std::memcpy(e.tiles, raw + 0x9c, sizeof(e.tiles));
    std::memcpy(&e.hitbox, raw + 0x29c, sizeof(e.hitbox));
    std::memcpy(&e.fall_factor, raw + 0x2d0, sizeof(e.fall_factor));
}

void Store(const cp::CollapsingEntity &e, uint8 *raw)
{
    s3k_layout::store(e, raw);
    std::memcpy(raw + 0x9c, e.tiles, sizeof(e.tiles));
    std::memcpy(raw + 0x29c, &e.hitbox, sizeof(e.hitbox));
    std::memcpy(raw + 0x2d0, &e.fall_factor, sizeof(e.fall_factor));
}

cp::CollapsingStatic CStatic()
{
    cp::CollapsingStatic s;
    s.class_id = CollapsingPlatform->classID;
    s.frames   = CollapsingPlatform->aniFrames;
    s.sfx      = CollapsingPlatform->sfxBreak;
    return s;
}

cp::PieceStatic PStatic()
{
    cp::PieceStatic s;
    s.class_id  = BreakableWall->classID;
    s.far_plane = BreakableWall->farPlane;
    return s;
}

cp::CollapsingContext Context()
{
    cp::CollapsingContext c;
    if (Zone) {
        c.zone_25e = Zone->drawGroups[2];
        c.zone_25f = Zone->drawGroups[3];
    }
    c.zone_242     = RSDK.GetTileLayerID("FG Low");
    c.zone_244     = RSDK.GetTileLayerID("FG High");
    c.in_editor    = SceneInfo->inEditor;
    c.has_debug    = Player != nullptr;
    c.debug_flag   = Player ? Player->debugFlag : 0;
    return c;
}

struct PlayerRef {
    uint8 *raw;
    cp::CollapsingPlayer f;
};

/** The engine side of the core, for a platform (self) and the pieces it makes or a piece (self). */
struct Glue {
    uint8 *self                    = nullptr;
    cp::CollapsingEntity *platform = nullptr;
    uint8 *pieceRaw[cp::kMaxTiles] = {};
    cp::PieceEntity pieces[16];
    int npiece = 0;

    void storeSelf()
    {
        if (platform)
            Store(*platform, self);
    }

    std::uint16_t get_tile(std::uint16_t layer, std::int32_t x, std::int32_t y) { return RSDK.GetTile(layer, x, y); }
    void set_tile(std::uint16_t layer, std::int32_t x, std::int32_t y, std::uint16_t t) { RSDK.SetTile(layer, x, y, t); }
    std::uint8_t layer_draw_group(std::uint16_t id)
    {
        TileLayer *l = RSDK.GetTileLayer(id);
        return l ? l->drawGroup[0] : 0;
    }
    bool in_folder(const char *name) { return RSDK.CheckSceneFolder(name); }
    template <class F> void for_each_switch(int, F) {} // no Button or TurretSwitch yet
    void link_switch(cp::CollapsingEntity &, cp::SwitchRef &) {}
    int switch_count(cp::CollapsingEntity &) { return 0; }
    int switch_value(cp::CollapsingEntity &, int) { return 0; }
    bool check_on_screen(cp::CollapsingEntity &)
    {
        storeSelf();
        return RSDK.CheckOnScreen(self, &reinterpret_cast<Entity *>(self)->updateRange);
    }
    template <class F> void for_each_player(F f)
    {
        if (!Player)
            return;
        void *entityPtr = nullptr;
        while (RSDK.GetActiveEntities(Player->classID, &entityPtr)) {
            PlayerRef p{ reinterpret_cast<uint8 *>(entityPtr), {} };
            s3k_layout::load(p.f, p.raw);
            if (!f(p))
                return; // the core has broken the loop
        }
    }
    cp::CollapsingPlayer &fields(PlayerRef &p) { return p.f; }
    int check_platform(PlayerRef &p, cp::CollapsingEntity &, const cp::Hitbox *h)
    {
        Hitbox box = { h->left, h->top, h->right, h->bottom };
        storeSelf();
        return Player_CheckCollisionTouch(p.raw, self, &box) ? 1 : 0;
    }
    void break_loop() { RSDK.BreakForeachLoop(); }
    void play_sfx(std::uint16_t sfx) { RSDK.PlaySfx(sfx, false, 0xff); }
    void destroy(cp::CollapsingEntity &e)
    {
        RSDK.ResetEntity(self, TYPE_BLANK, nullptr);
        Load(e, self); // the blank entity
    }
    cp::PieceEntity &create_piece(cp::CollapsingEntity &, std::int32_t x, std::int32_t y)
    {
        storeSelf();
        const int i = npiece < 16 ? npiece++ : 15;
        pieceRaw[i] = reinterpret_cast<uint8 *>(RSDK.CreateEntity(BreakableWall->classID, reinterpret_cast<void *>(2), x, y));
        s3k_layout::load(pieces[i], pieceRaw[i]);
        return pieces[i];
    }
    void piece_done(cp::PieceEntity &p)
    {
        const int i = static_cast<int>(&p - pieces);
        s3k_layout::store(p, pieceRaw[i]);
        if (i == npiece - 1)
            --npiece;
    }
    void draw_line(int x1, int y1, int x2, int y2, int color, int alpha, int ink, bool screen)
    {
        RSDK.DrawLine(x1, y1, x2, y2, static_cast<uint32>(color), alpha, ink, screen);
    }
    void draw_tic(const cp::CollapsingStatic &, cp::CollapsingEntity &, std::int32_t x, std::int32_t y)
    {
        storeSelf();
        Vector2 pos{ x, y };
        RSDK.DrawSprite(&CollapsingPlatform->animator, &pos, false);
    }
    std::uint16_t load_frames(const char *name) { return RSDK.LoadSpriteAnimation(name, SCOPE_STAGE); }
    void set_tic_animation(std::uint16_t frames) { RSDK.SetSpriteAnimation(frames, 0, &CollapsingPlatform->animator, true, 0); }
    std::uint16_t get_sfx(const char *name) { return RSDK.GetSfx(name); }
    void run_state(cp::CollapsingEntity &e, std::uint64_t cb);

    // A piece as self.
    cp::PieceEntity *piece = nullptr;
    const cp::PieceStatic *ps = nullptr;
    const cp::CollapsingContext *c = nullptr;
    void storePiece()
    {
        if (piece)
            s3k_layout::store(*piece, self);
    }
    int rand(int lo, int hi) { return RSDK.Rand(lo, hi); }
    bool piece_on_screen(cp::PieceEntity &)
    {
        storePiece();
        return RSDK.CheckOnScreen(self, &reinterpret_cast<Entity *>(self)->updateRange);
    }
    void piece_destroy(cp::PieceEntity &p)
    {
        RSDK.ResetEntity(self, TYPE_BLANK, nullptr);
        s3k_layout::load(p, self);
    }
    void draw_tile(cp::PieceEntity &, std::uint16_t tile, const std::int32_t *pos)
    {
        storePiece();
        Vector2 v{ pos ? pos[0] : 0, pos ? pos[1] : 0 };
        RSDK.DrawTile(&tile, 1, 1, pos ? &v : nullptr, nullptr, false);
    }
    void draw_wall_tic(cp::PieceEntity &, std::int32_t x, std::int32_t y)
    {
        Vector2 pos{ x, y };
        RSDK.DrawSprite(&BreakableWall->animator, &pos, false);
    }
    void run_state(cp::PieceEntity &p, std::uint64_t cb)
    {
        switch (cb) {
            case cp::kPieceWait: cp::piece_wait(p, *ps, *c, *this); break;
            case cp::kPieceFall: cp::piece_fall(p, *c, *this); break;
            case cp::kPieceDraw: cp::piece_draw_tile(p, *this); break;
            default: break; // the wall's states, not reconstructed
        }
    }
};

const cp::CollapsingContext *currentContext = nullptr;

void Glue::run_state(cp::CollapsingEntity &e, std::uint64_t cb)
{
    switch (cb) {
        case cp::kStateLeft: cp::collapse(e, *currentContext, *this, false); break;
        case cp::kStateRight: cp::collapse(e, *currentContext, *this, true); break;
        default: break; // types 2 to 9, not reconstructed
    }
}

// ---- CollapsingPlatform ----

void CollapsingPlatform_Update(void)
{
    uint8 *raw = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cp::CollapsingEntity e;
    Load(e, raw);
    const cp::CollapsingContext c = Context();
    currentContext                = &c;
    Glue glue;
    glue.self     = raw;
    glue.platform = &e;
    cp::update(e, CStatic(), c, glue);
    Store(e, raw);
}

void CollapsingPlatform_Draw(void)
{
    uint8 *raw = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cp::CollapsingEntity e;
    Load(e, raw);
    Glue glue;
    glue.self     = raw;
    glue.platform = &e;
    cp::draw(e, CStatic(), glue);
    Store(e, raw);
}

void CollapsingPlatform_Create(void *data)
{
    uint8 *raw = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cp::CollapsingEntity e;
    Load(e, raw);
    const cp::CollapsingContext c = Context();
    Glue glue;
    glue.self     = raw;
    glue.platform = &e;
    cp::create(e, data, CStatic(), c, glue);
    Store(e, raw);
}

void CollapsingPlatform_StageLoad(void)
{
    cp::CollapsingStatic s        = CStatic();
    const cp::CollapsingContext c = Context();
    Glue glue;
    cp::stage_load(s, c, glue);
    CollapsingPlatform->aniFrames = s.frames;
    CollapsingPlatform->sfxBreak  = s.sfx;
}

void CollapsingPlatform_Serialize(void)
{
    // As 0x194420.
    const uint8 id = static_cast<uint8>(CollapsingPlatform->classID);
    RSDK.SetEditableVar(VAR_VECTOR2, "size", id, 0x70);
    RSDK.SetEditableVar(VAR_BOOL, "respawn", id, 0x78);
    RSDK.SetEditableVar(VAR_UINT16, "targetLayer.id", id, 0x7c);
    RSDK.SetEditableVar(VAR_UINT8, "type", id, 0x7e);
    RSDK.SetEditableVar(VAR_INT32, "delay", id, 0x80);
    RSDK.SetEditableVar(VAR_BOOL, "eventOnly", id, 0x84);
    RSDK.SetEditableVar(VAR_BOOL, "mightyOnly", id, 0x88);
    RSDK.SetEditableVar(VAR_INT32, "buttonTag", id, 0x8c);
    RSDK.SetEditableVar(VAR_UINT8, "shift", id, 0x90);
}

void CollapsingPlatform_StaticLoad(void *)
{
    // As 0x192780 (the table it fills is unused here).
    cp::CollapsingStatic s;
    cp::static_load(s);
    CollapsingPlatform->aniFrames = s.frames;
    CollapsingPlatform->sfxBreak  = s.sfx;
}

// ---- BreakableWall (its pieces) ----

void BreakableWall_Update(void)
{
    uint8 *raw = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cp::PieceEntity p;
    s3k_layout::load(p, raw);
    const cp::CollapsingContext c = Context();
    const cp::PieceStatic s       = PStatic();
    Glue glue;
    glue.self  = raw;
    glue.piece = &p;
    glue.ps    = &s;
    glue.c     = &c;
    cp::piece_update(p, glue);
    s3k_layout::store(p, raw);
}

void BreakableWall_Draw(void)
{
    uint8 *raw = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cp::PieceEntity p;
    s3k_layout::load(p, raw);
    const cp::CollapsingContext c = Context();
    const cp::PieceStatic s       = PStatic();
    Glue glue;
    glue.self  = raw;
    glue.piece = &p;
    glue.ps    = &s;
    glue.c     = &c;
    cp::piece_draw(p, c, glue);
    s3k_layout::store(p, raw);
}

void BreakableWall_Create(void *data)
{
    uint8 *raw = reinterpret_cast<uint8 *>(SceneInfo->entity);
    cp::PieceEntity p;
    s3k_layout::load(p, raw);
    const cp::CollapsingContext c = Context();
    Glue glue;
    glue.self  = raw;
    glue.piece = &p;
    glue.c     = &c;
    cp::piece_create(p, static_cast<std::int64_t>(reinterpret_cast<std::intptr_t>(data)), c, glue);
    s3k_layout::store(p, raw);
}

void BreakableWall_StageLoad(void)
{
    // As 0x18c020 (its sound and Scratch layer unused here).
    BreakableWall->aniFrames = RSDK.LoadSpriteAnimation("Global/TicMark.bin", SCOPE_STAGE);
    RSDK.SetSpriteAnimation(BreakableWall->aniFrames, 0, &BreakableWall->animator, true, 0);
    BreakableWall->farPlane = RSDK.GetTileLayerID("Far Plane");
}

void BreakableWall_StaticLoad(void *)
{
    BreakableWall->aniFrames = 0xffff;
    BreakableWall->farPlane  = 0xffff;
}

} // namespace

void CollapsingPlatform_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&CollapsingPlatform), "CollapsingPlatform", sizeof(EntityCollapsingPlatform),
                        sizeof(ObjectCollapsingPlatform), CollapsingPlatform_Update, nullptr, nullptr, CollapsingPlatform_Draw,
                        CollapsingPlatform_Create, CollapsingPlatform_StageLoad, nullptr, nullptr, CollapsingPlatform_Serialize,
                        CollapsingPlatform_StaticLoad);
    RSDK.RegisterObject(reinterpret_cast<void **>(&BreakableWall), "BreakableWall", sizeof(EntityBreakableWall),
                        sizeof(ObjectBreakableWall), BreakableWall_Update, nullptr, nullptr, BreakableWall_Draw, BreakableWall_Create,
                        BreakableWall_StageLoad, nullptr, nullptr, nullptr, BreakableWall_StaticLoad);
}

} // namespace s3k
