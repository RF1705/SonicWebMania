#!/usr/bin/env python3
"""Differential check of item_box.hpp against the ItemBox object of SonicOrigins.exe.

Runs Create 0x1d1d40 (all types, data, the game modes, the leader's characters, the Done state, hidden and falling
boxes, plane filters, in the editor), Update 0x1d46d0 with the states Idle 0x1d4520, Falling 0x1d4320, Break
0x1d41c0 (with the contents 0x1d26c0 of every type), IconFinish 0x1d4480 and Done 0x1d4260 (the respawn), the
players 0x1d3730 (up to three: planes, speeds, characters, attacks, sidekicks, Mighty's pound, the ground, the
gravity turned) and the break 0x1d17e0, and Draw 0x1d2160, in the Unicorn emulator with the original state-slot
setter and runner and the screen check 0x3a8a60. Stubs: the engine calls (the entity loop API +0x18,
BreakForeachLoop +0x28, GetEntity +0x38, GetEntitySlot +0x40, ResetEntity +0x60, CreateEntity +0x70,
AddDrawListRef +0x90, Rand +0x180, DrawSprite +0x2e8, SetSpriteAnimation +0x388, GetHitbox +0x3b0,
ProcessAnimation +0x3c8, TouchCircle +0x418, ObjectTileCollision +0x430, PlaySfx +0x4d0, the achievement +0x608),
the player functions (box 0x1dfe20, badnik touch 0x1dffe0, hammer 0x9d600, rings 0x1e2e20, shield 0x1e3040, life
0x1e2d90, hit 0x1de910, transform 0x1de520, physics 0x1e5670) and the music (0x1d50a0, 0x1d6e70, the Music state
slot); the Platform static is null. Ring style 3 runs without players (its break makes Mania's debris, which the
core leaves out). Every field of the box and four players, the statics and scene values the box changes, the
entities it creates and the order and arguments of all calls are compared with the core. The executable is read
locally and never committed.

    python3 diff_item_box.py /path/to/SonicOrigins.exe [iterations]
"""
import ctypes
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64, UC_PROT_ALL, Uc
from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                               UC_X86_REG_RIP, UC_X86_REG_RSP)

ROOT = Path(__file__).resolve().parent
BASE = 0x140000000
API_PTR, SCENEINFO_PTR, SCREEN_PTR = 0x142e70150, 0x142e70188, 0x142e70190
STATIC_PTRS = {  # pointer -> region name
    0x143db5ce0: 'zone', 0x143db5958: 'player', 0x143db57e8: 'box', 0x143db5a70: 'shield', 0x143db5688: 'hud',
    0x143db5848: 'music', 0x143db5520: 'dust', 0x143db55d0: 'explosion', 0x143db5738: 'stars',
    0x143db56e0: 'trail'}
PLATFORM_PTR, SCENE_PTR = 0x143db4ee8, 0x144000210
CREATE, UPDATE, DRAW = 0x1401d1d40, 0x1401d46d0, 0x1401d2160
HOOKS = {0x1401dfe20: 'box', 0x1401dffe0: 'badnik', 0x14009d600: 'hammer', 0x1401e2e20: 'rings',
         0x1401e3040: 'shield', 0x1401e2d90: 'life', 0x1401de910: 'hit', 0x1401de520: 'transform',
         0x1401e5670: 'physics', 0x1401d50a0: 'jingle', 0x1401d6e70: 'music'}
API, STUBS, DATA, ENT, PLAYERS, CREATED, OTHERS, STACK, RET = (0x310000000, 0x320000000, 0x330000000, 0x340000000,
                                                               0x350000000, 0x360000000, 0x368000000, 0x7ff00000,
                                                               0x370000000)
SCENE, SCREEN = 0x380000000, 0x390000000
MSTUB = STUBS + 0x800
REGION = {name: DATA + 0x1000 + i * 0x2000 for i, name in enumerate(['zone', 'player', 'box', 'shield', 'hud',
                                                                      'music', 'dust', 'explosion', 'stars',
                                                                      'trail'])}
SCENEINFO = DATA
FN = {0x18: 'active', 0x28: 'break', 0x38: 'get', 0x40: 'slot', 0x60: 'reset', 0x70: 'create', 0x90: 'listref',
      0x180: 'rand', 0x2e8: 'draw', 0x388: 'anim', 0x3b0: 'hitbox', 0x3c8: 'process', 0x418: 'circle',
      0x430: 'tile', 0x4d0: 'sfx', 0x608: 'achievement'}
PLAYER_CLASS = 7
PSIZE, ESIZE = 0x3c0, 0x138
ANIMATORS = {0xa8: 0, 0xc8: 1, 0xe8: 2, 0x108: 3}

