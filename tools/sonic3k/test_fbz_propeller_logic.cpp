#include "fbz_propeller_logic.hpp"
#include <cassert>
#include <iostream>
using namespace fbz_propeller;
int main() {
    Fan f;f.position.y=100*unit;f.update_boxes(-1);
    assert(f.lift_box.top==-65&&f.sound_box.top==-96);
    Player p;p.position.y=51*unit+1;p.velocity.y=3*unit;p.ground=1;
    assert(!f.contact(p,0,1,1,0).lift);
    f.enabled=1;
    auto e=f.contact(p,0,1,1,1);
    assert(e.lift&&e.sound&&e.hurt&&e.animation==30&&p.velocity.y==0&&p.ground==0);
    assert(p.position.y==50*unit);
    assert(!f.contact(p,0,1,1,0).sound);
    f.contact(p,0,0,0,0);assert(f.contact(p,0,1,1,0).sound);
    p.animation=39;assert(!f.contact(p,0,1,1,1).lift&&Fan::special_harmful_box(39));
    p.animation=22;assert(!f.contact(p,0,1,1,0).lift);
    Shaft s;s.position={100*unit,200*unit};s.size=28;
    assert(s.box().top==-28&&s.box().right==8);
    p.animation=0;p.position={0,150*unit};p.velocity={unit,unit};p.ground_speed=unit;
    auto a=s.contact(p,0,1,7);
    assert(a.attach&&a.sound&&a.animation==39&&p.position.x==100*unit&&p.position.y==181*unit);
    p.animation=39;p.up=true;s.contact(p,0,1,7);assert(p.position.y==180*unit);
    s.contact(p,0,1,7);assert(p.position.y==180*unit);
    p.up=false;p.down=true;s.contact(p,0,1,7);assert(p.position.y==181*unit);
    p.field140=3;s.late(p,0,7);assert(p.group==4);
    p.field36c=true;s.late(p,0,7);assert(p.group==7);
    p.jump=true;p.left=true;
    a=s.contact(p,0,1,7);assert(a.release&&a.air_state&&a.animation==15);
    assert(p.velocity.x==-16*unit&&p.velocity.y==-unit&&s.cooldown[0]==30);
    p.jump=false;p.animation=15;
    for(int i=0;i<30;++i)assert(!s.contact(p,0,1,7).attach);
    assert(s.contact(p,0,1,7).attach);
    assert(s.contact(p,0,0,7).release&&s.cooldown[0]==30);
    assert(!s.contact(p,32,1,7).attach);
    Player q;q.position.y=250*unit;
    assert(s.contact(q,1,1,7).attach&&q.position.y==219*unit);
    q.jump=true;assert(s.contact(q,1,1,7).release&&q.velocity.x==16*unit);
    std::cout<<"FBZ Propeller lift, sound latch, shaft climb and release OK\n";
}
