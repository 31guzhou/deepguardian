"""自建集的可复现性：同一 seed 必须逐字节一致，否则"标签可控"是空话。"""
import unittest

import numpy as np

from bench.gen_fin_docs import BASE_STYLE, _rmb_upper, make_local, make_row_copy, render


class TestFinDocs(unittest.TestCase):
    def test_rmb_upper(self):
        self.assertEqual(_rmb_upper(8767.27), "捌仟柒佰陆拾柒元贰角柒分")
        self.assertEqual(_rmb_upper(128000.0), "壹拾贰万捌仟元整")
        self.assertEqual(_rmb_upper(10500.6), "壹万零伍佰元陆角")
        self.assertEqual(_rmb_upper(10001.0), "壹万零壹元整")

    def test_render_deterministic(self):
        a, ca = render("invoice", 7, BASE_STYLE)
        b, cb = render("invoice", 7, BASE_STYLE)
        self.assertEqual(ca, cb)
        self.assertTrue(np.array_equal(np.asarray(a), np.asarray(b)))

    def test_tampers_change_pixels(self):
        clean, cells = render("statement", 3, BASE_STYLE)
        self.assertGreaterEqual(len(cells), 2)
        loc, boxes = make_local(clean, cells, 3, BASE_STYLE)
        self.assertEqual(len(boxes), 1)
        diff = np.abs(np.asarray(loc, float) - np.asarray(clean, float))
        x, y, w, h = boxes[0]
        inside = diff[y:y + h, x:x + w].mean()
        self.assertGreater(inside, 0.5, "局部改额必须在框内真的改了像素")
        row, rbox = make_row_copy(clean, cells, 3, BASE_STYLE)
        d2 = np.abs(np.asarray(row, float) - np.asarray(clean, float))
        x, y, w, h = rbox[0]
        self.assertGreater(d2[y:y + h, x:x + w].mean(), 0.5, "整行复制必须真的覆盖")
        self.assertEqual(len(rbox), 1)


if __name__ == "__main__":
    unittest.main()