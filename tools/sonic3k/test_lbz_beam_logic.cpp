#include "lbz_beam_parts.hpp"
#include <cassert>
#include <iostream>

using namespace lbz_beam;
int main() {
    Camera camera{17000,1300,424,240};
    Core b(17568,1556);
    assert(b.hp==9 && b.vy==-unit);
    for(int i=0;i<31;++i)assert(!b.tick(camera,false,false,0).initial_pose);
    assert(b.tick(camera,false,false,0).initial_pose);
    b.y=std::int64_t(camera.top-196)*unit;
    assert(b.tick(camera,true,true,0).side_changed);
    assert(Core::pixel(b.x)==17100 && b.vy==unit && b.laser_x()==17140);
    b.y=std::int64_t(camera.top+camera.height+64)*unit;
    b.tick(camera,false,false,0);
    assert(b.vy==-unit);
    b.y=std::int64_t(camera.top-196)*unit;
    b.tick(camera,false,false,0);
    assert(Core::pixel(b.x)==17376 && b.laser_x()==17336);

    b.tick(camera,false,false,8);
    assert(b.charge==96);
    for(int i=0;i<79;++i)assert(b.tick(camera,false,false,0).lasers==0);
    assert(b.tick(camera,false,false,0).lasers==2);
    for(int i=0;i<15;++i)assert(!b.tick(camera,false,false,0).turret_reset);
    assert(b.tick(camera,false,false,0).turret_reset);
    assert(Core::laser_length(0)==8 && Core::laser_length(5)==48);

    // Confirm original frame-dependent hitbox, attached motion and
    // independent 8px travel once the animation reaches its loop frame.
    Core parent(100,200);parent.vy=unit;parent.right_facing=false;
    Laser laser(parent), lower(parent,1);
    assert(lower.y-laser.y==40*unit);
    for(int frame=1;frame<=5;++frame) {
        assert(!laser.tick(parent,frame));
        auto box=laser.local_hitbox();
        assert(box.left==-8*(frame+1)&&box.right==0&&box.top==-5&&box.bottom==5);
        assert(Core::pixel(laser.x)==60);
    }
    assert(Core::pixel(laser.y)==205);
    assert(laser.overlaps({20,201,30,209}));
    assert(!laser.overlaps({61,201,70,209}));
    assert(laser.tick(parent,5)&&Core::pixel(laser.x)==52);
    parent.right_facing=true;parent.cooldown=3;
    Laser right(parent);right.tick(parent,1);
    assert(Core::pixel(right.x)==140&&Core::pixel(right.y)==200);
    auto oriented=right.oriented_hitbox();
    assert(oriented.left==0&&oriented.right==16);
    assert(right.overlaps({141,196,150,204}));
    assert(!right.overlaps({130,196,139,204}));
    parent.x+=unit;right.tick(parent,2);
    assert(Core::pixel(right.x)==141);
    parent.cooldown=0;right.tick(parent,3);
    assert(Core::pixel(right.y)==201);

    Debris left_part(collapse_parts[0],parent,parent.x,parent.y);
    assert(left_part.part.frame==5&&left_part.vx==2*unit&&left_part.vy==-2*unit);
    const auto dx=left_part.x,dy=left_part.y;
    left_part.tick();
    assert(left_part.x-dx==2*unit&&left_part.y-dy==-2*unit);
    assert(left_part.vy==-2*unit+0x3800&&!left_part.visible);
    left_part.tick();assert(left_part.visible);
    parent.right_facing=false;
    Debris dynamic(collapse_parts.back(),parent,parent.x,parent.y,9);
    assert(dynamic.part.animation==1&&dynamic.part.frame==9&&dynamic.vx==-2*unit);
    Debris spike(defeat_parts.back(),parent,42*unit,17*unit,3);
    assert(spike.part.anchor==PartAnchor::spike&&spike.x==42*unit&&spike.part.frame==3);

    for(int target=8;target>=0;--target) {
        auto e=b.hit();
        assert(b.hp==target);
        assert(e.collapse==(target==5||target==1));
        assert(e.defeated==(target==0));
        assert(e.debris_count==(target==0?7:target==5||target==1?5:0));
        if(!target)break;
        b.hit();assert(b.hp==target);
        if(e.collapse) {
            auto start=b.y;
            for(int t=0;b.phase==Phase::collapse && t<100;++t)
                b.tick(camera,false,false,0);
            assert(b.phase==Phase::normal && b.y-start==40*unit);
        }
        while(b.cooldown)b.tick(camera,false,false,0);
        if(target==5) {
            b.charge=17;
            assert(b.tick(camera,false,false,0).lasers==1);
            b.charge=0;
        }
        if(target==1) {
            b.tick(camera,false,false,8);
            assert(b.charge==0);
        }
    }
    b.y=std::int64_t(camera.top+10)*unit;
    assert(b.tick(camera,false,false,0).explosion);
    for(int t=0;b.phase!=Phase::complete && t<500;++t)b.tick(camera,false,false,0);
    assert(b.phase==Phase::complete);
    assert(!b.tick(camera,false,false,0).handoff);
    std::cout<<"BeamRocket HP, collapse, charge, camera and retreat OK\n";
}
