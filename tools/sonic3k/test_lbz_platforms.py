"""Asset-free Launch Base platform configuration and native fixture tests."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from export_aiz import md5
from lbz_platforms import LaunchPlatforms


class Native:
    clock=42
    def __init__(self):self.indices=[]
    def configure_ice_platform(self,index):self.indices.append(index)


class PlatformTests(unittest.TestCase):
    def stage(self):
        def row(slot,x,y,filter_=255):
            return slot,x*65536,y*65536,{md5('filter'):bytes([filter_])}
        return SimpleNamespace(FOLDER='3K_LBZ',scene_id='2',pack=None,width=512,height=512,
            entities={'LBZPlatform':[row(1,128,160),row(3,256,160,1)],
                      'MovingPlatform':[row(2,256,256)],
                      'IcePlatform':[row(4,128,128)]})

    def spec(self,slot=1,**kwargs):
        return dict(slot=slot,sprite='local.bin',animation='Platform',ax=24,ay=0,rate=4,**kwargs)

    def load(self,stage,specs):
        frame=SimpleNamespace(rect=(0,0,32,16),hitboxes=((-16,-8,16,8),))
        sprite=SimpleNamespace(animations={'Platform':SimpleNamespace(frames=[frame])})
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'config.json'
            file.write_text(json.dumps({'3K_LBZ/2':specs}))
            with patch.object(LaunchPlatforms,'load_sprite',return_value=sprite):
                return LaunchPlatforms.load(stage,file)

    def test_load_motion_and_fixture(self):
        stage=self.stage()
        specs=[self.spec(),dict(self.spec(2),ax=0,ay=32)]
        p=self.load(stage,specs)
        self.assertEqual([r.slot for r in p.rows],[1,2])
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'platforms'
            p.write(file)
            self.assertEqual(file.read_text(),'1 128.0 160.0 24 0 4 -16 -8 16\n2 256.0 256.0 0 32 4 -16 -8 16\n')
        n=Native();p.configure(n)
        self.assertEqual(n.indices,[0,1]);self.assertEqual(p.epoch,42)
        self.assertAlmostEqual(p.rows[0].position(106,p.epoch)[0],152)
        self.assertAlmostEqual(p.rows[1].position(106,p.epoch)[1],288)
        p.reset(300)
        self.assertEqual(p.rows[1].position(300,p.epoch),(256,256))

    def test_filter_variant_and_bounds(self):
        stage=self.stage()
        for spec in (self.spec(3),self.spec(4),self.spec(99),dict(self.spec(),ax=128),self.spec(frame=-1)):
            with self.assertRaises(ValueError):self.load(stage,[spec])
        with self.assertRaises(ValueError):self.load(stage,[self.spec(),self.spec()])

    def test_scene_specific_config(self):
        stage=self.stage();stage.scene_id='1'
        self.assertEqual(self.load(stage,[self.spec()]).rows,())


if __name__=='__main__':unittest.main()
