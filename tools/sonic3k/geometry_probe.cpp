// Standalone floor-mask probe; no full player physics or engine integration.
#include <array>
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
    std::array<std::vector<uint16_t>, 2> layers;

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
        for (auto &layer: layers) {
            layer.resize(size_t(w)*h);
            for (auto &tile: layer) tile=static_cast<uint16_t>(read(in,2));
        }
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
    std::optional<int> groundBelow(int x, int y, unsigned plane) const {
        if (plane>1 || x<0 || x>=int(w*16) || y<0 || y>=int(h*16))
            return std::nullopt;
        for (int row=y/16; row<int(h); ++row) {
            std::optional<int> best;
            for (auto &layer: layers) {
                auto f=surface(layer[size_t(row)*w+unsigned(x)/16],plane,unsigned(x)%16);
                if (f) {
                    int candidate=row*16+*f;
                    if (candidate>=y && (!best || candidate<*best)) best=candidate;
                }
            }
            if (best) return best;
        }
        return std::nullopt;
    }
};

int main(int argc,char **argv) {
    if (argc!=2) {std::cerr<<"usage: geometry_probe fixture\n";return 2;}
    try {
        std::ifstream in(argv[1],std::ios::binary);
        Geometry g(in);
        int x=g.spawnX/65536,y=g.spawnY/65536;
        std::cout<<"Scene "<<g.w*16<<'x'<<g.h*16<<" px, spawn "<<x<<','<<y<<'\n';
        for (unsigned plane=0;plane<2;++plane) {
            auto floor=g.groundBelow(x,y,plane);
            std::cout<<"Plane "<<plane<<": ";
            if(floor) std::cout<<"first floor y="<<*floor<<" (distance "<<*floor-y<<" px)\n";
            else std::cout<<"no floor below spawn\n";
        }
        return 0;
    } catch (const std::exception &e) {std::cerr<<e.what()<<'\n';return 1;}
}
