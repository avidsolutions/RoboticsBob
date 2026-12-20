import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.kicad_track_check import inspect


class KiCadFixtureTests(unittest.TestCase):
    def test_simulated_selected_board(self):
        client = Mock()
        client.get_board.return_value.get_tracks.return_value = [object(),object()]
        self.assertEqual(inspect(client,2),{"expected_tracks":2,"observed_tracks":2,"matches":True})
        self.assertFalse(inspect(client,3)["matches"])

    def test_no_selected_session(self):
        proc = subprocess.run([sys.executable,str(ROOT/"examples/kicad_track_check.py"),"--expected","2"],
                              capture_output=True,env={"PATH":os.defpath})
        self.assertEqual(proc.returncode,2)
        self.assertIn(b"selected PCB editor",proc.stderr)
