#include "fbz_transport.hpp"
#include <cassert>
#include <iostream>
using namespace fbz_transport;
int main() {
    Launcher l(100*unit);Rider p,q;
    l.begin_contacts();assert(!l.contact(p,0,2).sound);
    auto e=l.contact(p,0,1);
    assert(e.sound&&e.request_ground_state&&l.timer==12&&l.boost==4&&p.x==100*unit);
    q.preserve_callback=true;e=l.contact(q,1,1);
    assert(!e.sound&&!e.request_ground_state&&l.riders==3);
    for(int i=0;i<10;++i)assert(l.step()==0);
    assert(l.motion_x==226*unit&&l.vx==16*unit&&l.timer==2);
    l.begin_contacts();l.contact(p,0,1);
    assert(p.ground_speed==6*unit&&p.vx==0);
    l.contact(q,1,0);assert(q.vx==16*unit);
    auto mask=l.step();assert(mask==1&&l.state==LaunchState::retract);
    l.release(p,0,mask);assert(p.vx==16*unit&&p.ground_speed==16*unit);
    l.displacement=-unit;l.contact(p,0,1);assert(p.x==225*unit);
    for(int i=0;i<126;++i)l.step();
    assert(l.state==LaunchState::wait&&l.active==4&&l.motion_x==100*unit);
    Launcher left(0,1);left.begin_contacts();left.contact(p,0,1);
    for(int i=0;i<10;++i)left.step();
    assert(left.motion_x==-126*unit&&left.vx==-16*unit);
    assert(left.step()==1);
    for(int i=0;i<126;++i)left.step();
    assert(left.motion_x==0&&left.state==LaunchState::wait);
    Tether t(0,6,-512,0);TetherPlayer a;
    assert(t.length==6656&&t.angle==-512&&t.low==-512&&t.high==0);
    a.angle=368;a.vy=-3*unit;assert(!t.grab(a,1));
    a.angle=369;assert(!t.grab(a,2));assert(t.grab(a,1));
    assert(t.angular_velocity==4*unit&&t.rider_ground_speed()==3*unit);
    assert(!t.step()&&t.angle==-508&&t.angular_velocity==4*unit+0x1800);
    t.angle_fixed=-unit;t.angular_velocity=2*unit;
    assert(t.step()&&t.angle==0&&t.state==SwingState::cooldown);
    for(int i=0;i<7;++i){assert(!t.step());assert(t.state==SwingState::cooldown);}
    t.step();assert(t.state==SwingState::wait);
    Tether reverse(2,6,256,-256);assert(reverse.angle==256&&reverse.low==-256&&reverse.high==256);
    a.angle=241;a.vx=3*unit;assert(reverse.grab(a,1));
    assert(reverse.angular_velocity==-4*unit);
    Tether down(0,6,300,500);a.angle=241;a.vx=-3*unit;assert(down.grab(a,1));
    assert(!down.step()&&down.angle==304&&down.angular_velocity==4*unit-0x1800);
    assert(floor_shift(-1,16)==-1);
    std::cout<<"FBZ launcher rider speed, retract and tether swing gates OK\n";
}
