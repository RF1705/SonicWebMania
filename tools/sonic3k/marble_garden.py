"""Original Marble Garden geometry preview, not a playable zone yet."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw
from export_aiz import Pack
from hcz_stage import HydroStage
from objects import GameState
from mgz_wrap import VerticalSeam


class MarbleGarden(HydroStage):
    def __init__(self,pack,scene_id='1'):
        super().__init__(pack,'3K_MGZ',scene_id)
        self.game=GameState()
        self.seam=VerticalSeam.load(pack,self.layers) if scene_id=='1' else None
        if self.seam:self.layers=self.seam.apply(self.layers)

    def start_native(self,probe,directory,plane=0):
        from viewer import Native
        fixture=directory/('mgz'+self.scene_id+'.geo')
        self.fixture(fixture)
        native=Native(probe,fixture,plane)
        try:
            if self.seam:native.configure_vertical_wrap(self.seam.buffer)
        except Exception:
            native.close()
            raise
        return native

    def render(self,x,y):
        cx,cy=self.camera(x,y)
        image=Image.new('RGBA',(self.W,self.H),(32,64,96,255))
        for name in self.behind+self.front:self.draw_layer(image,name,cx,cy,None)
        d=ImageDraw.Draw(image)
        d.text((5,5),f'MARBLE GARDEN {self.scene_id} | terrain preview',fill='white',stroke_width=1,stroke_fill='black')
        return image.convert('RGB')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',type=Path);p.add_argument('--act',choices=('1','2'),default='1')
    p.add_argument('--fixture',type=Path);p.add_argument('--screenshot',type=Path)
    a=p.parse_args();s=MarbleGarden(Pack(a.pack),a.act)
    if a.fixture:s.fixture(a.fixture)
    if a.screenshot:s.render(*(v/65536 for v in s.spawn)).resize((848,480),Image.Resampling.NEAREST).save(a.screenshot)
    print(f'{s.width}x{s.height}; {s.entity_count} placements; spawn {tuple(v/65536 for v in s.spawn)}')
