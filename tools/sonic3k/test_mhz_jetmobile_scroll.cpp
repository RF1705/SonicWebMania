#include "mhz_jetmobile_scroll.hpp"
#include <cassert>
#include <iostream>
using namespace mhz_jetmobile;
int main() {
    Scroll s;s.x=261*unit+7;s.origin_x=100*unit;s.offset_x=-4*unit;s.offset_y=9;
    ScrollScreen screen{100,320,80};
    assert(!s.advance(screen,false,400).started);
    s.x=260*unit+7;
    auto e=s.advance(screen,false,400);
    assert(e.started&&e.lookup_markers&&e.load_pillar&&s.active==1);
    assert(s.x==263*unit+7&&s.scene_delta==3*unit&&s.static50==96*unit&&s.static54==9);
    assert(!e.register_slot);
    s.x=349*unit+7;
    e=s.advance(screen,false,400);assert(e.register_slot&&s.x==352*unit+7);
    Scroll m;m.x=260*unit;
    assert(m.advance(screen,true,400).started&&m.scene_delta==4*unit&&m.x==264*unit);
    m.phase=1;m.advance(screen,true,400);assert(m.x==267*unit);
    ScrollPlayerFields p;
    update_bounds(p,0,300*unit+7,320);
    assert(p.left==140&&p.right==460&&p.field190==164*unit&&p.field1a0==444*unit);
    update_bounds(p,3,310*unit,320);
    assert(p.left==150&&p.right==460&&p.field190==174*unit&&p.field1a0==444*unit);
    update_bounds(p,4,0,0);assert(p.left==150);
    auto c=player_correction(300*unit,332*unit,0,5*unit,4*unit);
    assert(!c.move&&c.field34==5*unit);
    c=player_correction(300*unit,332*unit+1,0,5*unit,4*unit);
    assert(c.move&&c.delta_x==-1&&c.field34==4*unit);
    assert(player_correction(300*unit,317*unit,1,unit,4*unit).delta_x==-unit);
    int phase=2;p.right=460;
    assert(!update_right_after_movement(p,phase,500*unit,0));
    assert(update_right_after_movement(p,phase,480*unit,0)&&p.right==448&&phase==3);
    s.phase=3;s.x=515*unit+7;
    assert(!s.finish(screen).finished);
    s.x=516*unit+7;
    assert(s.finish(screen).finished&&s.phase==4&&s.subtype==0&&s.scene_delta==0&&s.x==516*unit);
    assert(scroll_pixel(-1)==-1&&scroll_replace_pixel(-1,-2)==-unit-1);
    std::cout<<"JetMobile autoscroll start, player bounds and release gates OK\n";
}
