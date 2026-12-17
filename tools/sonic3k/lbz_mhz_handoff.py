"""Explicit, transactional Launch Base -> Mushroom Hill preview handoff."""
LBZ2={('3K_LBZ2','1'),('3K_LBZ','2')}
MHZ1=('3K_MHZ','1')


def prepare_handoff(scene,old_native,probe,directory,resolve_next,factory,*,exit_confirmed):
    """Return a new scene/native pair; caller commits it and closes old native.

    exit_confirmed must come from the complete ending adapter, not merely
    BallShooter/BigArm HP=0, ClearSky reaching a timer, or a guessed delay.
    Never mutate the old scene or close its process during preparation.
    """
    g=scene.game
    if (scene.FOLDER,scene.scene_id) not in LBZ2:
        raise ValueError('Launch Base Act 2 required')
    if exit_confirmed is not True or g.lives<=0 or g.pending:
        raise ValueError('Final scene exit not confirmed')
    folder,act,*_=resolve_next(scene.pack,scene.FOLDER,scene.scene_id)
    if (folder,act)!=MHZ1:
        raise ValueError('Unexpected next regular scene')
    target=factory(scene.pack,folder,act)
    if target is scene or target.game is g or (target.FOLDER,target.scene_id)!=MHZ1:
        raise ValueError('Factory did not construct a fresh Mushroom Hill scene')
    target.game.score=g.score
    target.game.lives=g.lives
    # Preview policy (not a verified original save-state transfer).
    target.game.rings=0
    target.game.shield=target.game.speed=target.game.invincible=target.game.immunity=0
    target.game.pending=0
    native=target.start_native(probe,directory,0)
    if native is old_native:
        raise ValueError('Factory reused the previous native process')
    return target,native
