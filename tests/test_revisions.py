import unittest
import tempfile
from pathlib import Path
from scripts.create_demo import png_bytes
from storyboarder_workspace.media.revisions import publish,verify_png
class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.source=self.root/"source.png";self.source.write_bytes(png_bytes())
    def tearDown(self):self.temp.cleanup()
    def test_unique_verified_publication(self):
        a,ha=publish(self.source,self.root/"revs");b,hb=publish(self.source,self.root/"revs")
        self.assertNotEqual(a,b);self.assertEqual(ha,hb);self.assertEqual(verify_png(a),ha)
    def test_interruption_retains_previous(self):
        old,_=publish(self.source,self.root/"revs")
        def fail(stage):raise OSError("injected write interruption")
        with self.assertRaises(OSError):publish(self.source,self.root/"revs",fail)
        self.assertTrue(Path(old).exists());self.assertEqual(len(list((self.root/"revs").glob("*.png"))),1)
        self.assertFalse(list((self.root/"revs").glob("*.pending")))
    def test_corrupt_image_never_published(self):
        self.source.write_bytes(b"\x89PNG\r\n\x1a\n")
        with self.assertRaises(ValueError):publish(self.source,self.root/"revs")

