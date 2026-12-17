#!/usr/bin/env python3
"""Local AIZ tile viewer using the native movement probe. No original assets shipped."""
import argparse
import io
import math
import struct
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from export_aiz import Pack, Reader, export
from sprite_animation import SpriteFile, SonicAnimator
from rings import RingState
from springs import Springs
from objects import Objects
from platforms import Platforms
from plane_switches import write_switches
from checkpoints import Checkpoints
from collapses import Collapses
from walls import Walls
from ropes import Ropes
from zip_rope import Zips
from waterfall_log import Logs
from cylinders import write_cylinders
from animated_tiles import AnimatedTiles

W, H = 424, 240


class Scene:
    def __init__(self, pack):
        folder = 'Data/Stages/3K_AIZ1/'
        atlas = Image.open(io.BytesIO(pack.read(folder + '16x16Tiles.gif')))
        if atlas.mode != 'P' or atlas.size != (16, 16384):
            raise ValueError('Unexpected tile atlas')
        self.animated = AnimatedTiles(pack,'3K_AIZ1',atlas.getpalette())
        atlas = atlas.convert('RGBA') if atlas.info.get('transparency') == 0 else self.transparent(atlas)
        self.tiles = [atlas.crop((0, i*16, 16, (i+1)*16)) for i in range(1024)]
        self.cache = {}
        self.rings = RingState(pack)
        self.springs = Springs(pack)
        self.objects = Objects(pack)
        self.checkpoints = Checkpoints(pack)
        self.collapses = Collapses(pack)
        self.walls = Walls(pack)
        self.ropes = Ropes(pack)
        self.zips = Zips(pack)
        self.logs = Logs(pack)
        self.platforms = Platforms(pack)
        self.plane = self.priority = self.angle = 0
        self.surface_active = False
        self.sonic = SonicAnimator(SpriteFile(pack, "3K_Players/Sonic.bin"))
        r = Reader(pack.read(folder + 'Scene1.bin'), b'SCN\0')
        r.take(16)
        r.take(r.u8()+1)
        self.layers = {}
        for _ in range(r.u8()):
            r.u8()
            name = r.string()
            r.take(2)
            w, h = r.u16(), r.u16()
            parallax = r.u16()/256
            r.u16()
            r.take(r.u16()*6)
            r.compressed()
            data = r.compressed()
            if len(data) != w*h*2:
                raise ValueError('Invalid tile layout')
            self.layers[name] = (w, h, parallax, struct.unpack('<%dH' % (w*h), data))
        self.width, self.height = (v*16 for v in self.layers['FG Low'][:2])

    @staticmethod
    def transparent(atlas):
        rgba = atlas.convert('RGBA')
        rgba.putalpha(atlas.point([0]+[255]*255, mode='L'))
        return rgba

    def tile(self, value):
        animated = self.animated.tile(value)
        if animated is not None: return animated
        key = value & 4095
        if key not in self.cache:
            tile = self.tiles[key & 1023]
            if key & 1024:
                tile = tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if key & 2048:
                tile = tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            self.cache[key] = tile
        return self.cache[key]

    def camera(self, x, y):
        return (max(0, min(self.width-W, int(x)-W//2)),
                max(0, min(self.height-H, int(y)-H//2)))

    def render(self, x, y, grounded, full_rotation=False):
        cx, cy = self.camera(x, y)
        image = Image.new('RGBA', (W, H), (32, 96, 128, 255))
        def layer(name):
            w, h, factor, tiles = self.layers[name]
            ox = int(cx*factor) if name == 'BG' else cx
            oy = int(cy*factor) if name == 'BG' else cy
            for row in range(max(0, oy//16), min(h, (oy+H+15)//16)):
                for col in range(ox//16, (ox+W+15)//16):
                    if name != 'BG' and not 0 <= col < w:
                        continue
                    value = tiles[row*w+col%w]
                    if name == "Platform" and (self.collapses.elapsed(col,row)>=0 or self.walls.removed(col,row)): continue
                    if value != 65535:
                        image.alpha_composite(self.tile(value), (col*16-ox, row*16-oy))
        for name in ('BG', 'FG Low', 'Platform'):
            layer(name)
        if self.priority: layer('FG High')
        px, py = round(x)-cx, round(y)-cy
        self.rings.draw(image, cx, cy)
        self.springs.draw(image, cx, cy)
        self.platforms.draw(image, cx, cy)
        self.logs.draw(image,cx,cy)
        self.collapses.draw_debris(image,cx,cy,self.tile)
        self.walls.draw_debris(image,cx,cy,self.tile)
        self.objects.draw(image, cx, cy)
        self.checkpoints.draw(image,cx,cy)
        self.ropes.draw(image,cx,cy)
        self.zips.draw(image,cx,cy,self.ropes.sprites)
        g = self.objects.game
        if not g.immunity or g.immunity//4%2==0:
            self.sonic.draw(image, px, py, self.angle if grounded else 0, full_rotation or self.surface_active)
        if not self.priority: layer('FG High')
        draw = ImageDraw.Draw(image)
        if g.shield:
            draw.ellipse((px-18,py-36,px+18,py+1),outline={1:'#66aaff',2:'#44ddff',3:'#ff7733',4:'#ffff66'}[g.shield],width=2)
        draw.rectangle((0, 0, W, 26), fill=(12, 18, 30, 255))
        draw.text((5, 2), 'AIZ1 | sprite preview (not original physics)', fill='white')
        draw.text((5, 14), f'X {x:.1f} Y {y:.1f} | {"ground" if grounded else "air"} | P{self.plane} A{self.angle} | RINGS {g.rings:03d} | LIVES {g.lives} | SCORE {g.score}', fill='white')
        if self.checkpoints.active is not None: draw.text((5,28),f'CHECKPOINT {self.checkpoints.active}',fill='white',stroke_width=1,stroke_fill='black')
        if g.lives<=0: draw.text((W//2-30,H//2),'GAME OVER',fill='white')
        return image.convert('RGB')


class Native:
    def __init__(self, binary, fixture, plane, springs=None, platforms=None, switches=None, surface=False, collapses=None, walls=None, ropes=None, zips=None, logs=None, cylinders=None):
        self.surface = surface
        self.ice_block_count=0;self.ice_block_ages=[]
        self.log_count = len(logs.read_text().splitlines()) if logs is not None else 0
        self.wall_count = len(walls.read_text().splitlines())-1 if walls is not None else 0
        self.proc = subprocess.Popen([str(binary.resolve()), str(fixture), str(plane), 'interactive'] + ([str(springs)] if springs is not None else []) + ([str(platforms)] if platforms is not None else []) + ([str(switches)] if switches is not None else []) + ([str(collapses)] if collapses is not None else []) + ([str(walls)] if walls is not None else []) + ([str(ropes)] if ropes is not None else []) + ([str(zips)] if zips is not None else []) + ([str(logs)] if logs is not None else []) + ([str(cylinders)] if cylinders is not None else []),
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self.proc.stdout.readline()  # CSV header
        self.state = self.read()

    def read(self):
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError('Movement probe stopped')
        x, y, vx, vy, grounded, charge, crouch, rolling, fired, clock, riding, plane, priority, angle, surface_active, surface_mode, tangent, checkpoint_saved, fallen, hanging, cylinder, cylinder_phase, cylinder_angle, *ages = map(float, line.strip().split(','))
        self.ice_block_ages=list(map(int,ages[-self.ice_block_count:])) if self.ice_block_count else []
        if self.ice_block_count:ages=ages[:-self.ice_block_count]
        self.log_positions = ages[-self.log_count:] if self.log_count else []
        if self.log_count: ages=ages[:-self.log_count]
        self.wall_ages = list(map(int,ages[-self.wall_count:])) if self.wall_count else []
        self.collapse_ages = list(map(int,ages[:-self.wall_count] if self.wall_count else ages))
        self.charge, self.crouch, self.rolling, self.fired = int(charge), bool(crouch), bool(rolling), int(fired)
        self.clock, self.riding = int(clock), int(riding)
        self.plane, self.priority = int(plane), int(priority)
        self.angle = int(angle)
        self.surface_active, self.surface_mode, self.tangent = bool(surface_active), int(surface_mode), tangent
        self.checkpoint_saved, self.fallen = bool(checkpoint_saved), bool(fallen)
        self.hanging = int(hanging)
        self.cylinder, self.cylinder_phase, self.cylinder_angle = int(cylinder), int(cylinder_phase), int(cylinder_angle)
        self.vx = vx
        return x, y, bool(grounded)

    def tick(self, direction, jump=False, down=False, action=0, boosted=False):
        self.proc.stdin.write(f'{direction} {int(jump)+2*int(down)+action+16*int(boosted)+32*int(self.surface)}\n')
        self.proc.stdin.flush()
        self.state = self.read()
        return self.state

    def tick_koma(self,direction,jump=False):
        self.proc.stdin.write(f'{direction} 16384 {int(jump)}\n')
        self.proc.stdin.flush()
        self.state=self.read()
        return self.state

    def launch(self,vx,vy):
        self.proc.stdin.write(f'0 131072 {vx:.17g} {vy:.17g}\n')
        self.proc.stdin.flush()
        self.state=self.read()
        return self.state

    def set_frozen(self,enabled):
        self.proc.stdin.write(f'0 67108864 {int(enabled)}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def configure_ice_platform(self,index):
        self.proc.stdin.write(f'0 33554432 {index}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def hazard_floor(self,x,top,bottom,plane):
        self.proc.stdin.write(f'0 16777216 {x} {top} {bottom} {plane}\n')
        self.proc.stdin.flush()
        line=self.proc.stdout.readline()
        if not line:raise RuntimeError('Movement probe stopped during hazard query')
        value=int(line)
        return None if value==-1 else value

    def configure_ice_blocks(self,regions):
        rows=list(regions)
        self.ice_block_count=len(rows)
        self.proc.stdin.write(f'0 8388608 {len(rows)}\n'+''.join(' '.join(map(str,row))+'\n' for row in rows))
        self.proc.stdin.flush()
        self.state=self.read()

    def configure_ice(self,regions):
        rows=list(regions)
        self.proc.stdin.write(f'0 4194304 {len(rows)}\n'+''.join(' '.join(map(str,row))+'\n' for row in rows))
        self.proc.stdin.flush()
        self.state=self.read()

    def set_snowboard(self,enabled):
        self.proc.stdin.write(f'0 2097152 {int(enabled)}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def set_ground_pull(self,acceleration):
        self.proc.stdin.write(f'0 1048576 {acceleration:.17g}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def break_floor(self,col,row,width):
        self.proc.stdin.write(f'0 524288 {col} {row} {width}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def configure_orbit(self,index,rx,ry,rate,phase=0):
        self.proc.stdin.write(f'0 262144 {index} {rx:.17g} {ry:.17g} {rate} {phase}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def schedule_platform_y(self,index,offset):
        self.proc.stdin.write(f'0 65536 {index} {offset:.17g}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def start_platform_path(self,index,dx,dy,speed):
        self.proc.stdin.write(f'0 8192 {index} {dx:.17g} {dy:.17g} {speed:.17g}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def configure_vertical_wrap(self,buffer):
        self.proc.stdin.write(f'0 4096 {buffer}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def configure_moving_layer(self,tiles):
        self.proc.stdin.write(f'0 1024 {len(tiles)}\n'+''.join(f'{x} {y} {value}\n' for (x,y),value in tiles.items()))
        self.proc.stdin.flush()
        self.state=self.read()

    def set_moving_offset_y(self,offset):
        self.proc.stdin.write(f'0 32768 {offset}\n')
        self.proc.stdin.flush()
        self.state=self.read()
        return self.state

    def set_moving_offset(self,offset):
        self.proc.stdin.write(f'0 2048 {offset}\n')
        self.proc.stdin.flush()
        self.state=self.read()
        return self.state

    def tick_current(self,vx,vy):
        self.proc.stdin.write(f'0 512 {vx:.17g} {vy:.17g}\n')
        self.proc.stdin.flush()
        self.state=self.read()
        return self.state

    def set_underwater(self,enabled):
        self.proc.stdin.write(f'0 256 {int(enabled)}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def set_platform_enabled(self,index,enabled):
        self.proc.stdin.write(f'0 128 {index} {int(enabled)}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def save_checkpoint(self,x,y,plane,priority,direction):
        self.proc.stdin.write(f'0 64 {x} {y} {plane} {priority} {direction}\n')
        self.proc.stdin.flush()
        self.state=self.read()

    def close(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()


def advance(scene, native, direction, jump=False, down=False):
    g=scene.objects.game
    if g.lives<=0: return
    action=g.pending; g.pending=0
    native.tick(g.knock if action==8 else direction,jump,down,action,bool(g.speed))
    if native.log_positions: scene.logs.positions = native.log_positions
    scene.logs.clock = native.clock
    scene.animated.clock = native.clock
    if native.wall_ages: scene.walls.ages = native.wall_ages
    if native.collapse_ages: scene.collapses.ages = native.collapse_ages
    if native.fallen:
        g.die()
        return
    scene.platforms.clock = native.clock
    scene.ropes.clock = native.clock
    scene.zips.hanging, scene.zips.position = native.hanging, native.state[:2]
    scene.plane, scene.priority = native.plane, native.priority
    scene.angle = native.angle
    scene.surface_active = native.surface_active
    scene.sonic.tick(native.tangent if native.surface_active else native.vx,native.state[2],direction,native.charge,native.crouch,native.rolling, hanging=native.hanging>=0)
    if native.cylinder_phase == 2:
        scene.sonic.name = "Spring CS"
        scene.sonic.index = (native.cylinder_angle * len(scene.sonic.sprites.animations["Spring CS"].frames)//1024)
        scene.sonic.timer = 0
    x, y = native.state[:2]
    if native.surface_active:
        a = native.angle*math.tau/256
        x += 12*math.sin(a); y += 12*(1-math.cos(a))
    scene.checkpoints.tick(x,y,native)
    scene.rings.tick(x,y)
    scene.springs.tick(native.fired)
    scene.objects.tick(x,y,scene.sonic.name=='Jump' and not g.immunity,len(scene.rings.collected))


def interactive(scene, native, transition=None, flight_controls=False):
    import tkinter as tk
    from PIL import ImageTk
    import time
    root = tk.Tk()
    root.title('Sonic 3K geometry preview | arrows / down+space spindash / Esc')
    label = tk.Label(root)
    label.pack()
    keys = set()
    jump = False
    def press(event):
        nonlocal jump
        if event.keysym == 'space' and 'space' not in keys:
            jump = True
        keys.add(event.keysym)
    root.bind('<KeyPress>', press)
    root.bind('<KeyRelease>', lambda e: keys.discard(e.keysym))
    root.bind('<FocusOut>', lambda e: keys.clear())
    root.bind('<Escape>', lambda e: root.destroy())
    previous = time.monotonic()
    accumulator = 0.0
    def frame():
        nonlocal jump, previous, accumulator
        now = time.monotonic()
        accumulator = min(accumulator+now-previous, 0.1)
        previous = now
        while accumulator >= 1/60:
            direction = int('Right' in keys)-int('Left' in keys)
            if transition and flight_controls: transition.tick(direction,jump,'Down' in keys,up='Up' in keys)
            elif transition: transition.tick(direction,jump,'Down' in keys)
            else: advance(scene,native,direction,jump,'Down' in keys)
            jump = False
            accumulator -= 1/60
        photo = ImageTk.PhotoImage((transition.render() if transition else scene.render(*native.state)).resize((W*2,H*2), Image.Resampling.NEAREST))
        label.configure(image=photo)
        label.image = photo
        root.after(8, frame)
    frame()
    root.mainloop()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack', type=Path)
    p.add_argument('probe', type=Path)
    p.add_argument('--transition', action='store_true', help='Enable experimental fire transition into Act 2 geometry')
    p.add_argument('--surface', action='store_true', help='Enable experimental 360-degree surface tracking')
    p.add_argument('--start', type=int, nargs=2, metavar=('X','Y'), help='Debug spawn override (local fixture only)')
    p.add_argument('--plane', type=int, choices=(0, 1), default=0)
    p.add_argument('--preview', type=Path, help='Save headless screenshot instead of opening GUI')
    p.add_argument('--frames', type=int, default=90)
    a = p.parse_args()
    if not 0 <= a.frames <= 3600:
        p.error('frames must be between 0 and 3600')
    pack = Pack(a.pack)
    scene = Scene(pack)
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp)/'aiz.geo'
        export(pack, fixture)
        if a.start:
            x,y = a.start
            if not (0 <= x < scene.width and 0 <= y < scene.height): p.error('start outside scene')
            data = bytearray(fixture.read_bytes())
            struct.pack_into('<ii',data,12,x*65536,y*65536)
            fixture.write_bytes(data)
        spring_file = Path(tmp)/'springs.txt'
        scene.springs.write(spring_file)
        platform_file = Path(tmp)/'platforms.txt'
        scene.platforms.write(platform_file)
        switch_file = Path(tmp)/'switches.txt'
        write_switches(pack,switch_file)
        collapse_file = Path(tmp)/"collapses.txt"
        scene.collapses.write(collapse_file)
        wall_file = Path(tmp)/"walls.txt"
        scene.walls.write(wall_file)
        rope_file = Path(tmp)/"ropes.txt"
        scene.ropes.write(rope_file)
        zip_file = Path(tmp)/"zips.txt"
        scene.zips.write(zip_file)
        log_file = Path(tmp)/"logs.txt"
        scene.logs.write(log_file)
        cylinder_file = Path(tmp)/"cylinders.txt"
        write_cylinders(pack,cylinder_file)
        native = Native(a.probe, fixture, a.plane, spring_file, platform_file, switch_file, surface=a.surface, collapses=collapse_file, walls=wall_file, ropes=rope_file, zips=zip_file, logs=log_file, cylinders=cylinder_file)
        scene.plane = native.plane
        transition = None
        try:
            if a.transition:
                from act_transition import Transition
                transition = Transition(pack,a.probe,tmp,scene,native)
            if a.preview:
                for f in range(1, a.frames+1):
                    direction = int(f >= 30)
                    if transition: transition.tick(direction,f==40)
                    else: advance(scene,native,direction,f==40)
                (transition.render() if transition else scene.render(*native.state)).resize((W*2,H*2), Image.Resampling.NEAREST).save(a.preview)
                print('Preview:', a.preview, transition.native.state if transition else native.state)
            else:
                interactive(scene, native, transition)
        finally:
            if transition: transition.close()
            else: native.close()


if __name__ == '__main__':
    main()
