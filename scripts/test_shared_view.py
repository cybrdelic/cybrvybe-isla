"""CPU-only fault injection for the Studio view protocol."""
import argparse
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import os
import time

import shared_view
import studio_agent


class ViewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        redirect = patch.object(shared_view, 'SHARED', self.root)
        redirect.start()
        self.addCleanup(redirect.stop)
        self.jobs = self.root/'desktop'/'12-34'
        self.jobs.mkdir(parents=True)
        self.ready = self.jobs.parent/'ready'
        self.ready.write_text(self.jobs.name)
        self.token = 'a'*32

    def submit(self, camera=None, timeout=1):
        shared_view.submit(self.root, self.token, 32, 12, camera, None, timeout=timeout)

    def test_reject_bad_hosts(self):
        with self.assertRaises(ValueError):
            shared_view.host('../desktop')
        self.ready.write_text('../foo')
        self.assertIsNone(shared_view.host())
        self.ready.write_text(self.jobs.name)
        os.utime(self.ready, (time.time()-60, time.time()-60))
        self.assertIsNone(shared_view.host())

    def test_timeout(self):
        with self.assertRaises(TimeoutError):
            self.submit(timeout=0)
        self.assertEqual(list(self.jobs.iterdir()), [])

    def test_relaunch(self):
        with patch.object(shared_view.time, 'sleep', lambda _: self.ready.write_text('5-6')):
            with self.assertRaisesRegex(RuntimeError, 'changed scene'):
                self.submit()
        self.assertEqual(list(self.jobs.iterdir()), [])

    def test_bad_png(self):
        with patch.object(shared_view.time, 'sleep', lambda _: (self.jobs/(self.token+'.png')).write_bytes(b'bad')):
            with self.assertRaisesRegex(RuntimeError, 'Invalid shared render'):
                self.submit()
        self.assertEqual(list(self.jobs.iterdir()), [])

    def test_camera(self):
        for invalid in ([0]*6+[35], [0]*5+[1,9], [0]*5+[float('inf'),35]):
            with self.assertRaises(ValueError):
                self.submit(invalid)
        self.assertEqual(list(self.jobs.iterdir()), [])

    def test_never_fallback(self):
        self.ready.unlink()
        with patch.object(studio_agent,'root',self.root), patch.object(studio_agent.sp, 'Popen') as spawn:
            args = argparse.Namespace(renderer='auto', name='test', preset=1, frames=16)
            with self.assertRaisesRegex(RuntimeError, 'No shared'):
                studio_agent.run(args)
            args.renderer = 'shared'
            args.walk = True
            with self.assertRaises(ValueError):
                studio_agent.run(args)
            spawn.assert_not_called()


if __name__ == '__main__':
    unittest.main()

