#pragma once
// Sonic Origins engine (RSDK) tile collision sensors, reconstructed from the behaviour of
// SonicOrigins.exe. ProcessObjectMovement (API +0x440, 0x0dfcc0) and its air and path-grip passes
// probe the tile layers through these eight routines:
//   0x0e1a10 floor, 0x0e1c80 left wall, 0x0e1e90 right wall, 0x0e20a0 roof   (Find*Position: the
//   path-grip pass on the ground, with angle checks)
//   0x0e22e0 floor, 0x0e2500 left wall, 0x0e2700 right wall, 0x0e2900 roof   (*Collision: the air
//   passes and the ground pass's wall sensor, with the minimum distance)
// Engine globals: the collision entity 0x143363150, the collision tolerance 0x14336316c, the
// minimum distance 0x14285656c, the angle tolerances 0x142856578 (floor), 0x142856579 (walls) and
// 0x14285657a (roof), the tile layers 0x143d97160 (8 of 0x3458 bytes), the collision masks
// 0x1432d3150 ([2][0x1000] of 64 bytes) and the tile info 0x143353150 ([2][0x1000] of 8 bytes).
#include <cstdint>

namespace s3k_collision {

struct CollisionSensor {
    std::int32_t x = 0, y = 0;         // +0x0, +0x4 (16.16)
    std::int32_t collided = 0;         // +0x8
    std::uint8_t angle = 0;            // +0xc
};

struct TileLayer {                     // +0x5 width shift, +0x8 size, +0xc position, +0x3448 layout
    std::uint8_t width_shift = 0;
    std::uint16_t xsize = 0, ysize = 0;   // in tiles
    std::int32_t x = 0, y = 0;         // in pixels
    const std::uint16_t* layout = nullptr;
};

struct CollisionMask {                 // per tile and plane; 0xff: no collision in that column/row
    std::uint8_t floor[16], lwall[16], rwall[16], roof[16];
};

struct TileInfo {
    std::uint8_t floor_angle, lwall_angle, rwall_angle, roof_angle, extra[4];
};

struct CollisionEntity {
    std::int32_t tile_collisions = 0;  // +0x48 (1: down)
    std::uint8_t collision_layers = 0; // +0x58
    std::uint8_t collision_plane = 0;  // +0x59
};

struct CollisionWorld {
    TileLayer layers[8];
    const CollisionMask* masks = nullptr;   // [plane * 0x1000 + tile]
    const TileInfo* info = nullptr;         // [plane * 0x1000 + tile]
    const CollisionEntity* entity = nullptr;
    std::int32_t tolerance = 0;             // 0x14336316c
    std::int32_t minimum_distance = 0;        // 0x14285656c
    std::uint8_t floor_angle_tolerance = 0; // 0x142856578
    std::uint8_t wall_angle_tolerance = 0;  // 0x142856579
    std::uint8_t roof_angle_tolerance = 0;  // 0x14285657a
};

namespace detail {

inline std::int32_t wrap(std::int64_t v) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(static_cast<std::uint64_t>(v)));
}
inline std::int32_t abs32(std::int32_t v) {
    return v<0 ? wrap(-static_cast<std::int64_t>(v)) : v;
}
inline std::int32_t fixed(std::int32_t px) {
    return static_cast<std::int32_t>(static_cast<std::uint32_t>(px)<<16);
}
// Solid bits of a layout word: 0x1000/0x2000 for plane 0, 0x4000/0x8000 for plane 1 (top / sides
// and bottom; which one counts as "floor" depends on the entity's tile collision mode).
inline std::uint16_t floor_solid(const CollisionEntity& e) {
    if (e.tile_collisions==1) return e.collision_plane ? 0x4000 : 0x1000;
    return e.collision_plane ? 0x8000 : 0x2000;
}
inline std::uint16_t roof_solid(const CollisionEntity& e) {
    if (e.tile_collisions==1) return e.collision_plane ? 0x8000 : 0x2000;
    return e.collision_plane ? 0x4000 : 0x1000;
}
inline std::uint16_t wall_solid(const CollisionEntity& e) { return e.collision_plane ? 0xc000 : 0x3000; }
inline std::uint16_t collision_wall_solid(const CollisionEntity& e) { return e.collision_plane ? 0x8000 : 0x2000; }

