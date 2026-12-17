#include "mhz_jetmobile_damage.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_jetmobile;
int main() {
    Damage d;
    auto body=[](ContactPart p){return p==ContactPart::body;};
    auto second=[](ContactPart p){return p==ContactPart::secondary;};
    auto beam=[](ContactPart p){return p==ContactPart::beam;};
    auto yes=[](){return true;};auto no=[](){return false;};
    assert(d.health==8&&d.begin_pass());
    assert(!d.contact(2,0,false,true,body,no).hit&&d.health==8);
    auto e=d.contact(2,123,false,true,second,yes);
    assert(e.hit&&e.sound&&e.player_vx_delta==123&&d.health==7&&d.cooldown==32);
    for(int i=0;i<31;++i) {
        assert(d.begin_pass());
        assert(!d.contact(2,0,false,true,body,yes).hit);
        assert(!d.contact(2,0,false,true,beam,yes).hurt_player);
    }
    assert(d.cooldown==1&&d.begin_pass()&&d.cooldown==0);
    assert(!d.contact(1,0,false,true,beam,yes).hurt_player);
    assert(d.contact(2,0,false,true,beam,yes).hurt_player);
    int calls=0;
    auto all=[&](ContactPart){++calls;return true;};
    assert(!d.contact(2,0,false,true,all,no).hurt_player&&calls==1);
    d.health=1;d.fieldf4=1;
    e=d.contact(2,0,true,true,body,yes);
    assert(e.hit&&d.health==1&&!e.zero_scene_field);
    d.cooldown=0;d.fieldf4=0;
    e=d.contact(2,0,false,true,body,yes);
    assert(e.hit&&e.zero_scene_field&&e.optional_feedback&&d.health==0&&d.cooldown==32);
    for(int i=0;i<31;++i) {assert(!d.defeat_ready());assert(!d.begin_pass());}
    assert(d.defeat_ready());
    auto end=defeat_events(d,true);
    assert(end.release_players&&end.enter_defeated_state&&end.invoke_immediately);
    assert(end.linked_animation_id==11&&end.linked_resource_index==8&&end.score_argument==1000);
    assert(defeat_events(d,false).linked_resource_index==6);
    assert(!d.begin_pass()&&!d.defeat_ready());
    d.type=4;d.cooldown=32;d.health=0;
    assert(d.linked_beam_contact(2,beam)&&!d.linked_beam_contact(1,beam));
    d.field4c=0;assert(!d.linked_beam_contact(2,beam));
    Part p;p.depth=2;p.position={3,4};p.stored_x=7;p.frame=5;
    int n=0;assert(!disable_part(p,2,n).disabled&&n==0);
    auto part=disable_part(p,3,n);
    assert(part.disabled&&part.spawn&&part.position.x==7&&part.position.y==4);
    assert(part.frame==5&&part.gravity==0x3800&&part.ordinal==0&&n==1&&!p.enabled);
    assert(!disable_part(p,3,n).spawn&&n==1);
    LinkedBeam link;
    assert(!link.follow({5,6},0,true,1,62)&&link.draw_group==255);
    assert(link.follow({7,8},4,true,1,63)&&link.position.x==7&&link.draw_group==3);
    std::cout<<"JetMobile hit cooldown, beam gates and defeat sequence OK\n";
}
