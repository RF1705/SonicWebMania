#pragma once
// Standalone geometry fixture reader and floor-mask queries.
#include <array>
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <vector>

struct Geometry {
    unsigned w, h;
    int32_t spawnX, spawnY;
    std::array<uint8_t, 2*1024*38> masks{};
    std::array<std::vector<uint16_t>, 3> layers;
    std::vector<uint16_t> moving;
    int movingOffset=0, movingOffsetY=0;

    uint16_t movingTile(int x,int y) const {
        x-=movingOffset;y-=movingOffsetY;
        if(moving.empty() || x<0 || y<0 || x>=int(w*16) || y>=int(h*16)) return 0xffff;
        return moving[size_t(y/16)*w+unsigned(x)/16];
    }
    void configureMoving(std::istream &in,unsigned count) {
        if(!moving.empty() || !count || count>4096) throw std::runtime_error("invalid moving layer count");
        std::vector<uint16_t> tiles(size_t(w)*h,0xffff);
        for(unsigned i=0;i<count;++i) {
            unsigned col,row,tile;
            if(!(in>>col>>row>>tile) || col>=w || row>=h || tile>=65535 || tiles[size_t(row)*w+col]!=0xffff)
                throw std::runtime_error("invalid moving layer tile");
            tiles[size_t(row)*w+col]=static_cast<uint16_t>(tile);
        }
        moving=std::move(tiles);movingOffset=movingOffsetY=0;
    }

    static unsigned read(std::istream &in, unsigned bytes) {
        uint32_t v = 0;
        for (unsigned i=0; i<bytes; ++i) {
            int c = in.get();
            if (c == EOF) throw std::runtime_error("truncated fixture");
            v |= uint32_t(c) << (8*i);
        }
        return v;
    }
    explicit Geometry(std::istream &in) {
        const std::array<char,8> magic{'S','3','K','G','E','O','1',0};
        std::array<char,8> actual{};
        if (!in.read(actual.data(),actual.size()) || actual != magic)
            throw std::runtime_error("invalid fixture");
        w=read(in,2); h=read(in,2);
        spawnX=static_cast<int32_t>(read(in,4)); spawnY=static_cast<int32_t>(read(in,4));
        if (!w || !h || uint64_t(w)*h > 4'000'000)
            throw std::runtime_error("invalid dimensions");
        if (!in.read(reinterpret_cast<char*>(masks.data()),masks.size()))
            throw std::runtime_error("truncated masks");
        for (unsigned i=0;i<2;++i) {
            auto &layer=layers[i];
            layer.resize(size_t(w)*h);
            for (auto &tile: layer) tile=static_cast<uint16_t>(read(in,2));
        }
        layers[2].assign(size_t(w)*h,0xffff);
        if (in.peek()!=EOF) throw std::runtime_error("trailing data");
    }
    // Base floor masks, horizontal and vertical flips, and plane floor flags.
    std::optional<int> surface(uint16_t tile, unsigned plane, unsigned column) const {
        if (plane>1 || column>15 || tile==0xffff || !(tile & (1u<<(12+2*plane))))
            return std::nullopt;
        const auto *m=&masks[(plane*1024+(tile&1023))*38];
        if (tile & 0x400) column=15-column;
        if (!m[16+column] || m[column]>15) return std::nullopt;
        bool ceiling = m[32]!=0;
        int floor=ceiling ? 0 : m[column];
        int roof=ceiling ? m[column] : 15;
        if (tile & 0x800) floor=15-roof;
        return floor;
    }
    // Wall/roof flag is distinct from floor solidity. Sample occupied pixels
    // in the original collision mask, including both tile flips.
    bool tileWallSolid(uint16_t tile,unsigned col,unsigned row,unsigned plane) const {
        if(tile==0xffff || !(tile & (1u<<(13+2*plane)))) return false;
        const auto *m=&masks[(plane*1024+(tile&1023))*38];
        if(tile&0x400) col=15-col;
        if(tile&0x800) row=15-row;
        return m[16+col] && m[col]<=15 && (m[32]?row<=m[col]:row>=m[col]);
    }
    bool staticWallSolid(int x,int y,unsigned plane) const {
        if(plane>1 || x<0 || y<0 || x>=int(w*16) || y>=int(h*16)) return false;
        for(const auto &layer:layers)
            if(tileWallSolid(layer[size_t(y/16)*w+unsigned(x)/16],unsigned(x)%16,unsigned(y)%16,plane)) return true;
        return false;
    }
    bool movingWallSolid(int x,int y,unsigned plane) const {
        if(plane>1 || x<movingOffset || y<movingOffsetY) return false;
        return tileWallSolid(movingTile(x,y),unsigned(x-movingOffset)%16,unsigned(y-movingOffsetY)%16,plane);
    }
    bool wallSolid(int x,int y,unsigned plane) const {
        return staticWallSolid(x,y,plane) || movingWallSolid(x,y,plane);
    }
    // RSDK floor angle, signed in units of 1/256 turn (positive downhill right).
    int floorAngleAt(int x, int y, unsigned plane) const {
        if (plane>1 || x<0 || y<0 || x>=int(w*16) || y>=int(h*16)) return 0;
        for (unsigned i=0;i<=layers.size();++i) {
            uint16_t tile=i<layers.size()?layers[i][size_t(y/16)*w+unsigned(x)/16]:movingTile(x,y);
            unsigned col=i<layers.size()?unsigned(x)%16:unsigned(x-movingOffset)%16;
            auto f=surface(tile,plane,col);
            if (!f || *f!=(i<layers.size()?y%16:(y-movingOffsetY)%16)) continue;
            const auto *m=&masks[(plane*1024+(tile&1023))*38];
            int a=(tile&0x800)?128-int(m[36]):int(m[33]);
            if(tile&0x400) a=-a;
            a=(a+256)&255;
            return a>=128?a-256:a;
        }
        return 0;
    }
    std::optional<int> groundBelow(int x, int y, unsigned plane) const {
        return floorBetween(x, y, int(h*16)-1, plane);
    }
    std::optional<int> floorBetween(int x, int y, int end, unsigned plane) const {
        if (plane>1 || x<0 || x>=int(w*16) || end<0 || y>=int(h*16) || end<y)
            return std::nullopt;
        y=std::max(y,0);
        end=std::min(end,int(h*16)-1);
        if(y>end)return std::nullopt;
        std::optional<int> movingBest;
        if(!moving.empty() && end>=movingOffsetY && y<movingOffsetY+int(h*16)) {
            int first=std::max(0,y-movingOffsetY)/16;
            int last=std::min(int(h*16)-1,end-movingOffsetY)/16;
            for(int row=first;row<=last;++row) {
                auto f=surface(movingTile(x,row*16+movingOffsetY),plane,unsigned(x-movingOffset)%16);
                if(f) {
                    int candidate=row*16+movingOffsetY+*f;
                    if(candidate>=y && candidate<=end) {movingBest=candidate;break;}
                }
            }
        }
        for (int row=y/16; row<=end/16; ++row) {
            std::optional<int> best;
            for (auto &layer: layers) {
                auto f=surface(layer[size_t(row)*w+unsigned(x)/16],plane,unsigned(x)%16);
                if (f) {
                    int candidate=row*16+*f;
                    if (candidate>=y && candidate<=end && (!best || candidate<*best)) best=candidate;
                }
            }
            if (best) return movingBest?std::min(*best,*movingBest):*best;
        }
        return movingBest;
    }
};