inline const std::uint16_t* tile_at(const TileLayer& l, std::int32_t row_px, std::int32_t col_px) {
    const std::uint32_t row = static_cast<std::uint32_t>(row_px>>4)<<(l.width_shift&31);
    return l.layout+static_cast<std::int32_t>(row+static_cast<std::uint32_t>(col_px>>4));
}
inline std::int64_t row_step(const TileLayer& l) {
    return static_cast<std::int32_t>(1u<<(l.width_shift&31));
}
inline bool solid(std::uint16_t tile, std::uint16_t bits) { return tile<0xffff&&(tile&bits)!=0; }
inline std::uint32_t tile_index(const CollisionEntity& e, std::uint16_t tile) {
    return (static_cast<std::uint32_t>(e.collision_plane)<<12)+(tile&0xfffu);
}

// The floor accepts the tile's angle within 0x30 of the sensor's, or within the tolerance once
// wrapped by a full turn (compared as the low byte of the distance).
inline bool floor_angle_ok(std::uint8_t sensor, std::uint8_t tile, std::uint8_t tolerance) {
    const std::int32_t d = static_cast<std::int32_t>(sensor)-tile;
    if (abs32(d)<=0x30) return true;
    if (static_cast<std::uint8_t>(abs32(d+0x100))<=tolerance) return true;
    return static_cast<std::uint8_t>(abs32(d-0x100))<=tolerance;
}

}  // namespace detail

