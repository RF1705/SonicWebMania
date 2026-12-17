#include "mhz_heyho_return_logic.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_heyho;
int main() {
    HeadReturn h;h.phase=2;h.jet_field=0;
    h.position={100*unit,200*unit+7};
    Point p{200*unit+3,100*unit+5};
    for(int i=0;i<31;++i)h.return_step(p,4,20,8);
    assert(h.phase==2&&h.timer==31);
    h.return_step(p,4,20,8);assert(h.phase==3&&h.timer==0);
    for(int i=0;i<32;++i)h.return_step(p,4,20,8);
    assert(h.phase==4&&h.position.y==136*unit+7);
    for(int i=0;i<32;++i)h.return_step(p,4,20,8);
    assert(h.phase==5&&h.draw_group==5&&h.timer==0);
    auto e=h.return_step(p,4,20,8);
    assert(e.launch_sound&&h.phase==6&&h.position.y==135*unit+7);
    assert(h.velocity.x==(94*unit+3)/97&&h.velocity.y==-3*unit);
    assert(!h.return_step(p,4,20,8).hide_head&&h.jet_field==0);
    h.velocity={unit,-0x1000};h.position={180*unit,105*unit+5};h.frame_index=7;
    e=h.return_step(p,4,20,8);
    assert(!e.hide_head&&h.velocity.y==0&&h.jet_field==1&&h.frame_index==5);
    h.position.x=190*unit+3;
    e=h.return_step(p,4,20,8);
    assert(e.hide_head&&e.restore_parent_animation&&e.increment_parent_timer&&e.attach_sound);
    assert(h.hidden&&h.position.x==190*unit+3&&h.position.y==105*unit+5);
    assert(h.velocity.x==0&&h.velocity.y==0);
    assert(!h.return_step(p,4,20,8).attach_sound);
    HeadReturn left;left.phase=6;left.velocity={-unit,0};left.position={0,105*unit+5};
    assert(left.return_step(p,4,20,8).attach_sound);
    HeadReturn debris;debris.phase=2;
    e=debris.return_step(p,4,20,8,true);
    assert(e.parent_debris&&debris.hidden);
    assert(pixel_floor_head(-1)==-1&&replace_pixel_head(-1,-2)==-unit-1);
    ExplodeSequence end;
    for(int i=0;i<63;++i)assert(!end.step(0,6,false).spawn_debris);
    auto d=end.step(0,9,false);
    assert(d.advance&&d.spawn_debris&&d.hide_body&&end.hidden);
    for(int i=0;i<119;++i)assert(!end.step(0,0,false).destroy);
    d=end.step(0,0,true);
    assert(d.destroy&&d.scene_callback&&d.conditional_global_callback);
    assert(!end.step(0,0,true).destroy);
    assert(!body_debris_kept(3,53)&&!body_debris_kept(9,53)&&body_debris_kept(0,53));
    assert(head_debris_kept(53)&&!head_debris_kept(52));
    std::cout<<"HeyHo head return, reattachment and ending timing OK\n";
}