WRAP = r'''
#include "item_box.hpp"
#include <cstring>
#include <deque>
using namespace s3k_item_box;
typedef long long i64;
static const unsigned long long PLAYERS = 0x350000000ull, CREATED = 0x360000000ull, PSIZE = 0x3c0;

#define FIELD(s, m, off) std::memcpy(dir ? (void*)(b + (off)) : (void*)&(s).m, dir ? (const void*)&(s).m : (const void*)(b + (off)), sizeof((s).m))
static void slot(StateSlot& s, unsigned char* b, int dir) {
    FIELD(s, callback, 0); FIELD(s, timer, 8); FIELD(s, priority, 0xf);
}
static void box_io(ItemBoxEntity& e, unsigned char* b, int dir) {
    FIELD(e, x, 8); FIELD(e, y, 0xc); FIELD(e, platform_x, 0x10); FIELD(e, platform_y, 0x14); FIELD(e, vel_x, 0x18);
    FIELD(e, vel_y, 0x1c); FIELD(e, update_range_x, 0x20); FIELD(e, update_range_y, 0x24); FIELD(e, alpha, 0x2c);
    FIELD(e, interaction, 0x4c); FIELD(e, active, 0x54); FIELD(e, direction, 0x56); FIELD(e, draw_group, 0x57);
    FIELD(e, draw_fx, 0x5b); FIELD(e, ink_effect, 0x5c); FIELD(e, visible, 0x5d); slot(e.state, b + 0x60, dir);
    FIELD(e, type, 0x70); FIELD(e, contents_x, 0x74); FIELD(e, contents_y, 0x78); FIELD(e, move_x, 0x7c);
    FIELD(e, move_y, 0x80); FIELD(e, contents_speed, 0x84); FIELD(e, stored_player, 0x88);
    FIELD(e, sparkle_timer, 0x90); FIELD(e, is_falling, 0x94); FIELD(e, is_contents, 0x98); FIELD(e, hidden, 0x9c);
    FIELD(e, plane_filter, 0xa0); FIELD(e, box_frames, 0xa8); FIELD(e, box_frame, 0xb0); FIELD(e, box_anim, 0xb4);
    FIELD(e, box_count, 0xbe); FIELD(e, contents_frames, 0xc8); FIELD(e, contents_frame, 0xd0);
    FIELD(e, contents_anim, 0xd4); FIELD(e, contents_count, 0xde); FIELD(e, overlay_frames, 0xe8);
    FIELD(e, overlay_frame, 0xf0); FIELD(e, overlay_anim, 0xf4); FIELD(e, sparkle_frames, 0x108);
    FIELD(e, sparkle_frame, 0x110); FIELD(e, sparkle_anim, 0x114); FIELD(e, sparkle_duration, 0x11c);
    FIELD(e, platform, 0x128); FIELD(e, respawn_time, 0x130);
}
static void player_io(ItemPlayer& p, unsigned char* b, int dir) {
    FIELD(p, x, 8); FIELD(p, y, 0xc); FIELD(p, scale_x, 0x10); FIELD(p, scale_y, 0x14); FIELD(p, vel_x, 0x18);
    FIELD(p, vel_y, 0x1c); FIELD(p, field_28, 0x28); FIELD(p, ground_vel, 0x34); FIELD(p, class_id, 0x3e);
    FIELD(p, field_48, 0x48); FIELD(p, interaction, 0x4c); FIELD(p, on_ground, 0x50); FIELD(p, active, 0x54);
    FIELD(p, direction, 0x56); FIELD(p, draw_group, 0x57); FIELD(p, tile_collisions, 0x58);
    FIELD(p, collision_plane, 0x59); FIELD(p, collision_mode, 0x5a); FIELD(p, draw_fx, 0x5b); FIELD(p, visible, 0x5d);
    FIELD(p, hyper_ring, 0xe4); FIELD(p, shield, 0xe8); slot(p.state, b + 0xf0, dir); slot(p.state_100, b + 0x100, dir);
    slot(p.state_110, b + 0x110, dir); FIELD(p, animation, 0x144); FIELD(p, player_id, 0x196);
    FIELD(p, character, 0x1a8); FIELD(p, air_timer, 0x1c0); FIELD(p, invincibility_timer, 0x1c4);
    FIELD(p, speed_shoes_timer, 0x1c8); FIELD(p, super_state, 0x1f4); FIELD(p, sidekick, 0x20c);
    slot(p.state_290, b + 0x290, dir); FIELD(p, field_2a0, 0x2a0); FIELD(p, pound, 0x2c4); FIELD(p, field_308, 0x308);
    FIELD(p, dust, 0x328);
}

struct Eng {
    const i64* par; const i64* res; int nres; const i64* rv; int nrv;
    i64* log; int nlog = 0; int k = 0, kr = 0;
    int n = 0;
    ItemPlayer ps[4];
    ItemPlayer other;
    std::deque<CreatedEntity> created;
    void put(i64 v) { log[nlog++] = v; }
    int idx(const ItemPlayer& p) const { return &p == &other ? 99 : (int)(&p - ps); }
    int next() { return (int)res[k++ % nres]; }
    void set_animation(ItemBoxEntity& e, int which, std::uint16_t frames, std::uint16_t anim, bool force, std::int32_t frame) {
        put(3); put(which); put(frames); put(anim); put(force); put(frame);
        std::uint64_t* f[4] = {&e.box_frames, &e.contents_frames, &e.overlay_frames, &e.sparkle_frames};
        std::uint16_t* a[4] = {&e.box_anim, &e.contents_anim, &e.overlay_anim, &e.sparkle_anim};
        std::int32_t* fr[4] = {&e.box_frame, &e.contents_frame, &e.overlay_frame, &e.sparkle_frame};
        *f[which] = frames;
        *a[which] = anim;
        if (force) *fr[which] = frame;
    }
    void process_animation(ItemBoxEntity& e, int which) {
        std::int32_t* fr[4] = {&e.box_frame, &e.contents_frame, &e.overlay_frame, &e.sparkle_frame};
        put(5); put(which); put(*fr[which]);
        *fr[which] = (std::int32_t)par[63];
        if (which == kContents) e.contents_count = (std::uint16_t)par[64];
    }
    void draw(ItemBoxEntity& e, int which, bool at) { put(10); put(which); put(at); put(0); put(e.draw_fx); put(e.ink_effect); }
    void add_draw_list_ref(std::uint8_t g, std::uint16_t s) { put(11); put(g); put(s); }
    std::int32_t rand(std::int32_t a, std::int32_t b) { put(12); put(a); put(b); return (std::int32_t)rv[kr++ % nrv]; }
    ItemPlayer& get_entity(std::uint16_t s) { put(13); put(s); return s < 4 ? ps[s] : other; }
    void reset_self(ItemBoxEntity&) { put(14); put(50); put(0); put(-1); }
    void reset_entity(std::uint16_t s, std::uint16_t cls, std::uint64_t data) {
        put(13); put(s); put(14); put(s < 4 ? s : 100 + s % 16); put(cls); put((i64)((data - PLAYERS) / PSIZE));
    }
    std::uint16_t entity_slot(const ItemPlayer& p) { put(15); put(idx(p)); return (std::uint16_t)idx(p); }
    std::uint64_t address(const ItemPlayer& p) const { return PLAYERS + idx(p) * PSIZE; }
    ItemPlayer& player_at(std::uint64_t a) { return ps[(a - PLAYERS) / PSIZE]; }
    CreatedEntity& create_entity(std::uint16_t cls, i64 data, std::int32_t x, std::int32_t y) {
        put(16); put(cls); put(data); put(x); put(y);
        CreatedEntity c;
        c.y = y; c.field_44 = 0x44; c.active = 0x11; c.draw_group = 0x33; c.visible = 0x22;
        c.address = CREATED + created.size() * 0x100;
        created.push_back(c);
        return created.back();
    }
    void play_sfx(std::uint16_t s) { put(4); put(s); }
    int tile_collision(ItemBoxEntity& e, std::uint8_t layers, std::uint8_t mode, std::uint8_t plane, std::int32_t xo, std::int32_t yo) {
        put(19); put(layers); put(mode); put(plane); put(xo); put(yo); put(1);
        e.y = (std::int32_t)((std::uint32_t)e.y + (std::uint32_t)(yo >> 4));
        return next() % 3;
    }
    template <class F> void for_each_player(F f) {
        for (int i = 0; i < n; ++i)
            if (!f(ps[i])) { put(17); return; }
    }
    bool touch_circle(ItemPlayer& p, std::int32_t r1, ItemBoxEntity&, std::int32_t r2) {
        put(18); put(idx(p)); put(r1); put(r2); return next() & 1;
    }
    void hb(const Hitbox& h) { put(h.left); put(h.top); put(h.right); put(h.bottom); }
    bool hammer_hits(ItemBoxEntity&, const Hitbox& h) { put(40); hb(h); return next() & 1; }
    int badnik_touch(ItemPlayer& p, ItemBoxEntity&, const Hitbox& h) { put(41); put(idx(p)); hb(h); return next() % 3; }
    int check_box(ItemPlayer& p, ItemBoxEntity& e, const Hitbox& h) {
        put(42); put(idx(p)); put(e.x); put(e.y); hb(h);
        const int v = next();
        p.x = (std::int32_t)((std::uint32_t)p.x + 0x30303u);
        p.y = (std::int32_t)((std::uint32_t)p.y + 0x20202u);
        p.vel_y = (std::int32_t)((std::uint32_t)p.vel_y + (std::uint32_t)(v * 0x111));
        if (v == 3) p.on_ground ^= 1;
        return v % 5;
    }
    Hitbox player_hitbox(ItemPlayer& p) {
        put(20); put(idx(p)); put(0);
        const i64* q = par + 66 + idx(p) * 4;
        return Hitbox{(std::int16_t)q[0], (std::int16_t)q[1], (std::int16_t)q[2], (std::int16_t)q[3]};
    }
    void give_rings(ItemPlayer& p, std::int32_t a, bool s) { put(30); put(idx(p)); put(a); put(s); }
    void apply_shield(ItemPlayer& p) { put(31); put(idx(p)); put(p.shield); }
    void give_life(ItemPlayer& p) { put(32); put(idx(p)); }
    void check_hit(ItemPlayer& p, ItemBoxEntity&) { put(33); put(idx(p)); put(50); }
    void transform(ItemPlayer& p) { put(34); put(idx(p)); put(0); put(2); }
    void update_physics(ItemPlayer& p) { put(35); put(idx(p)); }
    void jingle(std::int32_t v) { put(36); put(v); }
    void music(std::int32_t a, std::int32_t b) { put(37); put(a); put(b); }
    void run_music_state(std::uint64_t) { put(38); }
    void achievement(std::int32_t id, std::int32_t a, std::int32_t b, std::int32_t c) { put(21); put(id); put(a); put(b); put(c); }
};

static Hitbox hbx(const i64* q) { return Hitbox{(std::int16_t)q[0], (std::int16_t)q[1], (std::int16_t)q[2], (std::int16_t)q[3]}; }

extern "C" int run(int mode, unsigned char* eb, unsigned char* pb, const i64* par, const i64* res, int nres,
                   const i64* rv, int nrv, i64* log, i64* out) {
    Eng g{par, res, nres, rv, nrv, log};
    g.n = (int)par[65];
    for (int i = 0; i < 4; ++i) player_io(g.ps[i], pb + i * 0x3c0, 0);
    ItemBoxEntity e; box_io(e, eb, 0);
    ItemBoxContext c;
    c.in_editor = par[0] == 1; c.draw_group_low = (std::uint8_t)par[1]; c.draw_group_high = (std::uint8_t)par[2];
    c.draw_group_players = (std::uint8_t)par[3]; c.current_draw_group = (std::uint8_t)par[4];
    c.entity_slot = (std::uint16_t)par[5]; c.minutes = (std::uint8_t)par[6]; c.seconds = (std::uint8_t)par[7];
    c.screen_x = (std::int32_t)par[8]; c.screen_y = (std::int32_t)par[9]; c.screen_center_y = (std::int32_t)par[10];
    c.screen_w = (std::int32_t)par[11]; c.screen_h = (std::int32_t)par[12]; c.collision_layers = (std::uint8_t)par[13];
    c.zone_timer = (std::uint8_t)par[14]; c.game_mode = (std::int32_t)par[15]; c.ring_style = (std::int32_t)par[16];
    c.floor_mode = (std::uint8_t)par[17]; c.options = (std::int32_t)par[18]; c.characters = (std::int32_t)par[19];
    c.swap_queue = (std::int32_t)par[20]; c.no_lives = (std::int32_t)par[21]; c.music_mode = (std::int32_t)par[22];
    c.trail_mode = (std::int32_t)par[23]; c.respawn_mode = (std::int32_t)par[24]; c.respawn_flags = (std::int32_t)par[25];
    c.box_hitbox = hbx(par + 26); c.hidden_hitbox = hbx(par + 30); c.broken_counter = (std::int32_t)par[34];
    c.frames = (std::uint16_t)par[35]; c.sfx_destroy = (std::uint16_t)par[36]; c.sfx_teleport = (std::uint16_t)par[37];
    c.sfx_hyper_ring = (std::uint16_t)par[38]; c.sfx_power_down = (std::uint16_t)par[39];
    c.sfx_recovery = (std::uint16_t)par[40]; c.sfx_blue = (std::uint16_t)par[41]; c.sfx_bubble = (std::uint16_t)par[42];
    c.sfx_fire = (std::uint16_t)par[43]; c.sfx_lightning = (std::uint16_t)par[44];
    c.sfx_swap_fail = (std::uint16_t)par[45]; c.player_class = (std::uint16_t)par[46];
    c.explosion_class = (std::uint16_t)par[47]; c.dust_class = (std::uint16_t)par[48];
    c.stars_class = (std::uint16_t)par[49]; c.trail_class = (std::uint16_t)par[50];
    c.player_count = (std::uint16_t)par[51]; c.player_field_1170 = (std::uint16_t)par[52];
    c.player_1218 = (std::int32_t)par[53]; c.hud_24 = (std::int32_t)par[54];
    for (int i = 0; i < 4; ++i) c.hud_28[i] = (std::int32_t)par[55 + i];
    c.music_slot.callback = par[59] ? 1 : 0; c.music_slot.timer = (std::int32_t)par[60];
    c.achievements = par[61] != 0;
    if (mode == 0) create(e, (std::uint64_t)par[62], c, g);
    else if (mode == 1) update(e, c, g);
    else draw(e, c, g);
    for (const CreatedEntity& x : g.created) {
        g.put(90); g.put(x.y); g.put(x.field_44); g.put(x.active); g.put(x.draw_group); g.put(x.visible);
    }
    box_io(e, eb, 1);
    for (int i = 0; i < 4; ++i) player_io(g.ps[i], pb + i * 0x3c0, 1);
    i64 o[] = {c.characters, c.swap_queue, c.player_1218, c.hud_24, c.hud_28[0], c.hud_28[1], c.hud_28[2], c.hud_28[3],
               c.music_slot.timer, c.broken_counter, c.box_hitbox.left, c.box_hitbox.top, c.box_hitbox.right,
               c.box_hitbox.bottom, c.hidden_hitbox.left, c.hidden_hitbox.top, c.hidden_hitbox.right,
               c.hidden_hitbox.bottom};
    std::memcpy(out, o, sizeof(o));
    return g.nlog;
}
'''
NOUT = 18


