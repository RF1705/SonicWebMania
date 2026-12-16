#pragma once
#include <cstddef>
#include <stdexcept>

namespace bridge {
// No clock or position change on the control command. Release a rider
// immediately when the supporting platform ceases to be solid.
template<class Player>
void setEnabled(Player &p, int index, int enabled) {
    if(index<0 || static_cast<std::size_t>(index)>=p.platforms.size() || (enabled!=0 && enabled!=1))
        throw std::runtime_error("invalid platform enable command");
    p.platforms[static_cast<std::size_t>(index)].enabled=enabled!=0;
    if(!enabled && p.riding==index) {
        p.riding=-1;
        p.grounded=false;
        p.slopeAngle=0;
    }
}
}
