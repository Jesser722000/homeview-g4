"""Run with python3 -m unittest discover -s tests. No viewer or services required."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import overlays
import server


class EndOfPolls(BaseException):
    pass


class OverlayTests(unittest.TestCase):
    def test_cached_pixels_keep_the_wire_version_and_retry_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            Image.new('RGB', (80, 60)).save(out / 'shot.png')
            shot = out / 'shot.json'
            shot.write_text('{"at":1,"face":"modular"}')
            polls = []
            actual_replace = server.os.replace
            writes = []
            pixels = Image.new('RGB', (20, 20), 'gray')
            position = (2, 4, 20, 20)
            expected = hashlib.md5(pixels.tobytes() + str(position).encode('ascii')).hexdigest()[:10]

            def replace(src, dst):
                if dst.name == 'siri.png':
                    writes.append(dst)
                    if len(writes) == 1:
                        raise OSError('simulate interrupted publication')
                return actual_replace(src, dst)

            def sleep(seconds):
                if seconds == 1:  # backoff on the first, failed write
                    return
                manifest = out / 'ov.json'
                polls.append(json.loads(manifest.read_text()) if manifest.exists() else None)
                if len(polls) == 3:
                    shot.write_text('{"at":2,"face":"modular"}')
                if len(polls) == 5:
                    raise EndOfPolls()

            states = [{'card': 'first'}] * 4 + [{'card': 'second'}]
            moved = (6, 4, 20, 20)
            with patch.object(server, 'OUT', out), patch.object(server, 'OV_DIR', out / 'ov'), \
                    patch.object(server, 'get_json', side_effect=states), \
                    patch.object(server, 'demo_scene', return_value=None), \
                    patch.object(overlays, 'siri_card', side_effect=[(pixels, position), (pixels, position),
                                                                    (pixels, moved)]) as draw, \
                    patch.object(server.os, 'replace', side_effect=replace), \
                    patch.object(server.time, 'sleep', side_effect=sleep), \
                    patch.object(pixels, 'tobytes', wraps=pixels.tobytes) as encode:
                with self.assertRaises(EndOfPolls):
                    server.overlay_loop()

            self.assertIsNone(polls[0])
            self.assertEqual(polls[1]['items'][0]['v'], expected)
            self.assertEqual(polls[1], polls[2])
            self.assertEqual(polls[3]['at'], 2)
            self.assertEqual(polls[3]['items'], polls[1]['items'])
            self.assertNotEqual(polls[4]['items'][0]['v'], expected)
            self.assertEqual(draw.call_count, 3)
            self.assertEqual(encode.call_count, 3)
            self.assertEqual(len(writes), 3)  # failed write, retry, changed position