def load(mu, exe):
    data = Path(exe).read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    count, opt = struct.unpack_from('<H', data, pe + 6)[0], struct.unpack_from('<H', data, pe + 20)[0]
    for i in range(count):
        o = pe + 24 + opt + 40 * i
        vsize, va, rsize, raw = struct.unpack_from('<IIII', data, o + 8)
        mu.mem_map(BASE + va, (max(vsize, rsize) + 0xfff) & ~0xfff, UC_PROT_ALL)
        mu.mem_write(BASE + va, data[raw:raw + min(rsize, vsize)])


def s32(v):
    v &= 0xffffffff
    return v - (1 << 32) if v >> 31 else v


def s64(v):
    v &= 0xffffffffffffffff
    return v - (1 << 64) if v >> 63 else v


PLAYER_SLOTS = (0xf0, 0x100, 0x110, 0x290)


def to_abs(buf, off):
    v = struct.unpack_from('<Q', buf, off)[0]
    if v:
        struct.pack_into('<Q', buf, off, v + BASE)


def to_rva(buf, off):
    v = struct.unpack_from('<Q', buf, off)[0]
    if BASE <= v < BASE + 0x10000000:
        struct.pack_into('<Q', buf, off, v - BASE)


class Original:
    def __init__(self, exe):
        self.mu = mu = Uc(UC_ARCH_X86, UC_MODE_64)
        load(mu, exe)
        for va, size in ((API, 0x1000), (STUBS, 0x1000), (DATA, 0x20000), (ENT, 0x1000), (PLAYERS, 0x1000),
                         (CREATED, 0x2000), (OTHERS, 0x10000), (RET, 0x1000)):
            mu.mem_map(va, size, UC_PROT_ALL)
        mu.mem_map(STACK - 0x10000, 0x20000, UC_PROT_ALL)
        mu.mem_map(SCENE, 0x4c4000, UC_PROT_ALL)
        mu.mem_map(SCREEN, 0x97000, UC_PROT_ALL)
        mu.mem_write(SCENE_PTR, struct.pack('<Q', SCENE))
        mu.mem_write(SCREEN_PTR, struct.pack('<Q', SCREEN))
        mu.mem_write(API_PTR, struct.pack('<Q', API))
        mu.mem_write(SCENEINFO_PTR, struct.pack('<Q', SCENEINFO))
        mu.mem_write(PLATFORM_PTR, struct.pack('<Q', 0))
        for ptr, name in STATIC_PTRS.items():
            mu.mem_write(ptr, struct.pack('<Q', REGION[name]))
        for off in FN:
            mu.mem_write(API + off, struct.pack('<Q', STUBS + off))
            mu.mem_write(STUBS + off, b'\xc3')
        mu.mem_write(MSTUB, b'\xc3')
        mu.mem_write(RET, b'\xf4')
        mu.hook_add(UC_HOOK_CODE, self.stub, begin=STUBS, end=STUBS + 0xfff)
        for a in HOOKS:
            mu.hook_add(UC_HOOK_CODE, self.hooked, begin=a, end=a)

    def ret(self, value=None):
        mu = self.mu
        rsp = mu.reg_read(UC_X86_REG_RSP)
        mu.reg_write(UC_X86_REG_RIP, struct.unpack('<Q', mu.mem_read(rsp, 8))[0])
        mu.reg_write(UC_X86_REG_RSP, rsp + 8)
        if value is not None:
            mu.reg_write(UC_X86_REG_RAX, value & 0xffffffffffffffff)

    def rd(self, a, fmt):
        return struct.unpack('<' + fmt, self.mu.mem_read(a, struct.calcsize(fmt)))[0]

    def wr(self, a, fmt, v):
        self.mu.mem_write(a, struct.pack('<' + fmt, v))

    def arg(self, i):
        return self.rd(self.mu.reg_read(UC_X86_REG_RSP) + 8 * (i + 1), 'q')

    def pidx(self, p):
        assert PLAYERS <= p < PLAYERS + 4 * PSIZE and (p - PLAYERS) % PSIZE == 0, hex(p)
        return (p - PLAYERS) // PSIZE

    def enc(self, p):
        if p == 0:
            return -1
        if p == ENT:
            return 50
        if PLAYERS <= p < PLAYERS + 4 * PSIZE:
            return self.pidx(p)
        if OTHERS <= p < OTHERS + 0x10000:
            return 100 + (p - OTHERS) // 0x400
        raise AssertionError(hex(p))

    def next(self):
        v = self.res[self.k % len(self.res)]
        self.k += 1
        return v

    def hb(self, a):
        return list(struct.unpack('<hhhh', self.mu.mem_read(a, 8)))

    def hooked(self, mu, address, size, user):
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8 = mu.reg_read(UC_X86_REG_R8)
        name = HOOKS[address]
        log = self.log
        if name == 'box':
            assert rdx == ENT
            i = self.pidx(rcx)
            log += [42, i, self.rd(ENT + 8, 'i'), self.rd(ENT + 0xc, 'i')] + self.hb(r8)
            v = self.next()
            self.wr(rcx + 8, 'I', (self.rd(rcx + 8, 'I') + 0x30303) & 0xffffffff)
            self.wr(rcx + 0xc, 'I', (self.rd(rcx + 0xc, 'I') + 0x20202) & 0xffffffff)
            self.wr(rcx + 0x1c, 'I', (self.rd(rcx + 0x1c, 'I') + v * 0x111) & 0xffffffff)
            if v == 3:
                self.wr(rcx + 0x50, 'i', self.rd(rcx + 0x50, 'i') ^ 1)
            self.ret(v % 5)
        elif name == 'badnik':
            assert rdx == ENT
            log += [41, self.pidx(rcx)] + self.hb(r8)
            self.ret(self.next() % 3)
        elif name == 'hammer':
            assert rcx == ENT and r8 == 0
            log += [40] + self.hb(rdx)
            self.ret(self.next() & 1)
        elif name == 'rings':
            log += [30, self.pidx(rcx), s32(rdx), r8 & 0xff]
            self.ret()
        elif name == 'shield':
            log += [31, self.pidx(rcx), self.rd(rcx + 0xe8, 'b')]
            self.ret()
        elif name == 'life':
            log += [32, self.pidx(rcx)]
            self.ret()
        elif name == 'hit':
            log += [33, self.pidx(rcx), self.enc(rdx)]
            self.ret()
        elif name == 'transform':
            log += [34, self.pidx(rcx), rdx & 0xff, r8 & 0xff]
            self.ret()
        elif name == 'physics':
            log += [35, self.pidx(rcx)]
            self.ret()
        elif name == 'jingle':
            log += [36, s32(rcx)]
            self.ret()
        elif name == 'music':
            log += [37, s32(rcx), s32(rdx)]
            self.ret()

    def stub(self, mu, address, size, user):
        if address == MSTUB:
            self.log.append(38)
            self.ret()
            return
        name = FN[address - STUBS]
        rcx, rdx = mu.reg_read(UC_X86_REG_RCX), mu.reg_read(UC_X86_REG_RDX)
        r8, r9 = mu.reg_read(UC_X86_REG_R8), mu.reg_read(UC_X86_REG_R9)
        par, log = self.par, self.log
        value = None
        if name == 'active':
            assert rcx & 0xffff == PLAYER_CLASS
            cur = self.rd(rdx, 'Q')
            lst = [PLAYERS + i * PSIZE for i in range(par[65])]
            nxt = lst[0] if cur == 0 and lst else (lst[lst.index(cur) + 1] if cur in lst and lst.index(cur) + 1 < len(lst) else 0)
            self.wr(rdx, 'Q', nxt)
            value = 1 if nxt else 0
        elif name == 'break':
            log.append(17)
        elif name == 'get':
            s = rcx & 0xffff
            log += [13, s]
            value = PLAYERS + s * PSIZE if s < 4 else OTHERS + (s % 16) * 0x400
        elif name == 'slot':
            i = self.pidx(rcx)
            log += [15, i]
            value = i
        elif name == 'reset':
            log += [14, self.enc(rcx), rdx & 0xffff, self.enc(r8)]
        elif name == 'create':
            a = CREATED + len(self.created) * 0x100
            self.created.append(a)
            log += [16, rcx & 0xffff, s64(rdx), s32(r8), s32(r9)]
            self.wr(a + 8, 'I', r8 & 0xffffffff)
            self.wr(a + 0xc, 'I', r9 & 0xffffffff)
            self.wr(a + 0x44, 'i', 0x44)
            self.wr(a + 0x54, 'B', 0x11)
            self.wr(a + 0x57, 'B', 0x33)
            self.wr(a + 0x5d, 'B', 0x22)
            value = a
        elif name == 'listref':
            log += [11, rcx & 0xff, rdx & 0xffff]
        elif name == 'rand':
            log += [12, s32(rcx), s32(rdx)]
            value = self.rv[self.kr % len(self.rv)]
            self.kr += 1
        elif name == 'draw':
            which = ANIMATORS[rcx - ENT]
            at = {0: 0, ENT + 0x74: 1}[rdx]
            log += [10, which, at, r8 & 0xff, self.rd(ENT + 0x5b, 'B'), self.rd(ENT + 0x5c, 'B')]
        elif name == 'anim':
            off = r8 - ENT
            which = ANIMATORS[off]
            frame = s32(self.arg(4))
            force = r9 & 0xff
            log += [3, which, rcx & 0xffff, rdx & 0xffff, force, frame]
            self.wr(r8, 'Q', rcx & 0xffff)
            self.wr(r8 + 0xc, 'H', rdx & 0xffff)
            if force:
                self.wr(r8 + 8, 'i', frame)
        elif name == 'hitbox':
            i = self.pidx(rcx - 0x138)
            log += [20, i, rdx & 0xff]
            value = DATA + 0x18000 + i * 8
        elif name == 'process':
            which = ANIMATORS[rcx - ENT]
            log += [5, which, self.rd(rcx + 8, 'i')]
            self.wr(rcx + 8, 'i', par[63])
            if which == 1:
                self.wr(rcx + 0x16, 'H', par[64] & 0xffff)
        elif name == 'circle':
            assert r8 == ENT
            log += [18, self.pidx(rcx), s32(rdx), s32(r9)]
            value = self.next() & 1
        elif name == 'tile':
            assert rcx == ENT
            yo = s32(self.arg(5))
            log += [19, rdx & 0xff, r8 & 0xff, r9 & 0xff, s32(self.arg(4)), yo, self.arg(6) & 0xff]
            self.wr(ENT + 0xc, 'I', (self.rd(ENT + 0xc, 'I') + (yo >> 4)) & 0xffffffff)
            value = self.next() % 3
        elif name == 'sfx':
            assert rdx & 0xffffffff == 0 and r8 & 0xff == 0xff
            log += [4, rcx & 0xffff]
        elif name == 'achievement':
            log += [21, s32(rcx), s32(rdx), s32(r8), s32(r9)]
        self.ret(value)

    def run(self, mode, eb, pb, par, res, rv):
        mu = self.mu
        self.par, self.res, self.rv, self.log, self.k, self.kr, self.created = par, res, rv, [], 0, 0, []
        eb = bytearray(eb)
        to_abs(eb, 0x60)
        mu.mem_write(ENT, bytes(eb))
        pb = bytearray(pb)
        for i in range(4):
            for o in PLAYER_SLOTS:
                to_abs(pb, i * PSIZE + o)
        mu.mem_write(PLAYERS, bytes(pb))
        mu.mem_write(CREATED, bytes(0x2000))
        si = SCENEINFO
        self.wr(si + 0x1c, 'i', par[4])
        self.wr(si + 0x26, 'H', par[5])
        self.wr(si + 0x2c, 'i', par[0])
        self.wr(si + 0x45, 'B', par[7])
        self.wr(si + 0x46, 'B', par[6])
        for off, v in ((0x96000, 8), (0x96004, 9), (0x9600c, 10), (0x96024, 11), (0x96028, 12)):
            self.wr(SCREEN + off, 'i', par[v])
        z = REGION['zone']
        self.wr(z + 0x14c, 'B', par[14])
        self.wr(z + 0x240, 'B', par[13])
        self.wr(z + 0x25e, 'B', par[1])
        self.wr(z + 0x25f, 'B', par[2])
        self.wr(z + 0x261, 'B', par[3])
        for off, v, fmt in ((0, 15, 'i'), (0x4c3404, 16, 'i'), (0x4c34ac, 17, 'B'), (0x4c33f0, 18, 'i'),
                            (0x4c33e8, 19, 'i'), (0x4c33e4, 20, 'i'), (0x4c34d4, 21, 'i'), (0x4c3408, 22, 'i'),
                            (0x4c3400, 23, 'i'), (0x4c3510, 24, 'i'), (0x4c3538, 25, 'i')):
            self.wr(SCENE + off, fmt, par[v] if fmt == 'B' else s32(par[v]))
        b = REGION['box']
        mu.mem_write(b + 4, struct.pack('<8h', *par[26:34]))
        self.wr(b + 0x14, 'i', par[34])
        mu.mem_write(b + 0x18, struct.pack('<6H', *par[35:41]))
        mu.mem_write(REGION['shield'] + 6, struct.pack('<4H', *par[41:45]))
        p = REGION['player']
        self.wr(p, 'H', PLAYER_CLASS)
        self.wr(p + 0x127e, 'H', par[45])
        self.wr(p + 0x1170, 'H', par[52])
        self.wr(p + 0x1174, 'H', par[51])
        self.wr(p + 0x1218, 'i', par[53])
        # the Player class id the item box writes (static +0) differs from the iterated one only in the core's view
        assert par[46] == PLAYER_CLASS
        for name, v in (('explosion', 47), ('dust', 48), ('stars', 49), ('trail', 50)):
            self.wr(REGION[name], 'H', par[v])
        h = REGION['hud']
        self.wr(h + 0x24, 'i', par[54])
        mu.mem_write(h + 0x28, struct.pack('<4i', *par[55:59]))
        m = REGION['music'] + 0x278
        self.wr(m, 'Q', MSTUB if par[59] else 0)
        self.wr(m + 8, 'i', par[60])
        self.wr(API + 0x608, 'Q', STUBS + 0x608 if par[61] else 0)
        mu.mem_write(DATA + 0x18000, struct.pack('<16h', *par[66:82]))
        self.wr(STACK, 'Q', RET)
        mu.reg_write(UC_X86_REG_RSP, STACK)
        mu.reg_write(UC_X86_REG_RCX, ENT)
        mu.reg_write(UC_X86_REG_RDX, par[62] & 0xffffffffffffffff)
        mu.emu_start((CREATE, UPDATE, DRAW)[mode], RET, count=2000000)
        assert mu.reg_read(UC_X86_REG_RIP) == RET
        for a in self.created:
            self.log += [90, self.rd(a + 0xc, 'i'), self.rd(a + 0x44, 'i'), self.rd(a + 0x54, 'B'),
                         self.rd(a + 0x57, 'B'), self.rd(a + 0x5d, 'B')]
        eb = bytearray(mu.mem_read(ENT, ESIZE))
        to_rva(eb, 0x60)
        pb = bytearray(mu.mem_read(PLAYERS, 4 * PSIZE))
        for i in range(4):
            for o in PLAYER_SLOTS:
                to_rva(pb, i * PSIZE + o)
        out = [self.rd(SCENE + 0x4c33e8, 'i'), self.rd(SCENE + 0x4c33e4, 'i'), self.rd(p + 0x1218, 'i'),
               self.rd(h + 0x24, 'i')] + list(struct.unpack('<4i', mu.mem_read(h + 0x28, 16))) + \
              [self.rd(m + 8, 'i'), self.rd(b + 0x14, 'i')] + list(struct.unpack('<8h', mu.mem_read(b + 4, 16)))
        return eb, pb, self.log, out


