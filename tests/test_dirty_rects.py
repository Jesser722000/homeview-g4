"""Pixel-level frame diff tests. No viewer, Chrome, or device required."""
import io
import unittest

from PIL import Image

from server import dirty_rects


def png(image):
    output = io.BytesIO()
    image.save(output, 'PNG')
    output.seek(0)
    return output


class FrameDiffTests(unittest.TestCase):
    def setUp(self):
        self.old = Image.new('RGB', (1024, 768))
        self.new = self.old.copy()

    def diff(self):
        return dirty_rects(png(self.old), png(self.new))

    def test_same_frame_and_threshold(self):
        self.assertEqual(self.diff(), [])
        self.new.putpixel((0, 0), (12, 12, 12))
        self.assertEqual(self.diff(), [])
        self.new.putpixel((0, 0), (13, 13, 13))
        self.assertEqual(self.diff(), [[0, 0, 36, 36]])

    def test_border_and_connected_tiles(self):
        for point in ((31, 64), (32, 65), (63, 96), (1023, 767)):
            self.new.putpixel(point, (255, 255, 255))
        self.assertCountEqual(self.diff(), [[0, 60, 68, 72], [988, 732, 36, 36]])

    def test_over_half_means_full_refresh(self):
        self.new.paste('white', (0, 0, 1024, 384))
        self.assertEqual(self.diff(), [[0, 0, 1024, 388]])
        self.new.putpixel((4, 384), (255, 255, 255))
        self.assertIsNone(self.diff())

    def test_size_change(self):
        self.new = Image.new('RGB', (512, 384))
        self.assertIsNone(self.diff())
