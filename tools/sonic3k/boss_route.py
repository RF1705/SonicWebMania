"""Scripted ordinary-input route from the mapped AIZ2 entrance to FireBreath."""
def reach_firebreath(scene, native, screenshot=None):
    g=scene.game
    before=(g.rings,g.lives,g.score)
    previous=native.state[0];stuck=0;fired=set()
    for i in range(2600):
        x,y,grounded=native.state
        stuck=stuck+1 if abs(x-previous)<.1 else 0;previous=x
        direction=1
        jump=grounded and not native.surface_active and (stuck==8 or i%100==50)
        # Aim the jump at the original override spring, rather than running
        # past it into the wall. Only ordinary direction/jump commands.
        if 3380<x<3480 and y>1260:
            target=3408
            desired=max(-2,min(2,(target-x)*.12))
            direction=1 if native.vx<desired-.07 else -1 if native.vx>desired+.07 else 0
            jump=grounded and abs(x-target)<30
        if scene.boss.active and grounded and x>=4360:jump=True
        scene.tick(native,direction,jump)
        if native.fired>=0:fired.add(native.fired)
        if scene.boss.hp<scene.boss.HIT_POINTS:break
        if g.lives<before[1]:raise AssertionError('Life lost on boss approach')
    assert 11 in fired and scene.boss.active and scene.boss.active[0]==625,(fired,scene.boss.active,native.state)
    assert scene.boss.hp==scene.boss.HIT_POINTS-1 and scene.bounce
    assert g.lives==before[1] and g.rings>=before[0],(g.lives,g.rings,before)
    if screenshot:scene.render(*native.state).resize((848,480)).save(screenshot)
    print(f'Act 2 normal-input route: spring 11, FireBreath 625, first hit at frame {i+1}, position {native.state}; rings={g.rings}, lives={g.lives}, score={g.score}')