def rnd32(r):
    return r.choice([r.randint(-0x80000000, 0x7fffffff), r.randint(-0x80000, 0x80000), 0])


BOX_STATES = [0x1d4520, 0x1d4320, 0x1d41c0, 0x1d4480, 0x1d4260]
PLAYER_STATES = [0, 0x1e63a0, 0x1e6c50, 0x1eaba0, 0x1e7ac0, 0x1e7f80]


def scenario(r, mode):
    eb = bytearray(ESIZE)
    n = r.choice([0, 1, 1, 1, 2, 3]) if mode == 1 else 0
    for off, fmt, v in ((8, 'i', rnd32(r)), (0xc, 'i', rnd32(r)), (0x10, 'i', rnd32(r)), (0x14, 'i', rnd32(r)),
                        (0x18, 'i', r.choice([0, 0, 0x10000, rnd32(r)])),
                        (0x1c, 'i', r.choice([0, 0, 0x10000, -0x10000, 1, -1, rnd32(r)])),
                        (0x2c, 'i', r.randint(0, 0x100)), (0x4c, 'i', r.choice([1, 1, 1, 0])),
                        (0x54, 'B', r.randint(0, 5)), (0x56, 'B', r.choice([0, 0, 0, 1, 2, 3])),
                        (0x57, 'B', r.randint(0, 15)), (0x5b, 'B', r.randint(0, 5)), (0x5c, 'B', r.randint(0, 5)),
                        (0x5d, 'B', r.randint(0, 1)),
                        (0x70, 'i', r.choice(list(range(-1, 21)) + [0xd, 0xd, 0x12, 0x12, rnd32(r)])),
                        (0x74, 'i', rnd32(r)), (0x78, 'i', rnd32(r)), (0x7c, 'i', rnd32(r)), (0x80, 'i', rnd32(r)),
                        (0x84, 'i', r.choice([-0x30000, -0x1800, -0x1801, -0x1000, 0, -1, 5, rnd32(r)])),
                        (0x90, 'i', r.choice([0, 0, 1, 3])), (0x94, 'i', r.choice([0, 0, 1, 2])),
                        (0x98, 'i', r.choice([0, 0, 1, 2])), (0x9c, 'i', r.choice([0, 0, 0, 1, 2])),
                        (0xa0, 'i', r.choice([0, 0, 1, 2, 3, 4, -1, 5])), (0xb0, 'i', r.randint(-1, 3)),
                        (0xb4, 'H', r.choice([0, 1, 1, 2])), (0xbe, 'H', r.randint(0, 4)),
                        (0xd0, 'i', r.choice(list(range(-1, 9)) + [rnd32(r)])),
                        (0xd4, 'H', r.choice([0, 2, 5, 6, 7, 8, 9, 2, 7])), (0xde, 'H', r.randint(0, 6)),
                        (0xf0, 'i', r.randint(-1, 3)), (0xf4, 'H', r.randint(0, 4)), (0x110, 'i', r.choice([0, 0, 1, 2])),
                        (0x114, 'H', r.randint(0, 4)), (0x11c, 'H', r.randint(0, 0xffff)),
                        (0x128, 'Q', r.choice([0, 0, 0x12345678])),
                        (0x130, 'i', r.choice([0, 100, 119, 120, 1000, rnd32(r)]))):
        struct.pack_into('<' + fmt, eb, off, v)
    struct.pack_into('<Q', eb, 0x88, PLAYERS + r.randint(0, 3) * PSIZE if r.random() < 0.95 else 0)
    if mode == 0:
        struct.pack_into('<Q', eb, 0x60, r.choice([0, 0, 0x1d4260, 0x1d4520]))
    else:
        st = r.choice(BOX_STATES + [0])
        struct.pack_into('<Q', eb, 0x60, st)
        struct.pack_into('<i', eb, 0x68, r.choice([0, 0, 1, 5]))
        eb[0x6f] = r.choice([0, 0, 1])
        if st == 0x1d41c0 and struct.unpack_from('<Q', eb, 0x88)[0] == 0:
            struct.pack_into('<Q', eb, 0x88, PLAYERS)
        if st in (0x1d4520, 0x1d4320) and r.random() < 0.25:   # a random box broken
            struct.pack_into('<i', eb, 0x70, 0xd)
        if st == 0x1d41c0 and r.random() < 0.4:   # the character swap box of mode 1
            struct.pack_into('<i', eb, 0x70, 0x12)
            struct.pack_into('<H', eb, 0xd4, r.choice([7, 7, 2]))
            struct.pack_into('<i', eb, 0x84, 0)
    ey = struct.unpack_from('<i', eb, 0xc)[0]
    pb = bytearray(4 * PSIZE)
    for i in range(4):
        o = i * PSIZE
        for off, fmt, v in ((8, 'i', r.choice([struct.unpack_from('<i', eb, 8)[0] + r.choice([-1, 0, 1]), rnd32(r)])),
                            (0xc, 'i', s32(ey + r.choice([-0x900000, -0x800001, -0x800000, -0x7fffff, 0x7fffff,
                                                          0x800000, 0x800001, 0x900000, 0])) if r.random() < 0.7 else rnd32(r)),
                            (0x10, 'i', rnd32(r)), (0x14, 'i', rnd32(r)),
                            (0x18, 'i', r.choice([0, 0, 1, -1, 0x40000, -0x40000, rnd32(r)])),
                            (0x1c, 'i', r.choice([0, 0, 1, -1, 0x40000, -0x40000, rnd32(r)])),
                            (0x28, 'i', rnd32(r)), (0x34, 'i', rnd32(r)),
                            (0x3e, 'H', r.choice([0, 0, PLAYER_CLASS, 3])), (0x48, 'i', rnd32(r)), (0x4c, 'i', rnd32(r)),
                            (0x50, 'i', r.choice([0, 1, 1, 2])), (0x54, 'B', r.randint(0, 4)), (0x57, 'B', r.randint(0, 9)),
                            (0x58, 'B', r.randint(0, 9)), (0x59, 'B', r.choice([0, 0, 1, 2])), (0x5a, 'B', r.randint(0, 3)),
                            (0x5b, 'B', r.randint(0, 7)), (0x5d, 'B', r.randint(0, 1)), (0xe4, 'i', r.randint(0, 1)),
                            (0xe8, 'b', r.choice([0, 1, 2, 3, 4, -1])),
                            (0x144, 'H', r.choice([0xf, 0xf, 0x46, 0x47, 0x4a, 0x37, 0, 5, r.randint(0, 0x60)])),
                            (0x196, 'H', r.randint(0, 3)), (0x1a8, 'i', r.choice([1, 1, 2, 4, 8, 0x10, 0x10, 0x20, 3, 0])),
                            (0x1c0, 'i', rnd32(r)), (0x1c4, 'i', rnd32(r)), (0x1c8, 'i', rnd32(r)),
                            (0x1f4, 'i', r.choice([0, 0, 1])), (0x20c, 'i', r.choice([0, 0, 0, 1, 2])),
                            (0x2a0, 'B', r.randint(0, 3)), (0x2c4, 'i', r.choice([0, 0, 1, 2, 3])),
                            (0x308, 'i', rnd32(r)), (0x328, 'Q', r.choice([0, 0x1234]))):
            struct.pack_into('<' + fmt, pb, o + off, v)
        struct.pack_into('<Q', pb, o + 0xf0, r.choice(PLAYER_STATES))
        for so in PLAYER_SLOTS:
            if so != 0xf0:
                struct.pack_into('<Q', pb, o + so, r.choice([0, 0x1e63a0]))
            struct.pack_into('<i', pb, o + so + 8, r.randint(0, 3))
            pb[o + so + 0xf] = r.choice([0, 0, 1])
    style = r.choice([4, 4, 4, 5, 6, 0, 1, 2] + ([3, 3] if n == 0 else []))
    wide = style in (4, 5, 6)
    box = r.choice([[-12, -16, 12, 16], [-13, -16, 13, 16], [-15, -16, 15, 16], [r.randint(-30, 30) for _ in range(4)]])
    hid = r.choice([[-12, -24, 12, 16], [-13, -24, 13, 16]])
    mode_g = r.choice([0, 0, 0, 1, 1, 2, 3])
    if struct.unpack_from('<i', eb, 0x70)[0] in (0x12, 0xc) and r.random() < 0.6:   # the swaps of mode 1
        mode_g = 1
    opts = r.choice([0, 0, 0x80, 0x100, 0x180, 0x800, r.randint(0, 0xffff)])
    chars = r.choice([0, 0x1f, 0x2f, 0xef, r.randint(0, 0x1f), 1 << r.randint(0, 4), r.randint(0, 0x1e)])
    queue = r.choice([0, 0, 1, 0x102, 0x10203, 0x30000, 0x80, r.randint(0, 0xffffff), -0x100])
    par = [r.choice([0, 0, 0, 1, 2]) if mode == 0 else 0, r.randint(0, 15), r.randint(0, 15), r.randint(0, 15),
           r.randint(0, 15), r.randint(0, 0x800), r.randint(0, 9), r.randint(0, 59),
           r.choice([0, r.randint(-0x1000, 0x10000)]), r.choice([0, r.randint(-0x1000, 0x10000)]), r.randint(0, 240),
           r.choice([424, 320]), 240, r.randint(0, 3), r.randint(0, 255), mode_g, style, r.choice([0, 0, 2, 2, 1]),
           opts, chars, queue, r.choice([0, 0, 1, 2]), r.choice([0, 3, 3, 2]), r.choice([0, 3, 3, 1]),
           r.choice([4, 4, 0]), r.choice([1, 1, 0, 3])] + box + hid + \
          [r.choice([0, 1, 2, 2, r.randint(-5, 100), 0x7fffffff]), 0x21, 0x31, 0x32, 0x33, 0x34, 0x35, 0x41, 0x42, 0x43,
           0x44, 0x45, PLAYER_CLASS, 0x51, 0x52, 0x53, 0x54, r.randint(0, 4), r.randint(0, 4), r.randint(-3, 3),
           r.randint(-3, 3), 0, 0, 0, 0, r.choice([0, 1]), r.randint(0, 3), r.choice([0, 1]),
           r.choice([0, 0, 0, 7, 0x12, 13, 12, 0x100, 1 << 33]) if mode == 0 else 0,
           r.choice([0, 0, 1, 2, 3, 5, -1]), r.choice([1, 2, 3, 6, 4]), n]
    for i in range(4):
        par += [r.randint(-20, 20) for _ in range(4)]
    assert len(par) == 82 and wide in (True, False)
    res = [r.randint(0, 9) for _ in range(r.randint(1, 6))]
    rv = [r.choice(list(range(-1, 18)) + [7, 8, 9, 12, 13, 15, 16, 0, 1, 2]) for _ in range(r.randint(0, 7))]
    rv.append(r.choice([0, 1, 5, 6, 10, 11, 13, 14, 17]))   # a type the reroll keeps (else it loops forever)
    if r.random() < 0.2:   # a pounding Mighty first
        struct.pack_into('<i', pb, 0x1a8, 0x10)
        struct.pack_into('<i', pb, 0x2c4, 2)
        struct.pack_into('<Q', eb, 0x128, 0)
    if r.random() < 0.2:   # the first player's feet level with the box's top
        vy = struct.unpack_from('<i', pb, 0x1c)[0]
        foot = abs(par[69]) + (vy >> 16)
        top = s32((struct.unpack_from('<i', eb, 0xc)[0] >> 16) - abs(par[27]) - foot + r.choice([-1, 0, 0, 1]))
        struct.pack_into('<H', pb, 0xe, top & 0xffff)
    if struct.unpack_from('<i', eb, 0x70)[0] == 0xd and r.random() < 0.4:   # an extra life or a swap drawn
        rv.insert(0, r.choice([7, 12]))
    if struct.unpack_from('<Q', eb, 0x60)[0] == 0x1d4260 and r.random() < 0.5:   # the respawn at the screen's edges
        eb[0x56] = 2   # no fall: the position stays
        sx, sy, w, h = par[8], par[9], par[11], par[12]
        d = r.choice([-1, 0, 1])
        xh = r.choice([sx - par[28] + d, sx + w - par[26] + d, sx + 10])
        yh = r.choice([sy - par[29] + d, sy + h - par[27] + d, sy + 300 - par[27], sy + 10])
        struct.pack_into('<i', eb, 8, s32(xh << 16))
        struct.pack_into('<i', eb, 0xc, s32(yh << 16))
        par[24], par[25] = 4, 1
        struct.pack_into('<i', eb, 0x130, par[6] * 60 + par[7] - r.randint(0, 19))
    return eb, pb, par, res, rv


