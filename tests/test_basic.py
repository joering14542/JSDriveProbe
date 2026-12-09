# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'jsdriveprobe'))

import hdsparse  # noqa: E402
import meta  # noqa: E402
import i18n  # noqa: E402
import smartbackend  # noqa: E402


def sample():
    with open(os.path.join(ROOT, 'tests', 'data', 'report_020c.txt'), errors='replace') as f:
        return f.read()


class ParserTest(unittest.TestCase):
    def test_report(self):
        general, disks, parts = hdsparse.parse_report(sample())
        self.assertEqual(len(disks), 6)
        self.assertEqual(disks[0].device, '/dev/nvme0')
        for d in disks:
            self.assertTrue(0 <= d.health[0] <= 100)
            self.assertIsNotNone(d.temperature)
        self.assertTrue(parts)


class AssessTest(unittest.TestCase):
    def nvme(self, used, spare=100, crit=0):
        return {'model_name': 'X', 'device': {'type': 'nvme'},
                'smartctl': {'exit_status': 0},
                'nvme_smart_health_information_log': {
                    'percentage_used': used, 'available_spare': spare, 'available_spare_threshold': 10,
                    'critical_warning': crit, 'media_errors': 0, 'temperature': 30}}

    def test_nvme_wear(self):
        i18n.set_lang('de')
        r = smartbackend.assess(self.nvme(10))
        self.assertEqual(r[0], 90)


class I18nTest(unittest.TestCase):
    def test_languages(self):
        i18n.set_lang('en')
        self.assertEqual(i18n._('Hilfe'), 'Help')
        i18n.set_lang('de')
        self.assertEqual(i18n._('Hilfe'), 'Hilfe')

    def test_about_key(self):
        self.assertIn('{url}', i18n.key('Laufwerksüberwachung für Linux'))


class GtkCheckTest(unittest.TestCase):
    def test_old_gtk_rejected(self):
        msg = meta.gtk_message(4, 6, 9)
        self.assertIn('4.10', msg)
        self.assertIn('4.6.9', msg)

    def test_new_gtk_ok(self):
        self.assertIsNone(meta.gtk_message(4, 10, 0))
        self.assertIsNone(meta.gtk_message(4, 18, 1))


if __name__ == '__main__':
    unittest.main()
