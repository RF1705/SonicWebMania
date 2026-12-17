"""Asset-free snow layer, region fade and deterministic powder tests."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from icz_weather import SnowRegion,Weather


class WeatherTests(unittest.TestCase):
    def make(self):
        return Weather([SnowRegion(0,0,500,500)],wind=1,seed=5)

    def test_outdoor_fade_and_cave(self):
        w=self.make()
        for _ in range(15):w.tick(100,100,0,True)
        self.assertAlmostEqual(w.intensity,.5)
        self.assertEqual(len(list(w.particles(0,424,240,0,0))),24)
        for _ in range(15):w.tick(100,100,0,True)
        self.assertAlmostEqual(w.intensity,1)
        self.assertEqual([len(list(w.particles(i,424,240,0,0))) for i in range(3)],[48,32,24])
        for _ in range(31):w.tick(600,100,0,True)
        self.assertEqual(w.intensity,0)
        self.assertFalse(list(w.particles(2,424,240,0,0)))

    def test_parallax_and_render_independence(self):
        w=self.make()
        for _ in range(31):w.tick(100,100,0,True)
        for i,depth in enumerate((.20,.55,1.0)):
            a=list(w.particles(i,424,240,0,0))
            b=list(w.particles(i,424,240,10,20))
            self.assertEqual(a,list(w.particles(i,424,240,0,0)))
            for (x,y,size),(xx,yy,ss) in zip(a,b):
                self.assertAlmostEqual((x-xx)%432,10*depth)
                self.assertAlmostEqual((y-yy)%248,20*depth)
                self.assertEqual(size,ss)
        old=list(w.particles(0,424,240,0,0))
        w.tick(100,100,0,True)
        self.assertNotEqual(old,list(w.particles(0,424,240,0,0)))

    def test_powder_ground_speed_and_reset(self):
        w=self.make()
        for _ in range(31):w.tick(100,100,12,False,True)
        self.assertFalse(w.trail)
        w.tick(100,100,1,True,True)
        self.assertFalse(w.trail)
        w.tick(100,100,12,True,True)
        self.assertEqual(len(w.trail),4)
        self.assertTrue(all(p[2]<0 and p[3]<0 for p in w.trail))
        for _ in range(80):w.tick(100,100,12,True,True)
        self.assertLessEqual(len(w.trail),w.MAX_TRAIL)
        for _ in range(31):w.tick(100,100,0,True,False)
        self.assertFalse(w.trail)
        w.reset()
        self.assertEqual((w.age,w.intensity,w.trail),(0,0,[]))
        a=self.make();a.tick(100,100,12,True,True)
        w.tick(100,100,12,True,True)
        self.assertEqual(a.trail,w.trail)

    def test_configuration(self):
        stage=SimpleNamespace(FOLDER='3K_ICZ',scene_id='1',width=1000,height=500,backgrounds=('BG Front',))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'weather.json'
            spec={'regions':[dict(left=0,top=0,right=100,bottom=100)],'drift':{'BG Front':.5}}
            p.write_text(json.dumps({'3K_ICZ/1':spec}))
            w=Weather.load(stage,p)
            self.assertEqual(w.drift,{'BG Front':.5})
            self.assertEqual(w.target(10,10),1)
            spec['drift']={'FG Low':1}
            p.write_text(json.dumps({'3K_ICZ/1':spec}))
            with self.assertRaises(ValueError):Weather.load(stage,p)
        with self.assertRaises(ValueError):Weather(wind=5)
        with self.assertRaises(ValueError):SnowRegion(0,0,10,10,2)


if __name__=='__main__':unittest.main()
