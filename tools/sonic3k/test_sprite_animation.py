#!/usr/bin/env python3
"""Local sprite parsing and preview animation smoke tests."""
import argparse
from pathlib import Path
from PIL import Image
from export_aiz import Pack
from sprite_animation import SpriteFile, SonicAnimator


def main(pack):
    sprites = SpriteFile(pack, '3K_Players/Sonic.bin')
    assert sprites.frame_count == sum(len(a.frames) for a in sprites.animations.values())
    animator = SonicAnimator(sprites)
    for vx, grounded, expected in [(0, True, 'Idle'), (1, True, 'Walk'), (3, True, 'Jog'), (6, True, 'Run'), (0, False, 'Jump')]:
        indices = set()
        for _ in range(90):
            animator.tick(vx, grounded, 1)
            assert animator.name == expected
            indices.add(animator.index)
        assert len(indices) > 1 if expected != 'Idle' else indices == {0}
        print(expected, 'OK')
    frame = sprites.animations['Jump'].frames[animator.index]
    right = sprites.image(frame, 1)
    left = sprites.image(frame, -1)
    assert left.tobytes() == right.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes()
    animator.tick(-3, False, -1)
    assert animator.facing == -1
    target = Image.new('RGBA', (80, 80))
    animator.draw(target, 40, 60)
    assert target.getbbox() is not None
    print('Facing and sprite compositing OK')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack', type=Path)
    main(Pack(p.parse_args().pack))
