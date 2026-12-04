"""内容溯源证据测试：元数据线索、感知哈希、C2PA 仅探测不验签。"""
from __future__ import annotations

import hashlib
import io
import struct
import unittest

import numpy as np
from PIL import Image, PngImagePlugin

from inference.evidence import provenance


def _png(seed: int = 0, xmp: str = "") -> bytes:
    rng = np.random.default_rng(seed)
    rgb = rng.integers(0, 255, (48, 64, 3), dtype=np.uint8)
    info = PngImagePlugin.PngInfo()
    if xmp:
        info.add_text("XML:com.adobe.xmp", xmp)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG", pnginfo=info)
    return buf.getvalue()


def _insert_png_chunk(blob: bytes, ctype: str, payload: bytes) -> bytes:
    chunk = struct.pack(">I", len(payload)) + ctype.encode("latin-1") + payload
    chunk += struct.pack(">I", 0)  # 测试用：不校验 CRC
    return blob[:8] + chunk + blob[8:]


def _tiff_model(model: bytes) -> bytes:
    entry = struct.pack("<HHI", 0x0110, 2, len(model)) + model
    return b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", 1) + entry + struct.pack("<I", 0)


class TestProvenance(unittest.TestCase):
    def test_honesty_note(self):
        prov = provenance.extract(_png(0), "a.png")
        self.assertIn("未验签", prov["note"])
        self.assertIn("不得作为真伪结论", prov["note"])

    def test_xmp_and_ai_hint(self):
        xmp = "<x:xmpmeta><rdf:Description>Software: Midjourney v6</rdf:Description></x:xmpmeta>"
        prov = provenance.extract(_png(1, xmp), "b.png")
        self.assertTrue(prov["metadata"]["xmp_present"])
        self.assertIn("midjourney", prov["metadata"]["ai_generator_hints"])
        self.assertFalse(prov["metadata"]["c2pa_present"])

    def test_c2pa_presence_only(self):
        prov = provenance.extract(_insert_png_chunk(_png(2), "caBX", b"jumbf-fake"), "c.png")
        self.assertTrue(prov["metadata"]["c2pa_present"])
        self.assertGreater(prov["metadata"]["c2pa_bytes"], 0)

    def test_png_exif_chunk_model(self):
        blob = _insert_png_chunk(_png(3), "eXIf", _tiff_model(b"X1\x00\x00"))
        prov = provenance.extract(blob, "d.png")
        self.assertTrue(prov["metadata"]["exif_present"])
        self.assertEqual(prov["metadata"]["camera_model"], "X1")

    def test_phash_stable_and_hamming(self):
        a = _png(4)
        b = _png(5)
        ha = provenance.phash64(a)
        self.assertEqual(len(ha), 16)
        self.assertEqual(ha, provenance.phash64(a))
        self.assertEqual(provenance.hamming(ha, ha), 0)
        self.assertGreater(provenance.hamming(ha, provenance.phash64(b)), 0)
        self.assertEqual(provenance.hamming("zz", ha), 64)

    def test_sha_and_ext(self):
        blob = _png(6)
        prov = provenance.extract(blob, "e.PNG")
        self.assertEqual(prov["file"]["sha256"], hashlib.sha256(blob).hexdigest())
        self.assertEqual(prov["file"]["ext"], "png")
        self.assertEqual(prov["file"]["bytes"], len(blob))

    def test_garbage_does_not_raise(self):
        prov = provenance.extract(b"not-an-image", "x.bin")
        self.assertEqual(prov["file"]["sha256"], hashlib.sha256(b"not-an-image").hexdigest())
        self.assertIsNone(prov["fingerprint"]["phash64"])


class TestPipelineWiring(unittest.TestCase):
    def test_attach_provenance_fills_metrics(self):
        from inference.orchestrator import pipeline

        data = {}
        pipeline._attach_provenance(data, _png(8), "a.png")
        self.assertIn("provenance", data)
        self.assertEqual(len(data["metrics"]["provenance"]["phash64"]), 16)
        self.assertEqual(data["metrics"]["provenance"]["sha256"], data["provenance"]["file"]["sha256"])

    def test_object_put_skips_local_and_writes_bucket(self):
        from inference.orchestrator import pipeline
        from inference.store import objects

        calls = []

        class _Fake:
            driver = "s3"

            def put_bytes(self, bucket, key, data):
                calls.append((bucket, key, bytes(data)))

        orig = objects.get_objects
        objects.get_objects = lambda cfg: _Fake()
        try:
            pipeline._object_put(None, "dg-upload", "t-1/a.png", b"xyz")
            self.assertEqual(calls, [("dg-upload", "t-1/a.png", b"xyz")])

            class _Local(_Fake):
                driver = "local"

            objects.get_objects = lambda cfg: _Local()
            pipeline._object_put(None, "dg-upload", "t-1/a.png", b"xyz")
            self.assertEqual(len(calls), 1)  # local 兜底不重复写
        finally:
            objects.get_objects = orig


if __name__ == "__main__":
    unittest.main()