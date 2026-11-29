#!/usr/bin/env python3
"""Positive and hostile fixtures; actual firmware qualification is separate CI."""
import copy
import pathlib
import sys
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
from verify_pixel_consumers import crc_closure, descriptor_policy


class PixelConsumers(unittest.TestCase):
    def setUp(self):
        self.modules = [dict(path='a.ko', sha256='a'*64, vermagic='6.1.145', active_4k_variant=True, imports=2),
                        dict(path='b.ko', sha256='b'*64, vermagic='6.1.145', active_4k_variant=True, imports=0),
                        dict(path='16k/c.ko', sha256='c'*64, vermagic='6.1.145', active_4k_variant=False, imports=1)]
        self.imports = [['a.ko', 'kernel', '0x1', 'ignored'], ['a.ko', 'module', '0x2', 'ignored']]
        self.exports = [['b.ko', 'module', '0x2'], ['16k/c.ko', 'kernel', '0x3']]

    def test_positive_4k(self):
        result = crc_closure(self.modules, self.imports, self.exports, {'kernel':'0x1'})
        self.assertEqual((result['modules'], result['imports'], result['missing'], result['changed_crc']), (2,2,0,0))

    def test_missing(self):
        with self.assertRaises(ValueError):
            crc_closure(self.modules, self.imports, self.exports, {})

    def test_changed_crc(self):
        with self.assertRaises(ValueError):
            crc_closure(self.modules, self.imports, self.exports, {'kernel':'0xff'})

    def test_alternate_cannot_supply_missing(self):
        with self.assertRaises(ValueError):
            crc_closure(self.modules, self.imports, self.exports + [['16k/c.ko','kernel','0x1']], {})

    def test_alternate_consumer_rejected(self):
        with self.assertRaises(ValueError):
            crc_closure(self.modules, self.imports + [['16k/c.ko','kernel','0x1','ignored']], self.exports, {'kernel':'0x1'})

    def test_truncated_inventory_rejected(self):
        with self.assertRaises(ValueError):
            crc_closure(self.modules, self.imports[:1], self.exports, {'kernel':'0x1'})

    def test_conflicting_provider_rejected(self):
        with self.assertRaises(ValueError):
            crc_closure(self.modules, self.imports, self.exports + [['a.ko','kernel','0x9']], {'kernel':'0x1'})

    def test_duplicate_import_rejected(self):
        with self.assertRaises(ValueError):
            crc_closure(self.modules, self.imports + copy.deepcopy(self.imports[:1]), self.exports, {'kernel':'0x1'})

    def policy(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        import json
        return json.loads((root / 'profiles/pixel/qualified/panther-cp1a-4k.json').read_text())

    def test_bound_parent_policy(self):
        descriptor_policy(self.policy())

    def test_samsung_policy_rejected(self):
        p = self.policy()
        p['device'] = 'SaMsUnG'
        with self.assertRaisesRegex(ValueError, 'Samsung'):
            descriptor_policy(p)

    def test_wrong_kmi_policy_rejected(self):
        p = self.policy()
        p['kmi'] = 'android15-6.6'
        with self.assertRaises(ValueError):
            descriptor_policy(p)

    def test_16k_policy_rejected(self):
        p = self.policy()
        p['page_size'] = 16384
        with self.assertRaises(ValueError):
            descriptor_policy(p)


if __name__ == '__main__':
    unittest.main()
