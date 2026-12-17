"""Asset-free regression tests for the native v5U configuration reader."""
from pathlib import Path
import struct
import tempfile
import unittest

from audit_config import Config, audit, md5


def u16(n):
    return struct.pack('<H', n)


def name(s):
    data = s.encode('ascii')
    return bytes([len(data)]) + data


def game():
    return (b'CFG\0' + name('Example') + name('') + name('1') + bytes(3)
            + bytes([1]) + name('Global') + u16(0x8001) + bytes(96) + bytes(14)
            + bytes([1]) + name('clip') + bytes([2]) + u16(2) + bytes([1])
            + name('Group') + bytes([2]) + name('First') + name('Lab') + name('1')
            + bytes([1]) + name('Next') + name('Lab') + name('2') + bytes([2]))


def stage(include=1):
    return b'CFG\0' + bytes([include, 2]) + name('Marker') + name('Marker')


def scene():
    block = struct.pack('<I', 4) + bytes(4)
    layer = bytes(1) + name('Layer') + bytes(10) + u16(1) + bytes(6) + block * 2
    return (b'SCN\0' + bytes(16) + name('') + bytes([0, 1]) + layer + bytes([2])
            + md5('Global') + bytes([1]) + u16(0) + md5('Marker') + bytes([3])
            + bytes(16) + bytes([8]) + bytes(16) + bytes([5]) + u16(2)
            + (bytes(10) + u16(2) + b'A\0B\0' + bytes(4)) * 2)


class NativeConfigTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.config = Config(Path(cls.temp.name))

    def test_scenes(self):
        self.assertEqual(self.config.game(game()), (['Global'], [('Lab', '1', 1), ('Lab', '2', 2)]))
        with self.assertRaises(ValueError):
            self.config.game(game(), capacity=1)
        self.assertEqual(self.config.groups(scene()), [(md5('Global'), 0), (md5('Marker'), 2)])

    def test_class_order(self):
        self.assertEqual(self.config.stage(stage(), ['Global']), ['Global', 'Marker', 'Marker'])
        self.assertEqual(self.config.stage(stage(0), ['Global']), ['Marker', 'Marker'])
        with self.assertRaises(ValueError):
            self.config.stage(stage(2), [])

    def test_malformed(self):
        for read, data in [(self.config.game, game()), (lambda b: self.config.stage(b, []), stage()),
                           (self.config.groups, scene())]:
            for n in range(len(data)):
                with self.subTest(n=n), self.assertRaises(ValueError):
                    read(data[:n])
            with self.assertRaises(ValueError):
                read(b'BAD!' + data[4:])
        with self.assertRaises(ValueError):
            self.config.groups(scene() + b'x')
        with self.assertRaises(ValueError):
            self.config.groups(scene().replace(md5('Marker') + b'\x03', md5('Marker') + b'\0'))
        with self.assertRaises(ValueError):
            self.config.stage(stage().replace(b'Marker', b'Mar\0er'), [])

    def test_audit(self):
        class Pack:
            def read(self, path):
                return {'Data/Game/GameConfig.bin': game(),
                        'Data/Stages/Lab/StageConfig.bin': stage(),
                        'Data/Stages/Lab/Scene1.bin': scene()}[path]

        report = audit(self.config, Pack(), {'Global'})
        self.assertEqual(report['matched'], 1)
        self.assertEqual(report['parsed_scenes'], 1)
        self.assertEqual(report['folders']['Lab']['duplicates'], ['Marker'])
        self.assertEqual(report['folders']['Lab']['placements'], {'1': {'Marker': 2}, '2': None})


if __name__ == '__main__':
    unittest.main()