def main(exe, iterations=20000):
    r = random.Random(17)
    orig = Original(exe)
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'w.cpp'
        src.write_text(WRAP)
        lib = Path(tmp) / 'w.so'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-missing-field-initializers',
                        '-shared', '-fPIC', f'-I{ROOT}', str(src), '-o', str(lib)], check=True)
        dll = ctypes.CDLL(str(lib))
        I64P = ctypes.POINTER(ctypes.c_longlong)
        dll.run.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_char_p, I64P, I64P, ctypes.c_int, I64P,
                            ctypes.c_int, I64P, I64P]
        for it in range(iterations):
            mode = (0, 1, 1, 1, 1, 2)[it % 6]
            eb, pb, par, res, rv = scenario(r, mode)
            oeb, opb, olog, oout = orig.run(mode, eb, pb, par, res, rv)
            ceb = ctypes.create_string_buffer(bytes(eb), len(eb))
            cpb = ctypes.create_string_buffer(bytes(pb), len(pb))
            arr = lambda v: (ctypes.c_longlong * max(len(v), 1))(*v)
            log = (ctypes.c_longlong * 16384)()
            out = (ctypes.c_longlong * NOUT)()
            k = dll.run(mode, ceb, cpb, arr([int(x) for x in par]), arr(res), len(res), arr(rv), len(rv), log, out)
            clog = [s64(log[i]) for i in range(k)]
            olog = [s64(v) for v in olog]
            cout = [s32(out[i]) for i in range(NOUT)]
            oout = [s32(v) for v in oout]
            ok = bytes(oeb) == ceb.raw[:ESIZE] and bytes(opb) == cpb.raw[:4 * PSIZE] and olog == clog and oout == cout
            if not ok:
                bad += 1
                if bad <= 6:
                    de = [hex(i) for i in range(ESIZE) if oeb[i] != ceb.raw[i]]
                    dp = sorted({(i // PSIZE, hex(i % PSIZE)) for i in range(4 * PSIZE) if opb[i] != cpb.raw[i]})
                    j = next((i for i in range(min(len(olog), len(clog))) if olog[i] != clog[i]), min(len(olog), len(clog)))
                    print('mode', mode, 'state', hex(struct.unpack_from('<Q', eb, 0x60)[0]), 'type',
                          struct.unpack_from('<i', eb, 0x70)[0], 'gm', par[15], 'style', par[16], 'floor', par[17],
                          'n', par[65], 'entity', de, 'player', dp[:10], 'out', [(i, oout[i], cout[i]) for i in range(NOUT) if oout[i] != cout[i]],
                          'log@', j, olog[max(0, j - 4):j + 10], clog[max(0, j - 4):j + 10])
    print(f'{iterations - bad}/{iterations} identical')
    return bad


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000) else 0)
