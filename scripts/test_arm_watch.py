import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import arm_watch


class Thresholds(unittest.TestCase):
    def test_median_equality_and_strict_crossing(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            guard=root/"watchdog.log"
            guard.write_text(json.dumps(dict(arm="X",status="ok")))
            for sample in (1,1,1,2):
                self.assertTrue(arm_watch.record(root,"X",sample))
                arm_watch.check(root,"X")
            self.assertFalse(arm_watch.record(root,"X",2.01))
            with self.assertRaises(RuntimeError):
                arm_watch.check(root,"X")

    def test_expired_or_wrong_arm(self):
        with tempfile.TemporaryDirectory() as t:
            guard=Path(t)/"watchdog.log"
            guard.write_text(json.dumps(dict(arm="Y",status="ok")))
            with self.assertRaises(RuntimeError):
                arm_watch.check(t,"X")
            with patch("arm_watch.time.time",return_value=guard.stat().st_mtime+91):
                with self.assertRaises(RuntimeError):
                    arm_watch.check(t,"Y")
