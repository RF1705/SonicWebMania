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


def defeat_firebreath(scene, native, screenshot=None):
    """Retreat during the preview boss cooldown, then jump back to attack."""
    g,b=scene.game,scene.boss
    assert b.active and b.hp==b.HIT_POINTS-1 and scene.bounce
    before=(g.rings,g.lives,g.score)
    side=scene.bounce
    hits=[]
    for i in range(2400):
        x,y,grounded=native.state
        if scene.bounce:side=scene.bounce
        target=b.x+side*70 if b.cooldown>10 else b.x
        desired=max(-4,min(4,(target-x)*.18))
        direction=1 if native.vx<desired-.1 else -1 if native.vx>desired+.1 else 0
        jump=grounded and b.cooldown<=10 and abs(b.x-x)<90
        old=b.hp
        scene.tick(native,direction,jump)
        assert (g.rings,g.lives)==before[:2],(i,g.rings,g.lives)
        if b.hp!=old:
            assert b.hp==old-1
            hits.append(i+1)
        if b.defeated:break
    assert b.defeated and b.hp==0 and len(hits)==b.HIT_POINTS-1
    assert g.score==before[2]+b.REWARD and not b.shots and b.active[0] in g.defeated
    if screenshot:scene.render(*native.state).resize((848,480)).save(screenshot)
    print(f'FireBreath defeated after {i+1} further frames; hits={hits}; rings={g.rings}, lives={g.lives}, score={g.score}')


def continue_after_firebreath(scene, native, screenshot=None):
    """Verify post-boss progression until the next lower-route obstruction."""
    g,b=scene.game,scene.boss
    assert b.defeated
    before=g.lives;score=g.score;previous=native.state[0];furthest=previous;stuck=0
    for i in range(1600):
        x,y,grounded=native.state
        stuck=stuck+1 if abs(x-previous)<.1 else 0;previous=x
        scene.tick(native,1,grounded and not native.surface_active and (stuck==8 or i%100==50))
        furthest=max(furthest,native.state[0])
        assert g.lives==before and b.defeated and not b.shots
    assert furthest>6100 and b.explosion==0 and g.score>=score
    if screenshot:scene.render(*native.state).resize((848,480)).save(screenshot)
    print(f'Post-boss traversal: max x={furthest:.2f}, rings={g.rings}, lives={g.lives}, score={g.score}; next obstruction not solved')


def traverse_platform_passage(scene, native, screenshot=None, corridor=False):
    """Climb the original lower-route ledges using platform 465 and two jumps."""
    g,b=scene.game,scene.boss
    assert b.defeated
    before=g.lives;previous=native.state[0];stuck=0;stage=0
    launch=ledge=False
    jump_start=7220 if corridor else 7400
    target_x=7600 if corridor else 7470
    for i in range(2200):
        x,y,grounded=native.state
        stuck=stuck+1 if abs(x-previous)<.1 else 0;previous=x
        direction=1
        jump=grounded and not native.surface_active and (stuck==8 or i%100==50)
        riding=native.riding>=0 and scene.platforms.rows[native.riding][0]==465
        if 6100<x<6250 and y>1750 and stage<3:
            if stage==0:
                if riding:
                    target=6160;desired=max(-2,min(2,(target-x)*.12))
                    direction=1 if native.vx<desired-.07 else -1 if native.vx>desired+.07 else 0
                    jump=y<=1920 and abs(x-target)<7
                    if jump:
                        stage=1;direction=-1;launch=True
                elif grounded:jump=True
            elif stage==1:
                target=6122;desired=max(-3,min(3,(target-x)*.15))
                direction=1 if native.vx<desired-.07 else -1 if native.vx>desired+.07 else 0
                jump=False
                if grounded and y<1880 and x<6144:
                    stage=2;ledge=True
                elif grounded and riding:stage=0
            elif stage==2:
                direction=1;jump=grounded
                if x>6210:stage=3
        if jump_start<x<7460 and grounded:jump=True
        scene.tick(native,direction,jump)
        assert g.lives==before and b.defeated and not b.shots
        if native.state[0]>=target_x:break
    assert launch and ledge and stage==3 and native.state[0]>=target_x,(stage,native.state)
    if screenshot:scene.render(*native.state).resize((848,480)).save(screenshot)
    print(f'Platform 465 -> left ledge -> right wall -> spring corridor: x={native.state[0]:.2f}; frames={i+1}; rings={g.rings}, lives={g.lives}, score={g.score}')


def traverse_spring_corridor(scene, native, screenshot=None):
    """Follow the lower route past the horizontal spring to platform 471."""
    g,b=scene.game,scene.boss
    assert b.defeated and native.state[0]>=7600
    before=g.lives;previous=native.state[0];stuck=0;rode=False
    for i in range(1000):
        x,y,grounded=native.state
        stuck=stuck+1 if abs(x-previous)<.1 else 0;previous=x
        scene.tick(native,1,grounded and not native.surface_active and (stuck==8 or i%100==50))
        if native.riding>=0 and scene.platforms.rows[native.riding][0]==471:rode=True
        assert g.lives==before and b.defeated and not b.shots
        if native.state[0]>=7950:break
    assert rode and native.state[0]>=7950,(rode,native.state)
    if screenshot:scene.render(*native.state).resize((848,480)).save(screenshot)
    print(f'Spring corridor -> platform 471 -> next ledge: x={native.state[0]:.2f}; frames={i+1}; rings={g.rings}, lives={g.lives}, score={g.score}')
