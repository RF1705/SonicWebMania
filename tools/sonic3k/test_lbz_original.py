"""Synthetic and optional original-archive Launch Base schema regression."""
import argparse
import struct
import unittest
from pathlib import Path
from export_aiz import md5
from lbz_original import cannon_layout,sonic_spawn


def fields(**values):
    return {md5(k):(v if isinstance(v,bytes) else v.to_bytes(4,'little')) for k,v in values.items()}


def row(slot,x,y,**values):
    return slot,x*65536,y*65536,fields(**values)


class OriginalTests(unittest.TestCase):
    def test_character_mask(self):
        rows=[row(2,100,200,filter=255,characterID=11),row(3,400,500,filter=255,characterID=4)]
        self.assertEqual(sonic_spawn(rows),(100*65536,200*65536))
        with self.assertRaises(ValueError):sonic_spawn(rows[1:])

    def test_hatch_group(self):
        entities={'BallShooter':[row(1,300,200,filter=255,type=0),row(2,300,192,filter=255,type=1),row(3,432,180,filter=255,type=2)],
                  'Platform':[row(10+i,276,264,filter=255,type=3,amplitude=struct.pack('<ii',a*65536,a*65536),angle=192,frameID=4) for i,a in enumerate((-48,-32,-16,0))]}
        l=cannon_layout(entities);self.assertEqual(l['base'],(1,300,200));self.assertEqual(l['anchor'],(276,264))
        with self.assertRaises(ValueError):cannon_layout(entities,2)
        entities['Platform'].pop()
        with self.assertRaises(ValueError):cannon_layout(entities)


def real(pack_path):
    from export_aiz import Pack
    from hcz_stage import HydroStage
    from sprite_animation import SpriteFile
    p=Pack(pack_path)
    for folder in ('3K_LBZ1','3K_LBZ2'):
        s=HydroStage(p,folder,'1')
        assert s.spawn==sonic_spawn(s.entities['Player'])
        print(folder,'Sonic spawn:',tuple(v/65536 for v in s.spawn))
    assert [(slot,x//65536,y//65536) for slot,x,y,_ in s.entities['BeamRocket']]==[(784,17568,1556)]
    assert [(slot,x//65536,y//65536) for slot,x,y,_ in s.entities['BigArm']]==[(785,17596,1144)]
    big_arm=SpriteFile(p,'3K_LBZ/BigArm.bin')
    assert {name:len(anim.frames) for name,anim in big_arm.animations.items()}=={'Body':16,'FrontHand':6,'BackHand':6,'Bomb':1}
    mini=SpriteFile(p,'3K_LBZ/DeatheggMini.bin')
    assert list(mini.animations)==['DeathEgg','DeathEggDebrisSmall','DeathEggDebris','ExplosionMini','Smoke','EggmanFlyAway','EggRoboFlyAway','Flame']
    assert [len(a.frames) for a in mini.animations.values()]==[1,2,5,4,4,6,6,6]
    l=cannon_layout(s.entities)
    print('BallShooter components:',l)
    for path,anims in (('3K_LBZ/BallShooter.bin',('Base','Threads','Ball')),('3K_LBZ/Platform.bin',('Hatch',)),('3K_LBZ/BeamRocket.bin',('Body','LaserTurret','Laser'))):
        sprite=SpriteFile(p,path)
        assert all(sprite.animations[n].frames for n in anims),path
        if path.endswith('/BeamRocket.bin'):
            laser=sprite.animations['Laser']
            assert (laser.speed,laser.loop,len(laser.frames))==(1,5,6)
            for i,f in enumerate(laser.frames):
                assert f.duration==1 and f.pivot==(-8*(i+1),-5)
                assert (f.rect[2]-f.rect[0],f.rect[3]-f.rect[1])==(8*(i+1),10)
            assert len(sprite.animations['Body'].frames)==14
            assert len(sprite.animations['LaserTurret'].frames)==17
            spike=sprite.animations['SpikeBall']
            assert (len(spike.frames),spike.speed,spike.loop)==(5,1,0)
            assert [f.duration for f in spike.frames]==[2,2,2,2,1]
        print(path,'animations OK')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pack',nargs='?',type=Path);a=p.parse_args()
    result=unittest.main(argv=[__file__],exit=False).result
    if not result.wasSuccessful():raise SystemExit(1)
    if a.pack:real(a.pack)