// 0x0e1a10: up to three tiles from one above the sensor downward; the first acceptable floor of a
// layer wins there, and later layers only replace it with a surface at least as high.
inline void find_floor_position(const CollisionWorld& w, CollisionSensor& s) {
    using namespace detail;
    const CollisionEntity& e = *w.entity;
    const std::uint16_t bits = floor_solid(e);
    const std::int32_t px = s.x>>16, py = s.y>>16;
    std::int32_t best = py;
    for (int l = 0; l < 8; ++l) {
        if ((e.collision_layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        const std::int32_t cx = px-L.x, cy0 = py-L.y;
        std::int32_t start = best-L.y;
        if (cx>=0&&cx<L.xsize*16) {
            std::int32_t cy = (cy0&~15)-16;
            const std::uint16_t* t = tile_at(L, cy, cx);
            for (int i = 0; i < 3; ++i, cy += 16, t += row_step(L)) {
                if (cy<0||cy>=L.ysize*16||!solid(*t, bits)) continue;
                const std::uint32_t k = tile_index(e, *t);
                const std::int32_t mask = w.masks[k].floor[cx&15];
                if (mask>=0xff) continue;
                const std::int32_t ty = mask+cy;
                if (s.collided!=0&&start<ty) continue;
                const std::uint8_t a = w.info[k].floor_angle;
                if (abs32(cy0-ty)>w.tolerance||!floor_angle_ok(s.angle, a, w.floor_angle_tolerance)) continue;
                s.collided = 1;
                start = ty;
                s.angle = a;
                s.y = fixed(L.y+ty);
                break;
            }
        }
        best = start+L.y;
    }
}

// 0x0e1c80: the left-wall masks, from one tile left of the sensor rightward.
inline void find_lwall_position(const CollisionWorld& w, CollisionSensor& s) {
    using namespace detail;
    const CollisionEntity& e = *w.entity;
    const std::uint16_t bits = wall_solid(e);
    const std::int32_t px = s.x>>16, py = s.y>>16;
    std::int32_t best = px;
    for (int l = 0; l < 8; ++l) {
        if ((e.collision_layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        const std::int32_t cx0 = px-L.x, cy = py-L.y;
        std::int32_t start = best-L.x;
        if (cy>=0&&cy<L.ysize*16) {
            std::int32_t cx = (cx0&~15)-16;
            const std::uint16_t* t = tile_at(L, cy, cx);
            for (int i = 0; i < 3; ++i, cx += 16, ++t) {
                if (cx<0||cx>=L.xsize*16||!solid(*t, bits)) continue;
                const std::uint32_t k = tile_index(e, *t);
                const std::int32_t mask = w.masks[k].lwall[cy&15];
                if (mask>=0xff) continue;
                const std::int32_t tx = mask+cx;
                if (s.collided!=0&&start<tx) continue;
                const std::uint8_t a = w.info[k].lwall_angle;
                if (abs32(cx0-tx)>w.tolerance||abs32(static_cast<std::int32_t>(s.angle)-a)>w.wall_angle_tolerance) continue;
                s.collided = 1;
                start = tx;
                s.angle = a;
                s.x = fixed(L.x+tx);
                break;
            }
        }
        best = start+L.x;
    }
}

// 0x0e1e90: the right-wall masks, from one tile right of the sensor leftward.
inline void find_rwall_position(const CollisionWorld& w, CollisionSensor& s) {
    using namespace detail;
    const CollisionEntity& e = *w.entity;
    const std::uint16_t bits = wall_solid(e);
    const std::int32_t px = s.x>>16, py = s.y>>16;
    std::int32_t best = px;
    for (int l = 0; l < 8; ++l) {
        if ((e.collision_layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        const std::int32_t cx0 = px-L.x, cy = py-L.y;
        std::int32_t start = best-L.x;
        if (cy>=0&&cy<L.ysize*16) {
            std::int32_t cx = (cx0&~15)+16;
            const std::uint16_t* t = tile_at(L, cy, cx);
            for (int i = 0; i < 3; ++i, cx -= 16, --t) {
                if (cx<0||cx>=L.xsize*16||!solid(*t, bits)) continue;
                const std::uint32_t k = tile_index(e, *t);
                const std::int32_t mask = w.masks[k].rwall[cy&15];
                if (mask>=0xff) continue;
                const std::int32_t tx = mask+cx;
                if (s.collided!=0&&start>tx) continue;
                const std::uint8_t a = w.info[k].rwall_angle;
                if (abs32(cx0-tx)>w.tolerance||abs32(static_cast<std::int32_t>(s.angle)-a)>w.wall_angle_tolerance) continue;
                s.collided = 1;
                start = tx;
                s.angle = a;
                s.x = fixed(L.x+tx);
                break;
            }
        }
        best = start+L.x;
    }
}

// 0x0e20a0: the roof masks, from one tile below the sensor upward.
inline void find_roof_position(const CollisionWorld& w, CollisionSensor& s) {
    using namespace detail;
    const CollisionEntity& e = *w.entity;
    const std::uint16_t bits = roof_solid(e);
    const std::int32_t px = s.x>>16, py = s.y>>16;
    std::int32_t best = py;
    for (int l = 0; l < 8; ++l) {
        if ((e.collision_layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        const std::int32_t cx = px-L.x, cy0 = py-L.y;
        std::int32_t start = best-L.y;
        if (cx>=0&&cx<L.xsize*16) {
            std::int32_t cy = (cy0&~15)+16;
            const std::uint16_t* t = tile_at(L, cy, cx);
            for (int i = 0; i < 3; ++i, cy -= 16, t -= row_step(L)) {
                if (cy<0||cy>=L.ysize*16||!solid(*t, bits)) continue;
                const std::uint32_t k = tile_index(e, *t);
                const std::int32_t mask = w.masks[k].roof[cx&15];
                if (mask>=0xff) continue;
                const std::int32_t ty = mask+cy;
                if (s.collided!=0&&start>ty) continue;
                const std::uint8_t a = w.info[k].roof_angle;
                if (abs32(cy0-ty)>w.tolerance||abs32(static_cast<std::int32_t>(s.angle)-a)>w.roof_angle_tolerance) continue;
                s.collided = 1;
                start = ty;
                s.angle = a;
                s.y = fixed(L.y+ty);
                break;
            }
        }
        best = start+L.y;
    }
}

// 0x0e22e0: the highest floor over all layers within two tiles: the sensor's tile, then (if it has
// no floor) the one below, or (if its floor is not the highest so far) the one above. The layout
// pointer moves one row down per step either way, as in the original. The surface is taken when it
// is at or above the sensor by at most the minimum distance.
inline void floor_collision(const CollisionWorld& w, CollisionSensor& s) {
    using namespace detail;
    const CollisionEntity& e = *w.entity;
    const std::uint16_t bits = floor_solid(e);
    const std::int32_t px = s.x>>16, py = s.y>>16;
    std::int32_t best = 0x7fffffff;
    std::uint8_t angle = 0;
    for (int l = 0; l < 8; ++l) {
        if ((e.collision_layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        const std::int32_t cx = px-L.x;
        std::int32_t cy = (py-L.y)&~15;
        if (cx<0||cx>=L.xsize*16) continue;
        const std::uint16_t* t = tile_at(L, cy, cx);
        for (int n = 2; n!=0;) {
            --n;
            std::int32_t step = 16;
            if (cy>=0&&cy<L.ysize*16&&solid(*t, bits)) {
                const std::uint32_t k = tile_index(e, *t);
                const std::int32_t mask = w.masks[k].floor[cx&15];
                if (mask<0xff) {
                    const std::int32_t y = mask+L.y+cy;
                    if (y<best) {
                        angle = w.info[k].floor_angle;
                        best = y;
                        n = 0;
                    }
                    step = -16;
                }
            }
            t += row_step(L);
            cy += step;
        }
    }
    if (best>=0x7fffffff) return;
    const std::int32_t b = fixed(best);
    if (s.y<b||wrap(static_cast<std::int64_t>(s.y)-b)>w.minimum_distance) return;
    s.collided = 1;
    s.angle = angle;
    s.y = b;
}

// 0x0e2500: left wall within 14px at or left of the sensor; any layer may replace an earlier one.
inline void lwall_collision(const CollisionWorld& w, CollisionSensor& s) {
    using namespace detail;
    const CollisionEntity& e = *w.entity;
    const std::uint16_t bits = collision_wall_solid(e);
    const std::int32_t px = s.x>>16, py = s.y>>16;
    for (int l = 0; l < 8; ++l) {
        if ((e.collision_layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        const std::int32_t cx0 = px-L.x, cy = py-L.y;
        if (cy<0||cy>=L.ysize*16) continue;
        std::int32_t cx = (cx0&~15)-16;
        const std::uint16_t* t = tile_at(L, cy, cx);
        for (int i = 0; i < 3; ++i, cx += 16, ++t) {
            if (cx<0||cx>=L.xsize*16||!solid(*t, bits)) continue;
            const std::uint32_t k = tile_index(e, *t);
            const std::int32_t mask = w.masks[k].lwall[cy&15];
            if (mask>=0xff) continue;
            const std::int32_t tx = mask+cx;
            if (cx0<tx||abs32(cx0-tx)>14) continue;
            s.collided = 1;
            s.angle = w.info[k].lwall_angle;
            s.x = fixed(L.x+tx);
            break;
        }
    }
}

// 0x0e2700: right wall within 14px at or right of the sensor.
inline void rwall_collision(const CollisionWorld& w, CollisionSensor& s) {
    using namespace detail;
    const CollisionEntity& e = *w.entity;
    const std::uint16_t bits = collision_wall_solid(e);
    const std::int32_t px = s.x>>16, py = s.y>>16;
    for (int l = 0; l < 8; ++l) {
        if ((e.collision_layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        const std::int32_t cx0 = px-L.x, cy = py-L.y;
        if (cy<0||cy>=L.ysize*16) continue;
        std::int32_t cx = (cx0&~15)+16;
        const std::uint16_t* t = tile_at(L, cy, cx);
        for (int i = 0; i < 3; ++i, cx -= 16, --t) {
            if (cx<0||cx>=L.xsize*16||!solid(*t, bits)) continue;
            const std::uint32_t k = tile_index(e, *t);
            const std::int32_t mask = w.masks[k].rwall[cy&15];
            if (mask>=0xff) continue;
            const std::int32_t tx = mask+cx;
            if (cx0>tx||abs32(cx0-tx)>14) continue;
            s.collided = 1;
            s.angle = w.info[k].rwall_angle;
            s.x = fixed(L.x+tx);
            break;
        }
    }
}

// 0x0e2900: the lowest roof over all layers within two tiles (from one tile below the sensor:
// that tile, then the one above it, or the one below if its roof is not the lowest so far; the
// pointer moves one row up per step). Taken when at or below the sensor by at most the minimum distance.
inline void roof_collision(const CollisionWorld& w, CollisionSensor& s) {
    using namespace detail;
    const CollisionEntity& e = *w.entity;
    const std::uint16_t bits = roof_solid(e);
    const std::int32_t px = s.x>>16, py = s.y>>16;
    std::int32_t best = -1;
    std::uint8_t angle = 0;
    for (int l = 0; l < 8; ++l) {
        if ((e.collision_layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        const std::int32_t cx = px-L.x;
        std::int32_t cy = ((py-L.y)&~15)+16;
        if (cx<0||cx>=L.xsize*16) continue;
        const std::uint16_t* t = tile_at(L, cy, cx);
        for (int n = 2; n!=0;) {
            --n;
            std::int32_t step = -16;
            if (cy>=0&&cy<L.ysize*16&&solid(*t, bits)) {
                const std::uint32_t k = tile_index(e, *t);
                const std::int32_t mask = w.masks[k].roof[cx&15];
                if (mask<0xff) {
                    const std::int32_t y = mask+L.y+cy;
                    if (y>best) {
                        angle = w.info[k].roof_angle;
                        best = y;
                        n = 0;
                    }
                    step = 16;
                }
            }
            t -= row_step(L);
            cy += step;
        }
    }
    if (best<=-1) return;
    const std::int32_t b = fixed(best);
    if (s.y>b||wrap(static_cast<std::int64_t>(s.y)-b)< -w.minimum_distance) return;
    s.collided = 1;
    s.angle = angle;
    s.y = b;
}

}  // namespace s3k_collision
