#pragma once
// Sonic Origins engine (RSDK) ObjectTileCollision (API +0x430, 0x0e39a0) and ObjectTileGrip
// (API +0x438, 0x0e3360), reconstructed from the behaviour of SonicOrigins.exe. Both probe the
// tile layers (0x143d97160) at one point of an entity (position + offset, in pixels) along the
// direction of a collision mode (0 floor, 1 left wall, 2 roof, 3 right wall), using the collision
// masks 0x1432d3150. The mask index is the tile id alone: the plane only selects the solid bits,
// so plane 1 tiles use the plane 0 masks.
#include <cstdint>

#include "collision_sensors.hpp"

namespace s3k_tile_collision {

using s3k_collision::CollisionWorld;
using s3k_collision::TileLayer;

namespace detail {

using s3k_collision::detail::tile_at;
using s3k_collision::detail::wrap;

inline std::int32_t add(std::int32_t a, std::int64_t b) { return wrap(static_cast<std::int64_t>(a)+b); }
inline std::int32_t abs32(std::int32_t v) { return s3k_collision::detail::abs32(v); }

inline std::uint16_t solid_bits(std::uint8_t mode, std::uint8_t plane) {
    if (mode==0) return plane ? 0x4000 : 0x1000;
    return plane ? 0x8000 : 0x2000;
}

inline std::uint8_t mask_of(const CollisionWorld& w, std::uint16_t tile, std::uint8_t mode, std::int32_t cross) {
    const s3k_collision::CollisionMask& m = w.masks[tile&0xfff];
    const int i = cross&15;
    switch (mode) {
    case 0: return m.floor[i];
    case 1: return m.lwall[i];
    case 2: return m.roof[i];
    default: return m.rwall[i];
    }
}

// Scans up to three tiles of every enabled layer along the mode's direction (floor: from one tile
// above downward, left wall: from one tile left rightward, roof and right wall mirrored), the
// point carried from layer to layer. `accept` decides on a surface position (layer-relative) and
// returns whether the scan of that layer ends.
template <class Accept>
void scan(const CollisionWorld& w, std::uint16_t layers, std::uint8_t mode, std::uint8_t plane,
          std::int32_t& px, std::int32_t& py, Accept accept) {
    const bool vertical = mode==0||mode==2;
    const bool forward = mode==0||mode==1;
    const std::uint16_t bits = solid_bits(mode, plane);
    for (int l = 0; l<8; ++l) {
        if ((layers&(1u<<l))==0) continue;
        const TileLayer& L = w.layers[l];
        std::int32_t& along = vertical ? py : px;
        const std::int32_t along_origin = vertical ? L.y : L.x;
        const std::int32_t cross = vertical ? add(px, -static_cast<std::int64_t>(L.x))
                                            : add(py, -static_cast<std::int64_t>(L.y));
        const std::int32_t cross_size = (vertical ? L.xsize : L.ysize)*16;
        const std::int32_t along_size = (vertical ? L.ysize : L.xsize)*16;
        along = add(along, -static_cast<std::int64_t>(along_origin));
        if (cross>=0&&cross<cross_size) {
            std::int32_t a = (along&~15)+(forward ? -16 : 16);
            for (int i = 0; i<3; ++i, a += forward ? 16 : -16) {
                if (a<0||a>=along_size) continue;
                const std::uint16_t tile = vertical ? *tile_at(L, a, cross) : *tile_at(L, cross, a);
                if (tile>=0xffff||(tile&bits)==0) continue;
                if (accept(along, a, mask_of(w, tile, mode, cross))) break;
            }
        }
        along = add(along, along_origin);
    }
}

}  // namespace detail

// 0x0e39a0: snaps the point to a surface at or beyond it in the mode's direction (floor: at or
// above, left wall: at or left of it, roof: at or below, right wall: at or right of it) within
// 14px; empty mask entries (0xff) are not skipped, they only lie too far away. The first such
// surface of a layer is taken. With set_pos == 1 a hit moves the entity so that the point lies on
// the surface. Returns whether any layer had a hit; other modes return 0.
inline bool object_tile_collision(const CollisionWorld& w, std::int32_t& x, std::int32_t& y, std::uint16_t layers,
                                  std::uint8_t mode, std::uint8_t plane, std::int32_t x_offset,
                                  std::int32_t y_offset, std::int32_t set_pos) {
    using namespace detail;
    if (mode>3) return false;
    std::int32_t px = add(x, x_offset)>>16, py = add(y, y_offset)>>16;
    bool collided = false;
    const bool forward = mode==0||mode==1;
    scan(w, layers, mode, plane, px, py, [&](std::int32_t& p, std::int32_t tile_pos, std::uint8_t mask) {
        const std::int32_t c = tile_pos+mask;
        if (forward ? p<c : p>c) return false;
        if (abs32(add(p, -static_cast<std::int64_t>(c)))>14) return false;
        collided = true;
        p = c;
        return true;
    });
    if (set_pos==1&&collided) {
        if (mode==0||mode==2) y = add(static_cast<std::int32_t>(static_cast<std::uint32_t>(py)<<16), -static_cast<std::int64_t>(y_offset));
        else x = add(static_cast<std::int32_t>(static_cast<std::uint32_t>(px)<<16), -static_cast<std::int64_t>(x_offset));
    }
    return collided;
}

// 0x0e3360: the first surface of each layer (the first tile with a mask entry) in the mode's scan
// order is taken when it lies within the tolerance on either side; the entity is then moved onto
// it. Returns whether any layer had a hit; other modes return 0.
inline bool object_tile_grip(const CollisionWorld& w, std::int32_t& x, std::int32_t& y, std::uint16_t layers,
                             std::uint8_t mode, std::uint8_t plane, std::int32_t x_offset, std::int32_t y_offset,
                             std::int32_t tolerance) {
    using namespace detail;
    if (mode>3) return false;
    std::int32_t px = add(x, x_offset)>>16, py = add(y, y_offset)>>16;
    bool collided = false;
    scan(w, layers, mode, plane, px, py, [&](std::int32_t& p, std::int32_t tile_pos, std::uint8_t mask) {
        if (mask>=0xff) return false;
        const std::int32_t c = mask+tile_pos;
        if (abs32(add(p, -static_cast<std::int64_t>(c)))<=tolerance) {
            collided = true;
            p = c;
        }
        return true;
    });
    if (collided) {
        if (mode==0||mode==2) y = add(static_cast<std::int32_t>(static_cast<std::uint32_t>(py)<<16), -static_cast<std::int64_t>(y_offset));
        else x = add(static_cast<std::int32_t>(static_cast<std::uint32_t>(px)<<16), -static_cast<std::int64_t>(x_offset));
    }
    return collided;
}

}  // namespace s3k_tile_collision
